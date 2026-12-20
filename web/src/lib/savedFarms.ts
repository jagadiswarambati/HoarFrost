"use client";

import { useSyncExternalStore } from "react";

export const SAVED_FARMS_KEY = "hoarfrost.farms.v1";

/**
 * Strictly data-minimised device record (F6a, Security pillar).
 * Never store coordinates, crop lists, phone numbers, or auth tokens here.
 */
export interface SavedFarm {
  id: string;
  first_name: string;
  place_label: string;
  last_opened: string;
}

export interface SavedFarmsSnapshot {
  farms: SavedFarm[];
  storageFallback: boolean;
}

const listeners = new Set<() => void>();
let memoryFarms: SavedFarm[] = [];
let storageFallback = false;
let initialized = false;
let cachedSnapshot: SavedFarmsSnapshot = { farms: [], storageFallback: false };

function emit() {
  cachedSnapshot = { farms: [...memoryFarms], storageFallback };
  for (const listener of listeners) {
    listener();
  }
}

function cleanLabel(raw: string, maxLen = 40): string {
  const withoutCtrl = Array.from(raw)
    .filter((ch) => ch.charCodeAt(0) >= 32 && ch.charCodeAt(0) !== 127)
    .join("");
  return withoutCtrl.replace(/\s+/g, " ").trim().slice(0, maxLen);
}

function isValidFarm(value: unknown): value is SavedFarm {
  if (!value || typeof value !== "object") return false;
  const obj = value as Record<string, unknown>;
  return (
    typeof obj.id === "string" &&
    obj.id.length > 0 &&
    typeof obj.first_name === "string" &&
    typeof obj.place_label === "string" &&
    typeof obj.last_opened === "string"
  );
}

function sanitizeFarm(item: SavedFarm): SavedFarm {
  // Enforce exact 4-key allowlist so extra fields can never leak into localStorage.
  return {
    id: item.id,
    first_name: cleanLabel(item.first_name) || "Farm",
    place_label: cleanLabel(item.place_label, 60) || "Saved location",
    last_opened: item.last_opened,
  };
}

function readFromStorage(): SavedFarm[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(SAVED_FARMS_KEY);
    storageFallback = false;
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(isValidFarm).map(sanitizeFarm);
  } catch {
    storageFallback = true;
    return [...memoryFarms];
  }
}

function writeToStorage(farms: SavedFarm[]): void {
  memoryFarms = farms.map(sanitizeFarm);
  if (typeof window === "undefined") {
    emit();
    return;
  }
  try {
    if (memoryFarms.length === 0) {
      window.localStorage.removeItem(SAVED_FARMS_KEY);
    } else {
      window.localStorage.setItem(SAVED_FARMS_KEY, JSON.stringify(memoryFarms));
    }
    storageFallback = false;
  } catch {
    // E69: keep working in memory when browser storage is blocked or full.
    storageFallback = true;
  }
  emit();
}

export function loadSavedFarms(): SavedFarm[] {
  if (!initialized) {
    memoryFarms = readFromStorage();
    cachedSnapshot = { farms: [...memoryFarms], storageFallback };
    initialized = true;
  }
  return [...memoryFarms];
}

export function buildPlaceLabel(lat: number, lon: number): string {
  if (Math.abs(lat - 28.3) < 0.05 && Math.abs(lon - 74.96) < 0.05) {
    return "Demo location (Churu area)";
  }
  const ns = lat >= 0 ? "N" : "S";
  const ew = lon >= 0 ? "E" : "W";
  return `${Math.abs(lat).toFixed(2)}° ${ns}, ${Math.abs(lon).toFixed(2)}° ${ew}`;
}

export function saveFarm(entry: { id: string; first_name: string; place_label: string }): void {
  loadSavedFarms();
  const nowIso = new Date().toISOString();
  const existing = memoryFarms.find((f) => f.id === entry.id);
  const nextItem: SavedFarm = sanitizeFarm({
    id: entry.id,
    first_name: existing?.first_name ?? entry.first_name,
    place_label: existing?.place_label ?? entry.place_label,
    last_opened: nowIso,
  });
  const rest = memoryFarms.filter((f) => f.id !== entry.id);
  writeToStorage([nextItem, ...rest]);
}

export function renameFarm(id: string, newName: string): void {
  loadSavedFarms();
  const cleaned = cleanLabel(newName);
  if (!cleaned) return;
  const next = memoryFarms.map((f) => (f.id === id ? { ...f, first_name: cleaned } : f));
  writeToStorage(next);
}

export function forgetFarm(id: string): void {
  loadSavedFarms();
  writeToStorage(memoryFarms.filter((f) => f.id !== id));
}

export function forgetAllFarms(): void {
  memoryFarms = [];
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(SAVED_FARMS_KEY);
      storageFallback = false;
    } catch {
      storageFallback = true;
    }
  }
  initialized = true;
  emit();
}

/** Test helper to reset module-level cache between unit tests. */
export function _resetSavedFarmsCacheForTests(): void {
  memoryFarms = [];
  storageFallback = false;
  initialized = false;
  cachedSnapshot = { farms: [], storageFallback: false };
}

const SERVER_SNAPSHOT: SavedFarmsSnapshot = { farms: [], storageFallback: false };

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function getClientSnapshot(): SavedFarmsSnapshot {
  loadSavedFarms();
  return cachedSnapshot;
}

export function useSavedFarms(): SavedFarmsSnapshot {
  return useSyncExternalStore(subscribe, getClientSnapshot, () => SERVER_SNAPSHOT);
}
