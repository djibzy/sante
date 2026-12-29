/* Couleurs d'un logo : marges et fond clair retirés, couleurs regroupées comme l'œil les voit,
   puis combinaisons prêtes à l'emploi. Rien ne sort du navigateur. */
(() => {
const { hex, rvb, melange, contraste } = Moteur;
const labo = ([r, g, b]) => { const l = v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, R = l(r), G = l(g), B = l(b), f = t => t > .008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116, x = f((.4124 * R + .3576 * G + .1805 * B) / .9505), y = f(.2126 * R + .7152 * G + .0722 * B), z = f((.0193 * R + .1192 * G + .9505 * B) / 1.089); return [116 * y - 16, 500 * (x - y), 200 * (y - z)]; };
const lab = c => labo(rvb(c)), vif = c => { const [, a, b] = lab(c); return Math.hypot(a, b); }, ecart = (a, b) => { const x = lab(a), y = lab(b); return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]); };
/* Même teinte, plus ou moins claire : dégradés, reflets et bords adoucis d'une seule couleur. */
const parente = (a, b) => { const ca = Math.hypot(a[1], a[2]), cb = Math.hypot(b[1], b[2]); if (Math.min(ca, cb) < 14) return Math.max(ca, cb) < 14 && Math.abs(a[0] - b[0]) < 30; let t = Math.abs(Math.atan2(a[2], a[1]) - Math.atan2(b[2], b[1])); if (t > Math.PI) t = 2 * Math.PI - t; return t < .3 && Math.abs(a[0] - b[0]) < 24; };

/* px : pixels RVBA, modifiés sur place si un fond presque blanc est trouvé. */
function analyser(px, w, h, garde) {
  const a = i => [px[i], px[i + 1], px[i + 2]], coins = [0, (w - 1) * 4, (h - 1) * w * 4, (h * w - 1) * 4], loin = (p, q) => Math.max(Math.abs(p[0] - q[0]), Math.abs(p[1] - q[1]), Math.abs(p[2] - q[2]));
  const f = a(coins[0]), plein = coins.every(i => px[i + 3] > 250 && loin(a(i), f) < 12), uni = plein && !(garde && Math.min(...f) < 246) && Math.min(...f) > 205;
  const fond = plein && !uni ? f : null; // fond de couleur : il ne compte pas comme une couleur du dessin
  if (uni && Math.min(...f) < 253) { // fond clair d'une capture ou d'une photo : ramené au blanc, depuis les bords
    const vu = new Uint8Array(w * h), pile = []; for (let x = 0; x < w; x++) pile.push(x, (h - 1) * w + x); for (let y = 0; y < h; y++) pile.push(y * w, y * w + w - 1);
    while (pile.length) { const p = pile.pop(); if (vu[p]) continue; const i = p * 4; if (loin(a(i), f) > 16) continue; vu[p] = 1; px[i] = px[i + 1] = px[i + 2] = 255; const x = p % w; if (x) pile.push(p - 1); if (x < w - 1) pile.push(p + 1); if (p >= w) pile.push(p - w); if (p < w * (h - 1)) pile.push(p + w); }
  }
  let x0 = w, y0 = h, x1 = -1, y1 = -1; const t = new Map(); let bx0 = w, bx1 = -1, by0 = h, by1 = -1, nf = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 4, r = px[i], g = px[i + 1], b = px[i + 2]; if (!plein && px[i + 3] > 200 && r > 244 && g > 244 && b > 244) { if (x < bx0) bx0 = x; if (x > bx1) bx1 = x; if (y < by0) by0 = y; if (y > by1) by1 = y; } if (px[i + 3] < 20 || (r > 244 && g > 244 && b > 244)) continue; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; if (px[i + 3] < 200) continue; if (fond && loin([r, g, b], fond) < 26) { nf++; continue; } const k = (r >> 4) << 8 | (g >> 4) << 4 | b >> 4, v = t.get(k); if (v) { v[0]++; v[1] += r; v[2] += g; v[3] += b; } else t.set(k, [1, r, g, b]); }
  if (x1 < 0) return null;
  const gr = []; let tot = 0; for (const [n, r, g, b] of [...t.values()].sort((p, q) => q[0] - p[0])) { const c = [r / n, g / n, b / n], l = labo(c); tot += n; const m = gr.find(q => parente(q.l, l)); if (m) m.n += n; else if (gr.length < 60) gr.push({ n, c, l }); }
  /* Une couleur vive compte plus qu'un gris ou qu'un beige pâle. */
  const poids = q => { const c = Math.hypot(q.l[1], q.l[2]); return q.n / tot * (c > 28 ? 1 : c > 14 ? .55 : .22) * (q.l[0] > 88 ? .35 : 1); };
  const bons = gr.filter(q => q.n / tot > .025 && q.l[0] < 95 && !(q.l[0] > 78 && Math.hypot(q.l[1], q.l[2]) < 9)).sort((p, q) => poids(q) - poids(p)), out = []; for (const q of bons.length ? bons : fond ? [] : gr.slice(0, 1)) { const c = hex(q.c); if (out.every(o => ecart(o, c) > 17)) out.push(c); }
  if (fond && nf) { const c = hex(fond); if (out.every(o => ecart(o, c) > 17)) { if (out.length > 4) out.pop(); out.push(c); } }
  /* Lettres blanches autour du dessin : perdues sur du papier blanc. */
  const m = .06 * Math.max(w, h), perdu = bx1 >= 0 && (bx0 < x0 - m || bx1 > x1 + m || by0 < y0 - m || by1 > y1 + m);
  return { perdu, boite: [x0, y0, x1 - x0 + 1, y1 - y0 + 1], couleurs: out.slice(0, 5) };
}
/* Combinaisons [nom, principale, seconde], de la plus fidèle à la plus libre. */
function combinaisons(cs, metier) {
  if (!cs?.length) return []; const v = cs.filter(c => vif(c) > 16), A = v[0] || cs[0], neutre = !v.length, B = v.slice(1).find(c => ecart(c, A) > 25) || cs.find(c => c !== A && ecart(c, A) > 25), noir = '#22262b', [r, g, b] = rvb(A), out = [];
  const ton = lab(A)[0] > 55 ? melange(A, '#0d0f14', .45) : melange(A, '#ffffff', .45), oppose = () => { const m = Math.max(r, g, b) + Math.min(r, g, b); return melange(hex([m - r, m - g, m - b]), '#f2a81d', .35); };
  const mettre = (n, x, y) => { if (ecart(x, y) > 12 && !out.some(o => ecart(o[1], x) < 9 && ecart(o[2], y) < 14)) out.push([n, x, y]); };
  mettre('Fidèle au logo', A, B || ton); if (B) mettre('Couleurs inversées', B, A); for (const c of cs) if (c !== A && c !== B) { mettre('Autre couleur du logo', A, c); break; }
  if (neutre && metier) mettre('Couleurs du métier', ...metier); mettre('Ton sur ton', A, ton); mettre('Plus foncé', melange(A, '#0d0f14', .42), B || A); mettre('Sobre', noir, A); if (!neutre) mettre('Contrasté', A, oppose()); return out.slice(0, 6);
}
window.Couleurs = { analyser, combinaisons, vif, ecart, claire: c => contraste(c, '#ffffff') < 2.6 };
})();
