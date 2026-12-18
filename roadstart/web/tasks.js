import { number, t } from "./i18n.js";
import { date, empty, esc, icon, relativeDate, sessionRow } from "./ui.js";

const filters = {
  taskList: () => true,
  recorded: (task) => task.uses.length,
  alternatives: (task) => task.uses.some((use) => use.recommended === 0),
  proposed: (task) => task.suggested,
  trialUses: (task) => task.uses.some((use) => use.trial),
  discoveryList: (task) => task.discover,
  prefsList: (task) => task.preferences,
  explained: (task) => task.explained,
  suppliedTasks: (task) => task.supplied,
  citedTasks: (task) => task.cited,
  appliedTasks: (task) => task.applied,
  successfulTasks: (task) => task.successful,
};

export function taskFilter(current) {
  return `<select id="task-filter" aria-label="${t("taskFilter")}">${[
    ...Object.keys(filters),
    "bySession",
  ]
    .map(
      (key) =>
        `<option value="${key}" ${key === current ? "selected" : ""}>${t(key)}</option>`,
    )
    .join("")}</select>`;
}

export function outcomeSummary(uses) {
  if (!uses.length) return t("noLog");
  return ["success", "partial", "failure", "unknown"]
    .map((outcome) => {
      const count = uses.filter((u) => u.outcome === outcome).length;
      return count > 1
        ? t("outcomeCount", t(outcome), number(count))
        : count
          ? t(outcome)
          : "";
    })
    .filter(Boolean)
    .join(" · ");
}

export function taskRow(task) {
  const { session_id, task_id, query, picks, uses, updated } = task;
  const top = picks[0];
  const usedTop = top && top.id === uses[0]?.tool_id;
  const summary = outcomeSummary(uses);
  const names = uses.map((u) => u.name).join(", ");
  const extra =
    uses.length > 1 ? " " + t("moreTools", number(uses.length - 1)) : "";
  const title = query || task_id;
  return `<button type="button" class="row task-row" data-action="task" data-id="${esc(session_id)}" data-task="${esc(task_id)}" ${task_id ? "" : `data-query="${esc(query)}"`} title="${esc([title, names, summary].filter(Boolean).join("\n"))}">
    <span class="tool-icon">${icon("messages-square")}</span>
    <span class="grow">
      <span class="title">${esc(title)}</span>
      <span class="task-route">
        <span class="task-project ellipsis">${esc(task.project || "Codex")}</span>
        <span class="task-choice ellipsis">${top ? `${t(usedTop ? "usedFirst" : "requested")} <b>${esc(top.name)}</b>` : task.discover ? t("discoveryList") : t("noChoice")}</span>
        ${uses.length && !usedTop ? `${icon("arrow-right")}<span class="task-choice ellipsis">${t("actual")} <b>${esc(uses[0].name)}</b></span>` : ""}
        ${extra ? `<span>${extra}</span>` : ""}
      </span>
    </span>
    <span class="task-state">
      <time title="${date(updated)}" datetime="${esc(updated)}">${relativeDate(updated)}</time>
      <span class="${uses.length ? "value" : ""}">${summary}</span>
    </span>
  </button>`;
}

export function taskList(
  tasks,
  sessions,
  { term, filter },
  matches,
  noResults,
) {
  const matching = tasks.filter((r) =>
    matches(
      term,
      r.session_id,
      r.project,
      r.task_id,
      r.query,
      ...r.picks.flatMap((p) => [p.name, p.id]),
      ...r.uses.flatMap((u) => [u.name, u.tool_id]),
    ),
  );
  const grouped = filter === "bySession";
  const ids = new Set(matching.map((r) => r.session_id));
  const rows = grouped
    ? sessions.filter((s) => ids.has(s.id) || matches(term, s.id, s.project))
    : matching.filter(filters[filter]);
  if (!rows.length && (term || (filter !== "taskList" && !grouped)))
    return noResults();
  const count = grouped
    ? `${t("sessions")} · ${number(rows.length)}`
    : rows.length === 1
      ? t("oneTask")
      : t("taskCount", number(rows.length));
  return `<div class="meta task-count">${count}</div><section class="panel tablepanel">${rows.map(grouped ? sessionRow : taskRow).join("") || empty(t("noSessions"))}</section>`;
}
