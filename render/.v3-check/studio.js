import * as T from 'three'
export { T }
export const PI = Math.PI,
  tau = PI * 2,
  V = (...p) => new T.Vector3(...p)
export const sat = (x) => Math.max(0, Math.min(1, x)),
  mix = (a, b, t) => a + (b - a) * t
export function ease(a, b, t) {
  const x = sat((t - a) / (b - a))
  return x < 0.5 ? 4 * x * x * x : 1 - 4 * (1 - x) ** 3
}
export const step = (a, b, t) => {
  const x = sat((t - a) / (b - a))
  return x * x * (3 - 2 * x)
}
export const gauss = (x) => Math.exp(-x * x)
export const sp = (x, p) => Math.sign(x) * Math.abs(x) ** p
export function group(parent, name, ...pos) {
  const g = new T.Group()
  parent.add(g)
  g.name = name
  if (pos.length) g.position.set(...pos)
  return g
}
export const mat = (color, roughness = 0.68, extra = {}) =>
  new T.MeshStandardMaterial({ color, roughness, ...extra })
export const flat = (color, extra = {}) => new T.MeshBasicMaterial({ color, ...extra })
export function mesh(parent, geometry, m, ...pos) {
  const o = new T.Mesh(geometry, m)
  parent.add(o)
  if (pos.length) o.position.set(...pos)
  o.castShadow = o.receiveShadow = !m.transparent
  return o
}
export function ell(parent, m, x, y, z, a, b, c, segments = 32) {
  const o = mesh(parent, new T.SphereGeometry(1, segments, Math.max(12, segments / 2)), m, x, y, z)
  o.scale.set(a, b, c)
  return o
}
// Rows sampled as (position, optional uv in mm, optional linear occlusion).
export function surface(nx, ny, sample, flip = false) {
  const pos = [],
    uv = [],
    idx = [],
    color = []
  for (let j = 0; j <= ny; j++)
    for (let i = 0; i <= nx; i++) {
      const u = i / nx,
        v = j / ny,
        [x, y, z, s = u, t = v, ao = 1] = sample(u, v)
      pos.push(x, y, z)
      uv.push(s, t)
      color.push(ao, ao, ao)
      if (i < nx && j < ny) {
        const a = i + j * (nx + 1),
          b = a + nx + 1
        if (flip) idx.push(a, b, a + 1, b, b + 1, a + 1)
        else idx.push(a, a + 1, b, b, a + 1, b + 1)
      }
    }
  const geo = new T.BufferGeometry()
  for (const [key, array, n] of [
    ['position', pos, 3],
    ['uv', uv, 2],
    ['color', color, 3],
  ])
    geo.setAttribute(key, new T.Float32BufferAttribute(array, n))
  geo.setIndex(idx)
  geo.computeVertexNormals()
  return geo
}
export function tube(parent, m, points, r = 0.7, closed = false, n = points.length * 2, sides = 8) {
  const curve = new T.CatmullRomCurve3(
    points.map((p) => V(...p.slice(0, 3))),
    closed,
  )
  return mesh(parent, new T.TubeGeometry(curve, n, r, sides, closed), m)
}
export function seq(n, fn, closed = false) {
  return Array.from({ length: n + (closed ? 0 : 1) }, (_, i) => fn(i / n, i))
}
export function canvas(w, h = w) {
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  return c.getContext('2d')
}
export function tex(ctx) {
  const t = new T.CanvasTexture(ctx.canvas)
  t.colorSpace = T.SRGBColorSpace
  t.wrapS = t.wrapT = T.RepeatWrapping
  t.anisotropy = 8
  return t
}
// Microscopic yarn, recessed knit loops and quilted depressions. Repeat in physical space.
export function cloth(type, color, period, strength = 1) {
  const n = 512,
    ctx = canvas(n),
    normal = canvas(n),
    albedo = ctx.createImageData(n, n),
    norm = normal.createImageData(n, n)
  const H = new Float32Array(n * n)
  let seed = 7281
  function noise() {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0
    return seed / 4294967296 - 0.5
  }
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      let x = i / n,
        y = j / n
      const weave = Math.sin(tau * x * 40) * Math.sin(tau * y * 40),
        grain = noise()
      let h, lum
      if (type === 'knit') {
        const a = tau * 8 * x,
          b = tau * 10 * y
        const yarn =
          Math.cos(2 * a + 1.6 * Math.cos(b) * Math.sin(a)) * 0.38 +
          0.35 * Math.sin(b - 1.9 * Math.cos(a)) +
          0.17 * Math.cos(4 * a + Math.sin(b))
        h = 0.54 * yarn + 0.053 * weave + 0.09 * grain
        lum = 232 + 36 * yarn + 22 * grain + 8 * weave
      } else {
        const x0 = x * 2 + (Math.floor(y * 2) % 2) * 0.5,
          dx = x0 - Math.floor(x0) - 0.5,
          dy = ((y * 2) % 1) - 0.5
        const radius = Math.hypot(dx, dy)
        const d = type === 'foam' ? -gauss(radius / 0.146) + 0.17 * gauss((radius - 0.235) / 0.095) : 0
        const k = type === 'mesh' ? gauss((radius / 0.255) ** 2) : 0
        h = 1.5 * d - 1.3 * k + 0.025 * weave + 0.043 * grain
        lum = 247 + 23 * d + 6 * grain + 4 * weave - 95 * k
      }
      H[j * n + i] = h
      albedo.data.set([lum, lum, lum, 255], 4 * (j * n + i))
    }
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      const dx = (H[j * n + ((i + 1) % n)] - H[j * n + ((i + n - 1) % n)]) * strength
      const dy = (H[((j + 1) % n) * n + i] - H[((j + n - 1) % n) * n + i]) * strength
      const l = 127 / Math.hypot(dx, dy, 1)
      norm.data.set([128 - l * dx, 128 + l * dy, 128 + l, 255], 4 * (j * n + i))
    }
  ctx.putImageData(albedo, 0, 0)
  normal.putImageData(norm, 0, 0)
  const map = tex(ctx),
    normalMap = tex(normal)
  normalMap.colorSpace = T.NoColorSpace
  for (const t of [map, normalMap]) t.repeat.set(1 / period, 1 / period)
  const roughnessMap = map.clone()
  roughnessMap.colorSpace = T.NoColorSpace
  return new T.MeshPhysicalMaterial({
    color,
    roughness: 0.98,
    roughnessMap,
    map,
    normalMap,
    sheen: type === 'knit' ? 0.68 : 0.42,
    sheenColor: new T.Color(type === 'knit' ? '#ead5bb' : '#e5eafa'),
    sheenRoughness: 0.78,
    vertexColors: true,
    side: T.DoubleSide,
  })
}
export function gradient(stops) {
  const c = canvas(256),
    g = c.createRadialGradient(128, 128, 0, 128, 128, 128)
  for (const [t, color] of stops) g.addColorStop(t, color)
  c.fillStyle = g
  c.fillRect(0, 0, 256, 256)
  return tex(c)
}
export function shadow(parent, x, z, w, d, opacity) {
  const map = gradient([
    [0, '#28303a'],
    [0.48, '#28303aad'],
    [0.82, '#28303a20'],
    [1, '#28303a00'],
  ])
  const s = mesh(
    parent,
    new T.PlaneGeometry(w, d),
    flat(0xffffff, { map, transparent: true, depthWrite: false, opacity }),
    x,
    -0.8,
    z,
  )
  s.rotation.x = -PI / 2
  return s
}
export function flare(parent, x, y, z, size, color) {
  const map = gradient([
    [0, 'white'],
    [0.13, '#ffffffb0'],
    [0.4, '#ffffff40'],
    [1, '#ffffff00'],
  ])
  const obj = new T.Sprite(
    new T.SpriteMaterial({ color, map, depthWrite: false, blending: T.AdditiveBlending }),
  )
  obj.position.set(x, y, z)
  obj.scale.setScalar(size)
  obj.renderOrder = 10
  parent.add(obj)
  return obj
}
function studioMap() {
  const w = 512,
    h = 256,
    buf = new Float32Array(w * h * 4)
  for (let j = 0; j < h; j++)
    for (let i = 0; i < w; i++) {
      const a = (i / w - 0.5) * tau,
        b = (j / h - 0.5) * PI
      const box = (u, v, x, y) => (Math.abs(a - u) < x && Math.abs(b - v) < y ? 1 : 0)
      const l =
        0.08 +
        0.2 * Math.max(0, b) +
        4 * box(-1.1, 0.7, 0.65, 0.48) +
        2 * box(1.7, 0.42, 0.18, 0.75) +
        6 * box(2.6, 0.45, 0.28, 0.88) +
        2.5 * box(0.48, -0.32, 0.9, 0.08) +
        0.42 * box(0, -1.1, 4, 0.24)
      buf.set([l, l * 1.01, l * 1.06, 1], (j * w + i) * 4)
    }
  const t = new T.DataTexture(buf, w, h, T.RGBAFormat, T.FloatType)
  t.mapping = T.EquirectangularReflectionMapping
  t.needsUpdate = true
  return t
}
// Draw narrow leaders on the final 1080p raster, with a projected 3D endpoint.
function hud(ctx, camera) {
  const project = (obj, offset = [0, 0, 0]) => {
    const v = obj.localToWorld(V(...offset)).project(camera)
    return [(v.x + 1) * 960, (1 - v.y) * 540]
  }
  const line = (points) => {
    ctx.beginPath()
    for (const p of points) ctx.lineTo(...p)
    ctx.stroke()
  }
  const circle = (x, y, r, a = 0, b = tau, fill = false) => {
    ctx.beginPath()
    ctx.arc(x, y, r, a, b)
    if (fill) ctx.fill()
    else ctx.stroke()
  }
  let boxes = []
  function reserve(left, top, right, bottom) {
    if (
      Math.min(left, top, 1920 - right, 1080 - bottom) < 80 ||
      boxes.length >= 2 ||
      boxes.some(([l, t, r, b]) => left < r && right > l && top < b && bottom > t)
    )
      throw Error('Callout collision ' + JSON.stringify({ left, top, right, bottom, boxes }))
    boxes.push([left, top, right, bottom])
  }
  function panel(x, y, w, h, r = 17) {
    ctx.beginPath()
    ctx.roundRect(x, y, w, h, r)
    ctx.fillStyle = 'rgba(12,22,36,.88)'
    ctx.fill()
    ctx.lineWidth = 1
    ctx.strokeStyle = '#ffffff45'
    ctx.stroke()
  }
  function font(size = 37) {
    ctx.font = '600 ' + size + 'px "Apple SD Gothic Neo", sans-serif'
    ctx.textBaseline = 'middle'
    ctx.letterSpacing = '-0.7px'
  }
  // The label follows the projected surface point, with a short elbow on its clear side.
  function label(obj, text, offset, dx, dy, alpha = 1, accent = '#88dcff', back = false) {
    if (alpha < 0.002) return
    const [ax, ay] = project(obj, offset)
    if (Math.min(ax, ay, 1920 - ax, 1080 - ay) < 91) throw Error('Anchor ' + text + ' ' + ax + ',' + ay)
    ctx.save()
    font()
    ctx.globalAlpha = alpha
    const sign = dx < 0 ? -1 : 1,
      w = ctx.measureText(text).width + (back ? 48 : 8)
    const x = Math.max(82, Math.min(1838 - w, ax + dx - (sign < 0 ? w : 0))),
      y = Math.max(122, Math.min(958, ay + dy))
    reserve(x, y - 37, x + w, y + 37)
    const end = x + (sign < 0 ? w + 9 : -9),
      elbow = end - sign * Math.min(65, Math.abs(ax - end) * 0.42)
    const pts = [
      [ax, ay],
      [elbow, y],
      [end, y],
    ]
    ctx.lineJoin = 'round'
    ctx.strokeStyle = '#101b2aba'
    ctx.lineWidth = 4.5
    line(pts)
    ctx.strokeStyle = '#f5fbff'
    ctx.lineWidth = 1.85
    line(pts)
    if (back) panel(x, y - 36, w, 72, 23)
    ctx.fillStyle = '#0b1828'
    circle(ax, ay, 10, 0, tau, true)
    ctx.strokeStyle = '#fff'
    ctx.lineWidth = 2.15
    circle(ax, ay, 9)
    ctx.fillStyle = accent
    circle(ax, ay, 3.7, 0, tau, true)
    ctx.shadowBlur = 7
    ctx.shadowColor = '#000a'
    ctx.fillStyle = '#ffffff'
    ctx.fillText(text, x + (back ? 24 : 4), y + 0.5)
    ctx.restore()
  }
  function cross(obj, offset, alpha, r = 70) {
    const [x, y] = project(obj, offset)
    ctx.save()
    ctx.globalAlpha = alpha
    for (const [c, w] of [
      ['#0b182799', 4],
      ['white', 1.95],
    ]) {
      ctx.lineWidth = w
      ctx.strokeStyle = c
      circle(x, y, r)
      for (let i = 0; i < 4; i++) {
        const a = (i * PI) / 2
        line([r - 16, r + 39].map((d) => [x + d * Math.cos(a), y + d * Math.sin(a)]))
        circle(x, y, r + 8, a + 0.09, a + 0.4)
      }
      line([
        [x - 13, y],
        [x + 13, y],
      ])
      line([
        [x, y - 13],
        [x, y + 13],
      ])
    }
    ctx.restore()
  }
  function badge(text, index, alpha, subtitle = '') {
    if (alpha < 0.002) return
    ctx.save()
    font(40)
    ctx.globalAlpha = alpha
    const w = ctx.measureText(text).width + 130,
      h = subtitle ? 122 : 82
    reserve(112, 108, 112 + w, 108 + h)
    panel(112, 108, w, h, 24)
    ctx.fillStyle = '#92d9ff'
    ctx.font = '500 28px Helvetica'
    ctx.fillText(String(index + 1).padStart(2, '0'), 137, 150)
    ctx.fillStyle = '#ffffff44'
    ctx.fillRect(189, 134, 1, 31)
    ctx.fillStyle = 'white'
    font(40)
    ctx.fillText(text, 212, 150)
    if (subtitle) {
      font(26)
      ctx.fillStyle = '#b9d7ee'
      ctx.fillText(subtitle, 139, 199)
    }
    ctx.restore()
  }
  function pump(volume, level, alpha) {
    ctx.save()
    ctx.globalAlpha = alpha
    reserve(112, 108, 490, 241)
    panel(112, 108, 378, 133, 24)
    font(37)
    ctx.fillStyle = '#fff'
    ctx.fillText(volume + ' 에어펌프', 140, 151)
    font(29)
    ctx.fillStyle = '#c3dcf9'
    ctx.fillText('공기압  3단계', 139, 202)
    for (let i = 0; i < 3; i++) {
      const h = 14 + 8 * i
      ctx.fillStyle = i < level ? '#57ceff' : '#344960'
      ctx.beginPath()
      ctx.roundRect(347 + 40 * i, 216 - h, 31, h, 4)
      ctx.fill()
    }
    ctx.restore()
  }
  return {
    project,
    label,
    cross,
    badge,
    pump,
    reset: () => {
      boxes = []
    },
  }
}
// Keep both studio exposures intact and reveal them across a narrow moving scan line.
export function scan(ctx, k, exterior, interior) {
  if (k < 1) exterior()
  if (k === 0) return
  if (k === 1) return interior()
  const y = mix(-60, 1140, k)
  ctx.save()
  ctx.beginPath()
  ctx.rect(0, 0, 1920, Math.max(0, y))
  ctx.clip()
  interior()
  ctx.restore()
  ctx.save()
  const g = ctx.createLinearGradient(0, y - 65, 0, y + 20)
  for (const [p, c] of [
    [0, '#509af700'],
    [0.72, '#5aabf97a'],
    [0.76, '#eefbff'],
    [0.79, '#8bccffad'],
    [1, '#469cfa00'],
  ])
    g.addColorStop(p, c)
  ctx.fillStyle = g
  ctx.fillRect(0, y - 65, 1920, 85)
  ctx.restore()
}
export const active = (t, [start, end], fade = 0.16) =>
  step(start, start + fade, t) * (1 - step(end - fade, end, t))
