import { language, number, t } from "./i18n.js";
import { api, date, esc, icon, notice } from "./ui.js";

const say = (ko, en) => (language === "ko" ? ko : en);
const stateKey = "roadstart.setup";
const folderKey = "roadstart.setup.folder";
let refresh, choose, sample = false, pending = false;
let draft, problem = "", synced;

function action(name, label, primary = false, symbol = "") {
  return `<button type="button" class="inline${primary ? " primary" : ""}" data-setup="${name}" ${pending ? "disabled" : ""}>${label}${symbol ? icon(symbol) : ""}</button>`;
}

function steps(active) {
  const labels = say(
    ["시작", "프로젝트", "AI 연결", "첫 요청", "결과"],
    ["Welcome", "Project", "Connect AI", "First task", "Result"],
  );
  return `<ol class="setup-steps" aria-label="${say("시작 단계", "Setup steps")}">
    ${labels.map((text, i) => `<li ${i === active ? 'aria-current="step"' : ""} class="${i < active ? "done" : ""}"><span>${i + 1}</span>${text}</li>`).join("")}
  </ol>`;
}

function intro() {
  return `<h2>${say("지난 작업에서 배운 방법을 다음 작업에 씁니다", "Let the next task start with what worked")}</h2>
    <p>${say(
      "Roadstart가 설치된 도구와 지난 기록을 살펴보고, Codex가 작업에 맞는 도구를 골라 실행합니다.",
      "Roadstart checks your installed tools and past results. Codex chooses which tools to use and runs them.",
    )}</p>
    <div class="actions">
      ${action("project", say("내 프로젝트 연결", "Connect a project"), true, "arrow-right")}
      ${action("sample", sample ? say("예시 닫기", "Hide example") : say("예시 먼저 보기", "See an example"))}
    </div>
    ${sample ? example() : ""}`;
}

// A local illustration only. It never creates a recommendation or usage row.
function example() {
  return `<aside class="setup-sample">
    <p>${say("예시 · 비용과 기록이 남지 않아요", "Example · No charges or saved activity")}</p>
    <div>
      <section><strong>${say("지난 작업", "Last time")}</strong>
        <p>${say("배포에 쓰는 Node 버전을 찾다가 숨김 폴더를 빠뜨려 두 번 검색했어요.", "Finding the Node version for deployment took two searches. The first missed hidden folders.")}</p>
      </section>
      ${icon("arrow-right")}
      <section><strong>${say("남겨 둔 방법", "Lesson saved")}</strong>
        <p>${say("배포 설정을 찾을 때는 <code>.github</code>도 검색하기.", "Include <code>.github</code> when looking up deployment settings.")}</p>
      </section>
      ${icon("arrow-right")}
      <section><strong>${say("다음 작업", "Next time")}</strong>
        <p>${say("처음부터 <code>rg --hidden</code>을 써서 배포 설정을 찾았어요.", "Codex used <code>rg --hidden</code> and found the workflow on the first try.")}</p>
      </section>
    </div>
    <a class="route-link inline" href="#demo">${say("예시의 추천 경로 열기", "Explore this recommendation")}${icon("arrow-right")}</a>
  </aside>`;
}

function folder(data, cwd) {
  return `<h2>${say("어느 폴더에서 작업하시나요?", "Which folder are you working in?")}</h2>
    <p>${say(
      "Codex에서 여는 프로젝트의 전체 경로를 붙여 넣으세요. API 키 없이 MCP, 스킬, 플러그인을 확인할 수 있어요.",
      "Paste the full path you use in Codex. Syncing MCP servers, skills and plugins needs no API key.",
    )}</p>
    <div class="setup-field">
      <label>${icon("folder")}<input id="setup-path" type="text" list="setup-roots" aria-label="${say("프로젝트 전체 경로", "Full project path")}" autocomplete="off" placeholder="C:\\Projects\\Example" value="${esc(draft ?? cwd)}" ${pending ? "readonly" : ""}></label>
      <datalist id="setup-roots">${data.workspaces.map((root) => `<option value="${esc(root)}"></option>`).join("")}</datalist>
      ${action("sync", pending ? t("refreshing") : say("이 폴더의 도구 확인", "Sync this folder"), true, "refresh-cw")}
    </div>
    <div class="setup-error" role="alert">${esc(problem)}</div>
    <details><summary>${say("명령어로 연결하려면", "Using the CLI instead")}</summary>
      <p>${say("해당 폴더에서 <code>roadstart sync</code>를 실행한 뒤 여기서 결과를 확인하세요. 설치한 CLI는 카탈로그에서 이름으로 등록할 수 있어요.", "Run <code>roadstart sync</code> in that folder, then check for results here. Add installed CLIs by name in Catalog.")}</p>
      <div class="actions">${action("check-folder", say("갱신 결과 확인", "Check synced folders"))}</div>
    </details>`;
}

