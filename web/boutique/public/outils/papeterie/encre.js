/* Logo en une seule couleur, pour les cachets : tout ce qui n'est pas blanc devient de l'encre.
   L'image se prépare en arrière-plan ; Encre.pret() est appelé quand elle est prête. */
(() => {
const { rvb } = Moteur, faits = new Map(), cours = new Map();
async function trait(src, c) {
  const im = new Image(); im.src = src; await im.decode(); const k = Math.min(1, 900 / Math.max(im.naturalWidth, im.naturalHeight)), o = document.createElement('canvas'); o.width = Math.max(1, Math.round(im.naturalWidth * k)); o.height = Math.max(1, Math.round(im.naturalHeight * k));
  const x = o.getContext('2d'); x.drawImage(im, 0, 0, o.width, o.height); const d = x.getImageData(0, 0, o.width, o.height), a = d.data, [r, g, b] = rvb(c);
  for (let i = 0; i < a.length; i += 4) { const e = Math.hypot(255 - a[i], 255 - a[i + 1], 255 - a[i + 2]), v = Math.max(0, Math.min(1, (e - 45) / 50)) * a[i + 3]; a[i] = r; a[i + 1] = g; a[i + 2] = b; a[i + 3] = v; } x.putImageData(d, 0, 0); return o.toDataURL('image/png');
}
window.Encre = { pret: null,
  logo(src, c) { const k = c + src; if (faits.has(k)) return faits.get(k); if (!cours.has(k)) cours.set(k, trait(src, c).catch(() => '').then(v => { if (faits.size > 12) faits.clear(); faits.set(k, v); cours.delete(k); Encre.pret?.(); })); return ''; },
  attendre: () => Promise.all(cours.values()) };
})();
