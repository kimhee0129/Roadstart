"""One work type and stage per request, independent of the tools used."""

import re
import unicodedata

STAGES = {
    "coding": ("read", "implement", "debug", "verify"),
    "planning": ("research", "design", "document"),
    "design": ("explore", "create", "refine"),
    "media": ("prepare", "produce", "edit"),
    "data": ("collect", "analyze", "report"),
    "operations": ("setup", "release", "maintain"),
    "other": ("other",),
}

INSTRUCTION = (
    """Classify the primary requested deliverable, even if ranking is empty.
Use the user's goal alone. Ignore tool names, vendors, project names and incidental checks.
Choose one workflow and one of its allowed stages:
"""
    + "\n".join(f"{k}: {', '.join(stages)}" for k, stages in STAGES.items())
    + """
Use coding for software changes, code review and testing, planning for research,
ideation, project decisions, requirements or documentation, design for visual assets
and UI, media for audio/video, data for datasets and metrics, operations for setup,
deployment or maintenance. If unclear use workflow other and stage other."""
)


def valid(key, stage):
    return (
        isinstance(key, str) and isinstance(stage, str) and stage in STAGES.get(key, ())
    )


def from_answer(query, answer):
    """Treat a malformed label as missing. It must not invalidate a usable ranking."""
    key, stage = answer.get("workflow"), answer.get("stage")
    if valid(key, stage):
        return {"key": key, "stage": stage, "origin": "model"}
    return classify(query)


def _pattern(words):
    # Match English words, including those followed by a Korean particle (UI를).
    # Korean verbs and nouns can be followed by inflections and suffixes.
    return re.compile(r"(?<![a-z0-9_])(?:" + words + r")(?![a-z0-9_])")


# These rules are for older requests and incomplete model replies. Require an
# action and its subject unless the phrase already names a specific activity.
_CODE = (
    r"code|codebase|source|functions?|classes|implementation|modules?|apis?|"
    r"scripts?|repository|repo|pull requests?|build|workflows?|ci|gameplay|game logic|"
    r"components?|movement|collision|controls?|physics|loading screen|"
    r"소스|코드|함수|모듈|저장소|스크립트|빌드|게임플레이|플레이어|충돌|조작|물리"
)
_PLAN = (
    r"roadmap|priorities|strategy|scope|requirements?|product|project|specifications?|"
    r"features?|architecture|milestones?|spec|project plan|game design|onboarding|"
    r"로드맵|우선순위|기획|전략|요구사항|요구 사항|프로젝트|일정|기능|아키텍처|설계|온보딩"
)
_VISUAL = (
    r"ui|ux|interface|layout|logo|icons?|mockups?|wireframes?|illustrations?|"
    r"visuals?|sprites?|pixel[ -]art|artwork|textures?|images?|characters?|"
    r"3d (?:assets?|models?)|(?:inventory|visual|shop|menu|screen|page) designs?|"
    r"(?:concept|street|background) art|(?:storefront|street|shop) (?:signs?|signage)|"
    r"화면|디자인|시안|레이아웃|로고|아이콘|일러스트|스프라이트|픽셀아트|텍스처|이미지|캐릭터|모델링"
)
_MEDIA = (
    r"videos?|audio|sounds?|music|footage|clips?|subtitles?|captions?|recordings?|"
    r"voiceover|narration|animations?|podcast|shorts|soundtrack|sound effects?|"
    r"영상|동영상|비디오|오디오|음악|음향|사운드|효과음|자막|클립|녹음|녹화|쇼츠|애니메이션"
)
_DATA = (
    r"data|datasets?|csv|spreadsheets?|records?|metrics?|statistics|usage|"
    r"revenue|sales|surveys?|logs?|trends?|recommendations?|analytics|"
    r"데이터|통계|지표|기록|사용량|매출|설문|로그(?!인)|추세|추천 ?결과"
)
_SYSTEM = (
    r"configuration|environment|dependencies|packages?|server|plugins?|extensions?|"
    r"tools?|services?|credentials|account|workspace|repository|repo|"
    r"설정|환경|의존성|패키지|서버|플러그인|도구|서비스|계정|저장소"
)
_MAKE = r"create|make|generate|build|produce|제작|생성|만들|만드"
_CHANGE = r"refine|improve|edit|polish|adjust|redesign|modify|change|update|수정|변경|다듬|개선|보정"
_READ = r"find|locate|inspect|trace|understand|explain|read|where|how does|찾아|위치|어디|분석|설명|파악|살펴"


def _rule(key, stage, action, subject=None):
    return key, stage, _pattern(action), _pattern(subject) if subject else None


