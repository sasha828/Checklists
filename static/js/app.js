/* ── State ─────────────────────────────────────────────────────────────────── */
let policyUploaded = false;
let checklistUploaded = false;
let analysisResults = null;

/* ── Helpers ───────────────────────────────────────────────────────────────── */
function showError(msg) {
    const banner = document.getElementById("error-banner");
    document.getElementById("error-text").textContent = msg;
    banner.hidden = false;
    setTimeout(() => { banner.hidden = true; }, 8000);
}

function updateAnalyzeBtn() {
    document.getElementById("analyze-btn").disabled = !(policyUploaded && checklistUploaded);
}

/* ── Drag & Drop + File Input ──────────────────────────────────────────────── */
function setupUpload(type) {
    const dropZone = document.getElementById(`${type}-drop`);
    const fileInput = document.getElementById(`${type}-file`);

    // Click to browse
    dropZone.addEventListener("click", (e) => {
        if (e.target.tagName !== "BUTTON") fileInput.click();
    });

    // Drag events
    ["dragenter", "dragover"].forEach(evt => {
        dropZone.addEventListener(evt, (e) => { e.preventDefault(); dropZone.classList.add("drag-over"); });
    });
    ["dragleave", "drop"].forEach(evt => {
        dropZone.addEventListener(evt, (e) => { e.preventDefault(); dropZone.classList.remove("drag-over"); });
    });

    dropZone.addEventListener("drop", (e) => {
        const files = e.dataTransfer.files;
        if (files.length) uploadFile(type, files[0]);
    });

    fileInput.addEventListener("change", () => {
        if (fileInput.files.length) uploadFile(type, fileInput.files[0]);
    });
}

async function uploadFile(type, file) {
    const formData = new FormData();
    formData.append("file", file);

    const dropZone = document.getElementById(`${type}-drop`);
    const originalContent = dropZone.innerHTML;
    dropZone.innerHTML = `<div class="upload-content"><div class="spinner"></div><p>Uploading & parsing…</p></div>`;

    try {
        const res = await fetch(`/upload/${type}`, { method: "POST", body: formData });
        const data = await res.json();

        if (!res.ok || data.error) {
            showError(data.error || "Upload failed");
            dropZone.innerHTML = originalContent;
            return;
        }

        // Show file info
        document.getElementById(`${type}-info`).hidden = false;
        document.getElementById(`${type}-name`).textContent = data.filename;
        document.getElementById(`${type}-chars`).textContent = `${data.length.toLocaleString()} characters extracted`;

        // Show preview
        const previewBox = document.getElementById(`${type}-preview`);
        document.getElementById(`${type}-preview-text`).textContent = data.preview;
        previewBox.hidden = false;

        // Update status
        const status = document.getElementById(`${type}-status`);
        status.textContent = "Uploaded";
        status.className = "step-status uploaded";

        // Hide drop zone
        dropZone.hidden = true;

        // Update state
        if (type === "policy") policyUploaded = true;
        else checklistUploaded = true;
        updateAnalyzeBtn();

    } catch (err) {
        showError("Network error: " + err.message);
        dropZone.innerHTML = originalContent;
    }
}

function removeFile(type) {
    document.getElementById(`${type}-drop`).hidden = false;
    document.getElementById(`${type}-info`).hidden = true;
    document.getElementById(`${type}-preview`).hidden = true;
    document.getElementById(`${type}-file`).value = "";

    const status = document.getElementById(`${type}-status`);
    status.textContent = "";
    status.className = "step-status";

    if (type === "policy") policyUploaded = false;
    else checklistUploaded = false;
    updateAnalyzeBtn();
}

