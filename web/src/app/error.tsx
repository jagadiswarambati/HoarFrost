"use client";

import Link from "next/link";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";

export default function GlobalErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <ErrorState
      title="Something went wrong"
      message="An unexpected error occurred while rendering this page. You can try again or return home."
      requestId={error.digest}
      action={
        <div className="badge-row">
          <Button variant="primary" onClick={() => reset()}>
            Try again
          </Button>
          <Link href="/" className="btn btn-secondary">
            Back to home
          </Link>
        </div>
      }
    />
  );
}
