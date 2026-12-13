import { number, t } from "./i18n.js";
import { empty, esc, icon, kindTag } from "./ui.js";

const modes = ["fusion", "vector", "keyword"];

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
            `<li title="${esc(item.id)}"><b>${number(item[field])}</b><span class="ellipsis">${esc(item.name)}</span></li>`,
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

function reason(tool, index, interactive) {
  const count = tool.evaluation_count;
  const confidence =
    tool.confidence == null || count < 3
      ? t("unverified")
      : number(tool.confidence) + "%";
  return `<div class="result">
    <div class="tagline">
      <small>${t("ranking", index + 1)}</small>
      ${interactive ? `<button class="result-tool" data-action="tool" data-id="${esc(tool.id)}">${esc(tool.name || tool.id)}${icon("arrow-up-right")}</button>` : `<strong>${esc(tool.name || tool.id)}</strong>`}
      ${kindTag(tool.id.split(":")[0])}
      ${tool.is_new ? `<span class="type">${t("new")}</span>` : ""}
      ${count != null ? `<span class="confidence">${t("confidence")} · ${confidence} · ${t("evaluationSummary", number(count))}</span>` : ""}
    </div>
    <p>${esc(tool.reason)}</p>
    ${
      tool.preferences?.length
        ? `<div class="preferences">
      ${tool.preferences.map((pref) => `<div class="meta">${t("supplied")} · ${esc(pref.context)} · ${esc(pref.feedback)}</div>`).join("")}
      ${tool.preference_effect ? `<p><strong>${t("effect")}</strong> · ${esc(tool.preference_effect)}</p>` : ""}
    </div>`
        : ""
    }
    ${tool.trial ? `<div class="message"><strong>${t("trialCandidate")}</strong> · ${t("trialConsent")}</div>` : ""}
  </div>`;
}

export function decision(record, interactive = false) {
  const { ranking, trace, task_id, used_tools } = record;
  return `${task_id ? `<p class="meta">${t("taskId")} · ${esc(task_id)}</p>` : ""}
    <div class="decision-layout"><div>
    ${ranking.length ? ranking.map((tool, i) => reason(tool, i, interactive)).join("") : empty(t("noRank"))}
    ${trace && ranking.length ? `<p class="meta">${t("confidenceContext")}</p>` : ""}
    ${
      trace?.discover
        ? `<div class="message"><strong>${t("discovery")}</strong> · <code>roadstart discover</code>
    ${trace.discovery_query ? `<p>${esc(trace.discovery_query)}</p>` : ""}
    <div>${t("discoveryHint")}</div></div>`
        : ""
    }
    ${used_tools ? `<p class="recorded"><strong>${t("trackedUse")}</strong> · ${used_tools.length ? esc(used_tools.join(", ")) : t("noUseRecord")}</p>` : ""}
    </div>${tracePanel(trace)}</div>`;
}
