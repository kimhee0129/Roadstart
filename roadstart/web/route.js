import { language, number, t } from "./i18n.js";
import { api, close, date, esc, glyph, icon, problem } from "./ui.js";
import { workflows } from "./flow.js";
import { rating } from "./ratings.js";
import { exampleState } from "./route-example.js";
import { experiments, sameTask, trialBadge, trialSummary } from "./experiments.js";

const copy = (ko, en) => language === "ko" ? ko : en;
const modes = ["fusion", "keyword", "vector"];
const workTitle = (r) => r.query || r.task_id;
const toolSymbol = (id) => icon(glyph[id.split(":")[0]] || "blocks");
const routeTitle = () => copy("추천 경로", "Recommendation path");
let model;
let destination;
let revision = 0;

export function routeLink(record) {
  if (!record.task_id) return "";
  return `<a class="route-link inline" href="#analytics" data-route-session="${esc(record.session_id)}" data-route-task="${esc(record.task_id)}">
    ${icon("spark")}${copy("추천 경로 보기", "View recommendation path")}${icon("arrow-right")}</a>`;
}

function score(tool) {
  // The stored estimate is per request. Missing evidence must stay unscored.
  if (!(tool.evaluation_count >= 3) || !Number.isFinite(tool.confidence))
    return `<span class="fit-missing">${tool.evaluation_count < 3 ? t("unverified") : copy("추정치 없음","No estimate")}</span>`;
  const value = Math.max(0, Math.min(100,tool.confidence));
  const title = copy(`이번 요청의 예상 적합도 ${value}%`, `Estimated fit for this request: ${value}%`);
  const star = "M8 1 10.1 5.4 15 6.1 11.5 9.5 12.3 14.4 8 12 3.7 14.4 4.5 9.5 1 6.1 5.9 5.4Z";
  const paths = Array.from({length:5},(_,i) => `<path transform="translate(${i*17} 0)" d="${star}"/>`).join("");
  return `<span class="fit-estimate" title="${title}" aria-label="${title}">
    <svg viewBox="0 0 84 16" aria-hidden="true">
      <g fill="#444650">${paths}</g>
      <svg width="${value}%" height="16" overflow="hidden" fill="currentColor">${paths}</svg>
    </svg>
    <small>${number(value)}%</small></span>`;
}

function filters(state) {
  const types = workflows();
  const list = Object.keys(types).filter((key) => state.tasks.some((r) => r.workflow.key === key));
  const stages = types[state.type]?.[2];
  const keys = stages ? Object.keys(stages).filter((k) => state.tasks.some((r) =>
    r.workflow.key === state.type && r.workflow.stage === k)) : [];
  return `<div class="path-filters"><div class="path-types" role="group" aria-label="${copy("작업 유형","Workflow")}">
    ${["", ...list].map((key) => `<button data-path-type="${key}" aria-pressed="${state.type === key}">
      ${key ? icon(types[key][1]) + types[key][0] : t("all")}</button>`).join("")}</div>
    ${keys.length && state.type !== "other" ? `<select id="path-stage" aria-label="${copy("단계","Stage")}">
      <option value="">${copy("모든 단계","All stages")}</option>
      ${keys.map((k) => `<option value="${k}" ${state.stage === k ? "selected" : ""}>${stages[k]}</option>`).join("")}
    </select>` : ""}</div>`;
}

function choices(state) {
  return state.tasks.filter((r) => (!state.type || r.workflow.key === state.type)
    && (!state.stage || r.workflow.stage === state.stage));
}

function requestPicker(state) {
  const { current } = state;
  const tasks = choices(state);
  const [name,,stages] = workflows()[current.workflow.key];
  const meta = [current.project || "Codex", name, current.workflow.key !== "other" && stages[current.workflow.stage],current.updated && date(current.updated)].filter(Boolean);
  return `<div class="path-input">
    <div class="path-request-icon">${icon("messages-square")}</div>
    <div class="path-request">
      <div class="path-context"><strong>${copy("요청", "Request")}</strong>${esc(meta.join("  ·  "))}</div>
      <div class="path-query">${esc(workTitle(current))}</div>
    </div>
    ${state.demo ? "" : `<div class="path-actions">
      <label class="choose-request">${copy("요청 선택", "Choose request")}${icon("chevron-right")}
        <select id="path-request" aria-label="${copy("요청 선택", "Choose request")}">
          ${tasks.map((r,i) => `<option value="${i}" ${r === current ? "selected" : ""}>${esc([r.project, workTitle(r)].filter(Boolean).join(" · "))}</option>`).join("")}
        </select>
      </label>
      <button class="text-link" data-action="task" data-id="${esc(current.session_id)}" data-task="${esc(current.task_id)}" data-query="${esc(current.query)}" data-method="${state.method}">
        ${copy("세션 상세", "Session details")}${icon("arrow-up-right")}</button>
    </div>`}</div>`;
}

