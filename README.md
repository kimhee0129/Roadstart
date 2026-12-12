# Roadstart

Windows Codex가 새 작업에 쓸 CLI, MCP, Skill, Plugin을 고르는 로컬 도구 추천기입니다. 추천한 도구와 이유, 실제 사용 경험을 채팅별로 관리합니다.

## 시작

Windows PowerShell, Python 3.11 이상, Windows용 Codex가 필요합니다. 저장소 루트에서 실행하세요.

```powershell
.\Scripts\install.ps1
.\Scripts\start.ps1
```

대시보드 주소는 **http://127.0.0.1:47327**입니다. **설정**에서 OpenRouter 키를 저장하고 **Codex 갱신**을 눌러 설치된 도구를 가져오세요. 직접 설치한 명령은 **카탈로그 → CLI 등록**으로 추가할 수 있습니다. 새 Codex 채팅은 설치된 스킬과 지침을 읽습니다. 새 PowerShell 창에서는 `roadstart` 명령을 쓸 수 있습니다.

```powershell
roadstart sync                  # 현재 프로젝트의 Codex 카탈로그 갱신
roadstart catalog sync          # sync와 동일
roadstart catalog               # 등록 도구 조회
roadstart add cli rg
roadstart recommend "Find an exact string in configuration files"
roadstart evaluate "cli:rg" "The default search missed hidden config files that --hidden found." --context "Search hidden configuration" --guidance "Use rg --hidden to include dot directories."
roadstart evaluate "cli:rg" "Prefer rg for searches like this." --context "Exact string search" --author user --scope preference --original "앞으로 이런 검색은 rg를 우선해 줘"
roadstart sessions
roadstart settings --set-key    # 숨김 입력
```

Codex 밖에서 추천과 평가를 호출할 때는 `--session <이름>`을 추가하세요. Codex 안에서는 실제 채팅 ID를 사용합니다. `roadstart --help`에서 카탈로그 상세, 삭제, 세션 조회, 경험 수정 및 삭제 명령을 확인할 수 있습니다.

프로젝트 전용 스킬은 해당 프로젝트에서 `roadstart sync`로 가져옵니다. 다른 폴더는 `roadstart sync --cwd "C:\Projects\Example"`로 지정할 수 있습니다. Codex는 사용자가 갱신을 요청하거나 도구가 설치·업데이트됐을 때, 필요한 도구가 누락됐거나 등록 경로가 오래됐을 때 직접 갱신할 수 있습니다. CLI는 현재 작업 폴더에 맞는 스킬을 추천합니다. 해당 스킬이 등록되면 대시보드의 추천 입력란에서도 프로젝트를 선택할 수 있습니다.

## 기록 언어와 기존 데이터 이전

추천 요청과 사유, 작업 맥락, 관찰, 선택 기준, 사용자 의견, 새 CLI 요약은 영어로 작성합니다. Codex는 사용자와 대화할 때 원래 언어를 유지하고 Roadstart 호출에만 영어를 사용합니다. 도구명은 Notion, OpenPencil 등 공식 표기를 사용합니다. CLI와 대시보드는 한글 등 비라틴 문자가 섞인 본문을 거절합니다. 이 검사는 라틴 문자로 쓴 언어 간 차이를 구분하지 않습니다.

영어가 아닌 사용자 의견은 의미를 그대로 영어로 옮기고 `--original` 또는 대시보드의 사용자 원문 칸에 실제 발언을 보관합니다. 원문은 로컬에서 확인할 수 있으며 추천과 임베딩에는 영어 기록만 사용합니다. 사용자 의견에 선택 기준을 덧붙이지 않습니다. 도구 ID, 경로, 프로젝트명과 공급자의 원본 명세는 바꾸지 않습니다.

기존 설치의 기록은 로컬 JSON 번역표로 이전할 수 있습니다. 저장소 루트에서 개발 환경으로 실행합니다. 먼저 아래 명령으로 번역이 필요한 문구를 내보냅니다.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --export "$env:LOCALAPPDATA\Roadstart\translations.json"
```

파일의 키는 유지하고 값만 검토한 영어 번역으로 채운 뒤 적용합니다. 이 파일에는 개인 작업 기록이 포함될 수 있습니다. 번역 과정에서 Roadstart가 외부 API를 호출하지 않습니다.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --apply "$env:LOCALAPPDATA\Roadstart\translations.json"
```

적용 전 데이터 폴더의 `backups`에 SQLite 백업을 만들고 무결성을 검사합니다. 번역 누락이나 고유 키 충돌이 있으면 변경을 취소합니다. 기존 순위와 시각, 사용자 원문, 과금 기록을 보존하고 검색 색인을 갱신합니다. 동기화로 가져온 설명의 번역은 원래 설명이 동일한 동안만 재사용합니다.

