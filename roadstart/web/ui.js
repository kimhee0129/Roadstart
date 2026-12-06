export const esc = (value = "") =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (char) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[char],
  );
export const icon = (name) =>
  `<svg class="icon" aria-hidden="true"><use href="/icons.svg#${name}"></use></svg>`;
export const names = {
  cli: "CLI",
  mcp: "MCP",
  skill: "Skill",
  plugin: "Plugin",
};
export const glyph = {
  cli: "terminal",
  mcp: "cable",
  skill: "book-open",
  plugin: "blocks",
};
export const date = (value) =>
  value
    ? new Intl.DateTimeFormat("ko-KR", {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(value))
    : "아직 없음";
export const head = (title, description, actions = "") =>
  `<header class="page-head"><div><h1>${title}</h1><p class="sub">${description}</p></div><div class="actions">${actions}</div></header>`;
export const empty = (text) => `<p class="empty">${text}</p>`;
export function button(action, label, symbol, primary = false) {
  return `<button type="button" class="inline ${primary ? "primary" : ""}" data-action="${action}">${symbol ? icon(symbol) : ""}${label}</button>`;
}
export function row(action, id, name, subtitle, symbol, end = "") {
  return `<button class="row" data-action="${action}" data-id="${esc(id)}">
    <span class="tool-icon">${icon(symbol)}</span><span class="grow"><span class="title">${esc(name)}</span>
    <span class="meta ellipsis">${esc(subtitle)}</span></span>${end || icon("chevron-right")}</button>`;
}

export async function api(path, method = "GET", body) {
  const res = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Roadstart": "1" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({}));
    throw new Error(
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? "입력 항목을 확인해 주세요."
          : `요청 실패 (HTTP ${res.status})`,
    );
  }
  return res.json();
}
let timer;
export function notice(text, error = false) {
  const el = document.querySelector("#notice");
  clearTimeout(timer);
  el.textContent = text;
  el.className = "on" + (error ? " bad" : "");
  timer = setTimeout(() => (el.className = ""), error ? 7000 : 3500);
}
const dialog = document.querySelector("#dialog");
export function modal(title, html) {
  document.querySelector("#dialog-title").textContent = title;
  document.querySelector("#dialog-body").innerHTML = html;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
export function close() {
  dialog.close();
}
export function problem(err) {
  const el = document.querySelector("#dialog[open] .form-error");
  if (el) {
    el.textContent = err.message;
    el.className = "form-error message error";
  } else notice(err.message, true);
}
export function ranking(items) {
  return items.length
    ? items
        .map(
          (r, i) =>
            `<div class="result"><div class="tagline"><small>${i + 1}순위</small><strong>${esc(r.name || r.id)}</strong>${kindTag(r.id.split(":")[0])}</div><p>${esc(r.reason)}</p>${(r.preferences || []).map((n) => `<p class="meta">사용자 선호 · ${esc(n.context)} · ${esc(n.feedback)}</p>`).join("")}</div>`,
        )
        .join("")
    : empty(
        "이 작업에 맞는 도구를 찾지 못했어요. 도구 이름이나 필요한 기능을 함께 적어 보세요.",
      );
}
export function sessionRow(s) {
  return row(
    "session",
    s.id,
    s.latest_query || s.project || s.id,
    `${s.project || "Codex"} · ${date(s.updated)} · 추천 ${s.queries} · 평가 ${s.evaluations}`,
    "messages-square",
  );
}
export const kindTag = (kind) =>
  `<span class="type">${esc(names[kind] || kind)}</span>`;
