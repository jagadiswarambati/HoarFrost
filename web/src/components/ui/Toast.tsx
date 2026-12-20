import type { ReactNode } from "react";

export function Toast({
  tone = "frost",
  children,
}: {
  tone?: "frost" | "low" | "watch" | "high";
  children: ReactNode;
}) {
  const cls =
    tone === "low"
      ? "toast toast-low"
      : tone === "watch"
        ? "toast toast-watch"
        : tone === "high"
          ? "toast toast-high"
          : "toast";
  return (
    <div
      className={cls}
      role={tone === "high" ? "alert" : "status"}
      aria-live={tone === "high" ? "assertive" : "polite"}
    >
      {children}
    </div>
  );
}
