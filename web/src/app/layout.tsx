import type { Metadata } from "next";
import { Noto_Sans_Devanagari } from "next/font/google";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

const notoDevanagari = Noto_Sans_Devanagari({
  subsets: ["devanagari", "latin"],
  weight: ["400", "600", "700"],
  display: "swap",
  variable: "--font-noto-devanagari",
});

export const metadata: Metadata = {
  title: "Hoarfrost — Cold-night action agent",
  description:
    "Designed for farming households in India. Frost risk uses a transparent rule-based heuristic; evening alerts are simulated calls inside this web app.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={notoDevanagari.variable}>
      <body>
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <header className="site-header">
          <div className="site-header-inner">
            <Link href="/" className="brand-link">
              <span aria-hidden="true">❄</span>
              <span>Hoarfrost</span>
            </Link>
            <nav aria-label="Primary" className="site-nav">
              <Link href="/" className="nav-link">
                Home
              </Link>
            </nav>
          </div>
        </header>
        <main id="main-content" className="site-main">
          {children}
        </main>
        <footer className="site-footer">
          <div className="site-footer-inner">
            <p>
              Hoarfrost uses a transparent rule-based heuristic, not a validated agronomic model.
              Evening voice alerts are simulated calls inside this web app, not real telephony.{" "}
              <Link href="/architecture/">How it works</Link>
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
