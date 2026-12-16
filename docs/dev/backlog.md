# 개발 백로그

2026-11-07에 멈춘 지점과 남은 일입니다. 다시 시작할 때 이 문서와
[`rules-design.md`](rules-design.md)를 먼저 읽습니다.

## 지금 상태

- **회귀 corpus:** `tests/corpus/`(MANIFEST.yaml) + `tests/run_corpus.py`가 변경 판정의 기준입니다.
  - 실행: `python3 tests/run_corpus.py --rule-checker scripts/rules.py:corpus --keep <dir> --out <json> -q -j 6`
  - 결과(main 36c7ea3): 267개 항목, 760회 실행. spec 형식 오류 16건만 거부되고, 이전에 거부되던 모순 제약 케이스 4개도 이제 그려집니다.
    QA 재현 15개(`tests/corpus/qa/`)와 새 slide 예제가 포함됩니다. 태그 불일치는 0건입니다.
- **규칙 검사기 1단계:** `scripts/rules.py`는 보고 전용이라 엔진 draft를 바꾸지 않습니다.
  - 규칙: R-flow, R-rt, R-twin, R-label, R-fit, R-border
  - corpus의 `good`/`bad` 태그로 검사기 판정을 검증합니다.
- **사용자가 정한 기준:** 그림을 보고 정한 기준은 `rules-design.md` §6에 있습니다.
  - RT1 엄격: 허브의 모든 선이 연관된 RT만 허브 옆이어도 통과
  - RT2: 연관 선이 하나인 RT는 그 선에서 2S + sibling_gap 안
  - F5·L1의 직접 배치 면제와 모서리 판정
  - R-border를 tier 0으로
- **글자 크기:** 독자가 실제로 보는 크기로 판정합니다(`rules-design.md` §6).
  - slide: 16:9 슬라이드 pt 기준, 목표 10pt, 하한 8pt
  - document: 760px 본문 폭 px 기준, 목표 11px, 하한 9px
  - 목표보다 작으면 모든 글자를 같은 배율로 키워 최대 2회 다시 배치합니다(`text_scale: auto|off|<배율>`).
  - 그림이 나빠지거나 라벨·배지가 다른 선에 붙으면 원래 그림을 유지합니다.
  - 효과(corpus): slide 하한 미만 117→103, document 하한 미만 107→96.
    document 모드의 큰 그림(centralized-egress, tgw, bedrock-dx)은 원래 크기 그대로입니다.
    centralized-egress slide는 키워졌지만(5.14→6.65pt) 아직 하한 아래입니다.
- **리뷰:** 코드 리뷰는 Codex CLI(`codex exec`)가 맡고, 코드는 Claude Code가 씁니다.

## 남은 일 (순서대로)

