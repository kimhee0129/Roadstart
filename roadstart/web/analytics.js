import { learning } from "./learning.js";
import { recommendationPath } from "./route.js";
import { language, number, t } from "./i18n.js";
import { api, date, empty, esc, icon, kindTag } from "./ui.js";

function label(ko, en) {
  return language === "ko" ? ko : en;
}

function overview(data) {
  const rate = data.adoption_rate;
  const percent =
    rate == null
      ? "—"
      : new Intl.NumberFormat(language, {
          style: "percent",
          maximumFractionDigits: 1,
        }).format(rate);
  const ratio = data.tracked_tasks
    ? `${number(data.adopted_tasks)} / ${number(data.tracked_tasks)}`
    : t("noTracked");
  const stats = [
    [t("recordedUses"), number(data.uses)],
    [t("trialUses"), number(data.trials)],
    [label("채택률 집계 대상", "Eligible tasks"), number(data.tracked_tasks)],
    [t("adoption"), percent],
  ];
  const ring =
    rate == null
      ? ""
      : `
    <svg class="adoption-ring" viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="17" stroke="var(--line)"/>
      <circle cx="20" cy="20" r="17" stroke="currentColor" pathLength="100"
        transform="rotate(-90 20 20)" stroke-dasharray="${rate * 100} 100"/>
    </svg>`;
  return `<section class="stats panel usage-stats" aria-label="${t("allTime")}">${stats
    .map(
      ([key, value], i) =>
        `<div class="stat"><div>${key}</div><strong>${value}</strong>${i === 3 ? ring : ""}</div>`,
    )
    .join("")}</section>
    <details class="count-rule">
      <summary>${icon("chevron-right")}${label("집계 기준", "How counts work")}</summary>
      <p>${t("countRule")} ${t("recommendedTotal", number(data.recommended_tasks))}</p>
      <p>${t("adoptionNote")} · ${ratio}</p>
    </details>`;
}

function expandable(items, count) {
  const initial = items.slice(0, count).join("");
  if (items.length <= count) return initial;
  const n = number(items.length - count);
  return `${initial}<details class="usage-more">
    <summary>${icon("chevron-right")}<span>${label(`${n}개 더 보기`, `Show ${n} more`)}</span>
      <span>${label("접기", "Show less")}</span></summary>
    ${items.slice(count).join("")}
  </details>`;
}

function comparisonRow(task, method) {
  const used =
    task.uses.map((use) => `${use.name} (${t(use.outcome)})`).join(", ") ||
    t("noUseRecord");
  return `<button class="row comparison-row" data-action="task" data-id="${esc(task.session_id)}" data-task="${esc(task.task_id)}" data-method="${method}">
    <span class="grow">
      <span class="title" title="${esc(task.query)}">${esc(task.query)}</span>
      <span class="meta ellipsis">${esc(task.project || "Codex")} · ${t("trackedUse")} · ${esc(used)}</span>
    </span>
    <span class="pick-pair"><span class="ellipsis" title="${esc(task.search)}">${esc(task.search)}</span>${icon("arrow-right")}<strong class="ellipsis" title="${esc(task.final)}">${esc(task.final)}</strong></span>
    ${icon("chevron-right")}
  </button>`;
}

function comparisonSummary(method, { changed, compared, examples }, selected) {
  const total = number(compared);
  const count = number(changed);
  return `<div data-rank-method="${method}" ${selected ? "" : "hidden"}>
    <div class="pick-summary">
      <span class="meta">${label("1위가 달라진 작업", "Tasks with different top picks")}</span>
      <div><strong>${count}</strong> / ${total}</div>
      <svg width="100%" height="6" aria-hidden="true">
        <rect width="100%" height="6" rx="3" fill="var(--line)"/>
        <rect width="${(100 * changed) / compared}%" height="6" rx="3" fill="currentColor"/>
      </svg>
      <p class="meta">${label("양쪽 1위가 모두 남은 작업만 집계합니다. 재추천하면 저장된 순위가 바뀔 수 있습니다.", "Only tasks with both first picks count. A new recommendation can change the saved ranking.")}</p>
    </div>
    <div class="pick-examples">
      ${
        examples.length
          ? `<div class="pick-key meta"><span>${label("도구 조합별 최근 사례", "Latest example per tool pair")}</span><span>${t(method)} → Hydrogen</span></div>
        ${examples.map((task) => comparisonRow(task, method)).join("")}`
          : empty(
              label(
                "모든 비교 대상에서 같은 도구가 1위였습니다.",
                "Both ranked the same tool first on every comparable task.",
              ),
            )
      }
    </div>
  </div>`;
}

