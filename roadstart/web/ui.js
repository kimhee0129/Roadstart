import { language, number, t } from "./i18n.js";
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
    ? new Intl.DateTimeFormat(language, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(value))
    : t("none");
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
    headers: {
      "Content-Type": "application/json",
      "X-Roadstart": "1",
      "Accept-Language": language,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({}));
    throw new Error(
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? t("checkFields")
          : `${t("requestFailed")} (HTTP ${res.status})`,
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
dialog.addEventListener("close", () => {
  if (!dialog.open) document.querySelector("#dialog-body").replaceChildren();
});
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
export function relativeDate(value) {
  const elapsed = (Date.now() - Date.parse(value)) / 60000;
  return elapsed >= 0 && elapsed < 1
    ? t("justNow")
    : elapsed >= 1 && elapsed < 1440
      ? new Intl.RelativeTimeFormat(language, { numeric: "auto" }).format(
          -Math.floor(elapsed < 60 ? elapsed : elapsed / 60),
          elapsed < 60 ? "minute" : "hour",
        )
      : date(value);
}
export function sessionRow(s) {
  const query = s.latest_query || s.project || s.id;
  return `<button class="row session-row" data-action="session" data-id="${esc(s.id)}" title="${esc(query)}">
  <span class="tool-icon">${icon("messages-square")}</span>
  <span class="grow"><span class="title">${esc(query)}</span>
  <span class="meta ellipsis">${esc(s.project || "Codex")} · ${t("recommendCount")} ${number(s.queries)} · ${t("evalCount")} ${number(s.evaluations)}</span></span>
  <time title="${date(s.updated)}" datetime="${esc(s.updated)}">${relativeDate(s.updated)}</time>
 </button>`;
}
export const kindTag = (kind) =>
  `<span class="type">${esc(names[kind] || kind)}</span>`;
