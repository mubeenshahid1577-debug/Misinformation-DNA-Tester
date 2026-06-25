const analyzeBtn = document.getElementById("analyzeBtn");
const userInput = document.getElementById("userInput");

const loadingPanel = document.getElementById("loadingPanel");
const errorPanel = document.getElementById("errorPanel");
const resultsPanel = document.getElementById("resultsPanel");

const verdictBadge = document.getElementById("verdictBadge");
const confidenceValue = document.getElementById("confidenceValue");
const confidenceBar = document.getElementById("confidenceBar");
const reasonList = document.getElementById("reasonList");
const firstSource = document.getElementById("firstSource");
const firstDate = document.getElementById("firstDate");
const spreadPathList = document.getElementById("spreadPathList");
const timelineList = document.getElementById("timelineList");
const factCheckList = document.getElementById("factCheckList");

function show(element) {
    element.classList.remove("hidden");
}

function hide(element) {
    element.classList.add("hidden");
}

function fillList(listNode, values, renderFn) {
    listNode.innerHTML = "";
    const items = Array.isArray(values) && values.length ? values : ["No data available."];
    items.forEach((value) => {
        const li = document.createElement("li");
        if (renderFn) {
            renderFn(li, value);
        } else {
            li.textContent = value;
        }
        listNode.appendChild(li);
    });
}

function verdictClass(verdict) {
    const clean = (verdict || "").toLowerCase();
    if (clean === "authentic") return "verdict-authentic";
    if (clean === "fake") return "verdict-fake";
    if (clean === "misleading") return "verdict-misleading";
    return "verdict-unverified";
}

function renderResult(data) {
    hide(errorPanel);
    show(resultsPanel);

    const verdict = data.verdict || "Unverified";
    verdictBadge.textContent = verdict;
    verdictBadge.className = `verdict-badge ${verdictClass(verdict)}`;

    const confidence = Number.isFinite(data.confidence) ? data.confidence : Number(data.confidence) || 0;
    const clamped = Math.max(0, Math.min(100, confidence));
    confidenceValue.textContent = `${clamped}%`;
    confidenceBar.style.width = `${clamped}%`;

    fillList(reasonList, data.reasons);

    const origin = data.origin_trace || {};
    firstSource.textContent = origin.first_known_source || "Unknown";
    firstDate.textContent = origin.first_seen_date || "Unknown";
    fillList(spreadPathList, origin.spread_path);
    fillList(timelineList, origin.timeline);

    fillList(factCheckList, data.fact_checks, (li, item) => {
        if (item && typeof item === "object" && item.title && item.url) {
            const a = document.createElement("a");
            a.href = item.url;
            a.textContent = item.title;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            li.appendChild(a);
        } else {
            li.textContent = "No trusted fact-check links found.";
        }
    });
}

function renderError(message) {
    errorPanel.textContent = message || "Something went wrong while analyzing.";
    show(errorPanel);
    hide(resultsPanel);
}

analyzeBtn.addEventListener("click", async () => {
    const input = userInput.value.trim();
    if (!input) {
        renderError("Please paste text or enter a URL before analyzing.");
        return;
    }

    analyzeBtn.disabled = true;
    hide(errorPanel);
    hide(resultsPanel);
    show(loadingPanel);

    try {
        const response = await fetch("/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ input }),
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "Analysis request failed.");
        }

        renderResult(data);
    } catch (error) {
        renderError(error.message);
    } finally {
        hide(loadingPanel);
        analyzeBtn.disabled = false;
    }
});