function preferenceFlow(context) {
  if (!context?.supplied && !context?.saved) return "";
  const step = (key, count, filter) => {
    const content = `<span>${t(key)}</span><strong>${number(count)}</strong>`;
    return count
      ? `<a href="#sessions" data-action="history" data-id="${filter}">${content}</a>`
      : `<span class="empty-step">${content}</span>`;
  };
  return `<div class="preference-flow" aria-label="${t("preferenceFlow")}">
    ${context.saved ? `<a href="#evaluations" data-action="show-preferences">${t("savedPreferences")}<strong>${number(context.saved)}</strong>${icon("arrow-up-right")}</a>` : ""}
    ${step("suppliedCount", context.supplied, "prefsList")}
    ${icon("arrow-right")}${step("explainedCount", context.explained, "explained")}
    ${context.explained < context.supplied ? `<span class="meta">${t("preferenceHelp")}</span>` : ""}
  </div>`;
}

function compareRankings(data) {
  const methods = ["vector", "fusion", "keyword"].filter(
    (method) => data.comparisons?.[method]?.compared,
  );
  const title = label(
    "검색 1위와 Hydrogen 추천 1위",
    "Search and Hydrogen top picks",
  );
  if (!methods.length) {
    if (!data.recommended_tasks) return preferenceFlow(data.preference_context);
    return `<section class="panel block pick-comparison"><h2>${title}</h2><p class="sub">${label("검색과 Hydrogen의 1위가 모두 기록되면 여기서 비교할 수 있습니다.", "Comparisons appear once a task has both a search and a Hydrogen top pick.")}</p>${preferenceFlow(data.preference_context)}</section>`;
  }
  return `<section class="panel block pick-comparison">
    <div class="section-head"><h2>${title}</h2>
    <select id="compare-method" aria-label="${t("rankBy")}">${methods.map((method) => `<option value="${method}">${t(method)}</option>`).join("")}</select></div>
    <div aria-live="polite">${methods.map((method, i) => comparisonSummary(method, data.comparisons[method], i === 0)).join("")}</div>
    ${preferenceFlow(data.preference_context)}
  </section>`;
}

function categoryName(name) {
  return name === "Uncategorized" ? t("uncategorized") : esc(name);
}

function categoryChart(entries) {
  const scale = entries.reduce((max, c) => Math.max(max, c.uses), 1);
  const rows = entries.map(({ category, uses }, index) => {
    return `<button class="bar-row" data-usage-category="${index}" aria-pressed="false" aria-controls="tool-outcomes">
      <span>${categoryName(category)}</span><strong>${number(uses)}${icon("chevron-right")}</strong>
      <svg width="100%" height="4" aria-hidden="true">
        <rect width="100%" height="4" rx="2" fill="var(--line)"/>
        <rect width="${(uses / scale) * 100}%" height="4" rx="2" fill="currentColor"/>
      </svg></button>`;
  });
  return `<section class="panel block usage-categories">
    <div class="section-head"><h2>${t("byCategory")}</h2><small class="meta">${t("allTime")}</small></div>
    ${expandable(rows, 5) || empty(t("noUses"))}
    <p class="meta">${t("overlap")}</p>
  </section>`;
}

// Choose whole-number ticks, even when just one or two uses are logged.
function scaleFor(high) {
  const base = 10 ** Math.max(0, Math.floor(Math.log10(high / 4)));
  const step = [1, 2, 3, 4, 5, 10].find((n) => n * base * 4 >= high) * base;
  return Array.from({ length: Math.ceil(high / step) + 1 }, (_, i) => i * step);
}

