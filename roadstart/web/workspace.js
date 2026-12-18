import { t, number } from "./i18n.js";
import { date, esc, icon, names, glyph } from "./ui.js";
import { taskRow } from "./tasks.js";
import { highlightLesson } from "./learning.js";

function sparkline(values, name) {
  if (!values?.length) return "";
  const peak = Math.max(...values, 1);
  const points = values.map((v, i) => [
    2 + (i * 92) / (values.length - 1),
    31 - (25 * v) / peak,
  ]);
  const d = "M" + points.join(" L");
  const [x, y] = points.at(-1);
  return `<svg class="sparkline" viewBox="0 0 98 36" role="img" aria-label="${t("trend")} · ${values.join(", ")}">
 <defs><linearGradient id="fade-${name}" x2="0" y2="1"><stop stop-color="#dbe3f5" stop-opacity=".24"/><stop offset="1" stop-color="#dbe3f5" stop-opacity="0"/></linearGradient></defs>
 <path d="${d} V36 H2 Z" fill="url(#fade-${name})"/>
 <path d="${d}" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
 <circle cx="${x}" cy="${y}" r="2.35" fill="#efeff2"/></svg>`;
}

function snapshot(data) {
  const items = [
    ["recommendations", "spark", "sessions", "recommendations"],
    ["uses", "pulse", "analytics", "recordedUses"],
    ["sessions", "messages-square", "sessions", "sessions"],
    ["evaluations", "notebook-pen", "evaluations", "evaluations"],
  ];
  return `<section class="snapshot panel" aria-label="${t("workspaceStats")}">${items
    .map(([field, symbol, href, label]) => {
      const series = data.activity?.[field];
      const tip = series
        ? t("trend") +
          "\n" +
          data.activity.days.map((day, i) => day + " · " + series[i]).join("\n")
        : t("allTime");
      return `<a href="#${href}" class="metric" ${href === "sessions" ? `data-action="history" data-id="${field === "sessions" ? "bySession" : "taskList"}"` : ""} title="${esc(tip)}">
    <span>${icon(symbol)}${t(label)}</span>
    <strong>${data[field] == null ? "—" : number(data[field])}</strong>
    ${sparkline(series, field)}
   </a>`;
    })
    .join("")}</section>`;
}
function distribution(counts, usedCounts) {
  const kinds = ["skill", "plugin", "cli", "mcp"];
  const total = kinds.reduce((sum, k) => sum + (counts[k] || 0), 0);
  if (!total) return `<p class="empty">${t("getStarted")}</p>`;
  const used = kinds.reduce((sum, k) => sum + (usedCounts[k] || 0), 0);
  const shades = ["#f4f5f8", "#a8adb8", "#737a89", "#444a57"];
  let offset = 0;
  const arcs = kinds
    .map((k, i) => {
      const length = total ? ((counts[k] || 0) * 100) / total : 0;
      if (!length) return "";
      const gap = length === 100 ? 0 : Math.min(length * 0.15, 0.68);
      const arc = `<circle cx="80" cy="80" r="68" pathLength="100" stroke="${shades[i]}" stroke-dasharray="${length - gap} 100" stroke-dashoffset="${-offset}" />`;
      offset += length;
      return arc;
    })
    .join("");
  return `<div class="distribution">
   <a href="#catalog" class="ring" data-action="filter-kind" data-id="all">
    <svg viewBox="0 0 160 160" aria-hidden="true" fill="none" stroke-width="12"><g transform="rotate(-90 80 80)">
      ${arcs || '<circle cx="80" cy="80" r="68" stroke="#303239"/>'}
    </g></svg>
    <strong>${number(total)}</strong><span>${t("tools")}</span>
   </a>
   <div class="key-list">${kinds
     .map(
       (
         k,
         i,
       ) => `<button type="button" data-action="filter-kind" data-id="${k}">
     <svg width="10" height="10" aria-hidden="true"><rect width="10" height="10" rx="2.5" fill="${shades[i]}"/></svg>
     ${names[k]}<strong>${number(counts[k] || 0)}</strong>${icon("chevron-right")}</button>`,
     )
     .join("")}</div>
   <button type="button" class="coverage" data-action="filter-activity" data-id="recorded">
      <span>${t("useByKind")}</span><svg viewBox="0 0 100 4" preserveAspectRatio="none" height="4" aria-hidden="true"><rect width="100" height="4" fill="#32343c"/><rect width="${(100 * used) / total}" height="4" fill="#d8dae2"/></svg>
      <strong>${number(used)} / ${number(total)}</strong>${icon("chevron-right")}</button>
 </div>`;
}
function highlights(data) {
  const { suggestions, lessons } = data;
  if (!suggestions.length && !lessons.length) return "";
  const row = (item, isTrial) => {
    const label = isTrial
      ? item.project || "Codex"
      : t(item.scope === "preference" ? "preference" : "guidance");
    return `<article class="takeaway">
      <span class="tool-icon">${icon(glyph[item.id.split(":")[0]])}</span>
      <div><div class="takeaway-heading">
       <button class="text-link" data-action="tool" data-id="${esc(item.id)}">${esc(item.name)}${icon("arrow-up-right")}</button>
       <span class="meta">${esc(label)}</span></div>
       ${isTrial ? `<button class="from-task ellipsis" data-action="task" data-task="${esc(item.task_id)}" data-id="${esc(item.session_id)}" title="${esc(item.query)}">${esc(item.query)}</button>` : ""}
       <p title="${esc(item.reason || item.lesson)}">${esc(item.reason || item.lesson)}</p>
      </div>
   </article>`;
  };
  return `<div class="home-insights">
  ${
    suggestions.length
      ? `<section class="panel block"><div class="section-head"><h2>${t("toolsToTry")}</h2>
   <a href="#catalog" data-action="filter-activity" data-id="new">${t("newTools")}${icon("arrow-right")}</a></div>
   <p class="meta">${t("whyTry")}</p>
   ${suggestions.map((item) => row(item, true)).join("")}</section>`
      : ""
  }
  ${
    lessons.length
      ? `<section class="panel block"><div class="section-head"><h2>${t("lessons")}</h2>
    <a href="#evaluations">${t("evaluations")}${icon("arrow-right")}</a></div>
    ${lessons.map((item) => row(item, false)).join("")}</section>`
      : ""
  }
 </div>`;
}
export function dashboard(data, sync) {
  return `<div class="overview-heading"><h2>${t("workspace")}</h2>
   <div class="actions"><span class="meta">${t("lastSync")} · ${date(data.last_sync)}</span>${sync}</div></div>
   ${snapshot(data)}
   ${highlightLesson(data.applied_lesson)}
   <div class="split home-grid"><section class="panel block recent">
     <div class="section-head"><h2>${t("recent")}</h2><a href="#sessions" data-action="history" data-id="taskList">${t("allSessions")}${icon("arrow-right")}</a></div>
     ${data.recent_tasks.length ? data.recent_tasks.map(taskRow).join("") : `<div class="empty">${t("noHistory")}<p class="spacer"><button data-action="example">${t("localExample")}</button></p></div>`}
     ${!data.uses && data.recent_tasks.length ? `<p class="meta spacer">${t("logHint")}</p>` : ""}
   </section>
   <section class="panel block breakdown">
     <div class="section-head"><h2>${t("toolCatalog")}</h2><a href="#catalog" data-action="filter-kind" data-id="all">${t("allTools")}${icon("arrow-right")}</a></div>
     ${distribution(data.counts, data.used_counts)}
   </section></div>${highlights(data)}`;
}
