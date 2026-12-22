# relax insert 6차 재현

루트에서 아래 명령을 순서대로 실행한다. 제작 때 사용한 BodyParts3D 입력과 공용 형상 데이터, Mac의 Blender와 FFmpeg를 사용한다. 제작용 스크립트의 해시는 [기구 원본 목록](../../../out/body/relax_v6_source.json)과 대조한다. 전용 작업 공간은 `blender/body/cache/relax_v6`이다. `run.sh`는 Blender의 스레드 수를 3으로 제한한다.

## 접촉 계산과 스틸

```sh
bash blender/body/relax6/run.sh extract
bash blender/body/relax6/run.sh pathway motion
bash blender/body/relax6/run.sh pathway check
bash blender/body/relax6/run.sh beats
bash blender/body/relax6/run.sh lens
bash blender/body/relax6/run.sh plates --spp 7
bash blender/body/relax6/run.sh scene 01
```

- `score.py`가 연속적인 가압 시간과 높이를 정한다. `pathway.py`에서 자세를 맞춘 뒤, 롤러와 암의 표면을 경계 조건으로 사용해 피부와 근육의 움직임을 계산한다. 최종 정점과 삼각형으로 기구 교차를 검사한다. `beats.py`가 네 롤러 아래의 정점에서 국소 함몰이 가장 깊은 시각을 구한다.
- `lens.py`의 0~599는 본편, 600~659는 분할 화면 오른쪽이다. 추가 패스의 자세는 f309~368과 같다. `section.py`에서 03과 06의 광학 단면을 만들고 가압된 두 롤러 사이 곡선을 검사한다.
- `scene 01`이 만든 시트에서 03과 06의 외피 곡선, 04의 접촉 음영, 05의 교대, 07의 외곽, 08의 융기, 09의 밝기를 확인한다. 변경한 기구 패스는 같은 카메라, 자세, 샘플 수라도 조명이나 모델이 달라지면 새로 계산해야 한다.

## 영상과 대조

스틸 검사 후 아래 단계를 실행한다. 기구 패스가 끝나고 Blender가 종료된 뒤 인체 합성과 인코딩을 시작한다.

```sh
bash blender/body/relax6/run.sh plates --spp 7 --batch
bash blender/body/relax6/run.sh scene 02 128 326 327 343 352 361 394 560
bash blender/body/relax6/run.sh movie
bash blender/body/relax6/run.sh verify
bash blender/body/relax6/run.sh curves
bash blender/body/relax6/run.sh compare
```

`movie`에서 카메라와 정점·깊이·대표 스틸의 일치를 확인하며 FFmpeg에 바로 전달한다. `verify`는 MP4를 다시 읽어 모든 프레임의 재생 시각과 09의 휘도 등을 확인한다. `compare`는 5차와 6차의 인코딩 결과에서 동일한 위치의 실루엣을 비교한다. 이전 버전의 검증 파일과 영상은 읽기 전용으로 참조한다.

[대표 샷](../../../out/body/relax_v6_contact.jpg) · [피부 눌림](../../../out/body/relax_v6_press.jpg) · [컷 전후](../../../out/body/relax_v6_edges.jpg) · [비교](../../../out/body/relax_v6_comparison.jpg) · [효과음용 피크](../../../out/body/relax_v6_peaks.txt)

영상의 시작과 끝, 시트와 검증 결과를 확인한다. 아래 정리는 검증한 영상의 해시가 맞을 때만 6차의 임시 파일에 적용된다.

```sh
bash blender/body/relax6/run.sh clean
bash blender/body/relax6/run.sh clean --apply
```
