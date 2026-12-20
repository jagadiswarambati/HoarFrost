import { getAdvisorContext, verifyAdvisorOutput } from "@/lib/api";
import type { AdvisorProvider, AdvisorTurnInput, AdvisorTurnResult } from "./types";

export const DEFAULT_OLLAMA_URL = "http://localhost:11434";
export const OLLAMA_MODEL_STORAGE_KEY = "hoarfrost_ollama_model";
export const OLLAMA_TIMEOUT_MS = 60_000;

export const REASON_LABELS: Record<string, string> = {
  invalid_json: "The model did not return valid JSON.",
  invalid_schema: "The model response was missing required fields.",
  empty_output: "The model returned an empty reply.",
  empty_text: "The model returned empty answer text.",
  oversize_output: "The model response was too large.",
  text_too_long: "The model answer exceeded the length limit.",
  invalid_action_id: "The model referenced an action outside the allowed list.",
  invalid_number: "The model included a number not present in the forecast facts.",
  banned_term: "The model mentioned a dose, chemical, or disallowed term.",
  not_hindi: "The model did not reply in Devanagari Hindi.",
  timeout: "The local model took longer than 60 seconds and timed out.",
  unreachable: "Could not reach Ollama at the configured localhost URL.",
};

export function describeVerifyReason(reason: string | undefined): string {
  if (!reason) return "The model answer did not pass safety checks.";
  return REASON_LABELS[reason] ?? `Verification failed (${reason}).`;
}

/**
 * Validate that the editable Ollama base URL points strictly to localhost or 127.0.0.1
 * (never a remote host, no embedded credentials, no path/query/hash).
 */
export function validateOllamaBaseUrl(raw: string): string {
  const trimmed = raw.trim().replace(/\/+$/, "");
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    throw new Error("Enter a valid localhost URL such as http://localhost:11434.");
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error("Ollama URL must use http:// or https://.");
  }
  if (parsed.hostname !== "localhost" && parsed.hostname !== "127.0.0.1") {
    throw new Error("Ollama URL must point to localhost or 127.0.0.1 only.");
  }
  if (parsed.username || parsed.password || parsed.search || parsed.hash) {
    throw new Error("Ollama URL must not include credentials, query parameters, or fragments.");
  }
  if (parsed.pathname && parsed.pathname !== "/") {
    throw new Error("Use the base URL only (for example http://localhost:11434).");
  }
  return parsed.origin;
}

/**
 * Build copyable PowerShell setup commands listing exact origins (never '*', FR-8).
 */
export function buildOllamaSetupCommands(siteOrigin: string): string {
  const origins =
    siteOrigin && siteOrigin !== "http://localhost:3000"
      ? `${siteOrigin},http://localhost:3000`
      : "http://localhost:3000";
  return [
    `setx OLLAMA_ORIGINS "${origins}"`,
    "# Close PowerShell, quit Ollama from the system tray, start Ollama again",
    "ollama list",
    `curl.exe -i -H "Origin: ${siteOrigin || "http://localhost:3000"}" http://localhost:11434/api/tags`,
  ].join("\n");
}

function loopbackInit(init: RequestInit): RequestInit {
  // Chrome Local Network Access draft option; ignored by browsers without support.
  return {
    ...init,
    targetAddressSpace: "loopback",
  } as RequestInit;
}

export async function fetchOllamaModels(
  baseUrl: string,
  fetchImpl: typeof fetch = fetch
): Promise<string[]> {
  const safeBase = validateOllamaBaseUrl(baseUrl);
  let response: Response;
  try {
    response = await fetchImpl(`${safeBase}/api/tags`, loopbackInit({ method: "GET" }));
  } catch (err) {
    const detail = err instanceof Error ? err.message : String(err);
    throw new Error(
      `Ollama is not reachable (${detail}). Either Ollama is not running, this site origin is not allowed in OLLAMA_ORIGINS, or Chrome blocked local network access.`
    );
  }
  if (!response.ok) {
    throw new Error(
      `Ollama returned HTTP ${response.status} from /api/tags. Check that Ollama is running and allows this site origin.`
    );
  }
  const data = (await response.json()) as { models?: Array<{ name?: unknown }> };
  const names = (data.models ?? [])
    .map((m) => (typeof m.name === "string" ? m.name.trim() : ""))
    .filter((name) => name.length > 0);
  if (names.length === 0) {
    throw new Error("Ollama is running, but no models were found. Pull a model with ollama pull.");
  }
  return names;
}

