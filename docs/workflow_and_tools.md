# 도구 · 컨텍스트 · 워크플로 (gpt-6.3-astra / Codex CLI용)

목표: 세라젬 MASTER V11 영상(`Vj9n_4AhWnc`) 중간 CG 구간의 **투시(X-ray) 제품 시연 스타일**로, 안마의자 **내부 4구 롤러 메커니즘**의 4자유도 동작을 보여 주는 3D 영상을 만든다.

## 0. 박스 환경 (2026-12-21 확인)
| 도구 | 상태 |
|---|---|
| Blender | 4.5.16 LTS, `/workspace/tools/blender-4.5.16-linux-x64/blender` (PATH에는 없음) |
| Node | v24.22.3 (`/usr/local/bin/node`), Node 22는 `/workspace/tools/node22/bin` |
| Python | 3.13.5, `uv`·`pip` 있음 |
| ffmpeg | 7.1.6 |
| 헤드리스 브라우저 | `/usr/bin/google-chrome` (SwiftShader WebGL), puppeteer-core는 기존 렌더러에서 사용 |
| CadQuery / build123d | 미설치 (필요 시 `uv pip install`) |
| Codex CLI | `~/.local/bin/codex` (PATH 밖일 수 있음), 기본 모델 gpt-6.3-astra |
| 기존 Three.js 렌더러 | `/workspace/sleeping-otter/anatomy3d-test/render.js` — 프레임마다 `window.renderFrame(i)`를 호출하는 결정적 렌더러. 현재는 PNG를 저장한 뒤 인코딩하므로, **새 작업에서는 스크린샷 버퍼를 ffmpeg stdin으로 바로 넘기도록 바꿀 것** |

## 1. 엔진 선택
**기본: Three.js(+필요하면 R3F/drei) → 헤드리스 Chrome → ffmpeg 파이프**
- 이유: 박스에 이미 돌아가는 파이프라인이 있고, GPU 없이 SwiftShader로도 하드서피스 제품 컷은 충분히 렌더된다. 클리핑 평면, 투명 고스트 외피, 발광 재질, 3D→화면 좌표 투영 콜아웃을 모두 코드로 제어할 수 있고 프레임 단위로 결정적이다.
- 투시: `renderer.localClippingEnabled = true`, 외피 재질에 `clippingPlanes` 지정. 또는 외피 opacity를 1.0 → 0.12로 낮추는 고스트 전환(Vj9n의 반투명 투시에 더 가까움).
- 콜아웃: 부품의 월드 좌표를 `project(camera)`로 화면 좌표로 바꾸고 HTML/Canvas 오버레이로 그림.

**보조: Blender 4.5 헤드리스 (`blender -b -P scene.py`)**
- 광택 흰 외피의 반사, 유리 같은 투과, 부드러운 GI가 중요하거나 최종 히어로 스틸이 필요할 때. Cycles CPU는 느리므로 스틸 QC와 짧은 히어로 컷에만 쓰고, 긴 동작 컷은 Three.js로.
- 출력은 가능하면 ffmpeg 파이프나 짧은 구간 단위로 하고, 프레임 PNG를 대량으로 남기지 않는다.

**형상: 절차적 모델링 우선, 정밀도가 필요하면 CAD**
- 롤러(둥근 원통 프로파일), 다관절 암, 레일, 캐리지, 벨트는 Three.js 기본 지오메트리 + 라운드 처리로 충분히 만들 수 있다.
- 실제 CAD 파일(STEP)이 생기면 CadQuery/build123d로 변환·정리 → glTF → glTF-Transform으로 최적화 후 가져온다.
- 실물 사진만 있을 때는 사진에서 비율을 재서 절차적으로 재구성한다(참고: vinhhien112/img2obj 접근).

