// Local-only, frame-indexed render. Browser requests are fulfilled from disk.
import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'
import { spawn, execFileSync } from 'node:child_process'
import { once } from 'node:events'
import { createHash } from 'node:crypto'
import puppeteer from 'puppeteer-core'
import probe from '@ffprobe-installer/ffprobe'

const base = import.meta.dirname,
  root = path.dirname(base)
const ffmpeg = process.env.FFMPEG || path.join(os.homedir(), '.local/bin/ffmpeg')
const chrome = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const [task = 'qc', target = 'both', ...options] = process.argv.slice(2)
const products = { pillow: 'zespa_sleep_pillow_v3', shoe: 'zespa_airshoe' }
const selected = Object.entries(products).filter(([k, id]) => [k, id, 'both'].includes(target))
if (!selected.length || !['qc', 'video', 'verify', 'sample'].includes(task))
  throw Error('qc|sample|video|verify [both|pillow|shoe] [sample times...]')
const ff = (args, input) =>
  execFileSync(ffmpeg, ['-v', 'error', '-y', ...args], { input, maxBuffer: 64 * 1024 * 1024 })
function tile(images, file, columns = 2, width = 800) {
  const grid = columns + 'x' + Math.ceil(images.length / columns)
  ff(
    [
      '-f',
      'image2pipe',
      '-c:v',
      'png',
      '-i',
      '-',
      '-vf',
      'scale=' + width + ':-1:flags=lanczos,tile=' + grid + ':padding=4:margin=4:color=0x30343b',
      '-frames:v',
      '1',
      '-q:v',
      '2',
      file,
    ],
    Buffer.concat(images),
  )
}
function verify(video, qc, { width, height, fps, duration_s }) {
  const data = execFileSync(probe.path, [
    '-v',
    'error',
    '-count_frames',
    '-show_streams',
    '-show_format',
    '-of',
    'json',
    video,
  ])
  const { streams, format } = JSON.parse(data),
    v = streams[0]
  console.log(
    path.basename(video),
    v.codec_name,
    v.width,
    v.height,
    v.pix_fmt,
    v.avg_frame_rate,
    v.nb_read_frames,
    format.duration,
    's',
    streams.length,
    'stream',
  )
  if (
    streams.length !== 1 ||
    v.codec_name !== 'h264' ||
    v.pix_fmt !== 'yuv420p' ||
    v.width !== width ||
    v.height !== height ||
    v.avg_frame_rate !== fps + '/1' ||
    +v.nb_read_frames !== fps * duration_s ||
    +format.duration !== duration_s
  )
    throw Error('Output mismatch')
  fs.writeFileSync(path.join(qc, 'ffprobe.json'), data)
  ff([
    '-i',
    video,
    '-vf',
    'select=eq(mod(n\\,' +
      fps +
      ')\\,' +
      Math.floor(fps / 2) +
      '),scale=480:270:flags=lanczos,tile=4x6:padding=4:margin=4:color=0x30343b',
    '-frames:v',
    '1',
    '-q:v',
    '2',
    path.join(qc, 'video_contact.jpg'),
  ])
  ff([
    '-i',
    video,
    '-vf',
    'select=eq(n\\,0)+eq(n\\,' +
      (fps * duration_s - 1) +
      '),scale=960:540:flags=lanczos,tile=1x2:padding=4:color=0x30343b',
    '-frames:v',
    '1',
    '-q:v',
    '2',
    path.join(qc, 'first_last.jpg'),
  ])
}
async function init(browser, key, spec) {
  const page = await browser.newPage()
  await page.setViewport({ width: spec.output.width, height: spec.output.height })
  const errors = []
  page.on('pageerror', (e) => {
    console.error(e)
    errors.push(String(e))
  })
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
    console.log(m.text())
  })
  await page.setRequestInterception(true)
  const origin = 'http://127.0.0.1/'
  const html =
    '<link rel="icon" href="data:,"><script type="importmap">' +
    JSON.stringify({
      imports: {
        three: '/node_modules/three/build/three.module.js',
        'three/addons/': '/node_modules/three/examples/jsm/',
      },
    }) +
    '</script>'
  page.on('request', (req) => {
    const url = req.url()
    if (url === origin) return req.respond({ contentType: 'text/html; charset=utf-8', body: html })
    if (!url.startsWith(origin) || !/^[-a-zA-Z0-9_./]+\.js$/.test(url.slice(origin.length)))
      return req.abort()
    const file = path.resolve(base, url.slice(origin.length))
    if (!file.startsWith(base + '/') || !fs.existsSync(file)) return req.abort()
    return req.respond({ contentType: 'text/javascript; charset=utf-8', body: fs.readFileSync(file) })
  })
  await page.goto(origin)
  await page.evaluate(
    async (key, spec) => {
      const { studio } = await import('./studio.js')
      const { build } = await import('./' + key + '.js')
      await studio(spec, build)
      await document.fonts.ready
    },
    key,
    spec,
  )
  async function frame(i) {
    const base64 = await page.evaluate((index) => window.renderFrame(index), i)
    if (errors.length) throw Error(errors.join('\n'))
    return Buffer.from(base64, 'base64')
  }
  return { page, frame }
}
async function encode(frame, video, { fps, duration_s }) {
  const tmp = video.replace('.mp4', '.partial.mp4')
  const encoder = spawn(
    ffmpeg,
    [
      '-v',
      'error',
      '-y',
      '-f',
      'image2pipe',
      '-c:v',
      'png',
      '-framerate',
      String(fps),
      '-i',
      'pipe:0',
      '-an',
      '-vf',
      'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
      '-colorspace',
      'bt709',
      '-color_trc',
      'bt709',
      '-color_primaries',
      'bt709',
      '-c:v',
      'libx264',
      '-crf',
      '18',
      '-preset',
      'medium',
      '-movflags',
      '+faststart',
      tmp,
    ],
    { stdio: ['pipe', 'ignore', 'inherit'] },
  )
  const done = once(encoder, 'close')
  const start = Date.now()
  try {
    for (let i = 0; i < fps * duration_s; i++) {
      const data = await frame(i)
      if (!encoder.stdin.write(data)) await once(encoder.stdin, 'drain')
      if ((i + 1) % 60 === 0)
        console.log(
          path.basename(video),
          i + 1,
          '/',
          fps * duration_s,
          ((Date.now() - start) / 1000).toFixed(1) + 's',
        )
    }
    encoder.stdin.end()
    const [code] = await done
    if (code !== 0) throw Error('encoder failed ' + code)
    fs.renameSync(tmp, video)
  } finally {
    if (!encoder.stdin.writableEnded) encoder.stdin.end()
    await done
    fs.rmSync(tmp, { force: true })
  }
}
const browser =
  task === 'verify'
    ? null
    : await puppeteer.launch({
        executablePath: chrome,
        headless: true,
        args: [
          '--disable-background-networking',
          '--disable-component-update',
          '--disable-sync',
          '--no-first-run',
          '--disable-default-apps',
          '--enable-gpu',
          '--ignore-gpu-blocklist',
          '--disable-renderer-backgrounding',
          '--disable-background-timer-throttling',
          '--disable-dev-shm-usage',
        ],
      })
