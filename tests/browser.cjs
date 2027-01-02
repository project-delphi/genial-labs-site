// Run through scripts/check_browser.py. External requests, including analytics,
// never leave the browser. No form is sent: the page cancels each submission first.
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
const consulting = ["/", "/services/", "/services/evaluation/", "/services/calibration/",
    "/services/causal-inference/", "/diagnostics/", "/ai-startups/", "/biotech/", "/industrial/",
    "/evaluation-checklist/", "/work/", "/courses/", "/writing/", "/about/", "/contact/", "/privacy/",
    "/linkedin/", "/404.html"];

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

// What a visit leaves behind: the tags that reach an enquiry, and the events that are counted.
async function checkMeasurement(page, open) {
    const enquiry = () => page.locator("form").evaluate(form => Object.fromEntries(new FormData(form)));
    const events = () => page.evaluate(() => (window.plausible.q || []).map(([name, {props}]) => [name, props]));
    const stay = () => page.evaluate(() => {
        addEventListener("click", event => { if (event.target.closest("a")) event.preventDefault(); });
        addEventListener("submit", event => event.preventDefault());
    });

    // A LinkedIn link keeps its tags on the way to the form, through an ordinary page as well.
    const tags = { utm_source: "linkedin", utm_medium: "social", utm_campaign: "post-2027-01-05" };
    await open("/linkedin/?" + new URLSearchParams(tags));
    await page.locator("main").getByRole("link", { name: "Everything the audit covers" }).click();
    await page.waitForURL(/\/services\/evaluation\/\?/);
    await page.locator("main").getByRole("link", { name: "Describe your system in writing" }).click();
    await page.waitForURL(/\/contact\/\?/);
    const sent = await enquiry();
    assert.deepEqual(Object.fromEntries(Object.keys(tags).map(tag => [tag, sent[tag]])), tags);
    assert.deepEqual([sent.service, sent.entry_point], ["evaluation", "evaluation"]);

    // One script counts the visit, for the right site. Files keep their plain address.
    await open("/evaluation-checklist/?" + new URLSearchParams(tags));
    const counter = page.locator('script[src^="https://plausible.io/"]');
    await counter.waitFor({ state: "attached" });
    assert.deepEqual(await counter.evaluateAll(all => all.map(script => script.dataset.domain)), ["genial-labs.com"]);
    assert.deepEqual(await page.locator('a[href*=".pdf"], a[href*=".md"], a[href*=".xml"]')
        .evaluateAll(links => links.filter(link => link.origin === location.origin && link.search)), []);

    // The page knows its own source when a link has lost its tags. Nothing else is invented.
    await open("/linkedin/");
    await page.locator("main").getByRole("link", { name: "Write to me instead" }).click();
    await page.waitForURL(/\/contact\/\?/);
    const untagged = await enquiry();
    assert.deepEqual([untagged.utm_source, untagged.utm_medium, untagged.utm_campaign, untagged.entry_point],
                     ["linkedin", "social", "linkedin-page", "linkedin"]);
    await open("/contact/");
    assert(!Object.keys(await enquiry()).some(name => name.startsWith("utm_")));

    // Text that is not a plain tag never reaches a link or the form.
    await open("/contact/?utm_source=%3Cb%3Ehello&utm_campaign=" + "x".repeat(61) + "&via=blog&article=Not%20a%20slug");
    const hostile = await enquiry();
    assert(!("utm_source" in hostile) && !("utm_campaign" in hostile));
    assert.equal(hostile.entry_point, "blog");
    assert.equal(await page.locator('a[href*="utm_source=%3C"]').count(), 0);

    await stay();
    await page.fill("#name", "Test");
    await page.fill("#email", "test@example.com");
    await page.fill("#message", "Not sent");
    await page.selectOption("#service", "calibration");
    await page.getByRole("button", { name: "Send enquiry" }).click();
    await page.locator("main").getByRole("link", { name: "Book an intro call" }).click();
    await page.locator("main").getByRole("link", { name: "ravi@genial-labs.com" }).click();
    assert.deepEqual(await events(), [["Enquiry submit", { service: "calibration" }],
        ["Booking click", { placement: "contact" }], ["Email click", { page: "/contact/" }]]);

    await open("/evaluation-checklist/");
    const boxes = page.locator(".checklist input");
    assert.equal(await boxes.count(), 24);
    await boxes.first().press("Space");
    assert(await boxes.first().isChecked());
    await page.reload();
    assert(!await boxes.first().isChecked(), "The page says that ticks are not kept");
    await stay();
    for (const name of ["Download the PDF", "Get it in Markdown"]) {
        const link = page.getByRole("link", { name });
        const response = await page.request.get(origin + new URL(await link.evaluate(a => a.href)).pathname);
        assert(response.ok() && (await response.body()).length > 3000, name);
        await link.click();
    }
    assert.deepEqual(await events(), [["Checklist download", { format: "pdf" }], ["Checklist download", { format: "md" }]]);

    await open("/writing/");
    await stay();
    await page.fill("#bd-email", "test@example.com");
    await page.getByRole("button", { name: "Subscribe" }).click();
    assert.deepEqual(await events(), [["Newsletter submit", { page: "/writing/" }]]);

    // The privacy page promises this.
    assert.deepEqual(await page.context().cookies(), []);
    assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length]), [0, 0]);
}

