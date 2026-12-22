import { group, step, ease, sat, scan, active, PI } from './studio.js'
import { foam, heating } from './foam.js'
import { anatomy } from './cervical.js'
import { mechanism } from './rollers.js'

export function build({ scene, spec, pass, look, ui, gl, hemi, key, fill, rim, ctx }) {
  const root = group(scene, 'foam_body'),
    form = foam(root, spec, gl)
  const heater = heating(root),
    rig = mechanism(root, spec),
    body = anatomy(scene)
  for (const part of [rig.carrier, rig.base])
    part.traverse((o) => {
      if (o.isMesh) {
        o.material.clippingPlanes = [form.inside]
        o.material.clipShadows = true
      }
    })
  const [entry, exit] = spec.scan_wipes_s
  const left = rig.controls[0].pin,
    right = rig.controls[1].pin
  function setup(t) {
    const neck = t >= 11 && t < 16,
      profile = t >= spec.kinematics.profile_cut_s[0] && t < spec.kinematics.profile_cut_s[1]
    const open = step(4.47, 5.45, t) * (1 - step(18.52, 18.99, t))
    const k = step(...entry, t) * (1 - step(...exit, t))
    const lift = step(19.47, 20.46, t) * (1 - step(20.46, 21.51, t))
    const energy = active(t, [19.43, 21.55], 0.21)
    const transparent = active(t, [19.06, 21.93], 0.34)
    rig.pose(t, neck)
    body.pose(t)
    body.root.visible = neck
    heater.animate(t, energy, lift)
    rig.base.visible = rig.carrier.visible = neck || open > 0
    if (t < spec.kinematics.profile_cut_s[0]) {
      const a = ease(-0.41, 2.52, t),
        b = t / 2.06
      look(14 + 24 * a, 19 + 10 * b, 505 + 33 * b, 0, 57, 0)
    } else if (profile) {
      const a = ease(1.7, 4.4, t)
      look(-86 + 10 * a, 7 + 4 * a, 307 - 26 * sat((t - 2.06) / 1.94), 27, 57, 0, 15)
    } else if (t < 5.46) {
      const a = ease(3.54, 5.82, t)
      look(23 + 9 * a, 23 + 6 * a, 541 - 14 * a, 0, 56, 0)
    } else if (t < 6) {
      const a = step(5.4, 6.14, t)
      look(33 - a, 33 + a, 216 - 5 * a, 0, 67, 101)
    } else if (t < 8.97) {
      const a = ease(5.6, 9.45, t)
      look(32 - 9 * a, 34 + 5 * a, 211 * (1 - (0.07 * (t - 6)) / 2.97), 0, 67, 101)
    } else if (t < 11) {
      const a = ease(8.37, 11.5, t)
      look(52 - 15 * a, 23 + 9 * a, 121 - (7 * (t - 8.97)) / 2, -7 + 15 * a, 72, 100 + 9 * a, 20)
    } else if (neck) {
      const a = ease(10.29, 16.6, t),
        b = (t - 11) / 5
      look(-70 - 20 * a, 7 - 4 * a, 355 - 48 * b, 0, 134 + 3 * b, 41 + 39 * a, 18)
    } else if (t < 18.59) {
      // The camera stays close during the stroke. Pull out only after it lands.
      const a = ease(15.42, 19.27, t)
      look(17 + 4 * a, 34 + 3 * a, 187 + 2 * a, 0, 65, 96)
    } else {
      const a = ease(18.62, 22.35, t),
        b = ease(21.48, 24.68, t)
      look(
        25 - 21 * a - 21 * b,
        35 - 8 * a + 13 * b,
        591 + 6 * a + 17 * b,
        0,
        65 + 21 * Math.sin(sat((t - 19) / 3) * PI) - 10 * b,
        0,
      )
    }
    function expose(dark, ghost = false, alpha = 1) {
      form.show(neck ? 0 : open, profile, ghost, neck)
      if (neck) form.inside.constant = 0
      form.floor.visible = !dark
      form.floor.scale.x = profile ? 0.123 : 1
      for (const o of form.floor.children)
        o.material.opacity = profile ? 0.17 : o === form.floor.children[0] ? 0.13 : 0.29
      scene.environmentIntensity = neck ? 0.16 : dark ? 0.22 : 0.28
      hemi.intensity = neck ? 0.4 : dark ? 0.46 : 0.65
      key.intensity = neck ? 0.72 : dark ? 1.23 : 1.28
      fill.intensity = neck ? 0.19 : dark ? 0.31 : 0.41
      rim.intensity = neck ? 0.84 : dark ? 1.29 : 0.82
      pass(neck ? '#12161f' : dark ? '#000000' : '#ffffff', alpha, neck ? 0.22 : ghost ? 0.48 : 0)
    }
    scan(
      ctx,
      k,
      () => expose(false),
      () => {
        if (neck) return expose(true, true)
        if (transparent < 1) expose(true)
        if (transparent > 0) expose(true, true, transparent)
      },
    )
    if (profile) {
      const alpha = active(t, [2.1, 4])
      ui.label(root, '7 cm', [0, 70, -113], -154, -116, alpha, '#89dafb', true)
      ui.label(root, '10 cm', [0, 100, 103], 147, -97, alpha, '#89dafb', true)
    }
    for (const c of spec.callouts) {
      const a = active(t, c.show)
      if (!a) continue
      if (c.id === 'c_hidden') {
        const macro = t >= 8.97
        const reverse = step(8.18, 8.47, t) * (1 - step(8.74, 8.965, t))
        const text = t < 8.5 ? '히든 안마볼  ·  정회전' : '히든 안마볼  ·  역회전'
        ui.label(
          left,
          text,
          macro ? [0, 19, 29] : [-13, 18, -29],
          macro ? -170 : -192,
          macro ? -102 : -143,
          a,
          '#ffae63',
          true,
        )
        if (reverse > 0) ui.cross(right, [0, 17, 31], reverse, 54)
      }
      if (c.id === 'c_cervical') {
        ui.label(left, c.text_ko, [0, 26, 30], 241, -62, a, '#fff0c5')
        for (const z of [30, -30]) ui.cross(left, [0, 26, z], a, 60)
      }
      if (c.id === 'c_descent') {
        ui.label(right, c.text_ko, [23, 4, 26], 188, -36, a, '#ffac63', true)
        // Original contact surface reference and a moving stroke marker.
        const [x0, y0] = ui.project(root, [-64, 100, 104]),
          [x1, y1] = ui.project(root, [64, 100, 104])
        const [x2, y2] = ui.project(right, [28, 26, 0])
        ctx.save()
        ctx.globalAlpha = a * 0.9
        ctx.strokeStyle = '#29323e'
        ctx.lineWidth = 2
        ctx.shadowColor = 'white'
        ctx.shadowBlur = 4
        ctx.setLineDash([10, 8])
        ctx.beginPath()
        ctx.moveTo(x0, y0)
        ctx.lineTo(x1, y1)
        ctx.stroke()
        ctx.setLineDash([])
        if (y2 - y1 > 20) {
          ctx.strokeStyle = '#fff'
          ctx.shadowColor = 'black'
          ctx.shadowBlur = 4
          ctx.beginPath()
          ctx.moveTo(x1, y1)
          ctx.lineTo(x2, y2)
          ctx.moveTo(x2 - 7, y2 - 10)
          ctx.lineTo(x2, y2)
          ctx.lineTo(x2 + 7, y2 - 10)
          ctx.stroke()
        }
        ctx.restore()
      }
      if (c.id === 'c_heat' && energy > 0.12)
        ui.label(heater.heat, c.text_ko, heater.anchor, 221, -89, a, '#ff914f', true)
    }
  }
  return setup
}