function inventory(project, cli) {
  const { counts, cwd, updated, warning_count: warningCount } = project;
  const common = (counts.skill || 0) + (counts.mcp || 0) + (counts.plugin || 0) - counts.scoped;
  const warnings = synced?.cwd === cwd ? synced.warnings : [];
  return `<div class="setup-inventory">
    <div class="setup-project">${icon("folder")}<b>${esc(cwd)}</b>${action("project", say("폴더 변경", "Change folder"))}</div>
    <div class="setup-counts">
      <span>${say("공용 도구", "Shared")} <b>${number(common)}</b></span>
      <span>${say("프로젝트 스킬", "Project skills")} <b>${number(counts.scoped)}</b></span>
      <span>CLI <b>${number(cli)}</b></span>
      <span>${date(updated)}</span>
    </div>
    ${warnings.length ? `<details><summary>${t("syncWarnings", number(warnings.length))}</summary>${warnings.map((warning) => `<p>${esc(warning)}</p>`).join("")}</details>` :
      warningCount ? `<p>${t("syncWarnings", number(warningCount))} · ${say("다시 갱신해 현재 상태를 확인하세요.", "Sync again to see current warnings.")}</p>` : ""}
  </div>`;
}

function privacy() {
  return say(
    "추천 시 작업 설명, 도구 정보와 관련 지침을 OpenRouter로 보냅니다. 첫 색인과 모델 호출에 비용이 들 수 있어요. 민감한 정보는 입력하지 마세요.",
    "Recommendations send your task, tool details and relevant guidance to OpenRouter. Initial indexing and model calls may incur charges. Keep secrets out of your request.",
  );
}

function connect() {
  return `<h2>${say("OpenRouter 연결", "Connect OpenRouter")}</h2>
    <p>${say("임베딩으로 후보를 찾고 Hydrogen이 추천 이유를 설명합니다. 키를 저장한 뒤 개요로 돌아오세요.", "Embeddings find candidates and Hydrogen explains the picks. Return to Overview once you save your key.")}</p>
    <p class="setup-fine">${privacy()}</p>
    <div class="actions">
      <a class="primary inline" href="#settings">${say("설정에서 키 저장", "Add key in Settings")}${icon("arrow-right")}</a>
      ${action("sample", sample ? say("예시 닫기", "Hide example") : say("예시 먼저 보기", "See an example"))}
    </div>${sample ? example() : ""}`;
}

function firstTask(task) {
  const prompt = say(
    "이 프로젝트를 로컬에서 실행하는 방법을 찾아서 근거 파일과 함께 알려줘. 파일은 수정하지 마.",
    "Find how to run this project locally and point me to the files that confirm it. Don't change any files.",
  );
  return `<h2>${task ? say("추천을 받았어요. 사용 결과를 기다리고 있습니다", "Recommendation received. Waiting for a recorded use.") : say("Codex에 첫 작업을 요청하세요", "Try a task in Codex")}</h2>
    ${task ? `<p>${say("Codex가 이 작업에서 실제 사용한 도구와 결과를 기록하면 두 기록이 연결됩니다.", "This task will be linked when Codex records the tools it used and their outcomes.")}</p>` :
      `<p>${say("이 폴더에서 새 Codex 채팅을 열고 평소처럼 요청하세요. 아래 예시를 복사해도 됩니다.", "Open a new Codex chat in this folder. Ask for your own task or paste this example.")}</p>
       <p class="setup-fine">${say("키 감지됨 · 모델 연결은 첫 추천에서 확인합니다.", "Key detected · The first recommendation checks model access.")} ${privacy()}</p>
       <p id="setup-request">${prompt}</p>`}
    <div class="actions">
      ${task ? "" : action("copy", say("첫 요청 예시 복사", "Copy sample request"), true)}
      ${action("check", say("결과 확인", "Check for results"), !!task, "refresh-cw")}
    </div>
    <details><summary>${say("기록이 보이지 않나요?", "No record yet?")}</summary>
      <p>${say(
        "대시보드에서 직접 받은 추천은 별도로 기록됩니다. Codex 채팅의 작업 폴더와 Roadstart 지침을 확인하세요. 연결 오류가 나면 설정의 키와 모델, CLI와 서버의 설치 버전을 확인하세요.",
        "Dashboard requests are separate. Check the working folder and Roadstart instructions in Codex. For a connection error, check the key and models in Settings, then the CLI and server versions.",
      )}</p>
    </details>`;
}

