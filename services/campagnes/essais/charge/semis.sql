-- Semis de l'essai de charge de Campagnes : le volume visé par l'outil d'origine, soit 1 000
-- bénévoles, 13 000 missions et 10 000 relevés sur une campagne commencée il y a dix jours.
-- Données fictives, écrites directement dans une base JETABLE (voir lancer.sh) : jamais dans une
-- base réelle. Le compte 00000000-0000-0000-0000-000000000001 joue le propriétaire ; les
-- bénévoles sont les comptes …03e9 à …07d0 (1001 à 2000).
\set ON_ERROR_STOP on
BEGIN;
INSERT INTO structures (id, nom, type, region, commune, contact_nom, contact_canal, revision)
VALUES (gen_random_uuid(), 'Structure de charge', 'Association', '', 'Bamako', '', '', 1);
INSERT INTO campagnes (id, nom, theme, mode, region, commune, lieux, public, langues, debut_le, fin_le,
  objectif, changement, canaux, cycle, relecture_clinique_requise, validation_medicale, validation_direction,
  validation_structure, relecteur_clinique, reference_validations, portail_partenaire, objectif_partenaire, revision)
VALUES (gen_random_uuid(), 'Campagne de charge', 'Essai', 'mixte', '', 'Bamako', 'Partout', 'Jeunes', 'Français',
  current_date - 10, current_date + 20, 'Mesurer', 'Mesurer', '["Facebook"]', 'en_cours', true, true, true, false,
  'Dr Essai', 'Essai de charge', true, 'Soutenir', 1);
INSERT INTO contenus (id, campagne_id, titre, format, canal, statut, texte_publication, lien, valide_direction,
  valide_medical, relecteur, reference, version, version_approuvee, approuve_le, revision)
SELECT gen_random_uuid(), c.id, 'Texte validé', 'Visuel', 'Facebook', 'pret', 'Le dépistage est gratuit et confidentiel.',
  '', true, true, 'Dr Essai', 'Essai', 1, 1, now(), 1 FROM campagnes c;
INSERT INTO activites (id, campagne_id, titre, jour, heure_debut, heure_fin, lieu, responsable, prevu, observe,
  observe_petit, preuve, statut, partage_partenaire, revision)
SELECT gen_random_uuid(), c.id, 'Activité ' || n, current_date - 10 + (n % 30), '09:00', '11:00', 'Lieu ' || n,
  'Référent ' || n, 60, CASE WHEN n % 3 = 0 THEN 40 + n END, false, CASE WHEN n % 3 = 0 THEN 'Feuille ' || n ELSE '' END,
  CASE WHEN n % 3 = 0 THEN 'realisee' ELSE 'confirmee' END, n % 2 = 0, 1
FROM campagnes c, generate_series(1, 60) n;
-- 11 plans : dix jours passés, plus celui d'aujourd'hui, encore sans choix.
-- Chaque plan ferme à la fin de son jour, par une heure de fermeture choisie : sans elle, il ne
-- prendrait plus de choix à 22 h, et les pointes ne se rejoueraient pas à toute heure.
INSERT INTO plans_digitaux (id, campagne_id, jour, mode_choix, max_choix, statut, revision, ferme_le)
SELECT gen_random_uuid(), c.id, current_date - 10 + n, 'multiple', 3, 'publie', 1,
  (current_date - 9 + n)::timestamp AT TIME ZONE 'UTC'
FROM campagnes c, generate_series(0, 10) n;
INSERT INTO offres_digitales (id, plan_id, position, titre, reseau, format, consignes, contenu_id, contenu_version, lien_ressource)
SELECT gen_random_uuid(), p.id, o.position, 'Publier sur ' || o.reseau, o.reseau, o.format, '', k.id, 1, ''
FROM plans_digitaux p, contenus k,
  (VALUES (1, 'facebook', 'publication'), (2, 'whatsapp', 'statut'), (3, 'tiktok', 'video')) AS o(position, reseau, format);
-- 1 000 fiches et autant d'accès de bénévoles.
CREATE TEMP TABLE b AS SELECT n, gen_random_uuid() AS profil, gen_random_uuid() AS membre,
  ('00000000-0000-0000-0000-' || lpad(to_hex(1000 + n), 12, '0'))::uuid AS compte FROM generate_series(1, 1000) n;
INSERT INTO profils (id, prenom, nom, telephone, zone, equipe, disponibilites, role, statut_demande, revision)
SELECT profil, 'Prénom' || n, 'Nom' || n, '+2237' || lpad(n::text, 7, '0'), 'Zone ' || (n % 20), 'Équipe ' || (n % 10),
  '["matin"]', 'Animation', 'approuvee', 1 FROM b;
