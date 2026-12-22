import { T, PI, mesh, mat, tex, flat, canvas, group, surface, tube, seq, step, gauss } from './studio.js'
export function plaque(parent, m, w, h, r, d, bevel = 0, ...pos) {
  const p = new T.Shape(),
    x = w / 2 - r,
    y = h / 2 - r
  p.moveTo(x + r, y)
  for (const [i, a, b] of [
    [0, x, y],
    [1, -x, y],
    [2, -x, -y],
    [3, x, -y],
  ])
    p.absarc(a, b, r, (i * PI) / 2, ((i + 1) * PI) / 2, false)
  const geo = new T.ExtrudeGeometry(p, {
    depth: d,
    curveSegments: 18,
    bevelEnabled: bevel > 0,
    bevelSize: bevel,
    bevelThickness: bevel,
    bevelSegments: 4,
  })
  return mesh(parent, geo, m, ...pos)
}
function iconTexture(id) {
  const c = canvas(256)
  c.lineWidth = 12
  c.lineCap = 'round'
  c.strokeStyle = '#716f6c'
  c.fillStyle = '#716f6c'
  c.translate(128, 128)
  function stroke(draw) {
    c.beginPath()
    draw()
    c.stroke()
  }
  switch (id) {
    case 'power':
      stroke(() => c.arc(0, 5, 53, -1, PI + 1))
      stroke(() => {
        c.moveTo(0, -66)
        c.lineTo(0, -8)
      })
      break
    case 'M':
      c.font = '500 140px Helvetica'
      c.textAlign = 'center'
      c.fillText('M', 0, 50)
      break
    case 'level':
      for (let i = -1; i <= 1; i++) c.fillRect(i * 46 - 10, -20 - i * 34, 20, 75 + i * 34)
      break
    case 'heat':
      for (let i = -1; i <= 1; i++)
        stroke(() => {
          c.moveTo(i * 44, 55)
          c.bezierCurveTo(i * 44 + 37, 13, i * 44 - 37, -13, i * 44, -55)
        })
      break
    case 'moon':
      stroke(() => {
        c.arc(0, 0, 58, 0.23, 4.5)
        c.bezierCurveTo(-16, -3, 16, 23, 55, 13)
      })
      break
    case 'reverse':
      for (let i = 0; i < 2; i++) {
        stroke(() => {
          c.arc(0, 0, 55, -1.15, 1.08)
          c.lineTo(60, 41)
          c.moveTo(26, 48)
          c.lineTo(29, 15)
        })
        c.rotate(PI)
      }
      break
    case 'leaf':
      stroke(() => {
        c.moveTo(-44, 45)
        c.quadraticCurveTo(-76, -36, 54, -55)
        c.quadraticCurveTo(52, 67, -44, 45)
        c.lineTo(14, -14)
      })
  }
  return tex(c)
}
export function controls(parent) {
  const g = group(parent, 'control_panel'),
    icons = ['power', 'reverse', 'leaf', 'moon', 'heat']
  const w = 146,
    h = 32,
    r = Math.min(w, h) * 0.5
  const ceramic = mat('#EDEDEA', 0.45),
    edge = mat('#afa798', 0.52),
    ring = mat('#d1cfc7', 0.39)
  plaque(g, edge, w + 1, h + 1, r, 2, 1)
  plaque(g, ceramic, w - 2, h - 2, r - 1, 4, 1.7, 0, 0, 2)
  icons.forEach((id, i) => {
    const x = 27 * (i - 2) - 3,
      y = 0,
      b = 10.3
    mesh(g, new T.TorusGeometry(b, 0.62, 12, 64), ring, x, y, 7.61)
    mesh(g, new T.TorusGeometry(b - 0.9, 0.65, 12, 64), ceramic, x, y, 7.66)
    mesh(
      g,
      new T.PlaneGeometry(b * 1.72, b * 1.72),
      mat('#ffffff', 0.5, { map: iconTexture(id), transparent: true }),
      x,
      y,
      7.86,
    )
  })
  mesh(g, new T.CircleGeometry(1.65, 28), flat('#76c2bb'), 66, 0, 7.91)
  return g
}
function tagInk() {
  const c = canvas(768, 288)
  c.fillStyle = '#cfc2ae'
  c.fillRect(0, 0, 768, 288)
  c.lineWidth = 5
  c.setLineDash([11, 9])
  c.strokeStyle = '#aa9a88'
  c.strokeRect(17, 17, 734, 254)
  c.fillStyle = '#625647'
  c.textAlign = 'center'
  c.font = 'bold 191px Helvetica'
  c.letterSpacing = '-8px'
  c.fillText('Zespa', 384, 199)
  for (let j = 1; j < 288; j += 5) {
    c.fillStyle = '#66543b15'
    c.fillRect(0, j, 768, 1)
  }
  return tex(c)
}
// Evaluate every button, icon and stitch on the garment itself.
export function sewnControls(parent, skin) {
  const panel = group(parent, 'control_panel')
  const icons = ['power', 'M', 'level', 'heat']
  const width = 35,
    length = 130
  const yButton = (i) => 30 * (1.5 - i)
  function emboss(x, y) {
    const edge = width / 2 - Math.hypot(x, Math.max(0, Math.abs(y) - (length - width) / 2))
    const d = Math.min(...icons.map((_, i) => Math.hypot(x, y - yButton(i))))
    return (
      0.24 + 2.6 * step(0, 2.3, edge) - 1.25 * (1 - step(7.3, 11.2, d)) - 0.33 * gauss((d - 11.7) / 0.51)
    )
  }
  const center = (x, y, h = 0) => skin(x, y + 338, h + emboss(x, y))
  const face = surface(72, 260, (u, v) => {
    const y = length * (v - 0.5),
      edge = Math.max(0, Math.abs(y) - (length - width) / 2)
    const x = (2 * u - 1) * Math.sqrt(Math.max(0, (width * 0.5) ** 2 - edge ** 2))
    const d = Math.min(...icons.map((_, i) => Math.hypot(x, y - yButton(i))))
    return [...center(x, y), u, v, 0.99 - 0.31 * gauss((d - 11.7) / 0.64) - 0.11 * gauss((d - 9.7) / 1.02)]
  })
  mesh(panel, face, mat('#f7f7f3', 0.54, { vertexColors: true, side: T.DoubleSide }))
  for (const [i, id] of icons.entries()) {
    mesh(
      panel,
      surface(29, 29, (u, v) => center(19 * (u - 0.5), yButton(i) + 19 * (v - 0.5), 0.095)),
      mat('#ffffff', 0.58, { map: iconTexture(id), transparent: true, side: T.DoubleSide }),
    )
  }
  const mark = group(parent, 'brand_tag')
  const point = (u, v, h) => skin((u - 0.5) * 44, 211 + (v - 0.5) * 16, h)
  mesh(
    mark,
    surface(44, 16, (u, v) => point(u, v, 0.43)),
    mat('#ffffff', 0.96, { map: tagInk(), side: T.DoubleSide }),
  )
  for (const v of [0, 1])
    tube(
      mark,
      mat('#b3a086', 0.94),
      seq(42, (u) => point(u, v, 0.38)),
      0.37,
    )
}
