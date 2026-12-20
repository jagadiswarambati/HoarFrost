import Link from "next/link";
import { PhotoCredit } from "./PhotoCredit";

export function Footer({ photoCredit }: { photoCredit?: string }) {
  const commit = process.env.NEXT_PUBLIC_COMMIT?.trim() || "dev";
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <p className="footer-meta">
          Hoarfrost uses a transparent rule-based heuristic, not a validated agronomic model.
          Evening voice alerts are simulated calls inside this web app, not real telephony.{" "}
          <Link href="/architecture/">How it works</Link>
        </p>
        <div className="footer-row">
          <PhotoCredit credit={photoCredit} />
          <p className="footer-meta">
            Version: <code>{commit}</code>
          </p>
        </div>
      </div>
    </footer>
  );
}
