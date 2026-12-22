# AI Lead Generation & Customer Reply Chatbot with Google Sheets Sync

![Python](https://img.shields.io/badge/Python-3.11-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![OpenAI](https://img.shields.io/badge/OpenAI-Structured_Outputs-151515)
![Google Sheets](https://img.shields.io/badge/Google_Sheets-gspread-188038)
![License](https://img.shields.io/badge/License-MIT-485460)

**Leadflow** helps a small business answer pricing questions, capture contact details and prioritize follow-ups in one workspace. Try the entire customer conversation locally without an API key. Connect OpenAI and a dedicated Google Sheet when you're ready to test live leads.

## Demo

![Leadflow capturing a website inquiry with a budget and timeline](docs/dashboard.png)

**Try a conversation.** Ask “What are your prices?”, then “I need a website. My name is Ali.” Finish with “My budget is $2,000 for next month. Email ali@example.com.” The profile fills in across turns. Open **Leads** to mark Ali as Contacted or export the CSV.

**Demo GIF placeholder** — add a short recording of the chat, profile and pipeline here.

## What it does

- **Live Chat** answers from a business profile, displays the customer's name, phone, email, service, budget, timeline and intent, and scores each inquiry.
- **Leads** searches the local records, filters by score and status, and tracks total leads, hot leads and records synced today in your browser's time zone. Click a phone number to open WhatsApp. Use international numbers with country codes.
- **Setup** edits the business profile and checks whether the three required live settings are present. No secrets are sent to the dashboard.
- **Load sample data** adds five fictional records once. Rows marked Sample count toward totals and exports and remain local. The chat's sample prompt behaves like a customer message and can create a real Sheet row in live mode.

## Quick start

Use Python 3.11 from the repository root. No .env file, spreadsheet, Node build or paid account is needed for the demo.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### macOS or Linux

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000). The badge reads **Demo Mode (CSV Fallback)**. Press Ctrl+C to stop. Check [health](http://127.0.0.1:8000/health) or inspect routes in [OpenAPI JSON](http://127.0.0.1:8000/openapi.json).

### Customize in a minute

Open **Setup**, change Nova Digital's name and contact details, edit a service's comma-separated keywords and price, then save. Alternatively edit [business_knowledge.json](data/business_knowledge.json) directly. Keep at least one service. Use distinctive words in FAQ questions and include currency and turnaround times in pricing notes. New messages read the updated file. Start a new chat to refresh the greeting.

## Live setup

1. Copy `.env.example` to `.env` with `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` on macOS/Linux. Preserve any existing configuration.
2. Create an [OpenAI project API key](https://platform.openai.com/api-keys) and ensure the account has API billing enabled. Set `OPENAI_API_KEY`. Choose a Chat Completions model that supports [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs/). The default is `gpt-4.1-mini`.
3. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project and enable Google Sheets API. Under **IAM & Admin → Service Accounts**, create a dedicated account. Under **Keys → Add key → Create new key**, choose JSON. See [gspread authentication](https://docs.gspread.org/en/latest/oauth2.html).
4. Store the key as `service_account.json` beside this README or set `GOOGLE_CREDENTIALS` to its absolute path outside the repository. Keep it private. The app requests the Sheets scope and opens by ID.
5. Create a blank spreadsheet. Share it as **Editor** with the JSON file's `client_email`. Set `GOOGLE_SHEET_ID` to the part between `/d/` and `/edit` in its URL. Reserve the first worksheet for Leadflow. It writes the header automatically. Keep the ID column and header intact.
6. Restart the server. **Live OpenAI + Google Sheets** indicates configuration presence. Verify access by submitting a fictional inquiry with an example.com email, checking the source and matching Sheet row, then updating its status. A second message in that conversation should update the same row.

If any required setting is missing, both integrations stay off. If a configured OpenAI request fails, the assistant displays a fallback notice and uses the demo rules. If Sheets fails after three attempts, the CSV row stays **Pending**. Check the account, permissions, first tab and header, then use **Retry pending**. Demo rows are not automatically backfilled when you enable live mode.

## Architecture

```mermaid
flowchart TD
    A[Browser dashboard] --> B[FastAPI and Pydantic]
    K[Business knowledge JSON] --> B
    B --> C{Live configuration?}
    C -->|No| D[Intent rules and regex]
    C -->|Yes| E[OpenAI structured reply and lead]
    E -->|Provider failure| D
    D --> F[Reply and lead profile]
    E --> F
    F --> A
    F -->|Phone or email| G[Atomic local CSV update]
    G -->|Live| H[Google Sheets upsert by session ID]
    H -->|Retry exhausted| I[Pending in local CSV]
```

**Qualification.** A phone number or email triggers storage. In demo mode, contact plus service plus a buying signal such as budget, deadline or quote request scores Hot. A service, contact or buying signal alone scores Warm. Other messages score Cold. Live mode asks the model to apply equivalent criteria. Review inferred details before outreach.

**Storage.** The dashboard reads `data/leads_backup.csv`, created on first save. Sync is one-way from the app. Change statuses in Leadflow. Spreadsheet edits are not imported. A new chat starts a new lead, even for a returning customer. Export CSV contains all rows and prefixes formula-like cells for spreadsheet use. Keep the raw backup private.

## Verification

With the virtual environment activated, run the following from the repository root. Node is only needed for the optional JavaScript syntax check.

```bash
python -m pip check
python -m pytest -q
node --check static/app.js
git check-ignore -v .env service_account.json
```

Tests use temporary storage and simulated providers. They cover multi-turn extraction, API validation, local persistence, mock Sheets retries and updates, SDK parsing, access control, sample loading and knowledge edits. The GitHub Actions workflow runs on pushes and pull requests.

## Deployment boundaries

- This is a private, single-process operator dashboard. Run one Uvicorn worker with persistent writable storage. Use a database, shared session store and background sync queue before scaling across processes.
- By default use loopback only. For remote access, set a strong `DASHBOARD_PASSWORD` and use username `admin` behind an HTTPS reverse proxy with request limits. Keep the backend private. Do not expose the operator dashboard as a public customer widget. Mutating API calls require the `X-Leadflow: 1` header.
- Sessions keep up to 40 customer messages in memory, expire after an idle hour on subsequent activity, and reset on restart. Captured leads persist. Provider requests run synchronously and slow networks can delay replies.
- Get permission to process customer data. Live mode sends customer messages and business facts to OpenAI and qualified records to Google Sheets. Restrict file and spreadsheet access, set retention periods and back up persistent storage. The CSV is plaintext. Keep secrets, personal data and exports out of Git.

## Author

**Amir Ejaz** · AI Agents, Websites & Android Apps Developer

[+923312952118](https://wa.me/923312952118)

[MIT License](LICENSE)
