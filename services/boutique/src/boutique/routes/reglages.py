"""Réglages de la boutique, réservés au propriétaire : le numéro WhatsApp affiché partout
(en-tête, accueil, pied de page, fiches), les réseaux sociaux (``boutique.reseaux``), les
règles de vente (livraison offerte, échanges ;
``boutique.reglages_vente``) et le catalogue d'essai du mode aperçu (``boutique.apercu``) ; le
prix des logos se règle dans ``routes.logos``.

Tant que le propriétaire n'a rien réglé, l'interface garde le numéro de sa configuration
(``NUXT_PUBLIC_WHATSAPP``) : ce réglage ne fait que le remplacer.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import articles_du_kit, catalogue_essai, messages_vocaux, reglages_vente
from boutique import coordonnees as lieu
from boutique import reseaux as liens_reseaux
from boutique.equipe.autorisations import exiger_proprietaire
from boutique.messages_vocaux import Place
from boutique.models import JournalAudit, Produit, ReglageBoutique
from boutique.promotions import parrainage
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1", tags=["réglages"])
WHATSAPP = "whatsapp"


class Reglages(BaseModel):
    whatsapp: str | None = Field(
        description="Numéro WhatsApp, chiffres seuls avec l'indicatif (22376000000) ; vide : "
        "celui de la configuration"
    )
    livraison_offerte_des: int | None = Field(
        None, description="Livraison offerte à partir de ce montant d'articles (FCFA) ; vide : non"
    )
    echange_jours: int | None = Field(
        None,
        description="Jours pour échanger un article non personnalisé ; 0 : pas d'échange ; "
        "vide : règle pas encore fixée",
    )
    reseaux: liens_reseaux.Reseaux = Field(
        default_factory=liens_reseaux.Reseaux,
        description="Pages de la boutique sur les réseaux sociaux",
    )
    coordonnees: lieu.Coordonnees = Field(
        default_factory=lieu.Coordonnees, description="Adresse, horaires et itinéraire"
    )
    messages_vocaux: dict[Place, str] = Field(
        {}, description="Messages vocaux enregistrés par l'équipe : adresse du son, par place"
    )
    parrainage_pourcent: int | None = Field(
        None, description="Réduction du parrainage, pour chacun ; vide : pas de parrainage"
    )


class NouveauxReglages(BaseModel):
    whatsapp: str | None = Field(
        None,
        max_length=30,
        description="« 76 00 00 00 » ou « +223 76 00 00 00 » ; vide : "
        "revenir au numéro de la configuration",
    )


async def _lire(session: AsyncSession) -> Reglages:
    reglage = await session.get(ReglageBoutique, WHATSAPP)
    e164 = reglage.valeur if reglage else None
    vente = await reglages_vente.lire(session)
    return Reglages(
        whatsapp=e164.removeprefix("+") if e164 else None,
        livraison_offerte_des=vente.livraison_offerte_des,
        echange_jours=vente.echange_jours,
        reseaux=await liens_reseaux.lire(session),
        coordonnees=await lieu.lire(session),
        messages_vocaux=await messages_vocaux.lire(session),
        parrainage_pourcent=await parrainage.pourcent(session),
    )


@routeur.get(
    "/reglages", summary="Réglages publics de la boutique (WhatsApp, livraison offerte, échanges)"
)
async def lire(session: AsyncSession = Depends(session_db)) -> Reglages:
    return await _lire(session)


@routeur.put("/admin/reglages", summary="Changer le numéro WhatsApp (propriétaire)")
async def regler(
    donnees: NouveauxReglages,
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> Reglages:
    brut = (donnees.whatsapp or "").strip()
    try:
        numero = normaliser_telephone(brut) if brut else None
    except NumeroInvalide as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Numéro WhatsApp invalide : écrivez-le comme « 76 00 00 00 » ou avec l'indicatif",
        ) from exc
    reglage = await session.get(ReglageBoutique, WHATSAPP, with_for_update=True)
    avant = reglage.valeur if reglage else None
    if reglage is None:
        session.add(ReglageBoutique(cle=WHATSAPP, valeur=numero))
    else:
        reglage.valeur = numero
    journaliser(
        session,
        JournalAudit,
        action="reglages.whatsapp",
        acteur_id=principal.id,
        objet_type="boutique",
        details={"avant": avant, "apres": numero},
    )
    await session.commit()
    return await _lire(session)


@routeur.put(
    "/admin/reglages/vente",
    summary="Livraison offerte et délai d'échange (propriétaire)",
)
async def regler_vente(
    donnees: reglages_vente.ReglagesVente,
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> Reglages:
    avant = await reglages_vente.ecrire(session, donnees)
    journaliser(
        session,
        JournalAudit,
        action="reglages.vente",
        acteur_id=principal.id,
        objet_type="boutique",
        details={"avant": avant.model_dump(), "apres": donnees.model_dump()},
    )
    await session.commit()
    return await _lire(session)


@routeur.put("/admin/reglages/reseaux", summary="Liens des réseaux sociaux (propriétaire)")
async def regler_reseaux(
    donnees: liens_reseaux.Reseaux,
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> Reglages:
    try:
        avant = await liens_reseaux.ecrire(session, donnees)
    except liens_reseaux.AdresseRefusee as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    journaliser(
        session,
        JournalAudit,
        action="reglages.reseaux",
        acteur_id=principal.id,
        objet_type="boutique",
        details={
            "avant": avant.model_dump(),
            "apres": (await liens_reseaux.lire(session)).model_dump(),
        },
    )
    await session.commit()
    return await _lire(session)


@routeur.put(
    "/admin/reglages/coordonnees", summary="Adresse, horaires et itinéraire (propriétaire)"
)
async def regler_coordonnees(
    donnees: lieu.Coordonnees,
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> Reglages:
    try:
        avant = await lieu.ecrire(session, donnees)
    except lieu.LienRefuse as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    apres = await lieu.lire(session)
    journaliser(
        session,
        JournalAudit,
        action="reglages.coordonnees",
        acteur_id=principal.id,
        objet_type="boutique",
        details={"avant": avant.model_dump(), "apres": apres.model_dump()},
    )
    await session.commit()
    return await _lire(session)


class CatalogueEssai(BaseModel):
    nombre_produits: int = Field(description="Produits d'essai, vus en mode aperçu seulement")
    disponibles: int = Field(description="Produits du catalogue d'essai livré avec la boutique")
    rayons_absents: list[str] = Field(
        [], description="Rayons manquants dans la boutique : leurs produits n'ont pas été ajoutés"
    )


@routeur.get("/admin/essai", summary="Catalogue d'essai : nombre de produits (propriétaire)")
async def lire_essai(
    _: Principal = Depends(exiger_proprietaire), session: AsyncSession = Depends(session_db)
) -> CatalogueEssai:
    return CatalogueEssai(
        nombre_produits=await catalogue_essai.nombre(session),
        disponibles=len(catalogue_essai.PRODUITS),
    )


@routeur.post("/admin/essai", summary="Charger le catalogue d'essai (propriétaire)")
async def charger_essai(
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> CatalogueEssai:
    ajoutes, absents = await catalogue_essai.charger(session)
    journaliser(
        session,
        JournalAudit,
        action="essai.charge",
        acteur_id=principal.id,
        objet_type="boutique",
        details={"ajoutes": ajoutes, "rayons_absents": absents},
    )
    await session.commit()
    return CatalogueEssai(
        nombre_produits=await catalogue_essai.nombre(session),
        disponibles=len(catalogue_essai.PRODUITS),
        rayons_absents=absents,
    )


@routeur.delete("/admin/essai", summary="Effacer tous les produits d'essai (propriétaire)")
async def effacer_essai(
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> CatalogueEssai:
    retires = await catalogue_essai.effacer(session)
    journaliser(
        session,
        JournalAudit,
        action="essai.efface",
        acteur_id=principal.id,
        objet_type="boutique",
        details={"retires": retires},
    )
    await session.commit()
    return CatalogueEssai(nombre_produits=0, disponibles=len(catalogue_essai.PRODUITS))


class ArticlesDuKit(BaseModel):
    """Articles dessinés dans les outils : fiches à préparer, et fiches cachées à publier."""

    a_preparer: int = Field(description="Fiches qui manquent encore au catalogue")
    a_publier: int = Field(description="Fiches prêtes, vues en mode aperçu seulement")
    a_verifier: int = Field(description="Parmi elles, celles à faire vérifier avant de publier")


async def _articles_du_kit(session: AsyncSession) -> ArticlesDuKit:
    caches = and_(Produit.a_publier, Produit.est_actif.is_(False))
    prets, a_verifier = (
        await session.execute(
            select(
                func.count().filter(caches),
                func.count().filter(caches, Produit.a_verifier.is_not(None)),
            ).select_from(Produit)
        )
    ).one()
    return ArticlesDuKit(
        a_preparer=len(await articles_du_kit.a_preparer(session)),
        a_publier=prets,
        a_verifier=a_verifier,
    )


@routeur.get("/admin/articles-du-kit", summary="Articles des outils : état (propriétaire)")
async def lire_articles_du_kit(
    _: Principal = Depends(exiger_proprietaire), session: AsyncSession = Depends(session_db)
) -> ArticlesDuKit:
    return await _articles_du_kit(session)


@routeur.post(
    "/admin/articles-du-kit", summary="Préparer les fiches des outils, cachées (propriétaire)"
)
async def preparer_articles_du_kit(
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> ArticlesDuKit:
    ajoutes = await articles_du_kit.preparer(session)
    journaliser(
        session,
        JournalAudit,
        action="articles_du_kit.prepares",
        acteur_id=principal.id,
        objet_type="boutique",
        details={"ajoutes": ajoutes},
    )
    await session.commit()
    return await _articles_du_kit(session)
