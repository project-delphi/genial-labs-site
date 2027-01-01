// Run through scripts/check_browser.py. External requests, including analytics,
// never leave the browser. No forms are submitted.
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright");
const axe = require.resolve("axe-core/axe.min.js");
const origin = process.argv[2];
const article = "/blog/posts/evaluate-ai-agents/";
const harness = "/blog/posts/python-evaluation-harness/";
const retrieval = "/blog/posts/measuring-rag-quality/";
const dataset = "/blog/posts/agent-evaluation-dataset/";
const landscape = "/blog/posts/tabular-ai-landscape-2027/";

async function checkGrader(page, exhaustive) {
    const lab = page.locator("#grader-lab");
    const verdict = lab.locator("#verdict");
    assert.equal(await verdict.getAttribute("data-ok"), "true");
    await lab.getByRole("radio", { name: "Final state only" }).press("ArrowRight");
    assert.equal(await verdict.getAttribute("data-ok"), "false");
    assert.match(await lab.locator("#reason").textContent(), /second cancellation/);
    assert.equal(await lab.locator("#summary").textContent(), "15 of 20 runs pass");
    if (!exhaustive) return;
    const fixture = require("../blog/posts/python-evaluation-harness/data.json");
    for (const [i, task] of fixture.entries()) {
        await lab.locator("#case").selectOption({ index: i });
        for (const [j, trial] of task.trials.entries()) {
            await lab.locator("#repeat").selectOption({ index: j });
            for (const key of ["state", "full"]) {
                await lab.locator("input[value=" + key + "]").check();
                assert.equal(await verdict.getAttribute("data-ok"), String(trial[key]),
                             task.name + " run " + (j + 1) + " using " + key);
                assert.equal(await lab.locator("#writes").textContent(), String(trial.writes));
            }
        }
    }
}

async function checkRetrieval(page, exhaustive) {
    const lab = page.locator("#rag-lab");
    const scores = lab.locator("dd");
    assert.deepEqual(await scores.allTextContents(), ["0 / 1", "1 / 1", "No", "Appropriate"]);
    await lab.getByRole("radio", { name: "Top match" }).press("ArrowRight");
    assert.deepEqual(await scores.allTextContents(), ["1 / 1", "0 / 1", "No", "Appropriate"]);
    assert.match(await lab.locator("#evidence").textContent(), /access-v2/);
    if (!exhaustive) return;
    const {cases} = require("../blog/posts/measuring-rag-quality/data.json");
    for (const [id, example] of Object.entries(cases)) {
        await lab.locator("#question").selectOption(id);
        const reply = await lab.locator("#claims").textContent();
        for (const [variant, details] of Object.entries(example.contexts)) {
            await lab.locator("input[value=" + variant + "]").check();
            assert.equal(await lab.locator("#claims").textContent(), reply);
            const {recall, grounding, correct, abstention_ok} = details.scores;
            const ratio = (fraction, n) => n ? (fraction * n) + " / " + n : "—";
            assert.deepEqual(await scores.allTextContents(), [
                ratio(recall, example.gold.length), ratio(grounding, example.claims.length),
                correct === null ? "—" : correct ? "Yes" : "No",
                abstention_ok ? "Appropriate" : "Wrong choice"
            ]);
        }
    }
}

async function checkSplits(page) {
    const lab = page.locator("#split-lab");
    const { cells } = require("../blog/posts/tabular-ai-landscape-2027/data.json");
    const shows = async name => {
        const cell = cells[name];
        const reading = await lab.locator("#split-reading").textContent();
        const leader = cell.better === "history" ? "Model A" : "Model B";
        assert(reading.includes(leader + " has the lower log loss by " + Math.abs(cell.gap).toFixed(3)), reading);
        assert.equal(reading.includes("includes zero"), cell.gap_interval[0] < 0 && cell.gap_interval[1] > 0);
        assert.deepEqual(await lab.locator("tr[data-current]").evaluateAll(rows =>
            rows.map(row => row.dataset.split)), [name]);
        const kinds = { train: "T", test: "X", unused: "-" };
        const drawn = await lab.locator(".cells span").evaluateAll(boxes => boxes.map(box => box.className));
        assert.equal(drawn.map(kind => kinds[kind]).join(""), cell.grid.join(""), name);
    };
    await shows("random rows");
    // Arrow keys choose within a group and Tab moves to the next one.
    await lab.getByRole("radio", { name: "Seen in training" }).press("ArrowRight");
    await shows("new customers");
    await page.keyboard.press("Tab");
    await page.keyboard.press("ArrowRight");
    await shows("new customers, later months");
    await lab.getByRole("radio", { name: "New to the model" }).press("ArrowLeft");
    await shows("later months");
}

