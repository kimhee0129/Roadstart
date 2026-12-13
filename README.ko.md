# Roadstart

[English](README.md) · [MIT 라이선스](LICENSE)

> Be your Lodestar from the start of the road.

Roadstart는 Windows의 Codex가 작업에 맞는 CLI, MCP 서버, 스킬, 플러그인을 고르도록 돕습니다. 후보 순위와 추천 근거를 보여주고 Codex가 실제로 사용한 도구를 기록합니다. 도구 선택, 실행, 설치와 업데이트는 Codex가 맡습니다.

## 설치 및 업데이트

Windows PowerShell, Python 3.11 이상, Windows용 Codex와 OpenRouter 키가 필요합니다. 저장소 루트에서 아래 명령을 실행하세요. 기존 설치를 업데이트할 때는 먼저 `.\Scripts\stop.ps1`로 서비스를 중지하고 데이터 폴더를 백업하세요. 서비스 시작 시 기존 기록을 유지하면서 SQLite 스키마를 갱신합니다.

```powershell
.\Scripts\install.ps1
.\Scripts\start.ps1
```

1. [로컬 대시보드](http://127.0.0.1:47327)에서 한국어나 영어를 선택하고 **설정**에서 키를 저장합니다. 새 PowerShell 창에서 `roadstart settings --set-key`로 입력해도 됩니다.
2. 대상 프로젝트에서 `roadstart sync`를 실행하거나 대시보드에서 **Codex 갱신**을 누릅니다. 다른 폴더는 `roadstart sync --cwd "C:\Projects\Example"`로 지정합니다. 프로젝트 전용 스킬은 해당 작업 폴더에서만 추천합니다.
3. 신뢰하는 CLI는 `roadstart add cli rg`처럼 설치된 명령 이름으로 등록합니다. 이때 해당 명령의 도움말을 실행합니다. PATH 전체를 자동 탐색하지 않습니다.
4. `roadstart categorize`를 실행하거나 **카탈로그 → 자동 분류**를 선택합니다. Hydrogen이 작업 목적별로 카테고리를 만들고 도구 하나에 여러 카테고리를 부여할 수 있습니다. 기본적으로 분류가 필요한 도구만 처리합니다. `--limit 24`로 한 묶음만 시험하거나 `--force`로 다시 분류할 수 있습니다.
5. 새 Codex 채팅에서 설치된 스킬과 지침을 사용합니다.

**모델 비용**에 주의하세요. 추천에는 Gemini Hydrogen(`~google/gemini-hydrogen-latest`)과 임베딩 모델(기본값 `google/gemini-embedding-2`)이 모두 필요합니다. 0.1에서 임베딩 설정을 비워 둔 경우에도 기본 모델이 적용됩니다. 첫 추천이나 임베딩 모델 변경 시 색인을 만들면서 유료 요청이 다수 발생할 수 있습니다. 내용이 그대로인 도구의 벡터는 재사용합니다. 필수 모델 호출이 실패하면 오류를 알리고 마지막 성공 기록을 유지합니다.

## 한 작업의 추천과 사용 기록

Codex 안에서는 채팅 ID를 자동으로 읽습니다. Codex 밖에서는 추천, 사용, 평가 명령마다 `--session`을 지정하세요. 같은 채팅에서도 작업마다 고유한 `--task` ID를 정하고, 재시도와 후속 기록에는 같은 값을 사용합니다. `recommend`에서 `--task`를 생략하면 요청 문구로 만든 `task_id`를 돌려줍니다.

```powershell
roadstart recommend "Find an exact setting in hidden configuration files" --session demo --task config-1
```

후보를 검토하고 적합한 도구를 실행합니다. 미사용 도구의 시험이 제안되면 Codex가 사전에 동의를 구하고, 결과를 알린 뒤 재사용·재시험·제거 여부를 묻습니다. 시험 동의만으로 도구를 제거하지 않습니다. 실제로 `rg`의 `--hidden` 옵션으로 설정을 찾았다면 다음처럼 사용 기록과 평가를 구분해 남깁니다.

```powershell
roadstart use cli:rg --session demo --task config-1 --outcome success --notes "Found the setting"
roadstart evaluate cli:rg "The default search missed hidden files." --session demo --task config-1 --context "Search hidden configuration" --guidance "Use rg --hidden to include dot directories."
roadstart stats
```

- **사용 기록**은 Codex가 `use`로 직접 작성합니다. 추천 외 도구도 포함하며, 같은 작업에서 한 도구를 반복 사용해도 한 건으로 집계합니다. 결과는 `success`, `partial`, `failure`, `unknown` 중에서 선택하고 시험 사용에는 `--trial`을 붙입니다.
- **에이전트 평가**는 작업·도구별로 하나를 유지합니다. 다시 작성하면 기존 평가를 갱신합니다. 특정 버전의 버그가 의심되면 `--bug-note`로 남깁니다. `roadstart consolidate cli:rg`를 실행하면 Hydrogen이 평가를 검토하고 원본과 별도로 요약을 저장합니다. 도구 ID를 생략하면 정리 대상 전체를 검토합니다. 이 작업은 요청할 때만 실행됩니다.
- **사용자 의견**은 직접 표현된 경우에만 `--author user`로 기록합니다. 지속적인 선호일 때만 `--scope preference`를 붙이세요. 영어로 기록하기를 권장하되 어떤 언어도 입력할 수 있습니다. 번역했다면 `--original`에 사용자 원문을 보관하고, 에이전트의 선택 기준은 따로 기록하세요.

```powershell
roadstart evaluate cli:rg "Prefer rg for exact searches." --session demo --task config-1 --context "Exact search" --author user --scope preference --original "앞으로 정확한 검색은 rg를 우선해 줘"
```

## 결과 해석

**세션**에서 키워드 검색, 벡터 검색, 후보 통합 순위와 Hydrogen의 최종 순위를 비교합니다. 추천 이유와 사용자 선호의 영향, 실제로 기록한 도구를 확인할 수 있습니다. 이전 버전의 기록에는 세부 정보가 없을 수 있습니다.

해결 가능성은 도구가 해당 요청을 처리할 수 있다고 모델이 추정한 값입니다. 실제 성공률과 다릅니다. **서로 다른 작업 3건**의 에이전트 평가가 쌓이기 전에는 미검증으로 표시합니다. 같은 채팅의 서로 다른 작업도 인정합니다. 작업 ID가 없는 이전 평가는 도구별로 한 채팅에서 최대 한 건만 계산합니다.

**통계**는 직접 남긴 사용 기록을 집계합니다. 한 도구가 여러 카테고리에 속하면 각 카테고리에 한 번씩 포함됩니다. 추천 채택률은 추천 후보와 사용 기록이 모두 있는 작업 중에서 추천 도구를 하나 이상 쓴 작업의 비율입니다. 사용 기록이 없으면 계산에서 제외합니다.

## 외부 탐색과 도구 업데이트

추천 목록이 비었거나 핵심 기능이 빠졌거나, 표시 가능한 해결 가능성 중 최고점이 60점 미만이면 외부 탐색을 제안합니다. `discover`는 검색 절차와 출처를 반환합니다. 실제 검색은 Codex가 공개 가능한 키워드로 GitHub, MCP Registry, skills.sh 또는 Codex Plugin Marketplace에서 수행합니다.

```powershell
roadstart discover "diagram export" --kind cli
roadstart upgrade --all
roadstart upgrade --kind plugin
roadstart upgrade cli:rg
roadstart upgrades cli:rg
```

위 세 가지 `upgrade` 명령은 모두 Codex가 검토할 목록만 제공합니다. `cli`, `mcp`, `skill`, `plugin`을 지원합니다. Codex는 설치 출처와 버전을 확인하고 변경 예정 목록을 보여줍니다. **사용자 승인을 받은 뒤** 승인된 항목만 업데이트하고 검증합니다. 플러그인에 딸린 스킬은 상위 플러그인 단위로 확인합니다. 이후 `sync`를 실행하거나 변경된 CLI를 다시 등록합니다.

결과는 `roadstart report-upgrade TOOL --status STATUS`로 기록합니다. `checked`에는 `--from-version` 또는 `--latest-version`을, `verified`에는 `--to-version`과 검증 근거인 `--notes`를 지정합니다. 실패나 건너뛴 경우에는 `failed` 또는 `skipped`를 사용합니다. `--source`로 설치 출처를 남기고 `roadstart upgrades`로 전체 이력을 확인합니다.

`roadstart catalog`로 도구 ID를 찾고 `roadstart show TOOL`로 상세 정보를 확인합니다. 채팅 목록은 `roadstart sessions`, 전체 명령은 `roadstart --help`로 확인하세요.

## 데이터 저장과 비용

FastAPI는 대시보드와 API를 루프백 주소에서만 제공합니다. 데이터와 실행 환경은 기본적으로 `%LOCALAPPDATA%\Roadstart`에 저장합니다. API 키는 Windows 자격 증명 관리자에 저장하며, 서버 환경 변수 `OPENROUTER_API_KEY`가 우선합니다.

Roadstart는 대화 원문을 자동 수집하지 않습니다. 작업 설명, 도움말, 평가에 비밀키나 민감한 정보를 넣지 마세요. 기능별로 다음 정보를 OpenRouter에 전송합니다.

| 기능 | 전송 정보 |
| --- | --- |
| 임베딩 | 작업 설명, 도구 명세, 재사용할 선택 기준, 요약, 지속 선호 |
| 추천 | 작업 설명, 후보 명세, 평가 횟수, 사용 여부, 관련 선택 기준·버그 메모·요약·의견 |
| 분류 및 CLI 요약 | 분류 시 도구 메타데이터와 기존 카테고리, 등록 시 명령 이름과 도움말 일부 |
| 평가 정리 | 등록된 도구 ID, 기록 시각, 에이전트의 작업 맥락·관찰·선택 기준·버그 메모와 중간 요약. 사용자 의견, 사용 기록, 채팅·프로젝트 ID는 제외 |

`--original`에 별도 보관한 원문은 로컬에만 남습니다. **설정**에서 OpenRouter 크레딧과 개인 공급자 키(BYOK) 사용액을 합산한 모델별 비용을 USD로 확인합니다. 영수증이 불완전하면 미확인으로 표시합니다. 키 전체 사용액에는 같은 키를 쓰는 다른 앱도 포함될 수 있습니다.

## 종료·제거 및 개발

```powershell
.\Scripts\stop.ps1
.\Scripts\uninstall.ps1
```

제거 스크립트는 Roadstart가 관리하는 실행 환경, CLI와 Codex 연동을 제거합니다. 데이터베이스와 저장된 키는 남습니다. 필요하면 제거 전 설정에서 키를 삭제하세요. 설치 시 `-NoPath`로 사용자 PATH 변경을 생략할 수 있습니다. 별도 환경에서 시험하려면 `ROADSTART_HOME`, `ROADSTART_PORT`, `CODEX_HOME`을 지정하세요.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.venv\playwright-browsers"
.\.venv\Scripts\python -m playwright install chromium --only-shell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m roadstart serve
```

### 기존 기록의 오프라인 번역 (선택)

개발 환경에서 첫 명령으로 새 JSON 번역표를 내보냅니다. 개인 작업 기록이 포함될 수 있으므로 파일을 공개하지 마세요. 키는 유지하고 값에 검토한 번역을 입력합니다. 고유명사는 원문을 값에 그대로 넣어도 됩니다. 검토를 마치고 두 번째 명령으로 적용하세요.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --export "$env:LOCALAPPDATA\Roadstart\translations.json"
.\.venv\Scripts\python -m roadstart.migrate_english --apply "$env:LOCALAPPDATA\Roadstart\translations.json"
```

적용 전에 `backups` 폴더에 SQLite 백업을 만들고 무결성을 검사합니다. 번역 누락이나 키 충돌이 있으면 변경을 취소합니다. 외부 번역 API는 호출하지 않습니다.

대시보드 아이콘은 [Lucide 라이선스](roadstart/web/lucide-license.txt)를 따릅니다.
