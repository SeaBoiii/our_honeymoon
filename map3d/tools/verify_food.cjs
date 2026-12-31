/* Check the halal food guide: layout, filters, and every link between it and the journal.
   Accepts the same browser and site environment variables as verify_playback.cjs. */
const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");
const base =
  (process.env.ATLAS_URL || "http://127.0.0.1:8796").replace(/\/$/, "") + "/";

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const page = await browser.newPage({ reducedMotion: "reduce" });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    for (const width of [320, 375, 768, 1440]) {
      await page.setViewportSize({ width, height: 844 });
      await page.goto(base + "food/");
      await page.evaluate(() => document.fonts.ready);
      assert.equal(
        await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        ),
        0,
        width + "px overflows",
      );
    }
    const total = await page.locator(".place").count();
    assert.ok(total > 30);
    assert.equal(await page.locator(".dinners li").count(), 13);
    for (const kind of ["eat", "shop", "pray", "all"]) {
      await page.locator(`.filters [data-kind="${kind}"]`).click();
      const wrong = await page.evaluate(
        (k) =>
          [...document.querySelectorAll(".place")].filter(
            (p) =>
              p.checkVisibility() !== (k === "all" || p.dataset.kind === k),
          ).length,
        kind,
      );
      assert.equal(wrong, 0, kind + " filter");
      assert.equal(
        await page.locator('.filters [aria-pressed="true"]').count(),
        1,
      );
    }
    // Every link between the two pages lands on something.
    const ids = (p) =>
      p.evaluate(() => [...document.querySelectorAll("[id]")].map((e) => e.id));
    const foodIds = await ids(page);
    const toDays = await page
      .locator('a[href^="../#"]')
      .evaluateAll((a) => a.map((x) => x.hash.slice(1)));
    const quoted = await page.locator(".place").count();
    await page.goto(base);
    const dayIds = await ids(page);
    for (const id of toDays) assert.ok(dayIds.includes(id), id);
    const toFood = await page
      .locator('a[href^="food/#"]')
      .evaluateAll((a) => a.map((x) => x.hash.slice(1)));
    assert.ok(toFood.length >= 10);
    for (const id of toFood) assert.ok(foodIds.includes(id), id);
    assert.ok(
      (await page.locator(".food-teaser").innerText()).includes(quoted + " places"),
      "the guide quotes the wrong number of places",
    );
    const plain = await browser.newPage({ javaScriptEnabled: false });
    await plain.goto(base + "food/");
    assert.ok(!(await plain.locator(".filters").isVisible()));
    assert.equal(await plain.locator(".place:visible").count(), total);
    assert.deepEqual(errors, []);
    console.log(
      `${total} places, 13 dinners, three filters and ${toDays.length + toFood.length} links between the guide and the journal passed.`,
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