function result(task) {
  return `<h2>${say("첫 작업이 연결됐어요", "Your first task is connected")}</h2>
    <p>${say(
      "추천과 실제로 사용한 도구를 비교해 보세요. 다음 작업에 쓸 만한 방법을 남겼다면 작업 상세에서 함께 확인할 수 있어요.",
      "Compare the recommendations with the tools Codex used. Open the task to see any lessons recorded along the way.",
    )}</p>
    <div class="actions">
      <button class="primary inline" data-action="task" data-id="${esc(task.session_id)}" data-task="${esc(task.task_id)}">${say("작업 열기", "View task")}${icon("arrow-right")}</button>
    </div>`;
}

export function setupReturn() {
  return localStorage.getItem(stateKey) === "active"
    ? `<a class="text-link setup-return" href="#overview">${say("개요에서 연결 계속하기", "Continue setup in Overview")}${icon("arrow-right")}</a>`
    : "";
}

export function firstVisit(data) {
  return localStorage.getItem(stateKey) !== "closed" && !data.last_sync &&
    !data.uses && !data.recommendations && !data.workspaces.length &&
    !data.key_set && !data.evaluations && !Object.values(data.counts).some(Boolean);
}

export function onboarding(data, cwd) {
  if (location.hash === "#guide") {
    history.replaceState(null, "", "#overview");
    localStorage.setItem(stateKey, "guide");
    sample = true;
  }
  const state = localStorage.getItem(stateKey);
  const existing = data.recommendations || data.uses || data.evaluations || data.last_sync;
  if (state === "closed" || (!state && existing))
    return `<div class="setup-small">
      <a href="#analytics" class="inline">${icon("spark")}${say("추천 경로와 실험", "Recommendations & experiments")}${icon("arrow-right")}</a>
      ${action("guide", say("시작 안내", "Getting started"), false, "book-open")}
      ${action("resume", say("연결 상태 확인", "Check setup"), false, "compass")}</div>`;

  const project = data.setup?.projects?.find((p) => p.cwd === cwd);
  const cli = data.counts.cli || 0;
  const empty = project && !cli && !project.counts.skill && !project.counts.mcp && !project.counts.plugin;
  const active = !state || state === "guide" ? 0 : state === "project" || !project || empty ? 1 :
    !data.key_set ? 2 : project.task?.linked ? 4 : 3;
  const body = active === 0 ? intro() : active === 1 ? folder(data, cwd) :
    active === 2 ? connect() : active === 3 ? firstTask(project.task) : result(project.task);
  return `<section class="setup-panel panel" id="setup" tabindex="-1" aria-label="${say("Roadstart 시작하기", "Set up Roadstart")}">
    <div class="setup-head">
      ${steps(active)}
      ${action("later", active === 4 ? say("완료", "Done") : say("나중에", "Later"))}
    </div>
    <div class="setup-body">
      ${active > 1 ? inventory(project, cli) : ""}
      ${body}
      ${empty && active === 1 ? `<p>${say("이 폴더에서 도구를 찾지 못했어요. Codex 연결을 확인하거나 카탈로그에서 CLI를 등록하세요.", "No tools found in this folder. Check your Codex connection or register a CLI in Catalog.")}</p>${inventory(project, cli)}` : ""}
    </div>
  </section>`;
}

