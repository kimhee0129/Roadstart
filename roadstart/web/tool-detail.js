import { language, t, number } from "./i18n.js";
import { savedStars } from "./ratings.js";
import { api, date, empty, esc, icon, kindTag, modal } from "./ui.js";

const label = (ko, en) => (language === "ko" ? ko : en);

function disclosure(title, body) {
  return `<details><summary>${esc(title)}</summary><pre>${esc(body)}</pre></details>`;
}

function moreRecords(title, records, render) {
  if (!records.length) return "";
  return `<details><summary>${title} (${number(records.length)})</summary>
    ${records.map(render).join("")}</details>`;
}

function evaluation(note) {
  const content = note.guidance || note.feedback;
  return `<article class="tool-observation">
    <div class="meta">${esc(note.context)} · ${date(note.updated)}</div>
    <p>${esc(content)}</p>
    ${note.bug_note ? `<p class="tool-caveat"><strong>${t("bugNote")}</strong> · ${esc(note.bug_note)}</p>` : ""}
    ${note.guidance && note.feedback !== content ? disclosure(t("observation"), note.feedback) : ""}
    ${note.original_feedback ? disclosure(t("original"), note.original_feedback) : ""}
  </article>`;
}

function guidance(tool) {
  const { notes, summary_sources } = tool.history;
  const sources = new Set(summary_sources);
  const user = notes.filter((n) => n.author === "user");
  const preferences = user.filter((n) => n.scope === "preference");
  const feedback = user.filter((n) => n.scope === "task");
  const agent = notes.filter((n) => n.author === "agent");
  const latest = agent.find((n) => n.guidance || n.bug_note) || agent[0];
  const material = tool.summary
    ? `<h3>${t("knowledge")}</h3><p>${esc(tool.summary)}</p>
       ${moreRecords(
         label("요약에 쓰인 평가", "Source evaluations"),
         agent.filter((n) => sources.has(n.id)),
         evaluation,
       )}`
    : latest
      ? `<h3>${latest.guidance ? t("nextUse") : label("Codex 관찰", "Codex observation")}</h3>
         ${evaluation(latest)}${moreRecords(
           label("다른 평가", "Other evaluations"),
           agent.filter((n) => n !== latest),
           evaluation,
         )}`
      : "";
  return `${
    preferences.length
      ? `<section>
    <h3>${label("사용자 선호", "User preferences")}</h3>${evaluation(preferences[0])}
    ${moreRecords(label("다른 선호", "Other preferences"), preferences.slice(1), evaluation)}</section>`
      : ""
  }
    ${material ? `<section>${material}</section>` : ""}
    ${moreRecords(label("이번 작업에만 남긴 사용자 의견", "Task-specific feedback"), feedback, evaluation)}`;
}

function useRow(use) {
  const task = use.query
    ? `<button type="button" data-action="task" data-id="${esc(use.session_id)}" data-task="${esc(use.task_id)}">
         <span>${esc(use.query)}</span>${icon("arrow-up-right")}</button>`
    : `<strong>${esc(use.task_id)}</strong>`;
  return `<article class="tool-use">
    <div class="tagline"><strong>${t(use.outcome)}</strong>
    ${use.trial ? `<span class="type">${label("시험 사용", "Trial")}</span>` : ""}
    <span class="meta">${esc(use.project || "Codex")} · ${date(use.created)}</span></div>
    ${task}${use.notes ? `<p>${esc(use.notes)}</p>` : ""}
  </article>`;
}

function personalRatings(tool, ratings) {
  if (ratings === null)
    return `<p class="meta">${label("내 평가를 불러오지 못했습니다.", "Couldn't load your ratings.")}</p>`;
  const rows = ratings.filter((r) => r.tool_id === tool.id);
  if (!rows.length) return "";
  function entry({ session_id, task_id, stars, updated }) {
    const use = tool.history.recent.find((r) =>
      r.session_id === session_id && r.task_id === task_id);
    const title = use?.query || `${session_id} · ${task_id}`;
    return `<article class="tool-use">
      <div class="tagline">${savedStars(stars)}
        <time class="meta" datetime="${esc(updated)}">${date(updated)}</time>
      </div>
      <button type="button" data-action="task" data-id="${esc(session_id)}" data-task="${esc(task_id)}"
        aria-label="${label("평가한 작업 열기", "Open rated task")} · ${esc(title)}">
        <span>${esc(title)}</span>${icon("arrow-up-right")}</button>
    </article>`;
  }
  return `<section class="personal-ratings"><h3>${label("내 평가", "My ratings")}</h3>
    ${entry(rows[0])}
    ${moreRecords(label("이전 별점", "Previous ratings"), rows.slice(1), entry)}
  </section>`;
}

function evidence(tool, ratings) {
  if (!tool.history) return "";
  const { outcomes, recent } = tool.history;
  const statuses = ["success", "partial", "failure", "unknown"];
  return `<div class="tool-evidence">
    <div class="section-head"><h3>${t("verifiedUses", number(tool.uses))}</h3>
    <span class="meta">${t("evaluationSummary", number(tool.evaluation_count))} · ${t("allTime")}</span></div>
    ${tool.uses ? `<dl class="tool-results">${statuses.map((key) => `<div><dt>${t(key)}</dt><dd>${number(outcomes[key] || 0)}</dd></div>`).join("")}</dl>` : `<p class="meta">${t("howToTrack")}</p>`}
    ${personalRatings(tool, ratings)}
    ${guidance(tool)}
    ${
      recent.length
        ? `<section><h3>${t("recentUses")}</h3>${useRow(recent[0])}
      ${moreRecords(label("이전 사용 기록", "Previous uses"), recent.slice(1), useRow)}</section>`
        : ""
    }
    </div>`;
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
  const tool = await api(
    "catalog/" + encodeURIComponent(id) + "?include_history=true",
  );
  const [reports, ratings] = await Promise.all([
    api("upgrades?tool_id=" + encodeURIComponent(tool.managed_by || id)),
    tool.uses ? api("ratings").catch(() => null) : [],
  ]);
  const { functions = [], commands = [], ...metadata } = tool.native;
  const specs = [...functions, ...commands];
  const hasMetadata = Object.values(metadata).some((v) => v != null);
  const limit = 24;
  const facts = [
    ["source", tool.install_source || tool.source],
    ["managedBy", tool.managed_by],
    ["installed", tool.installed_version || "—"],
    ["latest", tool.latest_version || "—"],
    ["checkedAt", date(tool.version_checked_at)],
  ];
  const filter =
    specs.length > limit
      ? `<label class="field">${t("specSearch")}<input id="spec-search" type="search" placeholder="${t("specHint")}"></label>`
      : "";
  modal(
    tool.name,
    `<div class="tagline">${kindTag(tool.kind)}<span class="meta">${esc(tool.categories.join(" · ") || t("uncategorized"))}</span></div>
    <p class="detail-text">${esc(tool.description)}</p>
    <p class="meta">${esc(tool.id)} · ${date(tool.updated)}</p>
    ${evidence(tool, ratings)}
    <h3 class="spacer">${label("설치 정보", "Installation")}</h3>
    <dl class="tool-facts">${facts
      .filter(([, value]) => value)
      .map(([label, value]) => `<dt>${t(label)}</dt><dd>${esc(value)}</dd>`)
      .join("")}</dl>
    ${upgradeHistory(reports)}
    ${specs.length ? `<h3 class="spacer">${label("명령어와 함수", "Commands and functions")} (${number(specs.length)})</h3>` : ""}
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
