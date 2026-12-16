# 02: 힌트가 있는 선 옆의 대칭 짝을 깨끗하게 되돌린다

Status: needs-triage (2026-12-16)

**출처:** 01의 Codex 확인 리뷰(2라운드)에서 나온 P2 두 건(커밋 47e0665 기준). 리뷰는 2라운드가 상한이라 v1.1.0에서는 고치지 않았다. 두 건 모두 작성자 힌트가 있는 선이 짝 옆에 있을 때만 생긴다.

## 1. `bend_x` / `bend_y`로 꺾임을 고정한 선과의 겹침

- **재현:** 허브의 오른쪽 위 VH 짝 선이 `hub.cx+10`에서 나간다. 다른 HVH 선이 `bend_x: hub.cx+10`으로 같은 x에 수직 다리를 둔다.
- **결과:** document와 slide에 `LINE ON LINE`이 남는다. e41acb4(rule 7 이전)는 깨끗하다.
- **원인:** `_hub_pairs_back`의 `fixed`에는 H/V(aligned), HV/VH, points 선만 들어간다. bend가 고정된 HVH/VHV는 빠진다.
- **수정 방향:** `bend_x`/`bend_y`가 있는 선도 그 bend로 경로를 계산해 `fixed`에 넣는다. 겹치면 짝 전체를 되돌린다.

## 2. 되돌아간 짝에 원래 모양의 공간이 없다

- **재현:** slide, 열 간격 64px. 허브 위쪽의 자동 좌우 선 하나가 `from_offset: 10`인 VH와 겹쳐 짝이 HVH로 돌아간다.
- **결과:** plan()은 VH 기준 60px만 확보하고 HVH에 필요한 88px은 확보하지 않는다. 두 선이 VHV로 우회하고 feedback 뒤에도 `LINE ON LINE`이 남는다. e41acb4는 경고 없이 HVH 두 개를 그린다.
- **수정 방향:** 둘 중 하나를 택한다.
  - draw()에서 짝이 되돌아갔다는 정보를 feedback에 넘겨, 그 짝을 rule 7에서 빼고 다시 푼다.
  - plan()에서 짝 후보를 VH와 HVH의 공간 요구 중 큰 쪽으로 잡는다.

## 완료 기준

- [ ] 두 재현이 corpus 케이스로 들어가고, 수정 전 실패·수정 후 통과한다.
- [ ] e41acb4에서 깨끗했던 두 배치가 깨끗하게 그려진다.
- [ ] corpus worse 0.
