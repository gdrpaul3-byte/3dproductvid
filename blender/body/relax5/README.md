# relax insert 5차 재현

4차의 인체 데이터와 제작용 Mac의 기존 라이브러리, Blender, FFmpeg를 사용한다. 아래 명령은 저장소 루트 기준이며 한 번에 한 단계만 실행한다. Blender는 3스레드로 제한한다. 작업은 5차 전용 출력과 캐시만 바꾼다. 기구 소스가 바뀐 경우 [샷 제작 당시의 파일 해시](../../../out/body/relax_v5_source.json)를 먼저 대조한다.

```sh
bash blender/body/relax5/run.sh extract
bash blender/body/relax5/run.sh pathway motion
bash blender/body/relax5/run.sh pathway check
bash blender/body/relax5/run.sh beats
bash blender/body/relax5/run.sh lens
bash blender/body/relax5/run.sh plates --spp 7
bash blender/body/relax5/run.sh scene 03
```

- `score.py`의 연속 시간축에서 샷 구간과 가압을 설정한다. `pathway.py`는 좌우 암을 따로 맞추고 상하 롤러 쌍의 접촉 조건으로 암의 각도를 결정한다. 변형 후 매 프레임 삼각형 교차를 검사한다.
- `beats.py`는 각 박자의 해당 롤러 아래에서 피부의 국소 변위가 최대가 된 프레임을 고른다. [효과음 목록](../../../out/body/relax_v5_peaks.txt)의 첫 열은 인서트 자체의 시작 기준 초, 둘째 열은 2자리 샷 번호, 셋째 열은 최댓값으로 정규화한 깊이다. 동시 가압은 하나로 병합한다.
- `lens.py`의 패스 0~599가 본편이다. 600~659는 분할 화면의 오른쪽 패스이며 303~362와 같은 자세를 다른 카메라로 렌더한다. `section.py`가 측면에서 보이는 접촉 단면을 계산한다.
- 스틸에서 측면의 밀착과 외곽선, 05의 손바뀜, 07의 구도와 09의 밝기를 확인한다. 기구 재질이나 조명 변경 시 기구 패스는 새로 렌더한다. 카메라와 자세의 변경은 패스별로 구분해 다시 계산된다.

아래 단계는 스틸 검수 후 진행한다. Blender가 종료된 후 인체와 기구를 합성하고 무음 클린본 하나를 인코딩한다. `verify`에서 스틸과 영상의 같은 시점, 카메라 행렬, 뼈 좌표, 접촉 표본, 재생 시각과 09의 휘도를 확인하고 최종본을 공개한다.

```sh
bash blender/body/relax5/run.sh plates --spp 7 --batch
bash blender/body/relax5/run.sh movie
bash blender/body/relax5/run.sh verify
bash blender/body/relax5/run.sh curves
```

[대표 샷](../../../out/body/relax_v5_contact.jpg) · [가압 비교](../../../out/body/relax_v5_press.jpg) · [컷 경계](../../../out/body/relax_v5_edges.jpg) · [컷 목록](../../../out/body/relax_v5_cuts.txt)

마지막으로 결과를 직접 보고 전용 캐시의 파일 수와 크기를 확인한다. 정리는 영상 해시와 검증 파일이 맞는 경우에만 진행한다.

```sh
bash blender/body/relax5/run.sh clean
bash blender/body/relax5/run.sh clean --apply
```
