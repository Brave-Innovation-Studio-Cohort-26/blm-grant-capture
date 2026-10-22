# Grant capture dashboard demo

This folder contains the static dashboard demo:

- `index.html` — dashboard markup
- `styles.css` — layout and styling
- `app.js` — demo interactions and optional live-opportunity API integration
- `fixtures.js` — illustrative demo data
- `api-config.js` — API base URL configuration

## Run the demo

From this folder, start a local static web server:

```powershell
py -3 -m http.server 8001 --bind 127.0.0.1
```

Open <http://127.0.0.1:8001/>. This loads the fixture-backed demo. Some
dashboard content is illustrative; it is not persisted to Supabase.

## Connect to the local API

Start the FastAPI backend separately from the repository's `grant-pipeline`
folder. Follow its
[README instructions](../../grant-pipeline/README.md#run-the-dashboard-api-locally)
and set `API_ACCESS_TOKEN` in the ignored local `.env` file.

The dashboard's `api-config.js` defaults to `http://127.0.0.1:8000/api`. If
the API uses another local URL, update `window.GRANT_API_BASE` in that file.
Then open <http://127.0.0.1:8001/?api=1> and enter the API access token.

In live mode, the opportunity list and details come from Supabase through the
API. Other dashboard metrics and workflows remain illustrative. The token is
kept in the current tab's `sessionStorage`.

## Configure a deployed API

Before deploying this static dashboard, set `window.GRANT_API_BASE` in
`api-config.js` to the trusted HTTPS API endpoint, for example:

```js
window.GRANT_API_BASE = "https://api.example.com/api";
```

Deploy the dashboard over HTTPS and configure the API's CORS allow-list to the
dashboard's exact origin. The app deliberately does not accept an API endpoint
from a query parameter; this prevents a crafted link from redirecting the
bearer token to another server. Remote API URLs must use HTTPS. HTTP is allowed
only when both the dashboard and API use local loopback addresses for
development.

Never put API tokens, database credentials, Gmail credentials, or LLM keys in
this folder. `api-config.js` is public and must contain only the API URL.

For the full hosting and data-ingestion migration procedure, see the
[Railway to Vercel + Supabase runbook](../../docs/railway-to-vercel-supabase-runbook.md).
