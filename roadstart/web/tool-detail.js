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
      ? '<label class="field">명세 검색<input id="spec-search" type="search" placeholder="함수 또는 명령어 이름"></label>'
      : "";
  modal(
    tool.name,
    `${kindTag(tool.kind)}<p class="detail-text">${esc(tool.description)}</p>
    <p class="meta">${esc(tool.source)} · ${date(tool.updated)}</p>${filter}
    <div id="specs" class="detail-grid spacer"></div>
    ${hasMetadata ? `<div class="detail-grid">${disclosure("등록 정보", JSON.stringify(metadata, null, 2))}</div>` : ""}
    ${tool.kind === "cli" ? `<button class="danger spacer" data-action="del-cli" data-id="${esc(id)}">CLI 삭제</button>` : ""}`,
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
    if (q && !results.length) list.innerHTML = empty("일치하는 명세가 없어요.");
    if (visible < results.length) {
      const more = document.createElement("button");
      more.textContent = `더 보기 (${visible} / ${results.length})`;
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
