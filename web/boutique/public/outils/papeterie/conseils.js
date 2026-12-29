/* Conseils tirés du nom de l'établissement : « Pharmacie du Fleuve » donne le métier, les documents
   utiles et les modèles qui vont avec. Le client garde toujours le choix.
   docs : « document » ou « document:type », le plus utile d'abord ; styles : modèles hors carte de visite. */
(() => {
const C = {
  medecin: { mots: 'cabinet|medecin|medical|docteur|dr|consultation', docs: 'ordonnance visite certificat rendezvous examens dossier cachet:prescripteur', styles: 'arcs ondes pouls epure medaillon vague' },
  cscom: { mots: 'cscom|c s com|csref|cs ref|asaco|dispensaire|poste de sante|centre de sante|sante communautaire', docs: 'registre:curative suivi:grossesse vaccination ordonnance reference recu cartesante:adherent soins:partogramme brochure:paludisme calendrier cachet:rond ticket affiche:horaires', styles: 'officiel pagne savane vannerie bogolan medaillon bandeau' },
  clinique: { mots: 'clinique|polyclinique|hopital|hospitalier|centre medical|infirmerie', docs: 'ordonnance registre:hospitalisation2 fiche:hospitalisation recu visite entete soins:temperature garde:rapport calendrier brochure cachet:rond badge bracelet', styles: 'onglet arcs voute bandeau medaillon duo colonne' },
  pharmacie: { mots: 'pharma\\w*|officine|parapharmacie|depot de medicaments', docs: 'visite facture registre:ordonnancier fiche:stock commande enveloppe cachet:adresse etiquette:posologie fidelite cadeau', styles: 'feuilles bandeau duo diagonale cercle' },
  dentiste: { mots: 'dent|dents|dentaire|dentiste|dental|odonto\\w*|orthodon\\w*|sourire', docs: 'ordonnance:dentaire visite rendezvous registre:dentaire certificat recu cachet:prescripteur', styles: 'vague epure rosace' },
  laboratoire: { mots: 'labo|laboratoire|analyses|biolog\\w*|biomedical\\w*|bio', docs: 'resultats:nfs registre:laboratoire cartesante:sanguin visite recu enveloppe etiquette:prelevement cachet:rond', styles: 'alveoles trame diagonale colonne duo' },
  sagefemme: { mots: 'maternite|sage femme|sages femmes|accouch\\w*|gyneco\\w*|obstetri\\w*|mere enfant', docs: 'suivi:grossesse registre:accouchements2 fiche:accouchement ordonnance:maternite certificat:accouchement visite soins:partogramme brochure:grossesse cadeau:naissance cachet:prescripteur', styles: 'petales feuilles vague rosace voute medaillon' },
  pediatre: { mots: 'pediatr\\w*|enfant|enfants|bebe|nourrisson', docs: 'ordonnance:pediatrie vaccination suivi:croissance visite rendezvous registre:vaccination cachet:prescripteur', styles: 'soleil bulles cercle vague rosace' },
  infirmier: { mots: 'infirmier\\w*|cabinet de soins|soins a domicile|pansement\\w*', docs: 'soins:plan garde:releve4 fiche:soins registre:soins visite recu rendezvous suivi:traitement cachet:signature', styles: 'pouls ruban epure' },
  opticien: { mots: 'optique|optic|opticien\\w*|lunette\\w*|lunetterie', docs: 'visite facture commande recu enveloppe entete fidelite cadeau:soin cachet:adresse', styles: 'carreaux epure duo diagonale' },
  ophtalmo: { mots: 'ophtalmo\\w*|oeil|yeux', docs: 'ordonnance:lunettes visite rendezvous certificat dossier cachet:prescripteur', styles: 'cercle epure rosace' },
  kine: { mots: 'kine|kinesi\\w*|physio\\w*|reeducation|massage\\w*', docs: 'visite rendezvous recu registre:rendezvous facture entete fidelite:seances cachet:prescripteur', styles: 'bulles diagonale vague cercle' },
  cardiologue: { mots: 'cardio\\w*|coeur', docs: 'ordonnance:longue suivi:tension visite rendezvous examens certificat cachet:prescripteur', styles: 'pouls bandeau epure' },
  imagerie: { mots: 'imagerie|radio|radiolog\\w*|echograph\\w*|scanner|irm', docs: 'registre:imagerie visite enveloppe recu rendezvous entete pochette:radio cachet:rond', styles: 'carreaux duo colonne diagonale' },
  etudiant: { mots: 'etudiant\\w*|ecole\\w*|faculte|universite|institut de formation|institut national de formation|infss|ifsi', docs: 'etudiant:recueil stage garde:releve4 agenda blocnotes livre:memoire soins:plan visite', styles: 'origami onglet arcs bulles carreaux feuilles' },
  nutrition: { mots: 'nutri\\w*|diet\\w*', docs: 'suivi:diabete visite rendezvous registre:nutrition recu entete fidelite:seances cachet:adresse', styles: 'feuilles vague cercle ruban' },
};
/* Le métier précis passe avant le lieu : « Clinique dentaire » est un dentiste. */
const ORDRE = ['etudiant', 'pharmacie', 'dentiste', 'ophtalmo', 'opticien', 'cardiologue', 'kine', 'imagerie', 'laboratoire', 'pediatre', 'sagefemme', 'nutrition', 'infirmier', 'cscom', 'clinique', 'medecin'];
const RE = Object.fromEntries(ORDRE.map(k => [k, new RegExp(`(^|[^a-z0-9])(${C[k].mots})(?=[^a-z0-9]|$)`)]));
const simple = t => String(t || '').toLowerCase().replace(/œ/g, 'oe').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[.\-_’']/g, ' ').replace(/\s+/g, ' ');
const deviner = nom => { const t = simple(nom); return ORDRE.find(k => RE[k].test(t)) || ''; };
window.Conseils = { deviner, docs: k => (C[k]?.docs || '').split(' ').filter(Boolean).map(d => d.split(':')), styles: k => (C[k]?.styles || '').split(' ').filter(Boolean) };
})();
