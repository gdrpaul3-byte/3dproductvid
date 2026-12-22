import { T, PI, tau, group, surface, mesh, flare, sp, gauss, sat, step, active } from './studio.js'
import { laminate } from './thermal.js'

// The shell-facing wall stays against the boot. The inner wall folds inward
// under pressure. Cross-sections pinch at the welds between air chambers.
function membrane() {
  return new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: T.DoubleSide,
    uniforms: { pressure: { value: 0 }, intensity: { value: 1 } },
    vertexShader: `
    #include <common>
    #include <morphtarget_pars_vertex>
    varying vec3 N,E;
    varying vec2 coord;
    void main(){
      #include <beginnormal_vertex>
      #include <morphnormal_vertex>
      #include <begin_vertex>
      #include <morphtarget_vertex>
      vec4 p=modelViewMatrix*vec4(transformed,1.);
      N=normalMatrix*objectNormal; E=-p.xyz;coord=uv;
      gl_Position=projectionMatrix*p;
    }`,
    fragmentShader: `
    uniform float pressure,intensity;
    varying vec3 N,E;varying vec2 coord;
    void main(){
      vec3 n=normalize(N),v=normalize(E);
      float f=clamp(1.-abs(dot(n,v)),0.,1.);
      float rim=f*f*f;
      float spec=pow(abs(dot(n,normalize(vec3(-.47,.74,.49)))),14.);
      float gleam=pow(abs(dot(n,normalize(vec3(.36,.52,-.73)))),28.);
      float thickness=pow(clamp(sin(3.1415926*coord.x),0.,1.),.46);
      float seam=pow(abs(sin(6.28318*coord.y)),14.);
      float light=pressure;
      float sky=clamp(.56+.44*dot(n,normalize(vec3(-.4,.87,.24))),0.,1.);
      float edge=pow(f,.84);
      vec3 c=mix(vec3(.001,.021,.122),vec3(.001,.065,.56),light)*(.47+.53*sky);
      c+=vec3(.015,.36,.98)*(.22*thickness*sky+.57*spec+1.2*rim+.28*seam+.18*edge)*(.12+.88*light);
      c+=vec3(.32,.78,1.)*(.82*rim+.97*gleam+.13*seam)*(.4+.6*light);
      float density=(.134+.26*light+.4*rim+.1*seam+.065*spec)*(gl_FrontFacing?1.:.62);
      gl_FragColor=vec4(c,density*intensity);
      #include <colorspace_fragment>
    }`,
  })
}

