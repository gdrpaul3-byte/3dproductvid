# relax insert

이 폴더의 스크립트는 상위 `blender/body`의 인체 메시, 래스터라이저와 충돌 검사 라이브러리를 사용한다. 렌더 패스와 변형장은 `blender/body/cache/relax_v1`에만 만들고 기구 소스는 시작할 때 읽어 고정한다. 제작 당시의 원본 파일 해시는 [제작 기록](../../../out/body/relax_v1_source.json)에 있다.

## 재현

기존 메시 캐시가 있는 제작용 Mac에서 저장소 루트를 기준으로 아래 명령을 한 번에 하나씩 실행한다. Blender는 Metal과 3스레드를 사용한다. 이전 출력과 이름이 같으므로 다시 실행하면 인서트 v1의 해당 결과가 교체된다.

```sh
bash blender/body/relax/run.sh extract
bash blender/body/relax/run.sh pathway motion
bash blender/body/relax/run.sh pathway check
bash blender/body/relax/run.sh plates --spp 8
bash blender/body/relax/run.sh image 05
```

[최종 스틸 시트](../../../out/body/relax_v1_look_05.jpg)에서 구도, 눌림, 이완과 빛의 세기를 확인한다. 통과한 렌즈와 셰이더를 유지하며 다음 명령을 순서대로 실행한다.

```sh
bash blender/body/relax/run.sh plates --spp 8 --batch
bash blender/body/relax/run.sh movie
bash blender/body/relax/run.sh gaps
bash blender/body/relax/run.sh verify
bash blender/body/relax/run.sh report
```

검증 스크립트는 H.264 두 편을 끝까지 디코딩하고 확인된 파일만 결과 폴더로 옮긴다. [검수 시트](../../../out/body/relax_v1_contact.jpg)와 [안내 문구](../../../out/body/relax_v1_notice.jpg)를 확인한 뒤 캐시를 정리한다. `clean`은 예상 목록을 집계하고 `--apply`를 붙이면 영상 해시 검증 후 인서트 전용 임시 파일을 삭제한다.

```sh
bash blender/body/relax/run.sh clean
bash blender/body/relax/run.sh clean --apply
```
