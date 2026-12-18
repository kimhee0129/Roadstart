import { dashboard } from "./workspace.js";
import { onboarding, openSetup, bindSetup, setupReturn, firstVisit } from "./onboarding.js";
import { categoryBrowser, upgradeGuide, copyPlan } from "./collection.js";
import { taskList, taskFilter } from "./tasks.js";
import { drawHorizon } from "./horizon.js";
import { decision, selectRanking } from "./decision.js";
import { language, setLanguage, t, number } from "./i18n.js";
import { showTool } from "./tool-detail.js";
import { workflowEditor, bindWorkflowEditor } from "./flow.js";
import { routeLink, demoPath } from "./route.js";
import { analytics } from "./analytics.js";
import {
  api,
  button,
  close,
  date,
  empty,
  esc,
  glyph,
  head,
  icon,
  kindTag,
  modal,
  names,
  notice,
  problem,
} from "./ui.js";

const pages = {
  overview: "layout-dashboard",
  analytics: "chart-column",
  catalog: "library-big",
  sessions: "messages-square",
  evaluations: "notebook-pen",
  settings: "cog",
};
const content = document.querySelector("#content");
document.querySelector(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  document.querySelector("#main").focus();
});
const view = () =>
  location.hash === "#demo" ? "analytics" :
  Object.hasOwn(pages, location.hash.slice(1))
    ? location.hash.slice(1)
    : "overview";
const nav = document.querySelector("#nav");
const languagePicker = document.querySelector("#language");
function localize() {
  document.documentElement.lang = language;
  document.querySelector(".skip").textContent = t("skip");
  document.querySelector("footer span").textContent = t("local");
  document
    .querySelector("#close-dialog")
    .setAttribute("aria-label", t("close"));
  languagePicker.value = language;
  languagePicker.setAttribute("aria-label", t("language"));
  nav.setAttribute("aria-label", t("nav"));
  nav.innerHTML = Object.entries(pages)
    .map(
      ([key, symbol]) =>
        `<a href="#${key}" data-page="${key}" title="${t(key)}">${icon(symbol)}${t(key)}</a>`,
    )
    .join("");
}
localize();
content.textContent = t("loading");
api("health")
  .then(({ version }) => {
    document.querySelector("#version").textContent = "Roadstart v" + version;
  })
  .catch(() => {});
languagePicker.addEventListener("change", async () => {
  const activeForm = content.querySelector("form");
  const fields = activeForm && new FormData(activeForm);
  setLanguage(languagePicker.value);
  localize();
  await render();
  const form = activeForm && document.getElementById(activeForm.id);
  if (form) {
    for (const [name, value] of fields) {
      const input = form.elements.namedItem(name);
      if (input && !input.disabled) input.value = value;
    }
  }
});
document.querySelector("#close-dialog").innerHTML = icon("x");
document.querySelector("#close-dialog").onclick = close;
let catalog = [],
  notes = [],
  tab = "all",
  category = "",
  activity = "allActivity",
  categorizing = false,
  needle = "",
  page = 0,
  ticket = 0,
  syncPending = false,
  lastAnswer = null,
  recommendError = "",
  lastQuery = "",
  advisePending = false,
  syncReport = null;
