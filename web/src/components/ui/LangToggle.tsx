"use client";

import { useEffect, useState } from "react";

export type UiLang = "en" | "hi";

const STORAGE_KEY = "hoarfrost_lang";

export function LangToggle() {
  const [lang, setLang] = useState<UiLang>("en");

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved === "hi" || saved === "en") {
        document.documentElement.lang = saved;
        if (saved !== "en") {
          window.setTimeout(() => setLang(saved), 0);
        }
      }
    } catch {
      // Storage may be blocked in private/restricted browsers.
    }
  }, []);

  function selectLang(next: UiLang) {
    setLang(next);
    document.documentElement.lang = next;
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Ignore storage errors; in-memory choice still applies.
    }
  }

  return (
    <div className="lang-toggle" role="group" aria-label="Language">
      <button
        type="button"
        className="lang-btn"
        aria-pressed={lang === "en"}
        onClick={() => selectLang("en")}
      >
        EN
      </button>
      <button
        type="button"
        className="lang-btn"
        lang="hi"
        aria-pressed={lang === "hi"}
        onClick={() => selectLang("hi")}
      >
        हिं
      </button>
    </div>
  );
}