1. **2단계: 엔진이 규칙 판정으로 후보를 고르기 (완료, 2026-11-09).**
   - spec과 티켓은 `docs/dev/step2/`에 있습니다. 01–10과 AZ twin 보완을 모두 병합했습니다. 최종 인수: [09 결과](step2/results/09-final-acceptance-and-step3-list.md).
     - main 36c7ea3 → 601099d: tier-0 201 → 160(R-flow 82→46, R-rt 94→90, R-border 17→15, R-label 2→0, R-twin 6→9는 의도한 반전 사례), 흐름 오독 차단 21 → 15(새 차단 0), worse는 사용자가 예외로 받은 gwlb slide 면적 2건뿐.
     - 남은 오독 차단 7개 QA(privatelink, false-junction, cache-label, dns-trunk, nat-route-table, order-14steps, three-az-writer)는 선 관통 규칙(계획 단계 4)의 시험 사례입니다.
   - 아래는 이전 중간 기록입니다.
   - corpus 결과 (main 36c7ea3 → main 6e3fb7a, 티켓 10 포함):
     - R-flow 82 → 46
     - R-rt 94 → 90
     - R-border 17 → 17 (변화 없음)
     - check 문제 389 → 379
     - 36c7ea3 대비 better 92 / same 668 / worse 0, 새 tier-0 위반 identity 0
     - 시간: 그림 하나 최대 2.76×, 최악 17.2초, corpus wall 126→110초(티켓 10의 캐시)
   - 2026-11-08 밤 팀장 결정 (사용자 확인 필요):
     - **뒤 단계의 보호는 임시 보호입니다** (티켓 03).
       - 규칙별 위반 개수가 늘면 버립니다.
       - "첫 렌더링부터 어떤 규칙도 늘면 안 됨"은 실패했습니다. 127개 사례가 나빠졌습니다.
       - "모든 라운드를 verdict로 비교"는 R-flow를 30개 줄였지만, check 문제가 44개 늘고 최악 시간이 5.9배가 되어 보류했습니다. 참고 브랜치는 `t03-verdict`입니다.
     - **잘림 check를 verdict의 첫 항목(tier 0급)으로 셉니다** (티켓 04). 해당 check는 LINE OFF CANVAS, OFF CANVAS, BADGE OFF CANVAS입니다.
     - **글자 축소 한도** (티켓 06). 결과 글자가 목표(slide 10pt, document 11px)보다 작으면서 기본 그림보다 10% 넘게 작은 후보는 고르지 않습니다. Q2의 "조금 작은"을 이렇게 해석했습니다.
     - **03 리뷰의 차단 2를 Q2를 근거로 기각했지만, 인수 판정에서 이 판단이 틀렸습니다.** hybrid-dns slide에서 F3가 다른 자리로 옮겨 갔고 글자가 6.26pt에서 5.65pt로 작아졌습니다. **티켓 10에서 고쳤습니다(2026-11-08, 사용자 승인 규칙).**
       - 새 자리의 tier-0 위반은 tier-0 개수가 엄격히 줄 때만 받아들입니다.
       - 뒤 단계(후보 안의 뒤 단계 포함)에서 목표 미만 글자를 1% 넘게 더 줄이는 변경도 tier-0 개수가 엄격히 줄 때만 받아들입니다. 후보 선택 자체에는 기존 한도(목표 미만이면서 기본 그림보다 10% 넘게 작으면 거부)를 그대로 씁니다.
   - 남은 문제:
     - R-border는 후보가 줄이지 못했습니다(17 그대로).
     - 대각선 쌍을 뒤집는 것만으로는 R-rt가 거의 줄지 않습니다. rt/three-b는 뒤집을 쌍이 없습니다.
     - 선이 아이콘을 관통하는 문제(qa NAT RT, three-az-writer)에는 아직 후보 규칙이 없습니다. 이 문제는 tier-0 rule이 아니라 check이기 때문입니다.
     - overlay 제목 겹침은 그대로입니다.
     - 노트 배경이 라벨을 가리는 문제는 검출되지 않습니다(아래 절).
   - 최종 인수 재판정(Codex, main 3946906, 이전 main 36c7ea3과 비교, 보고서는 개발 머신의 `~/.cache/skill-design/accept3/`):
     - 흐름을 잘못 읽게 만드는 차단은 QA 6→4, 8→6, 예제 0→0으로 합계 14→10입니다.
     - 새 결함은 1건입니다(hybrid-dns slide, 위 글머리 참고). 티켓 10 뒤 hybrid-dns는 36c7ea3 그림(6.26pt, VGW 옆 F3)으로 돌아왔습니다. 인수 재판정은 07 뒤에 다시 합니다.
2. **3단계: 경우별 휴리스틱 제거.**
   - 대상과 실험 결과는 [`step2/step3-list.md`](step2/step3-list.md)입니다(지금 제거 1, 선행 조건 뒤 제거 3, 유지 5).
   - 휴리스틱 하나당 커밋 하나로 지우고, 지울 때마다 corpus 판정과 검사 건수가 같거나 좋아야 합니다.
3. **R-border B2의 잔여 경로 개선.**
   - `b2-check`에서 공통 판정을 check_layout으로 옮겨 `LINE IN HEADER`로 보고하고,
     routing 장애물·공간 요구 제약을 feedback에 연결했습니다. corpus B2는 63→6건,
     기존 check 코드와 다른 규칙 위반 수는 동일하고 새 <10pt run은 없습니다.
   - 남은 입력: `flowcol/r3-xy-30`, `twin/sub`, `twin/three`의 slide/slide-no-title.
     고정 KMS와 새 테두리 충돌, ASG overlay 멤버십의 공간 제약이 남습니다.
   - 판정·변경 draft·검증·PNG·재사용 JSON은 [`b2-check.md`](b2-check.md)에 있습니다.
4. **저장소 전체 Codex 재리뷰(`CODE_REVIEW-2.md`).**
   - 첫 리뷰의 R1~R7은 모두 고쳤습니다.
   - 레이아웃 엔진 바깥 부분(export, PPTX, 아이콘, spec 로더, 문서)은 지금 바로 리뷰할 수 있습니다.
