"use client";

import { useState } from "react";
import { Toast } from "@/components/ui/Toast";
import { ApiError, confirmAction, type CallAction } from "@/lib/api";

interface ActionChecklistProps {
  householdId: string;
  initialActions: CallAction[];
}

export function ActionChecklist({ householdId, initialActions }: ActionChecklistProps) {
  const [actions, setActions] = useState<CallAction[]>(initialActions);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [liveMessage, setLiveMessage] = useState("");

  const total = actions.length;
  const doneCount = actions.filter((a) => a.status === "done").length;
  const skippedCount = actions.filter((a) => a.status === "skipped").length;
  const settledCount = doneCount + skippedCount;
  const progressPct = total > 0 ? Math.round((doneCount / total) * 100) : 0;
  const radius = 20;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - progressPct / 100);

  async function handleConfirm(actionId: string, target: "done" | "skipped") {
    const previous = actions;
    setError(null);
    setSavingId(actionId);
    setActions((curr) =>
      curr.map((item) => (item.action_id === actionId ? { ...item, status: target } : item))
    );
    try {
      const resp = await confirmAction(householdId, actionId, target);
      setActions((curr) =>
        curr.map((item) => (item.action_id === actionId ? { ...item, status: resp.status } : item))
      );
      setLiveMessage("Saved");
    } catch (err) {
      setActions(previous);
      const message =
        err instanceof ApiError
          ? err.message
          : "Could not save your action update. Please try again.";
      setError(message);
      setLiveMessage(message);
    } finally {
      setSavingId(null);
    }
  }

  return (
    <div className="transcript-block">
      <div className="checklist-header">
        <svg
          className="progress-ring"
          width="52"
          height="52"
          viewBox="0 0 52 52"
          aria-hidden="true"
        >
          <circle cx="26" cy="26" r={radius} fill="none" stroke="#1b2a44" strokeWidth="6" />
          <circle
            cx="26"
            cy="26"
            r={radius}
            fill="none"
            stroke="#5ee28a"
            strokeWidth="6"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            strokeLinecap="round"
            transform="rotate(-90 26 26)"
          />
        </svg>
        <div>
          <p className="transcript-label" style={{ marginBottom: "0.2rem" }}>
            Suggested actions before dark
          </p>
          <p className="lead" style={{ marginBottom: 0 }}>
            <strong>
              {doneCount} of {total} actions done
            </strong>
            {skippedCount > 0 ? ` (${skippedCount} skipped)` : ""}
          </p>
        </div>
      </div>

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveMessage}
      </div>

      {error && <Toast tone="high">{error}</Toast>}

      {total > 0 && settledCount === total && (
        <Toast tone="low">All listed evening steps have been recorded for tonight.</Toast>
      )}

      <ol className="action-cards">
        {actions.map((action) => {
          const isSaving = savingId === action.action_id;
          const isDone = action.status === "done";
          const isSkipped = action.status === "skipped";
          return (
            <li key={action.action_id} className="action-card">
              <div className="action-card-body">
                <span className="action-icon" aria-hidden="true">
                  {isDone ? "✓" : isSkipped ? "–" : action.rank}
                </span>
                <div>
                  <p lang="hi" className="module-action-text">
                    {action.text_hi}
                  </p>
                  <p lang="en" className="module-action-sub">
                    {action.text_en}
                    {action.status !== "pending" ? ` — Status: ${action.status}` : ""}
                  </p>
                </div>
              </div>
              <div className="badge-row" style={{ marginBottom: 0 }}>
                <button
                  type="button"
                  className={isDone ? "btn btn-primary" : "btn btn-secondary"}
                  aria-pressed={isDone}
                  aria-busy={isSaving}
                  onClick={() => handleConfirm(action.action_id, "done")}
                >
                  <span lang="en">Done</span> / <span lang="hi">हो गया</span>
                </button>
                <button
                  type="button"
                  className={isSkipped ? "btn btn-primary" : "btn btn-secondary"}
                  aria-pressed={isSkipped}
                  aria-busy={isSaving}
                  onClick={() => handleConfirm(action.action_id, "skipped")}
                >
                  <span lang="en">Skip</span> / <span lang="hi">छोड़ा</span>
                </button>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
