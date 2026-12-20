import { Suspense } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { TrendsClient } from "./TrendsClient";

export default function TrendsPage() {
  return (
    <Suspense
      fallback={
        <Card>
          <p className="muted-text">Loading past trends…</p>
          <Skeleton lines={4} label="Loading past trends" />
        </Card>
      }
    >
      <TrendsClient />
    </Suspense>
  );
}
