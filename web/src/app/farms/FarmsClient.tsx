"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Toast } from "@/components/ui/Toast";
import {
  ApiError,
  DEMO_HOUSEHOLD_PAYLOAD,
  createHousehold,
  getHousehold,
  type HouseholdCreatePayload,
} from "@/lib/api";
import {
  buildPlaceLabel,
  forgetAllFarms,
  forgetFarm,
  renameFarm,
  saveFarm,
  useSavedFarms,
} from "@/lib/savedFarms";

function formatLastOpenedIst(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(dt);
}

export function FarmsClient() {
  const router = useRouter();
  const { farms, storageFallback } = useSavedFarms();

  const [expiredIds, setExpiredIds] = useState<Record<string, boolean>>({});
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftName, setDraftName] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [busyDemo, setBusyDemo] = useState(false);

  const [showAddForm, setShowAddForm] = useState(false);
  const [firstName, setFirstName] = useState("");
  const [lat, setLat] = useState("28.30");
  const [lon, setLon] = useState("74.96");
  const [cropClass, setCropClass] = useState<"sensitive" | "moderate" | "hardy">("sensitive");
  const [hasCalf, setHasCalf] = useState(false);
  const [heaterType, setHeaterType] = useState<"none" | "charcoal" | "coal" | "wood">("none");
  const [fieldPosition, setFieldPosition] = useState<"flat" | "low_lying">("flat");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Check each saved farm against the API to flag expired/unknown IDs (E70).
  useEffect(() => {
    if (farms.length === 0) return;
    let cancelled = false;
    for (const farm of farms) {
      getHousehold(farm.id)
        .then(() => {
          if (!cancelled) {
            setExpiredIds((prev) => ({ ...prev, [farm.id]: false }));
          }
        })
        .catch((err: unknown) => {
          if (!cancelled && err instanceof ApiError && (err.status === 404 || err.status === 400)) {
            setExpiredIds((prev) => ({ ...prev, [farm.id]: true }));
          }
        });
    }
    return () => {
      cancelled = true;
    };
  }, [farms]);

  async function handleTryDemo() {
    setBusyDemo(true);
    setFormError(null);
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      saveFarm({
        id: household_id,
        first_name: DEMO_HOUSEHOLD_PAYLOAD.first_name,
        place_label: buildPlaceLabel(DEMO_HOUSEHOLD_PAYLOAD.lat, DEMO_HOUSEHOLD_PAYLOAD.lon),
      });
      setStatusMessage("Demo farm added on this device.");
      router.push(`/tonight/?hh=${encodeURIComponent(household_id)}`);
    } catch {
      setFormError("Could not create the demo farm right now. Please try again.");
      setBusyDemo(false);
    }
  }

  async function handleAddFarm(e: React.FormEvent) {
    e.preventDefault();
    const cleanedName = firstName.trim();
    const parsedLat = Number(lat);
    const parsedLon = Number(lon);
    if (!cleanedName || cleanedName.length > 40) {
      setFormError("Enter a first name or farm label (1 to 40 characters).");
      return;
    }
    if (!Number.isFinite(parsedLat) || parsedLat < 6 || parsedLat > 38) {
      setFormError("Latitude must be between 6.0 and 38.0 (India range).");
      return;
    }
    if (!Number.isFinite(parsedLon) || parsedLon < 68 || parsedLon > 98) {
      setFormError("Longitude must be between 68.0 and 98.0 (India range).");
      return;
    }

    setSubmitting(true);
    setFormError(null);
    const payload: HouseholdCreatePayload = {
      first_name: cleanedName,
      language: "hi-IN",
      lat: parsedLat,
      lon: parsedLon,
      crops: [cropClass],
      animals: hasCalf ? ["calf"] : ["none"],
      heater_type: heaterType,
      field_position: fieldPosition,
    };

    try {
      const { household_id } = await createHousehold(payload);
      saveFarm({
        id: household_id,
        first_name: cleanedName,
        place_label: buildPlaceLabel(parsedLat, parsedLon),
      });
      setStatusMessage(`Saved farm ${cleanedName} on this device.`);
      router.push(`/tonight/?hh=${encodeURIComponent(household_id)}`);
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.message : "Could not save this farm. Check the values."
      );
      setSubmitting(false);
    }
  }

  function startRename(id: string, currentName: string) {
    setEditingId(id);
    setDraftName(currentName);
  }

  function commitRename(id: string) {
    const cleaned = draftName.trim();
    if (!cleaned) return;
    renameFarm(id, cleaned);
    setEditingId(null);
    setDraftName("");
    setStatusMessage(`Renamed local label to ${cleaned}.`);
  }

  function handleForget(id: string, label: string) {
    forgetFarm(id);
    setStatusMessage(`Removed ${label} from this device.`);
  }

  function handleForgetAll() {
    forgetAllFarms();
    setExpiredIds({});
    setEditingId(null);
    setStatusMessage("All saved farms removed from this device.");
  }

  return (
    <div>
      <div className="tonight-header-strip">
        <div>
          <h1 className="hero-title" style={{ fontSize: "clamp(1.75rem, 4vw, 2.5rem)" }}>
            My farms
          </h1>
          <p className="muted-text" style={{ marginBottom: 0 }}>
            No login required. Only your farm&apos;s ID, label, rounded place name, and last-opened
            time are stored on this device.
          </p>
        </div>
        <div className="badge-row">
          <Button variant="primary" onClick={() => setShowAddForm((prev) => !prev)}>
            {showAddForm ? "Close form" : "Add a farm"}
          </Button>
          <Button variant="secondary" onClick={handleTryDemo} disabled={busyDemo}>
            {busyDemo ? "Creating…" : "Try the demo"}
          </Button>
        </div>
      </div>

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {statusMessage}
      </div>

      {storageFallback && (
        <div style={{ marginBottom: "var(--sp-16)" }}>
          <Toast tone="watch">
            Browser storage is unavailable on this device. Saved farms are kept in memory for this
            tab only and will clear when you close it.
          </Toast>
        </div>
      )}

      {showAddForm && (
        <Card aria-label="Add a farm">
          <h2 className="section-heading">Add a farm profile</h2>
          <form className="stack" onSubmit={(e) => void handleAddFarm(e)}>
            <div className="farms-form-grid">
              <div>
                <label htmlFor="farm-name-input" className="mode-label">
                  First name or label
                </label>
                <input
                  id="farm-name-input"
                  className="text-input"
                  type="text"
                  maxLength={40}
                  required
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="farm-lat-input" className="mode-label">
                  Latitude (6–38 °N)
                </label>
                <input
                  id="farm-lat-input"
                  className="text-input"
                  type="number"
                  step="0.01"
                  min={6}
                  max={38}
                  required
                  value={lat}
                  onChange={(e) => setLat(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="farm-lon-input" className="mode-label">
                  Longitude (68–98 °E)
                </label>
                <input
                  id="farm-lon-input"
                  className="text-input"
                  type="number"
                  step="0.01"
                  min={68}
                  max={98}
                  required
                  value={lon}
                  onChange={(e) => setLon(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="farm-crop-select" className="mode-label">
                  Main crop class
                </label>
                <select
                  id="farm-crop-select"
                  className="mode-select"
                  value={cropClass}
                  onChange={(e) =>
                    setCropClass(e.target.value as "sensitive" | "moderate" | "hardy")
                  }
                >
                  <option value="sensitive">Sensitive (potato, tomato, chilli)</option>
                  <option value="moderate">Moderate (mustard, peas, chickpea)</option>
                  <option value="hardy">Hardy (wheat)</option>
                </select>
              </div>
              <div>
                <label htmlFor="farm-heater-select" className="mode-label">
                  Night heater
                </label>
                <select
                  id="farm-heater-select"
                  className="mode-select"
                  value={heaterType}
                  onChange={(e) =>
                    setHeaterType(e.target.value as "none" | "charcoal" | "coal" | "wood")
                  }
                >
                  <option value="none">None</option>
                  <option value="charcoal">Charcoal</option>
                  <option value="coal">Coal</option>
                  <option value="wood">Wood</option>
                </select>
              </div>
              <div>
                <label htmlFor="farm-pos-select" className="mode-label">
                  Field position
                </label>
                <select
                  id="farm-pos-select"
                  className="mode-select"
                  value={fieldPosition}
                  onChange={(e) => setFieldPosition(e.target.value as "flat" | "low_lying")}
                >
                  <option value="flat">Flat</option>
                  <option value="low_lying">Low-lying</option>
                </select>
              </div>
            </div>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={hasCalf}
                onChange={(e) => setHasCalf(e.target.checked)}
              />
              <span>Young calf on the farm</span>
            </label>

            {formError && <Toast tone="high">{formError}</Toast>}

            <div className="badge-row">
              <Button variant="primary" type="submit" disabled={submitting}>
                {submitting ? "Saving…" : "Save and open tonight"}
              </Button>
              <Button variant="secondary" onClick={() => setShowAddForm(false)}>
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      )}

      {farms.length === 0 ? (
        <EmptyState
          title="No farms saved on this device"
          message="Add a farm profile or click Try the demo to save a quick cold-night bookmark without creating an account."
          action={
            <div className="badge-row">
              <Button variant="primary" onClick={handleTryDemo} disabled={busyDemo}>
                Try the demo
              </Button>
              <Button variant="secondary" onClick={() => setShowAddForm(true)}>
                Add a farm
              </Button>
            </div>
          }
        />
      ) : (
        <div className="stack">
          <ul className="farms-list" aria-label="Saved farms">
            {farms.map((farm) => {
              const isExpired = expiredIds[farm.id] === true;
              if (isExpired) {
                return (
                  <li key={farm.id}>
                    <Card aria-label={`Expired farm ${farm.first_name}`}>
                      <h2 className="section-heading">This farm has expired</h2>
                      <p className="muted-text">
                        <strong>{farm.first_name}</strong> ({farm.place_label}) is no longer
                        available on the server. Demo households expire automatically after 14 days.
                      </p>
                      <Button
                        variant="secondary"
                        onClick={() => handleForget(farm.id, farm.first_name)}
                      >
                        Remove
                      </Button>
                    </Card>
                  </li>
                );
              }

              const isEditing = editingId === farm.id;
              return (
                <li key={farm.id}>
                  <Card aria-label={`Saved farm ${farm.first_name}`}>
                    <div className="tonight-header-strip" style={{ marginBottom: 0 }}>
                      <div>
                        <h2 className="section-heading" style={{ marginBottom: "var(--sp-4)" }}>
                          {farm.first_name}
                        </h2>
                        <p className="muted-text" style={{ margin: 0 }}>
                          {farm.place_label} · Last opened {formatLastOpenedIst(farm.last_opened)}{" "}
                          IST
                        </p>
                      </div>
                      <div className="badge-row">
                        <Link
                          href={`/tonight/?hh=${encodeURIComponent(farm.id)}`}
                          className="btn btn-primary"
                        >
                          Open
                        </Link>
                        {!isEditing && (
                          <Button
                            variant="secondary"
                            onClick={() => startRename(farm.id, farm.first_name)}
                          >
                            Rename
                          </Button>
                        )}
                        <Button
                          variant="secondary"
                          onClick={() => handleForget(farm.id, farm.first_name)}
                        >
                          Forget
                        </Button>
                      </div>
                    </div>

                    {isEditing && (
                      <form
                        className="advisor-form"
                        style={{ marginTop: "var(--sp-12)" }}
                        onSubmit={(e) => {
                          e.preventDefault();
                          commitRename(farm.id);
                        }}
                      >
                        <label htmlFor={`rename-${farm.id}`} className="sr-only">
                          New local label for {farm.first_name}
                        </label>
                        <input
                          id={`rename-${farm.id}`}
                          className="text-input"
                          type="text"
                          maxLength={40}
                          value={draftName}
                          onChange={(e) => setDraftName(e.target.value)}
                        />
                        <Button variant="primary" type="submit" disabled={!draftName.trim()}>
                          Save label
                        </Button>
                        <Button variant="secondary" onClick={() => setEditingId(null)}>
                          Cancel
                        </Button>
                      </form>
                    )}
                  </Card>
                </li>
              );
            })}
          </ul>

          <div className="badge-row">
            <Button variant="secondary" onClick={handleForgetAll}>
              Forget all on this device
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