async function redraw(target = "#setup") {
  await refresh();
  const section = document.querySelector(target);
  section?.focus({ preventScroll: true });
  section?.scrollIntoView({ block: "nearest" });
}

export function openSetup() {
  localStorage.setItem(stateKey, "project");
  draft = undefined;
  problem = "";
  sample = false;
  if (location.hash && location.hash !== "#overview") {
    location.hash = "overview";
    return;
  }
  return redraw("#setup-path");
}

function enteredFolder() {
  return document.querySelector("#setup-path").value.trim().replace(/^"(.+)"$/, "$1");
}

async function sync(button) {
  const path = document.querySelector("#setup-path");
  const cwd = enteredFolder();
  if (!cwd) {
    document.querySelector(".setup-error").textContent = say("작업할 폴더의 전체 경로를 입력하세요.", "Enter the full path of your project folder.");
    path.focus();
    return;
  }
  pending = true;
  button.disabled = true;
  button.textContent = t("refreshing");
  path.readOnly = true;
  problem = "";
  try {
    synced = await api("catalog/sync", "POST", { cwd });
    draft = undefined;
    localStorage.setItem(stateKey, "active");
    localStorage.setItem(folderKey, synced.cwd);
    choose(synced.cwd);
  } catch (error) {
    problem = error.message;
    draft = cwd;
  } finally {
    pending = false;
  }
  await redraw(problem ? "#setup-path" : "#setup");
}

async function copy() {
  const input = document.querySelector("#setup-request");
  try {
    await navigator.clipboard.writeText(input.textContent);
    notice(say("예시를 복사했어요. Codex 채팅에 붙여 넣으세요.", "Sample copied. Paste it into a Codex chat."));
  } catch {
    window.getSelection().selectAllChildren(input);
    notice(t("manualCopy"));
  }
}

async function respond(button) {
  const action = button.dataset.setup;
  if (action === "guide") {
    localStorage.setItem(stateKey, "guide");
    sample = true;
    return redraw();
  }
  if (action === "project") return openSetup();
  if (action === "sync") return sync(button);
  if (action === "copy") return copy();
  if (action === "sample") {
    sample = !sample;
    return redraw('[data-setup="sample"]');
  }
  sample = false;
  if (action === "later") {
    localStorage.setItem(stateKey, "closed");
    localStorage.removeItem(folderKey);
    return redraw('[data-setup="resume"]');
  }
  if (action === "check-folder") {
    const value = enteredFolder();
    const { setup } = await api("overview");
    const project = !value && setup.projects.length === 1
      ? setup.projects[0]
      : setup.projects.find((entry) => entry.cwd === value);
    if (!project) {
      problem = say("갱신한 폴더의 경로를 목록에서 선택하세요.", "Select a synced folder from the list.");
      draft = value;
      return redraw("#setup-path");
    }
    localStorage.setItem(folderKey, project.cwd);
    choose(project.cwd);
  }
  localStorage.setItem(stateKey, "active");
  await redraw();
  if (action === "check" && document.querySelector('[data-setup="check"]'))
    notice(say("같은 작업의 추천과 사용 결과를 기다리는 중입니다.", "Waiting for a recommendation and recorded use on the same task."));
}

export function bindSetup(render, selectFolder) {
  refresh = render;
  choose = selectFolder;
  if (localStorage.getItem(stateKey) === "active" && !sessionStorage.getItem("roadstart.workspace")) {
    const folder = localStorage.getItem(folderKey);
    if (folder) choose(folder);
  }
  document.addEventListener("click", (event) => {
    const btn = event.target.closest("button[data-setup]");
    if (btn && !pending) respond(btn).catch((err) => notice(err.message, true));
  });
  document.addEventListener("input", (event) => {
    if (event.target.id === "setup-path") {
      draft = event.target.value;
      problem = "";
      document.querySelector(".setup-error").textContent = "";
    }
  });
  document.addEventListener("change", (event) => {
    if (event.target.id === "workspace-picker") {
      draft = undefined;
      problem = "";
      if (localStorage.getItem(stateKey) === "active")
        localStorage.setItem(folderKey, event.target.value);
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.target.id === "setup-path" && event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      document.querySelector('[data-setup="sync"]')?.click();
    }
  });
}
