# 안마의자 AI·3D 광고 샷 외부 검수 리포트

## 1. 샷별 비현실성·오류 검수 (초 단위)
- **`shotA.mp4` (5.0s, 앉아서 기대기)**
  - `0.0–1.5s`: 앉는 동작 없이 이미 깊게 앉아 고개만 숙였다가 젖힘. 양손이 팔걸이 앞모서리에 뻣뻣하게 붙박이 고정(체중 이동·팔 처짐 없음).
  - `1.5–3.5s`: 상체가 뒤로 젖혀지는데 의자 등받이는 전혀 리클라이닝·압입되지 않고, 어깨도 측면 에어백에 파묻히지 않고 앞쪽으로 붕 뜸.
  - `0.0–4.9s`: 의자 쉘·팔걸이 비율이 줌인과 함께 미세 팽창하고 손등 질감이 뭉개지며, 실제품(`refs/chair_ref.mp4` 지퍼 패브릭·스피커 그릴)과 다른 일반 AI 의자임.
- **`shotB.mp4` (4.0s, 얼굴 클로즈업 숨 내쉼)**
  - `0.0–1.5s`: 스틸 사진처럼 거의 정지된 채 미세 드리프트만 발생.
  - `2.0–2.5s`: 입을 벌려 숨을 내쉬나 쇄골·가슴·스웨터 목선의 호흡 상하동이 거의 없고 입만 열림. 머리 쿠션 압입도 좌우 비대칭.
  - `2.5–3.8s`: 표정·골드 림라이트 고급감은 가장 우수하나, 안마 롤러 반응(미세 흔들림·어깨 이완)이 0%라 마사지가 아닌 '졸림'으로 읽힘.
- **`shotC.mp4` (5.0s, 완전 이완 엔딩)**
  - `0.0–5.0s`: 5초 풀백 내내 눈·입·손·가슴(호흡)이 완전히 멈춘 밀랍인형/마네킹 상태. 무중력 각도인데 몸통이 등받이에 파묻히지 않고 판자처럼 뜸.
  - `2.5–4.5s`: 다리 마사지기 안 양말·발 경계가 뭉개지고 종아리 비율이 짧아짐. 드러나는 일체형 의자·바닥 조명 베이스가 `shotA` 및 실제품과 형태 불일치.
- **`shotD.mp4` (4.0s, 어깨 측면 클로즈업 — 치명적 물리 오류)**
  - `0.0–4.0s`: **힘의 방향과 위치가 완전히 역전됨.** 실제품은 등받이 뒤에서 2×2 롤러가 척추 양옆을 앞쪽으로 미는데, 여기선 **허공에 뜬 등/견갑골 바깥 스웨터 자체가 바깥쪽으로 혹 2개처럼 불룩 솟음**(에일리언/종양 인상).
  - `0.0–3.9s`: 오른쪽 어깨 끝만 등받이에 비스듬히 끼고 좌측 등은 아예 떠 있음. 4초간 혹이 이동·주무름 없이 제자리에 박힌 채 니트 픽셀만 자글거리고(AI shimmer), 진동에 따른 몸·표정 반응 전무.
- **`shotG.mp4` (4.0s, 엑스레이 블렌드 — 치명적 해부학 오류)**
  - `0.0–4.0s`: **앞뒤 전도(front/back flip) 대참사.** 얼굴·팔·의자는 정면 좌측 3/4(가슴 방향)인데, 투시된 **등 근육(승모근·척추)과 보라 롤러 4개가 가슴 정면 표면에 그대로 떠 있음**(심장·흉부를 긁는 사이보그 호러).
  - `0.5s, 2.0–2.5s`: 롤러가 레일·캐리지 없이 거미 다리처럼 분리 부유하며 회전·이동 없이 2D 흰 동심원 스티커만 2회 번쩍임. 왼팔 어깨 경계가 스웨터와 녹아내림.
- **`relax_ad_v1.mp4` (28.5s, 현재 편집본)**
  - `4.6–5.0s`: `shotA→B` 유령 겹침 디졸브. `7.9–8.3s`: 따뜻한 골드 거실 실사 → **새하얀 스튜디오 텅 빈 실제품 3D**로 급전환(의자 모델·조명 세계관 완전 단절).
  - `8.3–23.8s`: 전체의 55%(15.5초)가 지퍼 열림→단품 바퀴→검정 트랙→차가운 청색 의료풍 마네킹(고정 후면 앵글, 근육 변형 없음) 설명에 갇혀 시원함·고급감 실종. 마사지·호흡 SFX 부재.

## 2. 샷별 판정
| 대상 | 판정 | 핵심 사유 |
|---|---|---|
| `shotA.mp4` | **다듬어 사용** | 2.0–4.2s만 짧게 활용(단, 실제품 외관 일치 필수 시 폐기 후 교체) |
| `shotB.mp4` | **다듬어 사용** | 1.8–3.8s 내쉼→미소 2초만 채택(앞 정적 구간 컷, 호흡 SFX 보강) |
| `shotC.mp4` | **폐기** | 5초 무호흡 마네킹 정지, 발받침 뭉개짐, `shotA`·실제품과 의자 불일치 |
| `shotD.mp4` | **폐기** | 등 바깥으로 혹 솟음(물리 역전), 롤러 위치 오류, 진동 반응 전무 |
| `shotG.mp4` | **폐기** | 가슴 앞면에 등 근육·롤러 노출(앞뒤 전도), 분리 부유 기구, 2D 파문 |
| `relax_ad_v1.mp4` | **폐기(재편집)** | 3개 이질적 톤·의자 단절, 16초간 차가운 기계 설명으로 고객 피드백 역행 |

