import {
  T,
  PI,
  tau,
  V,
  group,
  surface,
  mesh,
  tube,
  seq,
  mat,
  flat,
  cloth,
  shadow,
  sp,
  gauss,
  mix,
  sat,
  ease,
  step,
  scan,
  active,
} from './studio.js'
import { sewnControls } from './trim.js'
import { pneumatics } from './bladders.js'

// The foot and shaft form a continuous loft. Knots: height, half width, heel, toe.
const sections = [
  [17, 49, -143, 141],
  [27, 53, -147, 146],
  [54, 54, -147, 147],
  [70, 53, -145, 144],
  [83, 51, -143, 130],
  [94, 49, -141, 103],
  [105, 48, -140, 74],
  [118, 46, -138, 40],
  [135, 44, -137, 15],
  [157, 43, -135, 2],
  [184, 44, -136, -5],
  [215, 46, -139, -7],
  [264, 50, -143, -5],
  [315, 52, -146, 0],
  [367, 53, -148, 3],
  [418, 51, -145, 2],
  [447, 53, -148, 2],
  [457, 52, -147, 1],
  [462, 49, -144, -2],
  [465, 44, -139, -7],
]
function section(y) {
  const i = Math.max(
    0,
    sections.findLastIndex((p, i) => p[0] <= y && i < sections.length - 1),
  )
  const a = sections[i],
    b = sections[i + 1],
    c = sections[i - 1] || a,
    d = sections[i + 2] || b
  const t = sat((y - a[0]) / (b[0] - a[0])),
    delta = b[0] - a[0]
  return [1, 2, 3].map((k) => {
    const m = (b[k] - c[k]) / (b[0] - c[0]),
      n = (d[k] - a[k]) / (d[0] - a[0])
    return mix(a[k], b[k], step(0, 1, t)) + delta * t * (1 - t) * ((1 - t) * m - t * n)
  })
}
function shell(a, y, offset = 0, smooth = false) {
  const [r, back, front] = section(y)
  let f = -1.4 * gauss((y - 428) / 2) - 1.2 * gauss((y - 248 + 9 * Math.cos(a)) / 2.8)
  f +=
    gauss((y - 142) / 48) *
    (1.28 * Math.sin(y * 0.172 + 2.8 * Math.sin(2 * a + y * 0.024)) +
      0.49 * Math.sin(0.44 * y + 4 * Math.cos(a)))
  f -= 1.5 * gauss((y - 163 - 14 * Math.sin(3 * a)) / 3.7) * (0.5 + 0.5 * Math.sin(a))
  f += 0.65 * Math.sin(a * 8 + y * 0.043) * gauss((y - 199) / 75)
  f += 0.38 * Math.sin(a * 14 + y * 0.023) * gauss((y - 350) / 138)
  f += 0.42 * Math.sin(4 * a + y * 0.124) * gauss((y - 390) / 140)
  if (smooth) f = 0
  const p = mix(0.74, 0.89, step(85, 170, y))
  return [
    (r + offset + f) * sp(Math.sin(a), p),
    y,
    (front + back) / 2 + ((front - back) / 2 + offset + f) * sp(Math.cos(a), p),
  ]
}
function rimMaterial() {
  return new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: T.FrontSide,
    vertexShader: `varying vec3 N,E;void main(){vec4 p=modelViewMatrix*vec4(position,1.);
      N=normalMatrix*normal; E=-p.xyz;gl_Position=projectionMatrix*p;}`,
    fragmentShader: `varying vec3 N,E;
      void main(){
        vec3 n=normalize(N);
        float f=pow(clamp(1.-abs(dot(n,normalize(E))),0.,1.),2.65);
        float soft=pow(max(0.,dot(n,normalize(vec3(-.65,.72,.19)))),10.);
        gl_FragColor=vec4(vec3(.018,.028,.047)+vec3(.47,.68,.96)*f+soft*.08,.12+.76*f+.16*soft);
        #include <colorspace_fragment>
      }`,
  })
}
function boot(solid, glass, signPanel) {
  const knit = cloth('knit', '#d9cbb8', 31, 2.47),
    trim = mat('#b5a48e', 0.95),
    thread = mat('#eadcc8', 0.92)
  const rubber = mat('#a7a39c', 0.7),
    piping = mat('#cbbaa4', 0.87),
    lining = cloth('knit', '#988a7a', 15, 1.6)
  const smoked = rimMaterial()
  const outer = surface(192, 288, (u, v) => {
    const a = u * tau,
      y = 17 + 448 * v,
      p = shell(a, y)
    const occlusion =
      (0.66 + 0.34 * step(17, 58, y)) *
      (1 - 0.14 * gauss((y - 428) / 3) - 0.16 * gauss((y - 248 + 9 * Math.cos(a)) / 4))
    return [...p, u * 434, y + 0.73 * (147 - p[2]) * Math.max(0, Math.cos(a)), occlusion]
  })
  mesh(solid, outer, knit)
  if (glass) {
    const skin = surface(144, 160, (u, v) => shell(u * tau, 17 + 448 * v, 0, true))
    mesh(glass, skin, smoked).renderOrder = 4
    tube(
      glass,
      flat('#a8ceff', { transparent: true, opacity: 0.36, depthWrite: false }),
      seq(144, (u) => shell(tau * u, 465, 0, true), true),
      0.58,
      true,
      204,
    ).renderOrder = 5
  }
  // The padded binding turns inward over the opening and into the darker lining.
  const liner = surface(
    144,
    56,
    (u, v) => {
      const a = u * tau,
        t = v * PI * 0.5,
        y = 465 - 225 * v * v
      const d = 8 * Math.sin((Math.min(1, v * 6) * PI) / 2)
      return [
        (44 - d) * sp(Math.sin(a), 0.86),
        y,
        -73 + (66 - d) * sp(Math.cos(a), 0.86),
        432 * u,
        230 * t,
        0.21 + 0.79 * gauss(v / 0.25),
      ]
    },
    true,
  )
  mesh(solid, liner, lining)

  const sole = group(solid, 'platform_sole')
  function soleBand(profile, m, isGlass = true) {
    const curve = new T.CatmullRomCurve3(profile.map(([y, r]) => V(y, r, 0)))
    const geom = surface(136, profile.length * 4, (u, v) => {
      const { x: y, y: r } = curve.getPoint(v)
      return [r * sp(Math.sin(tau * u), 0.66), y, (r + 95) * sp(Math.cos(tau * u), 0.66)]
    })
    mesh(sole, geom, m)
    if (glass && isGlass && m === rubber) mesh(glass, geom, smoked).renderOrder = 3
  }
  soleBand(
    [
      [0.3, 0.1],
      [0.4, 43],
      [1, 49],
      [3, 52],
      [9, 54],
      [14, 55],
      [22, 55],
      [26, 54],
      [28, 52],
      [27, 46],
    ],
    rubber,
  )
  soleBand(
    [
      [8, 53.8],
      [9, 54.5],
      [10, 54.4],
      [11, 54],
    ],
    mat('#85847f'),
  )
  soleBand(
    [
      [21, 54.9],
      [22, 55.15],
      [23, 54.95],
    ],
    mat('#c1bcb2'),
  )
  const welt = (fn, r, m, closed = true, n = 140) => {
    const points = seq(n, fn, closed)
    tube(solid, m, points, r, closed, n * 2)
  }
  for (const [y, r] of [
    [29, 2],
    [32, 0.45],
    [428, 1.2],
    [432, 0.48],
    [457, 1.35],
    [462, 0.54],
  ])
    welt((u) => shell(tau * u, y, 0.45), r, r < 1 ? thread : piping)
  welt((u) => shell(tau * u, 248 - 9 * Math.cos(u * tau), 0.7), 1.2, piping)
  for (const sign of [-1, 1]) {
    const path = (u, off = 0) =>
      shell(sign * (2.31 - 0.55 * gauss((u - 0.245) / 0.16) + off), 31 + u * 425, 0.58)
    welt((u) => path(u), 1.22, trim, false)
    welt((u) => path(u, 0.042), 0.53, thread, false)
    welt(
      (u) => shell(sign * (0.5 + 0.52 * gauss((u - 0.135) / 0.13)), 69 + u * 359, 0.32),
      1.05,
      piping,
      false,
    )
    // Curved stitching around the padded toe.
    welt((u) => shell(sign * (2.06 * u), 63 + 53 * u * u, 0.72), 1.16, trim, false)
  }
  for (const a of [PI - 0.08, PI + 0.08]) welt((u) => shell(a, 29 + u * 425, 0.9), 1.3, piping, false)
  for (let i = 0; i < 94; i++) {
    const [x, y, z] = shell(PI, 38 + 4.32 * i, 1.2)
    const tooth = mesh(solid, new T.CapsuleGeometry(0.62, 3, 3, 6), trim, x, y, z)
    tooth.rotation.z = PI / 2
  }
  sewnControls(solid, (x, y, h) => {
    const a = (signPanel * PI) / 2 + x / 72
    return shell(a, y, h)
  })
  shadow(solid, 0, 0, 267, 521, 0.13)
  shadow(solid, 0, 0, 166, 422, 0.33)
}
// Stage the pair in camera space during the single 360° product turn.
// The second boot leaves the shot during the scan. The featured boot stays registered.
export function build({ spec, scene, pass, look, ui, ctx, hemi, key, rim }) {
  const root = group(scene, 'boot_shell'),
    solid = group(root, 'woven')
  const glass = group(root, 'ghost'),
    inside = group(root, 'cells')
  boot(solid, glass, 1)
  const mate = group(scene, 'paired_boot'),
    other = group(mate, 'woven')
  boot(other, null, -1)
  if(spec.test==="wide"){
    Object.assign(key.shadow.camera,{left:-950,right:950,bottom:-950,top:950,near:5,far:4000})
    key.shadow.camera.updateProjectionMatrix()
  }
  if(spec.test==="no-left-caster")solid.traverse(o=>o.castShadow=false)
  if(spec.test==="no-shadows")key.castShadow=false
  const { cells, animate, heat, heatAnchor } = pneumatics(inside, spec)
  const [entry, exit] = spec.scan_wipes_s
  const heading = (angle) => (-angle * PI) / 180
  return (t) => {
    const k = step(...entry, t) * (1 - step(...exit, t))
    const turn = sat(t / 5)
    const { mode, level, p } = animate(t)
    const leadIn = step(5.44, 6.74, t),
      returning = step(20.62, 21.24, t)
    const focus = leadIn - returning
    const end = sat((t - 21) / 3)
    root.position.set(-165 * (1 - focus), 0, (1 - focus) * (t < 17 ? 29 : -28))
    mate.position.set(165, 0, t < 17 ? -29 : 28)
    mate.rotation.y = heading(
      (t < 17 ? 31 : -(24 + 24 * end)) + 360 * (turn - (0.22 * Math.sin(tau * turn)) / tau),
    )
    const rotation = 360 * (turn - (0.22 * Math.sin(tau * turn)) / tau)
    let az = 54 + rotation,
      el = 13,
      span = 601 - 21 * step(0, 5, t),
      y = 222,
      x = 0
    if (t >= 5 && t < 11.5) {
      const foot = ease(5.5, 6.83, t)
      const climb = step(7.6, 10.32, t),
        relax = ease(10.57, 11.75, t)
      az = 54 + 20 * ease(5.34, 10.97, t)
      el = 13 + 7 * foot - 15 * climb + 6 * relax
      span = 580 - 251 * foot + 25 * climb + 168 * relax
      y = 222 - 116 * foot + 214 * climb - 87 * relax
      x = -57 * climb + 24 * relax
    } else if (t >= 11.5 && t < 17) {
      if (mode === 0) {
        az = 69 - 16 * step(0, 1, p)
        el = 14 + 7 * p
        span = 342 - 49 * p
        y = 110
        x = 45
      } else if (mode === 1) {
        az = 47 + 22 * ease(-0.2, 1.17, p)
        el = 28 - 18 * p
        span = 419 - 44 * p
        y = 282 + 27 * p
        x = 6
      } else {
        const settle = ease(16.48, 17.53, t)
        az = 55 + 23 * ease(15.18, 16.87, t)
        el = 11 + 7 * settle
        span = 581 - 294 * settle
        y = 219 - 135 * settle
        x = -18 * (1 - settle)
      }
    } else if (t >= 17) {
      const close = ease(16.48, 17.53, t)
      const arc = ease(17.02, 20.68, t),
        wide = ease(20.53, 21.24, t)
      az = 78 - 21 * arc - 13 * wide - 17 * end
      el = 11 + 7 * close + 20 * arc - 16 * wide - 9 * end
      span = 581 - 294 * close - 13 * arc + 306 * wide + 52 * end
      y = 219 - 135 * close - 9 * arc + 144 * wide
      x = -18 * (1 - close)
    }
    root.rotation.y = heading(az)
    look(0, el, span, x, y, 0, 20)
    scene.environmentIntensity = 0.36
    hemi.intensity = 0.8
    key.intensity = 1.51
    rim.intensity = 1.19
    scan(
      ctx,
      k,
      () => {
        solid.visible = mate.visible = true
        glass.visible = inside.visible = false
        pass(0xffffff)
      },
      () => {
        solid.visible = mate.visible = false
        glass.visible = inside.visible = true
        pass(0x000000, 1, 0.77)
      },
    )
    for (const c of spec.callouts) {
      const fade = active(t, c.show, 0.13)
      if (!fade) continue
      if (c.id === 'c_heat') {
        ui.label(
          heat,
          '발바닥 온열  ' + spec.features.sole_heat_c[level] + '°C',
          heatAnchor,
          -194,
          93,
          fade,
          '#ff9452',
          true,
        )
        continue
      }
      const { g, anchor, power } = cells[c.anchor_part]
      const [dx, dy] = {
        c_instep: [-237, -108],
        c_sole: [238, 67],
        c_achilles: [183, -50],
        c_lower: [-244, -58],
        c_upper: [-237, -57],
      }[c.id]
      ui.label(g, c.text_ko, anchor, dx, dy, fade * step(0.3, 0.66, power))
    }
    const pump = active(t, spec.kinematics.pump_badge_s, 0.13)
    if (pump > 0)
      ui.pump(spec.product.air_pump, spec.kinematics.pressure_steps_s.filter((a) => t >= a).length, pump)
    if (mode >= 0 && mode < 3) {
      ui.badge(Object.values(spec.features.modes)[mode], mode, step(0, 0.083, p) * (1 - step(0.905, 1, p)))
    }
  }
}
