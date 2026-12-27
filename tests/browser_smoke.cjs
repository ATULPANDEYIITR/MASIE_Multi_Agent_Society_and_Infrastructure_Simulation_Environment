const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const baseUrl = process.env.MASIE_BASE_URL || "http://127.0.0.1:18765";

async function main() {
  const browser = await chromium.launch({ headless: true });
  try {
    const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    await desktop.goto(baseUrl, { waitUntil: "domcontentloaded" });
    assert.match(await desktop.title(), /MASIE Experiment Studio/);
    await desktop.locator("#builder-title").waitFor({ state: "visible" });
    await desktop.locator("#history-title").waitFor({ state: "visible" });

    await desktop.fill("#template-name", "CI stress matrix");
    await desktop.locator("#save-template-button").click();
    await desktop.waitForFunction(
      () => [...document.querySelectorAll("#template-select option")].some(option => option.textContent === "CI stress matrix"),
      null,
      { timeout: 10000 }
    );
    assert.equal(await desktop.locator("#template-select option").count(), 1);
    await desktop.selectOption("#template-select", { label: "CI stress matrix" });
    await desktop.locator("#load-template-button").click();

    await desktop.selectOption("#scenario", "stress");
    await desktop.selectOption("#policy", "all");
    await desktop.fill("#ticks", "3");
    await desktop.fill("#replications", "2");
    await desktop.fill("#seed", "2026");
    await desktop.locator("#run-button").click();

    await desktop.waitForFunction(
      () => document.querySelector("#run-status")?.textContent.trim() === "COMPLETED",
      null,
      { timeout: 60000 }
    );
    await desktop.locator("#run-details").waitFor({ state: "visible" });
    assert.notEqual(await desktop.locator("#metric-service").textContent(), "—");
    await desktop.fill("#run-label", "CI stress matrix");
    await desktop.fill("#run-tags", "ci, regression, ci");
    await desktop.fill("#run-notes", "Automated browser acceptance record.");
    await desktop.locator("#run-pinned").check();
    await desktop.locator("#save-run-metadata-button").click();
    await desktop.waitForFunction(() => document.querySelector("#run-lineage")?.textContent.includes("RUN"));
    await desktop.fill("#history-search", "CI stress matrix");
    await desktop.waitForFunction(() => document.querySelectorAll("#history-body tr").length === 1);
    assert.match(await desktop.locator("#history-body").textContent(), /CI stress matrix/);
    await desktop.fill("#history-search", "");
    assert.equal(await desktop.locator("#chart-policy option").count(), 4);
    await desktop.selectOption("#chart-policy", "conservation");
    const pairedCount = Number(await desktop.locator("#summary-table tr:first-child td:nth-child(7)").textContent());
    assert.equal(pairedCount, 2, "policy chart must expose both matched control replications");
    assert.ok(await desktop.locator("#metrics-chart").evaluate(canvas => canvas.width > 0));

    const [download] = await Promise.all([
      desktop.waitForEvent("download"),
      desktop.locator("#csv-download").click()
    ]);
    assert.match(download.suggestedFilename(), /^masie-[0-9a-f-]{36}\.csv$/i);
    console.log("Desktop Chromium acceptance passed: experiment, metrics, policy comparison and CSV download.");

    const [bundleDownload] = await Promise.all([
      desktop.waitForEvent("download"),
      desktop.locator("#bundle-download").click()
    ]);
    assert.match(bundleDownload.suggestedFilename(), /^masie-[0-9a-f-]{36}-bundle\.zip$/i);
    const [reportDownload] = await Promise.all([
      desktop.waitForEvent("download"),
      desktop.locator("#report-download").click()
    ]);
    assert.match(reportDownload.suggestedFilename(), /^masie-[0-9a-f-]{36}-report\.html$/i);

    async function runPolicy(policy) {
      await desktop.selectOption("#policy", policy);
      await desktop.locator("#run-button").click();
      await desktop.waitForFunction(
        () => document.querySelector("#run-button")?.disabled === true,
        null,
        { timeout: 10000 }
      );
      await desktop.waitForFunction(
        () => document.querySelector("#run-status")?.textContent.trim() === "COMPLETED"
          && document.querySelector("#run-button")?.disabled === false,
        null,
        { timeout: 60000 }
      );
      const history = await desktop.evaluate(async () => await (await fetch("/api/runs?limit=25")).json());
      const record = history.runs.find(item => item.scenario === "stress" && item.policy === policy);
      assert.ok(record, "completed " + policy + " run must be present in history");
      return record.id;
    }

    const noneRunId = await runPolicy("none");
    const combinedRunId = await runPolicy("combined");
    await desktop.selectOption("#compare-reference", noneRunId);
    await desktop.selectOption("#compare-candidate", combinedRunId);
    await desktop.locator("#compare-button").click();
    await desktop.locator("#comparison-result").waitFor({ state: "visible" });
    const comparedPairs = Number(await desktop.locator("#comparison-body tr:first-child td:nth-child(8)").textContent());
    assert.equal(comparedPairs, 2, "comparison must use both matched replication seeds");
    const [historyDownload] = await Promise.all([
      desktop.waitForEvent("download"),
      desktop.locator("#history-export").click()
    ]);
    assert.equal(historyDownload.suggestedFilename(), "masie-history-archive.zip");
    await desktop.locator("#rerun-run-button").click();
    await desktop.waitForFunction(
      () => document.querySelector("#run-status")?.textContent.trim() === "COMPLETED",
      null,
      { timeout: 60000 }
    );
    assert.match(await desktop.locator("#run-lineage").textContent(), /RERUN OF/);
    console.log("Templates, annotations, reruns, filters, matched comparisons and research exports passed.");

    const mobile = await browser.newPage({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 1,
      isMobile: true,
      hasTouch: true
    });
    await mobile.goto(baseUrl, { waitUntil: "domcontentloaded" });
    await mobile.locator("#builder-title").waitFor({ state: "visible" });
    await mobile.locator("#run-button").waitFor({ state: "visible" });
    await mobile.locator("#history-title").waitFor({ state: "visible" });
    const dimensions = await mobile.evaluate(() => ({
      viewport: window.innerWidth,
      document: document.documentElement.scrollWidth,
      builder: document.querySelector(".builder-panel").getBoundingClientRect().width,
      overview: document.querySelector(".overview-panel").getBoundingClientRect().width
    }));
    assert.ok(dimensions.document <= dimensions.viewport + 1, "mobile page has horizontal overflow: " + JSON.stringify(dimensions));
    assert.ok(dimensions.builder > 0 && dimensions.overview > 0);
    console.log("Mobile Chromium acceptance passed:", JSON.stringify(dimensions));
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
