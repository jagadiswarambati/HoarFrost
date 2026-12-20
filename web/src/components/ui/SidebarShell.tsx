"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { DEMO_HOUSEHOLD_PAYLOAD, createHousehold } from "@/lib/api";
import { signOutDemo, useDemoSession } from "@/lib/demoAuth";
import { useNavLiveBadges } from "@/lib/navContext";
import { buildPlaceLabel, saveFarm, useSavedFarms } from "@/lib/savedFarms";
import { ThemeToggle } from "./ThemeToggle";

const SIDEBAR_COLLAPSE_KEY = "hoarfrost.sidebar_collapsed.v1";

function NavIcon({ kind }: { kind: string }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="sidebar-icon"
    >
      {kind === "home" && <path d="M3 10.5 12 3l9 7.5V21h-6v-6H9v6H3z" />}
      {kind === "tonight" && <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />}
      {kind === "analytics" && (
        <>
          <path d="M4 20V10" />
          <path d="M10 20V4" />
          <path d="M16 20v-7" />
          <path d="M22 20H2" />
        </>
      )}
      {kind === "architecture" && (
        <>
          <rect x="3" y="3" width="7" height="7" rx="1" />
          <rect x="14" y="3" width="7" height="7" rx="1" />
          <rect x="8.5" y="14" width="7" height="7" rx="1" />
          <path d="M6.5 10v2h11v-2M12 12v2" />
        </>
      )}
      {kind === "demo" && <path d="M5 12h14M13 5l7 7-7 7" />}
      {kind === "login" && (
        <>
          <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4" />
          <path d="m10 17 5-5-5-5" />
          <path d="M15 12H3" />
        </>
      )}
      {kind === "signup" && (
        <>
          <circle cx="9" cy="7" r="4" />
          <path d="M2 21v-2a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v2" />
          <path d="M19 8v6M16 11h6" />
        </>
      )}
    </svg>
  );
}

function normalizePath(p: string | null): string {
  if (!p) return "/";
  return p.endsWith("/") ? p : `${p}/`;
}

