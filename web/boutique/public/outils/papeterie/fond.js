/* Suppression du fond d'un logo, dans le navigateur, sans envoyer l'image à un service.
   1. Le fond est modélisé d'après les bords de l'image : une couleur qui peut varier doucement,
      donc aussi un papier photographié avec une ombre.
   2. Tout ce qui lui ressemble est retiré depuis les bords, puis dans les creux des lettres.
   3. Au bord du dessin, chaque point est séparé en « part de logo » et « part de fond » :
      pas de liseré blanc ni de crénelage. */
(() => {
/* Résolution d'un petit système linéaire (moindres carrés de la surface de fond). */
function resoudre(A, b) { const n = b.length; for (let i = 0; i < n; i++) { let p = i; for (let j = i + 1; j < n; j++) if (Math.abs(A[j][i]) > Math.abs(A[p][i])) p = j;[A[i], A[p]] = [A[p], A[i]];[b[i], b[p]] = [b[p], b[i]]; if (Math.abs(A[i][i]) < 1e-9) return null; for (let j = i + 1; j < n; j++) { const k = A[j][i] / A[i][i]; for (let m = i; m < n; m++) A[j][m] -= k * A[i][m]; b[j] -= k * b[i]; } } for (let i = n - 1; i >= 0; i--) { for (let m = i + 1; m < n; m++) b[i] -= A[i][m] * b[m]; b[i] /= A[i][i]; } return b; }
const base = (x, y) => [1, x, y, x * x, x * y, y * y];
function surface(pts) { // pts : [x, y, r, v, b] avec x et y entre -1 et 1
  const A = Array.from({ length: 6 }, () => new Float64Array(6)), B = [0, 1, 2].map(() => new Float64Array(6));
  for (const p of pts) { const f = base(p[0], p[1]); for (let i = 0; i < 6; i++) { for (let j = 0; j < 6; j++) A[i][j] += f[i] * f[j]; for (let c = 0; c < 3; c++) B[c][i] += f[i] * p[2 + c]; } }
  for (let i = 1; i < 6; i++) A[i][i] += pts.length * 1e-3; const s = B.map(b => resoudre(A.map(l => [...l]), [...b])); return s.every(Boolean) ? s : null;
}
const val = (s, x, y) => s.map(c => c[0] + c[1] * x + c[2] * y + c[3] * x * x + c[4] * x * y + c[5] * y * y);
const mediane = t => t.sort((a, b) => a - b)[t.length >> 1] ?? 0;

/* Modèle du fond : { s, bruit, part } ; part = portion des bords qui suit le modèle. */
function modeler(px, w, h) {
  const bord = [], pas = Math.max(1, Math.round((w + h) / 900)), e = Math.max(1, Math.round(Math.min(w, h) * .006)), pt = (x, y) => { const i = (y * w + x) * 4; return [2 * x / w - 1, 2 * y / h - 1, px[i], px[i + 1], px[i + 2]]; };
  for (let k = 0; k < 3; k++) { const m = k * e; for (let x = m; x < w - m; x += pas) bord.push(pt(x, m), pt(x, h - 1 - m)); for (let y = m; y < h - m; y += pas) bord.push(pt(m, y), pt(w - 1 - m, y)); }
  const md = [2, 3, 4].map(c => mediane(bord.map(p => p[c]))), loin = (p, q) => Math.hypot(p[2] - q[0], p[3] - q[1], p[4] - q[2]);
  let pris = bord.filter(p => loin(p, md) < 60), s = null; if (pris.length < bord.length * .5) return { part: pris.length / bord.length };
  for (let k = 0; k < 5; k++) { s = surface(pris) || s; if (!s) return { part: 0 }; const r = bord.map(p => loin(p, val(s, p[0], p[1]))), lim = Math.max(9, 3.5 * mediane([...r])); pris = bord.filter((p, i) => r[i] < lim); if (pris.length < 40) return { part: 0 }; }
  /* L'intérieur corrige la surface : une ombre au milieu de la feuille ne se voit pas sur les bords. */
  const g = Math.max(2, Math.round(Math.sqrt(w * h / 9000))); let bruit = 4;
  for (let k = 0; k < 4; k++) { const r = pris.map(p => loin(p, val(s, p[0], p[1]))); bruit = Math.max(1.5, mediane([...r]) * 1.48); const lim = Math.min(26, Math.max(10, bruit * 4)), tous = [...pris.filter((p, i) => r[i] < lim).slice(0, 4000)]; for (let y = g; y < h; y += g) for (let x = g; x < w; x += g) { const p = pt(x, y); if (loin(p, val(s, p[0], p[1])) < lim) tous.push(p); } s = surface(tous) || s; }
  const r = bord.map(p => loin(p, val(s, p[0], p[1]))), part = r.filter(d => d < Math.max(14, bruit * 4.5)).length / r.length;
  return { s, bruit, part, couleur: val(s, 0, 0) };
}
/* Une passe : retire de `al` (part de logo, 0 à 1) le fond décrit par fd, depuis les graines. */
function passe(px, al, net, w, h, fd, T, graines, trous) {
  const n = w * h, d = new Float32Array(n), F = new Float32Array(n * 3);
  for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) { const [r, g, b] = fd(2 * x / w - 1, 2 * y / h - 1); F[i * 3] = r; F[i * 3 + 1] = g; F[i * 3 + 2] = b; d[i] = Math.hypot(px[i * 4] - r, px[i * 4 + 1] - g, px[i * 4 + 2] - b); }
  const m = new Uint8Array(n), pile = new Int32Array(n), etendre = g => { let t = 0, q = 0; for (const p of g) if (!m[p] && d[p] < T) { m[p] = 1; pile[q++] = p; } while (t < q) { const p = pile[t++], x = p % w; for (const v of [x ? p - 1 : -1, x < w - 1 ? p + 1 : -1, p - w, p + w]) if (v >= 0 && v < n && !m[v] && d[v] < T) { m[v] = 1; pile[q++] = v; } } return q; };
  etendre(graines);
  if (trous) { const seuil = Math.max(12, n * 2e-5), T0 = T * .8; for (let p = 0; p < n; p++) if (!m[p] && d[p] < T0) { const q = etendre([p]); if (q < seuil) for (let i = 0; i < q; i++) m[pile[i]] = 2; } for (let p = 0; p < n; p++) if (m[p] === 2) m[p] = 0; }
  /* Petites poussières et traces de compression, isolées dans le fond. */
  const vu = new Uint8Array(n), petit = Math.max(6, n * 6e-5); for (let p0 = 0; p0 < n; p0++) if (!m[p0] && !vu[p0]) { let t = 0, q = 0, fort = 0; pile[q++] = p0; vu[p0] = 1; while (t < q) { const p = pile[t++], x = p % w; if (d[p] > fort) fort = d[p]; for (const v of [x ? p - 1 : -1, x < w - 1 ? p + 1 : -1, p - w, p + w]) if (v >= 0 && v < n && !m[v] && !vu[v]) { vu[v] = 1; pile[q++] = v; } } if (q < petit && fort < Math.max(75, T * 3.2) || q < 4) for (let i = 0; i < q; i++) m[pile[i]] = 1; }
  /* Distance au fond, jusqu'à 3 points : la zone où le logo et le fond se mélangent. */
  const pres = new Uint8Array(n); let front = []; for (let p = 0; p < n; p++) if (m[p]) { const x = p % w; for (const v of [x ? p - 1 : -1, x < w - 1 ? p + 1 : -1, p - w, p + w]) if (v >= 0 && v < n && !m[v] && !pres[v]) { pres[v] = 1; front.push(v); } }
  let l = front; for (let k = 2; k < 4; k++) { const s = []; for (const p of l) { const x = p % w; for (const v of [x ? p - 1 : -1, x < w - 1 ? p + 1 : -1, p - w, p + w]) if (v >= 0 && v < n && !m[v] && !pres[v]) { pres[v] = k; s.push(v); } } front = front.concat(s); l = s; }
  for (const p of front) {
    const x = p % w, y = (p - x) / w, a = px[p * 4] - F[p * 3], b = px[p * 4 + 1] - F[p * 3 + 1], c = px[p * 4 + 2] - F[p * 3 + 2], dp = d[p] || 1e-6; let best = -1, bd = dp, plein = false;
    for (let v = Math.max(0, y - 4); v <= Math.min(h - 1, y + 4); v++) for (let u = Math.max(0, x - 4); u <= Math.min(w - 1, x + 4); u++) { const q = v * w + u; if (m[q]) continue; if (!pres[q] && Math.abs(d[q] - dp) < 14) plein = true; if (pres[q] === 1 || d[q] <= bd) continue; const A = px[q * 4] - F[q * 3], B = px[q * 4 + 1] - F[q * 3 + 1], C = px[q * 4 + 2] - F[q * 3 + 2]; if ((A * a + B * b + C * c) / (d[q] * dp) > .93) { best = q; bd = d[q]; } }
    let k = 1; if (best >= 0 && dp < bd * .93) k = dp / bd; else if (!plein && dp < Math.max(52, T * 2.6)) k = 0; /* halo de compression, ni logo ni fond */
    if (k < 1) k = Math.max(0, (k - .14) / .86);
    if (k < al[p]) { al[p] = k; for (let i = 0; i < 3; i++) net[p * 4 + i] = best >= 0 ? px[best * 4 + i] : k > .05 ? Math.max(0, Math.min(255, F[p * 3 + i] + (px[p * 4 + i] - F[p * 3 + i]) / k)) : 0; }
  }
  for (let p = 0; p < n; p++) if (m[p]) al[p] = 0;
  /* Derniers grains pâles collés au bord, dus à la compression : retirés s'ils sont tout petits. */
  const lim = Math.max(52, T * 2.6), v2 = new Uint8Array(n), pale = p => al[p] > .3 && d[p] < lim; for (let p0 = 0; p0 < n; p0++) if (!v2[p0] && pale(p0)) { let t = 0, q = 0, bord = false; pile[q++] = p0; v2[p0] = 1; while (t < q) { const p = pile[t++], x = p % w; for (const v of [x ? p - 1 : -1, x < w - 1 ? p + 1 : -1, p - w, p + w]) if (v >= 0 && v < n) { if (al[v] < .3) bord = true; if (!v2[v] && pale(v)) { v2[v] = 1; pile[q++] = v; } } } if (bord && q < Math.max(24, petit)) for (let i = 0; i < q; i++) al[pile[i]] = 0; }
}
const FORCES = { douce: .6, normale: 1, forte: 1.9 };
/* o = { enlever: true | false | undefined (l'outil décide), force, trous, points: [[x, y]] }.
   Rend { px, etat } ; etat : deja, enleve, utile (fond gardé car le logo est clair), complexe, garde. */
function detourer(src, w, h, o = {}, dedans = false) {
  const n = w * h, px = new Uint8ClampedArray(src); let vides = 0; for (let i = 3; i < px.length; i += 4) if (px[i] < 20) vides++;
  const deja = vides > n * .01, k = FORCES[o.force] || 1, pts = o.points || []; if (o.enlever === false) return { px, etat: 'garde' };
  const al = new Float32Array(n).fill(1), net = new Uint8ClampedArray(px); let etat = deja ? 'deja' : 'enleve', M = null;
  if (!deja) {
    M = modeler(px, w, h); if (!M.s || M.part < .72) etat = 'complexe';
    else { const g = []; for (let x = 0; x < w; x++) g.push(x, (h - 1) * w + x); for (let y = 0; y < h; y++) g.push(y * w, y * w + w - 1); passe(px, al, net, w, h, (x, y) => val(M.s, x, y), Math.min(58, Math.max(20, M.bruit * 5)) * k, g, o.trous !== false); }
  }
  for (const [x, y] of pts) { const p = Math.min(h - 1, Math.max(0, Math.round(y))) * w + Math.min(w - 1, Math.max(0, Math.round(x))); if (px[p * 4 + 3] < 20 || al[p] < .1) continue; const c = [0, 1, 2].map(i => px[p * 4 + i]); passe(px, al, net, w, h, () => c, 38 * k, [p], false); if (etat !== 'deja') etat = 'enleve'; }
  if (etat === 'complexe') return { px, etat };
  let encre = 0, blanc = 0; const cx = new Uint32Array(w), cy = new Uint32Array(h); for (let p = 0; p < n; p++) if (al[p] > .5 && px[p * 4 + 3] > 128) { encre++; cx[p % w]++; cy[(p / w) | 0]++; if (Math.min(px[p * 4], px[p * 4 + 1], px[p * 4 + 2]) > 225) blanc++; }
  if (!deja && encre < n * .0008) return { px, etat: 'utile' };
  /* Une feuille blanche posée sur une table : la table est partie, reste à retirer la feuille. */
  const plage = c => { const s = c.reduce((a, b) => Math.max(a, b), 0) * .4; return [c.findIndex(v => v > s), c.findLastIndex(v => v > s)]; }, [X0, X1] = plage(cx), [Y0, Y1] = plage(cy);
  if (!deja && !dedans && !pts.length && blanc > encre * .3 && encre > .85 * (X1 - X0 + 1) * (Y1 - Y0 + 1)) {
    const e = Math.round(Math.min(X1 - X0, Y1 - Y0) * .012) + 2, W = X1 - X0 + 1 - 2 * e, H = Y1 - Y0 + 1 - 2 * e;
    if (W > 30 && H > 30) { const s = new Uint8ClampedArray(W * H * 4); for (let y = 0; y < H; y++) s.set(px.subarray(((y + Y0 + e) * w + X0 + e) * 4, ((y + Y0 + e) * w + X0 + e + W) * 4), y * W * 4); const r = detourer(s, W, H, o, true); if (r.etat === 'enleve') { const q = new Uint8ClampedArray(n * 4); for (let i = 0; i < n; i++) q[i * 4] = q[i * 4 + 1] = q[i * 4 + 2] = 255; for (let y = 0; y < H; y++) q.set(r.px.subarray(y * W * 4, (y + 1) * W * 4), ((y + Y0 + e) * w + X0 + e) * 4); return { px: q, etat: 'enleve' }; } }
  }
  /* Dessin surtout blanc sur un fond de couleur : sans son fond, il disparaîtrait sur le papier. */
  if (!deja && o.enlever === undefined && !pts.length && Math.min(...M.couleur) < 215 && blanc > encre * .3) return { px, etat: 'utile' };
  for (let p = 0; p < n; p++) if (al[p] < 1) { net[p * 4 + 3] = Math.round(px[p * 4 + 3] * al[p]); if (!al[p]) net[p * 4] = net[p * 4 + 1] = net[p * 4 + 2] = 255; } return { px: net, etat };
}
window.Fond = { detourer };
})();
