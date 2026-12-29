/* Cartes de visite santé : pictogrammes, textes pré-remplis par métier et 12 modèles.
   Tous les dessins sont faits ici, en tracés ; chaque pictogramme tient dans un carré de 24. */
(() => {
const { PT, melange, contraste } = Moteur, M = Modeles.liste;
const PICTOS = {
  croix: 'M9 3H15V9H21V15H15V21H9V15H3V9H9Z',
  gelule: 'M4.6 12.9L12.9 4.6A4.6 4.6 0 0 1 19.4 11.1L11.1 19.4A4.6 4.6 0 0 1 4.6 12.9ZM8.75 8.75L15.25 15.25',
  dent: 'M12 6C10 4.4 7.8 3.6 6 4.6C3.6 6 3.6 9 4.6 11.6C5.4 13.6 5.4 15 5.8 17.2C6.2 19.6 6.8 21 7.8 21C9.4 21 9.2 15.4 12 15.4C14.8 15.4 14.6 21 16.2 21C17.2 21 17.8 19.6 18.2 17.2C18.6 15 18.6 13.6 19.4 11.6C20.4 9 20.4 6 18 4.6C16.2 3.6 14 4.4 12 6Z',
  oeil: 'M2 12C4.6 7.6 8 5.4 12 5.4S19.4 7.6 22 12C19.4 16.4 16 18.6 12 18.6S4.6 16.4 2 12ZM12 8.8A3.2 3.2 0 1 0 12 15.2A3.2 3.2 0 1 0 12 8.8Z',
  lunettes: 'M6.4 10A4 4 0 1 0 6.4 18A4 4 0 1 0 6.4 10ZM17.6 10A4 4 0 1 0 17.6 18A4 4 0 1 0 17.6 10ZM10.4 13.4C11.2 12.4 12.8 12.4 13.6 13.4M2.4 13.4L4 6.4H6M21.6 13.4L20 6.4H18',
  fiole: 'M9 3H15M10.4 3V9L5 18.4A1.7 1.7 0 0 0 6.5 21H17.5A1.7 1.7 0 0 0 19 18.4L13.6 9V3M7.4 14.6H16.6',
  coeur: 'M12 20.5C5 15.6 2.8 12.4 2.8 8.9C2.8 6 5 4 7.5 4C9.4 4 11 5 12 6.8C13 5 14.6 4 16.5 4C19 4 21.2 6 21.2 8.9C21.2 12.4 19 15.6 12 20.5ZM5.6 12H9L10.4 9.4L12.8 14.4L14.2 12H18.4',
  famille: 'M8.6 3.4A2.7 2.7 0 1 0 8.6 8.8A2.7 2.7 0 1 0 8.6 3.4ZM3 20.6V16.6C3 13 5.4 11 8.6 11C11 11 12.8 12.1 13.7 14M16.6 13.4A2 2 0 1 0 16.6 17.4A2 2 0 1 0 16.6 13.4ZM12.8 21C13 19.6 14.6 18.9 16.6 18.9S20.2 19.6 20.4 21',
  bebe: 'M12 4A8.5 8.5 0 1 0 12 21A8.5 8.5 0 1 0 12 4ZM12 4C10.6 5.4 11 7.6 13 7.6M9 12V12.6M15 12V12.6M9 15.6C10.6 17.4 13.4 17.4 15 15.6',
  seringue: 'M17.6 2.8L21.2 6.4M19.4 4.6L16.4 7.6M12.6 5.4L18.6 11.4M14 6.8L5.4 15.4V18.6H8.6L17.2 10M5.4 18.6L2.8 21.2M10.6 10.2L12.4 12M8 12.8L9.8 14.6',
  mouvement: 'M15 2.6A2 2 0 1 0 15 6.6A2 2 0 1 0 15 2.6ZM13.2 8.2L10.4 13.6L14.4 16L13.4 21.2M10.4 13.6L8.6 17.4L4 18.2M13.2 8.2L8.6 8.8L6.4 12.2M13.2 8.2L16 11.8L19.8 12',
  ecran: 'M3 4.5H21V16.5H3ZM8.4 20.5H15.6M12 16.5V20.5M5.8 11H8.8L10.2 8L13.2 13.6L14.6 11H18.2',
  pomme: 'M12 7.4C10.4 6.2 8.4 5.9 6.8 6.9C4.4 8.4 4 11.4 5 14.8C6 18.2 7.8 21 9.6 21C10.6 21 11 20.4 12 20.4S13.4 21 14.4 21C16.2 21 18 18.2 19 14.8C20 11.4 19.6 8.4 17.2 6.9C15.6 5.9 13.6 6.2 12 7.4ZM12 7.4C12 5.2 12.8 3.6 14.8 2.8',
  batiment: 'M4.4 21V6.4H19.6V21ZM9.6 9V14.4M14.4 9V14.4M9.6 11.7H14.4M10 21V17.4H14V21M9 6.4V3H15V6.4',
  maison: 'M3 11.4L12 3.6L21 11.4M5.2 9.6V20.4H18.8V9.6M12 17.4C9.4 15.6 8.6 14.6 8.6 13.4C8.6 12.4 9.4 11.8 10.2 11.8C11 11.8 11.6 12.2 12 12.8C12.4 12.2 13 11.8 13.8 11.8C14.6 11.8 15.4 12.4 15.4 13.4C15.4 14.6 14.6 15.6 12 17.4Z',
  tel: 'M6.2 3.5H9.4L10.8 7.5L8.8 9.1C9.8 11.5 11.5 13.2 13.9 14.2L15.5 12.2L19.5 13.6V16.8C19.5 18.2 18.3 19.2 16.9 19C9.6 18 5 13.4 4 6.1C3.8 4.7 4.8 3.5 6.2 3.5Z',
  mail: 'M3 5.5H21V18.5H3ZM3 6.5L12 13L21 6.5',
  lieu: 'M12 21.2C7.4 16.4 5.2 13.2 5.2 9.8A6.8 6.8 0 0 1 18.8 9.8C18.8 13.2 16.6 16.4 12 21.2ZM12 7.4A2.5 2.5 0 1 0 12 12.4A2.5 2.5 0 1 0 12 7.4Z',
  site: 'M12 3A9 9 0 1 0 12 21A9 9 0 1 0 12 3ZM3 12H21M12 3C8.4 7.8 8.4 16.2 12 21C15.6 16.2 15.6 7.8 12 3Z',
  horloge: 'M12 3A9 9 0 1 0 12 21A9 9 0 1 0 12 3ZM12 7V12L15.4 14',
  livre: 'M12 6.4C9.6 4.6 6.4 4.2 3 4.6V18.4C6.4 18 9.6 18.4 12 20.2C14.4 18.4 17.6 18 21 18.4V4.6C17.6 4.2 14.4 4.6 12 6.4ZM12 6.4V20.2',
  coche: 'M5 12.6L10 17.4L19 7.4',
  cadeau: 'M3.5 8.5H20.5V12.5H3.5ZM5 12.5H19V21H5ZM12 8.5V21M12 8.5C10 8.5 6.6 8 6.6 5.6C6.6 3.8 8.2 3 9.4 3.4C11 3.9 12 6 12 8.5C12 6 13 3.9 14.6 3.4C15.8 3 17.4 3.8 17.4 5.6C17.4 8 14 8.5 12 8.5Z',
};
/* Textes proposés, tous modifiables. mod : modèles conseillés pour ce métier, le meilleur d'abord. */
const met = (nom, ic, chez, fct, services, c, mod) => ({ nom, ic, chez, fct, services: services.join('\n'), c, mod });
const METIERS = {
  medecin: met('Médecin, cabinet', 'coeur', 'Votre cabinet médical', 'Médecin généraliste', ['Consultations', 'Suivi des maladies chroniques', 'Certificats médicaux'], ['#0b5a6f', '#e2892b'], ['stetho', 'rappel', 'contact']),
  clinique: met('Clinique, hôpital', 'batiment', 'Votre clinique', 'Accueil et rendez-vous', ['Consultations', 'Hospitalisation', 'Laboratoire', 'Maternité'], ['#0b6b57', '#e0a526'], ['services', 'arche', 'horaires']),
  cscom: met('CSCom, CSRéf', 'maison', 'Votre centre de santé', 'Accueil et rendez-vous', ['Consultations', 'Vaccination', 'Consultation prénatale', 'Accouchement'], ['#123c7c', '#2fa7a0'], ['services', 'horaires', 'rappel']),
  pharmacie: met('Pharmacie', 'gelule', 'Votre pharmacie', 'Pharmacien', ['Médicaments sur ordonnance', 'Conseil et parapharmacie', 'Prise de tension'], ['#12805c', '#8cc63f'], ['gelule', 'croix', 'horaires']),
  dentiste: met('Dentiste', 'dent', 'Votre cabinet dentaire', 'Chirurgien-dentiste', ['Soins et détartrage', 'Prothèses', 'Orthodontie'], ['#1b7fa6', '#5cc8c2'], ['picto', 'rappel', 'motif']),
  laboratoire: met('Laboratoire', 'fiole', 'Votre laboratoire', 'Biologiste', ['Analyses de sang', 'Bactériologie', 'Prélèvement à domicile'], ['#4a2c82', '#e0517a'], ['ruche', 'motif', 'services']),
  sagefemme: met('Sage-femme, maternité', 'famille', 'Votre maternité', 'Sage-femme', ['Suivi de grossesse', 'Accouchement', 'Planification familiale'], ['#8a1c4a', '#e58a3c'], ['arche', 'rappel', 'badge']),
  pediatre: met('Pédiatre', 'bebe', 'Votre cabinet de pédiatrie', 'Pédiatre', ['Suivi de la croissance', 'Vaccination', 'Urgences de l’enfant'], ['#1f6fb5', '#f2a81d'], ['motif', 'rappel', 'arche']),
  infirmier: met('Soins infirmiers', 'seringue', 'Votre cabinet de soins', 'Soins infirmiers', ['Injections et perfusions', 'Pansements', 'Soins à domicile'], ['#0f6e84', '#e4572e'], ['badge', 'contact', 'services']),
  opticien: met('Opticien', 'lunettes', 'Votre magasin d’optique', 'Opticien', ['Lunettes de vue', 'Lunettes de soleil', 'Lentilles de contact'], ['#22262b', '#d99a2b'], ['picto', 'horaires', 'motif']),
  ophtalmo: met('Ophtalmologue', 'oeil', 'Votre cabinet d’ophtalmologie', 'Ophtalmologue', ['Examen de la vue', 'Fond d’œil', 'Suivi du glaucome'], ['#123c7c', '#2fa7a0'], ['picto', 'rappel', 'stetho']),
  kine: met('Kinésithérapeute', 'mouvement', 'Votre cabinet de kinésithérapie', 'Kinésithérapeute', ['Rééducation', 'Massages', 'Kinésithérapie du sport'], ['#14532d', '#e0a526'], ['picto', 'contact', 'rappel']),
  cardiologue: met('Cardiologue', 'coeur', 'Votre cabinet de cardiologie', 'Cardiologue', ['Consultation', 'Électrocardiogramme', 'Suivi de la tension'], ['#a3182f', '#22262b'], ['stetho', 'picto', 'rappel']),
  imagerie: met('Imagerie, échographie', 'ecran', 'Votre centre d’imagerie', 'Imagerie médicale', ['Échographie', 'Radiographie', 'Scanner'], ['#1f3a5f', '#3fa7d6'], ['ruche', 'services', 'motif']),
  etudiant: met('Étudiant en santé, école', 'livre', 'Votre école ou votre nom', 'Étudiant(e) en soins infirmiers', ['Soins infirmiers', 'Stage hospitalier'], ['#1f4e9c', '#f0a01f'], ['badge', 'picto', 'contact']),
  nutrition: met('Nutrition', 'pomme', 'Votre cabinet de nutrition', 'Nutritionniste', ['Bilan alimentaire', 'Suivi du diabète', 'Perte de poids'], ['#3d6b1f', '#e07a2f'], ['motif', 'badge', 'contact']),
};
const HEURES = 'Lundi au vendredi : …\nSamedi : …\nDimanche et fêtes : …';

/* --- Outils de dessin --- */
const pic = (p, k, x, y, s, c, e = 1.6, plein) => p.g(`translate(${x.toFixed(2)} ${y.toFixed(2)}) scale(${(s / 24).toFixed(4)})`, () => p.d(PICTOS[k] || PICTOS.croix, plein || null, { t: c, e }));
const clair = (c, fond) => { let r = c, i = 0; while (contraste(r, fond) < 4.5 && i++ < 30) r = melange(r, contraste('#ffffff', fond) > 4.5 ? '#ffffff' : '#000000', .1); return r; };
const fond = (p, c) => p.r(-3, -3, p.L + 6, p.H + 6, c);
const lireListe = t => String(t || '').split('\n').map(s => s.trim()).filter(Boolean);
/* Nom de la structure et slogan ; y : milieu du bloc, hm : hauteur à ne pas dépasser. */
function marque(p, S, x, y, w, c, a = 'start', pt = 12, cs, hm = 17) {
  let ps = 7.4, li, so, h, g = 0; const mes = () => { li = p.coupe(S.structure, w, pt, 'T'); so = S.sousTitre ? p.coupe(S.sousTitre, w, ps) : []; h = li.length * pt * PT * 1.12 + so.length * ps * PT * 1.3; }; mes();
  while ((li.length > 3 || h > hm || li.some(s => p.lg(s, pt, 'T') > w)) && g++ < 24) { if (pt > 8.5 || so.length < 2) pt *= .95; if (so.length > 1 && ps > 5.6) ps *= .97; mes(); }
  let v = y - h / 2;
  for (const s of li) { v += pt * PT * .9; p.t(s, x, v, pt, { f: 'T', c, a, max: w }); v += pt * PT * .22; } for (const s of so) { v += ps * PT * 1.05; p.t(s, x, v, ps, { c: cs || c, a, max: w }); v += ps * PT * .25; }
}
/* Nom de la structure au-dessus des coordonnées : deux lignes s'il est long. */
function maison(p, S, x, y, w, c) { const t = S.structure; if (p.lg(t, 8, 'B') <= w * 1.12) return p.t(t, x, y, 8, { f: 'B', c, max: w }); let pt = 7.4, li = p.coupe(t, w, pt, 'B'); while (li.length > 2 && pt > 5) { pt *= .96; li = p.coupe(t, w, pt, 'B'); } li.slice(0, 2).forEach((q, k) => p.t(q, x, y - 1.7 + k * 2.9, pt, { f: 'B', c, max: w })); }
/* Personne : nom, fonction. Renvoie la suite. */
function qui(p, S, i, x, y, w, c, a, cs) { p.t(i.nom, x, y, 12.5, { f: 'T', c, a, max: w }); p.t(i.fct, x, y + 4.5, 8.2, { c: cs || '#1b1b18', a, max: w }); return y + 7.6; }
/* Coordonnées, une ligne par moyen de contact, avec son pictogramme. */
function joindre(p, S, i, x, y, w, a = {}) { const pas = a.pas || 5.2; for (const [k, t] of i.co) { p.c(x + 1.9, y - 1, 1.9, a.fc || S.c1); pic(p, k, x + .75, y - 2.15, 2.3, a.fp || S.on1, 2.1); const li = k === 'lieu' && p.lg(t, 7.5) > (w - 5.4) * 1.12 ? p.coupe(t, w - 5.4, 7.2) : [t]; (li.length > 2 ? [li[0], li.slice(1).join(' ')] : li).forEach((q, j) => p.t(q, x + 5.4, y + j * 3, li.length > 1 ? 7.2 : 7.5, { c: a.c || '#1b1b18', max: w - 5.4 })); y += pas; } return y; }
/* Semis de pictogrammes en quinconce. */
function semis(p, k, x0, y0, x1, y1, pas, s, c) { let r = 0; for (let y = y0; y < y1; y += pas * .82, r++) for (let x = x0 - (r % 2) * pas / 2; x < x1; x += pas) if (x >= x0) pic(p, k, x, y, s, c, 1.35); }
const hexa = (p, x, y, r, c, a) => { let d = ''; for (let i = 0; i < 6; i++) { const t = Math.PI / 3 * i + Math.PI / 6; d += (i ? 'L' : 'M') + (x + r * Math.cos(t)).toFixed(2) + ' ' + (y + r * Math.sin(t)).toFixed(2); } p.d(d + 'Z', c, a); };
const grande = (p, x, y, l, e, c) => p.d(`M${x - e} ${y - l}H${x + e}V${y - e}H${x + l}V${y + e}H${x + e}V${y + l}H${x - e}V${y + e}H${x - l}V${y - e}H${x - e}Z`, c);
/* La croix rouge sur fond blanc est un emblème protégé (Conventions de Genève) : une couleur rouge
   passe donc à la seconde couleur, ou au vert, pour dessiner une croix. */
const rouge = c => { const [a, b, d] = Moteur.rvb(c), M = Math.max(a, b, d), m = Math.min(a, b, d); if (M !== a || M - m < 60) return false; const t = (b - d) / (M - m) * 60; return t > -30 && t < 20; };
const couleurCroix = S => [S.c1, S.c2, '#12805c'].find(c => !rouge(c) && contraste(c, '#ffffff') > 1.8);
const rayon = (S, r, large = .8, ovale = .85) => S.forme === 'large' ? r * large : S.forme === 'ovale' ? r * ovale : r;
/* Lignes « Libellé : valeur » ; une valeur « … » devient une ligne à remplir à la main. */
function heures(p, S, i, x, y, w, pas, c, cl) { for (const t of i.heures.slice(0, 5)) { const q = t.indexOf(':'), a = q < 0 ? t : t.slice(0, q).trim(), b = q < 0 ? '' : t.slice(q + 1).trim(); p.t(a, x, y, 7.8, { f: 'S', c, max: w * .52 }); if (b && !/^[….\s]+$/.test(b)) p.t(b, x + w, y, 7.8, { c, a: 'end', max: w * .46 }); else if (q >= 0) p.l(x + w * .56, y + .6, x + w, y + .6, cl, .2); y += pas; } }

const K = (nom, note, base, formes, visite, plus) => ({ nom, note, base, formes, carte: 1, sante: 1, visite, ...plus });
Object.assign(M, {
  croix: K('Grande croix', 'La croix de la santé porte le logo', 'bandeau', ['carre', 'rond'], (r, v, S, i) => {
    const { L, H } = r, x = 63, y = H / 2, cx = couleurCroix(S), cp = melange(cx, '#ffffff', .86); grande(r, x, y, 31, 15.5, cp); grande(r, x, y, 25, 11.5, cx); r.medaillon(x, y, rayon(S, 10.5, .95)); r.r(6, H - 7, 12, .9, S.c2); marque(r, S, 6, y - 2, 25.5, S.e1, 'start', 11, '#4a4a45');
    grande(v, L - 6, H - 5, 22, 9, cp); grande(v, L - 6, H - 5, 15, 6, cx); qui(v, S, i, 6, 11.5, L - 12, S.e1); v.r(6, 18.6, 10, .8, S.c2); maison(v, S, 6, 26, 56); joindre(v, S, i, 6, 31.6, 54);
  }),
  gelule: K('Gélule', 'Une gélule en deux couleurs', 'rosace', ['rond', 'ovale'], (r, v, S, i) => {
    const { L, H } = r, h = 32, y = (H - h) / 2, x = 5.5, w = L - 11, m = x + 32; fond(r, melange(S.c1, '#ffffff', .93)); r.d(`M${m} ${y}H${x + w - h / 2}A${h / 2} ${h / 2} 0 0 1 ${x + w - h / 2} ${y + h}H${m}Z`, '#ffffff', { t: S.c1, e: .9 }); r.d(`M${m} ${y - .45}H${x + h / 2}A${h / 2 + .45} ${h / 2 + .45} 0 0 0 ${x + h / 2} ${y + h + .45}H${m}Z`, S.c1); r.r(m, y - .45, 1.3, h + .9, S.c2);
    r.medaillon(x + 16, H / 2, rayon(S, 12.2, .68, .72)); marque(r, S, (m + x + w) / 2 - 1, H / 2, 32, S.e1, 'middle', 11.5, '#4a4a45');
    const g = (gx, gy, a) => v.g(`translate(${gx} ${gy}) rotate(${a})`, () => { v.d('M0 -3.2H-5A3.2 3.2 0 0 0 -5 3.2H0Z', S.c1); v.d('M0 -3.2H5A3.2 3.2 0 0 1 5 3.2H0Z', S.c2); }); g(L - 9, 9, -35); g(L - 11, 27, 40); g(L - 7, 45, -20); qui(v, S, i, 6, 12, 55, S.e1); maison(v, S, 6, 24.6, 56); joindre(v, S, i, 6, 30.6, 56);
  }),
  motif: K('Motif du métier', 'Semis de pictogrammes du métier', 'medaillon', ['rond', 'ovale', 'carre'], (r, v, S, i) => {
    const { L, H } = r, t = melange(S.c1, S.on1, .2); fond(r, S.c1); semis(r, i.m.ic, -10, -2, L + 3, H * .66, 12, 6.4, t); r.r(-3, H * .69, L + 6, H * .31 + 3, '#ffffff'); r.r(-3, H * .69, L + 6, 1, S.c2); r.medaillon(L / 2, H * .37, rayon(S, 14, .95), { t: S.c1, e: 1.2 }); marque(r, S, L / 2, H * .855, L - 12, S.e1, 'middle', 11.5, '#4a4a45', 12.5);
    v.r(L - 19, -3, 22, H + 6, S.c1); semis(v, i.m.ic, L - 17, 0, L + 3, H + 2, 10, 5.4, t); v.r(L - 20, -3, 1, H + 6, S.c2); qui(v, S, i, 6, 12, L - 30, S.e1); maison(v, S, 6, 24.6, L - 30); joindre(v, S, i, 6, 30.6, L - 30);
  }),
  services: K('Services', 'Vos services listés au verso', 'duo', ['large', 'carre'], (r, v, S, i) => {
    const { L, H } = r; r.logo(8, 7, L - 16, 24, 'middle'); marque(r, S, L / 2, 40, L - 14, S.e1, 'middle', 11.5, '#4a4a45', 15); r.r(-3, H - 5, L * .62 + 3, 8, S.c1); r.r(L * .62, H - 5, L * .38 + 3, 8, S.c2);
    v.d(`M46 -3H${L + 3}V${H + 3}H46Z`, S.c1); v.r(45, -3, 1, H + 6, S.c2); qui(v, S, i, 5, 12, 37, S.e1); maison(v, S, 5, 24.6, 37); joindre(v, S, i, 5, 30.6, 38);
    pic(v, i.m.ic, 51, 6, 8, S.on1, 1.5); v.t('Nos services', 61, 11.4, 9.4, { f: 'B', c: S.on1, max: L - 65 }); let pt = 7.7, bl, h, y = 21; const li = i.services.slice(0, 6), mes = () => { bl = li.map(t => v.coupe(t, L - 60, pt)); h = bl.reduce((n, q) => n + q.length, 0) * pt * PT * 1.15; }; mes(); while (h > 24 && pt > 5) { pt *= .96; mes(); } const jeu = Math.min(4, (31 - h) / Math.max(1, li.length));
    for (const q of bl) { pic(v, 'coche', 51, y - 2.6, 3.2, S.on1, 2.6); for (const t of q) { v.t(t, 56, y, pt, { c: S.on1, max: L - 60 }); y += pt * PT * 1.15; } y += jeu; }
  }),
  rappel: K('Rendez-vous', 'Prochain rendez-vous au verso', 'epure', ['large', 'ovale', 'rond'], (r, v, S, i) => {
    const { L, H } = r; r.r(-3, -3, 5.5, H + 6, S.c1); r.r(2.5, -3, .8, H + 6, S.c2); r.logo(L - 38, 5.5, 32, 16, 'end'); qui(r, S, i, 8, 12, 37, S.e1); maison(r, S, 8, 27.6, L - 14); joindre(r, S, i, 8, 33.6, L - 14);
    v.r(-3, -3, L + 6, 16, S.c1); v.r(-3, 13, L + 6, .8, S.c2); pic(v, 'horloge', 6, 3, 7, S.on1, 1.7); v.t('Prochain rendez-vous', 15.5, 8.2, 11, { f: 'T', c: S.on1, max: L - 21 }); const e = { pe: 11 }; v.champ('Le', 6, 22, 40, '12 / 01 / 2027', e); v.champ('à', 50, 22, L - 56, '9 h 30', e); v.champ('Avec', 6, 30, L - 12, i.nom, e); v.champ('Motif', 6, 38, L - 12, 'Contrôle', e); v.t('En cas d’empêchement, merci de prévenir la veille.', 6, 45.4, 7, { c: '#4a4a45', max: L - 12 }); v.t(i.co[0]?.[0] === 'tel' ? i.co[0][1] : '', 6, 50, 9, { f: 'B', c: S.e1, max: L - 12 });
  }),
  horaires: K('Horaires', 'Heures d’ouverture au verso', 'bandeau', ['large', 'rond', 'carre'], (r, v, S, i) => {
    const { L, H } = r; r.r(-3, H * .58, L + 6, H * .42 + 3, S.c1); r.r(-3, H * .58 - .9, L + 6, .9, S.c2); r.logo(10, 5, L - 20, 22, 'middle'); marque(r, S, L / 2, H * .735, L - 12, S.on1, 'middle', 11, S.on1, 12.5); r.t(i.co.filter(c => c[0] === 'tel' || c[0] === 'lieu').map(c => c[1]).join('   ·   '), L / 2, H - 4.4, 7.6, { f: 'B', c: S.on1, a: 'middle', max: L - 12 });
    fond(v, S.p1); v.r(4, 4, L - 8, H - 8, '#ffffff', { rx: 2.6 }); pic(v, 'horloge', 8, 7.4, 6.4, S.e1, 1.8); v.t('Heures d’ouverture', 16.6, 12, 11, { f: 'T', c: S.e1, max: L - 24 }); v.r(8, 16, 10, .8, S.c2); heures(v, S, i, 8, 23.2, L - 16, i.heures.length > 4 ? 4.6 : 5.6, '#1b1b18', '#8d8d88'); v.l(8, H - 12.4, L - 8, H - 12.4, S.m1, .25); v.t([i.nom, i.fct].filter(Boolean).join(', '), 8, H - 7.4, 7.6, { f: 'S', c: S.e1, max: L - 16 });
  }),
  ruche: K('Ruche', 'Hexagones et pictogrammes', 'diagonale', ['carre', 'large', 'haut'], (r, v, S, i) => {
    const { L, H } = r, R = 10.6, dx = R * Math.sqrt(3) + 1.1, dy = R * 1.5 + 1, x0 = L - 8, y0 = H / 2; const P = [[0, 0, S.c1, 1], [-1, 0, S.p1, 0], [-.5, -1, S.c2, 0], [.5, -1, S.p1, 0], [-.5, 1, S.m1, 0], [.5, 1, S.c1, 0], [0, -2, S.c1, 0], [0, 2, S.p1, 0], [-1, 2, S.p1, 0], [1, 0, S.m1, 0]]; for (const [a, b, c] of P) hexa(r, x0 + a * dx, y0 + b * dy, R, c); pic(r, i.m.ic, x0 - 5.4, y0 - 5.4, 10.8, S.on1, 1.5); pic(r, i.m.ic === 'coeur' ? 'famille' : 'coeur', x0 - dx / 2 - 3.6, y0 - dy - 3.6, 7.2, S.on2, 1.6);
    r.logo(6, 7, 40, 21, 'start'); marque(r, S, 6, 39.5, 41, S.e1, 'start', 11, '#4a4a45');
    for (const [a, b, c] of [[0, 0, S.c1], [-1, 0, S.p1], [-.5, -1, S.p1], [.5, -1, S.c2]]) hexa(v, L - 4 + a * dx * .72, H - 6 + b * dy * .72, R * .72, c); qui(v, S, i, 6, 12, L - 12, S.e1); v.r(6, 19, 10, .8, S.c2); maison(v, S, 6, 26.4, 54); joindre(v, S, i, 6, 32, 50);
  }),
  stetho: K('Stéthoscope', 'Le logo au bout du stéthoscope', 'cercle', ['rond', 'carre'], (r, v, S, i) => {
    const { L, H } = r, R = S.forme === 'large' || S.forme === 'ovale' ? 9.5 : 12.5, x = 23, y = 32; fond(r, melange(S.c1, '#ffffff', .94));
    r.d(`M${x} ${y - R}C${x} 3 40 3 40 11.5S57 23 57 12.5M57 12.5C48.6 11 50 3 49 -4M57 12.5C65.4 11 64 3 65 -4`, null, { t: S.c1, e: 1.7 }); r.r(x - 1.7, y - R - 3.4, 3.4, 3.8, S.c2, { rx: .6 }); r.medaillon(x, y, R, { t: S.c1, e: 1.7 }); marque(r, S, 62, 36, 40, S.e1, 'middle', 12, '#4a4a45');
    v.d(`M${L + 4} 8C${L - 14} 6 ${L - 12} 22 ${L - 12} 33`, null, { t: S.c1, e: 1.5 }); v.c(L - 12, 39, 6, '#ffffff', { t: S.c1, e: 1.5 }); v.c(L - 12, 39, 3.4, S.c2); qui(v, S, i, 6, 12, 58, S.e1); maison(v, S, 6, 24.6, 58); joindre(v, S, i, 6, 30.6, 58);
  }),
  picto: K('Grand pictogramme', 'Le dessin du métier en très grand', 'vague', ['large', 'haut', 'carre'], (r, v, S, i) => {
    const { L, H } = r; pic(r, i.m.ic, L - 47, -2, 56, S.p1, 1.5); r.r(-3, H - 2, L + 6, 5, S.c1); r.r(6, 30.6, 10, .9, S.c2); r.logo(6, 6, 46, 21, 'start'); marque(r, S, 6, 41.4, 54, S.e1, 'start', 12, '#4a4a45', 16);
    const t = melange(S.c1, S.on1, .16); fond(v, S.c1); pic(v, i.m.ic, L - 38, H - 40, 44, t, 1.5); qui(v, S, i, 6, 12, L - 12, S.on1, 'start', S.on1); maison(v, S, 6, 24.6, L - 12, S.on1); joindre(v, S, i, 6, 30.6, L - 12, { c: S.on1, fc: S.on1, fp: S.c1 });
  }),
  arche: K('Arche', 'Logo sous une arche, doux et chaleureux', 'rosace', ['rond', 'haut', 'ovale'], (r, v, S, i) => {
    const { L, H } = r, A = (p, x, w, y, c) => p.d(`M${x - w} ${p.H + 3}V${y + w}A${w} ${w} 0 0 1 ${x + w} ${y + w}V${p.H + 3}Z`, c); fond(r, S.p1); A(r, 25, 22, 4, S.m1); A(r, 25, 18.4, 7.6, '#ffffff'); A(r, 25, 16.6, 9.4, S.c1); r.medaillon(25, 27.5, rayon(S, 13, .68, .78)); marque(r, S, 66, H / 2, 32, S.e1, 'middle', 11.5, '#3f3f3a'); r.r(62, H - 9, 8, .8, S.c2);
    A(v, L - 11, 14, 14, S.p1); A(v, L - 11, 10.6, 17.4, S.c1); pic(v, i.m.ic, L - 17.4, 27, 12.8, S.on1, 1.5); qui(v, S, i, 6, 12, 54, S.e1); maison(v, S, 6, 24.6, 51); joindre(v, S, i, 6, 30.6, 52);
  }),
  contact: K('Contact direct', 'Tout sur une face, services au verso', 'colonne', ['rond', 'carre', 'ovale'], (r, v, S, i) => {
    const { L, H } = r; r.d(`M-3 -3H25C33 14 33 41 25 ${H + 3}H-3Z`, S.p1); r.d(`M-3 -3H21C29 14 29 41 21 ${H + 3}H-3Z`, S.c1); r.medaillon(14, H / 2, rayon(S, 10.6, .62, .72)); qui(r, S, i, 36, 12, L - 41, S.e1); maison(r, S, 36, 24.6, L - 41); joindre(r, S, i, 36, 30.6, L - 41);
    fond(v, S.c1); v.r(-3, H - 3, L + 6, 6, S.c2); pic(v, i.m.ic, L / 2 - 6, 5.5, 12, S.on1, 1.3); marque(v, S, L / 2, 26, L - 14, S.on1, 'middle', 12, S.on1, 14); let y = 38.4; for (const t of v.coupe(i.services.slice(0, 6).join('   ·   ').replace(/ (?=\S)/g, m => m), L - 14, 7.6).slice(0, 3)) { v.t(t.replace(/^·\s*|\s*·$/g, ''), L / 2, y, 7.6, { c: S.on1, a: 'middle', max: L - 12 }); y += 3.8; }
  }),
  badge: K('Badge', 'En hauteur, comme un badge de soignant', 'medaillon', ['rond', 'ovale', 'haut'], (r, v, S, i) => {
    const { L, H } = r; r.d(`M-3 -3H${L + 3}V27Q${L / 2} 41 -3 27Z`, S.c2); r.d(`M-3 -3H${L + 3}V25Q${L / 2} 39 -3 25Z`, S.c1); r.medaillon(L / 2, 27, rayon(S, 15, .9), { t: S.c1, e: 1.1 }); marque(r, { ...S, sousTitre: '' }, L / 2, 6.4, L - 10, S.on1, 'middle', 9.6, S.on1, 8); let y = 53; r.t(i.nom, L / 2, y, 12.5, { f: 'T', c: S.e1, a: 'middle', max: L - 8 }); r.t(i.fct, L / 2, y + 4.8, 8.4, { a: 'middle', max: L - 8 }); joindre(r, S, i, 6, y + 12, L - 11, { pas: 4.8 });
    fond(v, S.p1); pic(v, i.m.ic, L / 2 - 8, 8, 16, S.e1, 1.3); v.t('Nos services', L / 2, 33, 11, { f: 'T', c: S.e1, a: 'middle' }); v.r(L / 2 - 5, 35.4, 10, .8, S.c2); y = 43; for (const s of i.services.slice(0, 6)) for (const q of v.coupe(s, L - 10, 8.2).slice(0, 2)) { v.t(q, L / 2, y, 8.2, { a: 'middle', max: L - 9 }); y += 5; } v.r(-3, H - 9, L + 6, 12, S.c1); v.t(i.co[0]?.[0] === 'tel' ? i.co[0][1] : S.structure, L / 2, H - 3.2, 8.6, { f: 'B', c: S.on1, a: 'middle', max: L - 8 });
  }, { portrait: 1 }),
});
/* Ce que reçoit un modèle de carte : textes de la carte et métier. */
function carte(S, d) {
  const tel = d.tel || S.telephone;
  return { nom: d.nom || S.prescripteur || 'Prénom Nom', fct: d.fonction || S.qualification, structure: S.structure, li: [tel, S.email, S.site, S.adresse].filter(Boolean), co: [['tel', tel], ['mail', S.email], ['site', S.site], ['lieu', S.adresse]].filter(c => c[1]), m: METIERS[d.metier] || METIERS.medecin, services: lireListe(d.services), heures: lireListe(d.heures) };
}
window.Sante = { pic, semis, fond, qui, maison, joindre, marque, rayon, PICTOS, METIERS, HEURES, carte, liste: ['stetho', 'gelule', 'services', 'arche', 'rappel', 'picto', 'horaires', 'motif', 'croix', 'ruche', 'contact', 'badge'] };
})();
