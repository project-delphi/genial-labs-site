(async function () {
    const lab = document.querySelector("#rag-lab");
    const get = selector => lab.querySelector(selector);
    const response = await fetch("data.json");
    if (!response.ok) throw new Error("Missing local policy examples");
    const {cases, policies} = await response.json();
    const picker = get("#question");
    const titles = {
        "outdated-policy": "Outdated policy",
        "right-without-support": "Right answer, wrong source",
        "two-claims": "Two claims, one source",
        "invented-refund": "Invented refund",
        "outside-policy": "Outside the policy",
        "unnecessary-abstention": "Unnecessary abstention"
    };
    for (const [id, title] of Object.entries(titles)) picker.add(new Option(title, id));

    function score(selector, value, label) {
        const field = get(selector);
        field.textContent = value === null ? "—" : label;
        if (value === null) delete field.dataset.ok;
        else field.dataset.ok = value === true || value === 1;
    }

    function draw() {
        const example = cases[picker.value];
        const evidence = example.contexts[get("input:checked").value];
        const documents = get("#evidence");
        get(".request").textContent = "“" + example.question + "”";
        get("#claims").textContent = example.claims.join(" ") || "I can’t answer from these policies.";
        documents.replaceChildren();
        if (!evidence.documents.length) documents.textContent = "No document supplied.";
        for (const id of evidence.documents) {
            const policy = policies[id];
            const block = document.createElement("p");
            block.className = "document";
            const label = document.createElement("small");
            label.textContent = id + (policy.current ? " · Current" : " · Superseded");
            label.dataset.ok = policy.current;
            block.append(label, policy.claims.join(" "));
            documents.appendChild(block);
        }
        const {recall, grounding, correct, abstention_ok} = evidence.scores;
        const hits = example.gold.filter(id => evidence.documents.includes(id)).length;
        score("#recall", recall, hits + " / " + example.gold.length);
        score("#grounding", grounding, evidence.supported.filter(Boolean).length + " / " + example.claims.length);
        score("#correct", correct, correct ? "Yes" : "No");
        score("#abstention", abstention_ok, abstention_ok ? "Appropriate" : "Wrong choice");
        get("#reference").textContent = example.expected.length
            ? "Current policy · " + example.expected.join(" ")
            : "The current policy does not cover this request.";
    }

    lab.addEventListener("change", draw);
    draw();
    get(".fallback").hidden = true;
    get(".controls").hidden = false;
})().catch(error => console.warn("Showing the static policy example.", error));
