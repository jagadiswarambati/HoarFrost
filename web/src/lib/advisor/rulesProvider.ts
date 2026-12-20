import { getAdvisorContext } from "@/lib/api";
import type { AdvisorProvider, AdvisorTurnInput, AdvisorTurnResult } from "./types";

export const rulesProvider: AdvisorProvider = {
  id: "rules",
  label: "Built-in rules",
  async isAvailable(): Promise<boolean> {
    return true;
  },
  async answer(ctx: AdvisorTurnInput): Promise<AdvisorTurnResult> {
    const context = await getAdvisorContext({
      household_id: ctx.householdId,
      question: ctx.question,
      lang: ctx.lang,
      scenario: ctx.scenario,
    });
    return {
      provider: "rules",
      status: "rules",
      text: context.rules_answer,
      facts: context.facts,
    };
  },
};
