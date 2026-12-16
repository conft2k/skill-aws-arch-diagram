# 01: 허브의 대각선 짝을 VH / HV로 거울상으로 그린다

Status: ready-for-human (2026-12-16, 구현과 검증 끝. 리뷰 대기)

**만들 것:** [spec](../spec.md)의 rule 7. `layout_route._topology`가 rules 3–6 다음에 허브의 짝을 찾아 VH / HV로 바꾸고(`_hub_pairs`, 원래 모양은 `_Topo.plain`), `plan()`이 그 모양에 필요한 공간을 요구하고(`_hub_spread`, 다리와 상자 테두리, 헤더), `draw()`가 깨끗하지 않은 짝을 원래 모양으로 되돌린다(`_hub_pairs_back`).

**범위:** `scripts/layout_route.py`, `references/layout_spec.md`(모양 규칙 설명), `tests/test_layout_route.py`, corpus `sides/hub-cross`, `sides/hub-pair-into-box`.

## 완료 기준

- [x] 재현 사례(`sides/hub-cross`)의 기본 spec(힌트 없음)이 경고 없이 Layout OK로 그려진다.
- [x] 좌우 짝의 포트와 꺾이는 점이 허브 중심에 대해 대칭이다(±1px). 위/아래 짝의 포트가 같은 x에 있다.
- [x] 힌트(shape, sides, offset, bend, points), trunk, headless fan은 지금 동작 그대로다.
- [x] 짝이 깨끗하지 않으면 짝 전체가 rules 3–6의 모양으로 돌아간다.
- [x] 단위 테스트가 수정 전에 실패하고 수정 후에 통과한다.
- [x] corpus를 수정 전 main(e41acb4)과 비교해 worse 0.

## 결과

### 재현 사례 전후 (document)

허브(Core network edge) 아이콘 중심: 수정 전 (274, 334), 수정 후 (244, 334).

| 선 | 수정 전 | 수정 후 |
|---|---|---|
| vpcd → edge | HV `186,505 274,505 274,422` (HVH에서 밀려남, 경고) | HV `186,505 234,505 234,422` |
| edge ↔ fwi | HVH `302,326 360,326 360,174 443,174` | VH `254,306 254,174 347,174` |
| edge → vpcp | HVH `246,326 234,326 234,174 186,174` | VH `234,306 234,174 186,174` |
| edge → fwe | HVH `302,342 360,342 360,505 443,505` | VH `254,422 254,505 347,505` |

수정 후: 위 포트 (234, 306) / (254, 306), 아래 포트 (234, 422) / (254, 422)로 모두 cx ± 10. 위 짝은 y 174, 아래 짝은 y 505에서 꺾는다. 경고 없음, Layout OK, 캔버스 866 × 841 → 770 × 867. slide / slide-no-title도 같은 십자(cx 524 ± 10, 꺾임 y 149 / 476)다. slide는 수정 전에도 있던 SLIDE TOO SMALL(9.93pt)이 남는다(수정 전 8.72pt).

### corpus

수정 전 main(e41acb4)으로 baseline을 만들고 `--baseline`으로 비교했다(`-j 8`, 821 run).

- 기존 케이스: better 3, same 818, worse 0. 바뀐 draft는 `ports/xnt` 3개 mode뿐이다.
  - `ports/xnt`: TGW 아래로 가는 `tgw -> enib.1`, `tgw -> enib.2`(왼쪽), `tgw -> seni.2`(오른쪽)가 TGW 아래(글자 밑)에서 −12 / 0 / +12로 나가는 VH가 됐다. slide 두 mode에서 "drew VH instead of HVH" 경고 2개(`tgw -> seni.2`, `nat.1 -> igw`)가 없어졌고, 세 mode 모두 R-fit 글자 부족분과 면적이 줄었다(document 5.88 → 5.57, slide 4.26 → 3.73, slide-no-title 3.57 → 3.40). PNG로 보면 이전의 좌우 다른 HVH보다 정돈됐다(왼쪽 2, 오른쪽 1이라 완전한 거울상은 아니다).
- 새 케이스(수정 전 코드로 따로 비교): `sides/hub-cross` 3 mode better(document: "drew HV instead of HVH" 경고 1 → 0. slide 두 mode: R-twin TW(PROD VPC와 DEV VPC가 18px 다르게 그려짐) 1 → 0, slide의 R-fit 1.28 → 0.07), `sides/hub-pair-into-box` 3 mode better(수정 전에는 왼쪽 선이 Region 밖으로 돌아 LINE LEAVES BOX / LINE OFF CANVAS).
- check problem delta +0, rule violation delta 0, 실행 시간 비율 1.00x.

### 되돌아간 사례

corpus와 새 케이스에서 짝이 깨끗하지 않아 되돌아간 run은 없다. 되돌아가기는 단위 테스트(`HubSymmetry.test_unclean_pair_goes_back`)로 확인했다. `hub-pair-into-box`는 처음 구현에서 VPC 헤더 요구가 없어 첫 round에 짝이 헤더를 지나 되돌아갔고, feedback이 다른 선에 다음 후보를 고르게 해 비대칭(VH + VHV)이 남았다. 헤더 요구를 plan()에 넣어 첫 round부터 깨끗하게 했다.

## 남은 것

- 위 짝과 아래 짝의 꺾이는 높이는 행 간격을 따른다(재현: 허브 중심에서 위 160px, 아래 171px).
- 한쪽에 선이 더 많은 짝은 포트가 −12 / 0 / +12로 나뉘어 완전한 거울상이 아니다(xnt).
- 되돌아간 짝은 plan()이 짝 모양 기준으로 잡은 공간 위에서 원래 모양을 그리므로, 수정 전보다 원래 모양이 덜 깨끗할 수 있다(그 경우 지금처럼 "drew X instead of Y" 경고와 feedback이 이어진다). corpus에는 그런 run이 없다.

## Comments