5. **overlay 제목 겹침(QA T4) 다시 하기.**
   - 브랜치 `overlay-title`(a2b59a9, 병합 안 함)은 동일·포함·부분 공유 overlay의 제목 띠를 쌓습니다.
     리뷰에서 처음 지적된 2건(선언 순서로 R-twin 대응이 어긋남, 부분 공유)은 고쳤습니다.
   - 그런데 수정이 새 차단을 만들었습니다. 재현은 한 subnet에 `a1@(a,1)`, `b1@(b,1)`, `b2@(b,2)`, `c3@(c,3)`,
     ASG `[a1,b1,b2]`, TG `[b2,c3]`, SG 전체, 모두 `header: below`, row 2 `min_gap_before: 200`입니다.
     이때 비멤버 B1이 TG 안에 들어갑니다.
   - 사례별 수정이 수렴하지 않는 모양이라 2단계(규칙 판정)와 함께 다룹니다.
     멤버십 검사(비멤버가 overlay 안에 들어감)를 rules.py에 먼저 넣어야 합니다.
   - 재현 spec은 둘입니다.
     - 원래 제목 겹침(동일 멤버 `web.*`): `tests/corpus/qa/t4-overlay-headers.layout.yaml`
     - 수정본이 만든 B1 포함 회귀: 위 입력이며, 출처는 개발 머신의 `~/.cache/skill-design/s5/rv-overlay-title-r2.md`입니다. corpus에는 아직 없습니다.
6. **글자 확대 비용 줄이기.**
   - 그림 하나 기준 중앙값은 1.29배입니다. 최악은 1.5초가 12.3초로 늘었습니다(`bench/engine2-pipeline` slide).
   - 확대 후보마다 feedback 전체를 다시 돌리기 때문입니다.
   - 확대를 포기한 이유와 목표 근처의 반올림 정체(nlb 10.69px)를 로그에 남깁니다.

7. **작은 문서 정리 (리뷰 백로그).**
   - `SKILL.md`의 "slide에는 spec이 없다"는 안내를 고치고, 예제 목록에 새 slide spec을 링크합니다.
     새 slide spec은 centralized-egress, nlb-mtls, serverless-order-pipeline-1/2, bedrock-dx-reference-architecture-1/2입니다.
   - L1 안내: `label_at: right`만 쓰면 그림은 그대로이고 보고만 사라집니다. 공간 확보와 실제 위치 확인을 먼저 안내합니다.
   - 제목 포함 PPTX의 최소 글자를 자동으로 검증합니다(nlb-mtls slide는 10.03pt로 여유가 0.03pt뿐입니다).

## 2026-11-07 인수 검토·QA에서 나온 문제 (막는 문제, 아직 안 고침)

예제 15개 인수 검토(Codex A·B·C)와 처음 쓰는 사용자 역할 QA 4명(T1 네트워크, T2 앱·데이터, T3 엔터프라이즈,
T4 한계 시험, 새 spec 16개 × document·slide)에서 나온 차단 결함 가운데 이번에 고치지 못한 것입니다.
재현 spec과 PNG는 개발 머신의 `~/.cache/skill-design/qa/T*/`(minimal/, repro-*.layout.yaml)에 있습니다.
가장 작은 재현 15개는 `tests/corpus/qa/`로 옮겼습니다(071c633). 문서 예제의 slide 글자 크기 결함에는 `bad R-fit` 태그를 달았습니다(bfe8cf7).
이 사례들이 2단계(규칙 판정으로 배치 고르기)의 시험 사례입니다.

- **선이 다른 노드의 아이콘·이름을 관통 (LINE OVER ICON/TEXT):**
  - 3 AZ 큰 그림에서 AZ 3 → DB 선이 AZ 2 서버를 지나갑니다(T4 large_3az). 축소본 three_az_writer_9nodes에서는
    Endpoint/Aurora reader를 관통합니다.
  - NAT trunk가 Route-Table 아이콘을 관통합니다(T3 nat-route-table).
  - DNS outbound가 inbound 아이콘을 관통합니다(T3 dns-trunk).
  - SSM trunk가 서비스 라벨을 관통합니다(T3 ssm-trunk).
  - PrivateLink S3 경로가 다른 endpoint를 관통합니다(T1 privatelink slide).
