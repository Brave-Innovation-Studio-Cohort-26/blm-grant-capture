"""Supabase Auth login and per-user session validation."""

from __future__ import annotations

import base64
import json
import logging
from typing import Annotated, Any
from urllib.parse import quote, urljoin, urlsplit
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from app.core.config import get_settings

log = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])
ACCESS_COOKIE = "grant_access"
REFRESH_COOKIE = "grant_refresh"
COOKIE_PATH = "/api"
REFRESH_COOKIE_MAX_AGE = 60 * 60 * 24 * 30


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class AuthUserResponse(BaseModel):
    id: str
    email: str | None = None
    aal: str = "aal1"


class PasswordAcceptRequest(BaseModel):
    """One-time tokens from a Supabase invite or recovery link plus the new password."""

    access_token: str = Field(min_length=20, max_length=8192)
    refresh_token: str = Field(min_length=1, max_length=1024)
    password: str = Field(min_length=8, max_length=72)


class PasswordRecoverRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class MfaEnrollRequest(BaseModel):
    friendly_name: str = Field(default="Grant Capture", min_length=1, max_length=100)


class MfaVerifyRequest(BaseModel):
    factor_id: UUID
    code: str = Field(pattern=r"^[0-9]{6}$")


class AuthRejected(Exception):
    """Supabase rejected credentials or an existing session."""


def _auth_url(path: str) -> tuple[str, str]:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth is not configured.",
        )
    try:
        parsed_url = urlsplit(settings.supabase_url)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth URL is invalid.",
        ) from error
    if (
        not parsed_url.hostname
        or (
            parsed_url.scheme != "https"
            and parsed_url.hostname not in {"localhost", "127.0.0.1", "::1"}
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth must use HTTPS outside local development.",
        )
    return (
        urljoin(settings.supabase_url.rstrip("/") + "/", f"auth/v1/{path.lstrip('/')}"),
        settings.supabase_anon_key,
    )


def _auth_request(
    path: str,
    *,
    method: str = "POST",
    payload: dict[str, Any] | None = None,
    access_token: str | None = None,
) -> dict[str, Any]:
    url, anon_key = _auth_url(path)
    headers = {"apikey": anon_key}
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.request(method, url, headers=headers, json=payload)
    except httpx.RequestError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth could not be reached.",
        ) from error

    if response.status_code in (400, 401, 403, 422):
        raise AuthRejected
    if response.status_code >= 500 or response.status_code == 429:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an unavailable response.",
        )
    if response.is_error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth rejected the request.",
        )
    if response.status_code == 204:
        return {}
    try:
        result = response.json()
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an invalid response.",
        ) from error
    if not isinstance(result, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an invalid response.",
        )
    return result


def _assurance_level(access_token: str) -> str:
    """Read Supabase's AAL claim after the token has been validated by Auth."""
    try:
        payload = access_token.split(".")[1]
        decoded = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        claims = json.loads(decoded)
    except (IndexError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return "aal1"
    return "aal2" if isinstance(claims, dict) and claims.get("aal") == "aal2" else "aal1"


def supabase_password_login(email: str, password: str) -> dict[str, Any]:
    try:
        return _auth_request(
            "token?grant_type=password",
            payload={"email": email, "password": password},
        )
    except AuthRejected as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error


def _valid_user(access_token: str) -> dict[str, Any] | None:
    try:
        return _auth_request("user", method="GET", access_token=access_token)
    except AuthRejected:
        return None


def _refresh_session(refresh_token: str) -> dict[str, Any] | None:
    try:
        return _auth_request(
            "token?grant_type=refresh_token",
            payload={"refresh_token": refresh_token},
        )
    except AuthRejected:
        return None


def _set_session_cookies(
    response: Response,
    session: dict[str, Any],
    request: Request,
) -> None:
    access_token = session.get("access_token")
    refresh_token = session.get("refresh_token")
    if not isinstance(access_token, str) or not isinstance(refresh_token, str):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an incomplete session.",
        )

    try:
        expires_in = int(session.get("expires_in", 3600))
    except (TypeError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an invalid session lifetime.",
        ) from error
    max_age = max(60, min(expires_in, 60 * 60 * 24))
    settings = get_settings()
    if not settings.auth_cookie_secure and request.url.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Secure Auth cookies must be enabled outside local development.",
        )
    secure = settings.auth_cookie_secure
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="strict",
        path=COOKIE_PATH,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=REFRESH_COOKIE_MAX_AGE,
        httponly=True,
        secure=secure,
        samesite="strict",
        path=COOKIE_PATH,
    )


