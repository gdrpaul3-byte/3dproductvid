# relax insert 3차

기존 제작용 Mac의 인체 메시, 충돌 검사 라이브러리, Metal 지원 Blender와 로컬 FFmpeg를 사용한다. 저장소 루트에서 다음 명령을 한 줄씩 실행한다. 각 단계는 같은 이름의 3차 파일을 교체한다. Blender는 한 번에 하나만 실행하며 스레드를 3개로 제한한다.

```sh
bash blender/body/relax3/run.sh extract
bash blender/body/relax3/run.sh pathway motion
bash blender/body/relax3/run.sh pathway check
bash blender/body/relax3/run.sh lens
bash blender/body/relax3/run.sh plates --spp 8
bash blender/body/relax3/run.sh scene 03
```

기구는 처음에 동결한 [원본 8개](../../../out/body/relax_v3_source.json)에서 가져온다. 동작은 mm 단위다. `pathway.py`에서 캐리지 이동, 양쪽 암 조임, 두드림과 이완을 계산한다. 360개 자세에 대해 변형된 인체와 기구를 검사한다. `lens.py`가 각 컷의 보간을 검사하고 디졸브용 시점을 구분한다. 내부 번호 360~377은 두 전환에 필요한 두 번째 시점이다.

[스틸 시트](../../../out/body/relax_v3_look_03.jpg)에서 상체 윤곽, 두 롤러의 가시성, 피부 접촉, 물결과 최종 잔광을 확인한 뒤 아래 순서로 진행한다. 카메라나 동작이 바뀌면 해당 프레임을 다시 렌더한다. 재질, 조명, 소스를 교체할 때는 새 캐시로 시작한다.

```sh
bash blender/body/relax3/run.sh plates --spp 8 --batch
bash blender/body/relax3/run.sh movie
bash blender/body/relax3/run.sh reaction
bash blender/body/relax3/run.sh verify
bash blender/body/relax3/run.sh tags
```

Blender가 완전히 끝난 뒤 한 프로세스에서 인체를 합성하고 FFmpeg로 클린본을 인코딩한다. `reaction`은 같은 피부 정점의 이동을 집계한다. `verify`는 왼쪽 아래 문구와 롤러의 겹침을 검사하고 클린본의 YUV 영상에 문구를 합성한다. 두 영상을 전부 디코딩하고 1차·2차와 기존 인체 4차의 영상 해시도 확인한다. 검증이 완료된 영상만 결과 폴더로 옮긴다.

`tags`는 BT.709 색상 메타데이터를 맞추고 변환 전후에 디코딩한 360개 프레임의 해시를 대조한다.

[검수 시트](../../../out/body/relax_v3_contact.jpg) · [전환](../../../out/body/relax_v3_transitions.jpg) · [피부와 어깨 변위](../../../out/body/relax_v3_reaction.jpg) · [안내 문구](../../../out/body/relax_v3_notice.jpg)

마지막 두 명령은 이번 작업 전용 임시 파일을 확인하고 정리한다. `--apply`는 완성본 해시와 검수 파일을 다시 대조한 뒤 삭제한다.

```sh
bash blender/body/relax3/run.sh clean
bash blender/body/relax3/run.sh clean --apply
```
