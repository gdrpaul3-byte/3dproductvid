# 참고 저장소 (2026-12-21 기준, 전부 `gh api repos/<owner>/<repo>`로 존재·최근 활동 확인)

## A. 기본 스택 (웹/문서 조사로 선정)
| 저장소 | 최근 푸시 | ★ | gpt-6.3-astra가 가져올 것 |
|---|---|---|---|
| [mrdoob/three.js](https://github.com/mrdoob/three.js) | 2026-12-21 | 121.9k | 렌더러 본체. `renderer.clippingPlanes` / `material.clippingPlanes`(절단면 투시), `localClippingEnabled`, `MeshPhysicalMaterial`(transmission·clearcoat로 유리/광택 외피), `Vector3.project(camera)`로 3D 좌표를 화면 좌표로 바꿔 콜아웃 배치 |
| [pmndrs/react-three-fiber](https://github.com/pmndrs/react-three-fiber) | 2026-12-08 | 34.5k | 선언형 씬 구성. 프레임 번호로 상태를 계산하는 결정적 렌더에 쓰기 좋음 |
| [pmndrs/drei](https://github.com/pmndrs/drei) | 2026-12-08 | 10.3k | `Environment`/`Lightformer`(스튜디오 HDRI·림라이트), `ContactShadows`, `Stage`, `Html`(3D에 붙어 따라오는 라벨), `Edges`, `Outlines`, `MeshTransmissionMaterial`, `CameraControls` |
| [remotion-dev/remotion](https://github.com/remotion-dev/remotion) | 2026-12-20 | 80.6k | `packages/three`(@remotion/three)의 `ThreeCanvas`로 프레임 단위 3D 영상 합성, 자막·콜아웃 타이밍, 오디오 싱크. 라이선스는 회사 규모에 따라 조건이 있으니 사용 전 확인 |
| [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp) → 현재 이름 [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) | 2026-12-16 | 40.4k | LLM이 Blender를 조작하는 MCP. 우리 박스에는 MCP 연결이 없으므로 **`blender -b -P script.py` 헤드리스 스크립트 방식**을 기본으로 하고, 필요하면 참고만 |
| [blender/blender](https://github.com/blender/blender) | 2026-12-21 | 24.1k | Blender 본체(공식 미러). 박스에는 4.5.16 LTS가 `/workspace/tools/blender-4.5.16-linux-x64/blender`에 있음. Cycles CPU로 고품질 스틸/짧은 컷, EEVEE로 빠른 프리뷰 |
| [CadQuery/cadquery](https://github.com/CadQuery/cadquery) | 2026-12-20 | 6.3k | OCCT 기반 파이썬 파라메트릭 CAD. 롤러·암·레일·캐리지 같은 정밀 기계 부품을 치수로 만들고 STEP/glTF로 내보내기. 박스에는 미설치(`uv pip install cadquery` 필요) |
| [build123d/build123d](https://github.com/build123d/build123d) (구 주소 gumyr/build123d) | 2026-12-20 | 4.2k | CadQuery와 같은 OCCT 기반의 대안 CAD 라이브러리. 필렛·셸·조립 위치 지정에 편함. 미설치 |
| [donmccurdy/glTF-Transform](https://github.com/donmccurdy/glTF-Transform) | 2026-12-18 | 2.2k | glTF 최적화 CLI/SDK: `inspect`로 부품 계층 확인, `dedup`, `prune`, `meshopt`/`draco` 압축, 텍스처 정리. CAD→glTF→Three.js/Blender 연결부 |

## B. X에서 발굴한 실전 참고 리포지토리
X 전체 검색(2025-06 이후)으로 "Blender MCP / Codex·Claude 3D / exploded view·cutaway / Remotion·R3F 제품 영상 / CAD" 관련 게시물 89개를 모으고, 본문·아티클·링크의 GitHub 주소를 추출했습니다. 아래는 그중 이번 작업에 직접 쓸모 있고 존재를 확인한 것입니다.

| 저장소 | 최근 푸시 | ★ | 발견된 X 게시물 | gpt-6.3-astra가 가져올 것 |
|---|---|---|---|---|
| [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy) | 2026-10-18 | 32.2k | [x.com/yepzXBT/status/2125504826390044945](https://x.com/yepzXBT/status/2125504826390044945) | "실제 기계·복잡한 시스템의 아이소메트릭 해부도"를 만드는 에이전트 스킬(MIT). 부품 분해 배치, 지시선, 라벨 레이아웃 규칙을 콜아웃 설계에 차용 |
| [annnguyentt/anatomy-reveal-skill](https://github.com/annnguyentt/anatomy-reveal-skill) | 2026-10-15 | 234 | [x.com/yepzXBT/status/2125504826390044945](https://x.com/yepzXBT/status/2125504826390044945) | 외부를 벗겨 내부를 "드러내는(reveal)" 연출용 스킬. 외피 → 투시 → 내부 공개 순서의 타이밍 참고 |
| [Vincentwei1021/video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | 2026-12-21 | 28.2k | [x.com/rasooliarts/status/2129945693997371882](https://x.com/rasooliarts/status/2129945693997371882) | Claude Code·Codex용 제품 홍보 영상 스킬(Remotion 기반, 샷 레시피 카드 124개, 비트 싱크, 사운드 디자인). 제품 시연 샷 구성과 효과음 타이밍 참고 |
| [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) | 2026-12-16 | 6.9k | [x.com/terrylinooo/status/2130485924631069057](https://x.com/terrylinooo/status/2130485924631069057) | Codex/Claude용 Blender 에이전트 스킬: 모델링, PBR, 베이킹, 리깅, 애니메이션, 익스포트, QA. Blender 경로를 택할 때 재질·조명·QA 절차를 가져옴 |
| [arjun988/blender-skills](https://github.com/arjun988/blender-skills) | 2026-12-10 | 8.9k | [x.com/IATFAIAG/status/2132644403361742919](https://x.com/IATFAIAG/status/2132644403361742919) | Blender 전문 스킬 94개(블록아웃 → 엔진 익스포트). 하드서피스 모델링과 스튜디오 조명 설정 참고 |
| [earthtojake/text-to-cad](https://github.com/earthtojake/text-to-cad) | 2026-12-21 | 29.2k | [x.com/anstapnever/status/2133514721420816550](https://x.com/anstapnever/status/2133514721420816550) | AI로 물리 제품을 설계하는 CAD 에이전트 워크플로(MIT). 텍스트 사양 → 파라메트릭 부품 → 조립 흐름을 롤러·암·레일 모델링에 참고 |
| [CloudAI-X/threejs-skills](https://github.com/CloudAI-X/threejs-skills) | 2026-10-19 | 5.5k | [x.com/rpl_0x/status/2036770178013315305](https://x.com/rpl_0x/status/2036770178013315305) | Three.js 에이전트 스킬 모음. Three.js 경로의 기본 설정·조명·재질 코드 패턴 참고 |
| [vinhhien112/img2obj](https://github.com/vinhhien112/img2obj) (X에 공유된 이름은 three.js-object-sculptor-codex-plugin) | 2026-08-06 | 1.7k | [x.com/advancedcskills/status/2075556015760867536](https://x.com/advancedcskills/status/2075556015760867536) | 물체 사진을 **코드로만 만든 애니메이션 가능한 절차적 Three.js 모델**로 바꾸는 Codex 플러그인. CAD 파일이 없을 때 실물 사진에서 부품 형상을 절차적으로 재구성하는 접근 참고 |
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | 2026-12-14 | 9.9k | [x.com/Mr_Buzzoni/status/2047644016632557700](https://x.com/Mr_Buzzoni/status/2047644016632557700) | Remotion 공식 에이전트 스킬. 프레임 기반 타임라인, 렌더 명령 사용법 |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | 2026-12-21 | 111.2k | [x.com/jianzeyicong/status/2129416350024225109](https://x.com/jianzeyicong/status/2129416350024225109) | HTML로 쓰고 MP4로 렌더하는 Codex/Claude용 영상 도구. 자막·콜아웃·타이틀 오버레이 합성 대안으로 참고 |

### X에서 봤지만 우선순위를 낮춘 것
- [Adam-CAD/CADAM](https://github.com/Adam-CAD/CADAM): 텍스트→CAD 웹앱이지만 GPL-3.0이라 코드 차용 시 라이선스 주의.
- [neka-nat/freecad-mcp](https://github.com/neka-nat/freecad-mcp): FreeCAD GUI/MCP 전제라 헤드리스 박스에서는 우선순위 낮음.
- [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar): 코드로 만든 필름 스타일 모음. 룩 참고용.
- [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp): X에서도 가장 많이 언급된 Blender MCP(예: [0xRhinoX 아티클, ♥1,033](https://x.com/0xRhinoX/status/2126313938870522306)). A 목록과 동일.

## 우리 박스에 이미 있는 관련 자산
- `/workspace/sleeping-otter/anatomy3d-test/`: Three.js + 헤드리스 Chrome(SwiftShader WebGL) + puppeteer-core 렌더러 `render.js`, BodyVista(Z-Anatomy 기반) 해부 glb. 척추 반투명 모델이 필요하면 라이선스(CC BY-SA, 일부 NC 예외)를 먼저 확인.
- `/workspace/tools/blender-4.5.16-linux-x64/blender`: Blender 4.5.16 LTS.