## 2. gpt-6.3-astra에게 줄 컨텍스트 팩
저장소에 아래를 두고 Codex를 이 폴더에서 실행한다.
1. `AGENTS.md` — 규칙, 불변 조건, QC 루프, 렌더 규칙
2. `specs/massage_chair_scene_spec.json` — 부품 계층(parent), 재질, explode_vector, 클리핑 평면 키프레임, 4-DOF 파라미터, 카메라 프리셋, 콜아웃, 타임라인, 금지 규칙
3. `docs/vj9n_4ahwnc_analysis.md` + `docs/assets/vj9n_cutaway_contact_sheet.jpg` — 목표 스타일의 시각 기준
4. `docs/reference_repos.md` — 참고 저장소
5. (추가 권장) 실물 내부 사진 몇 장과 외관 사진을 `refs/`에 넣기. 치수·색·롤러 모양은 사진 기준으로 맞춘다.
6. (추가 권장) `presets/materials.json`, `presets/lighting.json` — 사양의 materials/lighting을 분리해 재사용

## 3. 자율 워크플로
**Phase 1. 부품·조립 사양 확정**
- 사양 JSON을 읽고 부품 계층과 부모-자식 관계를 확정한다. 실물 사진이 있으면 비율·색을 갱신하고 `placeholder: true` 값을 실측값으로 바꾼다.
- 결과물: 갱신된 `specs/*.json`, 부품 목록 요약.

**Phase 2. 형상 + 투시/분해 리그**
- 부품별 메시 생성(절차적 또는 glTF). 각 부품을 이름 붙인 그룹으로 만들고 피벗을 관절 위치에 둔다.
- 4-DOF를 시간 t의 순수 함수로 구현: `travelY(t)`, `widthX(t)`, `depthZ(t)`, `spin(t, rollerId)`.
- 투시 리그: 외피·커버 opacity 곡선 + 클리핑 평면 이동. 분해 리그: `explode(t)` 0→1로 각 부품을 explode_vector만큼 이동.
- `renderFrame(i)`는 i만으로 모든 상태를 계산한다(실시간 시계 사용 금지).

**Phase 3. 다각도 스틸 QC 루프 (전체 렌더 전 필수)**
- `qc_stills` 6장(hero, front_iso_closed, cutaway_half, cutaway_full, side_depth, exploded_iso)을 PNG로 렌더하고 한 장의 콘택트시트로 합친다.
- 비전으로 확인: 부품 관통, 롤러 개수(4개)·색(보라), 외피가 제대로 비치는지, 내부가 보이는지, 조명이 너무 어둡거나 날아가지 않는지, 라벨 겹침, 박스 덩어리 같은 조잡한 형상.
- 참고 콘택트시트와 나란히 비교해 색 대비(차가운 반투명 vs 따뜻한 작동부)와 배경 톤을 맞춘다.
- 문제가 있으면 수정 후 다시 스틸 QC. 통과 전에는 전체 렌더를 하지 않는다.

**Phase 4. 카메라 + 콜아웃 + 렌더 + 사운드**
- 타임라인대로 카메라 샷을 배치하고 easeInOutCubic으로 잇는다. 샷당 오빗은 25도 이내.
- 콜아웃은 3D 앵커를 따라가게 하고, 동시에 최대 2개, 가장자리 여백 열에 정렬.
- 렌더: 헤드리스 Chrome에서 프레임마다 캡처한 버퍼를 **ffmpeg stdin으로 바로 파이프** → H.264 yuv420p CRF 18. 중간 PNG를 쌓지 않는다.
- 사운드: 모터 구동음, 레일 이동음, 롤러 회전음, 전환 whoosh를 동작 시점에 맞춘다. 배경음은 별도 확보한 음원만 사용.
- 최종 QC: ffprobe로 해상도·fps·길이,  loudness, 처음/끝 프레임, 콘택트시트 재확인. 임시 파일 삭제.

## 4. 실행 예시
```bash
cd /workspace/3dproductvid
PATH=/workspace/tools/node22/bin:$HOME/.local/bin:$PATH \
  codex exec --full-auto "AGENTS.md와 specs/massage_chair_scene_spec.json을 읽고 Phase 1–3까지 진행한 뒤 스틸 QC 콘택트시트를 보여 줘"
```
