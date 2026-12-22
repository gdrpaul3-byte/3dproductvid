import {
  T,
  PI,
  tau,
  group,
  mesh,
  mat,
  flat,
  seq,
  surface,
  tube,
  cloth,
  shadow,
  step,
  mix,
  gauss,
  sp,
} from './studio.js'
import { controls } from './trim.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { sectionVolume, dimpled } from './sections.js'
import { laminate } from './thermal.js'

// Coordinates in millimetres. The two transverse ridges frame a shallow head recess.
function depth(x) {
  return 215 - 33 * gauss(x / 103)
}
function top(x, z, s = x / 310, t = z / depth(x)) {
  const side = step(51, 232, Math.abs(x))
  const center = 53 + 47 * gauss(((z - 103) / 93) ** 3) + 17 * gauss((z + 113) / 49)
  const wing = 126 + 14 * gauss((Math.abs(z) - 107) / 73) - 3 * gauss(z / 90)
  const rim = 18 * (1 - Math.sqrt(Math.max(0, (1 - s ** 14) * (1 - t ** 14))))
  const r = Math.hypot(x / 83, (z + 39) / 51)
  return mix(center, wing, side) - rim - 2.2 * gauss((r - 1) / 0.039)
}
function xyz(s, t) {
  // Blend a rounded rectangle into the indents on each edge without folding the corners.
  const k = (1 + (s * t) ** 8) ** (-1 / 8),
    a = 310 * s * k,
    z = t * k * depth(a)
  const x = a - Math.sign(a) * step(123, 310, Math.abs(a)) * 30 * gauss(z / 76)
  const y = top(a, z, s, t)
  const shade = 0.84 * (1 - 0.11 * gauss(a / 124) * gauss(z / 84)) * (1 - 0.038 * Math.abs(t) ** 12)
  return [x, y, z, x, z + Math.sign(z) * 10 * t ** 16, shade]
}
function boundary(u) {
  const q = u * 4
  if (q < 1) return xyz(2 * q - 1, 1)
  if (q < 2) return xyz(1, 3 - 2 * q)
  if (q < 3) return xyz(5 - 2 * q, -1)
  return xyz(-1, 2 * q - 7)
}
function side(u, v) {
  const [x, h, z] = boundary(u),
    y = mix(0, h, v)
  const inset = 1 - 0.048 * (1 - Math.sqrt(Math.max(0, 1 - (1 - v) ** 9)))
  const a = inset - 0.004 * gauss((y - 21) / 2)
  return [x * a, y, z * a, u * 1910, y, 0.58 + 0.42 * step(0, 55, y)]
}
function silhouette(parent, solid) {
  const g = group(parent, 'ghost_foam')
  const m = new T.ShaderMaterial({
    uniforms: { section: { value: 0 } },
    transparent: true,
    side: T.DoubleSide,
    depthWrite: false,
    vertexShader: `varying vec3 N,E,L;
    void main(){vec4 p=modelViewMatrix*vec4(position,1.);E=-p.xyz;
    N=normalMatrix*normal;L=position;gl_Position=projectionMatrix*p;}`,
    fragmentShader: `varying vec3 N,E,L;uniform float section;
    void main(){
      float rim=pow(clamp(1.-abs(dot(normalize(N),normalize(E))),0.,1.),2.6);
      float cut=mix(1.,1.-smoothstep(62.,164.,abs(L.x)),section);
      float band=exp(-abs(L.y-21.)*1.55);
      vec3 tint=mix(vec3(.021,.049,.084),vec3(.29,.58,.81),rim+.22*band);
      gl_FragColor=vec4(tint,(.19+.56*rim+.09*band)*cut);
      #include <colorspace_fragment>
    }`,
  })
  mesh(g, solid, m).renderOrder = -2
  const edge = flat('#9ac8e9', { transparent: true, opacity: 0.74, depthWrite: false })
  const trace = tube(
    g,
    edge,
    seq(180, (u) => {
      const z = 182 * (2 * u - 1)
      return [-47, top(0, z) + 3.4 * step(-90, -86, z) * (1 - step(8, 12, z)), z]
    }),
    0.48,
  )
  const sidewall = mesh(
    g,
    surface(192, 28, (u, v) => {
      const z = 182 * (2 * u - 1)
      return [-47, top(0, z) * v, z]
    }),
    flat('#4a7998', { opacity: 0.14, transparent: true, side: T.DoubleSide, depthWrite: false }),
  )
  return (visible, section = false) => {
    g.visible = visible
    m.uniforms.section.value = section ? 1 : 0
    trace.visible = sidewall.visible = section
  }
}
export function foam(parent, spec, gl) {
  const shell = group(parent, 'soft_cover'),
    insert = group(parent, 'air_mesh')
  const n = 212,
    topGeo = surface(n, n, (u, v) => xyz(2 * u - 1, 2 * v - 1), true)
  const band = surface(4 * n, 44, side)
  const bottom = surface(n, n, (u, v) => {
    const [x, , z] = xyz(2 * u - 1, 2 * v - 1)
    return [x * 0.952, 0, z * 0.952, x, z]
  })
  const solid = mergeGeometries([topGeo, band, bottom])
  const cut = sectionVolume(parent, gl, solid, top, spec.kinematics.estimated_mm)
  const ghost = silhouette(parent, solid)
  mesh(shell, topGeo, dimpled(cloth('foam', '#f4f3ef', 24, 5.5), 24))
  mesh(shell, band, cloth('cotton', '#f5f4f0', 18, 2.4))
  mesh(shell, bottom, mat('#ebe8e1'))
  const cord = mat('#d7d4cd', 0.9),
    edge = mat('#edeae4', 0.89)
  for (const [h, r] of [
    [21, 1.4],
    [25, 0.53],
    [-1, 1.1],
  ]) {
    tube(
      shell,
      h < 0 ? edge : cord,
      seq(4 * n, (u) => side(u, h < 0 ? 1 : h / boundary(u)[1]), true),
      r,
      true,
      4 * n,
    )
  }
  // 4 mm spacer mesh, matching rolled binding and a knitted underside.
  const thickness = spec.kinematics.mesh_layer_mm
  const vent = cloth('mesh', '#c8dce2', 6.75, 2.9)
  const point = (u, v, h) => {
    const x = 82 * v * Math.sin(u * tau),
      z = -39 + 50 * v * Math.cos(u * tau)
    return [x, top(x, z) + h, z, x, z, 0.96]
  }
  mesh(
    insert,
    surface(192, 80, (u, v) => point(u, v, thickness - 0.75 * v * v), true),
    vent,
  )
  mesh(
    insert,
    surface(192, 6, (u, v) => point(u, 1, (thickness - 0.75) * v)),
    cloth('knit', '#9baeb5', 13, 2.4),
  )
  tube(
    insert,
    mat('#b9c8cd', 0.85),
    seq(160, (u) => point(u, 1, thickness - 1.1), true),
    1.08,
    true,
  )
  // Keep a visible four-millimetre knitted edge in the longitudinal profile.
  const selvedge = mesh(
    insert,
    surface(140, 4, (u, v) => {
      const z = -89 + 100 * u
      return [0.08, top(0, z) + v * (thickness - 0.75 * ((z + 39) / 50) ** 2), z, z, thickness * v]
    }),
    cloth('mesh', '#abbaBF', 5, 1.9),
  )
  const panel = controls(parent)
  panel.scale.setScalar(0.84)
  panel.position.set(190, 53, 210.1)
  panel.rotation.y = -0.026
  const floor = group(parent, 'studio_shadow')
  shadow(floor, 5, 0, 1180, 747, 0.13)
  for (const x of [-158, 158]) shadow(floor, x, 0, 561, 660, 0.29)
  return {
    shell,
    insert,
    panel,
    floor,
    inside: cut.inside,
    show(amount, profile, seeThrough, neck) {
      shell.visible = insert.visible = !seeThrough
      panel.visible = !seeThrough && !profile
      selvedge.visible = profile
      ghost(seeThrough, neck)
      cut.set(shell, insert, amount, profile)
    },
  }
}
export function heating(parent) {
  const heat = group(parent, 'heat_layer')
  function point(u, v) {
    const x = 159 * sp(Math.sin(u * tau), 0.47) * v,
      z = -115 + 56 * sp(Math.cos(u * tau), 0.49) * v
    return [x, top(x, z) - 6, z, x / 159, (z + 115) / 56]
  }
  const power = laminate(heat, point)
  return {
    heat,
    anchor: point(0.25, 0.63).slice(0, 3),
    animate(t, k, lift) {
      heat.position.y = 120 * lift
      power(t, k, 0.53 + 0.32 * Math.cos((t - 20.46) * PI))
    },
  }
}
