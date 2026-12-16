# skill-aws-arch-diagram

> English: [README.en.md](README.en.md)

개인이 만든 비공식 [Claude Code](https://claude.com/claude-code) skill입니다. AWS가 공개하는
[AWS Architecture Icons](https://aws.amazon.com/architecture/icons/)를 써서 AWS 아키텍처 구성도를
그립니다. 손으로 흉내 낸 아이콘이나 텍스트 박스 대신 실제 서비스·리소스·그룹 아이콘을 쓰고,
레이아웃 하나로 **SVG**, **PNG**, 편집 가능한 **PowerPoint 덱**을 원하는 조합으로 만듭니다.

AWS가 만들거나 보증한 도구가 아닙니다. 아이콘은 AWS 소유이며 설치할 때 AWS에서 직접
받습니다([라이선스](#라이선스) 참고).

![출력 예: AWS Cloud > Region > VPC > 두 AZ, VPC 경계 위의 IGW, AZ 사이의 ALB 하나, 두 AZ에 걸친 ASG · target group과 AZ별 EC2](docs/example.png)

지키는 규칙:

- 모든 서비스와 **모든 네트워킹 리소스**(Internet gateway, NAT gateway, VPC 엔드포인트,
  라우팅 테이블, 로드 밸런서)를 공식 아이콘으로 그립니다. Site-to-Site VPN, TGW peering 같은
  연결도 아이콘으로 그리고, 연결선 라벨에는 프로토콜만 씁니다. 아이콘은 기억에 의존하지 않고
  설치할 때 AWS에서 받은 공식 아이콘 패키지에서 이름으로 찾습니다.
- AWS의 중첩 규칙(AWS Cloud > Region > VPC > 서브넷)을 따르고, 그룹 테두리 색과 점선
  모양은 공식 패키지와 PowerPoint 툴킷에서 가져옵니다. 아이콘이 없는 그룹(Availability
  Zone, 보안 그룹)도 포함합니다.
- 모든 노드의 아이콘 크기는 하나로 통일합니다. Internet gateway와 가상 프라이빗 게이트웨이는
  VPC 경계선 위 가운데에 두고, 아이콘과 라벨 뒤의 경계선은 가립니다.
- 트래픽은 왼쪽에서 오른쪽으로 흐릅니다(티어는 열, AZ는 행). ALB/NLB/GWLB는 AZ에 걸친
  노드 하나로 그리고, AZ별 리소스는 AZ마다 그립니다. 경로가 돌아가면 단계 번호를 붙입니다.
- 공식 그룹 스타일(직각 모서리), 내용에 맞춘 컨테이너, 읽기 쉬운 12px/10px 글자를 씁니다.
- 초안은 PowerPoint 도형과 1:1로 대응하는 SVG 부분 집합(rect, image, text, line,
  polyline, circle)으로 그리고, 내보내기 전에 선이 라벨이나 아이콘을 지나가는지 검사합니다.
- `export.py`는 원하는 형식을 조합해 씁니다: 모든 아이콘을 base64로 넣은 SVG, PNG,
  그리고 컨테이너·연결선·라벨은 PowerPoint 도형이고 아이콘은 공식 SVG인 16:9 덱입니다.
  슬라이드 글자는 10pt 이상으로 유지합니다(피할 수 없을 때만 8pt까지).

## 참조 예제

[`docs/examples/`](docs/examples/)에 이 skill로 그린 완성 구성도(SVG + PNG)가 있고, 새 구성도의
시작 레이아웃으로 씁니다. [`reference-architectures.pptx`](docs/examples/reference-architectures.pptx)에는
앞의 다섯 개가 슬라이드로 들어 있습니다. 슬라이드에는 16:9에 맞게 다시 배치한 판을 썼고(글자는 10pt 이상),
그 SVG와 슬라이드별 렌더는 [`docs/examples/slides/`](docs/examples/slides/)에 있습니다.

| NLB | ALB |
|---|---|
| ![NLB 참조 아키텍처](docs/examples/nlb-reference-architecture.png) | ![ALB 참조 아키텍처](docs/examples/alb-reference-architecture.png) |
| 인터넷 대상 NLB, TLS 리스너, 두 AZ에 걸친 ASG 대상 그룹 | 3-tier: AWS WAF를 붙인 ALB, 앱 ASG, RDS Multi-AZ |

| GWLB | Transit Gateway |
|---|---|
| ![GWLB 참조 아키텍처](docs/examples/gwlb-reference-architecture.png) | ![Transit Gateway 참조 아키텍처](docs/examples/tgw-reference-architecture.png) |
| 분산 검사: AZ별 GWLBe, 보안 VPC의 GWLB 하나와 방화벽 ASG | 리전 간 TGW peering(peering connection 아이콘)으로 연결한 두 리전의 hub and spoke, 인터넷을 거치는 Site-to-Site VPN으로 온프레미스 연결. attachment 종류 라벨, TGW별 라우팅 테이블 노드, 온프레미스 → DR VPC 흐름을 attachment 선 위 번호로 표시 |

| AWS Network Firewall | NLB mTLS |
|---|---|
| ![AWS Network Firewall 중앙 집중형 참조 아키텍처](docs/examples/nfw-reference-architecture.png) | ![NLB mTLS 참조 아키텍처](docs/examples/nlb-mtls-reference-architecture.png) |
| 중앙 검사: Transit Gateway의 Spoke RT · Firewall RT, AZ별 방화벽 엔드포인트를 둔 검사 VPC 하나에서 VPC 간 트래픽과 NAT를 거친 인터넷 이그레스를 함께 검사 | 클라이언트 인증서 검증: S3의 CA 번들·CRL로 만든 ELB 신뢰 저장소를 :443 리스너에 연결하고, AZ별 EC2로 포크. 단계 범례를 왼쪽 패널에 둔 가로형 레이아웃 |

| Bedrock over Direct Connect | 서버리스 주문 파이프라인 |
|---|---|
| ![Direct Connect 전용 VIF로 Bedrock을 사설 호출하는 참조 아키텍처](docs/examples/bedrock-dx-reference-architecture.png) | ![레인으로 접은 서버리스 이벤트 기반 주문 파이프라인](docs/examples/serverless-order-pipeline.png) |
| 온프레미스의 Claude Code가 DX 전용 VIF → Direct Connect gateway → VGW → bedrock-runtime · bedrock · sts 인터페이스 엔드포인트로 Bedrock을 사설 호출. Route 53 Resolver inbound로 이름 해석, 서울은 global 교차 리전 추론, 같은 DX gateway의 두 번째 리전 엔드포인트, 인터넷을 거치는 aws sso login 구간까지 단계별로 표시 | 긴 파이프라인을 레인으로 접은 예: 요청 레인(CloudFront · AWS WAF → API Gateway(Cognito authorizer) → Lambda → DynamoDB → Streams → Pipes → 이벤트 버스, 기본 동작은 OAC로 S3 정적 웹 오리진), 규칙에서 갈라지는 분석 레인(SQS → Lambda → Data Firehose → S3)과 처리 레인(Step Functions → 결제 Lambda · SNS → 구독 Lambda → SES, 두 AZ VPC의 재고 Lambda → RDS Proxy(IAM 인증) → Aurora PostgreSQL, Secrets Manager 인터페이스 엔드포인트). 주문 → 결제 → 재고 예약 → 메일 흐름을 단계 번호로 표시 |

| 중앙 집중형 이그레스 | Cloud WAN service insertion |
|---|---|
| ![Security VPC를 거치는 중앙 집중형 이그레스 참조 아키텍처](docs/examples/centralized-egress.png) | ![두 리전의 Inspection VPC를 NFG로 거치는 Cloud WAN service insertion](docs/examples/cloudwan-service-insertion.png) |
| 똑같이 그린 App VPC A · B(AZ별 App 서브넷 EC2 → TGW 서브넷 TGW ENI, IGW 없음)의 인터넷행 트래픽이 Transit Gateway를 거쳐 Security VPC의 AZ별 TGW ENI → 방화벽 엔드포인트(AWS Network Firewall 하나) → NAT 게이트웨이 → IGW로 나가는 구성. Spoke RT는 spoke attachment 옆에, Firewall RT는 Security VPC attachment(appliance mode) 옆에 두고, App VPC A의 EC2 → 인터넷 흐름을 단계 번호로 표시 | us-east-1 · eu-west-1에 production · development 세그먼트와 inspection NFG, 리전마다 Cloud WAN ENI → Network Firewall → NAT → IGW가 있는 Inspection VPC. 세그먼트 간 트래픽은 send-via(dual-hop)로 양쪽 리전에서, 인터넷행은 send-to로 같은 리전에서 검사. 두 흐름(us Production → eu Development, eu Development → 인터넷)을 한 장에 번호로 표시 |

## 설치

macOS와 Linux를 지원합니다.

### macOS

[Homebrew](https://brew.sh)가 있으면 명령 세 줄로 끝납니다.

```bash
brew install uv cairo && brew install --cask font-noto-sans-cjk-kr
git clone https://github.com/conft2k/skill-aws-arch-diagram ~/.claude/skills/skill-aws-arch-diagram
python3 ~/.claude/skills/skill-aws-arch-diagram/scripts/fetch_icons.py
```

첫 줄이 uv, cairo, 한국어 글꼴을 설치하고, 나머지 두 줄이 skill을 설치하고 아이콘을 받습니다.
git과 python3는 Homebrew를 설치할 때 함께 들어옵니다. Apple Silicon의 `/opt/homebrew/lib`에
있는 cairo는 스크립트가 알아서 찾으므로 셸 설정은 필요 없습니다.

### Linux

```bash
# Amazon Linux / Fedora
sudo dnf install -y git python3 cairo google-noto-sans-cjk-ttc-fonts
# Debian / Ubuntu
sudo apt install -y git python3 libcairo2 fonts-noto-cjk

curl -LsSf https://astral.sh/uv/install.sh | sh && source $HOME/.local/bin/env
git clone https://github.com/conft2k/skill-aws-arch-diagram ~/.claude/skills/skill-aws-arch-diagram
python3 ~/.claude/skills/skill-aws-arch-diagram/scripts/fetch_icons.py
```

### 설치 후

- Claude Code는 skill 폴더를 실시간으로 감시하므로 재시작할 필요가 없습니다. 단 세션을
  시작할 때 `~/.claude/skills/` 폴더 자체가 없었다면 `/reload-skills`를 한 번 실행합니다.
  이제 "AWS 아키텍처 그려줘", "이 구성도를 PPT 장표로 만들어줘", "draw the AWS architecture
  for …" 같은 요청에서 skill이 동작합니다.
- 한 프로젝트에서만 쓰려면 그 프로젝트의 `.claude/skills/skill-aws-arch-diagram`에 clone합니다.
  다른 곳에 clone하고 심볼릭 링크를 걸어도 됩니다.
- **버전 확인**: 지금 쓰는 버전은 `SKILL.md` 맨 위의 `metadata.version`에 있고, 바뀐 내용은 [CHANGELOG.md](CHANGELOG.md)에 있습니다.
- **업데이트**: `git -C ~/.claude/skills/skill-aws-arch-diagram pull`
- **버전 고정**: 먼저 `git -C ~/.claude/skills/skill-aws-arch-diagram fetch --tags`로 릴리스 태그를 받아 옵니다(받아 온 태그에 없는 버전은 고정할 수 없습니다). 그다음 `git -C ~/.claude/skills/skill-aws-arch-diagram checkout v1.1.0`을 실행합니다. 최신으로 돌아오려면 `git -C ~/.claude/skills/skill-aws-arch-diagram checkout main` 뒤에 `git -C ~/.claude/skills/skill-aws-arch-diagram pull`을 실행합니다.
- **제거**: `rm -rf ~/.claude/skills/skill-aws-arch-diagram`

### 자세히

- **필요한 것**: git, Python 3.9 이상, [uv](https://docs.astral.sh/uv/), cairo, 한국어 글꼴
  (Noto Sans CJK KR 또는 Pretendard). 내보내기는 `uv run --with python-pptx --with cairosvg`로
  실행하므로 Python 패키지를 전역 설치하지 않습니다. cairo는 PNG와 슬라이드 미리보기에, 한국어
  글꼴은 PNG의 한국어 라벨에 씁니다(없으면 한국어 라벨이 빠집니다).
- **아이콘**: AWS 아이콘은 이 저장소에 들어 있지 않습니다. `fetch_icons.py`가 AWS에서 공식
  패키지(약 14MB, URL과 SHA-256 고정)를 받아 `assets/icons.json`을 만듭니다. 이 단계를 건너뛰면
  Claude가 처음 그릴 때 받는데, 샌드박스가 네트워크나 skill 폴더 쓰기를 막으면 실패하므로 설치할
  때 실행해 둡니다. `icons.json`은 git이 추적하지 않아 업데이트해도 남고, 고정 패키지가 바뀐
  버전이면 다음 실행 때 다시 만듭니다.
- **네트워크가 없는 환경**: 아래 고정 URL에서 zip을 받아 옮긴 뒤 `--zip`으로 만듭니다. AWS 아이콘
  페이지의 최신 패키지는 SHA-256이 달라 쓸 수 없습니다.

  ```bash
  # https://d1.awsstatic.com/onedam/marketing-channels/website/public/shared/architecture-icon-release/Icon-package_07312026.5846e92413caa21490223536cc97f1269e44fa92.zip
  python3 ~/.claude/skills/skill-aws-arch-diagram/scripts/fetch_icons.py --zip Icon-package_07312026.zip
  ```
- **덱**: PowerPoint 2016 이상 / Microsoft 365에서 SVG 아이콘을 벡터로 그리고, 그보다 오래된
  뷰어는 함께 넣은 PNG를 보여 줍니다. 슬라이드 글꼴은 기본이 Arial과 맑은 고딕이며 `--font` /
  `--ea-font`로 바꿀 수 있습니다.

## 동작 구조

![동작 구조: 사용자 요청 → Claude Code가 spec 작성 → Trellis(spec 읽기, 좌표 풀이, 노트, 연결선, 검사, 규칙 판정) → export.py로 SVG·PNG·PPTX](docs/how-it-works.png)

새 구성도를 그리는 흐름입니다. 이미 있는 구성도를 고치거나 변환할 때는 spec 없이 SVG 초안을 직접
고칩니다(SKILL.md의 draft 경로).

1. Claude가 SKILL.md 순서대로 요청을 읽고, 가장 가까운 예제 spec과 아이콘 이름을 찾아 레이아웃
   spec을 씁니다. spec에는 좌표가 없고 열·행 이름, 컨테이너, 노드, 연결선, 노트만 있습니다.
2. 레이아웃 엔진 Trellis가 연결선 경로에 필요한 공간을 넣어 모든 좌표를 계산하고, 노트를 놓은 뒤
   연결선을 그려 초안 SVG를 만듭니다. 같은 프로세스에서 `check_layout`과 규칙 검사기(`rules.py`)로
   판정해, 문제가 남으면 간격이나 경로를 바꿔 다시 풀고, 배치를 조금씩 바꾼 후보 그림 중 규칙을 가장
   잘 지킨 그림을 고릅니다.
3. 남은 문제마다 원인이 된 spec 항목(`spec:`)과 시도할 변경(`try:`)이 돌아오고, 남은 규칙 위반은
   요약 끝에 나옵니다. Claude가 spec을 고쳐 다시 돌립니다.
4. `Layout OK`이고 규칙 위반이 없으면 `export.py`가 SVG, PNG, PPTX를 만들고, Claude가 PNG를 보고
   마지막으로 확인합니다.

## 구성

```
SKILL.md                     skill 본문: 그림의 목적과 완료 기준, 작업 순서, 하지 말 것
references/starting_points.md  템플릿과 예시 spec 고르기
references/text_fit.md       글자 크기(R-fit), 조정 예산, next: 줄의 뜻
references/draft_path.md     draft 경로(기존 그림 고치기, 엔진이 못 그리는 그림)
references/output.md         export 형식, 출력 규칙, 파일 목록, 아이콘 세트 갱신
references/diagram_guide.md  AWS 시각 문법, 그룹 색, VPC 리소스 표, 초안 문법과 골격,
                             레이아웃·글자 크기·글꼴 규칙
references/layout_spec.md    레이아웃 spec(`*.layout.yaml`) 형식
assets/icons.json            아이콘 857개를 담은 JSON 번들 (세트: service, resource,
                             group, category); 설치할 때(건너뛰면 처음 쓸 때) 만들며
                             커밋하지 않음
templates/                   처음 쓰는 사용자가 복사해 고치는 starter spec 3개(multi-account,
                             DX + VPN + TGW, CloudFront VPC origin); 문서·슬라이드 모두 규칙 통과,
                             DX + VPN + TGW에는 슬라이드를 더 깔끔하게 그리는 슬라이드 전용 쌍이 더 있음
docs/examples/specs/         참조 예제마다 하나인 레이아웃 spec과 골격 `example.layout.yaml`;
                             각 spec이 그 예제의 레이아웃을 다시 만듦 (`slides/`: 슬라이드 예제용)
scripts/find_icon.py         이름으로 아이콘 찾기: `find_icon.py alb igw "s3 gateway endpoint"`
scripts/layout.py            레이아웃 엔진 Trellis: spec -> 초안 SVG; 모든 좌표를 계산하고 check_layout을
                             피드백 라운드와 함께 돌려 문제마다 spec 항목과 고칠 점을 출력
scripts/layout_spec.py       spec 읽기·검증: 스키마, 기본값, `per` 템플릿, 연결선 문자열, 아이콘 이름
scripts/layout_solve.py      제약 풀이: 차이 제약의 최장 경로로 트랙·그룹·노드 좌표 계산
scripts/layout_route.py      연결선 라우팅: 모양 선택, 경로에 필요한 공간, 선·라벨·단계 번호
scripts/layout_note.py       노트(단계 범례): panel / pane / lines 중 위치, 크기, 요소
scripts/layout_model.py      엔진의 데이터 모델과 모듈 간 계약
scripts/layout_const.py      엔진 상수: 모드 표, 그룹 스타일, 글자·선·노트 수치
scripts/rules.py             사용자 규칙(흐름, 라우팅 테이블 위치, 쌍둥이 구조, 라벨, 글자 크기,
                             서브넷 경계) 판정; 엔진이 후보 그림을 고를 때 씀
scripts/export.py            초안 -> SVG / PNG / PPTX 중 원하는 형식 (+ 슬라이드 미리보기);
                             모든 초안을 먼저 검사하고 하나라도 실패하면 아무것도 쓰지 않음
scripts/embed.py             bundle: 참조를 base64로 넣음; 모르는 참조·외부 참조와
                             모서리가 둥근 그룹 컨테이너에서 실패
scripts/svg2pptx.py          초안 -> 기본 도형으로 된 .pptx; 정확히 바꿀 수 없는 요소에서 실패
scripts/render_pptx.py       덱의 슬라이드마다 PNG로 렌더
scripts/check_layout.py      선이 라벨·아이콘을 지나는지, 라벨 겹침·간격, 캔버스 밖 글자,
                             12px 미만 글자, 캔버스 밖으로 나가거나 양 끝이 있는 박스
                             밖으로 돌아 나가는 연결선, 연결선 라벨로만 쓴 서비스 검사
scripts/fetch_icons.py       고정한 AWS 아이콘 패키지를 받아 icons.json 만들기
scripts/build_bundle.py      압축을 푼 아이콘 패키지를 icons.json으로 묶기
scripts/macos_cairo.py       macOS(Apple Silicon)에서 Homebrew의 cairo를 찾게 함
scripts/outfile.py           결과를 메모리에서 모두 만든 뒤 평범한 open()으로 쓰기; 입력과
                             같은 파일이거나 open()으로 쓸 수 없는 경로(쓰기 금지 파일,
                             쓰기 금지 폴더의 새 파일)면 아무것도 쓰지 않고 거부
```

### 레이아웃 엔진(Trellis)으로 새 구성도 그리기

레이아웃 엔진의 이름은 Trellis입니다. 실행 파일은 `scripts/layout.py`이고, 이 문서에서 "엔진"은 Trellis를 뜻합니다.

새 구성도는 좌표를 쓰지 않고 레이아웃 spec으로 그립니다. 가까운 것이 있으면 [`templates/`](templates/)의
starter spec을, 없으면 [`docs/examples/specs/`](docs/examples/specs/)에서
가장 가까운 예제의 spec을 복사하고 열·행 트랙, 컨테이너, 노드, 연결선, 노트를 고칩니다.
spec 형식은 [`references/layout_spec.md`](references/layout_spec.md)에 있습니다.

```bash
cp docs/examples/specs/nlb-reference-architecture.layout.yaml arch.layout.yaml
python3 scripts/layout.py arch.layout.yaml -o arch.draft.svg
#   draft: arch.draft.svg
#   canvas: 888 × 806 (document); on a 16:9 slide (titled) the smallest text (12px) → 6.7pt
#   note: panel, summary, 856 × 44 at (16,746)
#   icons (13 nodes): resource/Users, service/Amazon-Route-53, ...
#   Layout OK
```

엔진이 모든 좌표를 계산하고, 같은 프로세스에서 `check_layout`을 돌려 남은 문제에 맞춰 간격이나
경로를 바꿔 다시 푸는 피드백 라운드를 거칩니다. 요약 뒤에 깨끗하면 `Layout OK`(exit 0)를, 아니면
문제마다 원인이 된 spec 항목(`spec:`)과 시도할 spec 변경(`try:`)을 붙여 `N problems`(exit 1)를
출력합니다. 그다음은 아래처럼 `export.py`로 내보냅니다.

- `.yaml` spec에는 PyYAML이 필요합니다. 없으면 `uv run --with pyyaml python scripts/layout.py ...`로
  실행합니다. `.json` spec은 따로 필요한 것이 없습니다.
- 같은 spec은 언제나 바이트 단위로 같은 초안을 만듭니다. 만든 초안을 손으로 고치면 그때부터는 그
  초안이 원본이며 다시 생성하지 않습니다.
- 이미 있는 구성도를 고치거나 변환할 때, 엔진으로 표현할 수 없는 레이아웃은 지금처럼 SVG 초안을
  직접 씁니다. 예제를 `embed.py --unembed`로 초안으로 되돌려 고쳐도 됩니다.

### 스크립트 직접 쓰기

skill 폴더(`~/.claude/skills/skill-aws-arch-diagram`)에서 실행합니다.

```bash
# 아이콘의 정확한 참조 이름 찾기
python3 scripts/find_icon.py ec2 "api gateway" igw nat "s3 gateway endpoint"
#   [ 95] service/Amazon-EC2
#   [ 85] resource/Amazon-VPC_Internet-Gateway
#   ...

# SVG 초안에서는 bundle: 방식으로 아이콘을 참조
#   <image href="bundle:service/AWS-Lambda" x="200" y="200" width="48" height="48"/>

# 레이아웃 검사 (문제가 있으면 exit 1과 함께 위반 항목을 출력)
python3 scripts/check_layout.py draft.svg

# 원하는 형식을 조합해 내보내기 (렌더·변환할 수 없는 요소가 있으면 exit 1과 함께 목록 출력)
uv run --with python-pptx --with cairosvg python scripts/export.py \
  a.draft.svg b.draft.svg --svg --png --out-dir out \
  --pptx out/deck.pptx --title "Slide A" --title "Slide B" --preview

# 형식 하나씩 만들기
python3 scripts/embed.py a.draft.svg a.svg
uv run --with python-pptx --with cairosvg python scripts/svg2pptx.py a.draft.svg -o deck.pptx
uv run --with python-pptx --with cairosvg python scripts/render_pptx.py deck.pptx deck-preview
```

## 아이콘 세트 업데이트

AWS는 1년에 몇 차례 <https://aws.amazon.com/architecture/icons/>에 새 아이콘 패키지를
냅니다. 이 skill은 `Icon-package_07312026`에 고정되어 있습니다. 새 패키지로
옮기려면 `scripts/fetch_icons.py`의 `PACKAGE`, `URL`, `SHA256`을 고치고 다시 만듭니다.

```bash
python3 scripts/fetch_icons.py --force
```

새 패키지에서 빠진 서비스는 번들에서도 빠집니다. 다시 만든 뒤에는
`references/output.md`의 패키지 날짜와 세트별 개수를 고치고, `references/diagram_guide.md`의 그룹 색을
다시 확인하세요(`references/output.md`의 "Updating the icon set" 참고).

## 라이선스

skill의 코드와 문서는 Apache License 2.0을 따릅니다([LICENSE](LICENSE) 참고).

AWS Architecture Icons는 Amazon Web Services 소유이며, 이 저장소에 들어 있지 않고 위 라이선스의
**대상도 아닙니다**. `scripts/fetch_icons.py`가 사용자의 컴퓨터에서 AWS로부터 직접 받으며, 아이콘
사용에는 AWS 약관이 적용됩니다. 예제 SVG, PNG, 덱은 이 아이콘으로 그린 구성도입니다.
[NOTICE](NOTICE)를 참고하세요. 이 프로젝트는 AWS와 제휴 관계가 없고 AWS의 보증을 받지
않았습니다.