export async function studio(spec, build) {
  const { width: w, height: h, fps } = spec.output
  const gl = new T.WebGLRenderer({
    antialias: true,
    stencil: true,
    preserveDrawingBuffer: true,
    powerPreference: 'high-performance',
  })
  gl.setSize(w, h)
  const context = gl.getContext(),
    dbg = context.getExtension('WEBGL_debug_renderer_info')
  console.log(
    'GPU',
    dbg ? context.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : context.getParameter(context.RENDERER),
  )
  gl.shadowMap.enabled = true
  gl.shadowMap.type = T.PCFShadowMap
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(24, w / h, 5, 7000)
  scene.environment = studioMap()
  scene.environmentIntensity = 0.42
  scene.background = new T.Color(0xffffff)
  const hemi = new T.HemisphereLight(0xfffaff, 0xc9d0e7, 0.86)
  scene.add(hemi)
  function sun(position, color, intensity) {
    const l = new T.DirectionalLight(color, intensity)
    l.position.set(...position)
    scene.add(l)
    return l
  }
  const key = sun([-470, 840, 530], 0xfff6ea, 1.65)
  key.castShadow = true
  key.shadow.mapSize.set(2048, 2048)
  Object.assign(key.shadow.camera, { left: -420, right: 420, bottom: -460, top: 480, near: 100, far: 2100 })
  key.shadow.radius = 3.4
  key.shadow.bias = -0.00018
  key.shadow.normalBias = 0.75
  const fill = sun([700, 290, 140], 0xe1efff, 0.54)
  const rim = sun([240, 420, -630], 0xeaf5ff, 1.27)
  function look(az, el, span, x = 0, y = 0, z = 0, fov = 24) {
    const a = (az * PI) / 180,
      b = (el * PI) / 180,
      d = (span * 0.5) / Math.tan((fov * PI) / 360)
    camera.fov = fov
    camera.updateProjectionMatrix()
    camera.position.set(
      x + d * Math.sin(a) * Math.cos(b),
      y + d * Math.sin(b),
      z + d * Math.cos(a) * Math.cos(b),
    )
    camera.lookAt(x, y, z)
    camera.updateMatrixWorld()
  }
  const ctx = canvas(w, h),
    glow = canvas(w / 4, h / 4),
    ui = hud(ctx, camera)
  function pass(bg, alpha = 1, bloom = 0) {
    scene.background.set(bg)
    if (alpha <= 0) return
    gl.render(scene, camera)
    ctx.globalAlpha = alpha
    ctx.drawImage(gl.domElement, 0, 0)
    if (bloom > 0) {
      glow.drawImage(gl.domElement, 0, 0, w / 4, h / 4)
      ctx.save()
      ctx.globalCompositeOperation = 'screen'
      for (const [radius, strength] of [
        [10, 0.25],
        [44, 0.27],
      ]) {
        ctx.globalAlpha = bloom * strength * alpha
        ctx.filter = 'blur(' + radius + 'px)'
        ctx.drawImage(glow.canvas, 0, 0, w, h)
      }
      ctx.restore()
    }
    ctx.globalAlpha = 1
  }
  const draw = build({ spec, scene, look, pass, ui, key, fill, hemi, rim, camera, ctx, gl })
  window.renderFrame = (i) => {
    ui.reset()
    draw(i / fps)
    if (context.isContextLost()) throw Error('WebGL context lost')
    return ctx.canvas.toDataURL('image/png').split(',')[1]
  }
}
