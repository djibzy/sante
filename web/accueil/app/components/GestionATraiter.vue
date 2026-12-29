<script setup lang="ts">
// Ce que la direction voit en entrant : à approuver, à vérifier, puis les brouillons qui traînent.
const { aApprouver, brouillons, files, muets, refuses, nomDe, nomOutil, lien } = useGestion()
const message = (b: { titre: string, reste: string, outil: Parameters<typeof nomOutil>[0], chemin: string, auteur_id: string | null }) =>
  `Bonjour ${nomDe(b.auteur_id)}, « ${b.titre} » est encore en brouillon dans ${nomOutil(b.outil)}. ${b.reste ? `Il reste : ${b.reste}. ` : ''}${lien(b)}`
</script>

<template>
  <div class="a-traiter">
    <p v-if="muets.length" class="alerte alerte-attente" role="status">{{ muets.map(nomOutil).join(', ') }} : pas de réponse pour le moment. Le reste est à jour.</p>
    <p v-if="refuses.length" class="alerte alerte-attente" role="status">{{ refuses.map(nomOutil).join(', ') }} : votre compte n'y a pas le rôle de propriétaire, ses demandes ne paraissent pas ici.</p>

    <section aria-labelledby="titre-approuver">
      <h2 id="titre-approuver">À approuver <span class="nombre">{{ aApprouver.length }}</span></h2>
      <p class="intro">Rien de ceci n'est en ligne. Vous décidez.</p>
      <p v-if="!aApprouver.length" class="vide">Rien n'attend votre accord.</p>
      <GestionDemande v-for="d in aApprouver" :key="d.id" :demande="d" />
    </section>

    <section aria-labelledby="titre-verifier">
      <h2 id="titre-verifier">À vérifier <span class="nombre">{{ files.reduce((n, f) => n + f.nombre, 0) }}</span></h2>
      <p class="intro">Ces vérifications se font dans l'outil lui-même.</p>
      <p v-if="!files.length" class="vide">Tout est vérifié.</p>
      <ul v-else class="files">
        <li v-for="f in files" :key="f.outil + f.nom"><a :href="lien(f)" class="carte"><strong>{{ f.nombre }}</strong> <span>{{ f.nom }}<small>{{ nomOutil(f.outil) }}</small></span></a></li>
      </ul>
    </section>

    <section aria-labelledby="titre-brouillons">
      <h2 id="titre-brouillons">Brouillons à finir <span class="nombre">{{ brouillons.length }}</span></h2>
      <p class="intro">Du plus ancien au plus récent. « Rappeler » écrit à la personne.</p>
      <p v-if="!brouillons.length" class="vide">Aucun brouillon en attente.</p>
      <article v-for="b in brouillons" :key="b.id" class="carte brouillon">
        <div>
          <h3><a :href="lien(b)">{{ b.titre }}</a></h3>
          <p class="aide">{{ nomOutil(b.outil) }}, {{ nomDe(b.auteur_id) || 'auteur inconnu' }}, {{ depuis(b.modifie_le) }}</p>
          <p v-if="b.reste">Il reste : {{ b.reste }}</p>
        </div>
        <GestionRappel :compte="nomDe(b.auteur_id) ? b.auteur_id : null" :objet="b.id" :texte="message(b)" />
      </article>
    </section>
  </div>
</template>

<style scoped>
.a-traiter, section { display: grid; gap: 14px; }
.a-traiter { gap: 40px; }
.intro { margin-top: -8px; color: var(--texte-doux); }
.vide { padding: 16px 20px; border: 1.5px dashed var(--bordure); border-radius: var(--rayon); }
.files { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 240px), 1fr)); }
.files a { display: flex; align-items: center; gap: 14px; height: 100%; min-height: 72px; padding: 12px 18px; background: #fff; color: inherit; text-decoration: none; }
.files a:hover span { text-decoration: underline; }
.files strong { font-family: var(--police-titres); font-size: 2rem; }
.files small { display: block; color: var(--texte-doux); }
.brouillon { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 24px; padding: 16px 20px; background: #fff; }
.brouillon > div:first-child { flex: 1 1 300px; min-width: 0; }
h3 { margin: 0; font-size: 1.2rem; overflow-wrap: anywhere; }
h3 a { color: inherit; }
.alerte { margin: 0; }
.alerte-attente { background: var(--sable); }
</style>