// Connect exact tool IDs only. A search hit is not proof that a tool was run.
function links(from, to, selected) {
  const lines = from.map((item,i) => {
    const j = to.findIndex((r) => r.id === item.id);
    if (j < 0) return "";
    const y = i*52 + 26, end = j*52 + 26;
    return `<g class="${item.id === selected ? "lit" : ""}">
      <path d="M0 ${y} C45 ${y} 55 ${end} 100 ${end}" vector-effect="non-scaling-stroke"/>
      <path d="M94 ${end-3} L100 ${end} 94 ${end+3}" vector-effect="non-scaling-stroke"/>
    </g>`;
  }).join("");
  const height = Math.max(1,from.length,to.length)*52;
  return `<div class="path-links" aria-hidden="true"><svg width="100%" height="${height}" viewBox="0 0 100 ${height}" preserveAspectRatio="none">${lines}</svg></div>`;
}

function pathRow(state, item, i, lane) {
  const use = lane === "actual";
  const ranked = lane === "rank";
  const trial = state.related.find((r) => r.tool_id === item.id);
  const title = item.name || item.id;
  const index = ranked ? i+1 : item[state.method+"_rank"];
  return `<button class="path-node" data-path-tool="${esc(item.id)}" aria-pressed="${item.id === state.tool}" title="${esc(title)}">
    ${use ? toolSymbol(item.id) : `<span class="path-index">${number(index)}</span>`}
    <span class="path-name ellipsis">${esc(title)}</span>
    ${ranked && item.trial ? trialBadge(trial || {status:"candidate"}) : ranked ? score(item) : ""}
    ${use ? `<span class="route-outcome" data-result="${item.outcome}">${t(item.outcome)}</span>` : ""}
    ${!use && !ranked && item.exact ? `<span class="match-hint">${t("exact")}</span>` : ""}
  </button>`;
}

function routeGraph(state) {
  const { record, method, tool, expanded } = state;
  const candidates = record.trace?.candidates || [];
  const field = method + "_rank";
  const sorted = candidates.filter((r) => r[field] != null).sort((a,b) => a[field] - b[field]);
  const ranked = record.ranking || [];
  const actual = record.uses.map((use) => ({...use,id:use.tool_id}));
  // A top recommendation may have been far down the search list. Keep that
  // result visible with its original rank even while the other rows collapse.
  function visible(items) {
    if (expanded) return items;
    const index = items.findIndex((r) => r.id === tool);
    return index < 5 ? items.slice(0,5) : [...items.slice(0,4),items[index]];
  }
  const search = visible(sorted);
  const uses = visible(actual);
  const heading = (index,title,detail) =>
    `<div class="path-heading"><span>0${index}</span><h3>${title}</h3>${detail}</div>`;
  const lane = (cls,caption,rows,empty) => `<div class="path-lane ${cls}">
    ${caption}
    ${rows.map((item,i) => pathRow(state,item,i,cls)).join("") || `<p class="path-empty">${empty}</p>`}
  </div>`;
  const picker = `<select id="path-method" aria-label="${t("rankBy")}">${modes.map((key) =>
    `<option value="${key}" ${key === method ? "selected" : ""}>${t(key)}</option>`).join("")}</select>`;
  const modelTitle = record.mode === "local" ? t("localSearch") :
    record.mode === "openrouter" ? copy("Hydrogen 추천","Hydrogen picks") : copy("추천","Picks");
  const more = actual.length > 5 || sorted.length > 5;
  return `<div class="path-graph">
    ${lane("search-lane",heading(1,copy("후보 검색","Search"),picker),search,
      !record.trace ? copy("검색 기록이 없습니다.","Search history unavailable.") : copy("이 검색 방식에 해당하는 후보가 없습니다.","No candidates for this method."))}
    ${links(search,ranked,tool)}
    ${lane("rank",heading(2, modelTitle, `<small>${copy("AI 적합도","AI fit")}</small>`),ranked,
      record.trace?.discover ? t("discovery") : t("noRanking"))}
    ${links(ranked,uses,tool)}
    ${lane("actual",heading(3,copy("Codex 실제 사용","Used by Codex"),`<small>${copy("결과","Outcome")}</small>`),uses,t("noUseRecord"))}
  </div>
  <div class="path-legend">
    <span>${copy("선은 같은 도구를 잇습니다. 별은 이 요청에 대한 Hydrogen의 추정치입니다.", "Lines connect the same tool. Stars show Hydrogen’s fit estimate for this request.")}</span>
    ${more ? `<button class="text-link" data-path-more aria-expanded="${expanded}">${expanded ? copy("접기","Collapse") : copy("전체 후보와 사용 도구","All candidates and uses")}${icon("chevron-right")}</button>` : ""}
  </div>`;
}

