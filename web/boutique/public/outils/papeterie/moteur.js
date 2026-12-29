/* Moteur de rendu : chaque document est dessiné en SVG, en millimètres.
   Le même dessin sert à l'aperçu, à l'impression, au PDF et au fichier SVG pour Illustrator.
   Origine (0,0) = coin haut gauche du format fini ; les fonds débordent de 3 mm (fond perdu). */
(() => {
const PT = 25.4 / 72;
const FAMILLES = {
  asap:     { nom: 'Asap, moderne',          R: 'AsapR', S: 'AsapS', B: 'AsapB', T: 'AsapB' },
  lato:     { nom: 'Lato, neutre',           R: 'LatoR', S: 'LatoS', B: 'LatoB', T: 'LatoB' },
  playfair: { nom: 'Playfair, classique',    R: 'LatoR', S: 'LatoS', B: 'LatoB', T: 'PlayB' },
};
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const f = n => +(+n).toFixed(3);

/* --- Couleurs --- */
const rvb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const hex = a => '#' + a.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
const melange = (a, b, t) => { const x = rvb(a), y = rvb(b); return hex(x.map((v, i) => v + (y[i] - v) * t)); };
const lum = h => { const [r, g, b] = rvb(h).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
const contraste = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const surFond = c => contraste(c, '#ffffff') >= 4.5 ? '#ffffff' : '#14140f';
const lisible = c => { let r = c, i = 0; while (contraste(r, '#ffffff') < 4.5 && i++ < 30) r = melange(r, '#000000', .06); return r; };

/* --- Mesure du texte --- */
const ctx = document.createElement('canvas').getContext('2d');
const memo = new Map();
const largeur = (t, fam, pt) => {
  const cle = fam + '|' + t; let l = memo.get(cle);
  if (l === undefined) { ctx.font = `100px ${fam}`; l = ctx.measureText(t).width / 100; if (memo.size > 9000) memo.clear(); memo.set(cle, l); }
  return l * pt * PT;
};

class Page {
  constructor(L, H, S) { this.L = L; this.H = H; this.S = S; this.o = []; this.F = FAMILLES[S.police] || FAMILLES.asap; }
  r(x, y, w, h, c, a = {}) {
    if (w <= 0 || h <= 0) return;
    this.o.push(`<rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}"${a.rx ? ` rx="${f(a.rx)}"` : ''} fill="${c || 'none'}"${a.t ? ` stroke="${a.t}" stroke-width="${f(a.e || .25)}"` : ''}/>`);
  }
  l(x1, y1, x2, y2, c = '#8d8d88', e = .2) { this.o.push(`<line x1="${f(x1)}" y1="${f(y1)}" x2="${f(x2)}" y2="${f(y2)}" stroke="${c}" stroke-width="${f(e)}"/>`); }
  c(x, y, r, c, a = {}) { this.o.push(`<circle cx="${f(x)}" cy="${f(y)}" r="${f(r)}" fill="${c || 'none'}"${a.t ? ` stroke="${a.t}" stroke-width="${f(a.e || .25)}"` : ''}/>`); }
  el(x, y, rx, ry, c, a = {}) { this.o.push(`<ellipse cx="${f(x)}" cy="${f(y)}" rx="${f(rx)}" ry="${f(ry)}" fill="${c || 'none'}"${a.t ? ` stroke="${a.t}" stroke-width="${f(a.e || .25)}"` : ''}/>`); }
  /* Logo dans un support blanc qui suit sa forme ; R : demi-hauteur. Renvoie la demi-largeur. */
  medaillon(x, y, R, a = {}) {
    const L = this.S.logo, g = this.S.forme, q = L ? L.w / L.h : 1, bord = a.t ? { t: a.t, e: a.e || R * .05 } : {};
    if (g === 'rond' || g === 'ovale') { const rx = g === 'rond' ? R : R * Math.max(.75, Math.min(1.5, q)), b = .91; this.el(x, y, rx, R, '#ffffff', bord); this.logo(x - rx * b, y - R * b, 2 * rx * b, 2 * R * b, 'middle'); return rx; }
    const [w, h] = g === 'large' ? [R * 1.65, R * .8] : g === 'haut' ? [R * .8, R * 1.05] : [R * .92, R * .92], m = R * .13;
    this.r(x - w, y - h, 2 * w, 2 * h, '#ffffff', { rx: R * .2, ...bord }); this.logo(x - w + m, y - h + m, 2 * (w - m), 2 * (h - m), 'middle'); return w;
  }
  d(d, c, a = {}) { this.o.push(`<path d="${d}" fill="${c || 'none'}"${a.t ? ` stroke="${a.t}" stroke-width="${f(a.e || .3)}" stroke-linejoin="round" stroke-linecap="round"` : ''}/>`); }
  g(tr, fn) { this.o.push(`<g transform="${tr}">`); fn(); this.o.push('</g>'); }
  fam(k) { return k === 'M' ? 'Manuscrit' : (this.F[k || 'R']); }
  lg(t, pt, k) { return largeur(String(t), this.fam(k), pt); }
  /* Texte sur une ligne ; max : largeur au-delà de laquelle le corps se réduit. */
  t(t, x, y, pt, a = {}) {
    t = String(t ?? '').trim(); if (!t) return 0;
    if (a.max) { const l = this.lg(t, pt, a.f); if (l > a.max) pt *= a.max / l; }
    this.o.push(`<text x="${f(x)}" y="${f(y)}" font-family="${this.fam(a.f)}" font-size="${f(pt * PT)}" fill="${a.c || '#1b1b18'}"${a.a && a.a !== 'start' ? ` text-anchor="${a.a}"` : ''}>${esc(t)}</text>`);
    return this.lg(t, pt, a.f);
  }
  coupe(t, max, pt, k) {
    const out = [];
    for (const par of String(t ?? '').split('\n')) {
      let li = '';
      for (const m of par.split(/\s+/).filter(Boolean)) {
        const e = li ? li + ' ' + m : m;
        if (li && this.lg(e, pt, k) > max) { out.push(li); li = m; } else li = e;
      }
      out.push(li);
    }
    return out;
  }
  /* Paragraphe ; renvoie l'ordonnée qui suit la dernière ligne. */
  w(t, x, y, max, pt, a = {}) {
    if (!String(t ?? '').trim()) return y;
    let li = this.coupe(t, max, pt, a.f);
    if (a.n) { let g = 0; while (li.length > a.n && g++ < 12) { pt *= .94; li = this.coupe(t, max, pt, a.f); } li = li.slice(0, a.n); }
    const pas = pt * PT * (a.lh || 1.3);
    li.forEach((s, i) => this.t(s, x, y + i * pas, pt, { ...a, max }));
    return y + li.length * pas;
  }
  img(src, x, y, w, h, o) { this.o.push(`<image href="${src}" x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}"${o ? ` opacity="${o}"` : ''}/>`); }
  /* Champ à remplir : libellé, puis ligne d'écriture. ex : valeur montrée dans l'exemple rempli. */
  champ(lib, x, y, w, ex, a = {}) {
    const pt = a.pt || 8.5; const l = lib ? this.t(lib, x, y, pt, { f: 'S', c: '#3a3a35', max: w * .7 }) : 0;
    const x0 = x + Math.min(l, w * .7) + (lib ? 1.5 : 0);
    this.l(x0, y + .7, x + w, y + .7);
    this.main(ex, x0 + 1, y + .1, a.pe || pt * 1.55, x + w - x0 - 1.5);
  }
  main(t, x, y, pt, max, a) { if (this.S.exemple && t) this.t(t, x, y, pt, { f: 'M', c: '#1f3a8f', max, a }); }
  logo(x, y, w, h, a = 'start', o) {
    const L = this.S.logo;
    if (L) {
      const k = Math.min(w / L.w, h / L.h), lw = L.w * k, lh = L.h * k;
      const x0 = a === 'middle' ? x + (w - lw) / 2 : a === 'end' ? x + w - lw : x;
      this.img(L.src, x0, y + (h - lh) / 2, lw, lh, o); return lw;
    }
    if (o) return 0;
    /* Sans logo : un monogramme aux couleurs choisies. */
    const c = Math.min(w, h), x0 = a === 'middle' ? x + (w - c) / 2 : a === 'end' ? x + w - c : x, y0 = y + (h - c) / 2;
    const mots = String(this.S.structure || 'S').replace(/^Votre /, '').split(/\s+/).filter(m => m.length > 2 || /^[A-Z]/.test(m));
    const ini = mots.slice(0, 2).map(m => m[0].toUpperCase()).join('') || 'S';
    this.r(x0, y0, c, c, this.S.c1, { rx: c * .26 });
    this.t(ini, x0 + c / 2, y0 + c * .66, c * .46 / PT, { f: 'T', a: 'middle', c: this.S.on1 });
    this.r(x0 + c * .3, y0 + c * .77, c * .4, c * .05, this.S.on1, { rx: c * .025 });
    return c;
  }
  svg() { return this.o.join(''); }
}

/* Réglages complétés des couleurs calculées. */
const preparer = S => ({ ...S, forme: S.logo ? S.forme || 'carre' : 'carre', on1: surFond(S.c1), e1: lisible(S.c1), e2: lisible(S.c2), p1: melange(S.c1, '#ffffff', .88), m1: melange(S.c1, '#ffffff', .62), on2: surFond(S.c2) });

window.Moteur = { PT, FAMILLES, Page, preparer, esc, f, melange, contraste, surFond, lisible, rvb, hex };
})();
