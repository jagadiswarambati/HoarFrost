import type { Metadata } from "next";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Chip } from "@/components/ui/Chip";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Field } from "@/components/ui/Field";
import { LangToggle } from "@/components/ui/LangToggle";
import { Meter } from "@/components/ui/Meter";
import { PhotoCredit } from "@/components/ui/PhotoCredit";
import { Skeleton } from "@/components/ui/Skeleton";
import { Stat } from "@/components/ui/Stat";
import { Toast } from "@/components/ui/Toast";

export const metadata: Metadata = {
  title: "Styleguide — Hoarfrost",
  description: "Internal design tokens and component gallery (unlinked in navigation).",
};

const TOKENS = [
  { name: "--bg", hex: "var(--bg)", role: "Page background (dark #14181B / light #F6F3EC)" },
  { name: "--surface", hex: "var(--surface)", role: "Surface (dark #1C2226 / light #FFFFFF)" },
  { name: "--line", hex: "var(--line)", role: "1 px rule (dark #2E383E / light #D9D3C7)" },
  { name: "--text", hex: "var(--text)", role: "Primary text (>= 14.2:1)" },
  { name: "--muted", hex: "var(--muted)", role: "Secondary text (>= 5.6:1)" },
  { name: "--accent", hex: "var(--accent)", role: "Primary CTA (amber / ochre)" },
  { name: "--cold", hex: "var(--cold)", role: "Temp line & focus ring (teal)" },
  { name: "--ok", hex: "var(--ok)", role: "LOW risk (sage / green)" },
  { name: "--watch", hex: "var(--watch)", role: "WATCH risk (= --accent)" },
  { name: "--high", hex: "var(--high)", role: "HIGH risk (coral / brick)" },
];

export default function StyleguidePage() {
  return (
    <div>
      <h1 className="hero-title">Design system styleguide</h1>
      <p className="lead">
        Internal reference for the &ldquo;dusk to dawn&rdquo; palette, typography, and reusable UI
        components. Not linked in the primary navigation.
      </p>

      <Card aria-labelledby="sg-tokens">
        <h2 id="sg-tokens" className="section-heading">
          Color tokens
        </h2>
        <div className="swatch-grid">
          {TOKENS.map((t) => (
            <div key={t.name} className="swatch">
              <div className="swatch-color" style={{ backgroundColor: t.hex }} />
              <div className="swatch-meta">
                <strong>{t.name}</strong>
                <br />
                <code>{t.hex}</code>
                <br />
                <span className="muted-text">{t.role}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card aria-labelledby="sg-type">
        <h2 id="sg-type" className="section-heading">
          Typography (Inter &amp; Noto Sans Devanagari)
        </h2>
        <p className="lead">English body text at 18px with line height 1.5.</p>
        <p lang="hi" className="lead">
          आज रात पाले का खतरा है। शाम को हल्की सिंचाई करें और पौधों को ढक दें।
        </p>
        <p className="muted-text">Secondary muted caption at 16px on opaque --night-800.</p>
      </Card>

      <Card aria-labelledby="sg-buttons">
        <h2 id="sg-buttons" className="section-heading">
          Buttons, Badges &amp; Chips
        </h2>
        <div className="badge-row">
          <Button variant="primary">Primary action</Button>
          <Button variant="secondary">Secondary action</Button>
          <Button variant="ghost">Ghost action</Button>
          <LangToggle />
        </div>
        <div className="badge-row">
          <Badge level="HIGH" />
          <Badge level="WATCH" />
          <Badge level="LOW" />
          <Badge level="INSUFFICIENT_DATA" />
        </div>
        <div className="badge-row">
          <Chip tone="frost">Heuristic estimate</Chip>
          <Chip>Simulated call</Chip>
          <Chip>Replay available</Chip>
        </div>
      </Card>

      <Card aria-labelledby="sg-stats">
        <h2 id="sg-stats" className="section-heading">
          Stats &amp; Frost-o-meter
        </h2>
        <div className="stat-grid">
          <Stat label="Ground estimate" value="-1.4 °C" />
          <Stat label="Cloud cover" value="5 %" />
          <Stat label="Wind speed" value="0.5 m/s" />
        </div>
        <Meter level="HIGH" positionPct={84} label="Frost risk meter: High frost risk" />
      </Card>

      <Card aria-labelledby="sg-states">
        <h2 id="sg-states" className="section-heading">
          Feedback &amp; Form Field
        </h2>
        <Toast tone="low">Saved action update.</Toast>
        <Toast tone="watch">Using cached forecast (less than 12 hours old).</Toast>
        <Toast tone="high">Could not save update. Please retry.</Toast>
        <Field id="sg-input" label="Sample field" hint="Helper text at WCAG AA contrast.">
          <input id="sg-input" className="field-input" type="text" placeholder="Enter value" />
        </Field>
        <Skeleton lines={2} label="Sample loading skeleton" />
        <PhotoCredit />
      </Card>

      <EmptyState
        title="Empty state example"
        message="No saved farms on this device yet. Click Try the demo to begin."
        action={<Button variant="primary">Try the demo</Button>}
      />

      <ErrorState
        title="Error state example"
        message="The forecast service could not be reached. Please try again shortly."
        requestId="req-styleguide-demo"
        action={<Button variant="secondary">Retry</Button>}
      />
    </div>
  );
}