INSERT INTO membres (id, compte_id, nom, role, toutes_campagnes, profil_id, statut)
SELECT membre, compte, 'Prénom' || n || ' Nom' || n, 'benevole', false, profil, 'actif' FROM b;
INSERT INTO membres_campagnes (membre_id, campagne_id) SELECT membre, c.id FROM b, campagnes c;
-- 3 000 missions de terrain.
INSERT INTO affectations (id, campagne_id, profil_id, genre, activite_id, titre, jour, heure_debut, heure_fin,
  referent, statut, presence, heures, reponse, revision)
SELECT gen_random_uuid(), a.campagne_id, b.profil, 'physique', a.id, 'Mission ' || k, a.jour, '09:00', '11:00',
  'Référent', CASE WHEN k = 1 THEN 'realisee' ELSE 'proposee' END, CASE WHEN k = 1 THEN 'present' ELSE 'a_confirmer' END,
  CASE WHEN k = 1 THEN 2 END, '', 1
FROM b CROSS JOIN generate_series(1, 3) k
JOIN (SELECT id, campagne_id, jour, row_number() OVER (ORDER BY id) AS rang FROM activites) a
  ON a.rang = 1 + (b.n + k * 7) % 60;
-- 10 000 missions digitales : une par bénévole sur chacun des dix jours passés.
CREATE TEMP TABLE d AS
SELECT gen_random_uuid() AS id, p.campagne_id, b.profil, b.compte, p.id AS plan, o.id AS offre, o.reseau, p.jour, b.n,
  row_number() OVER () AS rang
FROM b JOIN plans_digitaux p ON p.jour < current_date
JOIN offres_digitales o ON o.plan_id = p.id AND o.position = 1 + (b.n + (p.jour - current_date)) % 3;
INSERT INTO affectations (id, campagne_id, profil_id, genre, plan_id, offre_id, titre, jour, referent, statut,
  presence, reponse, revision)
SELECT id, campagne_id, profil, 'digitale', plan, offre, 'Publier sur ' || reseau, jour, '', 'acceptee', 'a_confirmer', '', 1 FROM d;
INSERT INTO releves_digitaux (id, affectation_id, campagne_id, publie_le, observe_le, lien_publication, cle_publication,
  mesures, revision, statut, motif_revue, soumis_par, soumis_le, relu_le, approuve)
SELECT gen_random_uuid(), id, campagne_id, jour + time '08:00', jour + time '18:00',
  CASE WHEN reseau = 'whatsapp' THEN '' ELSE 'https://exemple.ml/p/' || rang END,
  CASE WHEN reseau = 'whatsapp' THEN NULL ELSE md5(rang::text) END,
  m.mesures, 1,
  CASE WHEN rang % 20 = 0 THEN 'rejete' WHEN rang % 4 = 0 THEN 'soumis' ELSE 'relu' END,
  CASE WHEN rang % 20 = 0 THEN 'incoherent' WHEN rang % 4 = 0 THEN 'a_verifier' ELSE 'declaration_confirmee' END,
  compte, jour + time '18:05',
  CASE WHEN rang % 4 <> 0 THEN jour + time '20:00' END,
  CASE WHEN rang % 4 <> 0 THEN jsonb_build_object('mesures', m.mesures, 'revision', 1) END
FROM d CROSS JOIN LATERAL (SELECT CASE
    WHEN reseau = 'whatsapp' THEN jsonb_build_object('vues', CASE WHEN rang % 9 = 0 THEN to_jsonb('moins de 5'::text) ELSE to_jsonb(5 + (rang % 200)::int) END)
    WHEN reseau = 'facebook' THEN jsonb_build_object('vues', 50 + (rang % 900)::int, 'reactions', 5 + (rang % 40)::int)
    ELSE jsonb_build_object('vues', 100 + (rang % 5000)::int, 'partages', 5 + (rang % 30)::int) END AS mesures) m;
INSERT INTO compteurs (cle, valeur) VALUES ('profils', 1000), ('affectations', 13000);
INSERT INTO reglages (cle, valeur) VALUES ('editeur_annuaire',
  '{"compte_id": "00000000-0000-0000-0000-000000000001", "nom": "Propriétaire de l''essai"}');
COMMIT;
ANALYZE;
SELECT 'profils', count(*) FROM profils UNION ALL SELECT 'membres', count(*) FROM membres
UNION ALL SELECT 'affectations', count(*) FROM affectations UNION ALL SELECT 'releves', count(*) FROM releves_digitaux
UNION ALL SELECT 'offres', count(*) FROM offres_digitales;
