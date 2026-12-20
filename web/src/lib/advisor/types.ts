import type { AdvisorFacts } from "@/lib/api";

export type AdvisorProviderId = "rules" | "ollama";
export type AdvisorLang = "en" | "hi";

export interface AdvisorTurnInput {
  householdId: string;
  question: string;
  lang: AdvisorLang;
  scenario?: string | null;
}

export interface AdvisorTurnResult {
  provider: AdvisorProviderId;
  status: "rules" | "verified" | "fallback";
  text: string;
  facts: AdvisorFacts;
  usedActionIds?: string[];
  reason?: string;
}

export interface AdvisorProvider {
  readonly id: AdvisorProviderId;
  readonly label: string;
  isAvailable(): Promise<boolean>;
  answer(ctx: AdvisorTurnInput): Promise<AdvisorTurnResult>;
}
