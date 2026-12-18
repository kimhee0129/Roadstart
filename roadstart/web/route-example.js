import { language } from "./i18n.js";

// Static teaching example. No catalog, recommendation, trial or rating requests.
export function exampleState() {
  const copy = (ko, en) => language === "ko" ? ko : en;
  const current = {
    session_id: "sample", task_id: "ci",
    project: copy("예시 프로젝트", "Sample project"),
    workflow: {key:"coding",stage:"read"},
    query: copy(
      "로컬과 배포 환경에서 Node 버전이 달라요. 배포할 때 버전을 어디서 정하는지 찾아주세요.",
      "Our deploy runs a different version of Node. Where does the workflow set it?",
    ),
  };
  const lesson = copy(
    "CI 설정은 숨김 폴더인 .github에 있을 수 있어요. 처음부터 rg --hidden으로 검색하세요.",
    "Include hidden folders with rg --hidden when looking for CI settings under .github.",
  );
  const ranking = [
    {id:"cli:rg",name:"rg",confidence:94,evaluation_count:8,cited_ids:[1],
      reason:copy("지난번에 기본 검색으로는 .github를 놓쳤어요. --hidden 옵션을 쓰면 워크플로 안의 버전 설정까지 한 번에 찾을 수 있습니다.",
        "The last search skipped .github. Use --hidden to find the version in the workflow on the first pass.")},
    {id:"mcp:github",name:"GitHub",confidence:82,evaluation_count:6,
      reason:copy("배포 브랜치에 저장된 설정과 로컬 파일을 대조할 수 있습니다.",
        "Compare local files with the workflow on the release branch.")},
    {id:"cli:git",name:"git",confidence:75,evaluation_count:5,
      reason:copy("배포 설정에서 버전이 바뀐 커밋을 찾을 수 있습니다.",
        "Find the commit that changed the deployment configuration.")},
    {id:"cli:ast-grep",name:"ast-grep",trial:true,evaluation_count:0,
      reason:copy("워크플로가 여러 개라면 YAML 구조로 검색해 실제로 버전을 설정하는 단계만 좁힐 수 있습니다.",
        "Try a structural YAML search to distinguish version settings across several workflows.")},
  ];
  const candidates = ranking.map(({id,name}, i) => ({
    id,name, keyword_rank:i+1, vector_rank:[3,1,4,2][i], fusion_rank:[2,1,3,4][i], matched_notes:i===0 ? 1 : 0,
  }));
  const uses = [
    {tool_id:"cli:git",name:"git",recommended:true,outcome:"success",
      notes:copy("워크플로 파일을 추가한 커밋을 확인했습니다.","Identified the commit that added the workflow.")},
    {tool_id:"cli:rg",name:"rg",recommended:true,outcome:"success",applied_ids:[1],
      notes:copy("배포 파일 .github/workflows/deploy.yml에서 Node 20으로 고정한 줄을 찾았습니다.",
        "Found Node 20 pinned in .github/workflows/deploy.yml.")},
    {tool_id:"cli:node",name:"node",recommended:false,outcome:"success",
      notes:copy("내 PC에서는 Node 22를 쓰고 있었습니다.","The local machine was running Node 22.")},
  ];
  const trial = {
    ...current, tool_id:ranking[3].id,name:ranking[3].name,reason:ranking[3].reason,status:"running",
    events:["candidate","offered","approved","running"].map((status) => ({status})),
  };
  return {
    demo:true,current,tasks:[current],related:[trial],trials:[trial],
    record:{mode:"openrouter",trace:{candidates},ranking,uses,sources:[{id:1,guidance:lesson}]},
    evaluations:[],method:"fusion",tool:"cli:rg",
  };
}
