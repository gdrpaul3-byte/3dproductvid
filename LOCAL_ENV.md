# LOCAL_ENV.md — 이 맥에서 돌릴 때 (AGENTS.md·docs의 /workspace 경로 대신 이것을 쓴다)

| 도구 | 경로 |
|---|---|
| 작업 루트 | /Users/sunwhikim_macmini1/games/3dvideo-astra/repo |
| 산출물 | ./out/<project>/ (qc_stills, contact sheet, mp4) — git에는 넣지 않음 |
| Node | `~/.local/bin/node` v22, npm `~/.local/bin/npm` |
| ffmpeg | `~/.local/bin/ffmpeg` (ffprobe 없음 → `ffmpeg -i`로 확인하거나 필요하면 설치) |
| Chrome | `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` (Apple M4 GPU, headless=new, WebGL 하드웨어 가속) |
| Blender | `/Applications/Blender.app/Contents/MacOS/Blender` (5.3.1) — 히어로 스틸용 보조 |
| Python | python3.12 (`~/.local/bin/python3.12`) |
| 기존 렌더러 `/workspace/sleeping-otter/...` | 이 맥에 없음. puppeteer-core로 직접 새로 만든다 |

- npm 의존성(three, puppeteer-core 등)은 `render/package.json`에 두고 로컬 설치.
- 프레임은 PNG로 쌓지 말고 ffmpeg stdin(image2pipe)으로 파이프.
