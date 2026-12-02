-- Après semis.sql : porte la base de l'essai à une campagne de huit semaines, avec une mission
-- digitale par bénévole et par jour (environ 58 000 missions et 55 000 relevés).
\set ON_ERROR_STOP on
BEGIN;
UPDATE campagnes SET debut_le = current_date - 56 WHERE numero = 101;
INSERT INTO plans_digitaux (id, campagne_id, jour, mode_choix, max_choix, statut, revision)
SELECT gen_random_uuid(), c.id, current_date - 11 - n, 'multiple', 3, 'ferme', 1
FROM campagnes c, generate_series(0, 44) n WHERE c.numero = 101;
INSERT INTO offres_digitales (id, plan_id, position, titre, reseau, format, consignes, contenu_id, contenu_version, lien_ressource)
SELECT gen_random_uuid(), p.id, o.position, 'Publier sur ' || o.reseau, o.reseau, o.format, '', k.id, 1, ''
FROM plans_digitaux p JOIN contenus k ON k.campagne_id = p.campagne_id,
  (VALUES (1, 'facebook', 'publication'), (2, 'whatsapp', 'statut'), (3, 'tiktok', 'video')) AS o(position, reseau, format)
WHERE p.jour < current_date - 10;
CREATE TEMP TABLE d AS
SELECT gen_random_uuid() AS id, p.campagne_id, m.profil_id AS profil, m.compte_id AS compte, p.id AS plan, o.id AS offre,
  o.reseau, p.jour, row_number() OVER () + 100000 AS rang
FROM membres m JOIN plans_digitaux p ON p.jour < current_date - 10
JOIN offres_digitales o ON o.plan_id = p.id AND o.position = 1 + (abs(hashtext(m.id::text)) + (current_date - p.jour)) % 3
WHERE m.role = 'benevole';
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
UPDATE compteurs SET valeur = (SELECT count(*) FROM affectations) WHERE cle = 'affectations';
COMMIT;
ANALYZE;
SELECT 'plans', count(*) FROM plans_digitaux UNION ALL SELECT 'missions', count(*) FROM affectations
UNION ALL SELECT 'relevés', count(*) FROM releves_digitaux
UNION ALL SELECT 'taille de la base (Mo)', pg_database_size(current_database()) / 1024 / 1024;
