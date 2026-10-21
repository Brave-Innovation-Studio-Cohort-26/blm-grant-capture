""" Parses the downloaded email.
Extracts things such as:
Sender
Subject
Received date
Plain-text body
HTML body
Attachment information
 """

import os,re,base64
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

def get_service():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)  # opens browser for consent
        with open("token.json", "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def get_part(payload, mime):
    if payload.get("mimeType") == mime and payload.get("body", {}).get("data"):
        return payload.get("body", {}).get("data")
    for part in payload.get("parts", []):
        found = get_part(part, mime)
        if found:
            return found
        else:
            return " "

def clean(text):
    return text.replace("\xa0", " ").replace("\r\n", "\n")

def bullets(block):
    """Collect ' * item' lines, joining indented continuation lines."""
    items = []
    for line in block.splitlines():
        m = re.match(r"\s*\*\s+(.*)", line)
        if m:
            items.append(m.group(1).strip().strip("*").strip())
        elif items and line.startswith("   ") and line.strip():
            items[-1] += " " + line.strip()
    return items

def parse_new_funder(text):
    title = re.search(r"-{3,}\s*(.+?)\s*\[\d+\]", text)
    url = re.search(r"^\[2\]\s*(\S+)", text, re.M)

    head, _, tail = text.partition("Application Deadlines:")
    focus_areas = bullets(head)
    deadlines = {}
    for item in bullets(tail.split("For more details")[0]):
        name, _, date = item.partition(":")
        deadlines[name.strip()] = date.strip()

    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", head)]
    eligibility = [s for p in paras if not p.startswith("*")
               for s in re.split(r"(?<=\.)\s+", p)
               if re.search(r"\b(open to|must|eligible|required|should)\b", s, re.I)]
    call = re.search(r"The (\d{4} [\w ]*?Call for Proposals)", head)

    return [{
        "title": title.group(1) if title else None,
        "bullets": focus_areas,
        "deadlines": deadlines,
        "eligibility": eligibility,
        # "url": html.unescape(url.group(1)).split("?")[0] if url else None, maybe we add this to our original schema??
        "call": call.group(1) if call else None
    }]

URL = re.compile(r"\s*\(\s*https?://[^)]*\)")
CATEGORY = re.compile(r"(National|Regional|Federal) Opportunities")

def parse_opportunities(text):
    # Match the boxed heading, not the phrase in body text
    m = re.search(r"\*+\s*\n\s*Funding Opportunities\s*\n\s*\*+", text)
    if not m:
        return []
    section = text[m.end():]
    end = re.search(r"\*+\s*\n\s*Funding Spotlight", section)
    if end:
        section = section[:end.start()]

    records, category, current = [], None, None
    for raw in section.splitlines():
        line = raw.strip()
        if not line:
            continue
        if CATEGORY.match(line):
            category, current = line, None
        elif "( http" in line:            # a headline always carries a link
            current = {"category": category,
                       "headline": URL.sub("", line).strip(),
                       "description": ""}
            records.append(current)
        elif current:
            current["description"] = (current["description"] + " " + line).strip()
    return records

PARSERS = {"new funder alert!": parse_new_funder, "grantstation insider": parse_opportunities}

# -- testing --
def process_email(email):
    """Extracts the relevant information from the email."""
    payload = email.get("payload", {})
    headers = {h["name"]: h["value"] for h in payload.get("headers", [])}
    subject = headers.get("Subject", "")
    sender = headers.get("From", "")
    date = headers.get("Date", "")
    text_body = get_part(payload, "text/plain")
    html_body = get_part(payload, "text/html")
    text_body = base64.urlsafe_b64decode(text_body.encode()).decode() if text_body else ""
    html_body = base64.urlsafe_b64decode(html_body.encode()).decode() if html_body else ""

    # Determine which parser to use based on the subject
    parser_key = None
    for key in PARSERS.keys():
        if key in subject.lower():
            parser_key = key
            break

    parsed_data = PARSERS[parser_key](text_body) if parser_key else []

    return {
        "sender": sender,
        "subject": subject,
        "date": date,
        "parser_used": parser_key,
        "text_body": clean(text_body),
        "html_body": clean(html_body),
        "parsed_data": parsed_data
    }


def main():
    service = get_service()
    results = service.users().messages().list(userId="me", labelIds=["INBOX"], q = "label:opportunities", maxResults=5).execute()
    messages = results.get("messages", [])

    for msg in messages:
        email = service.users().messages().get(userId="me", id=msg["id"]).execute()
        processed_email = process_email(email)
        print(processed_email)



    


        