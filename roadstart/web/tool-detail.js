import { t, number } from "./i18n.js";
import { api, date, empty, esc, kindTag, modal } from "./ui.js";

function disclosure(title, body) {
  return `<details><summary>${esc(title)}</summary><pre>${esc(body)}</pre></details>`;
}

function upgradeHistory(reports) {
  if (!reports.length) return "";
  return `<div class="detail-grid"><details>
    <summary>${t("upgradeHistory")} (${number(reports.length)})</summary>
    ${reports
      .map((report) => {
        const versions = [
          [
            report.status === "checked" ? "installed" : "previousVersion",
            report.from_version,
          ],
          ["targetVersion", report.to_version],
          ["latest", report.latest_version],
        ]
          .filter(([, value]) => value)
          .map(([key, value]) => t(key) + " " + value);
        return `<article class="note">
        <strong>${t(report.status === "failed" ? "failure" : report.status)}</strong>
        <span class="meta">${date(report.created)}</span>
        <p>${esc(versions.join(" · "))}</p>
        ${report.notes ? `<p>${esc(report.notes)}</p>` : ""}
        ${report.source ? `<span class="meta">${esc(report.source)}</span>` : ""}
      </article>`;
      })
      .join("")}
  </details></div>`;
}

export async function showTool(id) {
  const tool = await api("catalog/" + encodeURIComponent(id));
  const reports = await api(
    "upgrades?tool_id=" + encodeURIComponent(tool.managed_by || id),
  );
  const { functions = [], commands = [], ...metadata } = tool.native;
  const specs = [...functions, ...commands];
  const hasMetadata = Object.values(metadata).some((v) => v != null);
  const limit = 24;
  const facts = [
    ["categories", tool.categories.join(" · ") || t("uncategorized")],
    ["source", tool.install_source || tool.source],
    ["managedBy", tool.managed_by],
    ["installed", tool.installed_version || "—"],
    ["latest", tool.latest_version || "—"],
    ["checkedAt", date(tool.version_checked_at)],
    ["uses", number(tool.uses)],
    ["lastUse", date(tool.last_used)],
    ["evaluations", number(tool.evaluation_count)],
  ];
  const filter =
    specs.length > limit
      ? `<label class="field">${t("specSearch")}<input id="spec-search" type="search" placeholder="${t("specHint")}"></label>`
      : "";
  modal(
    tool.name,
    `${kindTag(tool.kind)}<p class="detail-text">${esc(tool.description)}</p>
    <p class="meta">${esc(tool.id)} · ${date(tool.updated)}</p>
    <dl class="tool-facts">${facts
      .filter(([, value]) => value)
      .map(([label, value]) => `<dt>${t(label)}</dt><dd>${esc(value)}</dd>`)
      .join("")}</dl>
    ${upgradeHistory(reports)}
    ${tool.summary ? `<h3>${t("knowledge")}</h3><p class="detail-text">${esc(tool.summary)}</p>` : ""}
    ${filter}
    <div id="specs" class="detail-grid spacer"></div>
    ${hasMetadata ? `<div class="detail-grid">${disclosure(t("metadata"), JSON.stringify(metadata, null, 2))}</div>` : ""}
    ${tool.kind === "cli" ? `<button class="danger spacer" data-action="del-cli" data-id="${esc(id)}">${t("removeCli")}</button>` : ""}`,
  );
  const list = document.querySelector("#specs"),
    search = document.querySelector("#spec-search");
  let visible = limit;
  function draw() {
    const q = (search?.value || "").trim().toLowerCase();
    const results = specs.filter((s) => s.name.toLowerCase().includes(q));
    list.innerHTML = results
      .slice(0, visible)
      .map((s) =>
        disclosure(
          s.name,
          s.help ??
            s.description + "\n\n" + JSON.stringify(s.inputSchema, null, 2),
        ),
      )
      .join("");
    if (q && !results.length) list.innerHTML = empty(t("noSpecs"));
    if (visible < results.length) {
      const more = document.createElement("button");
      more.textContent = `${t("more")} (${visible} / ${results.length})`;
      more.onclick = () => {
        visible += limit;
        draw();
      };
      list.append(more);
    }
  }
  if (search)
    search.oninput = () => {
      visible = limit;
      draw();
    };
  draw();
}