async function checkAccessibility(page, failures, details) {
    await page.addScriptTag({ path: axe });
    const issues = await page.evaluate(async () => {
        const result = await window.axe.run({
            runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] }
        });
        return result.violations.map(v => [v.id, v.nodes.map(n => [n.target, n.failureSummary])]);
    });
    if (issues.length) failures.push({ ...details, issues });
}

// Quarto's popup for a citation: readable, and Escape puts it away without losing the place.
async function checkCitations(page, failures) {
    const citation = page.locator('a[role="doc-biblioref"]').first();
    const popup = page.locator(".tippy-box");
    await citation.focus();
    await popup.waitFor();
    await page.waitForFunction(() => getComputedStyle(document.querySelector(".tippy-box")).opacity === "1");
    await checkAccessibility(page, failures, { route: page.url(), popup: true });
    await popup.locator("a").first().focus();
    await page.keyboard.press("Escape");
    await popup.waitFor({ state: "detached" });
    assert(await citation.evaluate(link => link === document.activeElement), "Escape loses the reader's place");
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
    // The LinkedIn page adds its own campaign tags to these links.
    const links = () => nav.evaluateAll(items =>
        items.map(a => [a.textContent, a.getAttribute("href").replace(/^(\/[^?]*)\?utm_.*/, "$1")]));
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
    await checkMeasurement(page, open);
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
    assert.equal(topics.length, 7);
    for (const topic of topics) {
        await page.goto(origin + "/services/#" + topic);
        await page.locator("#" + topic + " .btn").click();
        await page.waitForURL(/\/contact\/\?/);
        assert.equal(await page.inputValue("#service"), topic);
        assert.equal(await entryPoint(), "services");
    }
    for (const [route, topic] of [[article, "evaluation"], [harness, "evaluation"],
                                  [retrieval, "agents"], [landscape, "calibration"],
                                  [dataset, "evaluation"]]) {
        await open(route);
        await page.locator(".consulting a[href^='/contact/']").click();
        await page.waitForURL(/\/contact\/\?/);
        assert.equal(await page.inputValue("#service"), topic);
        assert.equal(await entryPoint(), "blog/" + route.split("/").at(-2));
        // Each article also offers one step in the middle, in the site's own voice.
        await open(route);
        const step = page.locator(".next-step a").first();
        const target = await step.getAttribute("href");
        await step.click();
        await page.waitForURL(origin + target);
    }
    await open("/contact/?service=agents&via=blog");
    await page.fill("#message", "Sample brief");
    await page.selectOption("#service", "agents");
    assert.match(await page.textContent("#brief"), /documents or tools/);
    assert.equal(await page.inputValue("#message"), "Sample brief");

    // The header stays at two rows on any phone and one row above that.
    for (const width of [320, 340, 353, 360, 375, 412, 640, 641, 660, 834, 1024]) {
        await page.setViewportSize({ width, height: 900 });
        await open("/");
        const height = await page.locator(".site-header").evaluate(header => header.offsetHeight);
        assert(height < (width > 640 ? 76 : 100), "The header wraps at " + width + "px: " + height + "px tall");
    }
    // It stays in view, except in a window too short to spare the room.
    for (const [height, position] of [[900, "sticky"], [400, "static"]]) {
        await page.setViewportSize({ width: 640, height });
        assert.equal(await page.locator(".site-header").evaluate(header => getComputedStyle(header).position), position);
    }

    for (const width of [320, 390, 768, 1440]) {
        await page.setViewportSize({ width, height: 900 });
        for (const route of [...consulting, "/blog/", ...others, article]) {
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
            if (!route.startsWith("/blog/")) {
                if (route.startsWith("/services/evaluation")) {
                    assert.equal(await page.locator(".site-header [aria-current=page]").textContent(), "LLM evals");
                }
                await page.locator("details").evaluateAll(all => all.forEach(box => { box.open = true; }));
                if (width === 320 || width === 1440) await checkAccessibility(page, failures, { width, route });
                continue;
            }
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
            if (width === 320 || width === 1440) await checkAccessibility(page, failures, { width, route });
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
        if (width === 320 || width === 1440) await checkCitations(page, failures);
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
    for (const route of consulting) {
        await plain.goto(origin + route);
        assert(await plain.locator("h1").isVisible(), route);
        assert.equal(await plain.locator('main a[href*="calendar.app.google"], main a[href^="/"]').first().isVisible(), true, route);
    }
    await plain.goto(origin + "/contact/?service=agents");
    await plain.selectOption("#service", "agents");
    assert.equal(await plain.inputValue("#service"), "agents");
    assert(await plain.locator("#brief").isVisible());
    await plain.close();
    assert.deepEqual(failures, []);
    console.log("No browser errors or automated WCAG violations on " + (consulting.length + others.length + 2)
        + " pages. Campaign tags, events and text fallbacks verified.");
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