def require_authenticated_user(
    request: Request,
    response: Response,
) -> dict[str, Any]:
    access_token = request.cookies.get(ACCESS_COOKIE)
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if access_token:
        user = _valid_user(access_token)
        if user is not None:
            if not isinstance(user.get("id"), str):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Supabase Auth returned an invalid user profile.",
                )
            user["aal"] = _assurance_level(access_token)
            request.state.access_token = access_token
            return user

    if refresh_token:
        session = _refresh_session(refresh_token)
        if session is not None:
            user = session.get("user")
            if not isinstance(user, dict) or not isinstance(user.get("id"), str):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Supabase Auth returned an invalid refreshed session.",
                )
            _set_session_cookies(response, session, request)
            access_token = session["access_token"]
            user["aal"] = _assurance_level(access_token)
            request.state.access_token = access_token
            return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sign in with your organization account.",
        headers={"WWW-Authenticate": "Bearer"},
    )


AuthenticatedUser = Annotated[dict[str, Any], Depends(require_authenticated_user)]


@router.post("/login")
def login(
    credentials: LoginRequest,
    request: Request,
    response: Response,
) -> AuthUserResponse:
    session = supabase_password_login(credentials.email, credentials.password)
    user = session.get("user")
    if not isinstance(user, dict) or not isinstance(user.get("id"), str):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an incomplete user profile.",
        )
    _set_session_cookies(response, session, request)
    access_token = session["access_token"]
    return AuthUserResponse(
        id=user["id"],
        email=user.get("email"),
        aal=_assurance_level(access_token),
    )


@router.post("/password/accept")
def accept_password(
    body: PasswordAcceptRequest,
    request: Request,
    response: Response,
) -> AuthUserResponse:
    """Set a password from an invite or recovery link, then start a normal session.

    Supabase puts one-time session tokens in the link's URL fragment. The browser
    sends them here once; they are used to set the password and are never stored.
    """
    try:
        updated = _auth_request(
            "user",
            method="PUT",
            payload={"password": body.password},
            access_token=body.access_token,
        )
    except AuthRejected as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "This link has expired or was already used, or the password was not "
                "accepted. Ask an admin for a new invite, or request a new reset link."
            ),
        ) from error
    email = updated.get("email")
    if not isinstance(email, str) or not email:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an incomplete user profile.",
        )
    # Sign in with the new password so the session comes from the normal login
    # flow (and its cookies), not from the tokens that travelled in the link.
    return login(LoginRequest(email=email, password=body.password), request, response)


@router.post("/password/recover", status_code=status.HTTP_202_ACCEPTED)
def recover_password(body: PasswordRecoverRequest) -> dict[str, str]:
    """Ask Supabase to email a password reset link.

    Always answers the same way so the endpoint cannot be used to discover which
    email addresses have accounts.
    """
    try:
        _auth_request("recover", payload={"email": body.email.strip()})
    except AuthRejected:
        pass
    return {"status": "If that address has an account, a reset link is on its way."}


@router.get("/me")
def current_user(user: AuthenticatedUser) -> AuthUserResponse:
    return AuthUserResponse(id=user["id"], email=user.get("email"), aal=user["aal"])


def _access_token(request: Request) -> str:
    access_token = getattr(request.state, "access_token", None)
    if not isinstance(access_token, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in with your organization account.",
        )
    return access_token


def _totp_factors(access_token: str) -> list[dict[str, str]]:
    # Supabase Auth has no list endpoint for factors (GET /factors returns 405);
    # a user's enrolled factors are returned on GET /user under "factors".
    try:
        result = _auth_request("user", method="GET", access_token=access_token)
    except AuthRejected as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The Supabase Auth session could not be verified.",
        ) from error

    # The key is omitted entirely when the user has no enrolled factors.
    raw_factors = result.get("factors")
    if raw_factors is None:
        raw_factors = []
    if not isinstance(raw_factors, list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an invalid MFA factor list.",
        )
    factors = []
    for factor in raw_factors:
        if not isinstance(factor, dict):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase Auth returned an invalid MFA factor.",
            )
        factor_type = factor.get("factor_type", factor.get("type"))
        factor_id = factor.get("id")
        if factor_type != "totp" or not isinstance(factor_id, str):
            continue
        factors.append({
            "id": factor_id,
            "friendly_name": str(factor.get("friendly_name") or "Authenticator"),
            "status": str(factor.get("status") or "unverified"),
        })
    return factors


@router.get("/mfa")
def mfa_status(user: AuthenticatedUser, request: Request) -> dict:
    access_token = _access_token(request)
    return {"aal": user["aal"], "factors": _totp_factors(access_token)}


