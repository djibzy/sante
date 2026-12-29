/* Moteur : maillage + lumière précalculée (plis et ombres) ; le marquage est posé dans le repère du patron, donc il suit le tissu. */
(() => {
const T = THREE, MAX = 8, lin = h => { const c = new T.Color(h); return new T.Vector3(c.r, c.g, c.b); };
/* l'envers du tissu est reculé de 8 cm en profondeur : il ne perce jamais l'endroit au bord des silhouettes */
const VS = `uniform float trame;in vec2 lm;in vec2 art;in vec2 k;centroid out vec2 vL;centroid out vec2 vA;centroid out vec2 vK;centroid out vec3 vN;centroid out vec3 vP;void main(){vL=lm;vA=art;vK=k;vN=normal;vP=position;vec4 q=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*q;if(k.y>3.5&&k.y<4.5&&trame>.5&&trame<2.5){q.xyz*=1.+.08/length(q.xyz);q=projectionMatrix*q;gl_Position.z=q.z/q.w*gl_Position.w;}}`;
const bloc = i => `if(${i}<nb){vec4 r=R[${i}],e=X[${i}];vec2 d=vA-r.xy;if(tour>0.)d.x=mod(d.x+tour*.5,tour)-tour*.5;d=vec2(e.x*d.x+e.y*d.y,-e.y*d.x+e.x*d.y);vec2 u=d/r.zw+.5,gx=ax/r.zw,gy=ay/r.zw;gx=vec2(e.x*gx.x*1.+e.y*ax.y/r.z,(-e.y*ax.x+e.x*ax.y)/r.w);gy=vec2((e.x*ay.x+e.y*ay.y)/r.z,(-e.y*ay.x+e.x*ay.y)/r.w);
 if(abs(vK.x-e.z)<.5&&u.x>-.05&&u.x<1.05&&u.y>-.05&&u.y<1.05){vec4 t=textureGrad(D${i},u,gx,gy);float a=t.a;vec3 c=a>.001?pow(min(t.rgb/a,vec3(1)),vec3(2.2)):vec3(0);
 if(e.w>.5&&e.w<1.5){vec2 o=vec2(.00055)/r.zw;float gX=textureGrad(D${i},u+vec2(o.x,0),gx,gy).a-textureGrad(D${i},u-vec2(o.x,0),gx,gy).a,gY=textureGrad(D${i},u+vec2(0,o.y),gx,gy).a-textureGrad(D${i},u-vec2(0,o.y),gx,gy).a;float rel=dot(vec2(-gX,-gY),vec2(-.6,.8));float om=textureGrad(D${i},u+vec2(-.0007,.0009)/r.zw,gx,gy).a;
  float w=.00042,q=dot(d,vec2(.94,.34))/w,f=clamp(1.-fwidth(q)*.9,0.,1.);float fil=sin(q*6.2832)*f;float q2=dot(d,vec2(-.34,.94))/.0034+floor(q)*.37;float pt=(1.-smoothstep(.0,.12,abs(fract(q2)-.5)))*f;
  col*=1.-.34*om*(1.-a);col=mix(col,c*(.95+.15*fil-.16*pt)*(1.+.42*rel)+.13*max(rel,0.)+.045*max(fil,0.)*(1.-pt),a);br=mix(br,0.,a);}
 else if(e.w>1.5){float gY=textureGrad(D${i},u+vec2(0,.0004/r.w),gx,gy).a-a;col=mix(col,col*.35+vec3(.30),a*.85);col*=1.+.5*gY;br*=1.-.6*a;}
 else col=mix(col,c*mix(1.,tis,.75),a);}}`;
const FS = `precision highp float;centroid in vec2 vL;centroid in vec2 vA;centroid in vec2 vK;centroid in vec3 vN;centroid in vec3 vP;out vec4 o;uniform sampler2D lum,S1,S2;${[...Array(MAX).keys()].map(i => `uniform sampler2D D${i};`).join('')}uniform vec4 R[${MAX}],X[${MAX}],B1,B2;uniform int nb;uniform vec3 C[7];uniform float G[7],Me[7],tour,trame,choix;uniform vec3 oeil;
float bo(float x,float a,float b,float s){return smoothstep(a-s,a+s,x)-smoothstep(b-s,b+s,x);}
float env(vec3 r){float az=atan(r.x,-r.y),el=asin(clamp(r.z,-1.,1.));float v=mix(.30,.85,smoothstep(-.4,1.3,el));if(az<-1.8)az+=6.2832;if(az>1.8){az-=3.1416;}v+=2.1*bo(az,-1.05,-.42,.035)*bo(el,-.12,.85,.05)*(1.-.0*el);v+=.55*bo(az,.82,1.12,.05)*bo(el,-.35,.95,.1);v+=1.1*smoothstep(1.05,1.35,el);return v*smoothstep(-1.2,-.1,el);}
void main(){int m=int(vK.y+.5);vec2 ax=dFdx(vA),ay=dFdy(vA);vec3 col=C[m];float br=G[m];float tis=1.;vec2 q=vK.x>.5?vA:vL*1.1;
 if(trame>.5&&(m==0||m==1||m==4)){float f;if(trame<1.5){float w=dot(q,vec2(.8,.6))/.0011;f=clamp(1.-fwidth(w)*1.1,0.,1.);tis=1.+.07*sin(w*6.2832)*f;}else if(trame<2.5){vec2 w=q/vec2(.0013,.0011);f=clamp(1.-max(fwidth(w.x),fwidth(w.y))*1.1,0.,1.);tis=1.+.075*sin(w.x*6.2832)*(.6+.4*sin(w.y*6.2832+3.*abs(sin(w.x*3.1416))))*f;}else{vec2 w=q/.0016;f=clamp(1.-max(fwidth(w.x),fwidth(w.y))*1.1,0.,1.);tis=1.+.12*sin(w.x*3.1416)*sin(w.y*3.1416)*f;}col*=tis;}
 if(trame>.5&&vK.x>.5){bool dv=vK.x<1.5;vec4 b=dv?B1:B2;vec2 u=(vA-b.xy)/b.zw;vec2 gx=ax/b.zw,gy=ay/b.zw;float s=(dv?textureGrad(S1,u,gx,gy):textureGrad(S2,u,gx,gy)).r;s=2.*s;col=s>1.?col+(s-1.)*(.25+.2*col):col*s;}
 vec3 avant=col;${[...Array(MAX).keys()].map(bloc).join('')}
 float E=pow(texture(lum,vL).r,2.2)*1.12;E=mix(E,pow(E,1.35),.8);vec3 n=normalize(vN),v=normalize(oeil-vP);float nv=clamp(dot(n,v),0.,1.);float F=br*(.06+.95*pow(1.-nv,5.));vec3 r=reflect(-v,n);
 vec3 c=col*E*(m==4?.92:1.)*.97;if(Me[m]>.5)c=col*env(r)*mix(.6,1.,E);else if(br>0.)c=c*(1.-F)+env(r)*F*mix(.55,1.,E);
 if(trame>.5)c+=col*.10*pow(1.-nv,3.)*E;c=mix(c,1.-exp(-c*1.0-.0)*1.0,0.);c=min(c,vec3(1.));o=vec4(mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c)),1.);}`;
/* Photo : même marquage, mais la lumière, les plis et la trame viennent de la photo elle-même. */
const FP = `precision highp float;centroid in vec2 vL;centroid in vec2 vA;centroid in vec2 vK;centroid in vec3 vN;centroid in vec3 vP;out vec4 o;uniform sampler2D lum,zon,bor;${[...Array(MAX).keys()].map(i => `uniform sampler2D D${i};`).join('')}uniform vec4 R[${MAX}],X[${MAX}];uniform int nb;uniform vec3 C[7],W;uniform float tour,ech;
vec3 li(vec3 c){return mix(c/12.92,pow((c+.055)/1.055,vec3(2.4)),step(.04045,c));}
float gr(vec2 u){return dot(textureLod(lum,u,4.).rgb,vec3(.33));}
void main(){vec2 q=clamp(vL,vec2(.004),vec2(.996));vec2 hors=abs(vL-q);float ho=1.-smoothstep(0.,.17,min(vL.x,1.-vL.x));ho=max(ho,1.-smoothstep(0.,.012,1.-vL.y));vec3 P=li(texture(lum,q).rgb);if(ho>0.)P=mix(P,li(texture(bor,clamp(vL,vec2(.25,.01),vec2(.75,.99))).rgb)*(1.+(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)-.5)*.02),ho);
 vec3 z=max(hors.x,hors.y)>0.?vec3(0):texture(zon,q).rgb;float g=vK.x<.5?0.:vK.x>2.5?z.b:z.g;if(vK.x>.5&&g<.02)discard;
 vec3 S=P/W;float ls=dot(S,vec3(.2126,.7152,.0722)),clair=dot(C[0],vec3(.2126,.7152,.0722)),sombre=z.r*(1.-clair);S=mix(S,vec3(pow(ls,1.35)),sombre);
 vec3 col=mix(vec3(1),C[0],z.r),nu=col;float br=0.,tis=1.;
 if(vK.x>.5&&nb>0){vec2 e=vec2(.0035,.0026);vec2 A=vA*ech+.010*vec2(gr(q+vec2(e.x,0))-gr(q-vec2(e.x,0)),gr(q+vec2(0,e.y))-gr(q-vec2(0,e.y)));vec2 ax=dFdx(vA)*ech,ay=dFdy(vA)*ech;${[...Array(MAX).keys()].map(i => bloc(i).replaceAll('vA', 'A')).join('')}col=mix(nu,col,g);}
 vec3 c=min(col*S,vec3(1));o=vec4(mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c)),1.);}`;
const dec = (s, A) => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new A(u.buffer); };
class Atelier {
  constructor(cv) {
    this.cv = cv; this.r = new T.WebGLRenderer({ canvas: cv, antialias: true, preserveDrawingBuffer: false }); this.r.outputColorSpace = T.LinearSRGBColorSpace; this.r.autoClear = true;
    this.sc = new T.Scene(); this.cam = new T.PerspectiveCamera(24, 1, .01, 50); this.cam.up.set(0, 0, 1); this.cache = {}; this.o = { az: -.5, el: .1, d: 3, c: new T.Vector3() }; this.fondCoul = '#e9e7e3';
    const v = new T.DataTexture(new Uint8Array(4), 1, 1); v.needsUpdate = true; this.vide = v;
    this.u = { lum: { value: v }, S1: { value: v }, S2: { value: v }, B1: { value: new T.Vector4(0, 0, 1, 1) }, B2: { value: new T.Vector4(0, 0, 1, 1) }, nb: { value: 0 }, R: { value: [...Array(MAX)].map(() => new T.Vector4(0, 0, 1, 1)) }, X: { value: [...Array(MAX)].map(() => new T.Vector4()) }, C: { value: [...Array(7)].map(() => new T.Vector3(1, 1, 1)) }, G: { value: Array(7).fill(0) }, Me: { value: [0, 0, 0, 0, 0, 1, 0] }, tour: { value: 0 }, trame: { value: 0 }, choix: { value: 0 }, oeil: { value: new T.Vector3() } };
    for (let i = 0; i < MAX; i++) this.u['D' + i] = { value: v };
    this.mat = new T.ShaderMaterial({ glslVersion: T.GLSL3, uniforms: this.u, vertexShader: VS, fragmentShader: FS });
    this.up = { zon: { value: v }, bor: { value: v }, W: { value: new T.Vector3(1, 1, 1) }, ech: { value: 1 } };
    this.matP = new T.ShaderMaterial({ glslVersion: T.GLSL3, uniforms: { ...this.u, ...this.up }, vertexShader: VS, fragmentShader: FP });
    this.fond = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { c: { value: new T.Vector3(1, 1, 1) } }, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,.999,1.);}', fragmentShader: 'varying vec2 v;uniform vec3 c;void main(){float d=distance(v,vec2(.42,.62));vec3 k=c*mix(1.06,.86,smoothstep(.1,.95,d));gl_FragColor=vec4(pow(min(k,vec3(1.)),vec3(1./2.2)),1.);}' })); this.fond.frustumCulled = false; this.fond.renderOrder = -2; this.sc.add(this.fond);
    this.sol = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { t: { value: v } }, vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec2 v;uniform sampler2D t;void main(){float s=pow(texture2D(t,v).r,2.2);gl_FragColor=vec4(.02,.02,.03,(1.-s)*.62);}' })); this.sol.renderOrder = -1; this.sc.add(this.sol);
    this.maxT = Math.min(4096, this.r.capabilities.maxTextureSize); this.ani = this.r.capabilities.getMaxAnisotropy(); this.ray = new T.Raycaster();
  }
  tex(src, flip = true, pre = false) { const t = src.tagName === 'CANVAS' ? new T.CanvasTexture(src) : new T.Texture(src); t.flipY = flip; t.premultiplyAlpha = pre; t.anisotropy = this.ani; t.minFilter = T.LinearMipmapLinearFilter; t.needsUpdate = true; return t; }
  img(u) { return new Promise((r, j) => { const i = new Image(); i.onload = () => r(i); i.onerror = () => j(new Error(u)); i.src = u; }); }
  async charge(p) {
    if (!this.cache[p.id]) this.cache[p.id] = (async () => {
      const [d, lu, so] = await Promise.all([fetch(`modeles/${p.id}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }), this.img(`modeles/${p.id}.jpg`), this.img(`modeles/${p.id}_sol.jpg`)]);
      const q = dec(d.pos, Uint16Array), pos = new Float32Array(q.length); for (let i = 0; i < q.length; i++) pos[i] = d.min[i % 3] + q[i] / 65535 * (d.max[i % 3] - d.min[i % 3]);
      const g = new T.BufferGeometry(), a16 = dec(d.art, Int16Array), art = Float32Array.from(a16, x => x / 20000), k = dec(d.k, Uint8Array), idx = dec(d.idx, Uint32Array);
      g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setAttribute('normal', new T.BufferAttribute(dec(d.nor, Int16Array), 3, true)); g.setAttribute('lm', new T.BufferAttribute(dec(d.lm, Uint16Array), 2, true)); g.setAttribute('art', new T.BufferAttribute(art, 2)); g.setAttribute('k', new T.BufferAttribute(Float32Array.from(k), 2)); g.setIndex(new T.BufferAttribute(idx, 1)); g.computeBoundingBox();
      const o = { g, lum: this.tex(lu), sol: this.tex(so), s: d.sol, min: d.min, max: d.max, art, k, pos, S: {} };
      if (p.coud) for (const pan of [1, 2]) {
        let x0 = 9, y0 = 9, x1 = -9, y1 = -9; for (let i = 0; i < k.length; i += 2) if (k[i] === pan) { x0 = Math.min(x0, art[i]); x1 = Math.max(x1, art[i]); y0 = Math.min(y0, art[i + 1]); y1 = Math.max(y1, art[i + 1]); }
        const w = x1 - x0, h = y1 - y0, W = Math.min(innerWidth < 700 ? 2048 : 3400, this.maxT), c = document.createElement('canvas'); c.width = W; c.height = Math.round(W * h / w); const e = W / w, x = c.getContext('2d'); x.fillStyle = '#808080'; x.fillRect(0, 0, W, c.height); x.setTransform(e, 0, 0, -e, -x0 * e, y1 * e); x.lineJoin = 'round'; p.coud(x, pan); o.S[pan] = [this.tex(c), new T.Vector4(x0, y0, w, h)];
      }
      return o;
    })().catch(e => { delete this.cache[p.id]; throw e; });
    return this.cache[p.id];
  }
  /* une photo : un grand plan (le fond se prolonge) et une grille par zone de marquage, chaque point connaît sa place en mètres sur la blouse */
  async photo(id) {
    this.rep ||= fetch('photos/reperes.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).catch(e => { this.rep = null; throw e; });
    const c = this.ph ||= new Map(); if (!c.has(id)) c.set(id, (async () => {
      const [t, a, b] = await Promise.all([/^\d/.test(id) ? fetch(`photos/${id}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }) : this.rep.then(t => t[id]), this.img(`photos/${id}.jpg`), this.img(`photos/${id}_zones.png`)]), d = t, H = d.h / d.w, pos = [], uv = [], art = [], k = [], nor = [], idx = [];
      const pt = (x, y, f, A, B, p) => { pos.push(x - .5, -f, H / 2 - y); uv.push(x, 1 - y / H); art.push(A, B); k.push(p, 0); nor.push(0, -1, 0); };
      const n0 = [-3, 0, 1, 4], m0 = [-2, 0, H, H + 2]; for (const y of m0) for (const x of n0) pt(x, y, 0, 0, 0, 0); for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) { const q = j * 4 + i; idx.push(q, q + 4, q + 1, q + 1, q + 4, q + 5); }
      d.g.forEach((g, n) => { const o = pos.length / 3; for (let j = 0; j < g.ny; j++) for (let i = 0; i < g.nx; i++) { const q = (j * g.nx + i) * 2; pt((g.x0 + i * g.pas) / 1000, (g.y0 + j * g.pas) / 1000, .001 * (n + 1), g.art[q], g.art[q + 1], g.p); } for (let j = 0; j < g.ny - 1; j++) for (let i = 0; i < g.nx - 1; i++) { const q = o + j * g.nx + i; idx.push(q, q + g.nx, q + 1, q + 1, q + g.nx, q + g.nx + 1); } });
      const g = new T.BufferGeometry(), F = x => new Float32Array(x), at = { position: [F(pos), 3], normal: [F(nor), 3], lm: [F(uv), 2], art: [F(art), 2], k: [F(k), 2] }; for (const n in at) g.setAttribute(n, new T.BufferAttribute(...at[n])); g.setIndex(idx);
      let s = a; const M = innerWidth < 700 ? 2048 : this.maxT; if (a.naturalWidth > M || a.naturalHeight > this.maxT) { const e = Math.min(M / a.naturalWidth, this.maxT / a.naturalHeight); s = document.createElement('canvas'); s.width = a.naturalWidth * e; s.height = a.naturalHeight * e; const x = s.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(a, 0, 0, s.width, s.height); }
      const cv = document.createElement('canvas'); cv.width = 60; cv.height = Math.round(60 * H); const x = cv.getContext('2d', { willReadFrequently: true }); x.drawImage(b, 0, 0, 60, cv.height); const zp = x.getImageData(0, 0, 60, cv.height).data;
      return { id, g, H, d, lum: this.tex(s), bor: this.bords(a), zon: this.tex(b), art: at.art[0], k: at.k[0], pos: at.position[0], zp, zh: cv.height, min: [-.5, 0, -H / 2], max: [.5, 0, H / 2], s: [0, 0, -9, 1] };
    })().catch(e => { c.delete(id); throw e; }));
    return c.get(id);
  }
  /* fond du studio, adouci depuis les deux bords de la photo, pour le prolonger hors cadre */
  bords(im) { const n = 48, c = document.createElement('canvas'); c.width = 2; c.height = n; const x = c.getContext('2d'), W = im.naturalWidth, H = im.naturalHeight, t = document.createElement('canvas'); t.width = 2; t.height = n; const y = t.getContext('2d', { willReadFrequently: true }); y.imageSmoothingQuality = 'high'; for (const i of [0, 1]) y.drawImage(im, i ? W * .96 : 0, 0, W * .04, H, i, 0, 1, n); const a = y.getImageData(0, 0, 2, n), b = x.createImageData(2, n); for (let i = 0; i < 2; i++) for (let k = 0; k < 3; k++) { /* parabole par moindres carrés : dégradé sans bandes */ let m0 = 0, m1 = 0, m2 = 0, sq = 0, s4 = 0, s0 = 0, my = 0; const Y = []; for (let j = 0; j < n; j++) { const u = j / (n - 1) * 2 - 1, v = a.data[(j * 2 + i) * 4 + k]; Y.push([u, v]); s0++; sq += u * u; s4 += u ** 4; m0 += v; m1 += u * v; m2 += u * u * v; } const c2 = (m2 - sq / s0 * m0) / (s4 - sq * sq / s0), c0 = (m0 - c2 * sq) / s0, c1 = m1 / sq; Y.forEach(([u], j) => { b.data[(j * 2 + i) * 4 + k] = c0 + c1 * u + c2 * u * u; b.data[(j * 2 + i) * 4 + 3] = 255; }); } x.putImageData(b, 0, 0); const r = this.tex(c); r.generateMipmaps = false; r.minFilter = T.LinearFilter; return r; }
  async montre(p, id) {
    const o = await this.photo(id); if (this.mesh) this.sc.remove(this.mesh); this.p = p; this.m = o; this.mesh = new T.Mesh(o.g, this.matP); this.sc.add(this.mesh); this.u.lum.value = o.lum; this.up.zon.value = o.zon; this.up.bor.value = o.bor; this.up.W.value.set(...o.d.blanc); this.u.tour.value = 0;
    for (const [n, q] of [...this.ph]) if (n !== id && this.ph.size > 2) { this.ph.delete(n); q.then(o => { o.lum.dispose(); o.zon.dispose(); o.g.dispose(); }, () => {}); }
  }
  /* zone de la photo sous un point (0 = pas de blouse) */
  zone(x, y, p) { const m = this.m, i = (Math.min(m.zh - 1, Math.max(0, Math.floor((m.H / 2 - y) / m.H * m.zh))) * 60 + Math.min(59, Math.max(0, Math.floor((x + .5) * 60)))) * 4; return p === 3 ? m.zp[i + 2] : m.zp[i + 1]; }
  /* du repère de la blouse vers la photo, puis vers l'écran */
  versPhoto(p, X, Y) { const g = this.m.d.g.find(g => g.p === p); if (!g) return null; let b = 0, bd = 1e9; for (let i = 0; i < g.art.length; i += 2) { const e = (g.art[i] - X) ** 2 + (g.art[i + 1] - Y) ** 2; if (e < bd) { bd = e; b = i / 2; } } let i = Math.min(g.nx - 2, b % g.nx), j = Math.min(g.ny - 2, b / g.nx | 0); if (i && g.art[b * 2] > X && i === b % g.nx) i--; if (j && g.art[b * 2 + 1] < Y && j === (b / g.nx | 0)) j--; const q = (j * g.nx + i) * 2, A = g.art, ax = A[q + 2] - A[q], ay = A[q + 3] - A[q + 1], bx = A[q + 2 * g.nx] - A[q], by = A[q + 2 * g.nx + 1] - A[q + 1], D = ax * by - ay * bx, dx = X - A[q], dy = Y - A[q + 1]; return [(g.x0 + (i + (dx * by - dy * bx) / D) * g.pas) / 1000 - .5, this.m.H / 2 - (g.y0 + (j + (ax * dy - ay * dx) / D) * g.pas) / 1000]; }
  ecran(p, X, Y, W, H) { const q = this.versPhoto(p, X, Y); if (!q) return null; const v = new T.Vector3(q[0], 0, q[1]).project(this.cam); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; }
  async produit(p) {
    const o = await this.charge(p); this.p = p; this.m = o; if (this.mesh) this.sc.remove(this.mesh);
    this.mesh = new T.Mesh(o.g, this.mat); this.sc.add(this.mesh); const u = this.u; u.lum.value = o.lum; u.tour.value = p.tour || 0; u.trame.value = { serge: 1, maille: 2, toile: 3 }[p.tissu] || 0;
    for (const n of [1, 2]) if (o.S[n]) { u['S' + n].value = o.S[n][0]; u['B' + n].value.copy(o.S[n][1]); }
    const b = p.brillant || 0; u.G.value = p.tissu ? [0, 0, .5, .3, 0, 1, 0] : [b, p.id === 'plaque' || p.id === 'carnet' ? .25 : b, .9, .8, b * .6, 1, .05];
    this.sol.material.uniforms.t.value = o.sol; this.sol.scale.set(o.s[3], o.s[3], 1); this.sol.position.set(o.s[0], o.s[1], o.s[2]); this.sol.material.side = T.DoubleSide;
  }
  couleurs(c) { c.forEach((h, i) => h && this.u.C.value[i].copy(lin(h))); this.u.C.value[4].copy(this.u.C.value[0]); this.u.C.value[3].set(.012, .012, .014); this.u.C.value[5].set(.80, .81, .83); this.u.C.value[6].copy(lin('#ead9bd')); }
  setFond(h) { this.fondCoul = h; this.fond.material.uniforms.c.value.copy(lin(h)); }
  decals(L) { const u = this.u; L = L.slice(0, MAX); u.nb.value = L.length; L.forEach((d, i) => { u['D' + i].value = d.tex; u.R.value[i].set(d.x, d.y, d.w, d.h); const a = d.rot * Math.PI / 180; u.X.value[i].set(Math.cos(a), Math.sin(a), d.p, { impression: 0, broderie: 1, gravure: 2 }[d.fin]); }); for (let i = L.length; i < MAX; i++) u['D' + i].value = this.vide; }
  cadre(W, H) { const [a, b] = [this.m.min, this.m.max], w = Math.hypot(b[0] - a[0], (b[1] - a[1]) * .8), h = Math.hypot(b[2] - a[2], (b[1] - a[1]) * .55), t = Math.tan(this.cam.fov * Math.PI / 360); return { c: new T.Vector3((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2), d: Math.max(h / 2 / t, w / 2 / t / (W / H)) * 1.22 + (b[1] - a[1]) / 2 }; }
  pose(W, H) { if (this.m.H) this.borne(W, H); const o = this.o, e = Math.min(1.553, o.el); this.cam.aspect = W / H; this.cam.position.set(o.c.x + Math.sin(o.az) * Math.cos(e) * o.d, o.c.y - Math.cos(o.az) * Math.cos(e) * o.d, o.c.z + Math.sin(e) * o.d); this.cam.near = o.d * .05; this.cam.far = o.d * 8; this.cam.lookAt(o.c); this.cam.updateProjectionMatrix(); this.cam.updateMatrixWorld(); this.u.oeil.value.copy(this.cam.position); this.sol.visible = !this.m.H && this.cam.position.z > this.m.s[2]; }
  /* photo entière : elle remplit la hauteur sous les boutons, et le bas de la photo n'est jamais dépassé */
  cadreP(W, H, haut = 0) { const t = Math.tan(this.cam.fov * Math.PI / 360), h = this.m.H * H / Math.max(1, H - haut), l = 1 * H / W * .62, v = Math.max(h, l); return { c: new T.Vector3(0, 0, -this.m.H / 2 + v / 2), d: v / 2 / t }; }
  borne(W, H) { const o = this.o, t = Math.tan(this.cam.fov * Math.PI / 360), M = this.haut || 0, mx = this.cadreP(W, H, M).d; o.az = 0; o.el = 0; o.d = Math.min(mx, Math.max(.12, o.d)); const h = o.d * t, w = h * W / H; o.c.y = 0; o.c.z = Math.max(-this.m.H / 2 + h, Math.min(Math.max(-this.m.H / 2 + h, this.m.H / 2 + M / H * h * 2 - h), o.c.z)); const l = Math.max(0, .5 - w); o.c.x = Math.max(-l, Math.min(l, o.c.x)); }
  dessine() { if (!this.m) return; const W = this.cv.clientWidth, H = this.cv.clientHeight; if (!W || !H) return; const pr = Math.min(devicePixelRatio || 1, 2); if (this.r.getPixelRatio() !== pr) this.r.setPixelRatio(pr); const s = this.r.getSize(new T.Vector2()); if (s.x !== W || s.y !== H) this.r.setSize(W, H, false); this.pose(W, H); this.r.render(this.sc, this.cam); this.apres?.(W, H); }
  image(W, H, q = 'image/png', sur = null) { const pr = this.r.getPixelRatio(), s = this.r.getSize(new T.Vector2()), d = this.o.d, A = this.cv.clientWidth / this.cv.clientHeight || 1; this.o.d = d * (W / H < A ? Math.min(1.35, Math.max(1, .95 * A / (W / H) * .62)) : 1); this.r.setPixelRatio(1); this.r.setSize(W, H, false); this.pose(W, H); this.r.render(this.sc, this.cam); const c = document.createElement('canvas'); c.width = W; c.height = H; c.getContext('2d').drawImage(this.cv, 0, 0); sur?.(c.getContext('2d'), W, H); this.o.d = d; this.r.setPixelRatio(pr); this.r.setSize(s.x, s.y, false); this.dessine(); return c; }
  vise(x, y) { const R = this.cv.getBoundingClientRect(); this.ray.setFromCamera(new T.Vector2((x - R.left) / R.width * 2 - 1, 1 - (y - R.top) / R.height * 2), this.cam); const T_ = this.ray.intersectObject(this.mesh), h = this.m.H ? T_.find(h => { const p = this.m.k[h.face.a * 2]; return p && this.zone(h.point.x, h.point.z, p) > 100; }) : T_[0]; if (!h) return null; const { a, b, c } = h.face, P = this.m.pos, V = i => new T.Vector3(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]), w = T.Triangle.getBarycoord(h.point, V(a), V(b), V(c), new T.Vector3()), A = this.m.art, f = j => A[a * 2 + j] * w.x + A[b * 2 + j] * w.y + A[c * 2 + j] * w.z; return { p: this.m.k[a * 2], x: f(0), y: f(1) }; }
  /* point 3D du tissu sous un marquage : sert au gros plan */
  point(d) { if (this.m.H) { const q = this.versPhoto(d.p, d.x, d.y); return q && { c: new T.Vector3(q[0], 0, q[1]), n: new T.Vector3(0, -1, 0) }; } const { art, k, pos } = this.m, t = this.p.tour; let bi = -1, bd = 1e9; for (let i = 0; i < k.length / 2; i++) if (k[i * 2] === d.p) { let dx = Math.abs(art[i * 2] - d.x); if (t) dx = Math.min(dx, Math.abs(t - dx)); const e = dx * dx + (art[i * 2 + 1] - d.y) ** 2; if (e < bd) { bd = e; bi = i; } } if (bi < 0) return null; const n = this.m.g.attributes.normal; return { c: new T.Vector3(pos[bi * 3], pos[bi * 3 + 1], pos[bi * 3 + 2]), n: new T.Vector3(n.getX(bi), n.getY(bi), n.getZ(bi)) }; }
}
window.Atelier = Atelier;
})();
