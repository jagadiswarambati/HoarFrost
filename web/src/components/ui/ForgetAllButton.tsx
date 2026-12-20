"use client";

import { useState } from "react";
import { forgetAllFarms, useSavedFarms } from "@/lib/savedFarms";

export function ForgetAllButton() {
  const { farms } = useSavedFarms();
  const [clearedMsg, setClearedMsg] = useState("");

  function handleForgetAll() {
    forgetAllFarms();
    setClearedMsg("All saved farms removed from this device.");
  }

  return (
    <span className="forget-all-wrap">
      <button type="button" className="footer-link-btn" onClick={handleForgetAll}>
        Forget all on this device{farms.length > 0 ? ` (${farms.length})` : ""}
      </button>
      {clearedMsg && (
        <span className="sr-only" role="status" aria-live="polite">
          {clearedMsg}
        </span>
      )}
    </span>
  );
}
