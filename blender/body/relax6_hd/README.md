# relax insert 6차 1080p

960×540 제작 코드는 그대로 두고 이 경로에서만 1920×1080 투영과 셰이딩을 수행한다. 기존 제작용 Mac의 Metal, Blender, Python과 FFmpeg를 사용한다. 작업 디렉터리는 저장소 루트다. 단계별로 한 프로세스가 끝난 후 다음 단계를 실행한다. 출력 접두사는 `relax_v6_1080_`이며 임시 데이터는 `blender/body/cache/relax_v6_hd`에 둔다.

## 원본 일치 확인

```sh
bash blender/body/relax6_hd/run.sh extract
bash blender/body/relax6_hd/run.sh motion
bash blender/body/relax6_hd/run.sh motion check
bash blender/body/relax6_hd/run.sh lens
```

`extract`는 기존 영상과 산출물 해시를 보관하고 같은 버전의 기구 파일 8개를 사용한다. 이미 같은 이름으로 배포한 최종본이 있으면 중단한다. 다시 제작할 때는 납품본이 없는 별도 작업 사본에서 실행한다. `motion`은 540p의 score와 pathway 코드를 그대로 불러온다. 600개 자세·변형·삼각형 교차 검사 결과와 음향 피크 13개가 원본과 일치해야 한다. 카메라 중심 좌표는 픽셀 중앙을 기준으로 2배 확대하며 모델과 시점은 유지한다.

## 검수용 스틸과 본 렌더

```sh
bash blender/body/relax6_hd/run.sh plates --spp 12
bash blender/body/relax6_hd/run.sh scene 01
bash blender/body/relax6_hd/run.sh compare
```

검수용 15개 프레임에 06 오른쪽의 3개 시점을 더해 18장의 기구 패스를 준비한다. `scene`은 1080p 표면과 기구를 합성한다. 스틸 시트와 임시 폴더의 `proofNNN.png`에서 기구의 광택, 외피 굴곡, 섬유 및 척추 경계를 대조한다. 540p 파일은 비교용으로만 연다.

```sh
bash blender/body/relax6_hd/run.sh plates --spp 12 --batch
bash blender/body/relax6_hd/run.sh movie
bash blender/body/relax6_hd/run.sh encode
bash blender/body/relax6_hd/run.sh verify
bash blender/body/relax6_hd/run.sh detail
bash blender/body/relax6_hd/run.sh extrema
```

Blender는 `-t 3` 단일 프로세스로 실행한다. 660개 기구 패스 중 자세, 투영, 해상도, 샘플 수가 같은 검수 프레임은 재사용한다. 조명이나 재질이 바뀌었을 때는 이 캐시를 사용하지 않는다. 합성은 한 프레임씩 처리하며 샷마다 임시 비압축 스트림 하나를 남긴다. 필요 공간은 약 4GiB 외에 시스템 작업 여유분이다. 인코딩은 샷 순서대로 스트림을 읽으며 시간 보간은 없다. 매 컷에서 키프레임을 시작한다.

## 비교와 정리

`verify`가 H.264 표시 시각을 검사한 뒤 두 파일을 동시에 한 프레임씩 읽는다. 1080p를 2×2 면적 평균으로 축소해 프레임별로 BGR 8비트 차이를 기록한다. 시트에서만 540p를 Lanczos로 확대한다. 최종 비교 시트, 임시 검수 프레임과 연속 프레임 크롭을 확인한 후 아래 단계로 캐시를 정리한다.

```sh
bash blender/body/relax6_hd/run.sh clean
bash blender/body/relax6_hd/run.sh clean --apply
```

[납품 영상](../../../out/body/relax_insert_v6_1080_clean.mp4) · [대조 시트](../../../out/body/relax_v6_1080_compare.jpg) · [연속 프레임](../../../out/body/relax_v6_1080_detail.jpg) · [검사 기록](../../../out/body/relax_v6_1080_validation.json)
