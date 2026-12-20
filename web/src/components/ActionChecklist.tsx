"use client";

import { useState } from "react";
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

  const doneCount = actions.filter((a) => a.status === "done").length;
  const skippedCount = actions.filter((a) => a.status === "skipped").length;

  async function handleConfirm(actionId: string, target: "done" | "skipped") {
    const previous = actions;
    setError(null);
    setSavingId(actionId);
    // Optimistic update while keeping focus on the pressed button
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
      // Roll back optimistic state on error or 409 invalid_transition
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
      <p className="transcript-label">Suggested actions before dark</p>
      <p className="lead" style={{ marginBottom: "0.75rem" }}>
        <strong>
          {doneCount} of {actions.length} actions done
        </strong>
        {skippedCount > 0 ? ` (${skippedCount} skipped)` : ""}
      </p>

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveMessage}
      </div>

      {error && (
        <p className="error-box" role="alert">
          {error}
        </p>
      )}

      <ol className="actions-list">
        {actions.map((action) => {
          const isSaving = savingId === action.action_id;
          const isDone = action.status === "done";
          const isSkipped = action.status === "skipped";
          return (
            <li key={action.action_id} style={{ marginBottom: "1rem" }}>
              <p style={{ margin: "0 0 0.4rem" }}>
                <span lang="hi">{action.text_hi}</span> <span lang="en">({action.text_en})</span>
                {action.status !== "pending" && <span> — Status: {action.status}</span>}
              </p>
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