export function SidebarShell({ children, footer }: { children: ReactNode; footer: ReactNode }) {
  const pathname = normalizePath(usePathname());
  const router = useRouter();
  const { farms } = useSavedFarms();
  const session = useDemoSession();
  const { tonightLevel, analyticsHighMonth } = useNavLiveBadges();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [urlHh, setUrlHh] = useState<string>("");

  const sidebarRef = useRef<HTMLElement | null>(null);
  const mobileToggleRef = useRef<HTMLButtonElement | null>(null);
  const wasMobileOpen = useRef(false);

  // Sync URL ?hh= parameter passively without needing useSearchParams in root shell.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const qHh = params.get("hh")?.trim() ?? "";
    const id = window.setTimeout(() => setUrlHh(qHh), 0);
    return () => window.clearTimeout(id);
  }, [pathname]);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(SIDEBAR_COLLAPSE_KEY);
      if (saved === "true") {
        window.setTimeout(() => setCollapsed(true), 0);
      }
    } catch {
      // Ignore storage errors cleanly.
    }
  }, []);

  // Focus management and Escape / focus-trap when mobile drawer opens (<1024 px).
  useEffect(() => {
    if (!mobileOpen) {
      if (wasMobileOpen.current) {
        wasMobileOpen.current = false;
        mobileToggleRef.current?.focus();
      }
      return;
    }
    wasMobileOpen.current = true;
    const aside = sidebarRef.current;
    if (!aside) return;

    const getFocusable = () =>
      Array.from(
        aside.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), select:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )
      ).filter((el) => el.offsetParent !== null || el.getClientRects().length > 0);

    const first = getFocusable()[0];
    first?.focus();

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        setMobileOpen(false);
        return;
      }
      if (e.key === "Tab") {
        const items = getFocusable();
        if (items.length === 0) return;
        const head = items[0];
        const tail = items[items.length - 1];
        if (e.shiftKey && document.activeElement === head) {
          e.preventDefault();
          tail.focus();
        } else if (!e.shiftKey && document.activeElement === tail) {
          e.preventDefault();
          head.focus();
        }
      }
    }

    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen]);

  function toggleCollapse() {
    const next = !collapsed;
    setCollapsed(next);
    try {
      window.localStorage.setItem(SIDEBAR_COLLAPSE_KEY, String(next));
    } catch {
      // Ignore storage errors cleanly.
    }
  }

  async function handleDemoFromNav() {
    if (demoBusy) return;
    setDemoBusy(true);
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      saveFarm({
        id: household_id,
        first_name: DEMO_HOUSEHOLD_PAYLOAD.first_name,
        place_label: buildPlaceLabel(DEMO_HOUSEHOLD_PAYLOAD.lat, DEMO_HOUSEHOLD_PAYLOAD.lon),
      });
      setMobileOpen(false);
      router.push(`/tonight/?hh=${encodeURIComponent(household_id)}`);
    } catch {
      setMobileOpen(false);
      router.push("/tonight/");
    } finally {
      setDemoBusy(false);
    }
  }

  const activeHouseholdId = urlHh || farms[0]?.id || "";
  const hasHousehold = activeHouseholdId.length > 0;
  const tonightHref = hasHousehold
    ? `/tonight/?hh=${encodeURIComponent(activeHouseholdId)}`
    : "/tonight/";
  const analyticsHref = hasHousehold
    ? `/analytics/?hh=${encodeURIComponent(activeHouseholdId)}`
    : "/analytics/";

  return (
    <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      {mobileOpen && (
        <div className="drawer-backdrop" aria-hidden="true" onClick={() => setMobileOpen(false)} />
      )}

      <aside
        id="main-sidebar"
        ref={sidebarRef}
        className={`app-sidebar ${mobileOpen ? "drawer-open" : ""}`}
        aria-label="Sidebar"
      >
        <div className="sidebar-head">
          <button
            type="button"
            className="sidebar-collapse-btn"
            aria-expanded={!collapsed}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={toggleCollapse}
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              {collapsed ? <path d="m9 18 6-6-6-6" /> : <path d="m15 18-6-6 6-6" />}
            </svg>
            <span className={collapsed ? "sr-only" : ""}>
              {collapsed ? "Expand sidebar" : "Collapse sidebar"}
            </span>
          </button>
        </div>

        <nav aria-label="Main" className="sidebar-nav">
          <ul className="sidebar-list">
            <li>
              <Link
                href="/"
                className="sidebar-item"
                title="Home"
                aria-current={pathname === "/" ? "page" : undefined}
                onClick={() => setMobileOpen(false)}
              >
                <NavIcon kind="home" />
                <span className={collapsed ? "sr-only" : "sidebar-label"}>Home</span>
              </Link>
            </li>

            {hasHousehold ? (
              <>
                <li>
                  <Link
                    href={tonightHref}
                    className="sidebar-item"
                    title="Tonight"
                    aria-current={pathname === "/tonight/" ? "page" : undefined}
                    onClick={() => setMobileOpen(false)}
                  >
                    <NavIcon kind="tonight" />
                    <span className={collapsed ? "sr-only" : "sidebar-label"}>Tonight</span>
                    {!collapsed && tonightLevel && (
                      <span className="sidebar-tag">{tonightLevel}</span>
                    )}
                  </Link>
                </li>
                <li>
                  <Link
                    href={analyticsHref}
                    className="sidebar-item"
                    title="Analytics"
                    aria-current={
                      pathname === "/analytics/" || pathname === "/trends/" ? "page" : undefined
                    }
                    onClick={() => setMobileOpen(false)}
                  >
                    <NavIcon kind="analytics" />
                    <span className={collapsed ? "sr-only" : "sidebar-label"}>Analytics</span>
                    {!collapsed && analyticsHighMonth !== null && (
                      <span className="sidebar-tag">{analyticsHighMonth}</span>
                    )}
                  </Link>
                </li>
              </>
            ) : (
              <li>
                <button
                  type="button"
                  className="sidebar-item sidebar-item-btn"
                  title="Try the demo"
                  disabled={demoBusy}
                  onClick={() => void handleDemoFromNav()}
                >
                  <NavIcon kind="demo" />
                  <span className={collapsed ? "sr-only" : "sidebar-label"}>
                    {demoBusy ? "Starting…" : "Try the demo"}
                  </span>
                </button>
              </li>
            )}

            <li>
              <Link
                href="/architecture/"
                className="sidebar-item"
                title="Architecture"
                aria-current={pathname === "/architecture/" ? "page" : undefined}
                onClick={() => setMobileOpen(false)}
              >
                <NavIcon kind="architecture" />
                <span className={collapsed ? "sr-only" : "sidebar-label"}>Architecture</span>
              </Link>
            </li>
          </ul>

          <hr className="sidebar-divider" />

          <ul className="sidebar-list">
            {session ? (
              <>
                <li className="sidebar-user" aria-label={`Signed in as ${session.name}`}>
                  <span className={collapsed ? "sr-only" : "sidebar-label"}>
                    Hi, {session.name}
                  </span>
                </li>
                <li>
                  <button
                    type="button"
                    className="sidebar-item sidebar-item-btn"
                    title="Log out"
                    onClick={() => {
                      signOutDemo();
                      setMobileOpen(false);
                    }}
                  >
                    <NavIcon kind="login" />
                    <span className={collapsed ? "sr-only" : "sidebar-label"}>Log out</span>
                  </button>
                </li>
              </>
            ) : (
              <>
                <li>
                  <Link
                    href="/login/"
                    className="sidebar-item"
                    title="Log in"
                    aria-current={pathname === "/login/" ? "page" : undefined}
                    onClick={() => setMobileOpen(false)}
                  >
                    <NavIcon kind="login" />
                    <span className={collapsed ? "sr-only" : "sidebar-label"}>Log in</span>
                  </Link>
                </li>
                <li>
                  <Link
                    href="/signup/"
                    className="sidebar-item"
                    title="Sign up"
                    aria-current={pathname === "/signup/" ? "page" : undefined}
                    onClick={() => setMobileOpen(false)}
                  >
                    <NavIcon kind="signup" />
                    <span className={collapsed ? "sr-only" : "sidebar-label"}>Sign up</span>
                  </Link>
                </li>
              </>
            )}
          </ul>
        </nav>

        <div className="sidebar-foot">
          <ThemeToggle compact={collapsed} />
        </div>
      </aside>

      <div className="app-column">
        <header className="site-topbar">
          <div className="site-topbar-inner">
            <div className="topbar-left">
              <button
                ref={mobileToggleRef}
                type="button"
                className="topbar-drawer-btn"
                aria-expanded={mobileOpen}
                aria-controls="main-sidebar"
                onClick={() => setMobileOpen((prev) => !prev)}
              >
                <svg
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M3 6h18M3 12h18M3 18h18" />
                </svg>
                <span className="topbar-drawer-label">{mobileOpen ? "Close menu" : "Menu"}</span>
              </button>

              <Link href="/" className="wordmark">
                Hoarfrost
              </Link>
            </div>

            <ThemeToggle />
          </div>
        </header>

        <main id="main-content" className="site-main">
          {children}
        </main>

        {footer}
      </div>
    </div>
  );
}
