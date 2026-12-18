import { language, number, t } from "./i18n.js";
import { empty, esc, icon, kindTag } from "./ui.js";
import { outcomeSummary } from "./tasks.js";
import { evidenceTrail, review } from "./learning.js";
import { rating } from "./ratings.js";

const modes = ["fusion", "vector", "keyword"];
const copy = (ko, en) => (language === "ko" ? ko : en);
const minTasks = 3;

function movement(winner, mode) {
  if (!winner) return "";
  // The shortlist may omit the search winner. Keep the original position.
  const position = winner[mode + "_rank"];
  const name = `<strong>${esc(winner.name || winner.id)}</strong>`;
  const source = t(mode);
  if (position === 1) {
    return copy(
      `${name} · ${source}, Hydrogen 모두 1위`,
      `${name} ranked first in both ${source} and Hydrogen.`,
    );
  }
  const rank =
    position == null
      ? copy("순위 없음", "unranked")
      : t("ranking", number(position));
  return `${name} · ${source} ${rank} → Hydrogen ${t("ranking", 1)}`;
}

function compare(candidates, mode) {
  const top = (key) =>
    candidates
      .filter((item) => item[key] != null)
      .sort((a, b) => a[key] - b[key])
      .slice(0, 5);
  const key = mode + "_rank";
  const search = top(key);
  const final = top("final_rank");
  const count = Math.max(1, search.length, final.length);
  const list = (items, field, fallback) =>
    `<ol>${
      items
        .map(
          (item) =>
            `<li title="${esc(item.id)}"><b>${number(item[field])}</b><span class="flow-name">${esc(item.name || item.id)}</span></li>`,
        )
        .join("") || `<li class="meta">${t(fallback)}</li>`
    }</ol>`;
  const paths = search.map((item, i) => {
    const j = final.findIndex((candidate) => candidate.id === item.id);
    if (j < 0) return "";
    const start = i * 40 + 20,
      end = j * 40 + 20;
    return `<path class="${j === 0 ? "first-pick" : ""}" d="M0 ${start} C42 ${start} 58 ${end} 100 ${end}" vector-effect="non-scaling-stroke" />`;
  });
  return `<div class="rank-flow" data-method="${mode}" ${mode === "fusion" ? "" : "hidden"}>
    <div><h3>${t(mode)}</h3>${list(search, key, "noCandidate")}</div>
    <svg aria-hidden="true" viewBox="0 0 100 ${count * 40}" preserveAspectRatio="none" width="100%" height="${count * 40}">${paths.join("")}</svg>
    <div><h3>Hydrogen</h3>${list(final, "final_rank", "notRanked")}</div>
    <p class="rank-reading">${movement(
      final.find((c) => c.final_rank === 1),
      mode,
    )}</p>
  </div>`;
}

function auditTable(candidates) {
  const value = (rank) => (rank == null ? "—" : number(rank));
  return `<details class="candidate-details">
    <summary>${t("candidateDetails")} (${number(candidates.length)})</summary>
    <div class="table-scroll"><table class="metrics"><thead><tr>
    ${["tool", "keyword", "vector", "score", "notesConsidered", "fusion", "finalRank"].map((k) => `<th scope="col">${t(k)}</th>`).join("")}
    </tr></thead><tbody>${candidates
      .map((candidate) => {
        const signals = [
          candidate.exact && t("exact"),
          candidate.note_match && t("noteMatch"),
        ].filter(Boolean);
        return `<tr><th scope="row">${esc(candidate.id)}${signals.length ? `<div class="meta">${signals.join(" · ")}</div>` : ""}</th>
      <td>${value(candidate.keyword_rank)}</td>
      <td>${value(candidate.vector_rank)}</td>
      <td>${candidate.vector_score == null ? "—" : Number(candidate.vector_score).toFixed(3)}</td>
      <td>${value(candidate.matched_notes)}</td>
      <td>${value(candidate.fusion_rank)}</td>
      <td>${value(candidate.final_rank)}</td></tr>`;
      })
      .join("")}</tbody></table></div>
  </details>`;
}

