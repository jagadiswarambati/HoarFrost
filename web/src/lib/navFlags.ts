export interface NavItem {
  key: "home" | "tonight" | "farms" | "trends" | "advisor" | "architecture" | "signin";
  label: string;
  href: string;
  enabled: boolean;
}

/**
 * Single flag list controlling which navigation links appear in NavBar.
 * Links to pages not yet built stay false until their layer lands (F0).
 */
export const NAV_ITEMS: readonly NavItem[] = [
  { key: "home", label: "Home", href: "/", enabled: true },
  { key: "tonight", label: "Tonight", href: "/tonight/", enabled: true },
  { key: "farms", label: "My farms", href: "/farms/", enabled: true },
  { key: "trends", label: "Trends", href: "/trends/", enabled: true },
  { key: "advisor", label: "Advisor", href: "/advisor/", enabled: true },
  { key: "architecture", label: "How it works", href: "/architecture/", enabled: true },
  { key: "signin", label: "Sign in", href: "/signin/", enabled: false },
];
