import { showTool } from "./tool-detail.js";
import {
  api,
  button,
  close,
  date,
  empty,
  esc,
  glyph,
  head,
  icon,
  kindTag,
  modal,
  names,
  notice,
  problem,
  ranking,
  row,
  sessionRow,
} from "./ui.js";

const pages = {
  overview: ["개요", "layout-dashboard"],
  catalog: ["카탈로그", "library-big"],
  sessions: ["세션", "messages-square"],
  evaluations: ["사용 경험", "notebook-pen"],
  settings: ["설정", "settings-2"],
};
const content = document.querySelector("#content");
document.querySelector(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  document.querySelector("#main").focus();
});
const view = () =>
  Object.hasOwn(pages, location.hash.slice(1))
    ? location.hash.slice(1)
    : "overview";
const nav = document.querySelector("#nav");
nav.innerHTML = Object.entries(pages)
  .map(
    ([key, [label, symbol]]) =>
      `<a href="#${key}" data-page="${key}">${icon(symbol)}${label}</a>`,
  )
  .join("");
document.querySelector("#close-dialog").innerHTML = icon("x");
document.querySelector("#close-dialog").onclick = close;
let catalog = [],
  notes = [],
  tab = "all",
  needle = "",
  page = 0,
  ticket = 0,
  syncPending = false,
  lastAnswer = null,
  recommendError = "",
  lastQuery = "",
  advisePending = false,
  syncReport = null;
