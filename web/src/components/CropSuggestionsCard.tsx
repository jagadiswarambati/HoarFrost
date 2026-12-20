import { Chip } from "@/components/ui/Chip";
import type { CropSuggestionItem, CropSuggestionsResponse } from "@/lib/api";

function renderSource(item: CropSuggestionItem) {
  if (item.source !== "unreviewed" && item.source.startsWith("https://")) {
    return (
      <a href={item.source} target="_blank" rel="noopener noreferrer" className="text-link">
        Source
      </a>
    );
  }
  return <Chip>unreviewed</Chip>;
}

export interface CropSuggestionsCardProps {
  data: CropSuggestionsResponse | null;
}

export function CropSuggestionsCard({ data }: CropSuggestionsCardProps) {
  if (!data) return null;

  return (
    <section className="card" aria-labelledby="crop-suggestions-heading">
      <h2 id="crop-suggestions-heading" className="section-heading">
        Crop suggestions
      </h2>
      <p className="muted-text" style={{ marginTop: 0 }}>
        Basis: {data.basis}.
      </p>

      <div className="suggestions-grid">
        <div>
          <h3 className="sub-heading">Exposed in your profile</h3>
          {data.exposed.length === 0 ? (
            <p className="muted-text">No crops listed on this household profile.</p>
          ) : (
            <ul className="suggestions-list">
              {data.exposed.map((item) => (
                <li key={item.id} className="suggestion-item">
                  <div className="badge-row" style={{ justifyContent: "space-between" }}>
                    <span>
                      <strong>{item.name_en}</strong>{" "}
                      <span lang="hi" className="muted-text">
                        ({item.name_hi})
                      </span>
                    </span>
                    <div className="badge-row">
                      <Chip tone="frost">{item.frost_class}</Chip>
                      {renderSource(item)}
                    </div>
                  </div>
                  {item.nights_at_or_below_threshold !== undefined && item.threshold_c !== null && (
                    <p className="muted-text" style={{ margin: "4px 0 2px" }}>
                      {item.nights_at_or_below_threshold} recent night
                      {item.nights_at_or_below_threshold === 1 ? "" : "s"} at or below{" "}
                      {item.threshold_c.toFixed(1)} °C
                    </p>
                  )}
                  <p style={{ margin: "2px 0 0" }}>{item.notes_en}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div>
          <h3 className="sub-heading">Hardier classes to consider</h3>
          {data.consider.length === 0 ? (
            <p className="muted-text">No hardier classes listed beyond your current crop class.</p>
          ) : (
            <ul className="suggestions-list">
              {data.consider.map((item) => (
                <li key={item.id} className="suggestion-item">
                  <div className="badge-row" style={{ justifyContent: "space-between" }}>
                    <span>
                      <strong>{item.name_en}</strong>{" "}
                      <span lang="hi" className="muted-text">
                        ({item.name_hi})
                      </span>
                    </span>
                    <div className="badge-row">
                      <Chip tone="frost">{item.frost_class}</Chip>
                      {renderSource(item)}
                    </div>
                  </div>
                  <p style={{ margin: "4px 0 0" }}>{item.notes_en}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <p className="muted-text" style={{ marginTop: "var(--sp-12)", marginBottom: 0 }}>
        <strong>{data.disclaimer}</strong>
      </p>
    </section>
  );
}
