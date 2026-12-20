"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CropSuggestionsCard } from "@/components/CropSuggestionsCard";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Chip } from "@/components/ui/Chip";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { Toast } from "@/components/ui/Toast";
import {
  DEFAULT_OLLAMA_URL,
  OLLAMA_MODEL_STORAGE_KEY,
  buildOllamaSetupCommands,
  createOllamaProvider,
  fetchOllamaModels,
} from "@/lib/advisor/ollamaProvider";
import { rulesProvider } from "@/lib/advisor/rulesProvider";
import type { AdvisorLang, AdvisorProviderId, AdvisorTurnResult } from "@/lib/advisor/types";
import {
  ApiError,
  DEMO_HOUSEHOLD_PAYLOAD,
  createHousehold,
  getCropSuggestions,
  getHousehold,
  getTonight,
  type AdvisorFacts,
  type CropSuggestionsResponse,
  type HouseholdProfile,
} from "@/lib/api";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  lang: AdvisorLang;
  result?: AdvisorTurnResult;
}

const SUGGESTIONS: Record<AdvisorLang, readonly string[]> = {
  en: [
    "Should I irrigate tonight?",
    "Is the calf safe?",
    "What should I cover?",
    "What should I grow instead?",
  ],
  hi: [
    "क्या आज रात सिंचाई करूँ?",
    "क्या बछड़ा सुरक्षित है?",
    "मुझे क्या ढकना चाहिए?",
    "बदले में कौन सी फसल उगाऊँ?",
  ],
};

