# relax insert 2차

제작용 Mac에서 기존 인체 메시 캐시와 충돌 검사 라이브러리를 사용한다. 기구 소스 8개는 읽어 온 시점의 [해시](../../../out/body/relax_v2_source.json)로 식별한다. 동작은 1차와 같고 카메라, 재질과 합성은 2차 전용이다. 아래 명령은 저장소 루트에서 한 줄씩 실행한다. 같은 이름의 2차 결과가 교체된다.

```sh
bash blender/body/relax2/run.sh extract
bash blender/body/relax2/run.sh pathway motion
bash blender/body/relax2/run.sh pathway check
bash blender/body/relax2/run.sh gaps
bash blender/body/relax2/run.sh study
bash blender/body/relax2/run.sh plates --spp 10
bash blender/body/relax2/run.sh portrait 04
```

실제 피부와 첫 프레임 및 끝 프레임 롤러의 범위를 이용해 카메라를 맞춘다. [스틸 시트](../../../out/body/relax_v2_look_04.jpg)에서 머리와 양 어깨, 네 롤러, 두 번의 눌림과 청백색 잔광을 확인한다. 스틸을 승인한 후에만 다음 단계를 실행한다. Blender는 한 번에 한 프로세스만 사용하며 스레드 수는 3이다.

```sh
bash blender/body/relax2/run.sh plates --spp 10 --batch
bash blender/body/relax2/run.sh movie
bash blender/body/relax2/run.sh verify
```

검증은 두 편을 모두 디코딩하고 1차 및 4차 영상 해시, 편집 여백과 기하 검사 결과를 확인한 뒤 파일을 옮긴다. [첫 1초](../../../out/body/relax_v2_first_second.jpg), [전체 흐름](../../../out/body/relax_v2_contact.jpg)과 [문구](../../../out/body/relax_v2_notice.jpg)를 확인하고 아래 명령으로 전용 캐시만 정리한다.

```sh
bash blender/body/relax2/run.sh clean
bash blender/body/relax2/run.sh clean --apply
```