function section(label, body, theme) {
  return `<section class="explanation ${theme}"><h4>${label}</h4>${body}</section>`;
}

function explanation(state) {
  const { record, tool, current, evaluations } = state;
  const pick = record.ranking.find((r) => r.id === tool);
  const use = record.uses.find((r) => r.tool_id === tool);
  const hit = record.trace?.candidates?.find((r) => r.id === tool);
  const trial = state.related.find((r) => r.tool_id === tool);
  if (!pick && !use && !hit && !trial) return "";
  const name = pick?.name || use?.name || hit?.name || trial?.name || tool;
  const notes = evaluations.filter((n) => n.tool_id === tool && n.task_id && n.task_id === current.task_id);
  const evaluation = notes.find((n) => n.author === "agent");
  const feedback = notes.find((n) => n.author === "user");
  const applied = use?.applied_ids || [];
  const cited = pick?.cited_ids || [];
  const source = record.sources?.find((n) => applied.includes(n.id)) ||
    record.sources?.find((n) => cited.includes(n.id));
  const from = ["keyword","vector","fusion"].flatMap((method) => {
    const rank = hit?.[method + "_rank"];
    return rank ? [`${t(method)} ${t("ranking",number(rank))}`] : [];
  }).join(" · ");
  const final = pick ? t("ranking",number(record.ranking.indexOf(pick) + 1)) : "";
  const position = [from, final && (record.mode === "openrouter" ? "Hydrogen " : "") + final].filter(Boolean).join(" → ");
  const chosen = use && (use.recommended == null ? "noRanking" : use.recommended ? "adopted" : "usedAlternative");
  const empty = (s) => `<p class="meta">${s}</p>`;
  const reason = pick ? `<p>${esc(pick.reason)}</p>` : trial?.reason ?
    `<p>${copy("처음 실험 후보로 꼽힌 이유","Original trial rationale")} · ${esc(trial.reason)}</p>` :
    empty(hit ? copy("검색 후보에 있었지만 최종 추천에 들지 않았습니다.", "Retrieved but not in the saved recommendations.") : t("noRanking"));
  const sourceText = source && (source.guidance || source.bug_note);
  const sourceLabel = source && (applied.includes(source.id) ? t("appliedTasks") : t("citedTasks"));
  const sourceLink = !source ? "" : state.demo ? `<small>${sourceLabel}</small>` :
    `<button class="text-link source-link" data-action="${source.task_id ? "task" : "session"}" data-id="${esc(source.session_id)}" data-task="${esc(source.task_id)}">${sourceLabel} #${number(source.id)}${icon("arrow-up-right")}</button>`;
  const note = evaluation?.guidance || evaluation?.bug_note || evaluation?.feedback;
  const count = pick?.evaluation_count;
  const toolName = record.registered_ids?.includes(tool)
    ? `<button class="inspect-choice" data-action="tool" data-id="${esc(tool)}" title="${copy("도구별 평가와 사용 경험 보기","View tool ratings and experience")}">${esc(name)}${icon("arrow-up-right")}</button>`
    : `<b>${esc(name)}</b>`;
  return `<div class="path-verdict">
    <div class="verdict-title">
      ${toolSymbol(tool)}${toolName}<span class="meta">${position}</span>${trialBadge(trial)}
      ${use ? rating(current.session_id,current.task_id,tool,use.stars) : ""}
    </div>
    <div class="verdict-body">
      ${section(copy("추천 이유","Why this tool"),reason +
        (pick?.preference_effect ? `<p>${esc(pick.preference_effect)}</p>` : "") +
        (count != null ? `<small>${copy(`추천 당시 Codex 평가 ${number(count)}건`,`${number(count)} Codex evaluations at ranking time`)}${count < 3 ? copy(" · 3건부터 적합도 표시"," · Fit needs 3") : ""}</small>` : ""),"why")}
      ${section(copy("실제 결과","What happened"),use ?
        `<div class="actual-caption"><span class="route-outcome" data-result="${use.outcome}">${t(use.outcome)}</span>${t(chosen)}</div>
        ${use.notes ? `<p>${esc(use.notes)}</p>` : ""}
        ${use.resolved_by ? `<p>${copy("해결한 도구","Resolved by")} · ${esc(use.resolved_by)}</p>` : ""}`
        : empty(t("noUseRecord")),"observed")}
      ${section(note && evaluation?.guidance ? copy("다음에 쓸 방법","Next time") : copy("평가와 근거","Evaluation & evidence"),
        (note ? `<p>${esc(note)}</p>` : "") +
        (feedback ? `<p>${t("user")} · ${esc(feedback.original_feedback || feedback.feedback)}</p>` : "") +
        (sourceText ? `<p>${sourceLink} ${esc(sourceText)}</p>` : "") +
        (hit?.matched_notes ? `<small>${copy(`추천에 전달한 관련 경험 ${number(hit.matched_notes)}건`, `Related notes sent for ranking · ${number(hit.matched_notes)}`)}</small>` : "") +
        (!note && !sourceText && !feedback ? empty(copy("이 작업에 남긴 개별 평가가 없습니다.","No evaluation saved on this task.")) : ""),"lesson")}
    </div>
    ${record.trace?.discover ? `<div class="path-discovery">${icon("compass")}${t("discovery")} · ${copy("세션 상세에서 검색 조건을 확인하세요.","See the session for search criteria.")}</div>` : ""}
  </div>`;
}