function trend(days, high) {
  const ticks = scaleFor(high);
  const y = (value) => 100 - (value / ticks.at(-1)) * 100;
  // All day positions are centered in the fourteen equally sized hit areas.
  const points = days.map(({ uses }, i) => `${i + 0.5} ${y(uses)}`).join(" L");
  const dates = days
    .map(
      ({ label, uses }, i) => `
    <label class="day">
      <input type="radio" name="usage-day" aria-label="${label} · ${number(uses)}" ${i === 13 ? "checked" : ""}>
      <svg width="100%" height="100%" aria-hidden="true">
        <line x1="50%" x2="50%" y2="100%"/>
        <circle cx="50%" cy="${y(uses)}%" r="3"/>
      </svg>
      <span data-date="${label}">${number(uses)}</span>
    </label>`,
    )
    .join("");
  return `<div class="trend" role="group" aria-label="${t("daily")}">
    <div class="trend-axis" aria-hidden="true">${ticks.map((n) => `<span>${number(n)}</span>`).join("")}</div>
    <div class="trend-plot">
      <svg class="trend-line" viewBox="0 0 14 100" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="usage-light" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stop-color="currentColor" stop-opacity=".22"/>
            <stop offset="1" stop-color="currentColor" stop-opacity=".01"/>
          </linearGradient>
        </defs>
        ${ticks.map((n) => `<path d="M0 ${y(n)}H14" stroke="var(--line)" vector-effect="non-scaling-stroke"/>`).join("")}
        <path d="M${points}V100H.5Z" fill="url(#usage-light)"/>
        <path d="M${points}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      </svg>
      ${dates}
    </div>
    <div class="trend-dates" aria-hidden="true">${[0, 3, 7, 10, 13].map((i) => `<span>${days[i].label}</span>`).join("")}</div>
  </div>`;
}

