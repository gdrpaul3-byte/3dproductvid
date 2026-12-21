# 3dproductvid

3D 제품 투시(컷어웨이)·분해도·시연 영상을 코드로 만드는 스타터 저장소입니다. 첫 타깃은 **안마의자 내부 4구 롤러 메커니즘**이고, 스타일 기준은 세라젬 MASTER V11 영상([Vj9n_4AhWnc](https://youtu.be/Vj9n_4AhWnc)) 중간의 CG 투시 구간입니다.

## 기준 스타일 (Vj9n_4AhWnc, 약 1:27–2:42)
- 외피와 인체를 **반투명 투시**로 바꿔 내부를 보여 줍니다. 폭발도보다는 X-ray·고스트 셸에 가깝습니다.
- **차가운 반투명 척추**와 **검은 메커니즘**, **주황/적색으로 발광하는 롤러**를 한 화면에 겹칩니다.
- 작동 부위만 발광시키고 나머지는 저채도 회색·흰색, 배경은 밝은 회색 스튜디오, 얕은 심도.
- 자세한 타임라인은 [docs/vj9n_4ahwnc_analysis.md](docs/vj9n_4ahwnc_analysis.md), 장면 모음은 아래 콘택트시트.

![Vj9n 중간 3D 구간](docs/assets/vj9n_cutaway_contact_sheet.jpg)

> 콘택트시트는 YouTube 스토리보드 타일(160×90)을 키운 것이라 해상도가 낮습니다. 세부 재질과 작은 자막은 판독하지 못했습니다.

## 타깃: 안마의자 내부 4구 롤러
- 외피: 광택 흰/크림 플라스틱 · 측면: 회색 인조가죽 패드 · 등받이: 밝은 회색 직물 커버
- 내부: 무광 검정 다관절 암, 척추 레일 위 캐리지, 검정 구동 벨트, 가는 배선(빨강·파랑·보라)
- 롤러: 밝은 보라색 실리콘 롤러 4개(2×2)
- 보여 줄 4자유도: ① 레일 따라 상하 이동(Y) ② 좌우 폭 조절·주무름(X) ③ 3D 깊이 전진·후퇴(Z) ④ 롤러 4개 독립 회전

## 파일
| 경로 | 내용 |
|---|---|
| `AGENTS.md` | gpt-6.3-astra(Codex CLI)가 지킬 규칙 |
| `docs/vj9n_4ahwnc_analysis.md` | 기준 영상 3D 구간 타임스탬프·시각 분석 |
| `docs/workflow_and_tools.md` | 도구 스택, 컨텍스트 팩, 4단계 워크플로 |
| `docs/reference_repos.md` | 검증한 GitHub 참고 저장소 + X에서 찾은 저장소 |
| `specs/massage_chair_scene_spec.json` | 부품 계층, 재질, 4-DOF, 투시·분해 키프레임, 카메라, 콜아웃 |
| `docs/assets/vj9n_cutaway_contact_sheet.jpg` | 기준 영상 중간 3D 구간 콘택트시트 |

## Codex CLI 빠른 시작
```bash
cd /workspace/3dproductvid
PATH=/workspace/tools/node22/bin:$HOME/.local/bin:$PATH \
  codex exec --full-auto "AGENTS.md와 specs/massage_chair_scene_spec.json을 읽고 Phase 1–3(스틸 QC)까지 진행해"
```
스틸 QC를 통과한 뒤에만 전체 렌더로 넘어갑니다.
