import { T, PI, tau, V, mesh, group, mat, tube, ell, step } from './studio.js'
import { plaque } from './trim.js'

// All rotations are about the steel pin (local Z). The carriage translates as a unit.
export function mechanism(parent, spec) {
  const d = spec.kinematics.estimated_mm
  const carrier = group(parent, 'mount_rods', 0, d.axis_y, d.axis_z)
  const bright = mat('#b8bcc2', 0.2, { metalness: 1, envMapIntensity: 1.6 }),
    black = mat('#282934', 0.34, { metalness: 0.55 })
  const rubber = mat('#ff6a1f', 0.55),
    collar = mat('#de4511', 0.47)
  const contact = { value: 0 }
  rubber.onBeforeCompile = (s) => {
    s.uniforms.contact = contact
    s.vertexShader =
      'varying float surfaceY;\n' +
      s.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\n surfaceY=(modelMatrix*vec4(position,1.)).y;',
      )
    s.fragmentShader =
      'uniform float contact; varying float surfaceY;\n' +
      s.fragmentShader.replace(
        '#include <emissivemap_fragment>',
        '#include <emissivemap_fragment>\n totalEmissiveRadiance+=vec3(1.,.91,.68)*smoothstep(88.,98.,surfaceY)*(.27+1.39*pow(clamp(1.-abs(dot(normalize(vViewPosition),normal)),0.,1.),1.17))*contact;',
      )
  }
  const axis = (g, m, x, z, r, length) => {
    const o = mesh(g, new T.CylinderGeometry(r, r, length, 64), m, x, 0, z)
    o.rotation.x = PI / 2
    return o
  }
  const ring = (g, m, r, z, w) => mesh(g, new T.TorusGeometry(r, w, 12, 64), m, 0, 0, z)
  const controls = [],
    pistons = []
  const base = group(parent, 'drive_case')
  for (const [i, x] of d.axis_x.entries()) {
    const pin = group(carrier, 'spindle_' + i, x, 0, 0)
    axis(pin, bright, 0, -6, 6.2, 142)
    const drum = group(pin, i ? 'roller_right' : 'roller_left')
    const half = [
      [0, 11.6],
      [9, 11.8],
      [15, 13.6],
      [20, 18.3],
      [25, 21.7],
      [31, 22.8],
      [36, 22],
      [41, 19.6],
      [44, 16.8],
      [45, 12],
      [45, 7],
      [44, 6],
    ]
    const profile = [
      ...half
        .slice(1)
        .reverse()
        .map(([z, r]) => [-z, r]),
      ...half,
    ]
    const spline = new T.CatmullRomCurve3(profile.map(([z, r]) => V(r, z, 0)))
    const geo = new T.LatheGeometry(
      spline.getPoints(144).map((p) => new T.Vector2(p.x, p.y)),
      96,
    )
    mesh(drum, geo, rubber).rotation.x = PI / 2
    for (const sign of [-1, 1]) {
      axis(pin, bright, 0, sign * 48.3, 8.7, 6.5)
      ring(pin, black, 8.4, sign * 51.5, 0.9)
      ring(drum, collar, 12.05, sign * 10, 0.52)
      ring(drum, rubber, 13.8, sign * 15, 0.67)
      ring(drum, collar, 13.1, sign * 44.95, 0.63)
      for (let j = 0; j < 10; j++) {
        const a = (tau * j) / 10 + sign * 0.18
        const g = group(drum, 'lobe')
        g.rotation.z = a
        const knob = ell(g, rubber, 0, 22.3, sign * 30.5, 5.7, 4.4, 8.4, 22)
        knob.rotation.y = sign * 0.32
      }
      if (sign === 1)
        for (let j = 0; j < 16; j++) {
          const g = group(drum, 'grip')
          g.rotation.z = (tau * j) / 16
          ell(g, rubber, 0, 11.6, 0, 1.13, 1.18, 10.8, 16)
        }
    }
    axis(pin, black, 0, 61.8, 10.3, 6.3)
    axis(pin, bright, 0, 65.8, 8, 2.1)
    ring(pin, bright, 9.9, 64.5, 0.65)
    mesh(pin, new T.CylinderGeometry(3.8, 3.8, 1.2, 6), black, 0, 0, 67).rotation.x = PI / 2
    axis(pin, black, 0, -65, 11, 9)
    ring(pin, bright, 11, -60, 1.3)
    // The shaft ends in a short bearing yoke. Its ends clear the lobes.
    plaque(pin, black, 24, 25, 8, 4, 1, 0, 0, -74)

    const bridge = group(pin, 'bearing_support')
    plaque(bridge, black, 24, 24, 9, 4, 0.9, 0, 0, 59)
    tube(
      bridge,
      bright,
      [
        [0, -6, 61],
        [0, -12, 60],
        [9, -18, 51],
        [19, -24, 41],
        [19, -24, 9],
      ],
      2.7,
    )
    tube(
      bridge,
      black,
      [
        [0, -6, -65],
        [0, -12, -65],
        [9, -18, -55],
        [19, -24, -41],
        [19, -24, 14],
      ],
      3.3,
    )
    // The shoulders of the bearings sit on four nested sleeves, entirely
    // underneath the shaft. No rail remains above the lowered assembly.
    for (const z of [-67, 61]) {
      const leg = group(base, 'lift', x, 5.7, d.axis_z + z)
      const stages = []
      for (let k = 0; k < 4; k++) {
        const r = 10.5 - k * 1.54
        const sleeve = group(leg, 'sleeve')
        mesh(sleeve, new T.CylinderGeometry(r, r, 14.5, 44), k % 2 ? bright : black, 0, 7.25, 0)
        mesh(sleeve, new T.CylinderGeometry(r + 0.38, r + 0.38, 1.8, 44), black, 0, 13.6, 0)
        stages.push(sleeve)
      }
      pistons.push(stages)
    }
    controls.push({ drum, pin })
  }
  const graphite = mat('#222630', 0.68, { metalness: 0.22 }),
    bevel = mat('#484e58', 0.4, { metalness: 0.48 })
  function tray(material, x, y, z, w, l, h, r, b) {
    const o = plaque(base, material, w, l, r, h, b, x, y, z)
    o.rotation.x = -PI / 2
  }
  tray(graphite, 0, 3.77, 102, 201, 146, 1.65, 14, 0.55)
  // Raised motor shrouds on either side, with a recessed center deck.
  for (const sign of [-1, 1]) {
    const x = sign * 84
    tray(bevel, x, 7, 101, 29, 139, 8, 12, 1.1)
    tray(graphite, x, 15.8, 101, 28, 137, 3, 11, 1.3)
    for (let j = 0; j < 7; j++) tray(black, x, 19.9, 80 + j * 6.7, 17, 2, 0.52, 0.94, 0.15)
    for (const z of [46, 157]) {
      mesh(base, new T.CylinderGeometry(3.85, 3.85, 1.15, 32), bright, x, 20.14, z)
      mesh(base, new T.CylinderGeometry(1.75, 1.75, 0.34, 6), graphite, x, 20.84, z)
    }
  }
  tray(graphite, 0, 6.6, 102, 11, 136, 5, 5, 0.65)
  return {
    carrier,
    base,
    controls,
    pose(t, anatomy) {
      const drop = step(16.25, 18.14, t)
      const seconds = Math.min(10, Math.max(0, t - 6))
      // Integral of the signed angular speed. Constant velocity away from
      // the reversal, smooth braking to zero at 8.5s, 0.08s dwell.
      const ramp = (x) => (x < 0 ? 0 : x < 0.4 ? (x * x) / 0.8 : x - 0.2)
      const phase = 2.35 * (ramp(2.46) - ramp(Math.abs(seconds - 2.5) - 0.04) + ramp(seconds - 9.6))
      const y = d.axis_y - d.hide_descent * drop
      carrier.position.y = y
      for (const [i, { drum }] of controls.entries()) drum.rotation.z = (i ? 1 : -1) * phase
      for (const stages of pistons) stages.forEach((stage, i) => (stage.position.y = (i * (y - 31.3)) / 3))
      contact.value = anatomy ? 0.79 + 0.09 * Math.sin(phase * 10) : 0
    },
  }
}
