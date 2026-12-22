import { T, mesh, surface, seq, tube, flat, flare, PI } from './studio.js'

// A thin continuous laminate. The two broad thermal lobes diffuse into the weave.
// Position is evaluated on each product's support surface, including the bound edge.
export function laminate(parent, point, sole = false) {
  const uniforms = {
    time: { value: 0 },
    spread: { value: 0 },
    energy: { value: 0 },
    shoe: { value: sole ? 1 : 0 },
  }
  const m = new T.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    side: T.DoubleSide,
    vertexShader: `
    varying vec2 st;
    void main(){st=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: `
    varying vec2 st;uniform float time,spread,energy,shoe;
    void main(){
      vec2 p=st, q=mix(p,p.yx,shoe);
      float t=time*3.14159;
      float radius=.26+.34*spread+.036*sin(t);
      float r=length(vec2((abs(q.x)-.43)*1.38,q.y*.86));
      float h=exp(-r*r/(radius*radius))+.32*exp(-dot(p,p)*1.9);
      h+=.1*exp(-pow(abs(r-.75*fract(time*.74))/.12,2.))*(1.-fract(time*.74));
      vec2 weave=sin((p.xy+p.yx*vec2(.4,-.4))*mix(vec2(332.,103.),vec2(78.,260.),shoe));
      float fiber=weave.x*weave.y*.052;
      vec3 heat=mix(vec3(.30,.018,.009),vec3(1.,.082,.005),smoothstep(.01,.52,h));
      heat=mix(heat,vec3(1.,.61,.16),smoothstep(.35,1.25,h)*(.58+.42*spread));
      gl_FragColor=vec4(heat*(.82+.18*spread+fiber),.94*energy);
      #include <colorspace_fragment>
    }`,
  })
  const sheet = mesh(
    parent,
    surface(164, 58, (u, v) => point(u, v), true),
    m,
  )
  sheet.renderOrder = 6
  const binding = flat('#ffac68', { transparent: true, depthWrite: false })
  tube(
    parent,
    binding,
    seq(164, (u) => point(u, 1), true),
    sole ? 0.57 : 1.05,
    true,
    220,
  ).renderOrder = 7
  const glow = []
  for (const side of [-1, 1]) {
    const p = point(sole ? (side > 0 ? 0 : 0.5) : side > 0 ? 0.25 : 0.75, 0.45)
    const f = flare(parent, p[0], p[1] + 3, p[2], sole ? 118 : 197, '#ff520c')
    f.renderOrder = 8
    glow.push(f)
  }
  return (t, k, spread) => {
    parent.visible = k > 0.001
    uniforms.time.value = t
    uniforms.spread.value = spread
    uniforms.energy.value = k
    binding.opacity = 0.72 * k
    for (const [i, f] of glow.entries()) {
      const breath = 0.5 + 0.5 * Math.sin(t * PI + i * 0.73)
      f.material.opacity = k * (0.22 + 0.26 * spread + 0.13 * breath)
      f.scale.setScalar((sole ? 126 : 205) * (0.92 + 0.36 * spread + 0.12 * breath))
    }
  }
}
