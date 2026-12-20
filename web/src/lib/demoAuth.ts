"use client";

import { useSyncExternalStore } from "react";

export const DEMO_AUTH_KEY = "hoarfrost.demo_auth.v1";

/**
 * Demo-mode account session (D3, PROMPT_POLISH 3.5).
 * Stores ONLY {name, signedInAt}; NEVER stores passwords or emails.
 */
export interface DemoSession {
  name: string;
  signedInAt: string;
}

const listeners = new Set<() => void>();
let memorySession: DemoSession | null = null;
let initialized = false;
let cachedSession: DemoSession | null = null;

function emit() {
  cachedSession = memorySession ? { ...memorySession } : null;
  for (const fn of listeners) {
    fn();
  }
}

function cleanName(raw: string): string {
  const withoutCtrl = Array.from(raw)
    .filter((ch) => ch.charCodeAt(0) >= 32 && ch.charCodeAt(0) !== 127)
    .join("");
  return withoutCtrl.replace(/\s+/g, " ").trim().slice(0, 40) || "Guest";
}

function readFromStorage(): DemoSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(DEMO_AUTH_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as unknown;
    if (!parsed || typeof parsed !== "object") return null;
    const obj = parsed as Record<string, unknown>;
    if (typeof obj.name !== "string" || typeof obj.signedInAt !== "string") return null;
    return { name: cleanName(obj.name), signedInAt: obj.signedInAt };
  } catch {
    return memorySession;
  }
}

export function loadDemoSession(): DemoSession | null {
  if (!initialized) {
    memorySession = readFromStorage();
    cachedSession = memorySession ? { ...memorySession } : null;
    initialized = true;
  }
  return cachedSession;
}

export function signInDemo(rawName: string): DemoSession {
  const session: DemoSession = {
    name: cleanName(rawName),
    signedInAt: new Date().toISOString(),
  };
  memorySession = session;
  initialized = true;
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(DEMO_AUTH_KEY, JSON.stringify(session));
    } catch {
      // Fall back cleanly to in-memory session if localStorage fails.
    }
  }
  emit();
  return session;
}

export function signOutDemo(): void {
  memorySession = null;
  initialized = true;
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(DEMO_AUTH_KEY);
    } catch {
      // Ignore storage errors cleanly.
    }
  }
  emit();
}

export function _resetDemoAuthForTests(): void {
  memorySession = null;
  initialized = false;
  cachedSession = null;
}

function subscribe(cb: () => void): () => void {
  listeners.add(cb);
  return () => {
    listeners.delete(cb);
  };
}

export function useDemoSession(): DemoSession | null {
  return useSyncExternalStore(
    subscribe,
    () => loadDemoSession(),
    () => null
  );
}