def _qr_code_data_url(qr_code: object) -> str | None:
    """Return the enrollment QR code as an SVG data URL.

    The Supabase Auth REST API returns the QR code as raw SVG markup; only the
    supabase-js client adds the ``data:image/svg+xml`` prefix. Accept both so
    the dashboard can show it in an <img> tag.
    """
    if not isinstance(qr_code, str):
        return None
    if qr_code.startswith("data:image/svg+xml"):
        return qr_code
    markup = qr_code.lstrip()
    if markup.startswith("<svg") or (markup.startswith("<?xml") and "<svg" in markup):
        return "data:image/svg+xml;charset=utf-8," + quote(markup, safe="")
    return None


def _remove_unfinished_totp_factors(access_token: str) -> None:
    """Delete TOTP factors that were started but never verified.

    An abandoned enrollment keeps its friendly name, so a new attempt with the
    same name is rejected (mfa_factor_name_conflict). Verified factors are
    never touched.
    """
    for factor in _totp_factors(access_token):
        if factor["status"] == "verified":
            continue
        try:
            _auth_request(
                f"factors/{factor['id']}", method="DELETE", access_token=access_token
            )
        except AuthRejected:
            log.warning("Could not remove an unfinished MFA enrollment.")


@router.post("/mfa/enroll")
def enroll_mfa(
    body: MfaEnrollRequest,
    request: Request,
    _: AuthenticatedUser,
) -> dict:
    access_token = _access_token(request)
    _remove_unfinished_totp_factors(access_token)
    try:
        result = _auth_request(
            "factors",
            payload={"factor_type": "totp", "friendly_name": body.friendly_name},
            access_token=access_token,
        )
    except AuthRejected as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Supabase Auth could not start MFA enrollment.",
        ) from error
    totp = result.get("totp")
    factor_id = result.get("id")
    qr_code = _qr_code_data_url(totp.get("qr_code") if isinstance(totp, dict) else None)
    if (
        not isinstance(factor_id, str)
        or not isinstance(totp, dict)
        or qr_code is None
        or not isinstance(totp.get("secret"), str)
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth returned an invalid MFA enrollment response.",
        )
    return {
        "factor_id": factor_id,
        "qr_code": qr_code,
        "secret": totp["secret"],
    }


@router.post("/mfa/verify")
def verify_mfa(
    body: MfaVerifyRequest,
    request: Request,
    response: Response,
    user: AuthenticatedUser,
) -> dict[str, str]:
    access_token = _access_token(request)
    factor_path = f"factors/{body.factor_id}"
    try:
        challenge = _auth_request(
            f"{factor_path}/challenge",
            access_token=access_token,
        )
        challenge_id = challenge.get("id")
        if not isinstance(challenge_id, str):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase Auth returned an invalid MFA challenge.",
            )
        session = _auth_request(
            f"{factor_path}/verify",
            payload={"challenge_id": challenge_id, "code": body.code},
            access_token=access_token,
        )
    except AuthRejected as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The authenticator code could not be verified.",
        ) from error

    new_access_token = session.get("access_token")
    refreshed_user = session.get("user")
    if (
        not isinstance(new_access_token, str)
        or not isinstance(refreshed_user, dict)
        or refreshed_user.get("id") != user["id"]
        or _assurance_level(new_access_token) != "aal2"
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth did not return a valid AAL2 session.",
        )
    _set_session_cookies(response, session, request)
    request.state.access_token = new_access_token
    return {"aal": "aal2"}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, request: Request) -> None:
    """Revoke a presented session when possible and always clear local cookies.

    Logout remains available after a session expires, so a stale browser session
    can be cleared without first passing the authentication dependency.
    """
    access_token = request.cookies.get(ACCESS_COOKIE)
    if access_token:
        try:
            _auth_request("logout", access_token=access_token)
        except AuthRejected:
            # The provider may already have expired/revoked this session. Local
            # cookie cleanup must still succeed.
            log.info("Supabase Auth session was already invalid during logout.")
        except HTTPException:
            # Do not keep credentials in the browser just because the provider
            # is temporarily unavailable. The client can retry sign-in later.
            log.warning("Supabase Auth was unavailable while clearing a session.")
    settings = get_settings()
    secure = settings.auth_cookie_secure
    response.delete_cookie(
        ACCESS_COOKIE, path=COOKIE_PATH, httponly=True, secure=secure, samesite="strict"
    )
    response.delete_cookie(
        REFRESH_COOKIE, path=COOKIE_PATH, httponly=True, secure=secure, samesite="strict"
    )