const key = encodeURIComponent;
let workspace = sessionStorage.getItem("roadstart.workspace") || "";
function browserSession(cwd) {
  const slot = cwd ? "roadstart.session:" + cwd : "roadstart.session";
  let id = sessionStorage.getItem(slot);
  if (!id) {
    id = "web-" + crypto.randomUUID();
    sessionStorage.setItem(slot, id);
  }
  return {
    session_id: id,
    project: cwd ? cwd.split(/[\\/]/).pop() : "대시보드",
  };
}
function workspacePicker(roots) {
  if (!roots.includes(workspace)) workspace = "";
  if (!roots.length) return "";
  const options = roots
    .map((root) => {
      const name = root.split(/[\\/]/).pop();
      const sameName =
        roots.filter((path) => path.split(/[\\/]/).pop() === name).length > 1;
      return `<option value="${esc(root)}" title="${esc(root)}" ${root === workspace ? "selected" : ""}>${esc(sameName ? root : name)}</option>`;
    })
    .join("");
  return `<select id="workspace-picker" name="cwd" aria-label="추천할 프로젝트" ${advisePending ? "disabled" : ""}><option value="">공통 도구</option>${options}</select>`;
}
function syncButton() {
  return syncPending
    ? "<button disabled>갱신 중…</button>"
    : button("sync", "Codex 갱신", "refresh-cw");
}
function syncStatus() {
  if (!syncReport) return "";
  return `<details class="message"><summary>갱신 결과 · 안내 ${syncReport.length}건</summary>${syncReport.map((x) => `<div>${esc(x)}</div>`).join("")}</details>`;
}
function responseBox() {
  if (recommendError) return `<div class="results message error" role="alert">${esc(recommendError)}</div>`;
  if (!lastAnswer) return "";
  return `<section class="results panel block"><div class="section-head"><h2>추천 결과</h2><span class="type">${lastAnswer.mode === "empty" ? "후보 없음" : "Hydrogen"}</span></div>
  <p class="meta">${esc(lastQuery)}</p>${lastAnswer.warning ? `<p class="message">${esc(lastAnswer.warning)}</p>` : ""}${ranking(lastAnswer.ranking)}</section>`;
}
async function overview() {
  const data = await api("overview");
  const total = Object.values(data.counts).reduce((a, b) => a + b, 0);
  const stats = [
    ["등록 도구", total],
    ["세션", data.sessions],
    ["추천 작업", data.recommendations],
    ["사용 경험", data.evaluations],
  ];
  return (
    head("워크스페이스", "Windows Codex · 로컬 도구 카탈로그", syncButton()) +
    syncStatus() +
    `
  <section class="panel query-panel"><h2>${icon("compass")}도구 추천</h2><form id="recommend-form">
  ${workspacePicker(data.workspaces)}
  <input name="query" aria-label="작업 목적" placeholder="작업 목적 (영어 권장, 한국어도 가능)" maxlength="4000" required value="${esc(lastQuery)}">
  <button class="inline primary" ${advisePending ? "disabled" : ""}>${advisePending ? "찾는 중…" : "추천받기"}${icon("arrow-up-right")}</button></form>
  <p class="meta">${data.key_set ? `Hydrogen · <a href="#settings">API 비용</a>` : '<a href="#settings">추천에 필요한 OpenRouter API 키 연결</a>'}</p></section>
  ${responseBox()}<section class="stats panel" aria-label="워크스페이스 통계">${stats.map(([n, v]) => `<div class="stat"><div>${n}</div><strong>${v.toLocaleString()}</strong></div>`).join("")}</section>
  <div class="split"><section class="panel block"><div class="section-head"><h2>최근 세션</h2><a href="#sessions">모두 보기</a></div>
  ${data.recent_sessions.length ? data.recent_sessions.map(sessionRow).join("") : empty("첫 추천을 받으면 이곳에 작업과 평가가 모여요.")}</section>
  <section class="panel block"><div class="section-head"><h2>도구 카탈로그</h2><a href="#catalog">전체 보기</a></div>
  ${Object.entries(names)
    .map(([k, v]) =>
      row(
        "filter-kind",
        k,
        v,
        {
          cli: "직접 등록한 명령어",
          mcp: "서버와 함수",
          skill: "작업별 지침",
          plugin: "설치된 확장",
        }[k],
        glyph[k],
        `<span class="value">${data.counts[k] || 0}</span>`,
      ),
    )
    .join("")}
  <p class="meta status-line">최근 갱신 · ${date(data.last_sync)}</p></section></div>`
  );
}
function catalogRows() {
  const filter = needle.trim().toLocaleLowerCase();
  const rows = catalog.filter(
    (t) =>
      (tab === "all" || t.kind === tab) &&
      (!filter ||
        (t.name + " " + t.description + " " + t.id + " " + (t.workspace || ""))
          .toLocaleLowerCase()
          .includes(filter)),
  );
  const size = 24,
    max = Math.max(1, Math.ceil(rows.length / size));
  page = Math.min(page, max - 1);
  return `<p class="meta">${rows.length.toLocaleString()}개 도구</p><div class="tablepanel panel">${
    rows
      .slice(page * size, (page + 1) * size)
      .map((t) =>
        row(
          "tool",
          t.id,
          t.name,
          t.workspace ? t.workspace + " · " + t.description : t.description,
          glyph[t.kind],
          kindTag(t.kind),
        ),
      )
      .join("") ||
    empty("표시할 도구가 없어요. 검색 조건을 바꾸거나 도구를 등록해 주세요.")
  }</div>
  ${max > 1 ? `<div class="pager"><button data-action="prev" ${page === 0 ? "disabled" : ""}>이전</button><span class="meta">${page + 1} / ${max}</span><button data-action="next" ${page + 1 >= max ? "disabled" : ""}>다음</button></div>` : ""}`;
}
function filterButtons() {
  return [["all", "전체"], ...Object.entries(names)]
    .map(
      ([k, v]) =>
        `<button data-action="tab" data-id="${k}" aria-pressed="${tab === k}">${v}</button>`,
    )
    .join("");
}
async function catalogPage() {
  catalog = await api("catalog");
  return (
    head(
      "도구 카탈로그",
      "Codex가 작업에 사용할 수 있는 도구를 관리하세요.",
      syncButton() + button("add", "CLI 등록", "plus", true),
    ) +
    syncStatus() +
    `
  <div class="toolbar"><div class="seg" id="filters">${filterButtons()}</div><input class="search" id="search" type="search" aria-label="도구 검색" placeholder="도구 이름 또는 설명 검색" value="${esc(needle)}"></div><div id="catalog-rows">${catalogRows()}</div>`
  );
}
async function sessionsPage() {
  const list = await api("sessions");
  return (
    head("세션", "채팅별로 작업과 최종 추천 결과를 확인하세요.") +
    `<section class="panel tablepanel">${list.map(sessionRow).join("") || empty("아직 기록된 세션이 없어요.")}</section>`
  );
}
function noteCard(n, controls = true) {
  const kind = n.guidance ? "선택 기준" : n.scope === "preference" ? "지속 선호" : "작업 기록";
  const edit = controls && n.can_evaluate ? `<button data-action="edit-note" data-id="${n.id}">수정</button>` : "";
  return `<article class="note"><div class="tagline"><strong>${esc(n.tool_name)}</strong><span class="type">${n.author === "user" ? "사용자" : "Codex"} · ${kind}</span></div>
  <p class="meta">${esc(n.context)} · ${esc(n.project)} · ${date(n.updated)}</p><p>${esc(n.guidance || n.feedback)}</p>
  ${n.guidance ? `<details><summary>관찰 원문</summary><p>${esc(n.feedback)}</p></details>` : ""}
  ${n.original_feedback ? `<details><summary>사용자 원문</summary><p>${esc(n.original_feedback)}</p></details>` : ""}
  ${controls ? `<div class="actions">${edit}<button data-action="del-note" data-id="${n.id}">삭제</button></div>` : ""}</article>`;
}
async function evaluations() {
  notes = await api("evaluations");
  const activeLesson = (n) => n.can_evaluate && (n.guidance || n.scope === "preference");
  const lessons = notes.filter(activeLesson);
  const records = notes.filter((n) => !activeLesson(n));
  return (
    head(
      "사용 경험",
      "다음 도구 선택에 반영하는 근거와 사용자 선호를 확인하세요.",
      button("new-note", "의견 기록", "plus", true),
    ) +
    `<section class="panel block">${lessons.map((n) => noteCard(n)).join("") || empty("아직 기록된 선택 기준이나 지속 선호가 없어요.")}</section>
    ${records.length ? `<details class="panel block spacer"><summary>이전 작업 기록 · ${records.length}건</summary>${records.map((n) => noteCard(n)).join("")}</details>` : ""}`
  );
}
async function settingsPage() {
  const [settings, overview, keySpend] = await Promise.all([
    api("settings"),
    api("overview"),
    api("billing/key").catch(() => null),
  ]);
  const usage = overview.usage;
  return (
    head("설정", "OpenRouter 연결과 추천에 사용할 모델을 관리하세요.") +
    `<section class="panel settings"><form id="settings-form">
  <div class="section-head"><h2>OpenRouter</h2><span class="type">${settings.key_set ? "키 설정됨" : "키 미설정"}</span></div>
  <label class="field">API 키<input type="password" autocomplete="new-password" name="api_key" ${settings.key_env ? "disabled" : ""} placeholder="${settings.key_env ? "환경 변수에서 불러옴" : settings.key_set ? "새 키를 입력하면 교체" : "OpenRouter API 키"}">
  <small class="meta">${settings.key_env ? "실행 환경에서 키를 관리하고 있어요." : "키는 Windows 자격 증명 관리자에 보관해요."}</small></label>
  <label class="field">추천·요약 모델<input readonly value="${esc(settings.chat_model)}"></label>
  <label class="field">검색용 임베딩 모델 (선택)<input name="embed_model" maxlength="300" placeholder="비워 두면 Hydrogen만 호출" value="${esc(settings.embed_model)}"></label>
  <div class="actions"><button class="primary">설정 저장</button>${settings.key_set && !settings.key_env ? button("clear-key", "저장된 키 삭제") : ""}</div></form></section>
  <section class="settings panel block spacer"><h2>API 사용량</h2><p class="detail-text">호출 ${usage.calls}회 · ${usage.tokens.toLocaleString()} 토큰</p>
  <p>Roadstart ${usage.unknown && !usage.priced ? "확인된 금액 없음" : `${usage.unknown ? "확인된 금액" : "누적 비용"} $${esc(usage.verified_usd)}`}${usage.unknown ? ` · 금액 미확인 ${usage.unknown}건` : ""}</p>
  ${usage.models.map((m) => `<p class="meta">${esc(m.model)} · ${m.unknown === m.calls ? "확인된 금액 없음" : "확인 $" + esc(m.verified)} · 미확인 ${m.unknown}건</p>`).join("")}
  ${settings.key_set ? (keySpend ? `<h3 class="spacer">이 API 키 전체 사용액</h3><p>$${esc(keySpend.total_usd)} · OpenRouter 크레딧 $${esc(keySpend.credit_usd)} + BYOK 추정액 $${esc(keySpend.byok_usd)}</p>` : '<p class="meta">키 전체 사용액을 조회할 수 없어요.</p>') : ""}</section>`
  );
}
const screens = {
  overview,
  catalog: catalogPage,
  sessions: sessionsPage,
  evaluations,
  settings: settingsPage,
};
async function render() {
  const current = view(),
    seq = ++ticket;
  for (const entry of nav.children) {
    if (entry.dataset.page === current)
      entry.setAttribute("aria-current", "page");
    else entry.removeAttribute("aria-current");
  }
  content.setAttribute("aria-busy", "true");
  try {
    const html = await screens[current]();
    if (seq === ticket) {
      content.innerHTML = html;
      document.title = pages[current][0] + " · Roadstart";
    }
  } catch (err) {
    if (seq === ticket)
      content.innerHTML = `<p class="message error">${esc(err.message)}</p>${button("retry", "다시 시도")}`;
  } finally {
    if (seq === ticket) content.setAttribute("aria-busy", "false");
  }
}
async function showSession(id) {
  const s = await api("sessions/" + key(id));
  modal(
    s.project || "세션",
    `<p class="meta">${esc(s.id)} · ${date(s.updated)}</p><h3 class="spacer">작업별 추천</h3>
    ${s.recommendations.map((r) => `<details class="result" open><summary>${esc(r.query)} · ${r.mode === "local" ? "로컬 검색" : "OpenRouter"}</summary>${ranking(r.ranking)}</details>`).join("") || empty("추천 요청이 없어요.")}
    <h3 class="spacer">사용 경험</h3>${s.evaluations.map((n) => noteCard(n, false)).join("") || empty("아직 기록된 평가가 없어요.")}`,
  );
}
function confirmAction(title, description, action, id) {
  modal(
    title,
    `<p class="detail-text">${esc(description)}</p><div class="actions spacer"><button data-action="cancel">취소</button><button class="danger" data-action="${action}" data-id="${esc(id)}">삭제</button></div><div class="form-error" role="alert"></div>`,
  );
}
async function perform(action, id) {
  if (action === "retry") return render();
  if (action === "cancel") return close();
  if (action === "sync") {
    if (syncPending) return;
    syncPending = true;
    for (const b of document.querySelectorAll('[data-action="sync"]')) {
      b.disabled = true;
      b.textContent = "갱신 중…";
    }
    try {
      const report = await api("catalog/sync", "POST", {});
      syncReport = report.warnings.length ? report.warnings : null;
      notice(
        syncReport
          ? "도구 목록을 갱신했어요. 안내 내용을 확인해 주세요."
          : "도구 목록을 갱신했어요.",
      );
    } finally {
      syncPending = false;
      await render();
    }
    return;
  }
  if (action === "filter-kind") {
    tab = id;
    needle = "";
    page = 0;
    location.hash = "catalog";
    return;
  }
  if (["tab", "prev", "next"].includes(action)) {
    if (action === "tab") {
      tab = id;
      page = 0;
      document.querySelector("#filters").innerHTML = filterButtons();
    } else page += action === "prev" ? -1 : 1;
    document.querySelector("#catalog-rows").innerHTML = catalogRows();
    return;
  }
  if (action === "tool") return showTool(id);
  if (action === "session") return showSession(id);
  if (action === "add")
    return modal(
      "CLI 등록",
      `<form id="add-form"><label class="field">설치된 CLI 이름<input name="name" autofocus placeholder="예: rg" required maxlength="100"></label>
    <p class="meta">이 PC의 PATH에서 실행 파일을 찾아 도움말과 하위 명령을 등록해요.</p><div class="form-error" role="alert"></div><button class="primary spacer">등록</button></form>`,
    );
  if (action === "new-note") {
    const tools = (await api("catalog")).filter((tool) => tool.can_evaluate);
    if (!tools.length)
      return modal(
        "의견 기록",
        empty(
          '먼저 <a href="#catalog" data-action="cancel">카탈로그</a>에 도구를 등록해 주세요.',
        ),
      );
    return modal(
      "의견 기록",
      `<form id="note-form"><label class="field">도구<select name="tool_id">${tools.map((t) => `<option value="${esc(t.id)}">${esc(t.name)} · ${names[t.kind]}${t.workspace ? " · " + esc(t.workspace) : ""}</option>`).join("")}</select></label>
      <label class="field">적용 범위<select name="scope"><option value="task">이번 작업 경험</option><option value="preference">앞으로도 적용할 선호</option></select></label>
      <label class="field">어떤 작업이었나요?<input placeholder="예: 서울 지도 렌더링" name="context" required maxlength="4000"></label>
      <label class="field">의견<textarea name="feedback" placeholder="원하는 언어로 입력하세요" required rows="3" maxlength="4000"></textarea></label><label class="field">사용자 원문 (선택)<textarea name="original_feedback" rows="2" maxlength="4000" placeholder="의견을 번역했다면 원문을 보관할 수 있어요"></textarea></label><div class="form-error" role="alert"></div><button class="primary">기록</button></form>`,
    );
  }
  if (action === "edit-note") {
    const n = notes.find((x) => String(x.id) === id);
    return modal(
      "사용 경험 수정",
      `<form id="edit-form" data-id="${esc(id)}"><label class="field">${esc(n.tool_name)} · ${n.author === "user" ? "의견" : "관찰 원문"}<textarea name="feedback" placeholder="원하는 언어로 입력하세요" required rows="4" maxlength="4000">${esc(n.feedback)}</textarea></label>
      ${n.author === "user" ? `<label class="field">사용자 원문 (선택)<textarea name="original_feedback" rows="2" maxlength="4000">${esc(n.original_feedback)}</textarea></label>` : ""}
      ${n.author === "agent" ? `<label class="field">다음 도구 선택 기준<textarea name="guidance" rows="3" maxlength="1000" placeholder="어떤 조건에서 이 도구를 선택하거나 피해야 하나요?">${esc(n.guidance)}</textarea></label>` : ""}
      <div class="form-error" role="alert"></div><button class="primary">저장</button></form>`,
    );
  }
  if (action === "del-note")
    return confirmAction(
      "사용 경험 삭제",
      "이 의견을 삭제하면 이후 추천에서 참고하지 않아요.",
      "confirm-note",
      id,
    );
  if (action === "clear-key")
    return confirmAction(
      "API 키 삭제",
      "저장한 OpenRouter 키를 삭제할까요?",
      "confirm-key",
      "",
    );
  if (action === "del-cli")
    return confirmAction(
      "CLI 삭제",
      "이 도구를 로컬 추천 목록에서 삭제할까요?",
      "confirm-cli",
      id,
    );
  if (action === "confirm-note") await api("evaluations/" + key(id), "DELETE");
  if (action === "confirm-cli") await api("catalog/" + key(id), "DELETE");
  if (action === "confirm-key") await api("settings", "PATCH", { api_key: "" });
  close();
  notice("삭제했어요.");
  await render();
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-action]");
  if (b && !b.disabled) perform(b.dataset.action, b.dataset.id).catch(problem);
});
document.addEventListener("input", (e) => {
  if (e.target.id === "search") {
    needle = e.target.value;
    page = 0;
    document.querySelector("#catalog-rows").innerHTML = catalogRows();
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "workspace-picker") {
    workspace = e.target.value;
    sessionStorage.setItem("roadstart.workspace", workspace);
    lastAnswer = null;
    recommendError = "";
    document.querySelector(".results")?.remove();
  }
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    submit = form.querySelector('button:not([type="button"])');
  if (submit.disabled) return;
  const values = Object.fromEntries(new FormData(form)),
    label = submit.textContent;
  submit.disabled = true;
  submit.textContent = "처리 중…";
  const session = browserSession(
    form.id === "recommend-form" ? values.cwd || "" : "",
  );
  try {
    if (form.id === "recommend-form") {
      advisePending = true;
      recommendError = "";
      lastAnswer = null;
      lastQuery = values.query;
      document.querySelector(".results")?.remove();
      const result = await api("recommend", "POST", {
        ...session,
        query: values.query,
        cwd: values.cwd || "",
      });
      if (workspace === (values.cwd || "")) {
        lastAnswer = result;
        lastQuery = values.query;
      }
      advisePending = false;
    } else if (form.id === "add-form") {
      const result = await api("catalog/cli", "POST", values);
      close();
      notice(result.warning || "CLI를 등록했어요.", !!result.warning);
    } else if (form.id === "note-form") {
      await api("evaluations", "POST", {
        ...values,
        ...session,
        author: "user",
      });
      close();
      notice("의견을 기록했어요.");
    } else if (form.id === "edit-form") {
      await api("evaluations/" + key(form.dataset.id), "PATCH", values);
      close();
      notice("의견을 수정했어요.");
    } else if (form.id === "settings-form") {
      if (!values.api_key) delete values.api_key;
      await api("settings", "PATCH", values);
      notice("설정을 저장했어요.");
    }
    await render();
  } catch (err) {
    if (form.id === "recommend-form" && workspace === (values.cwd || "")) {
      recommendError = err.message;
      advisePending = false;
      await render();
    } else problem(err);
  } finally {
    advisePending = false;
    submit.disabled = false;
    submit.textContent = label;
  }
});
window.addEventListener("hashchange", () => {
  close();
  render();
  window.scrollTo(0, 0);
});
render();