const key = encodeURIComponent;
let workspace = sessionStorage.getItem("roadstart.workspace") || "";
bindSetup(render, (cwd) => {
  workspace = cwd;
  sessionStorage.setItem("roadstart.workspace", cwd);
  lastAnswer = null;
  recommendError = "";
  syncReport = null;
});
function browserSession(cwd) {
  const slot = cwd ? "roadstart.session:" + cwd : "roadstart.session";
  let id = sessionStorage.getItem(slot);
  if (!id) {
    id = "web-" + crypto.randomUUID();
    sessionStorage.setItem(slot, id);
  }
  return {
    session_id: id,
    project: cwd ? cwd.split(/[\\/]/).pop() : "Dashboard",
  };
}
function workspacePicker(roots) {
  if (workspace && !roots.includes(workspace)) {
    workspace = "";
    sessionStorage.removeItem("roadstart.workspace");
    lastAnswer = null;
    recommendError = "";
  }
  if (!roots.length) return "";
  const options = roots
    .map((root) => {
      const name = root.split(/[\\/]/).pop();
      const sameName =
        roots.filter((path) => path.split(/[\\/]/).pop() === name).length > 1;
      return `<option value="${esc(root)}" title="${esc(root)}" ${root === workspace ? "selected" : ""}>${esc(sameName ? root : name)}</option>`;
    })
    .join("");
  return `<select id="workspace-picker" name="cwd" aria-label="${t("project")}" ${advisePending ? "disabled" : ""}><option value="">${t("sharedTools")}</option>${options}</select>`;
}
function syncButton() {
  return syncPending
    ? `<button disabled>${t("refreshing")}</button>`
    : button("sync", t("refresh"), "refresh-cw");
}
function syncStatus() {
  if (!syncReport) return "";
  return `<details class="message"><summary>${t("syncWarnings", number(syncReport.length))}</summary>${syncReport.map((x) => `<div>${esc(x)}</div>`).join("")}</details>`;
}
function responseBox() {
  if (recommendError)
    return `<div class="results message error" role="alert">${esc(recommendError)}</div>`;
  if (!lastAnswer) return "";
  return `<section class="results panel block"><div class="section-head"><h2>${t("results")}</h2><span class="type">${lastAnswer.mode === "empty" ? t("noMatches") : "Hydrogen"}</span></div>
  <p class="meta">${esc(lastAnswer.query)}</p>${routeLink(lastAnswer)}${lastAnswer.warning ? `<p class="message">${esc(lastAnswer.warning)}</p>` : ""}${decision(lastAnswer, true)}</section>`;
}
async function overview() {
  const data = await api("overview?insights=true");
  const picker = workspacePicker(data.workspaces);
  data.last_sync = data.setup?.projects?.find(p => p.cwd === workspace)?.updated
    ?? (workspace ? null : data.last_sync);
  const setup = onboarding(data, workspace);
  const welcome = firstVisit(data);
  const form = `
  <form id="recommend-form">
    <div class="command">
     ${icon("search")}
     <input name="query" aria-label="${t("task")}" placeholder="${t("taskHint")}" maxlength="4000" required pattern=".*\\S.*" value="${esc(lastQuery)}" autocomplete="off" ${advisePending ? "readonly" : ""}>
     <button class="inline primary" ${advisePending ? "disabled" : ""}>${advisePending ? t("finding") : t("getTools")}${icon("arrow-right")}</button>
    </div>
    <div class="query-options">
    ${picker ? `<label class="project-select">${icon("folder")}${picker}</label>` : ""}
    ${data.key_set ? `<span class="model-name">${icon("spark")}Hydrogen</span><a href="#settings">${t("costs")}${icon("arrow-up-right")}</a>` : `<a href="#settings">${t("connect")}${icon("arrow-up-right")}</a>`}
    </div>
  </form>`;
  return `<section class="horizon">
  <canvas aria-hidden="true" id="sky"></canvas>
  <div class="focus-area">
    ${welcome ? `<h1>${language === "ko" ? "Roadstart 시작하기" : "Welcome to Roadstart"}</h1>
    <p class="setup-tagline">${language === "ko" ? "이미 설치한 도구 중에, 이번 작업에 더 잘 맞는 게 있을까요?" : "Which of the tools you already have would work best for your next task?"}</p>` : `<h1>${t("ask")}</h1>${form}`}
  </div></section>
  ${setup}${welcome ? `<section class="setup-sandbox"><h2>${t("ask")}</h2>${form}</section>` : ""}
  ${responseBox()}${syncStatus()}${dashboard(data, syncButton())}`;
}
const statuses = {
  allActivity: () => true,
  new: (tool) => tool.is_new,
  unused: (tool) => !tool.uses,
  recorded: (tool) => tool.uses > 0,
  versionDiff: (tool) =>
    tool.installed_version &&
    tool.latest_version &&
    tool.installed_version !== tool.latest_version,
  versionMissing: (tool) => !tool.installed_version,
};
function toolRow(tool) {
  const labels = tool.categories.length
    ? tool.categories.join(" · ")
    : t("uncategorized");
  const description = [tool.workspace, tool.description]
    .filter(Boolean)
    .join(" · ");
  return `<button class="row tool-entry" data-action="tool" data-id="${esc(tool.id)}">
    <span class="tool-icon">${icon(glyph[tool.kind])}</span>
    <span class="grow"><span class="title">${esc(tool.name)}${tool.installed_version ? ` <small>${esc(tool.installed_version)}</small>` : ""}</span>
    <span class="meta ellipsis">${esc(description)}</span></span>
    <span class="tool-category ellipsis" title="${esc(labels)}">${esc(labels)}</span>
    <span class="tool-count">${tool.is_new ? t("new") : t("verifiedUses", number(tool.uses))}</span>
    ${kindTag(tool.kind)}${icon("chevron-right")}</button>`;
}
function catalogRows() {
  const filter = needle.trim().toLocaleLowerCase();
  const rows = catalog.filter(
    (tool) =>
      (tab === "all" || tool.kind === tab) &&
      statuses[activity](tool) &&
      (!category ||
        (category === "-"
          ? !tool.categories.length
          : tool.categories.includes(category.slice(1)))) &&
      (!filter ||
        [
          tool.name,
          tool.description,
          tool.id,
          tool.workspace,
          tool.installed_version,
          ...tool.categories,
        ]
          .join(" ")
          .toLocaleLowerCase()
          .includes(filter)),
  );
  const size = 24,
    max = Math.max(1, Math.ceil(rows.length / size));
  page = Math.min(page, max - 1);
  return `<p class="meta">${t("toolsFound", number(rows.length))}</p><div class="tablepanel panel">
   ${rows.length ? `<div class="tool-entry column-head" aria-hidden="true"><span></span><span>${t("tool")}</span><span>${t("categories")}</span><span>${t("uses")}</span><span>${t("type")}</span></div>` : ""}${
     rows
       .slice(page * size, (page + 1) * size)
       .map(toolRow)
       .join("") || empty(t("noTools"))
   }</div>
  ${max > 1 ? `<div class="pager"><button data-action="prev" ${page === 0 ? "disabled" : ""}>${t("prev")}</button><span class="meta">${page + 1} / ${max}</span><button data-action="next" ${page + 1 >= max ? "disabled" : ""}>${t("next")}</button></div>` : ""}`;
}
function filterButtons() {
  return [["all", t("all")], ...Object.entries(names)]
    .map(
      ([k, v]) =>
        `<button data-action="tab" data-id="${k}" aria-pressed="${tab === k}">${v}</button>`,
    )
    .join("");
}
async function catalogPage() {
  catalog = await api("catalog");
  const categories = [
    ...new Set(catalog.flatMap((tool) => tool.categories)),
  ].sort((a, b) => a.localeCompare(b, language));
  const remaining = catalog.filter((tool) => !tool.categories.length).length;
  if (
    category &&
    (category === "-" ? !remaining : !categories.includes(category.slice(1)))
  )
    category = "";
  const classify = categorizing
    ? `<button disabled>${t("categorizing")}</button>`
    : remaining
      ? button("categorize", t("categorize"))
      : "";
  return (
    head(
      t("toolCatalog"),
      t("catalogIntro"),
      (catalog.length ? button("upgrade-guide", t("upgradeGuide")) : "") +
        classify +
        syncButton() +
        button("add", t("addCli"), "plus", true),
    ) +
    syncStatus() +
    categoryBrowser(catalog) +
    `
  <div class="toolbar"><div class="seg" id="filters">${filterButtons()}</div>
  <div class="catalog-search">
  <select id="category" aria-label="${t("categories")}"><option value="">${t("allCategories")}</option>
  ${remaining ? `<option value="-" ${category === "-" ? "selected" : ""}>${t("uncategorized")} (${number(remaining)})</option>` : ""}
  ${categories.map((label) => `<option value="+${esc(label)}" ${category === "+" + label ? "selected" : ""}>${esc(label)}</option>`).join("")}</select>
  <select id="activity" aria-label="${t("activity")}">${Object.keys(statuses)
    .map(
      (name) =>
        `<option value="${name}" ${activity === name ? "selected" : ""}>${t(name)}</option>`,
    )
    .join("")}</select>
  <input class="search" id="search" type="search" aria-label="${t("search")}" placeholder="${t("searchHint")}" value="${esc(needle)}"></div></div><div id="catalog-rows">${catalogRows()}</div>`
  );
}
const historyFilters = {
  sessions: { term: "", filter: "taskList" },
  evaluations: { term: "", author: "", type: "allNotes" },
};
let sessions = [],
  tasks = [],
  pendingReviews = [],
  reviewing = false,
  summaries = [];
