const path = require("path");
const fs = require("fs");
const { chromium } = require("playwright");

const HH_ID = "11111111-1111-4111-8111-111111111111";
const OUT_DIR = path.resolve(__dirname, "..", "docs", "screenshots");
fs.mkdirSync(OUT_DIR, { recursive: true });

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    serviceWorkers: "block",
  });
  const page = await context.newPage();

  await page.route(`**/households/${HH_ID}`, (r) =>
    r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        household_id: HH_ID,
        first_name: "Ramesh",
        language: "hi-IN",
        lat_rounded: 28.3,
        lon_rounded: 74.96,
        crops: ["sensitive"],
        animals: ["calf"],
        heater_type: "charcoal",
        field_position: "low_lying",
        created_at: "2026-12-20T16:00:00+05:30",
      }),
    })
  );
  await page.route("**/scenarios", (r) =>
    r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ scenarios: [] }),
    })
  );
  await page.route(`**/tonight/${HH_ID}*`, (r) =>
    r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        household_id: HH_ID,
        anchor_date: "2026-12-20",
        data_source: "cache",
        generated_at: "2026-12-20T16:00:00+05:30",
        model_version: "1.0.0",
        params_version: "0.1.0-heuristic",
        window_start: "2026-12-20T22:00:00+05:30",
        window_end: "2026-12-21T07:00:00+05:30",
        assessment: {
          level: "HIGH",
          worst_hour: "2026-12-21T04:00:00+05:30",
          t_ground_c: -0.9,
          t_2m_c: 2.1,
          cloud_pct: 5,
          wind_ms: 0.6,
          dew_point_c: -1.1,
          threshold_c: 1.0,
          margin_c: -1.9,
          uncertain: false,
          visible_frost_likely: true,
          cold_risk: true,
          frost_module_active: true,
          usable_hours: 9,
          window_start: "2026-12-20T22:00:00+05:30",
          window_end: "2026-12-21T07:00:00+05:30",
          rules_version: "1.0.0",
          params_version: "0.1.0-heuristic",
        },
        inputs: [
          { time: "2026-12-20T22:00:00+05:30", temp_2m_c: 6.2, dew_point_c: 0.5, cloud_cover_pct: 10, wind_ms: 1.0 },
          { time: "2026-12-21T01:00:00+05:30", temp_2m_c: 3.9, dew_point_c: -0.4, cloud_cover_pct: 5, wind_ms: 0.8 },
          { time: "2026-12-21T04:00:00+05:30", temp_2m_c: 2.1, dew_point_c: -1.1, cloud_cover_pct: 5, wind_ms: 0.6 },
          { time: "2026-12-21T07:00:00+05:30", temp_2m_c: 3.5, dew_point_c: -0.2, cloud_cover_pct: 10, wind_ms: 1.2 },
        ],
        modules: [],
        advice: {
          text_hi: "रमेश, शाम को हल्की सिंचाई करें।",
          text_en: "Ramesh, do light irrigation this evening.",
          actions: [],
          numbers_used: [-1],
          cold_risk: true,
          hindi_reviewed: false,
          simulated: true,
        },
        warnings: [],
      }),
    })
  );
  await page.route(`**/households/${HH_ID}/analytics*`, (r) =>
    r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        household_id: HH_ID,
        crop: "sensitive",
        threshold_c: 1.0,
        data_source: "recomputed",
        nights: [
          { date: "2026-12-16", level: "LOW", min_temp_c: 9.2, ground_temp_c: 6.8, threshold_c: 1.0, data_source: "recomputed", actions_done: 0, actions_total: 0 },
          { date: "2026-12-17", level: "WATCH", min_temp_c: 4.5, ground_temp_c: 1.9, threshold_c: 1.0, data_source: "recomputed", actions_done: 0, actions_total: 0 },
          { date: "2026-12-18", level: "HIGH", min_temp_c: 2.1, ground_temp_c: -0.9, threshold_c: 1.0, data_source: "recomputed", actions_done: 0, actions_total: 0 },
          { date: "2026-12-19", level: "HIGH", min_temp_c: 1.8, ground_temp_c: -1.2, threshold_c: 1.0, data_source: "stored", actions_done: 2, actions_total: 3 },
        ],
        months: [
          { month: "2026-01", nights_high: 9, nights_watch: 7, nights_low: 15, nights_insufficient: 0, mean_min_ground_c: 2.1, coldest_c: -1.6, coldest_date: "2026-01-12", data_source: "recomputed" },
          { month: "2026-02", nights_high: 3, nights_watch: 6, nights_low: 19, nights_insufficient: 0, mean_min_ground_c: 4.2, coldest_c: 0.4, coldest_date: "2026-02-05", data_source: "recomputed" },
          { month: "2026-10", nights_high: 0, nights_watch: 0, nights_low: 31, nights_insufficient: 0, mean_min_ground_c: 12.1, coldest_c: 8.5, coldest_date: "2026-10-30", data_source: "recomputed" },
          { month: "2026-11", nights_high: 0, nights_watch: 3, nights_low: 27, nights_insufficient: 0, mean_min_ground_c: 6.4, coldest_c: 1.8, coldest_date: "2026-11-28", data_source: "recomputed" },
          { month: "2026-12", nights_high: 4, nights_watch: 6, nights_low: 9, nights_insufficient: 0, mean_min_ground_c: 1.9, coldest_c: -1.2, coldest_date: "2026-12-19", data_source: "recomputed" },
        ],
        summary: {
          high_nights_12m: 16,
          watch_nights_12m: 22,
          worst_month: "2026-01",
          coldest_c: -1.6,
          coldest_date: "2026-01-12",
          first_frost_date: "2026-01-03",
          last_frost_date: "2026-12-19",
          longest_high_run: 3,
          this_winter_vs_last_pct: null,
        },
        note: "Past nights and monthly counts are recomputed from model weather data with the same rules, not sensor readings.",
      }),
    })
  );

  const targets = [
    { name: "home", path: "/" },
    { name: "tonight", path: `/tonight/?hh=${HH_ID}` },
    { name: "analytics", path: `/analytics/?hh=${HH_ID}` },
    { name: "architecture", path: "/architecture/" },
  ];

  for (const t of targets) {
    for (const theme of ["dark", "light"]) {
      await page.goto(`http://127.0.0.1:4173${t.path}`);
      await page.evaluate((th) => {
        window.localStorage.setItem("hoarfrost.theme.v1", th);
        document.documentElement.setAttribute("data-theme", th);
        document.documentElement.style.colorScheme = th;
      }, theme);
      await page.waitForTimeout(350);
      await page.screenshot({ path: path.join(OUT_DIR, `${t.name}-${theme}.png`), fullPage: false });
    }
  }
  await browser.close();
  console.log("Captured 8 screenshots to", OUT_DIR);
})();
