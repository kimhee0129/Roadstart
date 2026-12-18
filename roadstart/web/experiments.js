import { language, t, number } from "./i18n.js";
import { date, esc, icon } from "./ui.js";

const copy = (ko, en) => language === "ko" ? ko : en;
export const sameTask = (a, b) => a.session_id === b.session_id &&
  a.task_id === b.task_id && (Boolean(a.task_id) || a.query === b.query);

export function trialLabel(item) {
  if (item.normal_use && !item.trial) return copy("일반 사용", "Regular use");
  return {
    candidate: copy("시험 후보", "Candidate"),
    offered: copy("답변 대기", "Offered"),
    approved: copy("승인됨", "Approved"),
    running: copy("실험 중", "In progress"),
    deferred: copy("보류", "Deferred"),
    declined: copy("거절", "Declined"),
    completed: copy("실험 완료", "Completed"),
  }[item.status];
}

export function trialBadge(item) {
  return item ? `<span class="trial-badge" data-status="${item.status}">${trialLabel(item)}</span>` : "";
}

function isRunning(item) {
  return item.status === "running" && !item.normal_use;
}

export function trialSummary(trials) {
  const running = trials.filter(isRunning);
  const text = running.length
    ? [running[0].name, copy("실험 중", "in progress"), running.length > 1 && "+" + number(running.length - 1)].filter(Boolean).join(" ")
    : copy("진행 중인 실험 없음", "No experiment in progress");
  return `<button class="inline jump-trials" data-route-jump="experiments">
    ${icon("pulse")}<span class="ellipsis">${esc(text)}</span>${icon("chevron-right")}</button>`;
}

function filters() {
  return {
    running: [copy("실험 중", "In progress"), isRunning],
    waiting: [copy("제안·승인", "Offered & approved"), (r) => ["offered","approved"].includes(r.status) && !r.normal_use],
    candidate: [copy("시험 후보", "Candidates"), (r) => r.status === "candidate" && !r.normal_use],
    completed: [copy("결과", "Results"), (r) => r.status === "completed"],
    closed: [copy("보류·거절", "Deferred & declined"), (r) => ["deferred","declined"].includes(r.status)],
    all: [copy("전체 이력", "All history"), () => true],
  };
}

function logEntry(item, i) {
  const description = item.outcome ? t(item.outcome) : "";
  const timeline = (item.events || []).map((event) =>
    `<li>${event.created ? date(event.created) + " · " : ""}${trialLabel(event)}${event.notes ? " · " + esc(event.notes) : ""}</li>`).join("");
  return `<article class="trial-entry">
    <div class="trial-subject">${trialBadge(item)}<b>${esc(item.name)}</b>
      ${description ? `<span class="route-outcome" data-result="${item.outcome}">${description}</span>` : ""}
      <small>${esc(item.project || "Codex")}${item.updated ? " · " + date(item.updated) : ""}</small>
    </div>
    <button class="route-switch" data-trial-route="${i}">${esc(item.query || item.task_id)}${icon("arrow-up-right")}</button>
    ${item.reason ? `<p>${esc(item.reason)}</p>` : ""}
    ${item.notes ? `<p>${esc(item.notes)}</p>` : ""}
    ${timeline ? `<details><summary>${copy("진행 이력", "History")}</summary><ol>${timeline}</ol></details>` : ""}
  </article>`;
}

export function experiments(trials, filter = "", limit = 5) {
  const tabs = filters();
  const active = filter || ["running","waiting","completed","candidate","all"]
    .find((key) => trials.some(tabs[key][1])) || "all";
  const results = trials.map((r,i) => ({item:r,i})).filter(({item}) => tabs[active][1](item));
  const none = copy("여기에 해당하는 실험 기록이 없습니다.", "There are no matching experiment records.");
  return `<div class="section-head">
    <h2>${copy("실험", "Experiments")}</h2>
    <span class="meta">${copy("후보를 골라도 동의하기 전에는 실험을 시작하지 않습니다.", "Codex needs your approval before trying a candidate.")}</span>
    </div>
    <div class="trial-tabs" role="group" aria-label="${copy("실험 상태", "Experiment status")}">
      ${Object.entries(tabs).map(([key,[label]]) =>
        `<button data-trial-filter="${key}" aria-pressed="${key === active}">${label}</button>`).join("")}
    </div>
    ${active === "candidate" ? `<p class="meta">${copy("Hydrogen이 새 도구로 꼽은 후보입니다. 사용자에게 제안했는지 확인되지 않았습니다.", "Hydrogen nominated these tools. An offer to the user has not been recorded.")}</p>` : ""}
    <div aria-live="polite">${results.slice(0,limit).map(({item,i}) => logEntry(item,i)).join("") || `<p class="meta spacer">${none}</p>`}</div>
    ${results.length > limit ? `<button data-trial-filter="${active}" data-limit="${limit+10}">${copy("더 보기", "Show more")}</button>` : ""}`;
}