- **라벨·배지가 다른 선에 붙음 (R-flow F5):**
  - 복제 라벨이 SQL/요청 선에 더 가깝습니다(T2 repro-badge-replication, T3 cache-label).
  - DR 복제 배지가 NLB 선에 0px로 붙습니다(T1 multiregion-dr).
  - DLQ의 "5회 실패 후 이동" 라벨이 자기 선보다 다른 선에 더 가깝습니다(T4 shared_lane_5nodes).
- **접속점처럼 보이는 교차·겹침 (R-flow F1/F2/F3, LINE ON LINE):**
  - bend 옆 8–12px 교차가 있습니다(T3 원본 remote-access, hybrid-dns. 축소본에는 F3가 남지 않습니다).
  - 두 선이 같은 꺾임점을 씁니다(T2 attempts/data-lake.slide.v2. 축소본 repro-false-junction은 수직 구간 6px 겹침).
  - 241px 구간을 함께 씁니다(T4 order_14steps slide, F1).
  - DNS 제어선과 앱 선이 한 선처럼 이어집니다(T1 multiregion-dr slide).
- **규칙 위반이 있어도 `Layout OK` (해결, 42a877b):** 이제 마지막 줄에 남은 위반 수와 규칙 코드가 나옵니다.
  `SKILL.md`에는 규칙별로 spec에서 시도할 수단을 적었습니다. exit status는 그대로입니다.
- **컨테이너 포함 오류 (해결, 8533e44·207f80c):** 형제 컨테이너를 분리하는 제약을 넣었습니다.
  충돌은 거부하지 않고 완화하며, 이동량과 고정할 값을 경고로 알립니다. rules.py에 B3/B4 포함 검사를 넣었습니다.
- **overlay 제목 겹침:** 같은 멤버를 공유하는 overlay 3개의 제목이 겹칩니다(T4 overlay_headers).
  아직 남아 있습니다. 위 "남은 일" 5번을 봅니다.
- **선이 아래 AZ subnet 머리띠 관통:** T2 repro-alb-trunk-header의 slide는 797f782에서도 관통합니다.
  `LINE IN HEADER`와 `R-border B2`가 나오고 exit 1입니다. 재판정에서는 흐름이 읽혀 경미로 봤습니다.
  feedback 수리가 이 모양(AZ 템플릿 trunk 분기)을 아직 풀지 못합니다.
- **slide 글자 크기 (797f782 재판정):** 문서용 예제 spec을 `--mode slide`로 그리면 8pt 하한 아래로 남는 것이 있습니다.
  - serverless-order-pipeline 4.1pt, bedrock-dx 4.35pt, nfw 7.56pt, nlb-mtls 7.9pt, centralized-egress
  - alb(8.4pt)와 nlb(8.9pt)는 하한은 넘지만 10pt 목표에 못 미칩니다.
  - 따로 쓴 slide spec(`docs/examples/specs/slides/*`)은 모두 10pt 이상이고 통과합니다.
  - 남은 것은 자동 확대로 풀 수 있는 크기가 아니므로, spec 분할이나 slide 전용 배치가 필요합니다.
  - 2026-11-07 세션 5에서 문서 예제 4개에 slide spec을 만들었습니다(모두 10pt 이상, 규칙 위반 0).
    centralized-egress, nlb-mtls, serverless-order-pipeline(2장), bedrock-dx(2장)입니다.
    alb, nlb, nfw는 원래 slide spec이 있습니다.
  - 인수 재판정(main 797f782, 그림 20개): 차단 7건이고, 7건 모두 위 글자 크기입니다.
    범례 잘림(nlb-mtls, gwlb, tgw, bedrock-dx)은 모두 해소됐고, 이전에 통과한 그림 가운데 나빠진 것은 없습니다.
- **작성 안내 부족(처음 사용자):** multi-account 작성 패턴, CloudFront VPC origin → internal ALB 예제,
  DX+VPN+TGW 2개 RT 패턴, Route 53 Resolver inbound/outbound 아이콘 검색 결과 없음, F3/F5에 `fix:` 안내 없음,
  `rule:`의 펼친 edge 번호와 YAML `edges[n]` 번호가 다름, 범례 hop이 표시 이름 대신 node ID.

## 2026-11-08 개선 계획에서 나온 백로그

[`improve/plan.md`](improve/plan.md) 진행 중 나온 것입니다. 증거는 개발 머신의 `~/.cache/skill-design/improve/`에 있습니다.

