# relax insert 4차

이 빌드는 프로젝트에 준비된 BodyParts3D 인체 메시, 보간 및 깊이·교차 검사 라이브러리와 제작용 Mac의 Metal 지원 Blender, FFmpeg를 사용한다. 이전 인서트의 결과는 그대로 둔다. 루트에서 아래 단계를 순서대로 실행한다. 각 명령이 종료된 다음 단계로 넘어간다. Blender는 한 번에 하나, 3스레드로 설정했다.

```sh
bash blender/body/relax4/run.sh extract
bash blender/body/relax4/run.sh pathway motion
bash blender/body/relax4/run.sh pathway check
bash blender/body/relax4/run.sh lens
bash blender/body/relax4/run.sh plates --spp 7
bash blender/body/relax4/run.sh scene 03
```

1. 기구 원본 8개를 읽어 [체크섬](../../../out/body/relax_v4_source.json)을 기록하고 작업 전용 사본에서 롤러, 허브, 양쪽 암의 형상을 추출한다.
2. `pathway.py`에서 캐리지와 양팔의 자세, 접촉면의 회전량, 피부·근육 변위를 mm 단위로 계산한다. 600개 자세의 교차 검사와 뼈 해시 비교를 마친다.
3. `lens.py`가 샷별 고정 위치와 투영을 기록한다. 기구 패스 0~599는 본편 프레임 번호와 같다. 600~659는 분할 화면 오른쪽에서 쓸 300~359의 후면 시점이다.
4. [세 번째 스틸 시트](../../../out/body/relax_v4_look_03.jpg)에서 접근, 후사면의 여백, 눌림, 척추의 가시성과 이완 시의 명부를 확인한다. 재질·조명·원본이 바뀌면 기존 기구 렌더 캐시를 재사용하지 않는다.

검수 후 모든 기구 패스를 순차 렌더한다. `movie`는 전용 캐시에서 각 패스를 읽어 해당 자세의 인체와 깊이를 합성하고 FFmpeg에 바로 전달한다. 샷을 섞거나 앞뒤 프레임을 보간하지 않는다. `verify`는 원본 스틸 대조, 카메라와 뼈 위치, 물림 깊이 및 스트림을 검증하고 완성본을 결과 경로로 옮긴다.

```sh
bash blender/body/relax4/run.sh plates --spp 7 --batch
bash blender/body/relax4/run.sh movie
bash blender/body/relax4/run.sh verify
```

[10샷](../../../out/body/relax_v4_contact.jpg) · [눌림과 복원](../../../out/body/relax_v4_press.jpg) · [각 샷의 처음과 끝](../../../out/body/relax_v4_edges.jpg) · [컷 목록](../../../out/body/relax_v4_cuts.txt)

최종 파일을 확인한 뒤 아래 두 명령으로 정리할 항목을 조회하고 삭제한다. `--apply`는 결과물의 해시와 필수 검수 기록을 확인하고 `blender/body/cache/relax_v4` 아래의 지정된 빌드 파일만 지운다.

```sh
bash blender/body/relax4/run.sh clean
bash blender/body/relax4/run.sh clean --apply
```
