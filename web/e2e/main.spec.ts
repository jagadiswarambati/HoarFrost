import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const HH_ID = "11111111-1111-4111-8111-111111111111";

test.describe("Hoarfrost E2E", () => {
  test.use({ serviceWorkers: "block" });

  test("judge path with mocked API passes axe on / and /tonight/", async ({ page }) => {
    await page.route("**/households", async (route) => {
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({ household_id: HH_ID }),
      });
    });

    await page.route(`**/households/${HH_ID}`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          household_id: HH_ID,
          first_name: "रमेश",
          language: "hi-IN",
          lat_rounded: 28.3,
          lon_rounded: 74.96,
          crops: ["sensitive"],
          animals: ["calf"],
          heater_type: "charcoal",
          field_position: "low_lying",
          created_at: "2026-12-20T16:00:00+05:30",
        }),
      });
    });

    const scenarioFixture = {
      id: "sample_cold",
      label: "Synthetic test fixture (not real historical weather)",
      place: "Test Cold Site (synthetic)",
      night_date: "2026-12-20",
      source_url: "synthetic://unit-test-fixture",
    };

    await page.route("**/scenarios", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ scenarios: [scenarioFixture] }),
      });
    });

    await page.route(`**/tonight/${HH_ID}*`, async (route) => {
      const reqUrl = route.request().url();
      const isReplay = reqUrl.includes("scenario=sample_cold");
      const is8pm = reqUrl.includes("kind=8pm");
      const frostMod = {
        name: "frost",
        level: "HIGH",
        trigger_c: 1.0,
        reason: "Estimated ground temperature vs crop threshold.",
        actions: [],
      };
      const modules = isReplay
        ? is8pm
          ? [
              frostMod,
              {
                name: "livestock",
                level: "HIGH",
                trigger_c: 7.0,
                reason: "Minimum 2 m temperature at or below calf trigger.",
                actions: [],
              },
              {
                name: "heater",
                level: "HIGH",
                trigger_c: 10.0,
                reason: "Solid-fuel heater at or below reminder trigger.",
                actions: [],
              },
            ]
          : [frostMod]
        : [frostMod];
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          household_id: HH_ID,
          anchor_date: "2026-12-20",
          data_source: isReplay ? "replay" : "live",
          scenario: isReplay ? scenarioFixture : null,
          modules,
          generated_at: "2026-12-20T16:00:00+05:30",
          model_version: "1.0.0",
          params_version: "0.1.0-heuristic",
          window_start: "2026-12-20T22:00:00+05:30",
          window_end: "2026-12-21T07:00:00+05:30",
          assessment: {
            level: "HIGH",
            worst_hour: "2026-12-21T05:00:00+05:30",
            t_ground_c: isReplay ? -1.4 : 0.2,
            t_2m_c: 3.2,
            cloud_pct: 5,
            wind_ms: 0.5,
            dew_point_c: -0.5,
            threshold_c: 1.0,
            margin_c: -0.8,
            uncertain: true,
            visible_frost_likely: true,
            cold_risk: true,
            frost_module_active: true,
            usable_hours: 9,
            window_start: "2026-12-20T22:00:00+05:30",
            window_end: "2026-12-21T07:00:00+05:30",
            rules_version: "1.0.0",
            params_version: "0.1.0-heuristic",
          },
          advice: {
            text_hi: "रमेश, आज रात पाले का खतरा है।",
            text_en: "Ramesh, frost risk is HIGH tonight.",
            actions: [],
            numbers_used: [0],
            cold_risk: true,
            hindi_reviewed: false,
            simulated: true,
          },
          warnings: isReplay
            ? ["Replay of a recorded night: Test Cold Site (synthetic), 2026-12-20. Not live data."]
            : [],
        }),
      });
    });

    await page.route(`**/calls/${HH_ID}/run`, async (route) => {
      const reqBody = (route.request().postDataJSON() ?? {}) as { scenario?: string };
      const isReplay = reqBody.scenario === "sample_cold";
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          call_id: isReplay ? "2026-12-20-4pm-replay" : "2026-12-20-4pm-test",
          kind: "4pm",
          text_hi: "रमेश, शाम को हल्की सिंचाई करें।",
          text_en: "Ramesh, do light irrigation this evening.",
          actions: [
            {
              action_id: "frost_light_irrigation",
              rank: 1,
              text_hi: "शाम को हल्की सिंचाई करें।",
              text_en: "Do light irrigation this evening.",
              status: "pending",
            },
            {
              action_id: "frost_cover_seedlings",
              rank: 2,
              text_hi: "पौधों और सब्ज़ियों को पुआल या पॉलिथीन से ढक दें।",
              text_en: "Cover seedlings and vegetables with straw or polythene.",
              status: "pending",
            },
          ],
          audio_url: null,
          audio_status: "unavailable",
          data_source: isReplay ? "replay" : "live",
          scenario: isReplay ? scenarioFixture : null,
          simulated: true,
          generated_at: "2026-12-20T16:00:00+05:30",
        }),
      });
    });

    await page.route(`**/actions/${HH_ID}/frost_light_irrigation/confirm`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          action_id: "frost_light_irrigation",
          status: "done",
          changed: true,
          updated_at: "2026-12-20T16:05:00+05:30",
          summary: { total: 2, done: 1, skipped: 0, pending: 1 },
        }),
      });
    });

    await page.goto("/");
    await expect(page.getByRole("button", { name: "Try the demo" })).toBeVisible();
    const pauseBtn = page.getByRole("button", { name: "Pause slideshow" });
    await expect(pauseBtn).toHaveAttribute("aria-pressed", "false");
    await pauseBtn.click();
    await expect(page.getByRole("button", { name: "Play slideshow" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    const homeAxe = await new AxeBuilder({ page }).analyze();
    const homeSerious = homeAxe.violations.filter((v) =>
      ["serious", "critical"].includes(v.impact ?? "")
    );
    expect(homeSerious).toEqual([]);

    await page.getByRole("button", { name: "Try the demo" }).click();
    await page.waitForURL(`**/tonight/?hh=${HH_ID}`);
    await expect(page.getByText("High frost risk").first()).toBeVisible();

    await page.getByRole("button", { name: "Play evening voice alert" }).click();
    await expect(page.getByText("रमेश, शाम को हल्की सिंचाई करें।")).toBeVisible();
    const doneBtn = page.getByRole("button", { name: /Done/i }).first();
    await doneBtn.click();
    await expect(page.getByText("1 of 2 actions done")).toBeVisible();
    await expect(doneBtn).toHaveAttribute("aria-pressed", "true");
    await expect(doneBtn).toHaveCSS("background-color", /rgb\((124, 203, 242|156, 217, 246)\)/);

    const tonightAxe = await new AxeBuilder({ page }).analyze();
    const tonightSerious = tonightAxe.violations.filter((v) =>
      ["serious", "critical"].includes(v.impact ?? "")
    );
    expect(tonightSerious).toEqual([]);

    // Switch to replay mode and verify persistent banner, title, and transcript label (L9, H-3)
    await page.getByLabel("Data mode", { exact: true }).selectOption("sample_cold");
    const expectedBanner =
      "Replay of a recorded night: Test Cold Site (synthetic), 2026-12-20. Not live data.";
    await expect(page.getByRole("status").first()).toContainText(expectedBanner);
    await expect(page).toHaveTitle(/Replay: Test Cold Site \(synthetic\), 2026-12-20/);
    await page.getByLabel("Call time", { exact: true }).selectOption("8pm");
    await expect(page.getByRole("heading", { name: "Frost protection" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Livestock cold care" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Heater safety (8 PM)" })).toBeVisible();
    await page.getByRole("button", { name: "Play evening voice alert" }).click();
    await expect(page.getByRole("status")).toHaveCount(2);

    const replayAxe = await new AxeBuilder({ page }).analyze();
    const replaySerious = replayAxe.violations.filter((v) =>
      ["serious", "critical"].includes(v.impact ?? "")
    );
    expect(replaySerious).toEqual([]);

    // Check 320px viewport has no horizontal scroll (RULES.md X-5)
    await page.setViewportSize({ width: 320, height: 640 });
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(scrollWidth).toBeLessThanOrEqual(321);
  });

  test("/architecture renders SVGs with alt text, opens Text version, passes axe, 320px safe", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(
      page.getByRole("contentinfo").getByRole("link", { name: "How it works" })
    ).toBeVisible();
    await page.goto("/architecture/");
    await expect(page.getByRole("heading", { name: "How Hoarfrost works" })).toBeVisible();

    const imgs = page.locator("img.diagram-img");
    const count = await imgs.count();
    expect(count).toBe(6);
    for (let i = 0; i < count; i++) {
      const img = imgs.nth(i);
      const alt = await img.getAttribute("alt");
      expect(alt && alt.trim().length > 10).toBe(true);
      const loaded = await img.evaluate(
        (el) => el instanceof HTMLImageElement && el.complete && el.naturalWidth > 0
      );
      expect(loaded).toBe(true);
    }

    const summaries = page.locator("summary.text-version-summary");
    const sCount = await summaries.count();
    expect(sCount).toBe(count);
    for (let i = 0; i < sCount; i++) {
      await summaries.nth(i).click();
    }
    await expect(page.locator("details.text-version[open]")).toHaveCount(count);

    const archAxe = await new AxeBuilder({ page }).analyze();
    const archSerious = archAxe.violations.filter((v) =>
      ["serious", "critical"].includes(v.impact ?? "")
    );
    expect(archSerious).toEqual([]);

    await page.setViewportSize({ width: 320, height: 640 });
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(scrollWidth).toBeLessThanOrEqual(321);
  });

  test("/styleguide/ renders tokens & components, passes axe, and supports keyboard nav", async ({
    page,
  }) => {
    await page.goto("/styleguide/");
    await expect(page.getByRole("heading", { name: "Design system styleguide" })).toBeVisible();

    // First Tab lands on the skip link
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();

    // Language toggle updates <html lang>
    await page.getByRole("button", { name: "हिं" }).first().click();
    await expect(page.locator("html")).toHaveAttribute("lang", "hi");

    const sgAxe = await new AxeBuilder({ page }).analyze();
    const sgSerious = sgAxe.violations.filter((v) =>
      ["serious", "critical"].includes(v.impact ?? "")
    );
    expect(sgSerious).toEqual([]);

    await page.setViewportSize({ width: 320, height: 640 });
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(scrollWidth).toBeLessThanOrEqual(321);
  });

  test("/tonight/ passes axe in LOW, WATCH, HIGH, and INSUFFICIENT_DATA states (F2)", async ({
    page,
  }) => {
    await page.route(`**/households/${HH_ID}`, async (route) => {
      await route.fulfill({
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
      });
    });

    await page.route("**/scenarios", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ scenarios: [] }),
      });
    });

    const states = [
      { level: "LOW", tGround: 5.2, cloud: 70, wind: 3.0, usable: 9, coldRisk: false },
      { level: "WATCH", tGround: 2.0, cloud: 20, wind: 1.5, usable: 9, coldRisk: true },
      { level: "HIGH", tGround: -0.8, cloud: 0, wind: 0.3, usable: 9, coldRisk: true },
      {
        level: "INSUFFICIENT_DATA",
        tGround: null,
        cloud: null,
        wind: null,
        usable: 3,
        coldRisk: false,
      },
    ];

    for (const s of states) {
      await page.route(`**/tonight/${HH_ID}*`, async (route) => {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            household_id: HH_ID,
            anchor_date: "2026-12-20",
            data_source: "replay",
            scenario: {
              id: `state_${s.level.toLowerCase()}`,
              label: `Synthetic ${s.level} test`,
              place: "Test Site",
              night_date: "2026-12-20",
              source_url: "synthetic://test",
            },
            modules: [],
            inputs:
              s.usable >= 6
                ? [
                    {
                      time: "2026-12-20T22:00:00+05:30",
                      temp_2m_c: s.tGround !== null ? s.tGround + 2.5 : null,
                      dew_point_c: 0,
                      cloud_cover_pct: s.cloud,
                      wind_ms: s.wind,
                    },
                    {
                      time: "2026-12-21T04:00:00+05:30",
                      temp_2m_c: s.tGround !== null ? s.tGround + 2.0 : null,
                      dew_point_c: -1,
                      cloud_cover_pct: s.cloud,
                      wind_ms: s.wind,
                    },
                  ]
                : [],
            generated_at: "2026-12-20T16:00:00+05:30",
            model_version: "1.0.0",
            params_version: "0.1.0-heuristic",
            window_start: "2026-12-20T22:00:00+05:30",
            window_end: "2026-12-21T07:00:00+05:30",
            assessment: {
              level: s.level,
              worst_hour: s.usable >= 6 ? "2026-12-21T04:00:00+05:30" : null,
              t_ground_c: s.tGround,
              t_2m_c: s.tGround !== null ? s.tGround + 2.0 : null,
              cloud_pct: s.cloud,
              wind_ms: s.wind,
              dew_point_c: s.tGround !== null ? -0.5 : null,
              threshold_c: s.usable >= 6 ? 1.0 : null,
              margin_c: s.tGround !== null ? s.tGround - 1.0 : null,
              uncertain: false,
              visible_frost_likely: s.level === "HIGH",
              cold_risk: s.coldRisk,
              frost_module_active: true,
              usable_hours: s.usable,
              window_start: "2026-12-20T22:00:00+05:30",
              window_end: "2026-12-21T07:00:00+05:30",
              rules_version: "1.0.0",
              params_version: "0.1.0-heuristic",
            },
            advice: {
              text_hi: "परीक्षण",
              text_en: "Test message",
              actions: [],
              numbers_used: [],
              cold_risk: s.coldRisk,
              hindi_reviewed: false,
              simulated: true,
            },
            warnings: [],
          }),
        });
      });

      await page.goto(`/tonight/?hh=${HH_ID}&scenario=state_${s.level.toLowerCase()}`);
      await expect(page.getByRole("heading", { name: "Tonight's cold-night plan" })).toBeVisible();
      if (s.level === "INSUFFICIENT_DATA") {
        await expect(page.getByRole("meter")).toHaveCount(0);
      } else {
        await expect(page.getByRole("meter").first()).toBeVisible();
      }
      const axe = await new AxeBuilder({ page }).analyze();
      const serious = axe.violations.filter((v) =>
        ["serious", "critical"].includes(v.impact ?? "")
      );
      expect(serious).toEqual([]);
      await page.unroute(`**/tonight/${HH_ID}*`);
    }
  });

  test("/trends/ renders heat strip, trend chart, honesty notice, passes axe, and fits 320px (F3)", async ({
    page,
  }) => {
    const nights = [
      {
        date: "2026-12-16",
        level: "LOW",
        min_temp_c: 9.2,
        ground_temp_c: 6.8,
        threshold_c: 1.0,
        data_source: "recomputed",
        actions_done: 0,
        actions_total: 0,
      },
      {
        date: "2026-12-17",
        level: "WATCH",
        min_temp_c: 4.5,
        ground_temp_c: 1.9,
        threshold_c: 1.0,
        data_source: "recomputed",
        actions_done: 0,
        actions_total: 0,
      },
      {
        date: "2026-12-18",
        level: "HIGH",
        min_temp_c: 2.1,
        ground_temp_c: -0.9,
        threshold_c: 1.0,
        data_source: "recomputed",
        actions_done: 0,
        actions_total: 0,
      },
      {
        date: "2026-12-19",
        level: "HIGH",
        min_temp_c: 1.8,
        ground_temp_c: -1.2,
        threshold_c: 1.0,
        data_source: "stored",
        actions_done: 2,
        actions_total: 3,
      },
    ];

    await page.route(`**/households/${HH_ID}/history*`, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          nights,
          summary: {
            nights_at_risk: 3,
            coldest_night: "2026-12-19",
            coldest_temp_c: -1.2,
            adherence_pct: 66.7,
          },
          note: "Past nights are recomputed from model weather data with the same rules, not sensor readings.",
        }),
      });
    });

    await page.goto(`/trends/?hh=${HH_ID}`);
    await expect(page.getByRole("heading", { name: "Past cold-night trends" })).toBeVisible();
    await expect(
      page.getByText(
        "Past nights are recomputed from model weather data with the same rules, not sensor readings."
      )
    ).toBeVisible();
    await expect(
      page.getByText("2 of the last 4 nights were HIGH risk; the coldest was -1.2 °C on 19 Dec.")
    ).toBeVisible();
    await expect(page.getByRole("listitem")).toHaveCount(4);

    await page.getByRole("button", { name: "Show as table" }).click();
    await expect(page.getByRole("button", { name: "Hide table" })).toBeVisible();

    const axe = await new AxeBuilder({ page }).analyze();
    const serious = axe.violations.filter((v) => ["serious", "critical"].includes(v.impact ?? ""));
    expect(serious).toEqual([]);

    await page.setViewportSize({ width: 320, height: 640 });
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(scrollWidth).toBeLessThanOrEqual(321);
  });

  test("/advisor/ makes zero localhost:11434 requests before click (FR-7), answers via rules, passes axe", async ({
    page,
  }) => {
    const ollamaRequests: string[] = [];
    page.on("request", (req) => {
      if (req.url().includes(":11434")) {
        ollamaRequests.push(req.url());
      }
    });

    await page.route(`**/households/${HH_ID}`, async (route) => {
      await route.fulfill({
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
      });
    });

    await page.route(`**/tonight/${HH_ID}*`, async (route) => {
      await route.fulfill({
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
            t_ground_c: -0.8,
            t_2m_c: 3.2,
            cloud_pct: 10,
            wind_ms: 1.1,
            dew_point_c: -1.0,
            threshold_c: 1.0,
            margin_c: -1.8,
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
          advice: {
            text_hi: "परीक्षण",
            text_en: "Test",
            actions: [],
            numbers_used: [],
            cold_risk: true,
            hindi_reviewed: false,
            simulated: true,
          },
          warnings: [],
        }),
      });
    });

    await page.route("**/advisor/context", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          context_id: "ctx-e2e",
          system_prompt: "sys",
          user_message: "usr",
          facts: {
            level: "HIGH",
            data_source: "cache",
            min_temp_c: 3.2,
            ground_temp_c: -0.8,
            cloud_pct: 10,
            wind_ms: 1.1,
            dew_point_c: -1.0,
            threshold_c: 1.0,
            margin_c: -1.8,
            summary_line: "risk level HIGH, tonight's minimum 3.2 °C, cloud 10 %, wind 1.1 m/s",
          },
          allowed_action_ids: ["frost_high_irrigate"],
          allowed_numbers: [3.2, -0.8, 10, 1.1],
          prompt_version: "advisor_v1.0.0",
          max_tokens: 250,
          rules_answer: "Frost guidance (level: HIGH): apply light irrigation this evening.",
        }),
      });
    });

    await page.goto(`/advisor/?hh=${HH_ID}`);
    await expect(page.getByRole("heading", { name: "Cold-night advisor" })).toBeVisible();
    await expect(page.getByText(/tonight's minimum 3.2 °C/)).toBeVisible();

    // FR-7: NO request to Ollama before user clicks "Use my local AI"
    expect(ollamaRequests).toEqual([]);

    await page.getByRole("button", { name: "Should I irrigate tonight?" }).click();
    await expect(
      page.getByText("Frost guidance (level: HIGH): apply light irrigation this evening.")
    ).toBeVisible();
    expect(ollamaRequests).toEqual([]);

    const axe = await new AxeBuilder({ page }).analyze();
    const serious = axe.violations.filter((v) => ["serious", "critical"].includes(v.impact ?? ""));
    expect(serious).toEqual([]);

    await page.setViewportSize({ width: 320, height: 640 });
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(scrollWidth).toBeLessThanOrEqual(321);
  });

  test("/farms/ shows NavBar switcher, handles expired farm (E70), keyboard & axe (F6a)", async ({
    page,
  }) => {
    const expiredId = "99999999-9999-4999-8999-999999999999";
    await page.addInitScript(
      ({ hhId, expId }) => {
        window.localStorage.setItem(
          "hoarfrost.farms.v1",
          JSON.stringify([
            {
              id: hhId,
              first_name: "Ramesh",
              place_label: "Demo location (Churu area)",
              last_opened: "2026-12-20T10:30:00.000Z",
            },
            {
              id: expId,
              first_name: "Expired Plot",
              place_label: "27.00° N, 74.00° E",
              last_opened: "2026-12-01T10:30:00.000Z",
            },
          ])
        );
      },
      { hhId: HH_ID, expId: expiredId }
    );

    await page.route(`**/households/${HH_ID}`, async (route) => {
      await route.fulfill({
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
      });
    });

    await page.route(`**/households/${expiredId}`, async (route) => {
      await route.fulfill({
        status: 404,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "not_found", message: "Household not found.", request_id: "req-exp" },
        }),
      });
    });

    await page.goto("/farms/");
    await expect(page.getByRole("heading", { name: "My farms" })).toBeVisible();
    await expect(page.getByLabel("Switch saved farm")).toBeVisible();
    await expect(page.getByRole("link", { name: "Sign in" })).toHaveCount(0);
    await expect(page.getByText("This farm has expired")).toBeVisible();

    // Keyboard Tab works cleanly
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();

    const axe = await new AxeBuilder({ page }).analyze();
    const serious = axe.violations.filter((v) => ["serious", "critical"].includes(v.impact ?? ""));
    expect(serious).toEqual([]);

    await page.getByRole("button", { name: "Remove" }).click();
    await expect(page.getByText("This farm has expired")).toHaveCount(0);

    await page.setViewportSize({ width: 320, height: 640 });
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(scrollWidth).toBeLessThanOrEqual(321);
  });
});

