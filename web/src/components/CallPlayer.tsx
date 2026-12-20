"use client";

import { useRef, useState } from "react";
import { ApiError, runEveningCall, type CallRunResponse } from "@/lib/api";
import { ActionChecklist } from "./ActionChecklist";
import { ReplayBanner } from "./ReplayBanner";

interface CallPlayerProps {
  householdId: string;
  scenario?: string | null;
  kind?: "4pm" | "8pm";
}

export function CallPlayer({ householdId, scenario = null, kind = "4pm" }: CallPlayerProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [callData, setCallData] = useState<CallRunResponse | null>(null);
  const [playbackWarning, setPlaybackWarning] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [progressPct, setProgressPct] = useState(0);
  const resultHeadingRef = useRef<HTMLHeadingElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  async function handleGenerateCall() {
    setLoading(true);
    setError(null);
    setPlaybackWarning(null);
    setProgressPct(0);
    setStatusMessage("Preparing simulated evening voice alert.");
    try {
      const result = await runEveningCall(householdId, kind, scenario);
      setCallData(result);
      setStatusMessage(
        result.audio_status === "ready"
          ? "Simulated voice alert is ready. Press play on the audio player or read the transcript below."
          : "Simulated alert transcript is ready. Audio is currently unavailable."
      );
      window.setTimeout(() => {
        resultHeadingRef.current?.focus();
      }, 0);
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Could not load the simulated voice alert. Please try again.";
      setError(message);
      setStatusMessage(message);
    } finally {
      setLoading(false);
    }
  }

  function handleTimeUpdate() {
    const audio = audioRef.current;
    if (!audio || !audio.duration || Number.isNaN(audio.duration)) return;
    setProgressPct(Math.round((audio.currentTime / audio.duration) * 100));
  }

  return (
    <section className="card" aria-labelledby="call-heading">
      <h2 id="call-heading" className="section-heading">
        Evening voice alert (simulated call)
      </h2>
      <p className="notice">
        Simulated call inside this web app — no real phone call or SMS is placed. Audio never
        autoplays.
      </p>

      <button
        type="button"
        className="btn btn-primary btn-play-big"
        onClick={handleGenerateCall}
        disabled={loading}
      >
        {loading ? "Preparing alert…" : "Play evening voice alert"}
      </button>

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {statusMessage}
      </div>

      {error && (
        <div className="error-box" role="alert">
          <p>{error}</p>
          <button type="button" className="btn btn-secondary" onClick={handleGenerateCall}>
            Retry
          </button>
        </div>
      )}

      {callData && (
        <div className="transcript-block">
          <h3 ref={resultHeadingRef} tabIndex={-1} className="section-heading">
            Simulated {kind === "8pm" ? "8 PM" : "4 PM"} call
          </h3>

          {callData.data_source === "replay" && callData.scenario && (
            <ReplayBanner scenario={callData.scenario} compact />
          )}

          {callData.audio_status === "ready" && callData.audio_url ? (
            <>
              <audio
                ref={audioRef}
                className="audio-el"
                controls
                preload="none"
                src={callData.audio_url}
                onTimeUpdate={handleTimeUpdate}
                onEnded={() => setProgressPct(100)}
                onError={() =>
                  setPlaybackWarning(
                    "Audio could not be loaded right now. The full Hindi and English transcripts remain available below."
                  )
                }
              >
                <track kind="captions" label="Hindi and English transcripts below" />
                Your browser does not support audio playback. Read the transcripts below.
              </audio>
              <progress
                className="audio-progress"
                value={progressPct}
                max={100}
                aria-label="Voice alert playback progress"
              />
            </>
          ) : (
            <p className="warning-box" role="note">
              Audio is unavailable right now. The full Hindi and English transcripts are shown
              below.
            </p>
          )}

          {playbackWarning && (
            <p className="warning-box" role="note">
              {playbackWarning}
            </p>
          )}

          <div className="transcript-grid">
            <div className="transcript-block" style={{ marginTop: 0 }}>
              <p className="transcript-label">Hindi transcript (pending native-speaker review)</p>
              <p lang="hi">{callData.text_hi}</p>
            </div>

            <div className="transcript-block" style={{ marginTop: 0 }}>
              <p className="transcript-label">English transcript</p>
              <p lang="en">{callData.text_en}</p>
            </div>
          </div>

          {callData.actions.length > 0 && (
            <ActionChecklist householdId={householdId} initialActions={callData.actions} />
          )}
        </div>
      )}
    </section>
  );
}
