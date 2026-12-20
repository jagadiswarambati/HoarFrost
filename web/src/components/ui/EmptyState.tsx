import type { ReactNode } from "react";

export function EmptyState({
  title,
  message,
  action,
}: {
  title: string;
  message: string;
  action?: ReactNode;
}) {
  return (
    <section className="card" aria-label={title}>
      <h2 className="section-heading">{title}</h2>
      <p className="muted-text">{message}</p>
      {action}
    </section>
  );
}