export interface OllamaProviderOptions {
  getBaseUrl: () => string;
  getModel: () => string | null;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}

export function createOllamaProvider(opts: OllamaProviderOptions): AdvisorProvider {
  const fetchImpl = opts.fetchImpl ?? fetch;
  const timeoutMs = opts.timeoutMs ?? OLLAMA_TIMEOUT_MS;

  return {
    id: "ollama",
    label: "My local AI (Ollama)",
    async isAvailable(): Promise<boolean> {
      // FR-7: never probe localhost automatically.
      return Boolean(opts.getModel());
    },
    async answer(ctx: AdvisorTurnInput): Promise<AdvisorTurnResult> {
      const context = await getAdvisorContext({
        household_id: ctx.householdId,
        question: ctx.question,
        lang: ctx.lang,
        scenario: ctx.scenario,
      });

      const model = opts.getModel();
      if (!model) {
        return {
          provider: "ollama",
          status: "fallback",
          text: context.rules_answer,
          facts: context.facts,
          reason: "Select a local Ollama model first.",
        };
      }

      let safeBase: string;
      try {
        safeBase = validateOllamaBaseUrl(opts.getBaseUrl());
      } catch (err) {
        return {
          provider: "ollama",
          status: "fallback",
          text: context.rules_answer,
          facts: context.facts,
          reason: err instanceof Error ? err.message : describeVerifyReason("unreachable"),
        };
      }

      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      let rawOutput = "";

      try {
        const res = await fetchImpl(
          `${safeBase}/api/chat`,
          loopbackInit({
            method: "POST",
            headers: { "content-type": "application/json" },
            signal: controller.signal,
            body: JSON.stringify({
              model,
              messages: [
                { role: "system", content: context.system_prompt },
                { role: "user", content: context.user_message },
              ],
              stream: false,
              format: "json",
              options: { temperature: 0.2 },
            }),
          })
        );
        if (!res.ok) {
          return {
            provider: "ollama",
            status: "fallback",
            text: context.rules_answer,
            facts: context.facts,
            reason: `Ollama returned HTTP ${res.status}.`,
          };
        }
        const chatJson = (await res.json()) as { message?: { content?: unknown } };
        rawOutput = typeof chatJson.message?.content === "string" ? chatJson.message.content : "";
      } catch (err) {
        const isAbort = err instanceof Error && err.name === "AbortError";
        return {
          provider: "ollama",
          status: "fallback",
          text: context.rules_answer,
          facts: context.facts,
          reason: describeVerifyReason(isAbort ? "timeout" : "unreachable"),
        };
      } finally {
        clearTimeout(timer);
      }

      if (!rawOutput.trim()) {
        return {
          provider: "ollama",
          status: "fallback",
          text: context.rules_answer,
          facts: context.facts,
          reason: describeVerifyReason("empty_output"),
        };
      }

      const verified = await verifyAdvisorOutput({
        household_id: ctx.householdId,
        context_id: context.context_id,
        model_output: rawOutput,
      });

      if (verified.verified) {
        return {
          provider: "ollama",
          status: "verified",
          text: verified.text,
          facts: context.facts,
          usedActionIds: verified.used_action_ids,
        };
      }

      return {
        provider: "ollama",
        status: "fallback",
        text: verified.fallback_text,
        facts: context.facts,
        reason: describeVerifyReason(verified.reason),
      };
    },
  };
}
