"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { DEMO_HOUSEHOLD_PAYLOAD, createHousehold } from "@/lib/api";
import { signInDemo } from "@/lib/demoAuth";
import { buildPlaceLabel, saveFarm, useSavedFarms } from "@/lib/savedFarms";

export function DemoAuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const { farms } = useSavedFarms();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  const isSignup = mode === "signup";
  const heading = isSignup ? "Sign up" : "Log in";
  const buttonLabel = busy ? "Opening tonight…" : isSignup ? "Create demo session" : "Log in";

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    // Store ONLY {name, signedInAt}; never store email or password (D3, 3.5).
    signInDemo(name || "Guest");
    if (farms.length > 0) {
      router.push(`/tonight/?hh=${encodeURIComponent(farms[0].id)}`);
      return;
    }
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      saveFarm({
        id: household_id,
        first_name: DEMO_HOUSEHOLD_PAYLOAD.first_name,
        place_label: buildPlaceLabel(DEMO_HOUSEHOLD_PAYLOAD.lat, DEMO_HOUSEHOLD_PAYLOAD.lon),
      });
      router.push(`/tonight/?hh=${encodeURIComponent(household_id)}`);
    } catch {
      router.push("/tonight/");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-panel">
      <p className="eyebrow">Account (demo only)</p>
      <h1 className="hero-title" style={{ fontSize: "clamp(1.75rem, 4vw, 2.5rem)" }}>
        {heading}
      </h1>

      <div className="demo-note-box" role="note">
        <p style={{ margin: "0 0 var(--sp-4)", fontWeight: 700 }}>
          Demo mode: type anything and press the button.
        </p>
        <p className="muted-text" style={{ margin: 0 }}>
          No real account is created. Nothing you type is sent anywhere or checked. Only your
          display name (or &ldquo;Guest&rdquo;) and sign-in time are kept on this device.
        </p>
      </div>

      <form onSubmit={(e) => void handleSubmit(e)} noValidate>
        {isSignup && (
          <div className="field-group">
            <label htmlFor="auth-name" className="field-label">
              Name (optional)
            </label>
            <input
              id="auth-name"
              name="name"
              type="text"
              autoComplete="name"
              className="field-input"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
        )}

        <div className="field-group">
          <label htmlFor="auth-email" className="field-label">
            Email (optional, never stored)
          </label>
          <input
            id="auth-email"
            name="email"
            type="text"
            autoComplete="email"
            className="field-input"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>

        <div className="field-group">
          <label htmlFor="auth-password" className="field-label">
            Password (optional, never stored)
          </label>
          <input
            id="auth-password"
            name="password"
            type="password"
            autoComplete={isSignup ? "new-password" : "current-password"}
            className="field-input"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>

        <div className="badge-row" style={{ marginTop: "var(--sp-16)" }}>
          <Button variant="primary" type="submit" disabled={busy}>
            {buttonLabel}
          </Button>
          <Link href={isSignup ? "/login/" : "/signup/"} className="text-link">
            {isSignup ? "Already have a demo session? Log in" : "Need a name? Sign up"}
          </Link>
        </div>
      </form>
    </div>
  );
}
