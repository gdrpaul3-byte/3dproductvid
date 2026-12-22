# 저작자 표시와 변경 내역

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[BodyParts3D 공식 라이선스 및 표기 지침](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html) · [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) · [라이선스 전문](https://creativecommons.org/licenses/by/4.0/legalcode)

[2026-11-26 LSDB Archive 공식 공지](https://dbarchive.biosciencedbc.jp/update_histories/180)에 따르면 일부 OBJ 헤더에 남은 CC BY-SA 2.1 Japan은 이전 표기이며, 이 시스템에서 제공하는 BodyParts3D 데이터에 현재 유효한 라이선스는 **CC BY 4.0**이다.

## 사용 데이터와 변경 내용

- 제공된 BodyParts3D 4.0의 `isa_BP3D_4.0_obj_99.zip`에서 [대응표](PARTS.md)의 132개 요소를 사용했다. `isa_parts_list_e.txt`와 `isa_element_parts.txt`로 명칭과 요소 식별자를 대조했다.
- 뼈와 추간판은 원본 mm 좌표와 형태를 유지했다. 피부와 근육의 접촉부만 삼각형을 세분하고, 롤러 표면을 따라 앞쪽으로 변위시켰다. 표시용 법선, 색, 투명도, 피부 도트와 림, 접촉부 음영, 화면 밖 감쇠 및 단면 효과를 적용했다.
- 기구는 이 저장소의 `blender/chair` 4차 모델과 리그를 불러와 배치했다. 암 각도, 캐리지 위치, 벨트 경로와 조명을 시안에 맞추고 인체 투시 렌더와 합성했다.
- 외부 해부 사이트의 코드, 이미지, 가공 메시는 사용하지 않았다. 실물 참고 영상의 화면이나 음원도 포함하지 않았다. 제품과 장면 구성에 대한 원저작자의 보증을 의미하지 않는다.

## 10초 인체 미리보기

위 BodyParts3D 표시와 라이선스는 두 MP4와 갱신 스틸에도 적용된다. 피부와 근육은 프레임마다 외주 위치를 따라 변형했고 뼈와 추간판은 고정했다. 확대 컷의 옅은 피하층과 그물 결은 피부와 근육 사이를 보여 주려고 추가한 단면 연출이다. 원본에 포함된 조직 표본을 나타내지 않는다.

영상용 기구는 읽기 전용 스냅샷 `blender/chair_r4`에서 가져왔다. 설치 높이와 전진량, 암 각도, 좌우 폭, 회전과 조명, 투시 농도 및 보라색 외주의 회전 결을 장면에 맞게 조정했다. 문구 버전에는 Apple SD Gothic Neo를 사용했다.

## 2차 인체 미리보기

동일한 BodyParts3D 저작자 표시와 CC BY 4.0 조건을 적용했다. 골격과 추간판은 고정하고 피부·근육의 압입 곡선을 바꿨다. 카메라에 따른 가림, 단면 투명도, 근육 경계 필터와 색·빛을 수정했다. 피하층의 격자 무늬를 제거했고 누락된 광배근은 새로 만들지 않았다. 기구는 읽기 전용 4차 스냅샷을 사용해 벨트 경로, 암 자세, 자전 재질과 섀시 투시를 조정했다. 고지 문구의 크기와 받침을 변경했다.

## 3차 인체 미리보기

위 BodyParts3D 저작자 표시와 CC BY 4.0 조건은 3차의 두 MP4, 스틸과 검수 이미지에도 적용된다. 4차 기구 스냅샷과 2차에 사용한 해부 형상을 재사용했다. 컷 안에서 카메라를 고정하고 피부 도트와 근섬유 무늬의 기준 좌표, 피하층 단면 음영과 공간 필터를 조정했다. 롤러 전진량과 피부·근육의 국소 변형 및 복원 곡선을 변경했다. 뼈와 추간판은 고정했으며 광배근을 추가하지 않았다. 안내 문구와 검수용 단면 비교표에는 Apple SD Gothic Neo를 사용했다.

## 4차 인체 미리보기

위 BodyParts3D 저작자 표시와 CC BY 4.0 조건은 4차 영상 두 편과 검수 이미지에도 적용된다. 원본 근육과 피부의 간격을 유지하고 연조직을 나타내는 투명도와 색 그라데이션을 조정했다. 단면의 계단 현상을 줄이고 압입부에 옅은 크림색 테두리를 적용했다. 뼈와 추간판은 고정했고 누락된 광배근은 추가하지 않았다.

기구는 `blender/chair`의 모델·허브·재질과 다크 조명을 사용했다. 인체에 맞춰 조명, 노출, 투명도와 전진량을 조절하고 후면 동작을 연장했다. 기구 영상과의 비교표에만 제공된 `combo1/preview.mp4`의 기구 프레임을 발췌했다. 인체 영상에는 기구 영상의 픽셀이나 소리를 넣지 않았다. 안내와 검수 이미지에는 Apple SD Gothic Neo를 사용했다.

## relax insert

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [사용 부위와 누락 부위](PARTS.md)

인체 인서트 두 영상과 스틸에서 기존 인체에 피부·근육의 국소 눌림과 복원, 표면 섬유와 도트, 반투명 음영과 청백색 빛결을 적용했다. 뼈와 추간판은 고정했다. 기구는 프로젝트의 롤러·허브·암과 금속 재질을 사용하고 시점, 조명, 노출, 투시 범위와 동작을 조정했다. 안내 문구와 검수 시트 서체는 Apple SD Gothic Neo다.

## relax insert 2차

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [사용 및 누락 부위](PARTS.md)

두 영상과 대표 스틸에서 원본 피부의 뒤통수, 목, 어깨까지 보이게 시점을 바꾸고 피부의 점 밀도와 반사광을 조절했다. 기존 승모근·능형근·척추기립근에 따뜻한 회색과 옅은 살구색의 반투명 음영을 입혔다. 근육결과 이완 시 청백색 빛은 표면 음영으로 표현했다. 피부·근육의 국소 변형은 1차와 같다. 광배근은 추가하지 않았다. 기구와 서체 출처는 1차와 같다.

## relax insert 3차

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [사용 및 누락 부위](PARTS.md)

기존 인체에 접촉부 눌림과 부풀림, 근육의 안쪽 이동과 탄성 복원, 진동에 따른 물결과 어깨 윤곽의 하강을 적용했다. 피부와 근육만 변형하고 골격과 추간판은 고정했다. 청백색 조명과 섬유 음영, 네 개의 카메라 경로, 심도와 모션 블러를 추가했다. 기구의 롤러, 허브, 암은 프로젝트의 원본 형상과 재질을 사용했다. 안내 문구 및 검수 이미지 서체는 Apple SD Gothic Neo다.

## relax insert 4차

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [부위와 누락 내역](PARTS.md)

피부, 승모근과 척추기립근에 반투명 펄 음영, 접촉 변형과 복원, 감쇠하는 파문과 이완 시의 청백색 빛결을 적용했다. 척추·추간판은 고정하고, 갈비뼈와 어깨뼈는 더 옅게 보이도록 조정했다. 광배근은 추가하지 않았다. 프로젝트의 원본 롤러·허브와 암을 사용했다. 연구 자료에서 연출 기법만 참고했다. 검수 시트의 글꼴은 Apple SD Gothic Neo다. 영상에는 글자나 음원이 없다.

## relax insert 5차

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [원본 부위와 누락 내역](PARTS.md)

등 피부와 원본 승모근·척추기립근의 접촉 변위, 롤러 주위 융기와 중앙 쥐어짜임, 도트 간격, 측면의 광학 단면 및 풀릴 때의 섬유 간격을 수정했다. 척추, 추간판과 다른 뼈의 형상 및 위치는 고정했다. 광배근은 추가하지 않았다. 기구는 프로젝트의 기존 롤러, 베어링과 암을 사용했다. 검수 시트 글꼴은 Apple SD Gothic Neo다. 영상은 글자와 음원 없이 제작했다.

## relax insert 6차

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [부위별 원본과 누락 내역](PARTS.md)

원본 피부와 근육에 가압, 복원, 국소 변위 평활화, 반투명 도트 및 섬유 음영을 적용했다. 근육 끝의 광학 두께와 측면 단면의 윤곽을 조정했다. 뼈와 추간판을 고정하고 광배근은 추가하지 않았다. 프로젝트의 기존 암과 롤러, 허브를 사용했다. 검수 시트 글꼴은 Apple SD Gothic Neo다. 영상에는 문구나 음원이 없다.
