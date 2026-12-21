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

## 1-1. 4가지 3D 샷 아키타입 (참고 세트에서 확인, 2026-12-21)
자세한 관찰 내용은 `docs/zespa_and_ref_breakdown.md`.

| ID | 이름 | 핵심 룩 | 근거 | 주로 쓰는 제품 |
|---|---|---|---|---|
| A1 | 하이키 스튜디오 턴테이블 | 단색 흰 배경, 밝고 부드러운 확산광, 원단·소재 질감 히어로, 360° 오빗 | 영상 1 (에어슈 외관) | 세 제품 외관 모두 |
| A2 | 다크 도트 매트릭스 인체 + 유리 척추 + HUD 레티클 | 차콜/네이비 배경, 발광 격자 점 반투명 인체, 골드 앰버 림, 젖빛 유리 척추뼈·노란 추간판·주황 척수, 크림색 접촉 발광 롤러, 얇은 흰 십자선·타깃 레티클 | GIF 1·2 | 안마의자, 수면 베개 경추 |
| A3 | 고스트 셸 X-ray 공기압·온열 발광 | 검은 배경, 어두운 유리 반투명 외피 + 은은한 림, 네온 블루 반투명 에어백 순차 팽창·수축, 적색/주황 온열 노드 맥동 | 영상 2 (에어슈 X-ray) | 에어슈 |
| A4 | 날카로운 불리언 컷어웨이 & 다크 림라이트 섀시 풀백 | 검은 배경, 흰 딤플 폼의 날카로운 직사각형 불리언 창 속 금속 축·주황 덤벨 롤러 / 위·아래 분할 화면 롤러 클로즈업 → 합침 → 풀백·오빗으로 검정 섀시 전체 공개 | 영상 4 (베개), 영상 3 (안마의자) | 수면 베개, 안마의자 |

아키타입별 규칙:
- A1: 배경 #FFFFFF, 제품 색과 질감을 정확히. 턴테이블은 반복 루프가 아니라 한 번의 회전 안에서 각도별로 다른 디테일을 보여 준다.
- A2: 인체는 불투명 피부가 아니라 도트 격자. HUD는 얇은 흰색 1–2px, 장식 과다 금지. 작동 롤러 접촉부만 따뜻하게 발광.
- A3: 에어백은 반투명 네온 블루. 외피 고스트가 에어백을 가리지 않게. 순차 팽창 순서를 사양대로.
- A4: 불리언 창 모서리는 날카롭게. 분할 화면은 합쳐지는 전환을 반드시 넣고, 풀백은 섀시 전체가 한 번에 읽히게.

## 2. gpt-6.3-astra에게 줄 컨텍스트 팩
저장소에 아래를 두고 Codex를 이 폴더에서 실행한다.
1. `AGENTS.md` — 규칙, 불변 조건, QC 루프, 렌더 규칙
2. `specs/*.json` — 제품별 씬 사양(안마의자, 수면참견 V3 베개, 에어슈). 안마의자 사양은 부품 계층(parent), 재질, explode_vector, 클리핑 평면 키프레임, 4-DOF 파라미터, 카메라 프리셋, 콜아웃, 타임라인, 금지 규칙
3. `docs/vj9n_4ahwnc_analysis.md` + `docs/assets/vj9n_cutaway_contact_sheet.jpg` — 목표 스타일의 시각 기준
4. `docs/reference_repos.md` — 참고 저장소
4-1. `docs/zespa_and_ref_breakdown.md` — 제스파 2종 사양과 4가지 아키타입 근거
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

## 5. 아키타입 구현 메모 (Three.js)
- **A1**: `scene.background = white`, 큰 면광원/환경광, 제품을 Y축으로 한 바퀴 회전하거나 카메라를 오빗. 니트·직물 노멀맵.
- **A2**: 인체 메시 표면에 점 격자를 셰이더나 인스턴스 점으로 깔고, 프레넬로 가장자리를 골드 앰버로 밝힌다. 척추뼈는 투과 재질, 추간판은 emissive 노랑. HUD는 화면 공간 오버레이(십자선 + 원)로 롤러 접촉점의 투영 좌표에 맞춘다.
- **A3**: 외피 opacity를 낮춰 어두운 유리로. 에어셀은 반투명 emissive 파랑, 시간 함수로 scale을 키워 팽창. 순서는 발 → 종아리 하부·아킬레스 → 종아리 상부. 온열 노드는 emissive 맥동 + 블룸(가능하면).
- **A4 불리언**: three-bvh-csg 등으로 직사각형 박스를 빼거나, 클리핑 평면 여러 개로 창을 만든다. 창 안쪽 면이 보이게 폼 단면 재질을 따로 둔다.
- **A4 분할 화면**: 같은 장면을 두 카메라로 위/아래 뷰포트에 렌더하고, 합칠 때 뷰포트 경계를 애니메이션한다. 이후 카메라 거리를 늘리며 오빗.
- 모든 전환은 프레임 번호만으로 계산하고, 렌더는 ffmpeg로 직접 파이프한다.
