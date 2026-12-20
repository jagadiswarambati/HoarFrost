import { Suspense } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { AnalyticsClient } from "./AnalyticsClient";

export default function AnalyticsPage() {
  return (
    <Suspense
      fallback={
        <Card>
          <p className="muted-text">Loading analytics…</p>
          <Skeleton lines={4} label="Loading analytics" />
        </Card>
      }
    >
      <AnalyticsClient />
    </Suspense>
  );
}