- **AZ twin: 제목 해석 대신 spec에 명시 (1순위).** 제목에서 AZ 식별자를 찾는 방식은 리뷰마다 새 제목 변형에서 틀렸습니다(3라운드, 사용자 결정으로 e6fa151에서 멈춤). 남은 사례는 다음과 같습니다.
  - 오탐: `AZ (DR Zone: A)` / `AZ (DR Zone: B)`처럼 자기 식별자가 없는 제목에서 설명 속 `Zone: A`를 식별자로 봅니다.
  - 누락: 같은 SG가 3행을 감싸고 순서가 `[web, app, worker]` / `[app, worker, web]`처럼 돌아간 순열은 TWR이 나오지 않습니다.
  - 힌트 부족: overlay에 `span.rows`를 적은 spec은 힌트대로 `rows:`만 바꾸면 로드 오류가 납니다. span도 함께 바꾸라고 안내해야 합니다.
  - 중복: 부모 상자 쌍과 AZ 쌍이 함께 보고될 수 있습니다.
  - 근본 해결 후보: AZ 식별자 필드나 twin 지정 키를 spec에 두고, 제목 해석은 그 키가 없을 때만 씁니다.
- **검사기가 못 보는 예제 결함 3가지 (corpus에 미검출 재현으로 넣음).**
  - `qa/ex-gwlb-step2-beside-ec2`: HVH 대체 경로가 EC2 옆을 지나 GWLBe ⇄ EC2 연결처럼 읽힘. 선 관통 규칙(계획 단계 4)에서 다룹니다.
  - `qa/ex-gwlb-slide-arrowhead-on-border`: 노드로 들어가는 화살촉이 컨테이너 테두리 위에 놓임. R-border에 검사를 더해야 합니다.
  - `qa/ex-bedrock-dx-caption-bend`: 엔진이 대문자 캡션 폭을 ~14px 짧게 재서 선이 캡션 2px 옆에서 꺾임. 박스 아래 라벨의 soft run이 상자 테두리부터 재져 오른쪽 열을 밀어냄.
- **gwlb slide AZ 1 step 2 화살촉이 GWLBe subnet·AZ 아래 테두리에 걸침.** 이전 그림에도 있었고, spec으로 고치면 글자가 9.4pt로 줄어 두었습니다.
- **gwlb 문서 노트 2행에서 제목 "GWLBe ⇄ GWLB"가 설명 첫 줄에 거의 닿음.** 노트 칸 간격 문제입니다.
- **문서 예제의 작은 글자:** 760px 칼럼에서 bedrock-dx 6.0px, centralized-egress 5.1px, serverless 6.9px, tgw 7.8px, nfw 8.3px(하한 9px). 글자를 키울 때 아이콘도 함께 키우는 엔진 변경, 또는 그림 분할이 필요합니다.
- **5단계 QA(처음 쓰는 사용자 3명, 전후 비교)에서 나온 엔진 쪽 막힘.** 증거는 `~/.cache/skill-design/improve/stage5/qa-{before,after}/*/log.md`와 `qa-judge/*.md`에 있습니다.
  - **오버레이 그룹 선의 옵션이 무시됨 (가장 큰 막힘).** ECS service나 Aurora cluster 같은 overlay에서 나가거나 들어오는 선은 `trunk`, `shape`, `from_offset`, `to_offset`이 경고 없이 무시됩니다. 그래서 AZ마다 곧은 선이 따로 그려지고 "AZ 1 태스크 → writer"처럼 잘못 읽힙니다. cf-vpc-origin QA의 막힘 7곳 중 4곳이 이 원인입니다.
  - **document 글자 하한(760px 칼럼에서 11px).** 변경 전 QA 3/3과 배포된 예제(alb, nfw, centralized-egress, bedrock-dx)가 통과하지 못했습니다. 템플릿은 통과하지만 여유가 작아서, 라벨 하나만 길어도 떨어집니다. subnet 상자를 넣으면 통과하지 못하는 구성도 있습니다. 엔진이 폭을 줄이거나 그림을 나누는 일, 아이콘과 글자 비율을 함께 바꾸는 일이 필요합니다.
  - **번호 배지가 선 아래에 붙음.** quick reference는 선 위 4px를 요구하지만, QA 3건에서 배지가 선 아래에 붙었습니다. 라벨과 겹치지 않을 때 위로 올리지 않습니다.
  - **검사기가 못 보는 오독.** 선 라벨이 RT 캡션 바로 밑에 붙어 캡션의 세 번째 줄처럼 읽혔습니다(dx-vpn-tgw slide, "VPN attachment"). 라벨-캡션 근접 검사가 필요하고, 축소 재현을 corpus에 넣어야 합니다.
  - **slide 노트 4줄이 경고만 나고 막히지 않음.** 경고 문구는 해당 없는 "route line"을 말합니다.
  - **`text_scale: auto`가 멈춘 이유를 출력하지 않음.** 넓은 캔버스에서 두 번째에 멈추고, pane을 좁혀도 1.18 대신 1.08을 고릅니다.
  - **slide가 들어가지 않는데도 pane을 고름.** 1115px로, 한도 1108px를 넘습니다. 세로가 넘칠 때 SLIDE TOO SMALL 안내는 AZ 접기를 말하지 않습니다.
  - **`--explain` 폭 이유의 순서.** `pad 16 sna.1 ⊃ node ec2a.1`에서 상자 이름이 노드보다 먼저 나와, 서브넷 제목이 폭을 정한다고 읽힙니다. 실제 원인은 EC2 sub-caption이었습니다.
  - **plain-line 노트·범례에서 hop과 설명이 공백 하나로 붙음.** 지금은 문서에 콜론이나 괄호로 피하는 방법만 적었습니다.