_RULES = (
    _rule(
        "planning",
        "document",
        r"document (?:the|our|this|all|how|previous)|문서화|회의록 정리",
    ),
    _rule(
        "planning",
        "document",
        _MAKE
        + r"|write|prepare|revise|update|draft|rewrite|organi[sz]e|작성|정리|개정|수정",
        r"readme|documentation|docs|guides?|manual|markdown|release notes|minutes|"
        r"checklists?|blog posts?|articles?|문서|가이드|리드미|회의록|매뉴얼",
    ),
    _rule(
        "operations",
        "maintain",
        r"review|inspect|remove|delete|prune|clean(?: up)?|commit",
        r"working tree|worktrees?|branch(?:es)?|(?:unused|orphaned|stale) (?:background )?processes",
    ),
    _rule(
        "operations",
        "maintain",
        r"fix|restore|repair|troubleshoot|resolve",
        r"(?:server|mcp|network|database) (?:connection|connectivity)|connection to (?:the )?server",
    ),
    _rule(
        "operations",
        "release",
        _MAKE + r"|prepare|bundle|package",
        r"(?:upload|release|playable|distribution) (?:package|archive|bundle|build)",
    ),
    _rule(
        "coding",
        "verify",
        r"code review|review (?:the |this )?(?:code|pull request)|코드 ?리뷰",
    ),
    _rule(
        "planning",
        "research",
        r"brainstorm|ideate|ideation|market research|competitive analysis|아이디어 (?:발굴|제안|내|구상)|브레인스토밍|시장 조사|경쟁사 분석",
    ),
    _rule(
        "planning",
        "research",
        r"research|compare|evaluate|explore|ideas|조사|비교|탐색|아이디어",
        _PLAN
        + r"|alternatives|approaches|options|competitors|feasib(?:le|ility)|대안|방안|경쟁사",
    ),
    _rule(
        "planning",
        "research",
        r"determine (?:whether|which)|find out (?:whether|if)|assess|investigate",
        r"supports?|compatib(?:le|ility)|feasibility|requirements?|can be used",
    ),
    _rule(
        "planning",
        "design",
        r"assess|determine|review|estimate",
        r"implemented|implementation status|project progress|scope",
    ),
    _rule(
        "planning",
        "design",
        r"project planning|review (?:the )?plan|게임 ?기획|기획(?:안|서)? ?검토|배포 계획|기획해|기획하",
    ),
    _rule(
        "planning",
        "design",
        r"plan|prioritize|propose|scope out|define|review|outline|design|기획|계획|검토|제안|설계|정의|수립",
        _PLAN,
    ),
    _rule("planning", "design", r"plan|outline", r"animations?|storyboard"),
    _rule(
        "planning",
        "design",
        _MAKE + r"|draft|prepare|write|작성|정리",
        r"roadmap|proposal|(?:project|release|implementation) plan|requirements|기획안|기획서|계획서|기획|로드맵|제안서",
    ),
    _rule("coding", "debug", r"debug|troubleshoot|버그 ?수정|오류 ?수정|디버깅"),
    _rule(
        "coding",
        "debug",
        r"fix|resolve|reproduce|investigate|diagnose|repair|수정|해결|원인|재현|고쳐",
        _CODE
        + r"|bugs?|crash(?:es)?|errors?|regression|exception|fail(?:ed|ing|ures?)?|broken|flaky tests?|버그|예외|오류|에러|크래시|실패",
    ),
    _rule(
        "coding",
        "implement",
        r"implement|refactor|write code|add support for|구현해|구현하|리팩토링|코딩해",
    ),
    _rule(
        "coding",
        "verify",
        r"run (?:the )?tests|unit tests?|regression tests?|playtest|테스트 실행|플레이테스트",
    ),
    _rule(
        "coding",
        "verify",
        r"test|verify|review|validate|check|테스트|검증|점검|리뷰",
        _CODE,
    ),
    _rule("coding", "read", _READ, _CODE),
    _rule(
        "operations",
        "release",
        r"deploy|publish|ship (?:the|a|this)|roll out|release build|배포해|배포하|출시해|릴리스해",
    ),
    _rule(
        "operations",
        "release",
        r"release|배포|출시",
        r"app|version|package|production|site|server|game|사이트|프로덕션|서버|게임|버전|앱",
    ),
    _rule("operations", "setup", r"install|uninstall|설치해|설치하|설치 및"),
    _rule(
        "operations",
        "setup",
        r"set up|configure|connect|enable|설정해|구성|연결|설치",
        _SYSTEM,
    ),
    _rule(
        "operations",
        "maintain",
        r"commit|local commits|push commits|merge branch|커밋|브랜치 병합",
    ),
    _rule(
        "operations",
        "maintain",
        r"upgrade|update|maintain|migrate|clean up|monitor|restart|업데이트|업그레이드|정리|이전|점검|재시작|갱신",
        _SYSTEM,
    ),
    _rule(
        "design",
        "create",
        _MAKE + r"|capture|take|save|show|찍어|캡처",
        r"screen[ -]?shots?|스크린샷|화면",
    ),
    _rule(
        "media",
        "prepare",
        r"prepare|select|extract|transcribe|storyboard|준비|선별|추출|전사|대본|스토리보드",
        _MEDIA,
    ),
    _rule(
        "media",
        "edit",
        _CHANGE + r"|trim|cut|mix|encode|subtitle|sync|편집|자르|믹싱|인코딩|싱크",
        _MEDIA,
    ),
    _rule(
        "media",
        "produce",
        _MAKE + r"|capture|record|render|compose|animate|synthesize|작곡|렌더링|더빙",
        _MEDIA,
    ),
    _rule(
        "data",
        "collect",
        r"collect|gather|extract|import|export|find|수집|취합|추출|가져와|내보내",
        _DATA,
    ),
    _rule(
        "data",
        "report",
        r"visualize|chart|plot|dashboard|report|graph|시각화|차트|그래프|보고서|대시보드",
        _DATA,
    ),
    _rule(
        "data",
        "analyze",
        r"analy[sz]e|compare|audit|review|summari[sz]e|calculate|aggregate|분석|비교|집계|계산|요약|확인",
        _DATA,
    ),
    _rule(
        "design",
        "explore",
        _READ + r"|explore|compare|sketch|시안 비교|레퍼런스|탐색",
        _VISUAL,
    ),
    _rule(
        "design",
        "refine",
        _CHANGE + r"|revise|restore|fix|retouch|resize|recolor|리터치|바꿔|고쳐",
        _VISUAL,
    ),
    _rule(
        "design",
        "create",
        _MAKE + r"|draft|draw|design|model|render|그려|디자인해|설계",
        _VISUAL,
    ),
    _rule(
        "coding",
        "implement",
        _MAKE + "|" + _CHANGE + r"|add|write|integrate|추가|작성|연동|구현",
        _CODE + r"|features?|inventory|game|menu button|기능|인벤토리|게임",
    ),
    # Broader clues come last so they cannot hide a more specific intent.
    _rule(
        "coding",
        "implement",
        r"integrate|apply|연동|통합|적용",
        r"scenes?|game|app|게임|앱|씬",
    ),
    _rule(
        "coding",
        "implement",
        r"reduce|improve|optimi[sz]e|개선|최적화|줄여",
        r"latency|loading time|response time|지연|로딩 시간|응답 시간",
    ),
    _rule(
        "operations",
        "maintain",
        r"reclaim memory|clean(?:ing)? up unused processes|메모리 정리",
    ),
    _rule(
        "planning",
        "document",
        r"capture|document|summari[sz]e|기록|정리",
        r"lessons|findings|교훈|조사 결과",
    ),
    _rule(
        "planning",
        "research",
        r"comparison of|assess|evaluate|비교|평가",
        r"with|and|recordings?|options|장단점|녹화|선택지",
    ),
    _rule(
        "design",
        "explore",
        r"show|inspect|extract|확인|보여|추출",
        r"appearance|portrait|외형|초상화",
    ),
)


