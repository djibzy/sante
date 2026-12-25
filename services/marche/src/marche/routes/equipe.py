"""L'équipe du marché : accepter et vérifier les boutiques, retirer un produit, Bibou."""

from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from marche import bibou
from marche.commandes import ANNULEE_PAR_LE_CLIENT, PARTS, maintenant
from marche.messager import ecrire
from marche.models import (
    EN_COURS,
    Boutique,
    Commande,
    JournalAudit,
    Produit,
    Signalement,
    SousCommande,
    StatutBoutique,
    StatutCommande,
)
from marche.referentiel import est_douteux
from marche.routes import EQUIPE, adresse_ip, introuvable, parametres
from marche.schemas import (
    BilanBibou,
    BoutiqueEquipe,
    CommandeEquipe,
    CommandeOubliee,
    Controle,
    DecisionBoutique,
    LigneTableau,
    PartVue,
    ProduitEquipe,
    ProduitVendeur,
    Retrait,
    Tableau,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["équipe"])


@routeur.get("/boutiques", summary="Toutes les boutiques, les demandes d'abord")
async def boutiques(
    _: Principal = Depends(EQUIPE), session: AsyncSession = Depends(session_db)
) -> list[BoutiqueEquipe]:
    lignes = await session.execute(
        select(Boutique, func.count(Produit.id))
        .outerjoin(Produit, Produit.boutique_id == Boutique.id)
        .group_by(Boutique.id)
        .order_by((Boutique.statut == StatutBoutique.EN_ATTENTE).desc(), Boutique.cree_le.desc())
    )
    return [
        BoutiqueEquipe.model_validate(b).model_copy(update={"nombre_produits": n})
        for b, n in lignes.all()
    ]


