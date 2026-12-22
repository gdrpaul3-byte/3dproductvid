import { T, flat, group, mat, mesh, V } from './studio.js'

// Texture coordinates are physical millimetres. Blend the three tangent frames
// before converting to view space. The weave remains uniform around the bolster.
export function dimpled(m, period) {
  m.onBeforeCompile = (s) => {
    const decl = 'varying vec3 pLocal, nLocal;\n'
    s.vertexShader =
      decl +
      s.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\n pLocal=position; nLocal=normal;',
      )
    s.fragmentShader =
      decl +
      s.fragmentShader
        .replace(
          '#include <map_fragment>',
          `
      vec3 oN=normalize(nLocal), wt=pow(abs(oN),vec3(5.));
      wt/=dot(wt,vec3(1.));
      vec3 xyz=pLocal/${period.toFixed(2)};
      diffuseColor.rgb*=wt.x*texture2D(map,xyz.zy).rgb+
        wt.y*texture2D(map,xyz.xz).rgb+wt.z*texture2D(map,xyz.xy).rgb;`,
        )
        .replace(
          '#include <normal_fragment_maps>',
          `
      vec2 a=texture2D(normalMap,xyz.zy).rg*2.-1.;
      vec2 b=texture2D(normalMap,xyz.xz).rg*2.-1.;
      vec2 c=texture2D(normalMap,xyz.xy).rg*2.-1.;
      vec3 d=wt.x*vec3(0.,a.y,a.x)+wt.y*vec3(b.x,0.,b.y)+wt.z*vec3(c,0.);
      normal=normalize(normal+mat3(viewMatrix)*(d-oN*dot(oN,d))*1.1);`,
        )
  }
  return m
}

// Cellular pores and a 4 mm denser cover band. Heights are sampled from the
// same loft as the cushion, so the band follows the changing cut position.
function porous(sample, profile) {
  const n = 512,
    lookup = new Float32Array(n * n)
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++)
      lookup[x + y * n] = sample(((x + 0.5) / n) * 620 - 310, ((y + 0.5) / n) * 430 - 215)
  const height = new T.DataTexture(lookup, n, n, T.RedFormat, T.FloatType)
  height.needsUpdate = true
  const m = mat(profile ? '#d9cdbc' : '#e9e1d2', 0.96, { side: T.DoubleSide })
  m.onBeforeCompile = (s) => {
    s.uniforms.heights = { value: height }
    s.vertexShader =
      'varying vec3 local;\n' +
      s.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\n local=(modelMatrix*vec4(position,1.)).xyz;',
      )
    s.fragmentShader =
      `
    uniform sampler2D heights; varying vec3 local;
    float hash(vec2 a){vec3 p=fract(a.xyx*vec3(.1231,.1137,.0913));p+=dot(p,p.yzx+19.19);return fract((p.x+p.y)*p.z);}
    float pore(vec2 p){
      vec2 u=floor(p),v=fract(p);
      float r=length(v-.25-.5*vec2(hash(u),hash(u+13.1)));
      return (1.-smoothstep(.06,.31,r))*hash(u+5.3);
    }
    ` +
      s.fragmentShader.replace(
        '#include <color_fragment>',
        `
    #include <color_fragment>
    float heightHere=texture2D(heights,local.xz/vec2(620.,430.)+.5).r;
    float depth=heightHere-local.y;
    vec2 uvCut=vec2(local.x+local.z,local.y+.15*local.z);
    float holes=.4*pore(uvCut*.76)+.26*pore(uvCut*1.64);
    float surface=.95-holes-.105*hash(floor(uvCut*4.));
    surface*=.65+.35*smoothstep(0.,43.,local.y);
    surface*=.88+.12*smoothstep(0.,18.,depth);
    float cover=1.-smoothstep(3.7,4.1,depth);
    diffuseColor.rgb=mix(diffuseColor.rgb*surface,vec3(.95,.94,.915),cover);
    diffuseColor.rgb*=1.-.28*exp(-abs(depth-4.1)*2.);
    `,
      )
  }
  return m
}
// A closed manifold is counted front-to-back in the stencil buffer for EACH
// cutting plane. The cap only draws in the nonzero winding region. No mirrored
// slabs, coplanar center edges, or interpolated cap edges.
export function sectionVolume(parent, gl, solid, top, d) {
  gl.localClippingEnabled = true
  const aperture = group(parent, 'stencil_section')
  const zSweep = new T.Plane(V(0, 0, -1), d.window_back_z)
  const x = d.window_half_width
  const planes = [
    new T.Plane(V(1, 0, 0), -x),
    new T.Plane(V(-1, 0, 0), -x),
    zSweep,
    new T.Plane(V(0, -1, 0), 3),
  ]
  const sagittal = new T.Plane(V(1, 0, 0), 0)
  const cuts = planes.concat(sagittal),
    mold = porous(top, false),
    profile = porous(top, true)
  const faces = cuts.map((plane, i) => {
    const g = group(aperture, 'cap_' + i)
    g.renderOrder = 20 + i
    for (const [side, op] of [
      [T.BackSide, T.IncrementWrapStencilOp],
      [T.FrontSide, T.DecrementWrapStencilOp],
    ]) {
      const mask = flat(0, {
        side,
        depthWrite: false,
        depthTest: false,
        colorWrite: false,
        stencilWrite: true,
        stencilFunc: T.AlwaysStencilFunc,
        stencilZPass: op,
        clippingPlanes: [plane],
      })
      const o = mesh(g, solid, mask)
      o.castShadow = o.receiveShadow = false
      o.renderOrder = side === T.BackSide ? 1 : 2
    }
    const base = i === 4 ? profile : mold,
      capMaterial = base.clone()
    capMaterial.onBeforeCompile = base.onBeforeCompile
    Object.assign(capMaterial, {
      stencilWrite: true,
      stencilRef: 0,
      stencilFunc: T.NotEqualStencilFunc,
      stencilZPass: T.ReplaceStencilOp,
      stencilZFail: T.ReplaceStencilOp,
      stencilFail: T.ReplaceStencilOp,
    })
    const bounds = i === 4 ? [] : planes.filter((p) => p !== plane)
    capMaterial.clippingPlanes = bounds.map((p) => p.clone().negate())
    const cap = mesh(g, new T.PlaneGeometry(850, 850), capMaterial)
    cap.renderOrder = 3
    cap.castShadow = false
    cap.quaternion.setFromUnitVectors(V(0, 0, 1), plane.normal.clone().negate())
    cap.onAfterRender = (renderer) => renderer.clearStencil()
    return (isProfile) => {
      g.visible = isProfile === (i === 4)
      plane.coplanarPoint(cap.position)
      bounds.forEach((b, j) => capMaterial.clippingPlanes[j].copy(b).negate())
    }
  })
  const inside = zSweep.clone().negate()
  return {
    aperture,
    inside,
    set(shell, insert, amount, isProfile) {
      aperture.visible = isProfile || amount > 0
      zSweep.constant = 215 - (215 - d.window_back_z) * amount
      inside.copy(zSweep).negate()
      const clip = isProfile ? [sagittal] : amount > 0 ? planes : null
      for (const group of [shell, insert])
        group.traverse((o) => {
          if (!o.isMesh) return
          o.material.clipIntersection = !isProfile
          o.material.clippingPlanes = clip
          o.material.clipShadows = true
        })
      faces.forEach((update) => update(isProfile))
    },
  }
}