/* ── Analyze ───────────────────────────────────────────────────────────────── */
async function analyze() {
    const btn = document.getElementById("analyze-btn");
    const loading = document.getElementById("loading");
    const results = document.getElementById("results");

    btn.disabled = true;
    btn.hidden = true;
    loading.hidden = false;
    results.hidden = true;

    try {
        const res = await fetch("/analyze", { method: "POST" });
        const data = await res.json();

        if (!res.ok || data.error) {
            showError(data.error || "Analysis failed");
            btn.hidden = false;
            btn.disabled = false;
            loading.hidden = true;
            return;
        }

        loading.hidden = true;

        if (data.results && Array.isArray(data.results)) {
            analysisResults = data.results;
            renderResults(data.results);
        } else if (data.raw_response) {
            // Fallback: show raw text
            results.hidden = false;
            document.getElementById("results-body").innerHTML = "";
            document.getElementById("results-summary").innerHTML = "";
            document.getElementById("raw-response").hidden = false;
            document.getElementById("raw-response-text").textContent = data.raw_response;
        }

        results.hidden = false;
        results.scrollIntoView({ behavior: "smooth" });

    } catch (err) {
        showError("Network error: " + err.message);
        btn.hidden = false;
        btn.disabled = false;
        loading.hidden = true;
    }
}

function renderResults(items) {
    // Summary counts
    const counts = { complete: 0, partial: 0, not_found: 0 };
    items.forEach(item => {
        const s = item.status || "not_found";
        if (counts[s] !== undefined) counts[s]++;
        else counts.not_found++;
    });

    const summary = document.getElementById("results-summary");
    summary.innerHTML = `
        <span class="summary-badge badge-complete"><span class="status-dot dot-complete"></span> ${counts.complete} Complete</span>
        <span class="summary-badge badge-partial"><span class="status-dot dot-partial"></span> ${counts.partial} Partial</span>
        <span class="summary-badge badge-notfound"><span class="status-dot dot-notfound"></span> ${counts.not_found} Not Found</span>
    `;

    // Table rows
    const tbody = document.getElementById("results-body");
    tbody.innerHTML = items.map(item => {
        const s = item.status || "not_found";
        const dotClass = s === "complete" ? "dot-complete" : s === "partial" ? "dot-partial" : "dot-notfound";
        const label = s === "complete" ? "Complete" : s === "partial" ? "Partial" : "Not Found";

        return `<tr>
            <td><span class="status-dot ${dotClass}"></span><span class="status-label">${label}</span></td>
            <td>${escapeHtml(item.item || "")}</td>
            <td>${escapeHtml(item.answer || "")}</td>
            <td class="ref-text">${item.reference ? escapeHtml(item.reference) : "—"}</td>
        </tr>`;
    }).join("");

    document.getElementById("raw-response").hidden = true;
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

/* ── Export ─────────────────────────────────────────────────────────────────── */
function exportResults() {
    if (!analysisResults) return;
    const blob = new Blob([JSON.stringify(analysisResults, null, 2)], { type: "application/json" });
    downloadBlob(blob, "checklist-results.json");
}

function exportCSV() {
    if (!analysisResults) return;
    const header = "Status,Checklist Item,Answer,Policy Reference\n";
    const rows = analysisResults.map(r =>
        [r.status, r.item, r.answer, r.reference || ""]
            .map(v => `"${String(v).replace(/"/g, '""')}"`)
            .join(",")
    ).join("\n");
    const blob = new Blob([header + rows], { type: "text/csv" });
    downloadBlob(blob, "checklist-results.csv");
}

function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
}

/* ── Reset ─────────────────────────────────────────────────────────────────── */
async function resetAll() {
    await fetch("/reset", { method: "POST" });
    policyUploaded = false;
    checklistUploaded = false;
    analysisResults = null;

    ["policy", "checklist"].forEach(type => {
        document.getElementById(`${type}-drop`).hidden = false;
        document.getElementById(`${type}-info`).hidden = true;
        document.getElementById(`${type}-preview`).hidden = true;
        document.getElementById(`${type}-file`).value = "";
        const status = document.getElementById(`${type}-status`);
        status.textContent = "";
        status.className = "step-status";
    });

    document.getElementById("results").hidden = true;
    document.getElementById("analyze-btn").hidden = false;
    document.getElementById("analyze-btn").disabled = true;
    document.getElementById("loading").hidden = true;

    window.scrollTo({ top: 0, behavior: "smooth" });
}

/* ── Init ──────────────────────────────────────────────────────────────────── */
setupUpload("policy");
setupUpload("checklist");
