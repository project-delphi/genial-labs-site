// Enhance the text example only after all of its local data is available.
(async function () {
    const demo = document.querySelector("#reliability-demo");
    const response = await fetch("data.json");
    if (!response.ok) throw new Error("Could not load the scripted trials");
    const rows = await response.json();
    const range = demo.querySelector("input");
    const matrix = demo.querySelector("tbody");
    const reason = demo.querySelector(".reason");
    const scores = demo.querySelectorAll("dd");
    const cells = [];

    function inspect(button) {
        for (const failure of matrix.querySelectorAll("button")) {
            failure.setAttribute("aria-pressed", String(failure === button));
        }
        reason.textContent = button ? button.title : "All included runs passed.";
    }

    for (const {task, trials} of rows) {
        const row = matrix.insertRow();
        const name = document.createElement("th");
        name.scope = "row";
        name.textContent = task;
        row.appendChild(name);
        trials.forEach((result, index) => {
            const cell = row.insertCell();
            const pass = result === "pass";
            const mark = document.createElement(pass ? "span" : "button");
            mark.textContent = pass ? "✓" : "×";
            if (pass) {
                mark.setAttribute("role", "img");
                mark.setAttribute("aria-label", "Pass");
            } else {
                mark.type = "button";
                mark.title = task + ", run " + (index + 1) + ". " + result;
                mark.setAttribute("aria-label", "Failure. " + mark.title);
                mark.addEventListener("click", () => inspect(mark));
            }
            cell.appendChild(mark);
            cells.push({mark, index});
        });
    }

    function update() {
        const k = Number(range.value);
        demo.querySelector("output").value = String(k);
        for (const {mark, index} of cells) mark.hidden = index >= k;
        const selected = matrix.querySelector('[aria-pressed="true"]:not([hidden])');
        inspect(selected || matrix.querySelector("button:not([hidden])"));
        const runs = rows.map(row => row.trials.slice(0, k).map(value => value === "pass"));
        const counts = [
            runs.filter(set => set[0]).length,
            runs.filter(set => set.some(Boolean)).length,
            runs.filter(set => set.every(Boolean)).length
        ];
        counts.forEach((n, i) => {
            scores[i].textContent = n + " / " + rows.length;
            scores[i].style.setProperty("--score", (n / rows.length * 100) + "%");
        });
    }

    range.addEventListener("input", update);
    update();
    demo.querySelector(".fallback").hidden = true;
    demo.querySelector(".trial-controls").hidden = false;
})().catch(error => console.warn("Showing the text version of the trial matrix.", error));
