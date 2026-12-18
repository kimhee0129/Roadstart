import { language, number, t } from "./i18n.js";
import { date, esc, icon } from "./ui.js";

const copy = (ko, en) => language === "ko" ? ko : en;
const taskLink = (item, text) =>
  `<button class="text-link" data-action="task" data-id="${esc(item.session_id)}" data-task="${esc(item.task_id)}">${text}${icon("arrow-up-right")}</button>`;
const previous = (note) => note.task_id
  ? taskLink(note, copy("이전 작업", "Earlier task"))
  : `<button class="text-link" data-action="session" data-id="${esc(note.session_id)}">${t("viewSession")}${icon("arrow-up-right")}</button>`;

export function highlightLesson(item) {
  if (!item || localStorage.getItem("roadstart.seenLesson") === item.updated) return "";
  const title = copy("지난번에 배운 방법을 다시 썼어요", "A lesson put to use again");
  return `<aside class="lesson-preview" aria-label="${title}">
    ${icon("spark")}<div><h3>${title}</h3><p><b>${esc(item.name)}</b> · ${esc(item.guidance)}</p>
    <div class="actions">${previous({session_id:item.original_session,task_id:item.original_task})}
    ${icon("arrow-right")}${taskLink(item,t(item.outcome))}</div></div>
    <button class="icon-button" data-dismiss-lesson="${esc(item.updated)}" aria-label="${t("close")}">${icon("x")}</button>
  </aside>`;
}
document.addEventListener("click", ({target}) => {
  const btn = target.closest("[data-dismiss-lesson]");
  if (!btn) return;
  localStorage.setItem("roadstart.seenLesson", btn.dataset.dismissLesson);
  btn.closest(".lesson-preview").remove();
});

function reviewText(status) {
  return {
    pending: copy("검토 대기", "Pending review"),
    evaluated: copy("새 지침 기록", "Guidance recorded"),
    linked: copy("기존 지침 연결", "Linked to a lesson"),
    skipped: copy("남길 지침 없음", "No new lesson"),
  }[status];
}

export function review(use) {
  const text = reviewText(use.review);
  if (!text) return "";
  return `<div class="review-label">${text}${use.linked_id ? " #" + number(use.linked_id) : ""}
    ${use.resolved_by ? " · "+copy("해결한 도구", "Resolved by")+" "+esc(use.resolved_by) : ""}
    ${use.review === "pending" ? `<p class="meta">${copy("Codex와 원인을 확인한 뒤 다음에 쓸 방법이 있다면 지침으로 남기세요.", "Have Codex check what happened and save any reusable lesson.")}</p>` : ""}
  </div>`;
}

export function evidenceTrail(record) {
  const uses = record.uses || [];
  const refs = new Map((record.sources || []).map((note) => [note.id, note]));
  const candidates = record.trace?.candidates || [];
  const sent = new Set([...candidates, ...uses].flatMap((item) => item.experience_ids || []));
  const cited = new Set([...record.ranking, ...uses].flatMap((item) => item.cited_ids || []));
  const applied = new Set(uses.flatMap((item) => item.applied_ids || []));
  const linked = uses.map((item) => item.linked_id).filter(Boolean);
  const ids = [...new Set([...applied,...cited,...linked,...sent])];
  if (!ids.length) return "";
  const info = ids.map((id) => {
    const note = refs.get(id);
    const use = uses.find((u) => u.applied_ids?.includes(id));
    const tool = candidates.find((c) => c.id === note?.tool_id);
    const labels = [
      sent.has(id) && t("suppliedTasks"),
      cited.has(id) && t("citedTasks"),
      linked.includes(id) && reviewText("linked"),
      use && t("appliedTasks"),
      use && t(use.outcome),
    ].filter(Boolean);
    return `<article>
      <div class="evidence-steps">${labels.map((s) => `<span>${s}</span>`).join(icon("arrow-right"))}</div>
      <strong>#${number(id)} · ${esc(tool?.name || note?.tool_id || copy("근거 없음","Source unavailable"))}</strong>
      ${note ? `<p>${esc(note.guidance || note.bug_note)}</p><div class="meta">${esc(note.context)} · ${date(note.updated)} · ${previous(note)}</div>` : ""}
    </article>`;
  });
  return `<details class="evidence-trail">
    <summary>${icon("chevron-right")}${copy("이 작업에 연결된 경험", "Evidence for this task")}
    <span>${t("suppliedTasks")} ${number(sent.size)} · ${t("citedTasks")} ${number(cited.size)} · ${t("appliedTasks")} ${number(applied.size)}</span></summary>
    <p class="meta">${copy("현재 저장된 지침을 표시합니다. 다시 추천한 경우 첫 사용 당시의 근거도 포함합니다.", "Showing current guidance, including evidence from first use if the task was ranked again.")}</p>
    ${info.join("")}</details>`;
}

