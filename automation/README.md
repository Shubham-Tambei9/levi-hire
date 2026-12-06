# n8n outreach workflow

The agents decide; n8n acts. When a human approves a draft in Levi Hire, the backend
POSTs it to an n8n webhook, and n8n sends the email, logs it, and notifies the hiring manager.

## Payload n8n receives

```json
{
  "outreach_id": "a1b2c3d4e5f6",
  "run_id": "9f8e7d6c5b4a",
  "candidate_id": "1068035",
  "candidate_name": "Asha Kulkarni",
  "to_email": "your-test-inbox@example.com",
  "subject": "Backend role at Acme Pay",
  "body": "Hi Asha, ...",
  "approved_by": "Shubham"
}
```

`to_email` is always one of your own test inboxes: the backend refuses any address not in
`OUTREACH_ALLOWED_RECIPIENTS`.

## Quick start: import the ready-made workflow (about 3 minutes)

1. In n8n: **Workflows → ⋯ → Import from File** → pick `automation/outreach.json`.
2. Open **Send email (Gmail)** and connect your Gmail credential.
3. Open **Log to sheet**: connect Google Sheets and paste the URL of a sheet that has a tab
   `Outreach log` with columns `outreach_id, candidate_name, subject, approved_by, sent_at`.
   (Or delete this node and connect Gmail straight to **Respond: sent**.)
4. **Activate** (or **Publish**) the workflow and copy the webhook node's **Production URL** into
   `backend/.env`. Copy it from the node rather than typing it: after an import n8n may give the
   webhook a generated ID as its path instead of `levi-outreach`.
5. Test it: `curl -X POST <production-url> -H "Content-Type: application/json" -d '{"to_email":"<allowed inbox>","subject":"test","body":"test"}'`
   should return `{"status":"sent"}` and the email should arrive.

## Build the workflow by hand (n8n Cloud, about 10 minutes)

1. **Webhook** node: method `POST`, path `levi-outreach`, respond "When last node finishes".
2. **Gmail** node (Send a message): To `{{ $json.body.to_email }}`, Subject `{{ $json.body.subject }}`,
   Message `{{ $json.body.body }}`, email type Text. Connect your Gmail credential.
3. **Google Sheets** node (Append row) into a sheet named `Outreach log` with columns
   `outreach_id, candidate_name, subject, approved_by, sent_at` (`sent_at` = `{{ $now }}`).
4. **Telegram** (or Slack) node: message the hiring manager
   "Outreach sent to {{ $json.body.candidate_name }} (approved by {{ $json.body.approved_by }})".
5. Optional follow-up: **Wait** 3 days → **Gmail** "Just following up..." (only if no reply).
6. **Respond to Webhook**: JSON `{"status": "sent"}`.

Activate the workflow, copy the **production** webhook URL into `backend/.env`:

```
N8N_OUTREACH_WEBHOOK_URL=https://<your-workspace>.app.n8n.cloud/webhook/levi-outreach
OUTREACH_ALLOWED_RECIPIENTS=your-test-inbox@example.com
```

Without the URL, approving a draft marks it `approved` but sends nothing, so the demo still works.
Once the workflow is built, export it (⋯ → Download) into this folder as `outreach.json`
so judges can see it in the repo.
