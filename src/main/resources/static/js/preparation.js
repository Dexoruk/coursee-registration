const form = document.querySelector("#batch");
const feedback = document.querySelector("#feedback");
const button = document.querySelector("#send");
const rows = Array.from(form.querySelectorAll("tbody tr"));
const storageKey = "quick-add:fall-2026:" + form.dataset.student;
let pending = JSON.parse(sessionStorage.getItem(storageKey) || "null");
if (pending) {
  JSON.parse(pending.fingerprint).forEach((choice, i) => {
    rows[i].querySelector("[name=dept]").value = choice.department;
    rows[i].querySelector("[name=code]").value = choice.code;
    rows[i].querySelector("[name=section]").value = choice.section;
  });
  feedback.textContent =
    "Your previous submission was not confirmed. Retry to retrieve its results.";
}

function newId() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join(
    "",
  );
  return [
    hex.slice(0, 8),
    hex.slice(8, 12),
    hex.slice(12, 16),
    hex.slice(16, 20),
    hex.slice(20),
  ].join("-");
}
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const active = rows.filter(
    (r) =>
      r.querySelector("[name=dept]").value.trim() ||
      r.querySelector("[name=code]").value.trim(),
  );
  const choices = active.map((r) => ({
    department: r.querySelector("[name=dept]").value.trim().toUpperCase(),
    code: r.querySelector("[name=code]").value.trim().toUpperCase(),
    section: Number(r.querySelector("[name=section]").value),
  }));
  if (!choices.length || choices.some((c) => !c.department || !c.code)) {
    feedback.textContent =
      "Enter a department and course code on each used row.";
    return;
  }
  const fingerprint = JSON.stringify(choices);
  if (!pending || fingerprint !== pending.fingerprint)
    pending = { fingerprint, requestId: newId() };
  sessionStorage.setItem(storageKey, JSON.stringify(pending));
  button.disabled = true;
  feedback.textContent = "";
  rows.forEach((r) => (r.querySelector(".outcome").textContent = ""));
  try {
    const response = await fetch("/quick-add", {
      method: "POST",
      signal: AbortSignal.timeout(60000),
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-TOKEN": document.querySelector("meta[name=_csrf]").content,
      },
      body: JSON.stringify({ requestId: pending.requestId, choices }),
    });
    if (response.status === 423) {
      location.assign("/registration-closed");
      return;
    }
    if (!response.ok)
      throw new Error(
        "Submission could not be confirmed. Retry with the same choices.",
      );
    const results = await response.json();
    sessionStorage.removeItem(storageKey);
    results.forEach((result, i) => {
      const cell = active[i].querySelector(".outcome");
      cell.className =
        "outcome " + (result.status === "ADDED" ? "ok" : "failed");
      cell.textContent = result.message;
    });
    const refreshed = await fetch("/courses");
    if (!refreshed.ok) throw new Error("Refresh to see your selected courses.");
    const page = new DOMParser().parseFromString(
      await refreshed.text(),
      "text/html",
    );
    const selected = page.querySelector("#selected");
    if (selected) document.querySelector("#selected").replaceWith(selected);
    const catalog = page.querySelector("details tbody");
    if (catalog) document.querySelector("details tbody").replaceWith(catalog);
  } catch (err) {
    feedback.textContent =
      err.name === "TimeoutError" || err instanceof TypeError
        ? "Quick Add could not confirm the result. Retry with the same choices."
        : err.message;
  } finally {
    button.disabled = false;
  }
});
