// The mark in 3D. three.js reads the SVG and extrudes it; a small path tracer in a shader then follows
// the light, so reflections, soft shadows and the glow of the parcel on the frames are real.
import * as THREE from "three";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";

const FRAME = `
precision highp float; precision highp int; precision highp sampler2D;
uniform sampler2D tris, nodes, before; uniform int count, bounces; uniform vec2 size; uniform uint pass;
uniform vec3 eye, right, up, ahead; uniform float lens, focus, blur, bare, floorRough, glow;
uniform vec3 cFrame, cParcel, cFloor, sky; uniform vec4 pFrame, pParcel; // rough, metal, coat rough, stretch
uniform vec3 lc[4], lu[4], lv[4], le[4];
out vec4 color;
uint seed;
float rnd(){ seed = seed*747796405u+2891336453u; uint w=((seed>>((seed>>28u)+4u))^seed)*277803737u; w=(w>>22u)^w; return float(w)/4294967296.; }
bool boxed(vec3 ro, vec3 inv, vec3 a, vec3 b, float far){ vec3 p=(a-ro)*inv,q=(b-ro)*inv,m=min(p,q),M=max(p,q); float n=max(max(m.x,m.y),m.z),f=min(min(M.x,M.y),M.z); return f>=max(n,0.)&&n<far; }
struct Hit{ float t; vec3 n; int part; };
Hit scene(vec3 ro, vec3 rd, float far, bool any){
  Hit h=Hit(far,vec3(0),-1); vec3 inv=1./rd; int i=0;
  if(bare<.5 && rd.z<0.){ float t=-ro.z/rd.z; if(t>1e-3&&t<h.t){ h.t=t; h.n=vec3(0,0,1); h.part=0; if(any) return h; } }
  for(int g=0; g<4000 && i<count; g++){
    vec4 a=texelFetch(nodes,ivec2(0,i),0), b=texelFetch(nodes,ivec2(1,i),0);
    if(!boxed(ro,inv,a.xyz,b.xyz,h.t)){ i=int(a.w); continue; }
    int code=int(b.w);
    if(code>=0){ int first=code/64, many=code%64;
      for(int k=first;k<first+many;k++){
        vec4 v=texelFetch(tris,ivec2(0,k),0); vec3 e1=texelFetch(tris,ivec2(1,k),0).xyz, e2=texelFetch(tris,ivec2(2,k),0).xyz;
        vec3 p=cross(rd,e2); float d=dot(e1,p); if(abs(d)<1e-9) continue; d=1./d; vec3 s=ro-v.xyz; float u=dot(s,p)*d; if(u<0.||u>1.) continue;
        vec3 q=cross(s,e1); float w=dot(rd,q)*d; if(w<0.||u+w>1.) continue; float t=dot(e2,q)*d;
        if(t>1e-3&&t<h.t){ h.t=t; h.n=cross(e1,e2); h.part=int(v.w); if(any) return h; } } }
    i++;
  }
  if(h.part>0){ h.n=normalize(h.n); if(dot(h.n,rd)>0.) h.n=-h.n; }
  return h;
}
void basis(vec3 n, out vec3 t, out vec3 b){ t=normalize(abs(n.y)<.95?cross(vec3(0,1,0),n):cross(vec3(1,0,0),n)); b=cross(n,t); }
vec3 microfacet(vec3 V, vec2 a){ // the visible normals of GGX, Heitz 2018
  vec3 Vh=normalize(vec3(a*V.xy,V.z)); float l=dot(Vh.xy,Vh.xy); vec3 T1=l>0.?vec3(-Vh.y,Vh.x,0)/sqrt(l):vec3(1,0,0),T2=cross(Vh,T1);
  float r=sqrt(rnd()),p=6.2831853*rnd(),t1=r*cos(p),t2=r*sin(p),s=.5*(1.+Vh.z); t2=(1.-s)*sqrt(max(0.,1.-t1*t1))+s*t2;
  vec3 N=t1*T1+t2*T2+sqrt(max(0.,1.-t1*t1-t2*t2))*Vh; return normalize(vec3(a*N.xy,max(1e-4,N.z))); }
float smith(vec3 w, vec2 a){ vec2 s=a*w.xy; return 2./(1.+sqrt(1.+dot(s,s)/max(1e-6,w.z*w.z))); }
float fres(float f0,float c){ return f0+(1.-f0)*pow(clamp(1.-c,0.,1.),5.); }
vec3 around(vec3 rd){ return sky*(.35+.65*smoothstep(-.2,1.,rd.z)); }
vec3 follow(vec3 ro, vec3 rd, out float seen){
  vec3 sum=vec3(0), T=vec3(1); bool glossy=false; seen=1.;
  for(int n=0;n<bounces;n++){
    Hit h=scene(ro,rd,1e6,false);
    if(n>0) for(int i=0;i<4;i++){ vec3 N=cross(lu[i],lv[i]); float d=dot(rd,N); if(d>=0.) continue; float t=dot(lc[i]-ro,N)/d; if(t<1e-3||t>h.t) continue; vec3 p=ro+rd*t-lc[i];
      float x=dot(p,lu[i])/dot(lu[i],lu[i]),y=dot(p,lv[i])/dot(lv[i],lv[i]); if(abs(x)<1.&&abs(y)<1.){ if(glossy) sum+=T*le[i]*smoothstep(1.,.8,abs(x))*smoothstep(1.,.8,abs(y)); return sum; } }
    if(h.part<0){ if(n==0) seen=0.; sum+=T*around(rd)*(n==0?0.:1.); return sum; }
    vec3 P=ro+rd*h.t, t, b; basis(h.n,t,b); vec3 V=vec3(dot(-rd,t),dot(-rd,b),dot(-rd,h.n));
    vec3 c=h.part==0?cFloor:h.part==3?cParcel:cFrame; vec4 m=h.part==0?vec4(.6,0.,floorRough,1.):h.part==3?pParcel:pFrame;
    ro=P+h.n*2e-3; vec2 a; vec3 H,L; float f0=h.part==0?.009:.04; if(h.part==3) sum+=T*c*glow; float F=fres(f0,V.z), pF=clamp(F*2.,.12,.9);
    if(rnd()<pF){ a=vec2(m.z*m.z); H=microfacet(V,a); L=reflect(-V,H); if(L.z<=0.) return sum; T*=fres(f0,dot(V,H))/pF*smith(L,a); glossy=true; }
    else { T*=(1.-F)/(1.-pF);
      if(rnd()<m.y){ a=vec2(m.x*m.x*m.w,m.x*m.x); H=microfacet(V,a); L=reflect(-V,H); if(L.z<=0.) return sum; float f=pow(clamp(1.-dot(V,H),0.,1.),5.); T*=mix(c,vec3(1),f)*smith(L,a); glossy=true; }
      else { T*=c;
        for(int i=0;i<4;i++){ vec3 q=lc[i]+lu[i]*(2.*rnd()-1.)+lv[i]*(2.*rnd()-1.)-ro; float d2=dot(q,q); vec3 D=q/sqrt(d2), N=cross(lu[i],lv[i]); float A=length(N)*4.; float cl=-dot(D,normalize(N)), cs=dot(D,h.n);
          if(cl>0.&&cs>0.&&scene(ro,D,sqrt(d2)-.01,true).part<0) sum+=T*le[i]*.75*cs*cl*A/(3.14159265*d2); }
        float r=sqrt(rnd()),p=6.2831853*rnd(); L=vec3(r*cos(p),r*sin(p),sqrt(max(0.,1.-r*r))); glossy=false; } }
    rd=normalize(L.x*t+L.y*b+L.z*h.n);
    if(n>2){ float q=min(.95,max(T.x,max(T.y,T.z))); if(rnd()>q) return sum; T/=q; }
  }
  return sum;
}
void main(){
  ivec2 at=ivec2(gl_FragCoord.xy); seed=uint(at.x)*1973u+uint(at.y)*9277u+pass*26699u; rnd(); rnd();
  vec2 j=vec2(rnd()+rnd(),rnd()+rnd())-.5, p=(gl_FragCoord.xy-.5+j-.5*size)/(.5*size.y);
  vec3 rd=normalize(ahead+lens*(p.x*right+p.y*up)), F=eye+rd*focus/dot(rd,ahead); float r=blur*sqrt(rnd()),w=6.2831853*rnd(); vec3 ro=eye+r*(cos(w)*right+sin(w)*up);
  float seen; vec3 c=follow(ro,normalize(F-ro),seen); if(any(isnan(c))||any(isinf(c))) c=vec3(0); c=min(c,vec3(9));
  vec4 old=texelFetch(before,at,0); color=mix(old,vec4(c*(bare>.5?seen:1.),seen),1./float(pass+1u));
}`;
const SHOW = `precision highp float; uniform sampler2D before; uniform float exposure, bare; uniform vec2 size; out vec4 color;
vec3 curve(vec3 x){ return mix(x, .72+.28*(1.-exp(-(x-.72)/.28)), step(.72,x)); }
float n(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
void main(){ vec4 c=texelFetch(before,ivec2(gl_FragCoord.xy),0); vec3 x=c.rgb/(bare>.5?max(c.a,1e-3):1.)*exposure; float hi=max(x.r,max(x.g,x.b)); vec3 k=curve(vec3(hi)); x=mix(x*(k.x/max(hi,1e-4)),curve(x),.55);
 x=mix(12.92*x,1.055*pow(max(x,0.),vec3(1./2.4))-.055,step(.0031308,x)); color=vec4(x+(n(gl_FragCoord.xy)-.5)/255., bare>.5?c.a:1.); }`;

