import { language, number, t } from "./i18n.js";
import { api, date, empty, esc, head, icon, kindTag } from "./ui.js";

function categoryChart(entries) {
  const scale = entries.reduce((max, c) => Math.max(max, c.uses), 1);
  return `<section class="panel block">
    <div class="section-head"><h2>${t("byCategory")}</h2><small class="meta">${t("allTime")}</small></div>
    <div class="category-chart">${
      entries
        .map(({ category, uses }) => {
          const label =
            category === "Uncategorized" ? t("uncategorized") : esc(category);
          return `<div class="bar-row"><span>${label}</span><progress max="${scale}" value="${uses}" aria-label="${label}"></progress><strong>${number(uses)}</strong></div>`;
        })
        .join("") || empty(t("noUses"))
    }</div>
    <p class="meta status-line">${t("overlap")}</p>
  </section>`;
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
    const d = new Date(today);
    d.setUTCDate(today.getUTCDate() - 13 + i);
    const key = d.toISOString().slice(0, 10);
    return { label: stamp.format(d), uses: counts.get(key) ?? 0 };
  });
  const high = Math.max(...days.map((d) => d.uses));
  const bars = high
    ? days
        .map(({ label, uses }) => {
          const height = (uses * 100) / high;
          return `<div class="day" role="img" aria-label="${label} · ${number(uses)}" title="${label} · ${number(uses)}">
      <small>${uses ? number(uses) : ""}</small>
      <svg width="100%" height="100" aria-hidden="true"><rect x="12%" y="${100 - height}%" width="76%" height="${height}%" rx="2" /></svg>
    </div>`;
        })
        .join("")
    : "";
  return `<section class="panel block">
    <div class="section-head"><h2>${t("daily")}</h2><small class="meta">${t("recentDays")}</small></div>
    ${high ? `<div class="days">${bars}</div><div class="axis meta"><span>${days[0].label}</span><span>${days[13].label}</span></div>` : empty(t("noRecent"))}
  </section>`;
}

function outcomes(tools) {
  const columns = ["uses", "success", "partial", "failure", "unknown"];
  return `<section class="panel block spacer">
    <div class="section-head"><h2>${t("outcomes")}</h2><small class="meta">${t("allTime")}</small></div>
    <div class="table-scroll"><table class="metrics"><thead><tr>
    <th scope="col">${t("tool")}</th>${columns.map((key) => `<th scope="col">${t(key)}</th>`).join("")}</tr></thead>
    <tbody>${tools
      .filter((tool) => tool.uses)
      .map(
        (tool) => `<tr>
      <th scope="row">${esc(tool.name || tool.tool_id)} ${kindTag(tool.kind)}</th>
      ${columns.map((key) => `<td>${number(tool[key])}</td>`).join("")}
    </tr>`,
      )
      .join("")}</tbody></table></div>
  </section>`;
}

function recent(recentUses, tools) {
  const names = new Map(tools.map((tool) => [tool.tool_id, tool.name]));
  return `<section class="panel block spacer">
    <div class="section-head"><h2>${t("recentUses")}</h2><a href="#sessions">${t("allSessions")}</a></div>
    ${recentUses
      .map((use) => {
        const status =
          use.recommended == null
            ? "noRanking"
            : use.recommended
              ? "adopted"
              : "usedAlternative";
        const subtitle = [
          t(status),
          date(use.updated),
          use.project || use.session_id,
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
          <div class="meta">${esc(use.tool_id)} · ${t("taskId")} · ${esc(use.task_id)}</div>
          ${use.notes ? `<p class="detail-text">${esc(use.notes)}</p>` : ""}
          <button class="text-link" data-action="session" data-id="${esc(use.session_id)}">${t("viewSession")} · ${esc(use.project || use.session_id)}</button>
        </details>`;
      })
      .join("")}
  </section>`;
}

export async function analytics() {
  const data = await api("stats");
  const rate =
    data.adoption_rate == null
      ? "—"
      : new Intl.NumberFormat(language, {
          style: "percent",
          maximumFractionDigits: 1,
        }).format(data.adoption_rate);
  const stats = [
    ["recordedUses", number(data.uses)],
    ["trialUses", number(data.trials)],
    ["trackedTasks", number(data.tracked_tasks)],
    ["adoption", rate],
  ];
  return (
    head(t("analytics"), t("analyticsIntro")) +
    `<section class="stats panel usage-stats">${stats.map(([key, value]) => `<div class="stat"><div>${t(key)}</div><strong>${value}</strong></div>`).join("")}</section>
    <p class="meta">${t("countRule")} ${t("recommendedTotal", number(data.recommended_tasks))}</p>
    <p class="meta">${t("adoptionNote")} · ${data.tracked_tasks ? number(data.adopted_tasks) + " / " + number(data.tracked_tasks) : t("noTracked")}</p>` +
    (data.uses
      ? `<div class="split spacer usage-charts">${categoryChart(data.categories)}${dailyChart(data.daily)}</div>${outcomes(data.tools)}${recent(data.recent, data.tools)}`
      : `<section class="panel block spacer"><h2>${t("noUses")}</h2><p class="sub">${t("howToTrack")}</p><pre>roadstart use --help</pre></section>`)
  );
}