- **고칠 값 안내의 남은 일 (5단계 s5-hints에서 나옴).**
  - F3: trunk나 `.*`로 여러 번 그려지는 선은 값 대신 "no value"와 이유만 나옵니다(merge-v3az, hybrid-dns, sgw-ret, privatelink).
  - F5: t3-cache-label slide에서 안내를 적용하면 그 F5는 풀리지만, selection이 다른 후보를 골라 다른 선의 F5가 다시 생깁니다.
  - `min_gap_before`: QA에서 387을 적용하면 다음 실행이 419를 요구했습니다. 이제 `text_scale` 고정을 함께 안내하지만, 원인 진단은 아직 부족합니다.
  - F4 후보 검증은 F4만 봅니다. QA multi-account의 `rtsp.dy: -73`은 F4를 풀지만 RT1을 새로 만들고, 대안 `dy: 36`은 깨끗합니다. 다른 규칙이 늘어나는지도 보고 값을 골라야 합니다.
  - `note: place: lines`로 바꾸면 폭은 풀리지만 높이가 늘어 글자가 작아집니다(9.9pt → 9.3pt). 안내에 이 영향을 적어야 합니다.
  - 다중 인스턴스 F5·L1에 구체적인 다음 행동(spec 줄 나누기 등)이 필요합니다.
- **표시 이름: 메시지를 만들 때부터 이름을 넣기 (5단계 s5-names에서 나옴).** 지금은 출력할 때 `node:`/`group:`/`edge:` 토큰만 이름으로 바꿉니다. 그래서 다음이 남아 있습니다.
  - 이유 문장 속 spec id: `landed on box cloud`, `flow pitch 100 acm ↓ cw`, TW 측정 이름 `(sdb)`, 로드 단계 SpecError.
  - 라벨 글자에 `node:id` 형식이 들어 있고 아포스트로피 때문에 큰따옴표로 출력되면, `--explain`에서 그 라벨 문구가 이름으로 바뀝니다(Codex 3차 리뷰 재현: `label: "node:margin's call"`).
  - 정규식으로 본문 id를 바꾸는 방식은 spec 식과 라벨을 망가뜨려서 사용자 결정으로 뺐습니다.
- **선 관통 티켓 02의 남은 일.**
  - v-fork slide: 통로 넓히기 후 위쪽 NAT→IGW 선이 NAT의 `10.0.0.0/8 → 방화벽` 캡션 아래에서 나와 어느 선인지 헷갈림(PNG 판정 better, 새 결함 1건).
  - 선택 로그: 새 channel 후보가 채택돼도 `candidate 0`으로 표시됨. 후보 수와 번호를 로그에 반영해야 합니다.
  - privatelink slide 2 mode의 F6 4건은 작성자가 지정한 경로라 `try:` 안내만 나옵니다.
  - 기존 수제 SVG 단위 테스트를 `check()` seam으로 옮기기.
  - 티켓 03 뒤 남은 F6: nat-route-table rt.2(2 mode)와 three-az-writer slide 2 mode의 11건, 합 13건. 선이 돌아갈 빈 통로가 없으므로 통로 자리를 만드는 geometry 이동이 필요합니다. merge-vfan과 sgw-ret의 관통도 남아 있습니다.
  - nat-route-table slide-no-title의 작은 결함 2건: AZ1 outbound 응답선이 이름 아래에 붙고, VGW 옆 점선 stem의 일부가 실선처럼 보입니다.
  - HVHV 세로 우회와 여러 작성자 배치 필드 보존에 대한 엔진 테스트 보강.
