# 제스파 로컬 렌더

이 폴더에서 Node 22로 실행한다. Chrome과 ffmpeg 기본값은 저장소의 `LOCAL_ENV.md`를 따른다. 다른 경로에서는 실행 파일의 절대 경로를 `CHROME`, `FFMPEG` 환경 변수에 지정할 수 있다. ffprobe는 플랫폼에 해당하는 npm 바이너리를 쓴다.

```sh
export PATH="$HOME/.local/bin:$PATH"
npm ci --registry=https://registry.npmjs.org --no-audit --no-fund
npm run qc
```

스틸 여섯 장의 이름과 시각은 각 사양의 `qc_stills`, `qc_times_s` 순서다. `qc_detail_times_s`의 각 배열은 시각순으로 3열에 배치한 `details_1.jpg` 등으로 저장한다. `out/<project>/qc/` 안의 `stills_contact.jpg`, 원본 PNG와 세부 시트를 직접 확인하고, 수정한 경우 다시 스틸부터 렌더한다. 특정 시점의 전환을 확인하려면 초 단위 시각을 넘긴다.

```sh
node render.mjs sample pillow 4.5 8.5 18.8 19.1 19.35 21.3
node render.mjs sample shoe 5.25 9.3 11.2 13.5 16.97 20.5
```

검수를 통과한 뒤 전체 렌더를 실행한다. 각 명령 끝에 `pillow` 또는 `shoe`를 붙이면 해당 제품만 처리한다.

```sh
npm run video
npm run verify
```

- `render.mjs`는 Puppeteer에서 모듈 요청을 가로채 로컬 파일로 응답한다. 영상은 Chrome의 PNG 버퍼를 ffmpeg 입력으로 전달하고 인코더가 종료된 뒤 MP4로 확정한다.
- `studio.js`는 조명, 재질, 좌표 투영, 라벨 충돌 검사와 `window.renderFrame(i)`를 제공한다. 프레임은 0부터 시작한다. 스틸을 렌더할 때 마지막에 첫 프레임을 다시 계산해 PNG 해시를 비교한다.
- `pillow.js`는 `foam.js`, `rollers.js`, `cervical.js`를 조합한다. `sections.js`는 단일 본체의 클리핑과 스텐실 단면, 폼 기공과 딤플을 담당한다.
- `shoe.js`는 한 켤레의 외피와 투시 장면을 연출한다. `bladders.js`가 에어셀 안쪽 표면의 팽창과 단계별 점등을 제어한다. `trim.js`에서 두 제품의 패널과 에어슈 태그를, `thermal.js`에서 면상 패드를 만든다.
- `studio.js`의 스캔은 두 장면을 같은 카메라에서 렌더하고 밝은 경계선 위치에서 합성한다. 조명이 바뀌는 동안에도 흰색과 검은색 배경을 유지한다.
- `video`가 끝나면 자동으로 `verify`를 수행한다. 기존 영상을 검증할 때는 `verify`만 실행한다. 출력은 `qc/ffprobe.json`, 0.5초부터 1초 간격의 `qc/video_contact.jpg`, 첫 프레임과 끝 프레임을 모은 `qc/first_last.jpg`다.
