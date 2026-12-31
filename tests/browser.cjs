// Run through scripts/check_browser.py. External requests, including analytics,
// never leave the browser. No forms are submitted.
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright");
const axe = require.resolve("axe-core/axe.min.js");
const origin = process.argv[2];
const article = "/blog/posts/evaluate-ai-agents/";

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
    assert.equal(page.url(), origin + "/blog/");
    const posts = await page.locator(".article-list a").evaluateAll(items =>
        items.map(item => new URL(item.href).pathname));
    const others = posts.filter(route => route !== article);
    await page.locator('.article-list a[href$="posts/evaluate-ai-agents/"]').click();
    assert.equal(page.url().replace(/index\.html$/, ""), origin + article);
    await page.locator(".back-link").click();
    assert.equal(page.url(), origin + "/blog/");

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

    for (const width of [320, 390, 768, 1440]) {
        await page.setViewportSize({ width, height: 900 });
        for (const route of ["/", "/writing/", "/blog/", ...others, article]) {
            await open(route);
            if (route === article) await page.locator("#attempts").waitFor();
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
                                        fullPage: route === article });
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
    await plain.goto(origin + article);
    assert(await plain.locator(".fallback").isVisible());
    assert(await plain.getByRole("slider").count() === 0);
    assert(await plain.locator("#refs").isVisible());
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