- **5단계 템플릿 수정(s5-tpl2)에서 나온 남은 일.**
  - ~~tgw 예제의 VPN을 Region 안으로~~: 사용자 결정(2026-11-10)으로 취소. Site-to-Site VPN은 Cloud 밖에 그립니다. 거꾸로 DX 템플릿을 Cloud 밖으로 되돌리는 일은 [engine-blockers 티켓 04](engine-blockers/tickets/04-vpn-outside-cloud.md)입니다.
  - ~~`LINE OVER TEXT` 경고에는 시도할 값(`try:`)이 없습니다~~: engine-blockers 티켓 03에서 해결. 다시 그려 확인한 값을 내고, 없으면 `no value: <이유>`를 냅니다.
  - ~~dx-vpn-tgw 문서 spec을 slide로 돌리면 shape 거부 경고 3건(HV/VH → HVH)이 나옵니다~~: engine-blockers 티켓 04(VPN을 Cloud 밖 Direct Connect 열로) 뒤 해소. slide 제목 있음·없음 모두 경고 0건, `Layout OK`입니다. slide에는 여전히 글자가 더 큰 `-slide` 쌍을 권합니다.
  - cloudfront-vpc-origin: 빈 ALB subnet 공간이 크고 ALB와 두 subnet의 관계가 암시적입니다(Codex 판정 minor).
  - dx-vpn-tgw 판정 minor: attachment 선 두 개가 같은 높이로 나란히 지나 잠깐 한 줄처럼 보이고, 아래쪽 선이 TGW 아이콘이 아니라 라벨 아래에서 끝납니다.
- **큰 배율에서 단계 번호가 선 아래로 가는 문제 (engine-blockers 티켓 02, 버림 2026-11-10).** `text_scale`이 크면 그룹 제목이 선 위 자리를 막아 번호가 선 아래로 갑니다(multi-account 템플릿 번호 3, QA r07 번호 3·4). 시도 결과와 막힌 이유는 [결과 문서](engine-blockers/results/02-badge-above-line.md)에 있습니다. 다시 할 때 풀어야 할 것은 다음과 같습니다.
  - 그룹별 배지 자리(막힌 그룹과 twin만)는 효과가 있었습니다. Codex 그림 판정 46쌍 중 30쌍이 나아졌습니다.
  - 배지 자리 때문에 바뀌는 자동 배율 단계 선택: 글자 크기를 지키면 tier-0 비용이 오르고(`bench/latest3-egress` slide-no-title 297→516), 비용을 지키면 글자가 작아집니다(7개 그림, 최대 0.8px). 어느 쪽을 우선할지 기준부터 정해야 합니다.
  - `rt/hub` document: 배지 자리를 넣으면 VPC B→Hub 선이 VPC A subnet 안을 지나갑니다. 다른 그룹을 관통하는 선을 검사기가 잡지 못합니다.
  - 배지 경고에 막은 테두리 이름 대기, F6 channel 폭 정수 올림(소수 폭에서 생기는 LINE HUGS BORDER)은 따로 떼어 가져올 수 있습니다.
- **gwlb slide의 corpus worse 2건은 면적만 늘어난 것(+5.7%)으로 사용자가 예외로 받았습니다.** 화살촉-테두리 검사가 생기면 다시 판정합니다.

## 2026-12-16 v1.1.0에서 넘긴 일

- **hub-symmetry 02**: 힌트가 있는 선(`bend_x`, `from_offset`)이 대칭 짝 옆에 있을 때 겹침을 놓치고, 되돌아간 짝에 원래 모양의 공간이 없다. → `docs/dev/hub-symmetry/tickets/02-pair-vs-hinted-lines.md`
- **center-in-box 02**: slide에서 feedback widening 때문에 가운데 정렬이 막힌다. 그 밖에 남은 문제가 세 가지 있다. 테두리 노드의 배지 여백, 검사 문제를 종류가 아니라 개수로 비교하는 문제, 확인 리뷰의 P2 세 건(선언 순서가 남은 경우, overlay 패딩)이다. → `docs/dev/center-in-box/tickets/02-slide-feedback-widening.md`
- **지침 문서**: diagram_guide의 trunk 통로 절과 "Slide vertical budget"에 남은 1108px·540px는 12px 글자를 전제로 한 계획값이다. 글자가 커지면 같은 종류의 지적이 다시 나올 수 있다.