export function AdvisorClient() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const householdId = searchParams.get("hh");
  const scenario = searchParams.get("scenario");

  const [profile, setProfile] = useState<HouseholdProfile | null>(null);
  const [factsLine, setFactsLine] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<CropSuggestionsResponse | null>(null);
  const [latestFacts, setLatestFacts] = useState<AdvisorFacts | null>(null);
  const [loadingInit, setLoadingInit] = useState(false);

  const [providerId, setProviderId] = useState<AdvisorProviderId>("rules");
  const [lang, setLang] = useState<AdvisorLang>("en");
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const msgSeqRef = useRef(0);

  // Ollama state — NEVER calls localhost until user clicks "Use my local AI" (FR-7).
  const [ollamaUrl, setOllamaUrl] = useState(DEFAULT_OLLAMA_URL);
  const [models, setModels] = useState<string[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>("");
  const [connectingOllama, setConnectingOllama] = useState(false);
  const [ollamaError, setOllamaError] = useState<string | null>(null);
  const [copiedCmd, setCopiedCmd] = useState(false);

  const siteOrigin =
    typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
  const setupCommands = buildOllamaSetupCommands(siteOrigin);

  useEffect(() => {
    if (!householdId) return;
    let cancelled = false;
    async function loadMeta() {
      setLoadingInit(true);
      try {
        const [prof, tonight, sugg] = await Promise.all([
          getHousehold(householdId!),
          getTonight(householdId!, scenario),
          getCropSuggestions(householdId!).catch(() => null),
        ]);
        if (cancelled) return;
        setProfile(prof);
        setSuggestions(sugg);
        const a = tonight.assessment;
        const parts: string[] = [`risk level ${a.level}`];
        if (a.t_2m_c !== null) parts.push(`tonight's minimum ${a.t_2m_c.toFixed(1)} °C`);
        if (a.cloud_pct !== null) parts.push(`cloud ${a.cloud_pct.toFixed(0)} %`);
        if (a.wind_ms !== null) parts.push(`wind ${a.wind_ms.toFixed(1)} m/s`);
        parts.push(`source: ${tonight.data_source}`);
        setFactsLine(parts.join(", "));
      } catch {
        // Keep page usable even if initial snapshot fetch fails.
      } finally {
        if (!cancelled) setLoadingInit(false);
      }
    }
    void loadMeta();
    return () => {
      cancelled = true;
    };
  }, [householdId, scenario]);

  async function handleStartDemo() {
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      router.push(`/advisor/?hh=${encodeURIComponent(household_id)}`);
    } catch {
      setErrorMsg("Could not create a demo household right now. Please try again.");
    }
  }

  async function handleConnectOllama() {
    setConnectingOllama(true);
    setOllamaError(null);
    try {
      const list = await fetchOllamaModels(ollamaUrl);
      setModels(list);
      let saved = selectedModel;
      try {
        saved = window.localStorage.getItem(OLLAMA_MODEL_STORAGE_KEY) ?? selectedModel;
      } catch {
        // Ignore storage errors.
      }
      const preferred = list.includes(saved) ? saved : list[0];
      setSelectedModel(preferred);
      try {
        window.localStorage.setItem(OLLAMA_MODEL_STORAGE_KEY, preferred);
      } catch {
        // Ignore storage errors in private browsing.
      }
    } catch (err) {
      setOllamaError(
        err instanceof Error
          ? err.message
          : "Ollama is not reachable. Check that it is running and allows this site origin."
      );
    } finally {
      setConnectingOllama(false);
    }
  }

  async function handleCopySetup() {
    try {
      await navigator.clipboard.writeText(setupCommands);
      setCopiedCmd(true);
      setTimeout(() => setCopiedCmd(false), 2000);
    } catch {
      setCopiedCmd(false);
    }
  }

  async function handleAsk(rawQuestion: string) {
    const trimmed = rawQuestion.trim();
    if (!householdId || !trimmed || sending) return;
    if (trimmed.length > 300) {
      setErrorMsg("Please keep your question under 300 characters.");
      return;
    }

    setSending(true);
    setErrorMsg(null);
    msgSeqRef.current += 1;
    const userMsg: ChatMessage = {
      id: `u-${msgSeqRef.current}`,
      role: "user",
      text: trimmed,
      lang,
    };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");

    try {
      const activeProvider =
        providerId === "ollama"
          ? createOllamaProvider({
              getBaseUrl: () => ollamaUrl,
              getModel: () => selectedModel || null,
            })
          : rulesProvider;

      const result = await activeProvider.answer({
        householdId,
        question: trimmed,
        lang,
        scenario,
      });
      setLatestFacts(result.facts);
      setFactsLine(result.facts.summary_line);
      msgSeqRef.current += 1;
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${msgSeqRef.current}`,
          role: "assistant",
          text: result.text,
          lang,
          result,
        },
      ]);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(`${err.message} (ref: ${err.requestId})`);
      } else {
        setErrorMsg("Could not answer your question right now. Please try again.");
      }
    } finally {
      setSending(false);
    }
  }

  const displayedFacts = latestFacts?.summary_line ?? factsLine;

  return (
    <div>
      <div className="tonight-header-strip">
        <div>
          <h1 className="hero-title" style={{ fontSize: "clamp(1.75rem, 4vw, 2.5rem)" }}>
            Cold-night advisor
          </h1>
          <p className="muted-text" style={{ marginBottom: 0 }}>
            No chat history is stored on the server. Educational heuristic guidance only — answers
            are verified against the deterministic rules.
          </p>
        </div>
        {householdId && (
          <div className="badge-row">
            {profile && <Chip tone="frost">Household: {profile.first_name}</Chip>}
            <Link
              href={`/tonight/?hh=${encodeURIComponent(householdId)}`}
              className="btn btn-secondary"
            >
              Back to tonight
            </Link>
          </div>
        )}
      </div>

      {!householdId && (
        <EmptyState
          title="No household selected"
          message="Start from the home page or click Try the demo to ask questions about tonight's cold-night plan."
          action={
            <div className="badge-row">
              <Button variant="primary" onClick={handleStartDemo}>
                Try the demo
              </Button>
              <Link href="/" className="btn btn-secondary">
                Back to home
              </Link>
            </div>
          }
        />
      )}

      {householdId && (
        <div className="stack">
          <Card aria-label="Based on facts">
            {loadingInit && !displayedFacts ? (
              <Skeleton lines={2} label="Loading forecast facts" />
            ) : (
              <p style={{ margin: 0 }}>
                <strong>Based on:</strong>{" "}
                {displayedFacts ?? "Current household forecast assessment (loaded on question)."}
              </p>
            )}
          </Card>

          <Card aria-label="Advisor settings">
            <div className="advisor-toolbar">
              <fieldset className="segmented-control">
                <legend className="mode-label">Answer provider</legend>
                <div className="badge-row">
                  <button
                    type="button"
                    className={`btn ${providerId === "rules" ? "btn-primary" : "btn-secondary"}`}
                    aria-pressed={providerId === "rules"}
                    onClick={() => setProviderId("rules")}
                  >
                    Built-in rules
                  </button>
                  <button
                    type="button"
                    className={`btn ${providerId === "ollama" ? "btn-primary" : "btn-secondary"}`}
                    aria-pressed={providerId === "ollama"}
                    onClick={() => setProviderId("ollama")}
                  >
                    My local AI (Ollama)
                  </button>
                </div>
              </fieldset>

              <fieldset className="segmented-control">
                <legend className="mode-label">Answer language</legend>
                <div className="badge-row">
                  <button
                    type="button"
                    className={`btn ${lang === "en" ? "btn-primary" : "btn-secondary"}`}
                    aria-pressed={lang === "en"}
                    onClick={() => setLang("en")}
                  >
                    English
                  </button>
                  <button
                    type="button"
                    className={`btn ${lang === "hi" ? "btn-primary" : "btn-secondary"}`}
                    aria-pressed={lang === "hi"}
                    onClick={() => setLang("hi")}
                  >
                    हिन्दी
                  </button>
                </div>
              </fieldset>
            </div>

            {providerId === "ollama" && (
              <div className="ollama-panel">
                {lang === "hi" && (
                  <Toast tone="watch">
                    Hindi quality depends on your model; answers are verified and fall back to the
                    rules text if not.
                  </Toast>
                )}

                <div className="badge-row" style={{ marginTop: "var(--sp-12)" }}>
                  <Button
                    variant="secondary"
                    onClick={handleConnectOllama}
                    disabled={connectingOllama}
                  >
                    {connectingOllama ? "Connecting…" : "Use my local AI"}
                  </Button>
                  {models.length > 0 && (
                    <label
                      className="mode-label"
                      style={{ display: "inline-flex", gap: "8px", alignItems: "center" }}
                    >
                      Model
                      <select
                        className="mode-select"
                        value={selectedModel}
                        onChange={(e) => {
                          setSelectedModel(e.target.value);
                          try {
                            window.localStorage.setItem(OLLAMA_MODEL_STORAGE_KEY, e.target.value);
                          } catch {
                            // Ignore storage errors.
                          }
                        }}
                      >
                        {models.map((m) => (
                          <option key={m} value={m}>
                            {m}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                </div>

                <details className="text-version" style={{ marginTop: "var(--sp-12)" }}>
                  <summary className="text-version-summary">Advanced local AI settings</summary>
                  <div style={{ marginTop: "var(--sp-8)" }}>
                    <label htmlFor="ollama-url-input" className="mode-label">
                      Ollama base URL (localhost or 127.0.0.1 only)
                    </label>
                    <input
                      id="ollama-url-input"
                      type="url"
                      className="text-input"
                      value={ollamaUrl}
                      onChange={(e) => setOllamaUrl(e.target.value)}
                    />
                  </div>
                </details>

                {ollamaError && (
                  <div className="ollama-help" role="alert">
                    <p style={{ marginTop: 0 }}>
                      <strong>Ollama is not reachable.</strong> {ollamaError}
                    </p>
                    <p className="muted-text" style={{ marginBottom: "var(--sp-8)" }}>
                      Allow only this exact site origin (never <code>*</code>) in{" "}
                      <code>OLLAMA_ORIGINS</code>, then restart Ollama:
                    </p>
                    <pre className="code-block">{setupCommands}</pre>
                    <Button variant="secondary" onClick={handleCopySetup}>
                      {copiedCmd ? "Copied!" : "Copy PowerShell commands"}
                    </Button>
                    <p className="muted-text" style={{ marginBottom: 0, marginTop: "var(--sp-8)" }}>
                      The Built-in rules provider stays working even when Ollama is turned off.
                    </p>
                  </div>
                )}
              </div>
            )}
          </Card>

          <Card aria-label="Ask a question">
            <p className="mode-label" style={{ marginTop: 0 }}>
              Suggested questions
            </p>
            <div className="badge-row" style={{ marginBottom: "var(--sp-12)" }}>
              {SUGGESTIONS[lang].map((promptText) => (
                <button
                  key={promptText}
                  type="button"
                  className="btn btn-secondary"
                  disabled={sending}
                  onClick={() => void handleAsk(promptText)}
                >
                  {promptText}
                </button>
              ))}
            </div>

            <form
              className="advisor-form"
              onSubmit={(e) => {
                e.preventDefault();
                void handleAsk(question);
              }}
            >
              <label htmlFor="advisor-question" className="sr-only">
                Ask a question about tonight&apos;s cold-night plan
              </label>
              <input
                id="advisor-question"
                type="text"
                className="text-input"
                maxLength={300}
                placeholder={
                  lang === "hi"
                    ? "अपना सवाल लिखें (अधिकतम 300 अक्षर)…"
                    : "Ask a question (max 300 characters)…"
                }
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
              <Button variant="primary" type="submit" disabled={sending || !question.trim()}>
                {sending ? "Checking…" : "Ask"}
              </Button>
            </form>

            {errorMsg && (
              <div style={{ marginTop: "var(--sp-12)" }}>
                <Toast tone="high">{errorMsg}</Toast>
              </div>
            )}
          </Card>

          <section className="card" aria-label="Conversation">
            <h2 className="section-heading">Answers</h2>
            <div className="advisor-messages" aria-live="polite" aria-atomic="false">
              {messages.length === 0 ? (
                <p className="muted-text" style={{ marginBottom: 0 }}>
                  Pick a suggested question or type your own above. Nothing is sent to Ollama until
                  you select it and click &ldquo;Use my local AI&rdquo;.
                </p>
              ) : (
                messages.map((msg) => (
                  <article
                    key={msg.id}
                    className={`advisor-msg ${msg.role === "user" ? "advisor-msg-user" : "advisor-msg-bot"}`}
                  >
                    {msg.result?.status === "verified" && (
                      <div style={{ marginBottom: "var(--sp-8)" }}>
                        <Badge level="LOW" label="Verified against the rules" />
                      </div>
                    )}
                    {msg.result?.status === "fallback" && (
                      <div style={{ marginBottom: "var(--sp-8)" }}>
                        <Badge level="WATCH" label="Fallback: the model answer was not verified" />
                        {msg.result.reason && (
                          <p className="muted-text" style={{ margin: "4px 0 0" }}>
                            Reason: {msg.result.reason}
                          </p>
                        )}
                      </div>
                    )}
                    {msg.result?.status === "rules" && (
                      <div style={{ marginBottom: "var(--sp-8)" }}>
                        <Chip tone="frost">Built-in rules</Chip>
                      </div>
                    )}
                    <p lang={msg.lang} style={{ margin: 0 }}>
                      {msg.text}
                    </p>
                  </article>
                ))
              )}
            </div>
          </section>

          <CropSuggestionsCard data={suggestions} />
        </div>
      )}
    </div>
  );
}