export function learning(data) {
  const { reuse, reviews, latest_reuse: last, pending_reviews: pending } = data;
  if (!reuse || (!data.uses && !reuse.supplied)) return "";
  const counts = ["supplied","cited","applied","successful"].map((key) => {
    const label = `<strong>${number(reuse[key])}</strong>${t(key+"Tasks")}`;
    return reuse[key] ? `<a href="#sessions" data-action="history" data-id="${key}Tasks">${label}${icon("arrow-up-right")}</a>` : `<div>${label}</div>`;
  });
  const total = reviews.total;
  const segments = ["evaluated","linked","skipped","pending"];
  const colors = ["#64d6c6","#8ab6ff","#8892a3","#ffbf83"];
  let x = 0;
  return `<section class="learning-grid">
    <div class="panel block learned"><div class="section-head"><h2>${copy("경험을 다시 쓴 작업", "When a lesson carried over")}</h2>
      <span class="meta">${t("byTask")}</span></div>
    <div class="lesson-counts">${counts.join("")}</div>
    <p class="meta">${copy("근거 ID가 남은 작업만 셉니다. Codex는 추천에 인용되지 않은 지침도 쓸 수 있습니다.", "Counts require recorded evidence IDs. Codex can apply lessons Hydrogen did not cite.")}</p>
    ${last ? `<div class="last-lesson"><div class="actions">${previous(last.source)}${icon("arrow-right")}${taskLink(last,esc(last.name)+" · "+t(last.outcome))}</div>
      <p>${esc(last.source.guidance || last.source.bug_note)}</p></div>` : ""}
    </div>
    <div class="panel block review-queue"><div class="section-head"><h2>${copy("부분 성공과 실패", "Partial and failed uses")}</h2><span class="meta">${t("recordedUses")} · ${number(total)}</span></div>
    ${total ? `<svg width="100%" height="8" aria-hidden="true">${segments.map((s,i) => {
        const w = 100 * reviews[s] / total;
        x += w;
        return `<rect x="${x-w}%" width="${w}%" height="8" fill="${colors[i]}"/>`;
      }).join("")}</svg>
      <div class="review-key">${segments.map((s,i) =>
        `<span><svg width="7" height="7" aria-hidden="true"><circle cx="3.5" cy="3.5" r="3.5" fill="${colors[i]}"/></svg>${reviewText(s)} <b>${number(reviews[s])}</b></span>`).join("")}</div>
      ${pending.length ? `<details><summary>${icon("chevron-right")}${copy("검토할 기록 보기", "Review pending uses")} · ${number(pending.length)}</summary>
        ${pending.map((item) => `<div>${taskLink(item,esc(item.name)+" · "+t(item.outcome))}<p class="meta">${esc(item.project)} · ${esc(item.query || item.task_id)}</p></div>`).join("")}
      </details>` : ""}` : `<p class="meta">${copy("검토할 사용 기록이 없습니다.", "No uses to review yet.")}</p>`}
    </div></section>`;
}
