export interface NavItem {
  key: "home" | "tonight" | "analytics" | "architecture" | "login" | "signup";
  label: string;
  href: string;
  enabled: boolean;
}

/**
 * Navigation manifest used by SidebarShell (PROMPT_POLISH D2, D6, 3.9).
 * "How it works" is removed everywhere; /architecture/ stays as "Architecture".
 */
export const NAV_ITEMS: readonly NavItem[] = [
  { key: "home", label: "Home", href: "/", enabled: true },
  { key: "tonight", label: "Tonight", href: "/tonight/", enabled: true },
  { key: "analytics", label: "Analytics", href: "/analytics/", enabled: true },
  { key: "architecture", label: "Architecture", href: "/architecture/", enabled: true },
  { key: "login", label: "Log in", href: "/login/", enabled: true },
  { key: "signup", label: "Sign up", href: "/signup/", enabled: true },
];
