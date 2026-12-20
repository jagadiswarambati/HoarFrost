import type { Metadata, Viewport } from "next";
import { Inter, Noto_Sans_Devanagari, Source_Serif_4 } from "next/font/google";
import type { ReactNode } from "react";
import { ServiceWorkerRegister } from "@/components/ServiceWorkerRegister";
import { Footer } from "@/components/ui/Footer";
import { SidebarShell } from "@/components/ui/SidebarShell";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "600", "700"],
  display: "swap",
  variable: "--font-inter",
});

const sourceSerif = Source_Serif_4({
  subsets: ["latin"],
  weight: ["600", "700"],
  display: "swap",
  variable: "--font-serif",
});

const notoDevanagari = Noto_Sans_Devanagari({
  subsets: ["devanagari", "latin"],
  weight: ["400", "600", "700"],
  display: "swap",
  variable: "--font-noto-devanagari",
});

export const metadata: Metadata = {
  title: "Hoarfrost — Cold-night frost risk and actions",
  description:
    "Cold-night frost action agent for farming households in India. Transparent rule-based heuristic and simulated voice calls.",
  manifest: "/manifest.webmanifest",
};

export const viewport: Viewport = {
  themeColor: "#14181B",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      data-theme="dark"
      suppressHydrationWarning
      className={`${inter.variable} ${sourceSerif.variable} ${notoDevanagari.variable}`}
    >
      <head>
        {/* Synchronous static theme initializer avoids dangerouslySetInnerHTML (RULES S-11). */}
        {/* eslint-disable-next-line @next/next/no-sync-scripts */}
        <script src="/theme-init.js" />
      </head>
      <body>
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <noscript>
          <div className="noscript-banner" role="alert">
            JavaScript is disabled. Hoarfrost needs JavaScript to load weather data and play the
            simulated Hindi voice alert. Enable JavaScript and reload this page.
          </div>
        </noscript>
        <SidebarShell footer={<Footer />}>{children}</SidebarShell>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}