## 3. AI 실사 vs 3D 분업 및 대체 샷 아이디어 (4안)
- **분업 원칙**: **AI 실사**는 제품 전신·접촉면·기구를 프레임 밖으로 숨기고 **얼굴·목선·어깨 상단·손의 호흡/이완 리액션**만 담당. **3D**는 **실제품 외형 + 등 뒤 척추 양옆 2×2 보라 롤러 + 근육 소프트바디 압입/진동 + 다이내믹 오빗**을 담당하되, 차가운 청색 의료풍을 버리고 실사와 통일된 **다크 차콜 + 웜 앰버 림라이트(A2 톤)**로 리라이팅. 암전 대신 어깨·카메라 모멘텀 매치컷 + 호흡·저주파 진동 SFX 결합.

1. **[AI 실사] 어깨 힘 빠짐 & 손끝 이완 매치컷 (`shotA` 대체)**
   - **구성**: 우측 전방 45° 미디엄 클로즈업(가슴~머리, 의자 외피는 가장자리만 노출). 깊은 날숨과 함께 굳은 양어깨가 아래로 2~3cm 툭 내려앉고 팔걸이 위 쥔 손가락이 스르륵 풀림. 45°→정면 느린 돌리인.
   - **AI 프롬프트 요지**: `Medium close-up 45-deg of a Korean man in his 50s leaning into a dark taupe leather headrest, warm golden floor-lamp rim light, twilight penthouse. He exhales slowly as tense shoulders visibly drop into soft leather indentation and fingers unclench softly. Subtle chest breathing, smooth slow dolly-in, shallow DOF, 24fps.`
2. **[AI 실사] 압박·저주파 진동에 반응하는 목선·턱선 타이트 (`shotD` 대체)**
   - **구성**: 우측 측전방 30° 타이트 클로즈업(눈가·턱선·목·승모근 상단, 등 뒤/롤러 미노출로 물리 오류 차단). 깊은 지압과 미세 진동에 턱이 살짝 들리며 입술 사이로 시원한 한숨, 목 힘줄이 풀리며 어깨에 미세 리듬 진동 전달. 목→눈가 부드러운 아크업.
   - **AI 프롬프트 요지**: `Tight cinematic three-quarter close-up of a Korean man's jawline, neck, and upper trapezius pressed flush against plush grey-taupe headrest. Subtle rhythmic micro-vibration through shoulders from deep back massage—chin lifts slightly, releasing an exhale of relief through parted lips, neck tension melting. Warm amber rim light, natural skin texture, smooth upward arc, no lumps on sweater.`
3. **[3D CG] 후측면 3/4 오빗 + 근육 압입·쥐어짜기 X-ray (`shotG`·기존 3D 대체)**
   - **구성**: 등 뒤 우측 3/4에서 어깨 너머로 25° 다이내믹 오빗하며 타이트 줌인. 다크 차콜·골드 림라이트 반투명 인체 **등 뒤**에서 실제 2×2 보라 롤러가 승모근·척추기립근을 **앞으로 깊게 눌러 함몰·쥐어짜는 소프트바디 변형** + 미세 진동 파동 + 접촉부만 따뜻한 골드 온열 글로우. (AI 단독 생성 금지, 3D 전용).
   - **전환 보조용 AI 인서트 프롬프트 요지(선택)**: `Macro close-up of beige knit shoulder resting flush on taupe leather headrest cushion compressing gently from deep kneading behind, warm amber rim light, subtle fabric motion.`
4. **[AI 실사→실제품 3D 합성] 손끝 이완 틸트업 & 살아있는 호흡 엔딩 (`shotC` 대체)**
   - **구성**: 팔걸이 위 풀린 손에서 시작해 로우앵글로 얼굴까지 부드럽게 틸트업(AI 실사 3초: 느린 가슴 호흡·눈꺼풀 미세 움직임 포함) → 마지막 2초만 실제품 3D 리클라이닝 전신 풀백과 로고로 연결해 제품 일치 확보.
   - **AI 프롬프트 요지**: `Low-angle tracking shot gliding from a relaxed man's open hand on a grey leather armrest up to his deeply peaceful smiling face resting in a plush headrest, visible slow breathing chest rise, warm golden lamp bokeh and Seoul dusk skyline, natural micro-movements, luxury commercial.`

## 4. 종합 점수
- **상업 품질: 4.0 / 10** (`relax_ad_v1` 기준; `shotD·G` 투입 시 **2.5 / 10**). `shotB` 조명·질감만 상업권이며, 의자 모델 불일치·3개 이질적 톤 단절·정지 마네킹(`shotC`)·물리/해부학 파탄(`shotD·G`)으로 현 상태 집행 불가.
- **시원함·고급감 전달: 3.5 / 10**. 거실 조명 고급감(6.5) 대비 핵심인 **'시원함·쾌감'(2.0)**이 결정적으로 부족. 16초간 차가운 부품·마네킹 설명이 흐름을 끊고, 실사 샷에 압박·진동·근육 이완 반응과 사운드가 빠져 안마 체감이 전달되지 않음.
