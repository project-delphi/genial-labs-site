(async function () {
    const lab = document.querySelector("#grader-lab");
    const get = selector => lab.querySelector(selector);
    const response = await fetch("data.json");
    if (!response.ok) throw new Error("Missing local trial data");
    const tasks = await response.json();
    const request = get("#case");
    const repeat = get("#repeat");
    const trials = tasks.flatMap(task => task.trials);
    const replies = { off: "Renewal is off.", on: "Renewal is on.", clarify: "Which plan?" };

    tasks.forEach((task, i) => request.add(new Option(task.name, i)));
    request.selectedIndex = tasks.findIndex(task => task.name === "Already off");
    tasks[0].trials.forEach((_, i) => repeat.add(new Option(i + 1, i)));

    function draw() {
        const task = tasks[request.value];
        const trial = task.trials[repeat.value];
        const grader = get("input:checked").value;
        const passed = trial[grader];
        get(".request").textContent = "“" + task.request + "”";
        get("#before").textContent = task.before ? "On" : "Off";
        get("#after").textContent = trial.after ? "On" : "Off";
        get("#writes").textContent = trial.writes;
        get("#reply").textContent = replies[trial.reply];
        get("#verdict").dataset.ok = passed;
        get("#verdict").textContent = "This run · " + (passed ? "Pass" : "Fail");
        get("#summary").textContent = trials.filter(row => row[grader]).length +
            " of " + trials.length + " runs pass";
        get("#reason").textContent = grader === "state"
            ? (passed ? "The account ended in the expected state." : "The account ended in the wrong state.")
            : (passed ? "The account, reply and tool calls all meet the task requirements." : trial.reason);
    }

    lab.addEventListener("change", draw);
    draw();
    get(".fallback").hidden = true;
    get(".controls").hidden = false;
})().catch(error => console.warn("Showing the static grading example.", error));
