import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Hoarfrost — Cold-night action agent",
  description:
    "Designed for farming households in India. Frost risk uses a transparent rule-based heuristic; evening alerts are simulated calls inside this web app.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