function tracePanel(trace) {
  const candidates = trace?.candidates;
  if (!candidates?.length) return "";
  return `<section class="rank-panel">
    <div class="section-head"><h3>${t("rankingFlow")}</h3>
      <select aria-label="${t("rankBy")}" class="rank-method">${modes.map((mode) => `<option value="${mode}">${t(mode)}</option>`).join("")}</select>
    </div>
    ${modes.map((mode) => compare(candidates, mode)).join("")}
    <p class="meta">${t("rankExplanation")}</p>
    ${auditTable(candidates)}
  </section>`;
}

export function selectRanking(target) {
  for (const flow of target
    .closest(".rank-panel")
    .querySelectorAll(".rank-flow")) {
    flow.hidden = flow.dataset.method !== target.value;
  }
}

function confidence(tool) {
  const count = tool.evaluation_count;
  if (count == null) return "";
  if (count < minTasks) {
    return `<span class="confidence">${t("unverified")} · ${copy("평가한 작업", "Evaluated tasks")} ${number(count)}/${minTasks}</span>`;
  }
  const estimate =
    tool.confidence == null ? "—" : number(tool.confidence) + "%";
  return `<span class="confidence">${t("confidence")} <strong>${estimate}</strong> · ${t("evaluationSummary", number(count))}</span>`;
}

function preferences(tool) {
  if (!tool.preferences?.length) return "";
  return `<div class="preferences">
    <strong>${t("supplied")}</strong>
    ${tool.preferences.map((pref) => `<p><span class="meta">${esc(pref.context)} · </span>${esc(pref.feedback)}</p>`).join("")}
    ${
      tool.preference_effect
        ? `<p><strong>${t("effect")}</strong> · ${esc(tool.preference_effect)}</p>`
        : `<p class="meta">${copy("Hydrogen은 이 선호가 순위에 미친 영향을 설명하지 않았습니다.", "Hydrogen did not explain how this preference affected the ranking.")}</p>`
    }
  </div>`;
}

function reason(tool, index, interactive, use) {
  return `<div class="result">
    <div class="tagline">
      <small>${t("ranking", index + 1)}</small>
      ${interactive ? `<button class="result-tool" data-action="tool" data-id="${esc(tool.id)}">${esc(tool.name || tool.id)}${icon("arrow-up-right")}</button>` : `<strong>${esc(tool.name || tool.id)}</strong>`}
      ${kindTag(tool.id.split(":")[0])}
      ${tool.is_new && !use ? `<span class="type">${t("new")}</span>` : ""}
      ${confidence(tool)}
    </div>
    <p>${esc(tool.reason)}</p>
    ${preferences(tool)}
    ${tool.trial && !use ? `<div class="message"><strong>${t("trialCandidate")}</strong> · ${copy("동의하시면 Codex가 시험해 보고, 결과를 바탕으로 다시 쓸지 여쭙습니다.", "With your approval, Codex can try this tool, report the result and ask whether to use it again.")}</div>` : ""}
  </div>`;
}