## 알려진 문제 (막는 문제 아님)

- **svg2pptx / export**
  - `stroke-width="1e-320"`인 점선은 overflow가 나고 출력이 일부만 남습니다.
  - polyline만 있는 슬라이드는 그룹 크기가 0으로 기록됩니다.
  - viewBox에 NaN이 들어가도 그대로 받습니다.
  - render_pptx 미리보기 파일이 입력 덱의 하드 링크이면 덱을 덮어씁니다.
  - 쓰는 도중 I/O가 실패하면 그 파일은 일부만 써진 채 남습니다(평범한 `open()`과 같은 동작).
- **rules.py**
  - owner map을 `collect()`의 `own`과 따로 만듭니다.
  - 0.5px 허용값이 두 곳에 정의돼 있습니다.
  - check_layout의 비공개 함수 `_head_at`을 씁니다.
  - `for:`가 없는 RT는 판정하지 않습니다.
  - 설계 문서 L2의 "once each"에 `step_each` 예외를 적어야 합니다.
  - F5의 여유 4px 경계 사례가 있습니다(engine3/latest3-pipeline).
- **overlay 분할**
  - 상자를 나눌지 미리 시험하는 계산 때문에 로드가 느려집니다(20개 분할 시 약 1.5초).
  - 나뉜 상자에서 header 경고가 두 번 나올 수 있습니다.
- **xy 완화**
  - r3-xy-30 문서 모드에서 KMS를 Cloud 위 바깥에 두어 약 94px의 빈 띠가 생깁니다.
  - 빈 트랙 규칙 때문에 `on:` 노드가 있는 슬라이드가 16px 넓어집니다.
- **거부 메시지:** 원인을 짚는 힌트가 부족합니다.
  - overlay 멤버가 VPC 안과 밖에 나뉜 경우
  - "테두리에 걸치려면 `in:`을 빼라"
- **문서:** `layout_spec.md`의 hub 설명이 동작과 다릅니다. 선이 닿지 않는 박스는 오류가 아니라 hub None입니다.
- **corpus 범위:** `slide-fit/nfw-s2`, `slide-fit/nfw-t3`, `slides/nfw-reference-architecture`는 `good R-fit`을 slide에만
  적용하려고 `modes`를 slide로 줄였습니다(071c633, 태그 불일치는 해소). 그래서 document 모드 run 3개(R-rt, R-label 검사)가 빠졌습니다.
  `good`에 모드별 map을 지원하면 document run을 되살릴 수 있습니다.
- **범례(note):** 줄바꿈이 홉 이름(`GWLBe → EC2` 등) 가운데서 일어날 수 있습니다.
- **글자 확대 기록:** `w4-text-fit-validation.md`의 수치는 88872ab 기준입니다. 병합 후 수치는 위 "지금 상태"에 있습니다.

## 뒤에 그린 불투명 배경의 라벨 가림

- 재현: `tests/corpus/rt/gw-ret.layout.yaml`, document. `edge:9:label`의 `응답`
  baseline y=671 뒤에 노트 배경이 x=16, y=668, w=1187, h=116으로 그려져 글자의 일부를 가린다.
  같은 `edge:9` 반환선의 y=680 수평 구간도 이 배경 아래에 가려진다.
- `check_layout.collect`는 이 stroke 있는 rect의 테두리만 segment로 수집한다.
  `LINE OVER TEXT`는 테두리 교차 1건을 보고하지만, 채워진 배경의 부분 가림과 paint order를
  별도 문제로 판정하지 않는다. F5/L1도 가려지기 전의 text box와 연결선 거리/방향을 사용한다.
  그래서 이 가림은 canvas clipping count에 들어가지 않는다.
- 후속 작업: 뒤에 그린 opaque fill이 앞선 라벨/배지 글자나 연결선을 일부 또는 전부 가리는 check를 추가하고
  후보 verdict에 연결한다. 이번 티켓은 검사를 바꾸지 않았다.
  `tests/test_select.py::test_gw_ret_response_label_is_not_covered_by_note_background`를 strict xfail로 보존했다.