function draw(state) {
  const trials = state.related;
  return `${state.demo ? "" : filters(state)}
    <section class="panel path-card">
      ${requestPicker(state)}
      ${routeGraph(state)}
      ${trials.length ? `<div class="request-trials">${icon("pulse")}<strong>${copy("이 요청의 실험","Experiment on this request")}</strong>
        ${trials.map((trial,i) => `<button class="text-link" data-path-trial="${i}">${esc(trial.name)}${trialBadge(trial)}${icon("chevron-right")}</button>`).join("")}</div>` : ""}
      <div id="path-explanation" aria-live="polite">${explanation(state)}</div>
    </section>`;
}

async function selectTask(state, task, tool = "") {
  const ticket = ++revision;
  const session = await api("sessions/" + encodeURIComponent(task.session_id));
  if (ticket !== revision) return false;
  const record = [...session.recommendations,...session.unranked_tasks].find((r) => sameTask(task,{...r, session_id:session.id}));
  if (!record) throw new Error(copy("작업 기록이 변경됐습니다. 새로고침해 주세요.", "Task data changed. Refresh the page."));
  const primary = record.ranking.find((r) => record.uses.some((u) => u.tool_id === r.id));
  state.current = task;
  state.record = record;
  state.related = state.trials.filter((r) => sameTask(r,task));
  state.evaluations = session.evaluations;
  state.expanded = false;
  state.tool = tool || primary?.id || record.ranking[0]?.id || record.uses[0]?.tool_id || record.trace?.candidates?.[0]?.id;
  return true;
}

export async function recommendationPath() {
  const [tasks,trials] = await Promise.all([api("tasks"),api("trials")]);
  const state = { tasks, trials, type:"", stage:"", method:model?.method || "fusion" };
  const last = destination || (!model?.demo && model?.current);
  const keep = last && tasks.find((r) => sameTask(r,last));
  if (keep && !destination && keep.workflow.key === model?.type) {
    state.type = model.type;
    if (keep.workflow.stage === model.stage) state.stage = model.stage;
  }
  destination = null;
  const first = keep || tasks.find((r) => r.task_id && r.uses.length && r.picks.length) || tasks[0];
  if (first && !await selectTask(state, first)) return "";
  model = state;
  return `<div class="routes">
    <div class="path-top">
      <h1>${routeTitle()}</h1>
      <div class="actions"><a class="text-link" href="#demo">${copy("예시로 살펴보기","Try the example")}</a>${trialSummary(trials)}
        <button class="inline" data-route-jump="statistics">${icon("chart-column")}${copy("전체 통계","Overall analytics")}</button>
        <button class="inline" data-action="retry" title="${copy("기록 새로고침","Refresh records")}" aria-label="${copy("기록 새로고침","Refresh records")}">${icon("refresh-cw")}</button>
      </div>
    </div>
    <div id="path-body">${first ? draw(state) :
      `<div class="panel block"><h2>${copy("첫 요청을 기다리고 있습니다","Waiting for your first request")}</h2>
      <p class="sub">${copy("추천을 받으면 검색 후보와 추천 이유가 여기에 표시됩니다. Codex가 사용 결과를 기록하면 옆에 함께 보입니다.", "Your first recommendation will show the search results and reasons here. Recorded outcomes appear alongside them.")}</p>
      <a class="route-link inline" href="#overview">${copy("개요에서 시작하기","Start in Overview")}${icon("arrow-right")}</a></div>`}</div>
    <section class="panel block" id="experiments" tabindex="-1">${experiments(trials)}</section>
  </div>`;
}

