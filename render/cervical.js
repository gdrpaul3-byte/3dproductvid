import {
  T,
  PI,
  tau,
  V,
  group,
  mesh,
  mat,
  flat,
  tube,
  seq,
  ell,
  sp,
  gauss,
  surface,
  mix,
  step,
  flare,
} from './studio.js'

// A single loft from the crown, over the occiput and jaw, to the shoulders.
// Each station measures [distance along Z, half width, dorsal Y, anterior Y].
const stations = [
  [-148, 0.1, 163, 164],
  [-143, 25, 133, 195],
  [-133, 43, 106, 215],
  [-113, 62, 82, 236],
  [-91, 73, 68, 250],
  [-67, 79, 63, 258],
  [-44, 80, 58, 260],
  [-25, 79, 59, 258],
  [-15, 78, 62, 260],
  [-6, 76, 66, 257],
  [1, 74, 72, 250],
  [8, 72, 79, 249],
  [17, 69, 88, 249],
  [26, 65, 92, 246],
  [32, 61, 94, 244],
  [41, 57, 98, 243],
  [48, 53, 100, 241],
  [54, 50, 101, 239],
  [59, 49, 102, 237],
  [65, 48, 103, 230],
  [69, 48, 104, 211],
  [75, 48, 104, 198],
  [89, 49, 104, 194],
  [108, 51, 104, 196],
  [124, 57, 103, 199],
  [139, 68, 100, 201],
  [152, 89, 96, 204],
  [167, 124, 90, 208],
  [185, 165, 82, 212],
  [210, 191, 70, 217],
  [250, 202, 59, 228],
  [315, 206, 54, 237],
  [450, 205, 49, 240],
  [650, 205, 49, 240],
]
const profile = new T.CatmullRomCurve3(
  stations.map(([z, w, lo, hi]) => V(w, lo, hi)),
  false,
  'catmullrom',
  0.44,
)
function head(u, v) {
  const a = tau * u,
    b = v * (stations.length - 1),
    i = Math.min(stations.length - 2, Math.floor(b))
  const z = mix(stations[i][0], stations[i + 1][0], b - i)
  const { x: r, y: lo, z: hi } = profile.getPoint(v)
  const x = r * Math.sin(a),
    front = Math.max(0, Math.cos(a))
  const nose = gauss(x / 10) * (11 * gauss((z - 12) / 15) + 13 * gauss((z - 21) / 8))
  const mouth =
    gauss(x / 24) * (5 * gauss((z - 34) / 3) + 4 * gauss((z - 40) / 3) - 2 * gauss((z - 37) / 1.5))
  const brow =
    gauss((Math.abs(x) - 30) / 19) * (6 * gauss((z + 13) / 7) - 7 * gauss(z / 9) + 4 * gauss((z - 15) / 13))
  const cushion = step(39, 70, z) * (1 - step(138, 165, z)) * (1 - front)
  const nape = (1 + Math.cos(a)) * 0.5
  const y = mix(lo, hi, mix(nape, nape ** 1.92, cushion)) + front * (nose + mouth + brow) - 3.5 * cushion
  return [x, y, z, 112 * u, (z + 148) / 3.53]
}
function dots() {
  return new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: T.FrontSide,
    vertexShader: `
   varying vec2 coord;varying vec3 N,E;
   void main(){
    vec4 p=modelViewMatrix*vec4(position,1.);
    N=normalize(normalMatrix*normal);E=normalize(-p.xyz);
    coord=uv;gl_Position=projectionMatrix*p;
   }`,
    fragmentShader: `
   varying vec2 coord;varying vec3 N,E;
   void main(){
    float edge=pow(1.-abs(dot(normalize(N),normalize(E))),2.45);
    vec2 d=fract(coord)-.5;
    float aa=clamp(fwidth(length(d)),.025,.18);
    float point=1.-smoothstep(.14-aa,.14+aa,length(d));
    float grid=1.-smoothstep(.003,.036,min(abs(d.x),abs(d.y)));
    vec3 cool=vec3(.24,.48,.68);
    vec3 amber=vec3(1.,.54,.17);
    vec3 col=mix(vec3(.022,.065,.118),cool,point*.92+grid*.07);
    col=mix(col,amber,smoothstep(.02,.89,edge));
    gl_FragColor=vec4(col,.14+point*.53+edge*.82+.07*grid);
    #include <colorspace_fragment>
   }`,
  })
}
function glass() {
  return new T.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: T.DoubleSide,
    vertexShader: `
   varying vec3 N,E,P;
   void main(){
    vec4 p=modelViewMatrix*vec4(position,1.); N=normalize(normalMatrix*normal);
    E=normalize(-p.xyz);P=position;gl_Position=projectionMatrix*p;
   }`,
    fragmentShader: `
   varying vec3 N,E,P;
   void main(){
    vec3 n=normalize(N),v=normalize(E);
    float f=pow(1.-abs(dot(n,v)),1.7);
    float l=max(0.,dot(n,normalize(vec3(-.67,.86,.6))));
    float spec=pow(max(0.,dot(reflect(-v,n),normalize(vec3(.1,.98,.47)))),10.);
    vec3 c=mix(vec3(.072,.2,.32),vec3(.83,.94,1.),.23+l*.6+f*.62)+spec;
    gl_FragColor=vec4(c,(.47+f*.35+l*.19)*(gl_FrontFacing?1.:.42));
    #include <colorspace_fragment>
   }`,
  })
}
// Each vertebra has a waisted body, two pedicles, lateral processes,
// an arch enclosing the cord and a posterior spinous process.
function vertebra(parent, bone, i) {
  const w = 12 + i * 0.69,
    h = i === 0 ? 5.1 : 6.1
  const body = surface(52, 26, (u, v) => {
    const a = u * tau,
      b = (v - 0.5) * PI
    const r =
      sp(Math.cos(b), 0.37) *
      (1 - 0.19 * gauss((v - 0.5) / 0.222) + 0.044 * Math.cos(3 * a + v * PI) + 0.025 * Math.sin(a * 5))
    return [
      w * sp(Math.cos(a), 0.78) * r,
      (10.1 + 0.47 * i) * sp(Math.sin(a), 0.8) * r,
      sp(Math.sin(b), 0.48) * h + Math.cos(a * 2) * 0.47,
    ]
  })
  mesh(parent, body, bone)
  for (const s of [-1, 1]) {
    tube(
      parent,
      bone,
      [
        [s * 8, -6, 0],
        [s * 11, -12, 1],
        [s * 9, -20, 0],
        [s * 5, -24, 0],
        [0, -25, 2],
      ],
      3.48,
      false,
      36,
      14,
    )
    const process = ell(parent, bone, s * 16, -11, 0.6, 8, 4.7, 3.2)
    process.rotation.z = -s * 0.32
    ell(parent, bone, s * 11, -17, 0, 5, 5.8, 6.6)
    const facet = ell(parent, bone, s * 2.1, -27, 3.4, 3.1, 6.3 + i * 0.6, 3.3)
    facet.rotation.x = -0.58
  }
}
export function anatomy(scene) {
  const root = group(scene, 'human_head_neck'),
    spine = group(root, 'cervical_spine')
  const skin = dots(),
    bone = glass()
  const body = mesh(root, surface(228, 230, head, true), skin)
  body.renderOrder = 7
  // Curvature varies smoothly through C1–C7 and flattens toward T1.
  const yAt = (z) => 142 + 23 * Math.cos((z - 84) * 0.019) - 0.05 * (z - 84)
  const level = (i) => 30 + i * 17.6
  const disc = mat('#ffe14a', 0.36, {
    emissive: '#ffa900',
    emissiveIntensity: 0.84,
    transparent: true,
    opacity: 0.92,
  })
  for (let i = 0; i < 7; i++) {
    const z = level(i),
      g = group(spine, 'C' + (i + 1), 0, yAt(z), z)
    g.rotation.x = -Math.atan((yAt(z + 1) - yAt(z - 1)) * 0.5)
    vertebra(g, bone, i)
    if (i > 0) ell(g, disc, 0, 0, 8.47, 12.8 + i * 0.36, 10, 2.13, 36)
  }
  // Occipital condyles and a transition to the first thoracic vertebra.
  for (const s of [-1, 1]) {
    const condyle = ell(spine, bone, s * 9, yAt(22) - 3, 20, 6, 7, 7.8)
    condyle.rotation.x = -0.34
  }
  const thoracic = group(spine, 'T1', 0, yAt(152), 152)
  thoracic.rotation.x = 0.44
  vertebra(thoracic, bone, 7)
  const cord = seq(100, (u) => {
    const z = 29 + 140 * u
    return [0, yAt(z) - 16, z]
  })
  const cordGeo = new T.TubeGeometry(new T.CatmullRomCurve3(cord.map((p) => V(...p))), 180, 2.66, 16, false)
  const colors = []
  for (let i = 0; i < cordGeo.attributes.position.count; i++) {
    const z = cordGeo.attributes.position.getZ(i),
      alpha = step(30, 43, z) * (1 - step(146, 165, z))
    colors.push(1, 0.24, 0.021, alpha)
  }
  cordGeo.setAttribute('color', new T.Float32BufferAttribute(colors, 4))
  mesh(spine, cordGeo, flat(0xffffff, { vertexColors: true, transparent: true, depthWrite: false }))
  tube(
    spine,
    flat('#fff1aa'),
    cord.slice(10, 84).map(([x, y, z]) => [x - 2.46, y, z]),
    0.49,
  )
  for (let i = 1; i < 7; i++)
    flare(spine, 0, yAt(level(i)) + 1, level(i) + 7, 36, '#ffa91c').material.opacity = 0.13
  return {
    root,
    spine,
    pose(t) {
      const breath = Math.sin((t - 11) * 1.57)
      root.position.y = 0.48 * breath
      spine.rotation.x = 0.012 * breath
      spine.position.y = 1.14 * breath
    },
  }
}
