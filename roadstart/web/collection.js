import { t, number } from "./i18n.js";
import { api, esc, icon, modal, notice } from "./ui.js";

// Coverage refers to distinct registered tools, even when categories overlap.
export function categoryBrowser(catalog) {
  const groups = new Map();
  for (const tool of catalog) {
    for (const key of tool.categories.length
      ? tool.categories.map((c) => "+" + c)
      : ["-"]) {
      const group = groups.get(key) || { total: 0, used: 0 };
      group.total++;
      if (tool.uses > 0) group.used++;
      groups.set(key, group);
    }
  }
  if (!groups.size) return "";
  const sorted = [...groups].sort(
    ([a, x], [b, y]) => y.total - x.total || a.localeCompare(b),
  );
  const cells = sorted.map(
    ([
      key,
      { total, used },
    ]) => `<button data-action="browse-category" data-id="${esc(key)}">
  <span class="ellipsis" title="${esc(key.slice(1))}">${key === "-" ? t("uncategorized") : esc(key.slice(1))}</span>
  <span>${number(used)} / ${number(total)}</span>
  <svg viewBox="0 0 100 4" preserveAspectRatio="none" width="100%" height="4" aria-hidden="true">
    <rect width="100" height="4" fill="#303239"/><rect width="${(100 * used) / total}" height="4" fill="#c7cbd4"/>
  </svg></button>`,
  );
  return `<details class="category-browser panel"><summary>${t("browseCategories")} <span class="meta">${number(groups.size)}</span></summary>
   <p class="meta">${t("coverageHint")}</p><div class="category-cells">${cells.join("")}</div></details>`;
}

export async function upgradeGuide() {
  const { tools } = await api("upgrade", "POST", {});
  const units = new Set(tools.map((tool) => tool.managed_by || tool.id));
  const prompt = t("planRequest");
  modal(
    t("upgradeGuide"),
    `<p class="detail-text">${t("planCounts", number(tools.length), number(units.size))}</p>
    <p class="detail-text">${t("planHelp")}</p>
    <label class="field">${t("planPrompt")}<textarea id="plan-request" rows="5" readonly>${esc(prompt)}</textarea></label>
    <button class="primary inline" data-action="copy-plan">${t("copyPlan")}${icon("arrow-up-right")}</button>
    <p class="meta spacer">${t("planNote")}</p><div class="form-error" role="alert"></div>`,
  );
}
export async function copyPlan() {
  const field = document.querySelector("#plan-request");
  try {
    await navigator.clipboard.writeText(field.value);
    notice(t("copiedPlan"));
    const btn = document.querySelector('[data-action="copy-plan"]');
    if (btn) btn.textContent = t("copiedPlan");
  } catch {
    field.focus();
    field.select();
    document.querySelector("#dialog-body .form-error").textContent =
      t("manualCopy");
  }
}
