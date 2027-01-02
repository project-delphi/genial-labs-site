// Draw the files listed by scripts/make_assets.py: a PNG card or a PDF for each HTML string.
const { chromium } = require("playwright");

(async () => {
    const jobs = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
    const browser = await chromium.launch();
    const page = await browser.newPage();
    for (const { path, html, size: [width, height] } of jobs) {
        await page.setViewportSize({ width, height });
        await page.setContent(html, { waitUntil: "load" });
        if (path.endsWith(".pdf")) {
            await page.pdf({
                path, format: "Letter", tagged: true, outline: true, printBackground: true,
                margin: { top: "0.7in", right: "0.8in", bottom: "0.75in", left: "0.8in" },
                displayHeaderFooter: true, headerTemplate: "<span></span>",
                footerTemplate: `<div style="width:100%;padding:0 0.8in;font:8pt Helvetica,Arial,sans-serif;
                    color:#4d5f68;display:flex;justify-content:space-between"><span>genial-labs.com/evaluation-checklist</span>
                    <span><span class="pageNumber"></span> of <span class="totalPages"></span></span></div>`,
            });
        } else {
            const clipped = await page.evaluate(limit => document.documentElement.scrollHeight > limit
                || [...document.querySelectorAll("h1, p")].some(box => box.scrollWidth > box.clientWidth), height);
            if (clipped) throw new Error("The text does not fit on " + path);
            await page.screenshot({ path });
        }
    }
    await browser.close();
})().catch(error => { console.error(error); process.exitCode = 1; });
