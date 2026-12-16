AWS Cloud WAN service insertion 구성도를 문서용으로 그려줘(PNG와 SVG).

구성:
- Cloud WAN core network 하나, 두 리전(us-east-1, eu-west-1)에 core network edge가 있다.
- 세그먼트: production, development.
- 리전마다 Production VPC 하나와 Development VPC 하나(각각 EC2 워크로드)가 있고, 해당 세그먼트에 attachment로 붙는다.
- 리전마다 Inspection VPC가 있다. 그 안에 AWS Network Firewall, NAT Gateway, Internet Gateway가 있고, network function group "inspection"에 붙는다.
- 정책:
  - production ↔ development 트래픽은 send-via로 inspection NFG를 거친다. 같은 리전 안은 single-hop, 리전 간은 dual-hop이라 양쪽 리전의 Inspection VPC를 모두 거친다.
  - production과 development의 인터넷 트래픽은 send-to로 같은 리전의 Inspection VPC를 거쳐 인터넷으로 나간다.
- 트래픽 흐름 두 가지를 번호로 표시해줘:
  1. us-east-1 Production EC2 → eu-west-1 Development EC2 (dual-hop 검사)
  2. eu-west-1 Development EC2 → 인터넷 (send-to 출구)
