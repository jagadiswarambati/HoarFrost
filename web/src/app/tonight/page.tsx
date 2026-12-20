import { Suspense } from "react";
import { TonightClient } from "./TonightClient";

export default function TonightPage() {
  return (
    <Suspense
      fallback={
        <section className="card" aria-busy="true">
          <p>Loading tonight&apos;s plan…</p>
          <div className="skeleton" aria-hidden="true" />
          <div className="skeleton skeleton-short" aria-hidden="true" />
        </section>
      }
    >
      <TonightClient />
    </Suspense>
  );
}
