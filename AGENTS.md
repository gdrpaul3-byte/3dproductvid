# AGENTS.md — gpt-6.3-astra(Codex CLI) 작업 규칙

## 먼저 읽을 것
1. `README.md`
2. `specs/massage_chair_scene_spec.json`
3. `docs/vj9n_4ahwnc_analysis.md` + `docs/assets/vj9n_cutaway_contact_sheet.jpg`
4. `docs/workflow_and_tools.md`
5. `docs/reference_repos.md`

## 목표
안마의자 내부 4구 롤러 메커니즘을 기준 영상의 투시 스타일로 보여 주는 3D 시연 영상. 닫힌 의자 → 외피 투시/클리핑 → 4자유도 동작(상하 이동, 폭 조절, 3D 깊이, 롤러 회전) → (선택) 분해 → 복원.

## 도구
- 기본 렌더: Three.js + 헤드리스 Chrome(`/usr/bin/google-chrome`, SwiftShader) + ffmpeg 파이프
- 고품질 스틸/히어로 컷: `/workspace/tools/blender-4.5.16-linux-x64/blender -b -P script.py`
- 정밀 부품이 필요할 때: CadQuery 또는 build123d → glTF → glTF-Transform
- 기존 참고 렌더러: `/workspace/sleeping-otter/anatomy3d-test/render.js` (PNG 저장 방식이므로 파이프 방식으로 바꿔 사용)

## 형상·동작 불변 조건
- 롤러는 **4개**, **밝은 보라색 실리콘**. 2×2 배치.
- 내부 기계부는 무광 검정, 외피는 광택 흰/크림, 측면 패드는 회색 인조가죽, 등받이 커버는 밝은 회색 직물.
- 4자유도는 사양의 `kinematics`대로 각각 분리해서 보여 준다.
- 부품 계층은 사양의 `parent`를 따른다. 캐리지가 움직이면 암과 롤러가 함께 움직인다.
- 관절 피벗은 실제 회전축 위치에 둔다.

## 스타일 불변 조건
- 투시는 반투명 고스트 셸 또는 클리핑 평면. 내부가 확실히 보여야 한다.
- 작동 중인 부품만 강조(발광/림). 기준 영상은 주황 발광을 쓰므로, 보라 롤러에 주황 강조를 얹을지는 사용자 확인 후 결정.
- 배경은 밝은 회색 스튜디오, 부드러운 조명, 얕은 심도.
- 카메라 오빗은 샷당 25도 이내, easeInOutCubic.

## 콜아웃
- 3D 앵커를 `project(camera)`로 투영해 부품을 따라가게 한다.
- 동시에 최대 2개, 서로 겹치지 않게, 화면 가장자리 80px 안쪽.

## 금지
- 부품을 단순 박스 덩어리로 끝내기
- 부품 관통, 롤러가 암에 파묻힘
- 라벨 겹침·화면 밖 이탈
- 같은 클립 반복으로 길이 채우기
- 프레임별 PNG를 수천 장 디스크에 쌓기 (Three.js 렌더는 ffmpeg로 직접 파이프)
- 기준 영상의 영상·음원을 결과물에 사용하기(스타일만 참고)

## 시각 QC 루프
1. 사양의 `qc_stills` 6장을 렌더해 콘택트시트로 합친다.
2. 이미지로 직접 보고 위 불변 조건·금지 항목을 점검한다. 기준 콘택트시트와 비교한다.
3. 문제가 있으면 고치고 다시 스틸 QC. **통과 전 전체 렌더 금지.**
4. 전체 렌더 후 ffprobe(해상도·fps·길이), 콘택트시트, 처음/끝 프레임을 확인하고 임시 파일을 지운다.

## 보고
- 결과 파일 경로, 스틸 QC 콘택트시트, 사양에서 바꾼 값(placeholder 갱신 여부), 남은 문제를 적는다.
