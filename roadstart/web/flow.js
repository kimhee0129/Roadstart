import { language, t } from "./i18n.js";
import { api, esc, problem } from "./ui.js";

const copy = (ko, en) => language === "ko" ? ko : en;

// Keep the order of stages aligned with workflows.STAGES. One goal per task,
// including when the same tool is used for several different kinds of work.
export function workflows() {
  return {
    coding: [copy("코딩 흐름", "Coding"), "terminal", {
      read: copy("코드 파악", "Read code"),
      implement: copy("구현", "Implement"),
      debug: copy("디버깅", "Debug"),
      verify: copy("검증", "Verify"),
    }],
    planning: [copy("기획", "Planning"), "notebook-pen", {
      research: copy("조사", "Research"),
      design: copy("설계", "Plan"),
      document: copy("문서화", "Document"),
    }],
    design: [copy("디자인", "Design"), "blocks", {
      explore: copy("탐색", "Explore"),
      create: copy("제작", "Create"),
      refine: copy("다듬기", "Refine"),
    }],
    media: [copy("미디어", "Media"), "pulse", {
      prepare: copy("준비", "Prepare"),
      produce: copy("제작", "Produce"),
      edit: copy("편집", "Edit"),
    }],
    data: [copy("데이터 분석", "Data"), "chart-column", {
      collect: copy("수집", "Collect"),
      analyze: copy("분석", "Analyze"),
      report: copy("보고", "Report"),
    }],
    operations: [copy("환경·배포", "Operations"), "cog", {
      setup: copy("환경 설정", "Setup"),
      release: copy("배포", "Release"),
      maintain: copy("유지보수", "Maintain"),
    }],
    other: [copy("기타", "Other"), "compass", {
      other: copy("단계 미지정", "Unassigned"),
    }],
  };
}

function options(labels, active) {
  return Object.entries(labels).map(([value, label]) =>
    `<option value="${value}" ${value === active ? "selected" : ""}>${label}</option>`
  ).join("");
}

export function workflowEditor(record, session) {
  if (!record.task_id || !record.workflow) return "";
  const types = workflows();
  const { key, stage, origin } = record.workflow;
  const [name, , stages] = types[key];
  const source = {
    model: "Hydrogen",
    manual: copy("직접 지정", "Manual"),
    local: copy("요청에서 추정", "Estimated from request"),
    unknown: copy("단서 부족", "Insufficient context"),
  }[origin];
  const names = Object.fromEntries(Object.entries(types).map(([key, [label]]) => [key, label]));
  return `<details class="work-edit" data-session="${esc(session)}" data-task="${esc(record.task_id)}">
    <summary>${name} · ${stages[stage]} <small>${source}</small>
      <span>${copy("작업 분류 수정", "Edit workflow")}</span></summary>
    <div class="work-fields">
      <label>${copy("작업 유형", "Workflow")}<select name="workflow">${options(names, key)}</select></label>
      <label>${copy("단계", "Stage")}<select name="stage">${options(stages, stage)}</select></label>
    </div>
    <div class="actions">
      <button class="primary" data-edit-work="save">${t("save")}</button>
      ${origin === "manual" ? `<button data-edit-work="clear">${copy("자동 분류로 되돌리기", "Use automatic classification")}</button>` : ""}
    </div>
    <p class="work-error" role="alert"></p>
  </details>`;
}

export function bindWorkflowEditor(refresh) {
  document.addEventListener("change", ({ target }) => {
    if (target.matches(".work-edit [name=workflow]"))
      target.closest(".work-edit").querySelector("[name=stage]").innerHTML =
        options(workflows()[target.value][2]);
  });
  document.addEventListener("click", async ({ target }) => {
    const button = target.closest("[data-edit-work]");
    if (!button || button.disabled) return;
    const edit = button.closest(".work-edit");
    const { session, task } = edit.dataset;
    const clear = button.dataset.editWork === "clear";
    const controls = edit.querySelectorAll("button, select");
    controls.forEach((el) => el.disabled = true);
    try {
      await api("tasks/workflow", "PATCH", {
        session_id: session, task_id: task,
        key: clear ? "" : edit.querySelector("[name=workflow]").value,
        stage: clear ? "" : edit.querySelector("[name=stage]").value,
      });
      await refresh(session, task, edit);
    } catch (error) {
      if (edit.isConnected) edit.querySelector(".work-error").textContent = error.message;
      else problem(error);
    } finally {
      controls.forEach((el) => el.disabled = false);
    }
  });
}
