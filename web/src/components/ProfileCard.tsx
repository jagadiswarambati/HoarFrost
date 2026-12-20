import type { HouseholdProfile } from "@/lib/api";

export function ProfileCard({ profile }: { profile: HouseholdProfile }) {
  return (
    <section className="card" aria-labelledby="profile-heading">
      <h2 id="profile-heading" className="section-heading">
        Household profile
      </h2>
      <dl className="profile-grid">
        <div>
          <dt>Name</dt>
          <dd>{profile.first_name}</dd>
        </div>
        <div>
          <dt>Location (rounded)</dt>
          <dd>
            {profile.lat_rounded.toFixed(2)}° N, {profile.lon_rounded.toFixed(2)}° E
          </dd>
        </div>
        <div>
          <dt>Crops</dt>
          <dd>{profile.crops.length > 0 ? profile.crops.join(", ") : "None"}</dd>
        </div>
        <div>
          <dt>Animals</dt>
          <dd>{profile.animals.length > 0 ? profile.animals.join(", ") : "None"}</dd>
        </div>
        <div>
          <dt>Heater</dt>
          <dd>{profile.heater_type}</dd>
        </div>
        <div>
          <dt>Field position</dt>
          <dd>{profile.field_position.replace("_", " ")}</dd>
        </div>
      </dl>
    </section>
  );
}
