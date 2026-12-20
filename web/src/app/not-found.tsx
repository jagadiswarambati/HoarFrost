import Link from "next/link";
import { Card } from "@/components/ui/Card";

export default function NotFoundPage() {
  return (
    <Card aria-labelledby="not-found-heading">
      <h1 id="not-found-heading" className="hero-title">
        Page not found
      </h1>
      <p className="lead">
        We could not find the page you asked for. Return home to check tonight&apos;s cold-night
        plan.
      </p>
      <div className="badge-row">
        <Link href="/" className="btn btn-primary">
          Back to home
        </Link>
        <Link href="/architecture/" className="btn btn-secondary">
          Architecture
        </Link>
      </div>
    </Card>
  );
}