test.describe("PWA & offline service worker (F7)", () => {
  test.use({ serviceWorkers: "allow" });

  test("PWA manifest, icons, sw.js cache shell + /tonight and show EN/HI offline stale banner", async ({
    page,
    context,
    request,
  }) => {
    const manifestRes = await request.get("http://127.0.0.1:4173/manifest.webmanifest");
    expect(manifestRes.status()).toBe(200);
    const manifest = (await manifestRes.json()) as { name?: string; icons?: unknown[] };
    expect(manifest.name).toContain("Hoarfrost");
    expect((manifest.icons ?? []).length).toBeGreaterThanOrEqual(2);

    const icon192 = await request.get("http://127.0.0.1:4173/icons/icon-192.png");
    const icon512 = await request.get("http://127.0.0.1:4173/icons/icon-512.png");
    const swRes = await request.get("http://127.0.0.1:4173/sw.js");
    expect(icon192.status()).toBe(200);
    expect(icon512.status()).toBe(200);
    expect(swRes.status()).toBe(200);

    await context.route(`**/households/${HH_ID}`, async (route) => {
      await route.fulfill({
        status: 200,
        headers: {
          "content-type": "application/json",
          "access-control-allow-origin": "*",
        },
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
      });
    });

    await context.route(`**/tonight/${HH_ID}*`, async (route) => {
      await route.fulfill({
        status: 200,
        headers: {
          "content-type": "application/json",
          "access-control-allow-origin": "*",
        },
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
            level: "LOW",
            worst_hour: "2026-12-21T04:00:00+05:30",
            t_ground_c: 5.0,
            t_2m_c: 7.0,
            cloud_pct: 60,
            wind_ms: 2.0,
            dew_point_c: 2.0,
            threshold_c: 1.0,
            margin_c: 4.0,
            uncertain: false,
            visible_frost_likely: false,
            cold_risk: false,
            frost_module_active: true,
            usable_hours: 9,
            window_start: "2026-12-20T22:00:00+05:30",
            window_end: "2026-12-21T07:00:00+05:30",
            rules_version: "1.0.0",
            params_version: "0.1.0-heuristic",
          },
          advice: {
            text_hi: "परीक्षण",
            text_en: "Test",
            actions: [],
            numbers_used: [],
            cold_risk: false,
            hindi_reviewed: false,
            simulated: true,
          },
          warnings: [],
        }),
      });
    });

    await page.goto(`/tonight/?hh=${HH_ID}`);
    await expect(page.getByText("Low risk").first()).toBeVisible();
    await expect(page.getByText(/you are offline\./)).toHaveCount(0);

    // Wait for service worker activation & reload once online so /tonight API + shell are cached.
    await page.evaluate(async () => {
      await navigator.serviceWorker.ready;
    });
    await page.reload();
    await expect(page.getByText("Low risk").first()).toBeVisible();

    // Switch browser context offline (DevTools Offline equivalent) and reload.
    await context.setOffline(true);
    await page.reload();
    await expect(page.getByText("Low risk").first()).toBeVisible();
    await expect(page.getByText(/Last updated \d{2}:\d{2} IST, you are offline\./)).toBeVisible();
    await expect(page.getByText(/अंतिम अपडेट \d{2}:\d{2} IST, आप ऑफ़लाइन हैं।/)).toBeVisible();

    const axe = await new AxeBuilder({ page }).analyze();
    const serious = axe.violations.filter((v) => ["serious", "critical"].includes(v.impact ?? ""));
    expect(serious).toEqual([]);
  });
});