const noteTypes = {
  allNotes: () => true,
  preference: (n) => n.scope === "preference",
  guidance: (n) => n.guidance,
  bugNote: (n) => n.bug_note,
  taskFeedback: (n) => n.author === "user" && n.scope === "task",
};
function historyBar(screen) {
  const { term, author } = historyFilters[screen];
  const isNotes = screen === "evaluations";
  const label = t(isNotes ? "findNote" : "findSession");
  return `<div class="history-bar">
   <label>${icon("search")}<input id="history-search" type="search" placeholder="${label}" aria-label="${label}" value="${esc(term)}"></label>
   ${
     isNotes
       ? `<select id="author" aria-label="${t("authorFilter")}">
     <option value="">${t("allAuthors")}</option>
     <option value="user" ${author === "user" ? "selected" : ""}>${t("user")}</option>
     <option value="agent" ${author === "agent" ? "selected" : ""}>Codex</option></select><select id="note-type" aria-label="${t("noteType")}">${Object.keys(
       noteTypes,
     )
       .map(
         (k) =>
           `<option value="${k}" ${historyFilters.evaluations.type === k ? "selected" : ""}>${t(k)}</option>`,
       )
       .join("")}</select>`
       : taskFilter(historyFilters.sessions.filter)
   }
 </div>`;
}
function noResults() {
  return `<div class="empty panel">${t("noRecords")} ${button("reset-history", t("clearFilters"))}</div>`;
}
function matches(term, ...values) {
  const text = values.join(" ").toLocaleLowerCase();
  return term
    .toLocaleLowerCase()
    .trim()
    .split(/\s+/)
    .every((word) => text.includes(word));
}
function sessionList() {
  return taskList(tasks, sessions, historyFilters.sessions, matches, noResults);
}
async function sessionsPage() {
  [sessions, tasks] = await Promise.all([api("sessions"), api("tasks")]);
  if (!tasks.length && sessions.length)
    historyFilters.sessions.filter = "bySession";
  return (
    head(t("sessions"), t("sessionsIntro")) +
    historyBar("sessions") +
    `<div id="history-list">${sessionList()}</div>`
  );
}
function noteCard(n, controls = true) {
  const kind = n.guidance
    ? t("guidance")
    : n.scope === "preference"
      ? t("preference")
      : t("taskNote");
  const edit =
    controls && n.can_evaluate
      ? `<button data-action="edit-note" data-id="${n.id}">${t("edit")}</button>`
      : "";
  return `<article class="note"><div class="tagline"><strong>${esc(n.tool_name)}</strong><span class="type">${n.author === "user" ? t("user") : "Codex"} · ${kind}</span></div>
  <p class="meta">${esc(n.context)} · ${esc(n.project)} · ${date(n.updated)}</p><p>${esc(n.guidance || n.feedback)}</p>
  ${n.bug_note ? `<p class="message">${t("bugNote")} · ${esc(n.bug_note)}</p>` : ""}
  ${n.guidance ? `<details><summary>${t("observation")}</summary><p>${esc(n.feedback)}</p></details>` : ""}
  ${n.original_feedback ? `<details><summary>${t("original")}</summary><p>${esc(n.original_feedback)}</p></details>` : ""}
  ${controls ? `<div class="actions">${edit}<button data-action="del-note" data-id="${n.id}">${t("delete")}</button></div>` : ""}</article>`;
}
async function evaluations() {
  const [recordsByTool, tools] = await Promise.all([
    api("evaluations"),
    api("catalog"),
  ]);
  notes = recordsByTool;
  summaries = tools.filter((tool) => tool.summary);
  pendingReviews = tools
    .filter(
      (tool) => tool.can_evaluate && !tool.summary && tool.evaluation_count,
    )
    .sort((a, b) => b.evaluation_count - a.evaluation_count);
  const review = reviewing
    ? `<button disabled>${t("reviewing")}</button>`
    : pendingReviews.length
      ? button("review-notes", t("reviewNotes"))
      : "";
  return (
    head(
      t("evaluations"),
      t("evalIntro"),
      review + button("new-note", t("addFeedback"), "plus", true),
    ) +
    historyBar("evaluations") +
    `<div id="history-list">${noteList()}</div>`
  );
}
function noteList() {
  const { term, author, type } = historyFilters.evaluations;
  const found = notes.filter(
    (n) =>
      noteTypes[type](n) &&
      (!author || author === n.author) &&
      matches(
        term,
        n.tool_name,
        n.tool_id,
        n.context,
        n.project,
        n.feedback,
        n.guidance,
        n.original_feedback,
        n.bug_note,
      ),
  );
  const reviews = summaries.filter(
    (tool) =>
      !author &&
      type === "allNotes" &&
      matches(term, tool.name, tool.id, tool.summary),
  );
  if (
    !found.length &&
    !reviews.length &&
    (term || author || type !== "allNotes")
  )
    return noResults();
  const activeLesson = (n) =>
    n.can_evaluate && (n.guidance || n.scope === "preference" || n.bug_note);
  const groups = new Map();
  for (const n of found.filter(activeLesson)) {
    if (!groups.has(n.tool_id)) groups.set(n.tool_id, []);
    groups.get(n.tool_id).push(n);
  }
  const grouped = [...groups.values()]
    .map((group) => {
      if (group.length === 1 || term || author || type !== "allNotes")
        return group.map((n) => noteCard(n)).join("");
      const top = group.filter((n) => n.scope === "preference");
      const observations = group.filter((n) => n.scope !== "preference");
      if (observations.length) top.push(observations.shift());
      return (
        top.map((n) => noteCard(n)).join("") +
        (observations.length
          ? `<details class="earlier-guidance"><summary>${t("previousGuidance", number(observations.length))}</summary>${observations.map((n) => noteCard(n)).join("")}</details>`
          : "")
      );
    })
    .join("");
  const records = found.filter((n) => !activeLesson(n));
  return (
    (reviews.length
      ? `<section class="panel block consolidated"><h2>${t("summaries")}</h2>
    ${reviews
      .map(
        (
          tool,
        ) => `<details class="note"><summary>${esc(tool.name)} · ${t("evaluationSummary", number(tool.evaluation_count))}</summary>
    <p>${esc(tool.summary)}</p><div class="actions"><button data-action="tool" data-id="${esc(tool.id)}">${t("reviewSources")}</button></div></details>`,
      )
      .join("")}</section>`
      : "") +
    `<section class="panel block"><h2>${t("rawNotes")}</h2>${grouped || empty(t("noLessons"))}</section>
    ${records.length ? `<details class="panel block spacer" ${term || author || type !== "allNotes" ? "open" : ""}><summary>${t("previous", number(records.length))}</summary>${records.map((n) => noteCard(n)).join("")}</details>` : ""}`
  );
}
async function settingsPage() {
  const [settings, overview] = await Promise.all([
    api("settings"),
    api("overview"),
  ]);
  const usage = overview.usage;
  return (
    head(t("settings"), t("settingsIntro")) + setupReturn() +
    `<div class="settings-grid"><section class="panel settings"><form id="settings-form">
  <div class="section-head"><h2>OpenRouter</h2><span class="type">${settings.key_set ? t("keySet") : t("keyMissing")}</span></div>
  <label class="field">${t("apiKey")}<input type="password" autocomplete="new-password" name="api_key" ${settings.key_env ? "disabled" : ""} placeholder="${settings.key_env ? t("keyEnv") : settings.key_set ? t("newKey") : t("keyHint")}">
  <small class="meta">${settings.key_env ? t("keyManaged") : t("keyStored")}</small></label>
  <label class="field">${t("model")}<input readonly value="${esc(settings.chat_model)}"></label>
  <label class="field">${t("embedding")}<input name="embed_model" maxlength="300" required pattern=".*\\S.*" value="${esc(settings.embed_model)}"></label><p class="meta">${t("modelsRequired")}</p>
  <div class="actions"><button class="primary">${t("saveSettings")}</button>${settings.key_set && !settings.key_env ? button("clear-key", t("clearKey")) : ""}</div></form></section>
  <section class="settings panel block billing">
  <h2>${t("usage")}</h2>
  <div class="bill-total"><span>Roadstart · ${usage.unknown ? t("known") : t("total")}</span>
    <strong>${usage.unknown && !usage.priced ? "—" : "$" + esc(usage.verified_usd)}</strong>
    <span class="meta">${t("tokens", number(usage.calls), number(usage.tokens))}${usage.unknown ? ` · ${t("unpriced", number(usage.unknown))}` : ""}</span>
  </div>
  ${usage.models
    .map(
      (m) => `<div class="model-cost"><span>${esc(m.model)}</span>
  <span>${m.unknown === m.calls ? t("noPrice") : "$" + esc(m.verified)}</span>
  ${m.unknown ? `<span class="meta">${t("unpriced", number(m.unknown))}</span>` : ""}</div>`,
    )
    .join("")}
  ${settings.key_set ? `<div id="key-cost" aria-live="polite"><h3>${t("totalKey")}</h3><p class="meta">${t("loading")}</p></div>` : ""}
  </section></div>`
  );
}
async function keyCost(target) {
  const spend = await api("billing/key").catch(() => null);
  if (!target.isConnected) return;
  target.innerHTML =
    `<h3>${t("totalKey")}</h3>` +
    (spend
      ? `<p>$${esc(spend.total_usd)}</p><p class="meta">${t("credit")} $${esc(spend.credit_usd)} · ${t("byok")} $${esc(spend.byok_usd)}</p>`
      : `<p class="meta">${t("keyUnavailable")}</p>`);
}
const screens = {
  overview,
  analytics,
  catalog: catalogPage,
  sessions: sessionsPage,
  evaluations,
  settings: settingsPage,
};
async function render() {
  const current = view(),
    seq = ++ticket;
  for (const entry of nav.children) {
    if (entry.dataset.page === current)
      entry.setAttribute("aria-current", "page");
    else entry.removeAttribute("aria-current");
  }
  content.setAttribute("aria-busy", "true");
  try {
    const html = location.hash === "#demo" ? demoPath() : await screens[current]();
    if (seq === ticket) {
      content.innerHTML = html;
      const billing = document.querySelector("#key-cost");
      if (billing) keyCost(billing);
      if (current === "overview") drawHorizon(document.querySelector("#sky"));
      document.title = t(current) + " · Roadstart";
    }
  } catch (err) {
    if (seq === ticket)
      content.innerHTML = `<p class="message error">${esc(err.message)}</p>${button("retry", t("retry"))}`;
  } finally {
    if (seq === ticket) content.setAttribute("aria-busy", "false");
  }
}
async function showSession(id, target) {
  const s = await api("sessions/" + key(id));
  const records = [...s.recommendations, ...(s.unranked_tasks || [])];
  const selected =
    target &&
    records.find((r) =>
      target.task ? r.task_id === target.task : r.query === target.query,
    );
  if (selected)
    records.unshift(...records.splice(records.indexOf(selected), 1));
  const related = new Set(records.map((r) => r.task_id).filter(Boolean));
  const other = s.evaluations.filter((n) => !related.has(n.task_id));
  function taskDetail(r, i) {
    const linked = r.task_id
      ? s.evaluations.filter((n) => n.task_id === r.task_id)
      : [];
    const old = r.query && !r.trace;
    const heading = r.query || r.task_id;
    return `<details class="session-decision" ${i === 0 ? "open" : ""}>
      <summary>${esc(heading)}${r.mode === "local" ? " · " + t("localSearch") : ""}</summary>
      ${r.updated ? `<div class="meta">${date(r.updated)}${old ? " · " + t("noTrace") : ""}</div>` : ""}
      ${view() === "analytics" ? "" : routeLink({ ...r, session_id: id })}
      ${workflowEditor(r, id)}
      ${decision(r)}
      ${linked.length ? `<h3 class="spacer">${t("evaluations")}</h3>${linked.map((n) => noteCard(n, false)).join("")}` : ""}
    </details>`;
  }
  modal(
    s.project || t("sessions"),
    `<p class="meta">${esc(s.id)} · ${date(s.updated)}</p><h3 class="spacer">${t("byTask")}</h3>
    ${records.map(taskDetail).join("") || empty(t("noQueries"))}
    ${other.length ? `<h3 class="spacer">${t("sessionScope")}</h3>${other.map((n) => noteCard(n, false)).join("")}` : ""}`,
  );
  const method = document.querySelector(".session-decision[open] .rank-method");
  if (method && target?.method) {
    method.value = target.method;
    selectRanking(method);
  }
  document.querySelector("#close-dialog").focus({ preventScroll: true });
}
bindWorkflowEditor(async (id, task, editor) => {
  await render();
  if (editor.isConnected) await showSession(id, { task });
});
function confirmAction(title, description, action, id) {
  modal(
    title,
    `<p class="detail-text">${esc(description)}</p><div class="actions spacer"><button data-action="cancel">${t("cancel")}</button><button class="danger" data-action="${action}" data-id="${esc(id)}">${t("delete")}</button></div><div class="form-error" role="alert"></div>`,
  );
}
async function perform(action, id, data) {
  if (action === "reset-history") {
    const input = document.querySelector("#history-search");
    input.value = "";
    const author = document.querySelector("#author");
    if (author) {
      author.value = "";
      document.querySelector("#note-type").value = "allNotes";
    }
    const filter = document.querySelector("#task-filter");
    if (filter) filter.value = tasks.length ? "taskList" : "bySession";
    refreshHistory();
    input.focus();
    return;
  }
  if (action === "retry") return render();
  if (action === "upgrade-guide") return upgradeGuide();
  if (action === "copy-plan") return copyPlan();
  if (action === "browse-category") {
    tab = "all";
    category = id;
    activity = "allActivity";
    needle = "";
    page = 0;
    document.querySelector(".category-browser").open = false;
    document.querySelector("#category").value = id;
    document.querySelector("#activity").value = activity;
    document.querySelector("#search").value = "";
    document.querySelector("#filters").innerHTML = filterButtons();
    document.querySelector("#catalog-rows").innerHTML = catalogRows();
    document.querySelector("#category").focus({ preventScroll: true });
    document.querySelector(".toolbar").scrollIntoView({ block: "nearest" });
    return;
  }
  if (action === "review-notes" && !reviewing && pendingReviews.length) {
    return modal(
      t("reviewNotes"),
      `<form id="review-form">
      <label class="field">${t("reviewTarget")}<select name="tool_id">
       ${pendingReviews.map((tool) => `<option value="${esc(tool.id)}">${esc(tool.name)} · ${names[tool.kind]} · ${t("evaluationSummary", number(tool.evaluation_count))}</option>`).join("")}
       ${pendingReviews.length > 1 ? `<option value="">${t("allPending", number(pendingReviews.length))}</option>` : ""}
      </select></label>
      <p class="detail-text">${t("reviewInfo")}</p>
      <div class="actions spacer"><button class="primary">${t("reviewNotes")}</button>${button("cancel", t("cancel"))}</div>
    </form>`,
    );
  }
  if (action === "cancel") return close();
  if (action === "categorize") {
    const pending = catalog.filter((tool) => !tool.categories.length).length;
    return modal(
      t("categorize"),
      `<p class="detail-text">${t("categoryPrompt", number(pending))}</p>
      <div class="actions spacer">${button("cancel", t("cancel"))}${button("start-categorize", t("categorize"), null, true)}</div>`,
    );
  }
  if (action === "start-categorize") {
    if (categorizing) return;
    close();
    categorizing = true;
    const trigger = document.querySelector('[data-action="categorize"]');
    if (trigger) {
      trigger.disabled = true;
      trigger.textContent = t("categorizing");
    }
    try {
      const data = await api("categorize", "POST", {});
      notice(
        t("categorized", number(data.categorized), number(data.remaining)),
      );
    } finally {
      categorizing = false;
      if (view() === "catalog") await render();
    }
    return;
  }
  if (action === "sync") {
    if (syncPending) return;
    if (!workspace) return openSetup();
    syncPending = true;
    for (const b of document.querySelectorAll('[data-action="sync"]')) {
      b.disabled = true;
      b.textContent = t("refreshing");
    }
    try {
      const report = await api("catalog/sync", "POST", { cwd: workspace });
      syncReport = report.warnings.length ? report.warnings : null;
      notice(syncReport ? t("syncedNotice") : t("synced"));
    } finally {
      syncPending = false;
      if (["catalog", "overview"].includes(view())) await render();
    }
    return;
  }
  if (action === "example") {
    const field = document.querySelector("#recommend-form input");
    if (!field.value) lastQuery = field.value = t("exampleQuery");
    field.focus();
    field.select();
    return;
  }
  if (action === "history") {
    historyFilters.sessions = { term: "", filter: id };
    return;
  }
  if (action === "show-preferences") {
    historyFilters.evaluations = {
      term: "",
      author: "user",
      type: "preference",
    };
    return;
  }
  if (action === "filter-kind" || action === "filter-activity") {
    tab = action === "filter-kind" ? id : "all";
    category = "";
    activity = action === "filter-activity" ? id : "allActivity";
    needle = "";
    page = 0;
    location.hash = "catalog";
    return;
  }
  if (["tab", "prev", "next"].includes(action)) {
    if (action === "tab") {
      tab = id;
      page = 0;
      document.querySelector("#filters").innerHTML = filterButtons();
    } else page += action === "prev" ? -1 : 1;
    const list = document.querySelector("#catalog-rows");
    list.innerHTML = catalogRows();
    if (action !== "tab") {
      list.querySelector("button")?.focus({ preventScroll: true });
      document.querySelector(".toolbar").scrollIntoView({ block: "start" });
    } else {
      document
        .querySelector("#filters [aria-pressed=true]")
        .focus({ preventScroll: true });
    }
    return;
  }
  if (action === "tool") return showTool(id);
  if (action === "session") return showSession(id);
  if (action === "task") return showSession(id, data);
  if (action === "add")
    return modal(
      t("addCli"),
      `<form id="add-form"><label class="field">${t("cliName")}<input name="name" autofocus placeholder="${t("cliHint")}" required maxlength="100"></label>
    <p class="meta">${t("cliHelp")}</p><div class="form-error" role="alert"></div><button class="primary spacer">${t("register")}</button></form>`,
    );
  if (action === "new-note") {
    const tools = (await api("catalog")).filter((tool) => tool.can_evaluate);
    if (!tools.length)
      return modal(
        t("addFeedback"),
        empty(
          `<a href="#catalog" data-action="cancel">${t("registerFirst")}</a>`,
        ),
      );
    const session = browserSession(workspace);
    const task = sessionStorage.getItem("roadstart.task:" + session.session_id);
    return modal(
      t("addFeedback"),
      `<form id="note-form" data-task="${esc(task)}">
      <p class="meta">${esc(session.project)}${task ? " · " + t("taskId") + " · " + esc(task) : ""}</p>
      <label class="field">${t("tool")}<select name="tool_id">${tools.map((tool) => `<option value="${esc(tool.id)}">${esc(tool.name)} · ${names[tool.kind]}${tool.workspace ? " · " + esc(tool.workspace) : ""}</option>`).join("")}</select></label>
      <label class="field">${t("scope")}<select name="scope"><option value="task">${t("thisTask")}</option><option value="preference">${t("persistent")}</option></select></label>
      <label class="field">${t("context")}<input placeholder="${t("example")}" name="context" required maxlength="4000"></label>
      <label class="field">${t("feedback")}<textarea name="feedback" placeholder="${t("feedbackHint")}" required rows="3" maxlength="4000"></textarea></label><label class="field">${t("originalOptional")}<textarea name="original_feedback" rows="2" maxlength="4000" placeholder="${t("originalHint")}"></textarea></label><div class="form-error" role="alert"></div><button class="primary">${t("record")}</button></form>`,
    );
  }
  if (action === "edit-note") {
    const n = notes.find((x) => String(x.id) === id);
    return modal(
      t("editEval"),
      `<form id="edit-form" data-id="${esc(id)}"><label class="field">${esc(n.tool_name)} · ${n.author === "user" ? t("feedback") : t("observation")}<textarea name="feedback" placeholder="${t("feedbackHint")}" required rows="4" maxlength="4000">${esc(n.feedback)}</textarea></label>
      ${n.author === "user" ? `<label class="field">${t("originalOptional")}<textarea name="original_feedback" rows="2" maxlength="4000">${esc(n.original_feedback)}</textarea></label>` : ""}
      ${n.author === "agent" ? `<label class="field">${t("nextUse")}<textarea name="guidance" rows="3" maxlength="1000" placeholder="${t("guidanceHint")}">${esc(n.guidance)}</textarea></label><label class="field">${t("bugNote")}<textarea name="bug_note" rows="2" maxlength="1000">${esc(n.bug_note)}</textarea></label>` : ""}
      <div class="form-error" role="alert"></div><button class="primary">${t("save")}</button></form>`,
    );
  }
  if (action === "del-note")
    return confirmAction(
      t("removeNote"),
      t("removeEffect"),
      "confirm-note",
      id,
    );
  if (action === "clear-key")
    return confirmAction(
      t("removeKey"),
      t("removeKeyQuestion"),
      "confirm-key",
      "",
    );
  if (action === "del-cli")
    return confirmAction(
      t("removeCli"),
      t("removeCliQuestion"),
      "confirm-cli",
      id,
    );
  if (action === "confirm-note") await api("evaluations/" + key(id), "DELETE");
  if (action === "confirm-cli") await api("catalog/" + key(id), "DELETE");
  if (action === "confirm-key") await api("settings", "PATCH", { api_key: "" });
  close();
  notice(t("deleted"));
  await render();
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-action]");
  if (b && !b.disabled)
    perform(b.dataset.action, b.dataset.id, b.dataset).catch(problem);
});
function refreshHistory() {
  const author = document.querySelector("#author");
  const filters = author ? historyFilters.evaluations : historyFilters.sessions;
  filters.term = document.querySelector("#history-search").value;
  if (author) {
    filters.author = author.value;
    filters.type = document.querySelector("#note-type").value;
  } else filters.filter = document.querySelector("#task-filter").value;
  document.querySelector("#history-list").innerHTML = author
    ? noteList()
    : sessionList();
}
document.addEventListener("input", (e) => {
  if (e.target.id === "history-search") refreshHistory();
  if (e.target.name === "query") lastQuery = e.target.value;
  if (e.target.id === "search") {
    needle = e.target.value;
    page = 0;
    document.querySelector("#catalog-rows").innerHTML = catalogRows();
  }
});
document.addEventListener("change", async (e) => {
  if (["author", "note-type", "task-filter"].includes(e.target.id))
    refreshHistory();
  if (e.target.matches(".rank-method")) selectRanking(e.target);
  if (e.target.id === "category" || e.target.id === "activity") {
    if (e.target.id === "category") category = e.target.value;
    else activity = e.target.value;
    page = 0;
    document.querySelector("#catalog-rows").innerHTML = catalogRows();
  }
  if (e.target.id === "workspace-picker") {
    workspace = e.target.value;
    sessionStorage.setItem("roadstart.workspace", workspace);
    lastAnswer = null;
    recommendError = "";
    syncReport = null;
    await render();
    document.querySelector("#workspace-picker")?.focus({ preventScroll: true });
  }
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    submit = form.querySelector('button:not([type="button"])');
  if (submit.disabled) return;
  const values = Object.fromEntries(new FormData(form)),
    label = submit.textContent;
  submit.disabled = true;
  submit.textContent = t("busy");
  const session = browserSession(workspace);
  try {
    if (form.id === "recommend-form") {
      advisePending = true;
      submit.textContent = t("finding");
      form.elements.query.readOnly = true;
      if (form.elements.cwd) form.elements.cwd.disabled = true;
      recommendError = "";
      lastAnswer = null;
      lastQuery = values.query;
      document.querySelector(".results")?.remove();
      const result = await api("recommend", "POST", {
        ...session,
        query: values.query,
        cwd: values.cwd || "",
      });
      if (workspace === (values.cwd || "")) {
        lastAnswer = { ...result, query: values.query };
        lastQuery = values.query;
        if (result.task_id)
          sessionStorage.setItem(
            "roadstart.task:" + session.session_id,
            result.task_id,
          );
      }
      advisePending = false;
    } else if (form.id === "add-form") {
      const result = await api("catalog/cli", "POST", values);
      close();
      notice(result.warning || t("added"), !!result.warning);
    } else if (form.id === "review-form") {
      if (reviewing) return;
      reviewing = true;
      close();
      const trigger = document.querySelector('[data-action="review-notes"]');
      if (trigger) {
        trigger.disabled = true;
        trigger.textContent = t("reviewing");
      }
      try {
        const data = await api(
          "consolidate",
          "POST",
          values.tool_id ? values : {},
        );
        notice(t("reviewReady", number(data.summaries.length)));
        historyFilters.evaluations = { term: "", author: "", type: "allNotes" };
      } finally {
        reviewing = false;
        if (view() === "evaluations") await render();
      }
      return;
    } else if (form.id === "note-form") {
      if (values.scope === "task" && form.dataset.task)
        values.task_id = form.dataset.task;
      await api("evaluations", "POST", {
        ...values,
        ...session,
        author: "user",
      });
      close();
      historyFilters.evaluations = { term: "", author: "", type: "allNotes" };
      notice(t("feedbackSaved"));
    } else if (form.id === "edit-form") {
      await api("evaluations/" + key(form.dataset.id), "PATCH", values);
      close();
      notice(t("feedbackEdited"));
    } else if (form.id === "settings-form") {
      if (!values.api_key) delete values.api_key;
      await api("settings", "PATCH", values);
      notice(t("settingsSaved"));
    }
    if (form.id !== "recommend-form" || view() === "overview") await render();
  } catch (err) {
    if (form.id === "recommend-form" && workspace === (values.cwd || "")) {
      recommendError = err.message;
      advisePending = false;
      if (view() === "overview") await render();
      else notice(err.message, true);
    } else problem(err);
  } finally {
    if (form.id === "recommend-form") advisePending = false;
    submit.disabled = false;
    submit.textContent = label;
  }
});
window.addEventListener("hashchange", () => {
  close();
  render();
  window.scrollTo(0, 0);
});
render();