const lin = (hex) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r, c.g, c.b); };
function pieces(svg, { depth = 10, parcel = 16, bevel = 0.7, segments = 5 }) {
  const out = [];
  new SVGLoader().parse(svg).paths.forEach((path, n) => {
    for (const s of path.toShapes()) {
      const flat = s.getPoints(1).map((p) => new THREE.Vector2(p.x - 32, 32 - p.y)), d = n === 2 ? parcel : depth;
      const g = new THREE.ExtrudeGeometry(new THREE.Shape(flat), { depth: d - 2 * bevel, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: segments, curveSegments: 1 });
      g.translate(0, 0, bevel + 0.02);
      const p = (g.index ? g.toNonIndexed() : g).attributes.position;
      for (let i = 0; i < p.count; i += 3) {
        const [a, b, c] = [0, 1, 2].map((k) => new THREE.Vector3().fromBufferAttribute(p, i + k));
        if (b.clone().sub(a).cross(c.clone().sub(a)).length() > 1e-7) out.push({ a, b, c, part: n + 1, mid: a.clone().add(b).add(c).divideScalar(3), box: new THREE.Box3().setFromPoints([a, b, c]) });
      }
    }
  });
  return out;
}
function tree(all) { // boxes in boxes, in depth-first order; each knows where to go on when it is missed
  const nodes = [], order = [];
  (function split(list) {
    const box = new THREE.Box3(); for (const t of list) box.union(t.box);
    const node = { box, code: -1 }; nodes.push(node);
    if (list.length <= 6) { node.code = order.length * 64 + list.length; order.push(...list); }
    else { const s = box.getSize(new THREE.Vector3()), k = s.x > s.y && s.x > s.z ? "x" : s.y > s.z ? "y" : "z"; list.sort((p, q) => p.mid[k] - q.mid[k]); const h = list.length >> 1; split(list.slice(0, h)); split(list.slice(h)); }
    node.skip = nodes.length;
  })(all);
  return { nodes, order };
}
const table = (rows, w) => { const t = new THREE.DataTexture(new Float32Array(rows.flat()), w, rows.length, THREE.RGBAFormat, THREE.FloatType); t.needsUpdate = true; return t; };

