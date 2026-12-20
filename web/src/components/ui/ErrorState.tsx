import type { ReactNode } from "react";

export function ErrorState({
  title = "Something went wrong",
  message,
  requestId,
  action,
}: {
  title?: string;
  message: string;
  requestId?: string;
  action?: ReactNode;
}) {
  return (
    <section className="error-box" role="alert">
      <h2 className="section-heading">{title}</h2>
      <p>{message}</p>
      {requestId && (
        <p className="muted-text">
          Request ID: <code>{requestId}</code>
        </p>
      )}
      {action}
    </section>
  );
}
