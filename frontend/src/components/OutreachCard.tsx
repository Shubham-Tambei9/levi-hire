"use client";

import { useState, useSyncExternalStore } from "react";
import { Ban, Check, Send } from "lucide-react";
import { api, type OutreachRecord } from "@/lib/api";
import { Button, Eyebrow, OutreachStatusChip, Panel, Spinner } from "@/components/ui";

const APPROVER_KEY = "levihire.approver";
const noopSubscribe = () => () => {};

function readApprover(): string {
  try {
    return localStorage.getItem(APPROVER_KEY) ?? "";
  } catch {
    return "";
  }
}

const field =
  "w-full rounded-xl border border-line bg-white/[0.03] px-3.5 py-2.5 text-sm text-fg placeholder:text-faint focus:border-violet-400/60 focus:outline-none focus:ring-4 focus:ring-violet-500/15 disabled:opacity-60";

export function OutreachCard({
  rec, defaultRecipient, onChange,
}: {
  rec: OutreachRecord;
  defaultRecipient: string;
  onChange: (r: OutreachRecord) => void;
}) {
  const [subject, setSubject] = useState(rec.subject);
  const [body, setBody] = useState(rec.body);
  // `null` = not edited yet: fall back to the allow-listed inbox / remembered name.
  const [toInput, setTo] = useState<string | null>(null);
  const [approverInput, setApprover] = useState<string | null>(null);
  const storedApprover = useSyncExternalStore(noopSubscribe, readApprover, () => "");
  const to = toInput ?? defaultRecipient;
  const approver = approverInput ?? storedApprover;
  const [busy, setBusy] = useState<null | "save" | "approve" | "reject">(null);
  const [error, setError] = useState<string | null>(null);
  const pending = rec.status === "pending_approval";
  const dirty = subject !== rec.subject || body !== rec.body;

  async function act(kind: "save" | "approve" | "reject") {
    setBusy(kind);
    setError(null);
    try {
      let updated: OutreachRecord;
      if (kind === "reject") {
        updated = await api.rejectOutreach(rec.id);
      } else {
        updated = dirty ? await api.editOutreach(rec.id, subject, body) : rec;
        if (kind === "approve") {
          if (!approver.trim()) throw new Error("Add your name so the approval is recorded.");
          try {
            localStorage.setItem(APPROVER_KEY, approver.trim());
          } catch {
            /* storage unavailable: fine */
          }
          updated = await api.approveOutreach(rec.id, to.trim(), approver.trim());
        }
      }
      onChange(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Panel className={pending ? "ring-gradient p-6" : "p-6"}>
      <div className="mb-4 flex items-center justify-between gap-3">
        <Eyebrow>Outreach draft</Eyebrow>
        <OutreachStatusChip status={rec.status} />
      </div>
      <div className="space-y-3">
        <input aria-label="Subject" value={subject} disabled={!pending} onChange={(e) => setSubject(e.target.value)} className={`${field} font-medium`} />
        <textarea aria-label="Message" value={body} disabled={!pending} onChange={(e) => setBody(e.target.value)} rows={8} className={`${field} resize-y leading-relaxed`} />
        {pending ? (
          <>
            <div className="grid gap-3 sm:grid-cols-2">
              <input aria-label="Send to" value={to} onChange={(e) => setTo(e.target.value)} placeholder="Test inbox" className={field} />
              <input aria-label="Approved by" value={approver} onChange={(e) => setApprover(e.target.value)} placeholder="Your name" className={field} />
            </div>
            {error && <p className="rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{error}</p>}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">Allow-listed test inboxes only</p>
              <div className="flex gap-2">
                <Button variant="danger" onClick={() => act("reject")} disabled={!!busy}>
                  {busy === "reject" ? <Spinner /> : <Ban className="h-4 w-4" />} Reject
                </Button>
                {dirty && (
                  <Button variant="secondary" onClick={() => act("save")} disabled={!!busy}>
                    {busy === "save" ? <Spinner /> : <Check className="h-4 w-4" />} Save
                  </Button>
                )}
                <Button onClick={() => act("approve")} disabled={!!busy || !to.trim()}>
                  {busy === "approve" ? <Spinner /> : <Send className="h-4 w-4" />} Approve & send
                </Button>
              </div>
            </div>
          </>
        ) : (
          rec.note && <p className="rounded-xl bg-white/[0.04] px-3.5 py-2.5 text-sm text-muted">{rec.note}</p>
        )}
      </div>
    </Panel>
  );
}
