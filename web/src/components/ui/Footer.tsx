import Link from "next/link";
import bgManifest from "@/lib/bgManifest.json";
import { ForgetAllButton } from "./ForgetAllButton";
import { PhotoCredit } from "./PhotoCredit";

export function Footer({ photoCredit }: { photoCredit?: string }) {
  const commit = process.env.NEXT_PUBLIC_COMMIT?.trim() || "dev";
  const resolvedCredit = photoCredit ?? bgManifest.footerCredit;
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <p className="footer-meta">
          Hoarfrost uses a transparent rule-based heuristic, not a validated agronomic model.
          Evening voice alerts are simulated calls inside this web app, not real telephony.{" "}
          <Link href="/architecture/">How it works</Link> · <Link href="/farms/">My farms</Link> ·{" "}
          <ForgetAllButton />
        </p>
        <div className="footer-row">
          <PhotoCredit credit={resolvedCredit} />
          <p className="footer-meta">
            Version: <code>{commit}</code>
          </p>
        </div>
      </div>
    </footer>
  );
}
