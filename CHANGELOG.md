# Changelog

이 스킬의 버전은 [SemVer](https://semver.org/lang/ko/)를 따릅니다. 현재 버전은 `SKILL.md` frontmatter의 `metadata.version`에 적고, 릴리스 커밋에는 `vX.Y.Z` 태그를 붙입니다. 올리는 기준과 절차는 `CLAUDE.md`의 "Versioning"에 있습니다.

- **MAJOR:** 기존 spec이 더는 그대로 그려지지 않는 변경입니다(키 삭제, 키 의미 변경, 출력 형식 변경).
- **MINOR:** 기존 spec은 그대로 받지만 그림이나 지침이 달라지는 변경입니다(새 라우팅·배치 규칙, 새 spec 키, 새 템플릿, 지침 규칙 변경).
- **PATCH:** 그림의 뜻을 바꾸지 않는 버그 수정, 문구 정리, 테스트·corpus 보강입니다.

## [1.1.0] - 2026-12-16

### 바뀐 그림
- **허브 선 대칭(rule 7).** 한 노드에서 위쪽이나 아래쪽으로 나가는 대각선 선이 왼쪽과 오른쪽에 모두 있으면, 선들을 거울상으로 그립니다. 허브에서 나가는 선은 VH, 들어오는 선은 HV이고, 허브의 위·아래 면 가운데에서 ±10px 포트를 씁니다. 화살표가 있는 선에도 적용됩니다. 작성자 힌트가 있는 선과 trunk 선은 제외하고, 깨끗하게 그려지지 않으면 짝 전체가 원래 모양으로 돌아갑니다. (`docs/dev/hub-symmetry/`)
- **상자 안 가운데 정렬.** 헤더(제목, CIDR)나 `min_w`/`min_h` 때문에 상자가 내용물보다 넓거나 높으면, 남는 폭을 양쪽에 나눠 내용물을 가운데에 둡니다. 엔진이 고른 그림을 한 번 더 그리는 방식이고, 다시 그린 그림이 규칙·글자 크기·캔버스 면에서 나쁘면 원래 그림을 둡니다. (`docs/dev/center-in-box/`)

### 지침
- **번호 단계의 Z 순서.** 단계 배지가 한 흐름을 매기면 1, 2, 3…이 왼쪽 → 오른쪽, 다음 줄 순서(Z)로 읽히게 노드를 배치합니다. 가운데 허브가 있으면 스포크가 단계 순서대로 왼쪽 위 → 오른쪽 위 → 왼쪽 아래 → 오른쪽 아래를 차지합니다. 온프레미스 위치, 우회 분기 정렬, 별개 흐름이 이 규칙보다 앞섭니다.
- **지침 사이의 충돌 정리.** 독립 점검에서 나온 지침 충돌 29건을 고쳤습니다. 규칙마다 정의를 한 곳에 두고, 체크리스트와 빠른 참조는 그곳을 가리키게 바꿨습니다. 주요 정리는 다음과 같습니다.
  - 슬라이드 8pt 예외의 납품 조건을 하나로 정했습니다.
  - 좌→우 흐름 규칙은 한 행 안에 적용합니다.
  - 내부 LB는 서브넷 소속을 열로 나타냅니다.
  - IGW 정렬은 인바운드 경로에만 적용합니다.
  - DX·VPN 간격, 범례 위치, 슬라이드 패딩, AZ 접기, 경로 약어의 조건을 정리했습니다.
- `templates/multi-account-egress.layout.yaml`: 4번 범례 홉을 배지가 있는 선(`IGW → Internet`)에 맞췄습니다.

### 남은 일
- `docs/dev/hub-symmetry/tickets/02-pair-vs-hinted-lines.md`
- `docs/dev/center-in-box/tickets/02-slide-feedback-widening.md`

## [1.0.0] - 2026-12-16

버전 관리를 시작하기 전까지의 상태입니다(커밋 `e41acb4`, 2026-10-19부터 커밋 314개). 공식 AWS Architecture Icons로 그리는 레이아웃 엔진(spec → draft SVG → SVG/PNG/PPTX)이 들어 있습니다. 이 엔진에는 규칙 검사(R-flow, R-label, R-fit, R-rt, R-border, R-twin), 회귀 corpus, 시작 템플릿과 예시, 슬라이드 모드가 포함됩니다.

[1.1.0]: https://github.com/conft2k/skill-aws-arch-diagram/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/conft2k/skill-aws-arch-diagram/tree/v1.0.0