function dailyChart(entries) {
  const counts = new Map(entries.map((e) => [e.date, e.uses]));
  const today = new Date();
  const stamp = new Intl.DateTimeFormat(language, {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
  const days = Array.from({ length: 14 }, (_, i) => {
    const day = new Date(today);
    day.setUTCDate(today.getUTCDate() - 13 + i);
    const key = day.toISOString().slice(0, 10);
    return { label: stamp.format(day), uses: counts.get(key) ?? 0 };
  });
  const high = Math.max(...days.map((day) => day.uses));
  return `<section class="panel block usage-daily">
    <div class="section-head"><h2>${t("daily")}</h2><small class="meta">${t("recentDays")}</small></div>
    ${high ? trend(days, high) : empty(t("noRecent"))}
  </section>`;
}

function moreLabel(count) {
  const n = number(count);
  return label(`${n}개 더 보기`, `Show ${n} more`);
}

function outcomes(tools, categories) {
  const columns = ["uses", "success", "partial", "failure", "unknown"];
  const rows = tools.filter((tool) => tool.uses);
  const additional = rows.length - 6;
  return `<section class="panel block usage-outcomes">
    <div class="section-head"><h2>${t("outcomes")}</h2>
    <select id="result-category" aria-label="${label("결과 카테고리", "Outcome category")}">
      <option value="">${t("allCategories")}</option>
      ${categories.map(({ category, uses, tool_ids }, index) => `<option value="${index}" data-tools="${esc(JSON.stringify(tool_ids || []))}">${categoryName(category)} · ${number(uses)}</option>`).join("")}
    </select></div>
    <div class="table-scroll"><table class="metrics"><thead><tr>
    <th scope="col">${t("tool")}</th>${columns.map((key) => `<th scope="col">${t(key)}</th>`).join("")}</tr></thead>
    <tbody id="tool-outcomes">${rows
      .map(
        (tool) => `<tr data-tool="${esc(tool.tool_id)}">
      <th scope="row">${tool.registered ? `<button class="outcome-tool" data-action="tool" data-id="${esc(tool.tool_id)}">${esc(tool.name || tool.tool_id)}${icon("arrow-up-right")}</button>` : esc(tool.name || tool.tool_id)} ${kindTag(tool.kind)}</th>
      ${columns.map((key) => `<td data-heading="${t(key)}" class="${tool[key] ? "" : "zero"}">${number(tool[key])}</td>`).join("")}
    </tr>`,
      )
      .join("")}</tbody></table></div>
    ${
      additional > 0
        ? `<button type="button" class="usage-expand" aria-controls="tool-outcomes" aria-expanded="false">
    ${icon("chevron-right")}<span>${moreLabel(additional)}</span>
    <span>${label("접기", "Show less")}</span></button>`
        : ""
    }
  </section>`;
}

function filterOutcomes(select) {
  const ids = select.selectedOptions[0].dataset.tools;
  const selected = ids ? new Set(JSON.parse(ids)) : null;
  let visible = 0;
  for (const row of document.querySelectorAll("#tool-outcomes tr")) {
    row.hidden = selected && !selected.has(row.dataset.tool);
    if (!row.hidden) visible++;
  }
  for (const bar of document.querySelectorAll("[data-usage-category]")) {
    bar.setAttribute(
      "aria-pressed",
      String(bar.dataset.usageCategory === select.value),
    );
  }
  const expand = document.querySelector(".usage-expand");
  if (expand) {
    expand.hidden = visible <= 6;
    expand.setAttribute("aria-expanded", "false");
    if (!expand.hidden)
      expand.querySelector("span").textContent = moreLabel(visible - 6);
  }
}

document.addEventListener("change", ({ target }) => {
  if (target.id === "result-category") filterOutcomes(target);
  if (target.id === "compare-method") {
    for (const panel of document.querySelectorAll("[data-rank-method]")) {
      panel.hidden = panel.dataset.rankMethod !== target.value;
    }
  }
});

document.addEventListener("click", (event) => {
  const category = event.target.closest("[data-usage-category]");
  if (category) {
    const select = document.querySelector("#result-category");
    select.value =
      select.value === category.dataset.usageCategory
        ? ""
        : category.dataset.usageCategory;
    filterOutcomes(select);
    select.focus({ preventScroll: true });
    select.closest(".usage-outcomes").scrollIntoView({ block: "nearest" });
    return;
  }
  const control = event.target.closest(".usage-expand");
  if (!control) return;
  const expanded = control.getAttribute("aria-expanded") === "true";
  control.setAttribute("aria-expanded", String(!expanded));
  if (expanded) control.scrollIntoView({ block: "nearest" });
});

function recent(recentUses, tools) {
  const names = new Map(tools.map((tool) => [tool.tool_id, tool.name]));
  const rows = recentUses.map((use) => {
    const status =
      use.recommended == null
        ? "noRanking"
        : use.recommended
          ? "adopted"
          : "usedAlternative";
    const subtitle = [
      t(status),
      use.project || use.session_id,
      date(use.updated),
    ].join(" · ");
    const label = [
      names.get(use.tool_id) || use.tool_id,
      use.trial && t("trialUses"),
    ]
      .filter(Boolean)
      .join(" · ");
    return `<details class="use-report">
      <summary class="row">
        ${icon("chevron-right")}<span class="grow"><span class="title">${esc(label)}</span>
        <span class="meta ellipsis">${esc(subtitle)}</span></span>
        <span class="type">${t(use.outcome)}</span>
      </summary>
      <div class="use-detail">
        <p class="meta">${esc(use.tool_id)} · ${t("taskId")} · ${esc(use.task_id)}</p>
        ${use.notes ? `<p class="detail-text">${esc(use.notes)}</p>` : ""}
        <button class="text-link" data-action="task" data-id="${esc(use.session_id)}" data-task="${esc(use.task_id)}">${t("openTask")} · ${esc(use.project || use.session_id)}</button>
      </div>
    </details>`;
  });
  return `<section class="panel block usage-history">
    <div class="section-head"><h2>${t("recentUses")}</h2><a href="#sessions" data-action="history" data-id="recorded">${t("allSessions")}</a></div>
    ${expandable(rows, 5)}
  </section>`;
}

export async function analytics() {
  const [data, panel] = await Promise.all([api("stats"), recommendationPath()]);
  return `${panel}
    <div class="usage-page" id="statistics" tabindex="-1">
      <div class="section-head"><h2>${label("전체 통계", "Overall analytics")}</h2></div>
      ${overview(data)}
      ${learning(data)}
      ${compareRankings(data)}
      ${
        data.uses
          ? `<div class="usage-grid">${dailyChart(data.daily)}${categoryChart(data.categories)}
          ${outcomes(data.tools, data.categories)}${recent(data.recent, data.tools)}</div>`
          : `<section class="panel block"><h2>${t("noUses")}</h2><p class="sub">${t("howToTrack")}</p><pre>roadstart use --help</pre></section>`
      }
    </div>`;
}
