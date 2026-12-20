"use client";

import { useSyncExternalStore } from "react";
import type { RiskLevel } from "@/lib/api";

export interface NavLiveBadges {
  tonightLevel: RiskLevel | null;
  analyticsHighMonth: number | null;
}

const listeners = new Set<() => void>();
let snapshot: NavLiveBadges = { tonightLevel: null, analyticsHighMonth: null };

function emit() {
  snapshot = { ...snapshot };
  for (const fn of listeners) fn();
}

export function publishTonightLevel(level: RiskLevel | null): void {
  if (snapshot.tonightLevel === level) return;
  snapshot = { ...snapshot, tonightLevel: level };
  emit();
}

export function publishAnalyticsHighCount(count: number | null): void {
  if (snapshot.analyticsHighMonth === count) return;
  snapshot = { ...snapshot, analyticsHighMonth: count };
  emit();
}

const SERVER_BADGES: NavLiveBadges = { tonightLevel: null, analyticsHighMonth: null };

export function useNavLiveBadges(): NavLiveBadges {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => snapshot,
    () => SERVER_BADGES
  );
}
