"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";

function TrendsRedirectInner() {
  const router = useRouter();
  const params = useSearchParams();
  const hh = params.get("hh");
  const target = hh ? `/analytics/?hh=${encodeURIComponent(hh)}` : "/analytics/";

  useEffect(() => {
    router.replace(target);
  }, [router, target]);

  return (
    <div className="section-rule">
      <h1 className="section-heading">Moved to Analytics</h1>
      <p className="lead">
        Past trends now live in Analytics alongside the 12-month historical view.{" "}
        <Link href={target}>Continue to Analytics</Link>.
      </p>
    </div>
  );
}

export default function TrendsPage() {
  return (
    <Suspense fallback={<p className="muted-text">Redirecting to Analytics…</p>}>
      <TrendsRedirectInner />
    </Suspense>
  );
}