try {
  for (const [key, id] of selected) {
    const spec = JSON.parse(fs.readFileSync(path.join(root, 'specs', id + '_spec.json')))
    const dir = path.join(root, 'out', id),
      qc = path.join(dir, 'qc'),
      video = path.join(dir, id + '.mp4')
    fs.mkdirSync(qc, { recursive: true })
    if (task === 'verify') {
      verify(video, qc, spec.output)
      continue
    }
    const { page, frame } = await init(browser, key, spec)
    if (task === 'video') {
      await encode(frame, video, spec.output)
      await page.close()
      verify(video, qc, spec.output)
    } else {
      const times = task === 'qc' ? spec.qc_times_s : options.map(Number),
        images = []
      for (const [n, t] of times.entries()) {
        const png = await frame(Math.round(t * spec.output.fps))
        images.push(png)
        if (task === 'qc') fs.writeFileSync(path.join(qc, spec.qc_stills[n] + '.png'), png)
      }
      if (task === 'qc') {
        tile(images, path.join(qc, 'stills_contact.jpg'))
        for (const [index, times] of (spec.qc_detail_times_s || []).entries()) {
          const samples = []
          for (const t of times) samples.push(await frame(Math.round(t * spec.output.fps)))
          tile(samples, path.join(qc, 'details_' + (index + 1) + '.jpg'), 3, 608)
        }
        const hash = (buf) => createHash('sha256').update(buf).digest('hex')
        if (hash(images[0]) !== hash(await frame(Math.round(times[0] * spec.output.fps))))
          throw Error('Non-repeatable first still')
        console.log(id, 'repeat frame OK', hash(images[0]))
      } else tile(images, path.join(qc, 'sample.jpg'), 3, 576)
    }
    if (!page.isClosed()) await page.close()
  }
} finally {
  await browser?.close()
}
