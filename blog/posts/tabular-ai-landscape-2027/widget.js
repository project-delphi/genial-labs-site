(async function () {
    const lab = document.querySelector("#split-lab");
    const get = selector => lab.querySelector(selector);
    const response = await fetch("data.json");
    if (!response.ok) throw new Error("Missing local split results");
    const { cells } = await response.json();
    const splits = {
        "seen,same": "random rows",
        "new,same": "new customers",
        "seen,later": "later months",
        "new,later": "new customers, later months"
    };
    const titles = {
        "random rows": "Random rows",
        "new customers": "New customers",
        "later months": "Later months",
        "new customers, later months": "New customers, later months"
    };
    // What the grid shows, for readers who cannot see it.
    const maps = {
        "random rows": "A quarter of the invoices, scattered across every customer and month, are held out for testing.",
        "new customers": "Every invoice from a quarter of the customers is held out for testing.",
        "later months": "The last three months of every customer are held out for testing.",
        "new customers, later months": "The last three months of a quarter of the customers are held out for testing. " +
            "Their earlier months, and the other customers' last three months, go unused."
    };
    const kinds = { T: "train", X: "test", "-": "unused" };
    const fixed = value => value.toFixed(3);
    const percent = value => (100 * value).toFixed(1) + "%";
    const count = value => value.toLocaleString("en-US");

    // Say who leads and by how much. The interval is for the leader's margin.
    function margin(cell) {
        const lead = cell.better === "history" ? "Model A" : "Model B";
        const sign = cell.better === "history" ? 1 : -1;
        const bounds = cell.gap_interval.map(bound => sign * bound).sort((a, b) => a - b);
        const unclear = bounds[0] < 0;
        const show = value => (value < 0 ? "−" : "") + fixed(Math.abs(value));
        return lead + " has the lower log loss by " + fixed(Math.abs(cell.gap)) +
            " (95% interval " + show(bounds[0]) + " to " + show(bounds[1]) + ")" +
            (unclear ? ". The interval includes zero, so this test cannot separate them. " : ". ");
    }

    const readings = {
        "random rows": cell => margin(cell) + "Its AUC is " + cell.models.history.auc.toFixed(2) +
            ". This split answers one question: how well do we score more invoices from " +
            "customers and months the model has already seen?",
        "new customers": cell => "The ranking reverses. " + margin(cell) +
            "Model A has no history for these customers, so every invoice gets the same " +
            "forecast and its AUC is " + cell.models.history.auc.toFixed(2) + ", a coin flip.",
        "later months": cell => margin(cell) + "Both AUCs hold, at " +
            cell.models.history.auc.toFixed(2) + " and " + cell.models.amount.auc.toFixed(2) +
            ". The probabilities do not. The models forecast " + percent(cell.models.history.predicted) +
            " and " + percent(cell.models.amount.predicted) + " late, and " +
            percent(cell.observed) + " were.",
        "new customers, later months": cell => margin(cell) + "Only " + count(cell.test_rows) +
            " invoices from " + count(cell.test_customers) + " customers are left to test, and " +
            count(cell.unused_rows) + " rows go unused. The split that matches this launch costs data."
    };

    function draw() {
        const name = splits[get("input[name=who]:checked").value + "," +
                            get("input[name=when]:checked").value];
        const cell = cells[name];
        get(".cells").replaceChildren(...cell.grid.flatMap(customer =>
            Array.from(customer, letter => {
                const box = document.createElement("span");
                box.className = kinds[letter];
                return box;
            })));
        get(".cells").setAttribute("aria-label", maps[name]);
        for (const row of lab.querySelectorAll("tbody tr")) {
            if (row.dataset.split === name) row.dataset.current = "true";
            else delete row.dataset.current;
        }
        get("#split-name").textContent = titles[name];
        get("#split-rows").textContent = count(cell.train_rows) + " rows to train · " +
            count(cell.test_rows) + " to test" +
            (cell.unused_rows ? " · " + count(cell.unused_rows) + " unused" : "");
        get("#split-reading").textContent = readings[name](cell);
    }

    lab.addEventListener("change", draw);
    draw();
    get(".fallback").hidden = true;
    get(".controls").hidden = false;
})().catch(error => console.warn("Showing the static split table.", error));
