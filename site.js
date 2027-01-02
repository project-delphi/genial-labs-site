// Visit counts, campaign tags and conversion events. No cookies, no storage and no personal
// data: every value comes from the address bar or from the link that was used. See
// docs/measurement.md.
(() => {
    // Plain words only. Anything else in an address is dropped and never repeated.
    const token = value => /^[A-Za-z0-9][\w.-]{0,59}$/.test(value || "") ? value : "";

    const query = new URLSearchParams(location.search);
    const campaign = {};
    for (const tag of ["utm_source", "utm_medium", "utm_campaign", "utm_content"]) {
        if (token(query.get(tag))) campaign[tag] = query.get(tag);
    }
    // A campaign page names its own source, for visits whose link lost its tags.
    const page = document.getElementById("main").dataset;
    if (page.source && !campaign.utm_source) {
        campaign.utm_source = page.source;
        campaign.utm_medium = page.medium;
        campaign.utm_campaign = page.campaign;
    }

    // Pass the tags along inside the site, so an enquiry can say which post it came from.
    const tags = Object.entries(campaign);
    if (tags.length) {
        for (const link of document.querySelectorAll("a[href]")) {
            if (link.origin !== location.origin || link.pathname === location.pathname) continue;
            // A feed reader keeps the address it is given, so files and feeds stay plain.
            if (/\.\w+$/.test(link.pathname)) continue;
            const url = new URL(link.href);
            for (const [tag, value] of tags) url.searchParams.set(tag, value);
            link.href = url.pathname + url.search + url.hash;
        }
        const enquiry = document.querySelector('form[action^="https://formspree.io/"]');
        for (const [name, value] of enquiry ? tags : []) {
            enquiry.append(Object.assign(document.createElement("input"), { type: "hidden", name, value }));
        }
    }

    // Events wait here until Plausible's script arrives and reads them.
    window.plausible = window.plausible || function () {
        (window.plausible.q = window.plausible.q || []).push(arguments);
    };
    // It starts once the page has loaded, so it can't slow the first drawing. A visitor who
    // leaves before that is not counted.
    addEventListener("load", () => setTimeout(() => {
        const script = document.createElement("script");
        script.src = "https://plausible.io/js/script.js";
        script.dataset.domain = "genial-labs.com";
        document.head.append(script);
    }));
    const count = (name, props) => window.plausible(name, { props });

    const followed = event => {
        const link = event.target.closest("a[href]");
        if (!link || (event.type === "auxclick" && event.button !== 1)) return;
        const file = link.pathname.match(/^\/evaluation-checklist\/[\w-]+\.(pdf|md)$/);
        if (link.hostname === "calendar.app.google") {
            count("Booking click", { placement: token(new URLSearchParams(link.search).get("utm_content")) });
        } else if (link.protocol === "mailto:") {
            count("Email click", { page: location.pathname });
        } else if (file) {
            count("Checklist download", { format: file[1] });
        }
    };
    document.addEventListener("click", followed);
    document.addEventListener("auxclick", followed);

    // The browser sends this event only once the required fields are filled in. It counts an
    // attempt. The email from Formspree is the proof that an enquiry arrived.
    document.addEventListener("submit", event => {
        const form = event.target;
        if (form.action.startsWith("https://formspree.io/")) {
            count("Enquiry submit", { service: form.elements.service.value || "undecided" });
        } else if (form.action.startsWith("https://buttondown.com/")) {
            count("Newsletter submit", { page: location.pathname });
        }
    });

    // Quarto shows a citation in a popup on hover and on focus. Escape puts it away.
    document.addEventListener("keydown", event => {
        if (event.key !== "Escape") return;
        for (const root of document.querySelectorAll("[data-tippy-root]")) {
            const popup = root._tippy;
            if (root.contains(document.activeElement)) popup.reference.focus();
            popup.clearDelayTimeouts();
            popup.hide();
        }
    });
})();