@routeur.post("/boutiques/{boutique_id}/decision", summary="Ouvrir, suspendre ou refuser")
async def decider(
    boutique_id: UUID,
    decision: DecisionBoutique,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> BoutiqueEquipe:
    boutique = await session.get(Boutique, boutique_id, with_for_update=True)
    if boutique is None:
        raise introuvable("Boutique")
    if boutique.statut == StatutBoutique.FERMEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Fermée par son vendeur : elle ne rouvre pas")
    ouverte = decision.statut == StatutBoutique.OUVERTE
    if ouverte and not (boutique.livre or boutique.retrait):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette boutique ne propose ni livraison ni retrait"
        )
    if ouverte and not boutique.telephone:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Donnez d'abord un numéro à cette boutique : les clients doivent pouvoir l'appeler",
        )
    if not ouverte and len(decision.motif) < 3:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites au vendeur pourquoi")
    nouveau = boutique.statut != decision.statut
    boutique.statut = decision.statut
    boutique.est_verifiee = ouverte and decision.est_verifiee
    boutique.motif = "" if ouverte else decision.motif
    journaliser(
        session,
        JournalAudit,
        action="boutique.decidee",
        acteur_id=principal.id,
        objet_type="boutique",
        objet_id=boutique.id,
        details=decision.model_dump(),
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    if nouveau:
        p = parametres(request)
        texte = (
            f"Votre boutique {boutique.nom} est ouverte. Ajoutez vos produits : "
            if ouverte
            else f"Votre boutique {boutique.nom} n'est pas en vente : {boutique.motif}. "
        )
        taches.add_task(ecrire, p, boutique.proprietaire_id, f"{texte}{p.url_publique}/vendeur")
    return BoutiqueEquipe.model_validate(boutique)


@routeur.put("/boutiques/{boutique_id}/controle", summary="Noter ce que l'équipe a vérifié")
async def controler(
    boutique_id: UUID,
    controle: Controle,
    request: Request,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> BoutiqueEquipe:
    """Le nom de la personne qui enregistre est repris si aucun n'est donné. Arrêter la relecture
    met en vente ce qui attendait, sauf un produit douteux."""
    boutique = await session.get(Boutique, boutique_id, with_for_update=True)
    if boutique is None or boutique.statut == StatutBoutique.FERMEE:
        raise introuvable("Boutique")
    valeurs = controle.model_dump()
    if not controle.controlee_par and (controle.rccm or controle.visitee_le):
        valeurs["controlee_par"] = principal.nom[:120]
    if boutique.relecture and not controle.relecture:
        attente = await session.scalars(
            select(Produit)
            .where(Produit.boutique_id == boutique_id, Produit.est_relu.is_(False))
            .with_for_update()
        )
        for produit in attente:
            produit.est_relu = not est_douteux(produit.nom, produit.description)
    for champ, valeur in valeurs.items():
        setattr(boutique, champ, valeur)
    journaliser(
        session,
        JournalAudit,
        action="boutique.controlee",
        acteur_id=principal.id,
        objet_type="boutique",
        objet_id=boutique.id,
        details=controle.model_dump(mode="json"),
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return BoutiqueEquipe.model_validate(boutique)


def _vue(produit: Produit, signalements: dict[str, int] | None = None) -> ProduitEquipe:
    return ProduitEquipe(
        **ProduitVendeur.model_validate(produit).model_dump(),
        boutique_nom=produit.boutique.nom,
        cree_le=produit.cree_le,
        douteux=est_douteux(produit.nom, produit.description),
        signalements=signalements or {},
    )


@routeur.get("/produits", summary="Produits signalés, à relire, puis les derniers ajoutés")
async def produits(
    _: Principal = Depends(EQUIPE), session: AsyncSession = Depends(session_db)
) -> list[ProduitEquipe]:
    signale = exists().where(Signalement.produit_id == Produit.id, Signalement.traite_le.is_(None))
    a_relire = Produit.est_relu.is_(False) & (Produit.motif_retrait == "") & (Produit.photo != "")
    lignes = list(
        await session.scalars(
            select(Produit)
            .join(Produit.boutique)
            .options(contains_eager(Produit.boutique))
            .where(Produit.reference_source.is_(None) | signale)
            .order_by(signale.desc(), a_relire.desc(), Produit.modifie_le.desc(), Produit.id)
            .limit(200)
        )
    )
    motifs: dict[UUID, dict[str, int]] = {}
    for produit_id, motif, nombre in await session.execute(
        select(Signalement.produit_id, Signalement.motif, func.count())
        .where(Signalement.traite_le.is_(None), Signalement.produit_id.in_([p.id for p in lignes]))
        .group_by(Signalement.produit_id, Signalement.motif)
    ):
        motifs.setdefault(produit_id, {})[motif] = nombre
    return [_vue(p, motifs.get(p.id)) for p in lignes]


async def _regarde(session: AsyncSession, produit: Produit) -> None:
    """L'équipe a tranché : les signalements en attente sont traités."""
    await session.execute(
        update(Signalement)
        .where(Signalement.produit_id == produit.id, Signalement.traite_le.is_(None))
        .values(traite_le=maintenant())
        .execution_options(synchronize_session=False)
    )


async def _a_traiter(session: AsyncSession, produit_id: UUID) -> Produit:
    produit: Produit | None = await session.scalar(
        select(Produit)
        .join(Produit.boutique)
        .options(contains_eager(Produit.boutique))
        .where(Produit.id == produit_id)
        .with_for_update(of=Produit)
    )
    if produit is None:
        raise introuvable("Produit")
    return produit


@routeur.post("/produits/{produit_id}/relecture", summary="Produit relu : il peut se vendre")
async def accepter(
    produit_id: UUID,
    request: Request,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> ProduitEquipe:
    produit = await _a_traiter(session, produit_id)
    produit.est_relu = True
    await _regarde(session, produit)
    journaliser(
        session,
        JournalAudit,
        action="produit.relu",
        acteur_id=principal.id,
        objet_type="produit",
        objet_id=produit.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return _vue(produit)


@routeur.post("/produits/{produit_id}/retrait", summary="Retirer un produit, ou le remettre")
async def retirer(
    produit_id: UUID,
    retrait: Retrait,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> ProduitEquipe:
    produit = await _a_traiter(session, produit_id)
    produit.motif_retrait = retrait.motif
    produit.est_relu = produit.est_relu or not retrait.motif
    await _regarde(session, produit)
    journaliser(
        session,
        JournalAudit,
        action="produit.retire" if retrait.motif else "produit.remis_en_vente",
        acteur_id=principal.id,
        objet_type="produit",
        objet_id=produit.id,
        details={"motif": retrait.motif},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    if retrait.motif:
        texte = f"« {produit.nom} » a été retiré de la vente : {retrait.motif}"
        taches.add_task(ecrire, parametres(request), produit.boutique.proprietaire_id, texte)
    return _vue(produit)


@routeur.get("/commandes/{reference}", summary="Une commande par sa référence, pour aider")
async def commande(
    reference: str,
    request: Request,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> CommandeEquipe:
    """Elle montre les coordonnées du client : chaque ouverture est journalisée."""
    trouvee = await session.scalar(
        select(Commande).options(*PARTS).where(Commande.reference == reference.strip().upper())
    )
    if trouvee is None:
        raise introuvable("Commande")
    vue = CommandeEquipe(
        reference=trouvee.reference,
        cree_le=trouvee.cree_le,
        nom=trouvee.nom,
        telephone=trouvee.telephone,
        adresse=trouvee.adresse,
        paiement=trouvee.paiement,
        parts=[PartVue.model_validate(p) for p in trouvee.parts],
    )
    journaliser(
        session,
        JournalAudit,
        action="commande.consultee",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=trouvee.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return vue


@routeur.get("/tableau", summary="L'activité du marché, boutique par boutique")
async def tableau(
    request: Request,
    jours: int = Query(default=30, ge=1, le=366),
    _: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> Tableau:
    depuis = maintenant() - timedelta(days=jours)
    nombre, statut = func.count(SousCommande.id), SousCommande.statut
    annulee = statut == StatutCommande.ANNULEE
    remise = statut == StatutCommande.REMISE
    lignes = await session.execute(
        select(
            Boutique,
            nombre,
            nombre.filter(statut.in_(EN_COURS)),
            nombre.filter(remise),
            nombre.filter(annulee),
            nombre.filter(annulee, SousCommande.motif == ANNULEE_PAR_LE_CLIENT),
            func.coalesce(func.sum(SousCommande.total_produits).filter(remise), 0),
        )
        .outerjoin(
            SousCommande,
            (SousCommande.boutique_id == Boutique.id) & (SousCommande.cree_le >= depuis),
        )
        .where((Boutique.statut == StatutBoutique.OUVERTE) | SousCommande.id.is_not(None))
        .group_by(Boutique.id)
        .order_by(nombre.desc(), Boutique.nom)
    )
    oubliees = await session.execute(
        select(Commande.reference, Boutique.nom, Boutique.telephone, SousCommande.cree_le)
        .join(SousCommande.commande)
        .join(SousCommande.boutique)
        .where(
            statut == StatutCommande.RECUE,
            SousCommande.cree_le
            < maintenant() - timedelta(hours=parametres(request).rappel_heures),
        )
        .order_by(SousCommande.cree_le)
        .limit(50)
    )
    return Tableau(
        jours=jours,
        commandes=await session.scalar(
            select(func.count()).select_from(Commande).where(Commande.cree_le >= depuis)
        )
        or 0,
        boutiques=[
            LigneTableau(
                boutique_id=b.id,
                nom=b.nom,
                commandes=toutes,
                en_cours=en_cours,
                remises=remises,
                annulees=annulees,
                annulees_client=par_client,
                montant=int(montant),
                note=b.note,
            )
            for b, toutes, en_cours, remises, annulees, par_client, montant in lignes
        ],
        oubliees=[
            CommandeOubliee(
                reference=ref, boutique_nom=nom, boutique_telephone=telephone, cree_le=cree_le
            )
            for ref, nom, telephone, cree_le in oubliees
        ],
    )


@routeur.post("/bibou", summary="Relire maintenant le catalogue de Bibou")
async def relire_bibou(
    request: Request,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> BilanBibou:
    p = parametres(request)
    if not p.url_bibou:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Bibou n'est pas relié au marché")
    try:
        bilan = await bibou.synchroniser(session, p, principal.id)
    except bibou.BibouInjoignable as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Bibou ne répond pas : réessayez"
        ) from exc
    journaliser(
        session,
        JournalAudit,
        action="bibou.relu",
        acteur_id=principal.id,
        details=bilan.model_dump(),
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return bilan
