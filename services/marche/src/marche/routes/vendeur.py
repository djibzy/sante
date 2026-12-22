"""Le vendeur : demander une boutique, la tenir à jour, ses produits, ses commandes.

L'équipe du marché entre dans toutes les boutiques ; l'équipe de Bibou, dans celle de Bibou. La
boutique d'un autre est « introuvable »."""

import csv
import io
from datetime import timedelta
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from marche import commandes, photos
from marche.config import ROLE_ADMIN_BIBOU, ROLE_ADMIN_MARCHE
from marche.messager import ecrire
from marche.models import (
    EN_COURS,
    Boutique,
    JournalAudit,
    ModeRemise,
    Produit,
    SourceBoutique,
    SousCommande,
    StatutBoutique,
    StatutCommande,
)
from marche.referentiel import CATEGORIES, nomme_un_medicament, sans_accents, slug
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
    SaisieProduit,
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
    produit = Produit(**saisie.model_dump(), boutique_id=boutique.id, choix=[])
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
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ProduitVendeur:
    produit, boutique = await _produit(session, request, principal, produit_id)
    if boutique.source == SourceBoutique.BIBOU:
        produit.est_visible = saisie.est_visible  # le reste vient de Bibou
    else:
        _verifier(saisie)
        for champ, valeur in saisie.model_dump().items():
            setattr(produit, champ, valeur)
    _tracer(session, request, principal, "produit.modifie", produit)
    await session.commit()
    return ProduitVendeur.model_validate(produit)


@routeur.post("/produits/{produit_id}/photo", summary="Photo du produit")
async def photo_produit(
    produit_id: UUID,
    fichier: UploadFile,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> ProduitVendeur:
    produit, boutique = await _produit(session, request, principal, produit_id)
    _refuser_bibou(boutique)
    p = parametres(request)
    ancienne, produit.photo = produit.photo, await photos.recevoir(fichier, p)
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
            produit.prix, produit.categorie = saisie.prix, saisie.categorie
            produit.stock = saisie.stock
            produit.description = saisie.description or produit.description
            bilan.modifies += 1
        else:
            connus[cle] = Produit(**saisie.model_dump(), boutique_id=boutique.id, choix=[])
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
        mode=ModeRemise(commande.mode),
        adresse="" if oubliee else commande.adresse,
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


@routeur.post("/commandes/{part_id}/statut", summary="Prête, remise, ou annulée avec un motif")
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
    livree = commande.mode == ModeRemise.LIVRAISON
    suite = {
        "prete": "est prête, elle part en livraison"
        if livree
        else "est prête, vous pouvez la retirer",
        "remise": "vous a été remise. Merci !",
        "annulee": f"est annulée : {changement.motif}",
    }[changement.statut]
    texte = f"{boutique.nom} : votre commande {commande.reference} {suite}. "
    texte = texte.replace("!. ", "! ") + f"{p.url_publique}/suivi/{commande.reference}"
    taches.add_task(ecrire, p, commande.compte_id, texte)
    return _vue(part)
