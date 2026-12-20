import { Suspense } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { AdvisorClient } from "./AdvisorClient";

export default function AdvisorPage() {
  return (
    <Suspense
      fallback={
        <Card>
          <p className="muted-text">Loading advisor…</p>
          <Skeleton lines={4} label="Loading advisor" />
        </Card>
      }
    >
      <AdvisorClient />
    </Suspense>
  );
}
