import { language } from "./i18n.js";
import { api, esc } from "./ui.js";

const copy = (ko, en) => language === "ko" ? ko : en;
const levels = [1, 2, 3, 4, 5];
const star = `<svg viewBox="0 0 24 24" aria-hidden="true" width="18" height="18">
  <path d="M12 2 15.1 8.45 22.2 9.4 17 14.35 18.3 21.4 12 18 5.7 21.4 7 14.35 1.8 9.4 8.9 8.45Z"
    stroke="currentColor" stroke-width="1.65" stroke-linejoin="round"/>
</svg>`;

export function savedStars(stars) {
  if (!levels.includes(stars)) return "";
  const label = copy(`5점 만점에 ${stars}점`, `${stars} out of 5 stars`);
  return `<span class="saved-stars" role="img" aria-label="${label}" title="${label}">
    <span>${star.repeat(stars)}</span>${star.repeat(5 - stars)}
  </span>`;
}

// A missing value always means unrated. No conversion from confidence or outcome.
export function rating(sessionId, taskId, toolId, stars) {
  if (!sessionId || !taskId || !toolId) return "";
  const current = levels.includes(stars) ? stars : null;
  const title = copy("내 평가", "My rating");
  const buttons = levels.map((n) => {
    const label = copy(`${n}점`, n === 1 ? "1 star" : `${n} stars`);
    return `<button type="button" role="radio" data-stars="${n}" title="${label}"
      class="${n <= current ? "lit" : ""}" aria-label="${label}"
      aria-checked="${n === current}" tabindex="${(current || 1) === n ? 0 : -1}">${star}</button>`;
  });
  return `<div class="user-rating" data-session="${esc(sessionId)}" data-task="${esc(taskId)}" data-tool="${esc(toolId)}">
    <span>${title}</span>
    <div class="rating-stars" role="radiogroup" aria-label="${title} · ${esc(toolId)}">
      ${buttons.join("")}
    </div>
    <button type="button" data-stars="0" ${current ? "" : "hidden"}>${copy("지우기","Clear")}</button>
    <span class="rating-feedback" role="status"></span>
  </div>`;
}

function sameUse({ dataset }, { session_id, task_id, tool_id }) {
  return dataset.session === session_id && dataset.task === task_id && dataset.tool === tool_id;
}

function update(widget, stars) {
  const choices = widget.querySelectorAll('[role="radio"]');
  for (const choice of choices) {
    const n = Number(choice.dataset.stars);
    choice.classList.toggle("lit", n <= stars);
    choice.setAttribute("aria-checked", String(n === stars));
    choice.tabIndex = n === (stars || 1) ? 0 : -1;
  }
  const clear = widget.querySelector('[data-stars="0"]');
  if (!stars && clear === document.activeElement) choices[0].focus({ preventScroll: true });
  clear.hidden = !stars;
}

// Serialize writes for a given use only. Two open views can edit the same row.
const pending = new Map();
function save(button) {
  const widget = button.closest(".user-rating");
  const { session, task, tool } = widget.dataset;
  const key = JSON.stringify([session, task, tool]);
  const body = {
    session_id: session,
    task_id: task,
    tool_id: tool,
    stars: Number(button.dataset.stars) || null,
  };
  const feedback = widget.querySelector(".rating-feedback");
  if (widget.closest("[data-route-example]")) {
    update(widget, body.stars);
    feedback.textContent = copy("예시 · 저장 안 함", "Example · Not saved");
    document.dispatchEvent(new CustomEvent("roadstart-rating", { detail: body }));
    return;
  }
  feedback.classList.remove("failed");
  feedback.textContent = copy("저장 중…", "Saving…");
  const operation = (pending.get(key) || Promise.resolve()).then(async () => {
    try {
      const detail = await api("ratings", "PUT", body);
      for (const view of document.querySelectorAll(".user-rating")) {
        if (!sameUse(view, detail)) continue;
        update(view, detail.stars);
        if (view !== widget) view.querySelector(".rating-feedback").textContent = "";
      }
      if (pending.get(key) === operation)
        feedback.textContent = detail.stars ? copy("저장됨", "Saved") : copy("지웠어요", "Cleared");
      document.dispatchEvent(new CustomEvent("roadstart-rating", { detail, bubbles: true }));
    } catch (error) {
      if (pending.get(key) !== operation) return;
      feedback.classList.add("failed");
      feedback.textContent = error.message;
    } finally {
      if (pending.get(key) === operation) pending.delete(key);
    }
  });
  pending.set(key, operation);
}

document.addEventListener("click", (event) => {
  const button = event.target.closest(".user-rating button[data-stars]");
  if (button) save(button);
});

document.addEventListener("keydown", (event) => {
  const choice = event.target.closest('.user-rating [role="radio"]');
  if (!choice) return;
  const n = Number(choice.dataset.stars);
  const next = {
    ArrowLeft: n === 1 ? 5 : n - 1,
    ArrowUp: n === 1 ? 5 : n - 1,
    ArrowRight: n === 5 ? 1 : n + 1,
    ArrowDown: n === 5 ? 1 : n + 1,
    Home: 1,
    End: 5,
  }[event.key];
  if (!next) return;
  event.preventDefault();
  const button = choice.parentElement.querySelector(`[data-stars="${next}"]`);
  button.focus();
  save(button);
});
