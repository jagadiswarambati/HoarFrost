import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  buildOllamaSetupCommands,
  createOllamaProvider,
  fetchOllamaModels,
  validateOllamaBaseUrl,
} from "./ollamaProvider";
import * as api from "@/lib/api";

const MOCK_CTX: api.AdvisorContextResponse = {
  context_id: "ctx-1",
  system_prompt: "system prompt",
  user_message: "<untrusted_question>Should I irrigate?</untrusted_question>",
  facts: {
    level: "HIGH",
    data_source: "replay",
    min_temp_c: 2.0,
    ground_temp_c: -1.0,
    cloud_pct: 5.0,
    wind_ms: 0.5,
    dew_point_c: -1.0,
    threshold_c: 1.0,
    margin_c: -2.0,
    summary_line: "risk level HIGH, tonight's minimum 2.0 °C, cloud 5 %, wind 0.5 m/s",
  },
  allowed_action_ids: ["frost_high_irrigate"],
  allowed_numbers: [-1.0, 2.0],
  prompt_version: "advisor_v1.0.0",
  max_tokens: 250,
  rules_answer: "Deterministic rules answer: apply light irrigation.",
};

describe("ollamaProvider (F4, FR-6, FR-7, FR-8)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("validates strictly localhost / 127.0.0.1 URLs and never emits wildcard origins", () => {
    expect(validateOllamaBaseUrl("http://localhost:11434/")).toBe("http://localhost:11434");
    expect(validateOllamaBaseUrl("http://127.0.0.1:11434")).toBe("http://127.0.0.1:11434");
    expect(() => validateOllamaBaseUrl("https://evil.example.com")).toThrow();
    expect(() => validateOllamaBaseUrl("http://localhost:11434/extra")).toThrow();

    const cmds = buildOllamaSetupCommands("https://hoarfrost.amplify.app");
    expect(cmds).toContain(
      'setx OLLAMA_ORIGINS "https://hoarfrost.amplify.app,http://localhost:3000"'
    );
    expect(cmds).not.toContain('"*"');
  });

  it("loads model list from /api/tags with loopback option", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ models: [{ name: "llama3.2:3b" }, { name: "gemma2:2b" }] }),
    });
    const list = await fetchOllamaModels(
      "http://localhost:11434",
      fetchMock as unknown as typeof fetch
    );
    expect(list).toEqual(["llama3.2:3b", "gemma2:2b"]);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:11434/api/tags",
      expect.objectContaining({ method: "GET", targetAddressSpace: "loopback" })
    );
  });

  it("explains CORS and not-running causes on Failed to fetch", async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(
      fetchOllamaModels("http://localhost:11434", fetchMock as unknown as typeof fetch)
    ).rejects.toThrow(/OLLAMA_ORIGINS/i);
  });

  it("falls back cleanly on timeout (E62) and empty/bad JSON (E60)", async () => {
    vi.spyOn(api, "getAdvisorContext").mockResolvedValue(MOCK_CTX);

    const abortErr = new Error("aborted");
    abortErr.name = "AbortError";
    const timeoutFetch = vi.fn().mockRejectedValue(abortErr);
    const providerTimeout = createOllamaProvider({
      getBaseUrl: () => "http://localhost:11434",
      getModel: () => "llama3.2:3b",
      fetchImpl: timeoutFetch as unknown as typeof fetch,
      timeoutMs: 50,
    });
    const timeoutRes = await providerTimeout.answer({
      householdId: "hh-1",
      question: "Should I irrigate?",
      lang: "en",
    });
    expect(timeoutRes.status).toBe("fallback");
    expect(timeoutRes.text).toBe(MOCK_CTX.rules_answer);
    expect(timeoutRes.reason).toMatch(/timed out/i);

    // Non-JSON reply goes through /advisor/verify and returns fallback
    const badJsonFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ message: { content: "not json at all" } }),
    });
    vi.spyOn(api, "verifyAdvisorOutput").mockResolvedValue({
      verified: false,
      fallback_text: MOCK_CTX.rules_answer,
      reason: "invalid_json",
    });
    const providerBad = createOllamaProvider({
      getBaseUrl: () => "http://localhost:11434",
      getModel: () => "llama3.2:3b",
      fetchImpl: badJsonFetch as unknown as typeof fetch,
    });
    const badRes = await providerBad.answer({
      householdId: "hh-1",
      question: "Should I irrigate?",
      lang: "en",
    });
    expect(badRes.status).toBe("fallback");
    expect(badRes.reason).toMatch(/valid JSON/i);
  });

  it("returns verified status when backend verifier approves model output", async () => {
    vi.spyOn(api, "getAdvisorContext").mockResolvedValue(MOCK_CTX);
    vi.spyOn(api, "verifyAdvisorOutput").mockResolvedValue({
      verified: true,
      text: "Light irrigation helps protect crops tonight.",
      used_action_ids: ["frost_high_irrigate"],
    });
    const okFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        message: {
          content: JSON.stringify({
            text: "Light irrigation helps protect crops tonight.",
            used_action_ids: ["frost_high_irrigate"],
            numbers_used: [],
          }),
        },
      }),
    });
    const provider = createOllamaProvider({
      getBaseUrl: () => "http://localhost:11434",
      getModel: () => "llama3.2:3b",
      fetchImpl: okFetch as unknown as typeof fetch,
    });
    const res = await provider.answer({
      householdId: "hh-1",
      question: "Should I irrigate?",
      lang: "en",
    });
    expect(res.status).toBe("verified");
    expect(res.text).toBe("Light irrigation helps protect crops tonight.");
  });
});
