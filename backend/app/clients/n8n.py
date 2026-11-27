"""Hands an approved outreach message to n8n, which sends and logs it.

The agents decide; n8n acts. The webhook workflow is described in automation/README.md.
"""

import httpx

from app.models import OutreachRecord


class N8nNotConfigured(RuntimeError):
    pass


def send_approved_outreach(webhook_url: str | None, rec: OutreachRecord, *, to_email: str | None,
                           approved_by: str, http: httpx.Client | None = None) -> dict:
    if not webhook_url:
        raise N8nNotConfigured("N8N_OUTREACH_WEBHOOK_URL is not set.")
    payload = {
        "outreach_id": rec.id,
        "run_id": rec.run_id,
        "candidate_id": rec.candidate_id,
        "candidate_name": rec.candidate_name,
        # During the hackathon this is always a test inbox, never the real candidate.
        "to_email": to_email,
        "subject": rec.subject,
        "body": rec.body,
        "approved_by": approved_by,
    }
    client = http or httpx.Client(timeout=30)
    resp = client.post(webhook_url, json=payload)
    resp.raise_for_status()
    try:
        return resp.json()
    except ValueError:
        return {"status_code": resp.status_code}
