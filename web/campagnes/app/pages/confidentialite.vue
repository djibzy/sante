<script setup lang="ts">
// Ce que Campagnes garde, pour quoi faire, combien de temps. Projet à faire valider par un
// juriste : tant que NUXT_PUBLIC_TEXTES_JURIDIQUES_VALIDES n'est pas « true », la page le dit.
useSeoMeta({ title: 'Vos données dans Campagnes' })
const config = useRuntimeConfig()
const valides = computed(() => String(config.public.textesJuridiquesValides) === 'true')
</script>

<template>
  <article class="conteneur juridique">
    <h1>Vos données dans Campagnes</h1>
    <p class="aide">Mise à jour le 16 décembre 2026.</p>
    <p v-if="!valides" class="alerte alerte-info" role="note">
      Projet de texte, fidèle au fonctionnement de l'outil, à faire valider par un juriste avant
      toute collecte réelle (responsable du traitement, formalités auprès de l'APDP, hébergement).
    </p>

    <h2>Ce qui n'est jamais demandé</h2>
    <p>
      Aucune information de santé, pour personne : ni statut, ni résultat de test ou de dépistage,
      ni diagnostic, ni traitement, ni orientation sexuelle, ni appartenance à un groupe exposé.
      Cette règle vaut pour le public des campagnes comme pour les bénévoles et l'équipe. Les
      personnes touchées par une campagne ne sont comptées que par des nombres ; un nombre de 0 à 4
      s'écrit « moins de 5 ». Les champs de texte sont courts (200 caractères) et les formulaires
      refusent tout champ qui n'est pas prévu.
    </p>

    <h2>Ce qui est gardé</h2>
    <div class="tableau-defilant" tabindex="0" role="region" aria-label="Données gardées par Campagnes">
      <table class="tableau">
        <thead><tr><th scope="col">Donnée</th><th scope="col">Pour quoi faire</th><th scope="col">Qui la voit</th></tr></thead>
        <tbody>
          <tr>
            <th scope="row">Votre compte Yasal : nom, téléphone, mot de passe chiffré</th>
            <td>Vous connecter. Il est commun à tous les services Yasal.</td>
            <td>Vous. Campagnes reçoit votre nom, un identifiant et le numéro de votre compte, jamais votre mot de passe.</td>
          </tr>
          <tr>
            <th scope="row">Votre demande d'espace : nom, numéro de votre compte, type de participation, campagne choisie, quartier, disponibilités, date de votre accord, versions de la notice et de la charte lues</th>
            <td>Décider de votre accès, vous rappeler pour vérifier que la demande vient de vous, préparer votre fiche.</td>
            <td>Le propriétaire et la direction.</td>
          </tr>
          <tr>
            <th scope="row">Votre fiche de bénévole : prénom, nom, téléphone de coordination, zone, équipe, disponibilités, rôle dans l'équipe</th>
            <td>Vous confier des missions et vous joindre.</td>
            <td>Le propriétaire, la direction et le responsable des bénévoles de vos campagnes. Vous voyez votre fiche.</td>
          </tr>
          <tr>
            <th scope="row">Vos missions, vos réponses, vos présences et heures déclarées</th>
            <td>Organiser la campagne et en faire le bilan. À partir de vos missions tenues et de vos preuves, l'outil calcule à chaque lecture un niveau (de « Nouveau » à « Pilier ») et dit qui relancer ; ce niveau n'est pas enregistré sur votre fiche.</td>
            <td>La coordination de la campagne, et vous.</td>
          </tr>
          <tr>
            <th scope="row">Vos relevés digitaux : lien public de votre publication, heures, compteurs que vous déclarez et, si vous l'écrivez, un compte rendu de 200 caractères au plus</th>
            <td>Mesurer la diffusion. Aucun accès à vos comptes, aucun mot de passe. Le compte rendu n'entre ni dans les totaux ni dans les exports.</td>
            <td>Le propriétaire et la direction, et vous. Les partenaires ne voient que des totaux relus.</td>
          </tr>
          <tr>
            <th scope="row">La capture d'écran de votre publication, si vous en joignez une à un relevé : une image</th>
            <td>Montrer que la publication a bien eu lieu. C'est facultatif. L'image est réenregistrée sans ses métadonnées et n'a jamais d'adresse publique. Elle peut montrer des noms ou des commentaires d'autres personnes : ne joignez rien qui révèle une information de santé.</td>
            <td>Le propriétaire et la direction, et vous.</td>
          </tr>
          <tr>
            <th scope="row">Vos messages dans « Messages » : leur texte, leur date, et le fait que vous avez ouvert une discussion</th>
            <td>Échanger avec la coordination de la campagne. Aucune information de santé dans un message, ni la vôtre ni celle d'une autre personne. Un message retiré perd son texte.</td>
            <td>Un salon est lu par la coordination et par les personnes de la campagne à qui il est ouvert (bénévoles ou partenaires) ; un message privé, par vous et la personne de la coordination à qui vous écrivez. L'auteur d'un message et la coordination voient combien de personnes l'ont lu, sans leurs noms.</td>
          </tr>
          <tr>
            <th scope="row">Si vous reliez votre compte au bot Telegram : le lien entre votre compte et votre conversation Telegram, le numéro de ce Telegram si vous le partagez, et les messages que le bot vous envoie</th>
            <td>Vous envoyer vos rappels, les annonces de la coordination et vos codes de connexion, et vous laisser vous connecter avec ce numéro. C'est facultatif, et vous pouvez délier Telegram depuis « Mon compte ». L'alerte d'un nouveau message n'en porte jamais le texte. Ces envois passent par Telegram, un service extérieur à Yasal Santé.</td>
            <td>Le service des comptes Yasal, seul à savoir quel compte est relié. Les messages envoyés sont effacés après 7 jours.</td>
          </tr>
          <tr>
            <th scope="row">Si l'équipe active les rappels par SMS et que votre compte n'est pas relié à Telegram : les rappels envoyés au numéro de votre compte, deux par jour au plus</th>
            <td>Vous prévenir que votre publication du jour est prête, ou que vous avez une mission le lendemain. Le SMS ne porte ni titre, ni lieu, ni information de santé. Il passe par un opérateur de téléphonie. Relier votre compte à Telegram remplace ces SMS par des messages Telegram.</td>
            <td>Le service des comptes Yasal. Les rappels envoyés sont effacés après 7 jours ; d'ici là, ils figurent dans vos données, à télécharger depuis « Mon compte ».</td>
          </tr>
          <tr>
            <th scope="row">Vos signalements : la nature du problème, un texte de 200 caractères au plus, la réponse reçue</th>
            <td>Prévenir la direction d'un danger, d'un comportement déplacé, d'un souci de matériel ou d'organisation.</td>
            <td>Le propriétaire et la direction, et vous. Pas votre référent.</td>
          </tr>
          <tr>
            <th scope="row">Votre avis de fin de campagne : quatre réponses à choisir, sans texte</th>
            <td>Améliorer les prochaines campagnes. Vos réponses s'ajoutent à des totaux ; l'outil note seulement que vous avez répondu, pour ne pas compter deux fois.</td>
            <td>La direction lit les totaux, à partir de cinq réponses. Personne ne peut lire les vôtres.</td>
          </tr>
          <tr>
            <th scope="row">Votre attestation de participation : un document que vous téléchargez</th>
            <td>Reconnaître votre engagement. Elle reprend vos missions tenues et vos publications déclarées. Son numéro est noté au journal, pour que l'organisation puisse confirmer l'avoir émise.</td>
            <td>Vous, et la coordination si elle vous la remet.</td>
          </tr>
          <tr>
            <th scope="row">Le journal des actions : qui a fait quoi, quand, depuis quelle adresse</th>
            <td>Sécurité et preuve en cas d'erreur. Il ne contient pas le contenu des fiches.</td>
            <td>L'équipe technique, à la demande du propriétaire.</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h2>Combien de temps</h2>
    <ul>
      <li>Une demande refusée ou restée sans suite : 30 jours.</li>
      <li>Un accès retiré : 30 jours, puis il est effacé avec la demande qui l'avait ouvert.</li>
      <li>Les coordonnées et les missions d'une campagne : jusqu'à 30 jours après sa fin, sauf date fixée par la direction et annoncée. Passé cette date, les missions, les relevés avec leurs captures d'écran, les discussions, les signalements, l'accès et la fiche des bénévoles qui n'ont pas d'autre campagne sont effacés, la nuit suivante ; seuls restent les totaux du bilan. Téléchargez votre attestation avant cette date.</li>
      <li>Une fiche de bénévole sans mission ni accès, que personne n'a reprise : 90 jours.</li>
      <li>Votre compte Yasal : jusqu'à ce que vous le supprimiez.</li>
      <li>Les sauvegardes chiffrées : elles gardent une copie de ces données jusqu'à 90 jours après leur effacement, puis sont écrasées.</li>
    </ul>

    <h2>Vos droits</h2>
    <p>
      Depuis « Mon compte », vous pouvez télécharger tout ce que l'outil garde sur vous, et
      supprimer vous-même votre compte : votre demande, votre accès et votre fiche sont alors
      effacés, vos missions à venir annulées ; les missions déjà tenues restent comptées, sans
      votre nom, et un signalement que la direction suit encore reste, sans votre nom lui aussi.
      Vous pouvez aussi faire corriger vos données ou retirer votre demande (page
      « Ma demande », ou auprès de la direction de votre campagne). Vous pouvez refuser de
      participer : aucun soin ni aucun service ne dépend de votre inscription.
    </p>

    <h2>Qui est responsable</h2>
    <p>
      La structure qui organise la campagne décide de ce qui est demandé aux bénévoles et aux
      partenaires ; Yasal Santé fournit et héberge l'outil. [Nom et adresse du responsable du
      traitement, contact pour exercer vos droits, lieu d'hébergement : à compléter.]
    </p>
  </article>
</template>

<style scoped>
.juridique { max-width: 820px; padding-bottom: 24px; }
.juridique h1 { font-size: 1.7rem; }
.juridique h2 { font-size: 1.2rem; margin: 28px 0 8px; }
.juridique p, .juridique li { line-height: 1.6; }
.juridique ul { padding-left: 1.2em; }
.juridique th[scope=row] { font-weight: 600; min-width: 13ch; }
</style>