async function checkCases(page) {
    // The caption names the table. Every row and column keeps a header cell.
    const table = page.getByRole("table", { name: /^Four scripted support cases/ });
    assert.equal(await table.count(), 1);
    assert.equal(await table.getByRole("columnheader").count(), 4);
    assert.equal(await table.getByRole("rowheader").count(), 7);
    assert.deepEqual(await table.locator("tfoot .count").allTextContents(),
                     ["9 of 10", "6 of 10", "15 of 20"]);
    const card = page.locator(".case-table");
    assert(await card.evaluate(box => box.scrollWidth <= box.clientWidth), "The case table is clipped");
}

async function check(browser) {
    const failures = [];
    const context = await browser.newContext({ reducedMotion: "reduce" });
    await context.route("**/*", route => {
        const url = new URL(route.request().url());
        if (url.origin === origin && route.request().method() === "GET") return route.continue();
        if (url.hostname === "plausible.io") return route.fulfill({ contentType: "text/javascript", body: "" });
        failures.push("Unexpected request " + url);
        return route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    page.on("pageerror", error => failures.push(error.message));
    page.on("response", response => {
        if (response.status() >= 400) failures.push(response.status() + " " + response.url());
    });
    const open = async route => {
        const response = await page.goto(origin + route);
        assert(response.ok(), route);
    };
    await open("/");
    const nav = page.locator(".site-header nav a");
    const links = () => nav.evaluateAll(items => items.map(a => [a.textContent, a.getAttribute("href")]));
    const baseline = await links();
    assert.equal(baseline.length, 7);
    await page.locator('main a[href="/blog/"]').click();
    await page.waitForURL(origin + "/blog/", { waitUntil: "load" });
    const posts = await page.locator(".article-list a").evaluateAll(items =>
        items.map(item => new URL(item.href).pathname));
    for (const route of [article, harness, retrieval, dataset, landscape]) assert(posts.includes(route), route);
    const others = posts.filter(route => route !== article);
    await page.locator('.article-list a[href$="posts/evaluate-ai-agents/"]').click();
    await page.waitForURL(url => url.href.replace(/index\.html$/, "") === origin + article,
                          { waitUntil: "load" });
    await page.locator(".back-link").click();
    await page.waitForURL(origin + "/blog/", { waitUntil: "load" });

    for (const [old, target] of [["contact", "/contact/"], ["writing", "/writing/"],
                                 ["newsletter", "/writing/#newsletter"], ["work-sofi", "/work/#work-sofi"]]) {
        await page.goto(origin + "/?utm_source=qa#" + old, { waitUntil: "commit" });
        await page.waitForURL(origin + target.replace(/(#|$)/, "?utm_source=qa$1"));
    }
    await open("/writing/");
    assert.equal(await page.locator('main a[href="/blog/"]').count(), 1);
    assert.equal(await page.locator("#newsletter form").getAttribute("action"),
                 "https://buttondown.com/api/emails/embed-subscribe/kalia");
    await open("/contact/");
    assert.equal(await page.locator("form").getAttribute("action"), "https://formspree.io/f/xeajqklq");
    const entryPoint = () => page.locator("form").evaluate(form => new FormData(form).get("entry_point"));
    await open("/contact/?service=unknown&via=untrusted");
    assert.equal(await entryPoint(), null);
    assert.equal(await page.inputValue("#service"), "");
    await open("/services/");
    const topics = await page.locator(".capability").evaluateAll(cards => cards.map(card => card.id));
    assert.equal(topics.length, 6);
    for (const topic of topics) {
        await page.goto(origin + "/services/#" + topic);
        await page.locator("#" + topic + " .btn").click();
        await page.waitForURL(/\/contact\/\?/);
        assert.equal(await page.inputValue("#service"), topic);
        assert.equal(await entryPoint(), "services");
    }
    for (const [route, topic] of [[article, "evaluation"], [harness, "evaluation"],
                                  [retrieval, "agents"], [landscape, "evaluation"],
                                  [dataset, "evaluation"]]) {
        await open(route);
        await page.locator(".consulting a[href^='/contact/']").click();
        await page.waitForURL(/\/contact\/\?/);
        assert.equal(await page.inputValue("#service"), topic);
        assert.equal(await entryPoint(), "blog");
    }
    await page.fill("#message", "Sample brief");
    await page.selectOption("#service", "agents");
    assert.match(await page.textContent("#brief"), /documents or tools/);
    assert.equal(await page.inputValue("#message"), "Sample brief");

    for (const width of [320, 390, 768, 1440]) {
        await page.setViewportSize({ width, height: 900 });
        for (const route of ["/", "/services/", "/contact/", "/writing/", "/blog/", ...others, article]) {
            await open(route);
            if (route === article) await page.locator("#attempts").waitFor();
            if ([harness, retrieval, landscape].includes(route)) await page.locator(".lab .controls").waitFor();
            // Open the chart's table, so the overflow and accessibility checks cover it.
            if (route === landscape) await page.locator(".regimes details").evaluate(box => { box.open = true; });
            const layout = await page.evaluate(() => ({
                overflow: document.documentElement.scrollWidth > innerWidth,
                background: getComputedStyle(document.body).backgroundColor,
                main: document.querySelectorAll("main#main").length
            }));
            assert.deepEqual(layout, { overflow: false, background: "rgb(1, 29, 43)", main: 1 },
                             route + " at " + width + "px " + JSON.stringify(layout));
            assert.deepEqual(await links(), baseline);
            if (!route.startsWith("/blog/")) continue;
            await page.keyboard.press("Tab");
            assert.equal(await page.locator(".skip-link:focus").count(), 1);
            await page.keyboard.press("Enter");
            assert.equal(new URL(page.url()).hash, "#main");
            if (process.env.QA_SCREENSHOTS) {
                await page.evaluate(() => scrollTo(0, 0));
                const name = route === "/blog/" ? "blog" : route.split("/").at(-2);
                await page.screenshot({ path: path.join(process.env.QA_SCREENSHOTS, name + width + ".png"),
                                        fullPage: route !== "/blog/" });
            }
            if (width === 320 || width === 1440) {
                await page.addScriptTag({ path: axe });
                const issues = await page.evaluate(async () => {
                    const result = await window.axe.run({
                        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] }
                    });
                    return result.violations.map(v => [v.id, v.nodes.map(n => [n.target, n.failureSummary])]);
                });
                if (issues.length) failures.push({ width, route, issues });
            }
            if (route === harness) await checkGrader(page, width === 1440);
            if (route === retrieval) await checkRetrieval(page, width === 1440);
            if (route === dataset) await checkCases(page);
            if (route === landscape) await checkSplits(page);
        }
        const slider = page.getByRole("slider");
        const scores = page.locator(".scores dd");
        assert.equal(await page.locator("pre").first().getAttribute("tabindex"), "0");
        await slider.press("Home");
        for (const [first, once, every] of [[2,2,2], [2,3,2], [2,4,1], [2,4,1], [2,4,1]]) {
            assert.deepEqual(await scores.allTextContents(), [first, once, every].map(n => n + " / 4"));
            await slider.press("ArrowRight");
        }
        await page.getByRole("button", { name: /Already off, run 2/ }).press("Enter");
        assert.match(await page.locator(".reason").textContent(), /second cancellation/);
        assert.equal(await page.locator("math[display=block]").count(), 2);
        console.log("Layout, navigation and keyboard controls checked at " + width + "px.");
    }
    const plain = await browser.newPage({ javaScriptEnabled: false });
    await plain.route("**/*", route => new URL(route.request().url()).origin === origin
        ? route.continue() : route.abort());
    await plain.goto(origin + article);
    assert(await plain.locator(".fallback").isVisible());
    assert(await plain.getByRole("slider").count() === 0);
    assert(await plain.locator("#refs").isVisible());
    for (const route of [harness, retrieval, landscape]) {
        await plain.goto(origin + route);
        assert(await plain.locator(".lab .fallback").isVisible());
        assert(await plain.locator(".lab .controls").isHidden());
    }
    await plain.goto(origin + dataset);
    assert(await plain.locator(".case-table caption").isVisible());
    assert(await plain.locator("#refs").isVisible());
    await plain.goto(origin + "/contact/?service=agents");
    await plain.selectOption("#service", "agents");
    assert.equal(await plain.inputValue("#service"), "agents");
    assert(await plain.locator("#brief").isVisible());
    await plain.close();
    assert.deepEqual(failures, []);
    console.log("No browser errors or automated WCAG violations on the blog. Text fallback verified.");
}

(async () => {
    const browser = await chromium.launch({ headless: true });
    try {
        await check(browser);
    } finally {
        await browser.close();
    }
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