export function pneumatics(inside, spec) {
  const cells = {}
  function bladder(id, center, sample, anchor, diameter) {
    const g = group(inside, id, ...center),
      m = membrane()
    const build = (s) => surface(136, 58, (u, v) => sample(u, v, s))
    const rest = build(0),
      full = build(1)
    for (const key of ['position', 'normal']) rest.morphAttributes[key] = [full.attributes[key]]
    const film = mesh(g, rest, m)
    film.renderOrder = 1
    const halo = flare(g, 0, 0, 0, diameter, '#0863ff')
    cells[id] = { g, film, m, halo, anchor, power: 0 }
  }
  function cuff(id, cy, cz, rx, rz, h, arc, baffles, offset) {
    bladder(
      id,
      [0, cy, cz],
      (u, v, p) => {
        const a = PI + (u - 0.5) * arc,
          b = tau * v
        const end = Math.pow(Math.max(0, Math.sin(PI * u)), 0.265)
        const side = sp(Math.cos(b), 0.73)
        const seam = Math.pow(Math.abs(Math.cos(baffles * PI * u)), 18)
        const y = h * sp(Math.sin(b), 0.6) * end * (0.78 + 0.22 * p) * (1 - 0.082 * seam)
        const waist = 1 + (0.035 * y) / h
        const balloon = (1 - 0.53 * seam) * end
        const stretch = (1 - side) * 0.5
        // At the center of a pouch the inner excursion grows by half the
        // resting wall-to-wall thickness. The rim also spreads vertically.
        const depth = 8.9 + (7.5 * stretch * p - 7.7 * side) * balloon
        const x = (rx * waist - depth) * Math.sin(a)
        const z = (rz * waist - 1.18 * depth) * Math.cos(a)
        return [x, y, z]
      },
      offset,
      h * 4.65,
    )
  }
  cuff('cell_calf_upper', 359, -72, 49, 70, 68, PI * 1.7, 5, [42, 9, 21])
  cuff('cell_calf_lower', 229, -72, 44, 61, 57, PI * 1.67, 5, [36, 8, 23])
  cuff('cell_achilles', 112, -81, 42, 52, 47, PI * 1.21, 4, [30, 7, -30])

  bladder(
    'cell_instep',
    [0, 86, 54],
    (u, v, p) => {
      const a = (u - 0.5) * 3.21,
        b = tau * v,
        end = Math.sin(PI * u) ** 0.28
      const z = 62 * sp(Math.sin(b), 0.76) * end * (0.86 + 0.14 * p)
      const seam = 0.42 * gauss((Math.abs(z) - 19) / 2.55)
      const outward = sp(Math.cos(b), 0.64)
      const bulge = (7.2 * outward - 4.8 * (1 - outward) * p) * end * (1 - seam)
      return [(34 + bulge) * Math.sin(a), -16 + (24 + bulge) * Math.cos(a) - 0.24 * z, z]
    },
    [21, 5, 30],
    168,
  )

  function sole(u, v, p) {
    const a = (u - 0.5) * PI,
      b = tau * v,
      z = 127 * Math.sin(a)
    const f = sp(Math.cos(a), 0.53)
    const x = 42 * sp(Math.cos(b), 0.69) * f * (1 - 0.105 * gauss((z + 15) / 31))
    const side = sp(Math.sin(b), 0.62)
    const arch = 3.7 * gauss((z + 14) / 38)
    const y = (6.8 * side + 3.45 * (1 + side) * p) * f * (1 - 0.235 * Math.cos(z * 0.079) ** 18) + arch
    return [x, y, z]
  }
  bladder('cell_sole', [0, 38, 2], sole, [33, 6, 53], 195)
  // Inner calf contour is a subdued depth cue. Its lower end follows the ankle.
  const legM = new T.ShaderMaterial({
    transparent: true,
    side: T.FrontSide,
    depthWrite: false,
    uniforms: { opacity: { value: 1 } },
    vertexShader: `varying vec3 n,e; varying float y;
    void main(){vec4 p=modelViewMatrix*vec4(position,1.);n=normalMatrix*normal;
      e=-p.xyz; y=position.y;gl_Position=projectionMatrix*p;}`,
    fragmentShader: `varying vec3 n,e;varying float y;uniform float opacity;
    void main(){float f=pow(clamp(1.-abs(dot(normalize(n),normalize(e))),0.,1.),2.);
      gl_FragColor=vec4(vec3(.13,.27,.44)+.59*f,opacity*(.06+.47*f)*smoothstep(69.,118.,y)*(1.-smoothstep(405.,461.,y)));
      #include <colorspace_fragment>
    }`,
  })
  const leg = mesh(
    inside,
    surface(96, 116, (u, v) => {
      const y = 73 + 397 * v,
        a = u * tau
      const r = 17 + 5 * step(158, 357, y) + 2 * gauss((y - 340) / 72)
      return [r * Math.sin(a), y, -68 + (r + 11) * Math.cos(a) + 15 * gauss((y - 78) / 40)]
    }),
    legM,
  )
  leg.renderOrder = 2
  const heat = group(cells.cell_sole.g, 'heat_sole')
  function pad(u, v) {
    const a = tau * u,
      z = 122 * sp(Math.cos(a), 0.72) * v
    const x = 37 * sp(Math.sin(a), 0.74) * v * (1 - 0.13 * gauss((z + 10) / 32))
    const y = 7.54 + 3.7 * gauss((z + 14) / 38) - 3 * (x / 38) ** 4 - 3.4 * (z / 123) ** 6
    return [x, y, z, x / 38, z / 122]
  }
  const film = laminate(heat, pad, true)
  const heel = flare(inside, 10, 103, -109, 133, '#ff6029')
  const modeDuration = spec.kinematics.mode_frames / spec.output.fps
  function animate(t) {
    const elapsed = t - 11.5
    const mode = Math.floor((elapsed + 0.00001) / modeDuration)
    const p = elapsed / modeDuration - mode
    const heatPower = active(t, [17.15, 20.97], 0.32)
    const level = Math.floor(sat((t - 17.29) / 3.61) * 2.9999)
    const spread = 0.18 + 0.38 * step(18.35, 18.75, t) + 0.44 * step(19.54, 19.94, t)
    film(t, heatPower, spread)
    heel.material.opacity = heatPower * (0.08 + 0.11 * spread) * (0.84 + 0.16 * Math.cos(PI * t * 2))
    legM.uniforms.opacity.value = 1 - 0.82 * heatPower
    for (const { id, inflate_order: k } of spec.parts.filter((p) => p.inflate_order)) {
      const c = cells[id]
      const start = [0, 7.94, 9.37][k - 1]
      // Three illustrative pressure settings on the same pair of cells,
      // independent of the three massage programs which follow later.
      const ramp =
        k === 1
          ? spec.kinematics.pressure_steps_s.reduce((a, b) => a + step(b, b + 0.4, t) / 3, 0)
          : step(start, start + 0.65, t)
      let power = ramp * (1 - step(10.74, 11.46, t))
      if (mode >= 0 && mode < 3) {
        const on = mode === 0 ? k === 1 || id === 'cell_achilles' : mode === 1 ? id.includes('calf') : true
        const delay = mode === 2 ? (k - 1) * 0.227 : 0
        power = on ? step(delay, delay + 0.255, p) * (1 - step(0.795, 1, p)) : 0
      }
      c.power = power
      c.film.morphTargetInfluences[0] = power
      c.m.uniforms.pressure.value = power
      c.m.uniforms.intensity.value = 1 - 0.69 * heatPower
      c.halo.material.opacity = 0.012 + 0.32 * power
    }
    return { mode, level, p }
  }
  return { cells, animate, heat, heatAnchor: pad(0.092, 0.89).slice(0, 3) }
}