/** Draws one picture of shots.json and gives it back as a PNG. */
window.shoot = async (o) => {
  const svg = await (await fetch("../../../../frontend/public/favicon.svg")).text(), { nodes, order } = tree(pieces(svg, o));
  const three = new THREE.WebGLRenderer({ alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: false }), [w, h] = o.size;
  three.setPixelRatio(1); three.setSize(w, h); document.body.append(three.domElement);
  const gl = three.getContext(), info = gl.getExtension("WEBGL_debug_renderer_info"), rad = Math.PI / 180;
  const target = new THREE.Vector3(...(o.target ?? [0, 0, 6])), from = new THREE.Vector3(Math.sin(o.az * rad) * Math.cos(o.el * rad), -Math.cos(o.az * rad) * Math.cos(o.el * rad), Math.sin(o.el * rad)), eye = target.clone().addScaledVector(from, o.dist);
  const ahead = from.clone().negate(), zup = o.el > 89 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(0, 0, 1);
  const right = ahead.clone().cross(zup).normalize().applyAxisAngle(ahead, (o.roll ?? 0) * rad), up = right.clone().cross(ahead);
  const lights = o.lights.map((l) => { const at = new THREE.Vector3(...l.at), look = new THREE.Vector3(...(l.to ?? [0, 0, 0])).sub(at).normalize(), u = look.clone().cross(Math.abs(look.z) > .98 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(0, 0, 1)).normalize(), v = u.clone().cross(look);
    u.multiplyScalar(l.w / 2); v.multiplyScalar(l.h / 2); if (u.clone().cross(v).dot(look) < 0) v.negate(); return { at, u, v, e: lin(l.color ?? "#ffffff").multiplyScalar(l.power) }; });
  while (lights.length < 4) lights.push({ at: new THREE.Vector3(0, 0, -900), u: new THREE.Vector3(.01, 0, 0), v: new THREE.Vector3(0, .01, 0), e: new THREE.Vector3() });
  const make = () => new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType, format: THREE.RGBAFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false });
  let a = make(), b = make();
  const uniforms = {
    tris: { value: table(order.map((t) => [...t.a, t.part, ...t.b.clone().sub(t.a), 0, ...t.c.clone().sub(t.a), 0]), 3) },
    nodes: { value: table(nodes.map((n) => [...n.box.min.clone().subScalar(1e-3), n.skip, ...n.box.max.clone().addScalar(1e-3), n.code]), 2) },
    before: { value: null }, count: { value: nodes.length }, bounces: { value: o.bounces ?? 6 }, size: { value: new THREE.Vector2(w, h) }, pass: { value: 0 },
    eye: { value: eye }, right: { value: right }, up: { value: up }, ahead: { value: ahead }, lens: { value: Math.tan((o.fov / 2) * rad) }, focus: { value: o.focus ?? o.dist }, blur: { value: o.blur ?? 0 }, bare: { value: o.bare ? 1 : 0 }, floorRough: { value: o.floorRough ?? 0.35 },
    glow: { value: o.glow ?? 0 }, cFrame: { value: lin(o.frame.color) }, cParcel: { value: lin(o.parcelLook.color) }, cFloor: { value: lin(o.floor ?? "#00331f") }, sky: { value: lin(o.sky ?? "#0b1a12").multiplyScalar(o.skyPower ?? 1) },
    pFrame: { value: new THREE.Vector4(...o.frame.look) }, pParcel: { value: new THREE.Vector4(...o.parcelLook.look) },
    lc: { value: lights.map((l) => l.at) }, lu: { value: lights.map((l) => l.u) }, lv: { value: lights.map((l) => l.v) }, le: { value: lights.map((l) => l.e) }, exposure: { value: o.exposure ?? 1 },
  };
  const pass = (fragmentShader) => new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, uniforms, vertexShader: "in vec3 position; void main(){ gl_Position=vec4(position.xy,0.,1.); }", fragmentShader, depthTest: false, depthWrite: false, blending: THREE.NoBlending }));
  const draw = pass(FRAME), show = pass(SHOW), cam = new THREE.Camera(), start = performance.now(), px = new Float32Array(4);
  let n = 0;
  for (; n < o.spp && performance.now() - start < (o.seconds ?? 60) * 1000; n++) {
    uniforms.pass.value = n; uniforms.before.value = a.texture; three.setRenderTarget(b); three.render(draw, cam); [a, b] = [b, a];
    if (n % 2 === 1) { three.readRenderTargetPixels(a, 0, 0, 1, 1, px); await new Promise((r) => setTimeout(r, 0)); }
  }
  uniforms.before.value = a.texture; three.setRenderTarget(null); three.render(show, cam);
  const png = three.domElement.toDataURL("image/png"); a.dispose(); b.dispose(); three.dispose(); three.domElement.remove();
  return { png, spp: n, seconds: (performance.now() - start) / 1000, tris: order.length, gpu: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "?" };
};
window.ready = true;