export function demoPath() {
  ++revision;
  model = exampleState();
  return `<div class="routes" data-route-example>
    <div class="path-top"><h1>${routeTitle()} · ${copy("예시", "Example")}</h1>
      <div class="actions"><a class="text-link" href="#guide">${copy("시작 안내","Getting started")}</a>
        <a class="route-link inline" href="#analytics">${copy("내 기록으로","My history")}${icon("arrow-right")}</a></div>
    </div>
    <p class="demo-note">${copy("도구를 누르면 선택한 이유와 결과가 보입니다. 이 예시의 실험과 별점은 내 기록에 남지 않고 비용도 들지 않습니다.",
      "Select a tool to see its rationale and outcome. This example uses no paid calls and saves no experiments or ratings.")}</p>
    <div id="path-body">${draw(model)}</div>
    <section class="panel block" id="experiments">${experiments(model.trials)}</section>
  </div>`;
}

function update(focus) {
  const panel = document.querySelector("#path-body");
  if (!panel) return;
  panel.innerHTML = draw(model);
  if (focus) panel.querySelector(focus)?.focus({preventScroll:true});
}

async function loadTask(task, focus, tool) {
  const state = model;
  if (await selectTask(state,task,tool) && state === model) update(focus);
}

function chooseTool(id) {
  model.tool = id;
  const lane = document.activeElement?.closest(".path-lane");
  const focused = lane && [...lane.parentElement.children].indexOf(lane);
  update();
  if (lane) {
    const buttons = document.querySelector(".path-graph").children[focused].querySelectorAll("button");
    [...buttons].find((b) => b.dataset.pathTool === id)?.focus({preventScroll:true});
  }
  const detail = document.querySelector("#path-explanation");
  if (detail.getBoundingClientRect().top > window.innerHeight - 80)
    detail.scrollIntoView({block:"nearest"});
}

document.addEventListener("roadstart-rating", ({detail}) => {
  if (model?.current && sameTask(detail,model.current)) {
    const use = model.record.uses.find((r) => r.tool_id === detail.tool_id);
    if (use) use.stars = detail.stars;
  }
});

document.addEventListener("change", ({target}) => {
  if (target.id === "path-method") {
    model.method = target.value;
    update("#path-method");
  }
  if (target.id === "path-stage") {
    model.stage = target.value;
    loadTask(choices(model)[0],"#path-stage").catch(problem);
  }
  if (target.id === "path-request")
    loadTask(choices(model)[Number(target.value)],"#path-request").catch(problem);
});

async function act(button) {
  const data = button.dataset;
  if (data.routeSession) {
    destination = {session_id:data.routeSession,task_id:data.routeTask};
    if (button.closest("dialog")) close();
  } else if (data.routeJump) {
    const target = document.getElementById(data.routeJump);
    target.focus({preventScroll:true});
    target.scrollIntoView({block:"start"});
  } else if (data.pathType != null) {
    model.type = data.pathType;
    model.stage = "";
    const list = choices(model);
    await loadTask(list.find((r) => r.uses.length && r.picks.length) || list[0], ".path-types [aria-pressed=true]");
  } else if (data.pathTool) chooseTool(data.pathTool);
  else if (data.pathTrial != null) {
    chooseTool(model.related[Number(data.pathTrial)].tool_id);
    document.querySelector("#path-explanation").scrollIntoView({block:"nearest"});
  } else if (data.pathMore != null) {
    model.expanded = !model.expanded;
    update("[data-path-more]");
  } else if (data.trialFilter) {
    const panel = document.querySelector("#experiments");
    panel.innerHTML = experiments(model.trials,data.trialFilter,Number(data.limit) || 5);
    panel.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
  } else if (data.trialRoute != null) {
    const trial = model.trials[Number(data.trialRoute)];
    const task = model.tasks.find((r) => sameTask(r,trial));
    if (!task) return;
    model.type = "";
    model.stage = "";
    if (model.demo) chooseTool(trial.tool_id);
    else await loadTask(task, "#path-request", trial.tool_id);
    document.querySelector("#path-body")?.scrollIntoView({block:"start"});
  }
}
document.addEventListener("click", ({target}) => {
  const button = target.closest(".routes button, [data-route-session]");
  if (button) act(button).catch(problem);
});