function results(uses, legacyIds) {
  if (!uses?.length) {
    if (!legacyIds && !uses) return "";
    return `<p class="recorded"><strong>${t("trackedUse")}</strong> · ${legacyIds?.length ? esc(legacyIds.join(", ")) : t("noUseRecord")}</p>`;
  }
  const adoptionHint = copy(
    "채택 여부는 처음 사용한 시점 기준",
    "Adoption reflects the ranking at first use",
  );
  const header = `<header><strong>${t("trackedUse")}</strong><span class="meta">${adoptionHint}</span></header>`;
  const rows = uses
    .map((use) => {
      const adoption =
        use.recommended == null
          ? "noRanking"
          : use.recommended
            ? "adopted"
            : "usedAlternative";
      return `<div class="use-outcome">
        <div class="tagline">
          <strong>${esc(use.name || use.tool_id)}</strong>
          ${use.trial ? `<span class="type">${t("trialUses")}</span>` : ""}
          <span class="meta">${t(adoption)}</span>
          <b>${t(use.outcome)}</b>
        </div>
        ${use.notes ? `<p>${esc(use.notes)}</p>` : ""}
        ${review(use)}
        ${use.name && use.name !== use.tool_id ? `<code>${esc(use.tool_id)}</code>` : ""}
        ${rating(use.session_id, use.task_id, use.tool_id, use.stars)}
      </div>`;
    })
    .join("");
  if (uses.length <= 2)
    return `<section class="recorded use-outcomes">${header}${rows}</section>`;
  const first = uses
    .slice(0, 3)
    .map((use) => use.name || use.tool_id)
    .join(", ");
  const extra =
    uses.length > 3 ? " " + t("moreTools", number(uses.length - 3)) : "";
  const trials = uses.filter((use) => use.trial).length;
  return `<section class="recorded use-outcomes">
    <header><strong>${t("trackedUse")} · ${trials ? t("outcomeCount", t("trialUses"), number(trials)) + " · " : ""}${outcomeSummary(uses)}</strong></header>
    <p class="use-names">${esc(first)}${extra}</p>
    <details><summary>${t("resultDetails", number(uses.length))}</summary>
     <p class="meta">${adoptionHint}</p>
     ${rows}
    </details>
  </section>`;
}

function discovery(trace, ranking) {
  if (!trace?.discover) return "";
  const scores = ranking
    .filter(
      (tool) => tool.evaluation_count >= minTasks && tool.confidence != null,
    )
    .map((tool) => tool.confidence);
  let why = copy(
    "현재 후보로는 필요한 기능을 모두 충족하기 어렵습니다.",
    "The available tools may not cover all required capabilities.",
  );
  if (!ranking.length)
    why = copy(
      "적합한 후보가 없습니다.",
      "No matching tools were recommended.",
    );
  else if (scores.length && Math.max(...scores) < 60) {
    const best = number(Math.max(...scores)) + "%";
    why = copy(
      `가장 높은 추정치도 ${best}로 탐색 기준인 60%보다 낮습니다.`,
      `The highest available estimate is ${best}, below 60%.`,
    );
  }
  // Treat model output as data. Only plain search terms belong in a copyable command.
  const keywords = trace.discovery_query?.trim();
  const safe =
    keywords && /^[\p{L}\p{N}][\p{L}\p{M}\p{N} .,#_+/-]*$/u.test(keywords);
  const query = safe ? keywords : copy("공개 검색어", "public keywords");
  return `<aside class="message discover">
    <strong>${t("discovery")}</strong> · ${why}
    <code>roadstart discover '<span>${esc(query)}</span>'</code>
    ${copy("공개해도 되는 검색어인지 확인한 뒤 Codex에 탐색을 요청하세요. 설치 전에는 동의가 필요합니다.", "Review the terms for privacy, then ask Codex to search. Installation requires approval.")}
  </aside>`;
}

export function decision(record, interactive = false) {
  const { ranking, trace, task_id, used_tools, uses } = record;
  const summary = `${task_id ? `<p class="meta">${t("taskId")} · ${esc(task_id)}</p>` : ""}
    ${results(uses, used_tools)}${evidenceTrail(record)}`;
  if (!trace && !ranking.length && uses?.length) return summary;
  return `${summary}
    <div class="decision-layout"><div>
    ${
      ranking.length
        ? ranking
            .map((tool, i) =>
              reason(
                tool,
                i,
                interactive,
                uses?.find((use) => use.tool_id === tool.id),
              ),
            )
            .join("")
        : !trace?.discover
          ? empty(t("noRank"))
          : ""
    }
    ${trace && ranking.length ? `<p class="meta">${copy("서로 다른 작업에서 평가가 3건 이상 쌓이면 Hydrogen이 이번 요청의 해결 가능성을 추정합니다.", "Hydrogen estimates task fit only after evaluations on three distinct tasks.")}</p>` : ""}
    ${discovery(trace, ranking)}
    </div>${tracePanel(trace)}</div>`;
}