## 추천과 기록

- 카탈로그 갱신 시 설치된 Codex app-server의 등록 정보를 조회합니다. MCP는 함수와 입력 스키마, CLI는 도움말과 하위 명령을 보관합니다. 자동 PATH 스캔과 외부 도구 탐색은 하지 않습니다.
- 도구 이름과 명세·사용 경험에서 후보를 찾고 Gemini Hydrogen이 추천 순위와 이유를 결정합니다. HTTP 429 또는 503은 제공자가 지정한 대기 시간을 반영해 최대 두 번 다시 요청합니다. 지정한 대기가 60초를 넘으면 바로 재시도 가능 시간을 알립니다. 시간 초과는 한 번 재시도합니다. 최종 실패는 CLI와 대시보드에 오류로 표시되며 기존 성공 기록을 보존합니다.
- 새 설치는 Hydrogen만 호출합니다. 설정에 검색용 임베딩 모델을 지정하면 해당 모델의 벡터를 후보 검색에 사용하며, 값을 비우면 외부 임베딩 호출을 중단합니다. 저장된 색인은 같은 모델을 다시 선택할 때 재사용합니다.
- 설정에서 모델별 비용을 USD로 확인할 수 있습니다. 호출별 OpenRouter 크레딧에 개인 공급자 키(BYOK)로 처리된 경우의 공급자 사용액을 더합니다. 영수증이 불완전한 과거 호출이나 응답이 끊긴 요청은 미확인으로 표시합니다. 키 전체 사용액은 OpenRouter가 보고한 누적 크레딧과 BYOK 추정액으로, 같은 키를 사용하는 다른 앱의 사용도 포함할 수 있습니다.
- 같은 채팅과 작업의 추천은 최종본 하나로 갱신합니다. 도구별 평가는 채팅·도구·작업 맥락·작성자·범위가 같으면 교체합니다. Codex는 관찰 결과에서 다음에 도구를 선택하거나 피할 구체적인 근거를 얻었을 때만 평가를 남깁니다. `--guidance`에 쓴 선택 기준이 추천과 벡터 검색에 반영됩니다. 기존 작업 기록에는 대시보드에서 근거를 추가할 수 있습니다. 사용자의 작업 의견은 해당 채팅에, 지속 선호는 다음 채팅의 관련 추천에도 적용합니다.

## 데이터 저장과 외부 전송

데이터와 실행 환경은 기본적으로 `%LOCALAPPDATA%\Roadstart`에 저장합니다. API 키는 Windows 자격 증명 관리자에 저장하며, 서버 환경 변수 `OPENROUTER_API_KEY`가 우선합니다. 로컬 서버는 루프백 주소에서만 수신합니다.

추천에는 OpenRouter API 키가 필요합니다. Roadstart는 대화 원문을 자동으로 수집하지 않습니다. 다음 정보가 OpenRouter에 전송되므로 작업 설명, 도구 도움말과 평가에 비밀키나 민감한 정보를 포함하지 마세요.

- **추천** 시 작업 설명, 후보 도구의 명세, 관련 선택 기준과 사용자 의견을 전송합니다. 임베딩을 끈 상태에서 일치하는 후보가 없으면 현재 프로젝트에서 사용 가능한 모든 도구의 이름과 짧은 설명이 포함될 수 있습니다.
- **CLI 등록** 시 키가 설정되어 있으면 요약을 위해 명령 이름과 하위 명령을 포함한 도움말 일부를 전송합니다.
- **임베딩**을 켜면 색인 생성에 필요한 도구 명세, 선택 기준과 지속 선호를 전송하고 검색할 때 작업 설명을 전송합니다.

## 종료와 제거

```powershell
.\Scripts\stop.ps1
.\Scripts\uninstall.ps1
```

제거 스크립트는 Roadstart 전용 실행 환경·CLI와 관리된 Codex 지침·스킬을 제거합니다. 카탈로그·경험 DB와 저장된 키는 유지합니다. 키는 제거 전에 설정에서 삭제할 수 있습니다. `ROADSTART_HOME`, `ROADSTART_PORT`, `CODEX_HOME`을 지정하면 별도 환경에서 시험할 수 있습니다. 사용자 PATH 변경을 생략하려면 설치 시 `-NoPath`를 사용하세요.

## 개발

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.venv\playwright-browsers"
.\.venv\Scripts\python -m playwright install chromium --only-shell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m roadstart serve
```

FastAPI 프로세스 하나가 API와 정적 대시보드를 함께 제공합니다. 코드 라이선스는 MIT이고 대시보드 아이콘의 라이선스는 `roadstart/web/lucide-license.txt`에 있습니다.
