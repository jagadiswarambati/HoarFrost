import type { ReactNode } from "react";

export function Chip({
  children,
  tone = "default",
}: {
  children: ReactNode;
  tone?: "default" | "frost";
}) {
  return <span className={tone === "frost" ? "chip chip-frost" : "chip"}>{children}</span>;
}
