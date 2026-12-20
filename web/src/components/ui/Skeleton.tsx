export function Skeleton({ lines = 3, label = "Loading…" }: { lines?: number; label?: string }) {
  return (
    <div aria-busy="true">
      <p className="sr-only">{label}</p>
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className={idx === lines - 1 ? "skeleton skeleton-short" : "skeleton"}
          aria-hidden="true"
        />
      ))}
    </div>
  );
}
