# AI Gmail Job Assistant (n8n for macOS)

This project watches Gmail for job-related messages, uses OpenAI to classify routine recruiter communication, creates **Gmail drafts** for your approval, logs activity to Google Sheets, and creates follow-up drafts after **3 business days**.

## Safety / behavior

- Approval mode only: this project creates Gmail drafts; it does not send email.
- Interview invitations, rejections, offers, assessments and unclear/sensitive messages are routed to manual review.
- Follow-up drafts are created after three weekdays with no recorded reply.
- Review every draft before sending.
- The starter workflow is intentionally inactive after import. Test it before activating.

## Files

- `workflows/01-gmail-ai-reply-drafts-and-tracker.json` — Gmail monitor, AI classification/reply draft, tracker append.
- `workflows/02-three-business-day-followup-drafts.json` — daily scan and follow-up drafts.
- `prompts/` — editable prompt policies.
- `database/google-sheets-schema.csv` — tracker columns.
- `config/.env.example` — required environment variables.

## 1. Install / run n8n on Mac

Recommended with Docker Desktop:

```bash
mkdir -p ~/n8n-job-assistant
cd ~/n8n-job-assistant
```

Create a `.env` file with:

```dotenv
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
OPENAI_MODEL=gpt-4.1-mini
GOOGLE_SHEET_ID=YOUR_GOOGLE_SHEET_ID
```

Start n8n:

```bash
docker run -it --name n8n-job-assistant --restart unless-stopped \
  -p 5678:5678 \
  --env-file .env \
  -v n8n_data:/home/node/.n8n \
  docker.n8n.io/n8nio/n8n
```

Open http://localhost:5678 and create your n8n owner account. Keep the container running while workflows need to execute.

Alternative: if you already have n8n installed locally, set the same environment variables in the shell/service that launches n8n. Do not put API keys directly into workflow JSON.

## 2. Create the Google Sheet

1. Create a Google Sheet named `Job Application Tracker`.
2. Rename the first tab to `Applications`.
3. Paste the header row from `database/google-sheets-schema.csv` into cell A1.
4. Copy the spreadsheet ID from its URL and set `GOOGLE_SHEET_ID`.

Columns:
Created At, Recruiter Email, Original Subject, Category, Company, Role, Thread ID, Message ID, Status, Last Follow-up At, Notes.

## 3. Configure Google OAuth in n8n

Create Google OAuth credentials in Google Cloud Console:

1. Create/select a Google Cloud project.
2. Enable **Gmail API** and **Google Sheets API**.
3. Configure the OAuth consent screen for your account.
4. Create an OAuth Client ID for a Web application.
5. Add the n8n OAuth redirect URL shown in the credential editor as an authorized redirect URI.
6. In n8n, create a **Gmail OAuth2** credential for the Gmail Trigger.
7. Create a **Google OAuth2 API** credential for HTTP Request nodes, with scopes:
   - `https://www.googleapis.com/auth/gmail.compose`
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/spreadsheets`
8. Authenticate the same Gmail account you want to monitor.

Google may require publishing/testing configuration or adding your Gmail address as a test user. Never share your client secret.

## 4. Configure OpenAI

Set `OPENAI_API_KEY` in the n8n process environment. The workflows call the OpenAI Chat Completions API using `OPENAI_MODEL` (default `gpt-4.1-mini`).

The HTTP Request nodes use an Authorization header from `$env.OPENAI_API_KEY`. If your n8n security settings block environment-variable access in expressions, use an n8n Header Auth credential instead and change the node to use it. Do not hard-code the key in a workflow.

## 5. Import workflows

In n8n:
1. Open **Workflows**.
2. Choose **Import from File**.
3. Import both JSON files from `workflows/`.
4. Open each workflow and select your saved credentials for every credential placeholder.
5. Confirm `GOOGLE_SHEET_ID` and `OPENAI_API_KEY` are available to the n8n process.
6. Save both workflows. Keep them inactive until tested.

Credential names in the exported JSON are placeholders (`Gmail OAuth2`, `Google OAuth2 API`, and `OpenAI API Header`). Select your actual credentials after import.

## 6. Test safely

1. Send a test recruiter-style email to the monitored Gmail inbox.
2. Execute the first workflow manually or wait for the Gmail trigger.
3. Confirm a Gmail draft appears in the original conversation and a row is added to the Sheet.
4. Confirm sensitive categories do not generate drafts.
5. For follow-up testing, create a test row with a Created At date at least four calendar days in the past and a weekday gap of at least three business days; run workflow 2 manually.
6. Confirm it creates a follow-up draft and updates Status / Last Follow-up At.
7. Only then activate the workflows.

## Important implementation notes

- The first workflow currently uses a Gmail Trigger polling the Inbox and creates drafts in the matching thread.
- The follow-up workflow uses the tracker as its source of truth. It cannot reliably infer replies unless you maintain status updates. Before relying on it, update a row's Status to `Replied` when the recruiter responds; a future enhancement can automate thread reconciliation.
- Avoid duplicate follow-ups: this starter marks a row `Follow-up draft created`. Review and send the draft, then update the row after sending. Do not leave the same row eligible for repeated follow-ups.
- The starter schema is deliberately simple. For production use, add a unique thread ID check, a follow-up count, a Gmail thread-reply detector, and error handling / retry branches.
- n8n node versions and parameters can change between releases. After import, inspect node warnings and reselect credentials. Test with a non-critical mailbox before activating.

## Troubleshooting

- **Gmail Trigger not firing:** check credential scopes, Inbox filter, workflow activation, and n8n execution logs.
- **401/403 from Google:** re-authenticate OAuth and confirm Gmail/Sheets APIs and scopes are enabled.
- **OpenAI 401:** verify `OPENAI_API_KEY` is available to the n8n process.
- **Sheet append fails:** check tab name `Applications`, spreadsheet ID, and Sheets OAuth scope.
- **No follow-up drafts:** check the date, `Status`, thread ID and three-business-day condition.

## Privacy

Email content is sent to OpenAI for classification and drafting. Use only if this is acceptable under your privacy requirements. Do not process confidential employer, customer, financial or personal data without authorization.
