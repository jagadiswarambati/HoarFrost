export function PhotoCredit({ credit }: { credit?: string }) {
  if (!credit) {
    return (
      <p className="footer-meta">
        Photos: none loaded yet (illustrative photography added in Layer F1).
      </p>
    );
  }
  return <p className="footer-meta">{credit}</p>;
}
