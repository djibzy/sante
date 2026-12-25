"""Le vendeur : demander une boutique, la tenir à jour, ses produits, ses commandes.

L'équipe du marché entre dans toutes les boutiques ; l'équipe de Bibou, dans celle de Bibou. La
boutique d'un autre est « introuvable »."""

import csv
import io
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from marche import commandes, photos
from marche.config import ROLE_ADMIN_BIBOU, ROLE_ADMIN_MARCHE
from marche.messager import ecrire, ecrire_equipe
from marche.models import (
    EN_COURS,
    Boutique,
    JournalAudit,
    Ligne,
    ModeRemise,
    Produit,
    SourceBoutique,
    SousCommande,
    StatutBoutique,
    StatutCommande,
)
from marche.referentiel import CATEGORIES, est_douteux, nomme_un_medicament, sans_accents, slug
from marche.routes import adresse_ip, introuvable, parametres
from marche.schemas import (
    BilanImport,
    BoutiqueVendeur,
    ChangementStatut,
    CommandeVendeur,
    LigneVue,
    ModificationBoutique,
    NouvelleBoutique,
    ProduitVendeur,
    ProduitVendu,
    SaisieProduit,
    Ventes,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis, refus_second_code, second_code_manquant

routeur = APIRouter(prefix="/api/v1/vendeur", tags=["vendeur"])
LIGNES_CSV_MAX = 500
COORDONNEES = timedelta(days=30)
PAS_DE_MEDICAMENT = (
    "Les médicaments ne se vendent pas en ligne : la loi les réserve au comptoir des pharmacies"
)


async def _tenue(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    identifiant: UUID,
    *,
    verrou: bool = False,
) -> Boutique:
    boutique = await session.get(Boutique, identifiant, with_for_update=verrou)
    if boutique is None:
        raise introuvable("Boutique")
    if boutique.proprietaire_id == principal.id:
        return boutique
    if principal.a_role(ROLE_ADMIN_MARCHE) or (
        boutique.source == SourceBoutique.BIBOU and principal.a_role(ROLE_ADMIN_BIBOU)
    ):
        if second_code_manquant(request, principal):
            raise refus_second_code()
        return boutique
    raise introuvable("Boutique")


def _tracer(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    action: str,
    objet: Boutique | Produit | SousCommande,
    **details: object,
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type=type(objet).__name__.lower(),
        objet_id=objet.id,
        details=details,
        adresse_ip=adresse_ip(request),
    )


# --- La boutique ------------------------------------------------------------------------------


@routeur.get("/boutiques", summary="Les boutiques que ce compte tient")
async def les_miennes(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[BoutiqueVendeur]:
    condition = Boutique.proprietaire_id == principal.id
    if principal.a_role(ROLE_ADMIN_BIBOU):
        condition = condition | (Boutique.source == SourceBoutique.BIBOU)
    boutiques = list(
        await session.scalars(select(Boutique).where(condition).order_by(Boutique.cree_le))
    )
    lignes = await session.execute(
        select(SousCommande.boutique_id, func.count())
        .where(
            SousCommande.boutique_id.in_([b.id for b in boutiques]),
            SousCommande.statut == StatutCommande.RECUE,
        )
        .group_by(SousCommande.boutique_id)
    )
    nombres: dict[UUID, int] = {b: n for b, n in lignes.all()}
    return [
        BoutiqueVendeur.model_validate(b).model_copy(update={"a_preparer": nombres.get(b.id, 0)})
        for b in boutiques
    ]


@routeur.post(
    "/boutiques", status_code=status.HTTP_201_CREATED, summary="Demander à ouvrir une boutique"
)
async def demander(
    demande: NouvelleBoutique,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> BoutiqueVendeur:
    if not demande.accepte_regles:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Lisez et acceptez les règles de vente"
        )
    deja = await session.scalar(
        select(func.count())
        .select_from(Boutique)
        .where(Boutique.proprietaire_id == principal.id, Boutique.source == SourceBoutique.VENDEUR)
    )
    if (deja or 0) >= parametres(request).boutiques_par_compte:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ce compte a déjà toutes ses boutiques")
    base, libre, suite = slug(demande.nom), slug(demande.nom), 1
    while await session.scalar(select(Boutique.id).where(Boutique.slug == libre)):
        suite += 1
        libre = f"{base}-{suite}"
    boutique = Boutique(
        **demande.model_dump(exclude={"accepte_regles"}),
        slug=libre,
        statut=StatutBoutique.EN_ATTENTE,
        proprietaire_id=principal.id,
    )
    session.add(boutique)
    await session.flush()
    _tracer(session, request, principal, "boutique.demandee", boutique)
    await session.commit()
    p = parametres(request)
    texte = (
        f"Nouvelle boutique à vérifier : {boutique.nom}, {boutique.quartier}. "
        f"{p.url_publique}/equipe"
    )
    taches.add_task(ecrire_equipe, p, texte)
    return BoutiqueVendeur.model_validate(boutique)


@routeur.put("/boutiques/{boutique_id}", summary="Modifier la fiche, mettre en pause")
async def modifier(
    boutique_id: UUID,
    saisie: ModificationBoutique,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> BoutiqueVendeur:
    boutique = await _tenue(session, request, principal, boutique_id, verrou=True)
    if boutique.est_verifiee and (saisie.nom, saisie.type) != (boutique.nom, boutique.type):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Boutique vérifiée : le nom et le type ne changent qu'avec l'équipe",
        )
    for champ, valeur in saisie.model_dump().items():
        setattr(boutique, champ, valeur)
    _tracer(session, request, principal, "boutique.modifiee", boutique)
    await session.commit()
    return BoutiqueVendeur.model_validate(boutique)


@routeur.post("/boutiques/{boutique_id}/photo", summary="Photo de la boutique")
async def photo_boutique(
    boutique_id: UUID,
    fichier: UploadFile,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> BoutiqueVendeur:
    boutique = await _tenue(session, request, principal, boutique_id, verrou=True)
    p = parametres(request)
    ancienne, boutique.photo = boutique.photo, await photos.recevoir(fichier, p)
    _tracer(session, request, principal, "boutique.photo", boutique)
    await session.commit()
    photos.supprimer(ancienne, p)
    return BoutiqueVendeur.model_validate(boutique)


# --- Les produits -----------------------------------------------------------------------------


def _verifier(saisie: SaisieProduit) -> None:
    if nomme_un_medicament(saisie.nom, saisie.description):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, PAS_DE_MEDICAMENT)


def _champs(saisie: SaisieProduit, anciens: list[dict[str, Any]]) -> dict[str, Any]:
    """Ce qui s'enregistre d'une saisie. Avec des tailles ou des couleurs, le prix affiché est le
    plus bas et le stock se compte par choix. Une clé déjà connue est gardée : les paniers et les
    commandes la citent."""
    champs = saisie.model_dump(exclude={"choix"})
    connues = {c["cle"] for c in anciens}
    choix = [
        {
            "cle": c.cle if c.cle in connues else secrets.token_hex(4),
            "libelle": c.libelle,
            "prix": c.prix,
            "stock": c.stock,
            "disponible": True,
        }
        for c in saisie.choix
    ]
    if choix:
        champs |= {"prix": min(c.prix for c in saisie.choix), "stock": None}
    return champs | {"choix": choix}


def _se_vend_sans_relecture(boutique: Boutique, nom: str, description: str) -> bool:
    return not boutique.relecture and not est_douteux(nom, description)


async def _annoncer_relecture(
    session: AsyncSession, request: Request, taches: BackgroundTasks, produit: Produit
) -> None:
    """Un message à l'équipe quand une boutique a un premier produit à relire, pas un par
    produit. À appeler avant l'enregistrement."""
    if produit.est_relu or not produit.photo or produit.motif_retrait:
        return
    autres = await session.scalar(
        select(func.count())
        .select_from(Produit)
        .where(
            Produit.boutique_id == produit.boutique_id,
            Produit.id != produit.id,
            Produit.est_relu.is_(False),
            Produit.photo != "",
            Produit.motif_retrait == "",
        )
    )
    if not autres:
        boutique = await session.get_one(Boutique, produit.boutique_id)
        p = parametres(request)
        texte = f"{boutique.nom} a des produits à relire avant la vente. {p.url_publique}/equipe"
        taches.add_task(ecrire_equipe, p, texte)


def _refuser_bibou(boutique: Boutique) -> None:
    if boutique.source == SourceBoutique.BIBOU:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Ce produit se modifie dans Bibou : son catalogue est repris ici",
        )


async def _produit(
    session: AsyncSession, request: Request, principal: Principal, identifiant: UUID
) -> tuple[Produit, Boutique]:
    produit = await session.get(Produit, identifiant, with_for_update=True)
    if produit is None:
        raise introuvable("Produit")
    try:
        return produit, await _tenue(session, request, principal, produit.boutique_id)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            raise introuvable("Produit") from exc
        raise


@routeur.get("/boutiques/{boutique_id}/produits", summary="Tous les produits de la boutique")
async def produits(
    boutique_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[ProduitVendeur]:
    await _tenue(session, request, principal, boutique_id)
    lignes = await session.scalars(
        select(Produit).where(Produit.boutique_id == boutique_id).order_by(Produit.nom, Produit.id)
    )
    return [ProduitVendeur.model_validate(p) for p in lignes]


@routeur.post(
    "/boutiques/{boutique_id}/produits",
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un produit",
)
async def ajouter(
    boutique_id: UUID,
    saisie: SaisieProduit,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ProduitVendeur:
    boutique = await _tenue(session, request, principal, boutique_id)
    _refuser_bibou(boutique)
    _verifier(saisie)
    produit = Produit(
        **_champs(saisie, []),
        boutique_id=boutique.id,
        est_relu=_se_vend_sans_relecture(boutique, saisie.nom, saisie.description),
    )
    session.add(produit)
    await session.flush()
    _tracer(session, request, principal, "produit.ajoute", produit)
    await session.commit()
    return ProduitVendeur.model_validate(produit)


@routeur.put("/produits/{produit_id}", summary="Modifier un produit")
async def modifier_produit(
    produit_id: UUID,
    saisie: SaisieProduit,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ProduitVendeur:
    produit, boutique = await _produit(session, request, principal, produit_id)
    if boutique.source == SourceBoutique.BIBOU:
        produit.est_visible = saisie.est_visible  # le reste vient de Bibou
    else:
        _verifier(saisie)
        if (saisie.nom, saisie.description) != (produit.nom, produit.description):
            produit.est_relu = _se_vend_sans_relecture(boutique, saisie.nom, saisie.description)
        for champ, valeur in _champs(saisie, produit.choix).items():
            setattr(produit, champ, valeur)
        await _annoncer_relecture(session, request, taches, produit)
    _tracer(session, request, principal, "produit.modifie", produit)
    await session.commit()
    return ProduitVendeur.model_validate(produit)


@routeur.post("/produits/{produit_id}/photo", summary="Photo du produit")
async def photo_produit(
    produit_id: UUID,
    fichier: UploadFile,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ProduitVendeur:
    produit, boutique = await _produit(session, request, principal, produit_id)
    _refuser_bibou(boutique)
    p = parametres(request)
    ancienne, produit.photo = produit.photo, await photos.recevoir(fichier, p)
    if ancienne:  # une autre photo peut montrer un autre produit
        produit.est_relu = _se_vend_sans_relecture(boutique, produit.nom, produit.description)
    await _annoncer_relecture(session, request, taches, produit)
    _tracer(session, request, principal, "produit.photo", produit)
    await session.commit()
    photos.supprimer(ancienne, p)
    return ProduitVendeur.model_validate(produit)


@routeur.delete(
    "/produits/{produit_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un produit"
)
async def supprimer_produit(
    produit_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> None:
    produit, boutique = await _produit(session, request, principal, produit_id)
    _refuser_bibou(boutique)
    if produit.motif_retrait:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Produit retiré par l'équipe : il reste dans votre liste"
        )
    _tracer(session, request, principal, "produit.supprime", produit, nom=produit.nom)
    await session.delete(produit)
    await session.commit()
    photos.supprimer(produit.photo, parametres(request))


def _lire_csv(contenu: bytes) -> list[dict[str, str]]:
    """Colonnes : nom, prix, stock, rayon, description. Séparateur « ; » ou « , »."""
    try:
        texte = contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = contenu.decode("cp1252", errors="replace")  # Excel en français
    premiere = texte.partition("\n")[0]
    lecteur = csv.DictReader(io.StringIO(texte), delimiter=";" if ";" in premiere else ",")
    colonnes = {sans_accents(c or "").strip(): c for c in lecteur.fieldnames or []}
    if not {"nom", "prix", "rayon"} <= set(colonnes):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "La première ligne doit nommer les colonnes : nom ; prix ; stock ; rayon ; description",
        )
    return [
        {nom: str(ligne.get(origine) or "").strip() for nom, origine in colonnes.items()}
        for ligne in lecteur
    ]


def _saisie_csv(ligne: dict[str, str]) -> SaisieProduit:
    rayons = {sans_accents(nom): cle for cle, nom in CATEGORIES.items()}

    def nombre(texte: str) -> str:
        return "".join(c for c in texte.upper().removesuffix("FCFA").removesuffix("F") if c != " ")

    rayon = sans_accents(ligne["rayon"])
    return SaisieProduit.model_validate(
        {
            "nom": ligne["nom"],
            "prix": nombre(ligne["prix"]).replace("\u00a0", "").replace("\u202f", ""),
            "stock": nombre(ligne.get("stock", "")) or None,
            "categorie": rayons.get(rayon, rayon),
            "description": ligne.get("description", ""),
        }
    )


@routeur.post("/boutiques/{boutique_id}/import", summary="Importer un tableau de produits (CSV)")
async def importer(
    boutique_id: UUID,
    fichier: UploadFile,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> BilanImport:
    """Un nom déjà présent est mis à jour (prix, stock, rayon) ; les lignes fausses sont dites,
    les autres entrent."""
    boutique = await _tenue(session, request, principal, boutique_id, verrou=True)
    _refuser_bibou(boutique)
    contenu = await fichier.read(1_000_001)
    if len(contenu) > 1_000_000:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Fichier trop lourd : 1 Mo au plus")
    lignes = _lire_csv(contenu)
    if len(lignes) > LIGNES_CSV_MAX:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"{LIGNES_CSV_MAX} produits au plus par fichier"
        )
    connus = {
        sans_accents(p.nom): p
        for p in await session.scalars(
            select(Produit).where(Produit.boutique_id == boutique.id).with_for_update()
        )
    }
    bilan = BilanImport(crees=0, modifies=0, erreurs=[])
    champs = {"prix": "prix", "stock": "stock", "categorie": "rayon", "nom": "nom"}
    for numero, ligne in enumerate(lignes, start=2):
        if not any(ligne.values()):
            continue
        try:
            saisie = _saisie_csv(ligne)
        except ValidationError as exc:
            faux = sorted({champs.get(str(e["loc"][0]), str(e["loc"][0])) for e in exc.errors()})
            bilan.erreurs.append(f"Ligne {numero} : vérifiez {', '.join(faux)}")
            continue
        if nomme_un_medicament(saisie.nom, saisie.description):
            bilan.erreurs.append(f"Ligne {numero} : un médicament ne se vend pas en ligne")
            continue
        cle = sans_accents(saisie.nom)
        if produit := connus.get(cle):
            if produit.choix:
                bilan.erreurs.append(
                    f"Ligne {numero} : « {produit.nom} » a des tailles ou des couleurs, "
                    "modifiez-le sur sa fiche"
                )
                continue
            produit.prix, produit.categorie = saisie.prix, saisie.categorie
            produit.stock = saisie.stock
            if saisie.description and saisie.description != produit.description:
                produit.description = saisie.description
                produit.est_relu = _se_vend_sans_relecture(
                    boutique, produit.nom, produit.description
                )
            bilan.modifies += 1
        else:
            connus[cle] = Produit(
                **_champs(saisie, []),
                boutique_id=boutique.id,
                est_relu=_se_vend_sans_relecture(boutique, saisie.nom, saisie.description),
            )
            session.add(connus[cle])
            bilan.crees += 1
    _tracer(
        session,
        request,
        principal,
        "produits.importes",
        boutique,
        crees=bilan.crees,
        modifies=bilan.modifies,
    )
    await session.commit()
    return bilan


# --- Les commandes ----------------------------------------------------------------------------


def _vue(part: SousCommande) -> CommandeVendeur:
    commande = part.commande
    # Un mois après la fin, le vendeur n'a plus besoin de savoir qui c'était, ni où.
    oubliee = part.close_le is not None and commandes.maintenant() - part.close_le > COORDONNEES
    return CommandeVendeur(
        id=part.id,
        reference=commande.reference,
        statut=StatutCommande(part.statut),
        cree_le=commande.cree_le,
        nom="Client" if oubliee else commande.nom,
        telephone="" if oubliee else commande.telephone,
        mode=ModeRemise(part.mode),
        zone=part.zone,
        # Une adresse ne sert qu'à qui livre.
        adresse="" if oubliee or part.mode != ModeRemise.LIVRAISON else commande.adresse,
        paiement=commande.paiement,
        lignes=[LigneVue.model_validate(x) for x in part.lignes],
        total_produits=part.total_produits,
        frais_livraison=part.frais_livraison,
        motif=part.motif,
    )


@routeur.get("/boutiques/{boutique_id}/commandes", summary="Commandes en cours, ou terminées")
async def lister_commandes(
    boutique_id: UUID,
    request: Request,
    terminees: bool = Query(default=False),
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[CommandeVendeur]:
    await _tenue(session, request, principal, boutique_id)
    en_cours = SousCommande.statut.in_(EN_COURS)
    lignes = await session.scalars(
        select(SousCommande)
        .options(selectinload(SousCommande.commande), selectinload(SousCommande.lignes))
        .where(SousCommande.boutique_id == boutique_id, ~en_cours if terminees else en_cours)
        # À préparer : la plus ancienne d'abord ; terminées : la plus récente.
        .order_by(SousCommande.id.desc() if terminees else SousCommande.id)
        .limit(100 if terminees else 500)
    )
    return [_vue(p) for p in lignes]


@routeur.post("/commandes/{part_id}/statut", summary="Prête, en livraison, remise, ou annulée")
async def changer_statut(
    part_id: UUID,
    changement: ChangementStatut,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> CommandeVendeur:
    part = await commandes.part_verrouillee(session, part_id)
    if part is None:
        raise introuvable("Commande")
    boutique = await _tenue(session, request, principal, part.boutique_id)
    if changement.statut == StatutCommande.ANNULEE and len(changement.motif) < 3:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites au client pourquoi vous annulez"
        )
    await commandes.avancer(session, part, changement.statut, changement.motif)
    _tracer(session, request, principal, f"commande.{changement.statut}", part)
    await session.commit()
    commande, p = part.commande, parametres(request)
    livree = part.mode == ModeRemise.LIVRAISON
    suite = {
        "prete": "est prête, elle sera bientôt livrée"
        if livree
        else "est prête, vous pouvez la retirer",
        "en_livraison": "est en route, gardez votre téléphone près de vous",
        "remise": "vous a été remise. Merci !",
        "annulee": f"est annulée : {changement.motif}",
    }[changement.statut]
    texte = f"{boutique.nom} : votre commande {commande.reference} {suite}. "
    texte = texte.replace("!. ", "! ") + f"{p.url_publique}/suivi/{commande.reference}"
    etat = {
        "prete": "prete",
        "en_livraison": "en route",
        "remise": "remise",
        "annulee": "annulee",
    }[changement.statut]
    # Deux SMS par jour au plus : ils servent à ce que le client doit savoir tout de suite.
    sms = f"Le marche Yasal : commande {commande.reference} {etat}. {p.url_publique}/commandes"
    taches.add_task(
        ecrire, p, commande.compte_id, texte, None if changement.statut == "remise" else sms
    )
    return _vue(part)


@routeur.post(
    "/commandes/{part_id}/lignes/{ligne_id}/retrait",
    summary="Un produit manque : le retirer sans annuler le reste",
)
async def retirer_ligne(
    part_id: UUID,
    ligne_id: UUID,
    request: Request,
    taches: BackgroundTasks,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> CommandeVendeur:
    part = await commandes.part_verrouillee(session, part_id)
    if part is None:
        raise introuvable("Commande")
    boutique = await _tenue(session, request, principal, part.boutique_id)
    ligne = await commandes.retirer_ligne(session, part, ligne_id)
    _tracer(session, request, principal, "commande.produit_retire", part, nom=ligne.nom)
    await session.commit()
    commande, p = part.commande, parametres(request)
    texte = (
        f"{boutique.nom} : « {ligne.nom} » manque dans votre commande {commande.reference}. "
        f"Vous recevrez le reste, pour {part.total_produits + part.frais_livraison} F au lieu de "
        f"{part.total_produits + part.frais_livraison + ligne.prix_unitaire * ligne.quantite} F. "
        f"{p.url_publique}/suivi/{commande.reference}"
    )
    taches.add_task(ecrire, p, commande.compte_id, texte)
    return _vue(part)


# --- Les ventes -------------------------------------------------------------------------------

Mois = Query(
    default="", pattern=r"^(20\d\d-(0[1-9]|1[0-2]))?$", description="2026-12 ; vide : ce mois"
)


def _bornes(mois: str) -> tuple[datetime, datetime]:
    """Du premier jour du mois au premier du suivant, à l'heure de Bamako (UTC)."""
    jour = datetime.strptime(mois, "%Y-%m") if mois else commandes.maintenant()
    debut = datetime(jour.year, jour.month, 1, tzinfo=UTC)
    return debut, (debut + timedelta(days=32)).replace(day=1)


@routeur.get("/boutiques/{boutique_id}/ventes", summary="Ce que la boutique a vendu ce mois")
async def ventes(
    boutique_id: UUID,
    request: Request,
    mois: str = Mois,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Ventes:
    await _tenue(session, request, principal, boutique_id)
    debut, fin = _bornes(mois)
    remises = (
        SousCommande.boutique_id == boutique_id,
        SousCommande.statut == StatutCommande.REMISE,
    )

    async def somme(du: datetime, au: datetime) -> tuple[int, int, int]:
        ligne = await session.execute(
            select(
                func.coalesce(func.sum(SousCommande.total_produits), 0),
                func.count(),
                func.coalesce(func.sum(SousCommande.frais_livraison), 0),
            ).where(*remises, SousCommande.close_le >= du, SousCommande.close_le < au)
        )
        total, nombre, livraison = ligne.one()
        return int(total), nombre, int(livraison)

    total, nombre, livraison = await somme(debut, fin)
    jour = commandes.maintenant().replace(hour=0, minute=0, second=0, microsecond=0)
    annulees = await session.scalar(
        select(func.count())
        .select_from(SousCommande)
        .where(
            SousCommande.boutique_id == boutique_id,
            SousCommande.statut == StatutCommande.ANNULEE,
            SousCommande.close_le >= debut,
            SousCommande.close_le < fin,
        )
    )
    quantite, montant = func.sum(Ligne.quantite), func.sum(Ligne.quantite * Ligne.prix_unitaire)
    meilleurs = await session.execute(
        select(Ligne.nom, quantite, montant)
        .join(SousCommande, SousCommande.id == Ligne.sous_commande_id)
        .where(
            *remises,
            SousCommande.close_le >= debut,
            SousCommande.close_le < fin,
            Ligne.retiree.is_(False),
        )
        .group_by(Ligne.nom)
        .order_by(quantite.desc(), montant.desc(), Ligne.nom)
        .limit(10)
    )
    return Ventes(
        mois=f"{debut:%Y-%m}",
        aujourdhui=(await somme(jour, jour + timedelta(days=1)))[0],
        total=total,
        commandes=nombre,
        livraison=livraison,
        annulees=annulees or 0,
        mois_precedent=(await somme((debut - timedelta(days=1)).replace(day=1), debut))[0],
        produits=[ProduitVendu(nom=n, quantite=int(q), montant=int(m)) for n, q, m in meilleurs],
    )


def _cellule(texte: str) -> str:
    """Un nom qui commence par « = » serait lu par Excel comme une formule."""
    return f"'{texte}" if texte[:1] in "=+-@\t\r" else texte


@routeur.get("/boutiques/{boutique_id}/ventes.csv", summary="Les ventes du mois, pour Excel")
async def ventes_csv(
    boutique_id: UUID,
    request: Request,
    mois: str = Mois,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Une ligne par produit vendu ; aucun nom ni numéro de client."""
    await _tenue(session, request, principal, boutique_id)
    debut, fin = _bornes(mois)
    parts = await session.scalars(
        select(SousCommande)
        .options(selectinload(SousCommande.commande), selectinload(SousCommande.lignes))
        .where(
            SousCommande.boutique_id == boutique_id,
            SousCommande.statut == StatutCommande.REMISE,
            SousCommande.close_le >= debut,
            SousCommande.close_le < fin,
        )
        .order_by(SousCommande.close_le)
    )
    tampon = io.StringIO()
    tableau = csv.writer(tampon, delimiter=";", lineterminator="\r\n")
    tableau.writerow(["date", "commande", "produit", "choix", "quantité", "prix", "montant"])
    for part in parts:
        assert part.close_le is not None
        debut_de_ligne = [f"{part.close_le.astimezone(UTC):%d/%m/%Y}", part.commande.reference]
        for x in part.lignes:
            if not x.retiree:
                tableau.writerow(
                    [
                        *debut_de_ligne,
                        _cellule(x.nom),
                        _cellule(x.choix),
                        x.quantite,
                        x.prix_unitaire,
                        x.prix_unitaire * x.quantite,
                    ]
                )
        if part.frais_livraison:
            frais = part.frais_livraison
            tableau.writerow([*debut_de_ligne, "Livraison", "", 1, frais, frais])
    return Response(
        "\ufeff" + tampon.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="ventes-{debut:%Y-%m}.csv"'},
    )