def classify(query, trace=None):
    """Read a saved label or infer one locally without writing back old requests."""
    saved = trace.get("workflow") if isinstance(trace, dict) else None
    if isinstance(saved, dict):
        key, stage, origin = saved.get("key"), saved.get("stage"), saved.get("origin")
        if valid(key, stage) and (
            origin in ("model", "local") or (key == "other" and origin == "unknown")
        ):
            return {"key": key, "stage": stage, "origin": origin}
    text = unicodedata.normalize("NFKC", query or "").casefold()
    text = re.sub(r"https?://\S+|(?:mcp|cli|plugin|skill):\S+", " ", text)
    # Prefer the initial goal over secondary validation or restrictions.
    for clause in re.split(r"[!?;\n]+|\.(?=\s|$)|\b(?:and then|then)\b", text):
        clause = re.split(r"\b(?:without|do not|don't|never)\b", clause, maxsplit=1)[0]
        goal = re.split(
            r"(?:,\s*(?:and )?| and )(?:verify|confirm|validate|test|check)\b",
            clause,
            maxsplit=1,
        )[0]
        # Keep shared objects in requests like "create and verify a video".
        if len(goal.removeprefix("please ").split()) >= 2:
            clause = goal
        if not clause.strip():
            continue
        for key, stage, action, subject in _RULES:
            verb = action.search(clause)
            if not verb:
                continue
            noun = subject.search(clause) if subject else None
            if subject is None or (noun and verb.span() != noun.span()):
                return {"key": key, "stage": stage, "origin": "local"}
    return {"key": "other", "stage": "other", "origin": "unknown"}
