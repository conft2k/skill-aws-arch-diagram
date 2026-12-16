AWS 하이브리드 DNS(Route 53 Resolver) 구성도를 문서용으로 그려줘(PNG와 SVG).

구성:
- 리전 하나(ap-northeast-2), 계정 셋: Network 계정, Shared Services 계정, Workload 계정.
- Network 계정에 Transit Gateway가 있고 AWS RAM으로 다른 두 계정에 공유한다. 온프레미스 데이터센터와는 Direct Connect(Direct Connect Gateway 경유)로 연결되고, Site-to-Site VPN이 백업이다.
- Shared Services 계정에 DNS VPC가 있다. 두 AZ에 걸쳐 Route 53 Resolver inbound endpoint와 outbound endpoint가 있다. outbound endpoint에는 corp.example.com을 온프레미스 DNS 서버로 보내는 forwarding rule이 있고, 이 rule을 RAM으로 Workload 계정에 공유한다.
- Workload 계정에 App VPC가 있다. 두 AZ의 프라이빗 서브넷에 EC2 애플리케이션이 있고, private hosted zone aws.example.com이 App VPC와 DNS VPC에 연결되어 있다.
- 두 VPC(DNS VPC, App VPC)는 모두 TGW attachment로 붙는다. 온프레미스에는 DNS 서버와 클라이언트가 있다.
- 질의 흐름 두 가지를 번호로 표시해줘:
  1. 온프레미스 클라이언트가 app.aws.example.com을 조회: 온프레미스 DNS 서버 → (DX) → TGW → DNS VPC inbound endpoint → Route 53 Resolver → private hosted zone
  2. App VPC EC2가 db.corp.example.com을 조회: EC2 → VPC Resolver(.2) → forwarding rule → DNS VPC outbound endpoint → TGW → (DX) → 온프레미스 DNS 서버
