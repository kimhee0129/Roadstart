import { t } from "./i18n.js";
import { api, date, empty, esc, kindTag, modal } from "./ui.js";

function disclosure(title, body) {
  return `<details><summary>${esc(title)}</summary><pre>${esc(body)}</pre></details>`;
}

export async function showTool(id) {
  const tool = await api("catalog/" + encodeURIComponent(id));
  const { functions = [], commands = [], ...metadata } = tool.native;
  const specs = [...functions, ...commands];
  const hasMetadata = Object.values(metadata).some((v) => v != null);
  const limit = 24;
  const filter =
    specs.length > limit
      ? `<label class="field">${t("specSearch")}<input id="spec-search" type="search" placeholder="${t("specHint")}"></label>`
      : "";
  modal(
    tool.name,
    `${kindTag(tool.kind)}<p class="detail-text">${esc(tool.description)}</p>
    <p class="meta">${esc(tool.source)} · ${date(tool.updated)}</p>${filter}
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
