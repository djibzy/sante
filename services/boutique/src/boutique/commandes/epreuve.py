"""Épreuve de la papeterie en PDF : ce que l'imprimeur va reproduire, montré au client avant.

Une page par article à l'en-tête : l'en-tête tel qu'il sera imprimé, le premier numéro en haut à
droite, la plage de numéros, l'article et la quantité. Tant qu'elle n'est pas validée, l'épreuve
porte en travers « ÉPREUVE » ; validée, elle devient le « BON À TIRER » que reçoit l'imprimeur,
avec la date et l'auteur de la validation.

Le PDF est produit par le serveur à partir de ce qui est enregistré : le client n'envoie aucun
document (la boutique n'en accepte pas, pour qu'aucune donnée de santé ne passe inaperçue).
"""

from datetime import datetime
from typing import Any

from fastapi import HTTPException, Response, status

from boutique import papeterie
from boutique.commandes.pdf import BLEU, DOUX, ENCRE, DocumentBibou, _reponse
from boutique.models import Commande

GRIS_FILIGRANE = (222, 222, 232)
RIEN_A_IMPRIMER = "Cette commande n'a pas d'article imprimé à votre en-tête"


def _numero(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def _validation(commande: Commande) -> str | None:
    if not papeterie.epreuve_validee(commande) or not commande.epreuve_validee:
        return None
    v = commande.epreuve_validee
    le = datetime.fromisoformat(v["le"]).strftime("%d/%m/%Y à %H:%M")
    par = "par le client" if v.get("par") == "client" else f"par {v.get('nom') or 'l’équipe'}"
    return f"Bon à tirer validé {par} le {le} (heure de Bamako)."


def _en_tete(pdf: DocumentBibou, en_tete: dict[str, Any] | None) -> None:
    """Le cadre de l'en-tête, tel qu'il sera imprimé en haut de chaque feuille."""
    e = en_tete or {}
    haut = pdf.get_y()
    pdf.set_draw_color(*DOUX)
    pdf.set_line_width(0.3)
    pdf.set_text_color(*ENCRE)
    pdf.set_font("Liberation", "B", 15)
    pdf.set_y(haut + 4)
    pdf.set_x(pdf.l_margin + 4)
    pdf.multi_cell(120, 7, e.get("structure") or "", new_x="LMARGIN", new_y="NEXT")
    prescripteur = ", ".join(x for x in (e.get("prescripteur"), e.get("qualification")) if x)
    lignes = [
        (prescripteur, "B", 11),
        (
            f"N° d'inscription à l'Ordre : {e['numero_ordre']}" if e.get("numero_ordre") else "",
            "",
            10,
        ),
        (e.get("adresse") or "", "", 10),
        (" · ".join(x for x in (e.get("telephone"), e.get("email")) if x), "", 10),
    ]
    for texte, style, taille in lignes:
        if texte:
            pdf.set_x(pdf.l_margin + 4)
            pdf.set_font("Liberation", style, taille)
            pdf.multi_cell(120, 5.5, texte, new_x="LMARGIN", new_y="NEXT")
    bas = pdf.get_y() + 4
    pdf.rect(pdf.l_margin, haut, pdf.epw, bas - haut)
    pdf.set_y(bas)


def epreuve_pdf(commande: Commande) -> bytes:
    lignes = papeterie.lignes_imprimees(commande.lignes)
    if not lignes:
        raise HTTPException(status.HTTP_404_NOT_FOUND, RIEN_A_IMPRIMER)
    validation = _validation(commande)
    filigrane = "BON À TIRER" if validation else "ÉPREUVE"
    pdf = DocumentBibou()
    pdf.set_title(f"{filigrane.capitalize()} {commande.reference}")
    for ligne in sorted(lignes, key=lambda li: li.position):
        pdf.add_page()
        # Filigrane en travers de la page, sous le contenu.
        pdf.set_font("Liberation", "B", 64)
        pdf.set_text_color(*GRIS_FILIGRANE)
        with pdf.rotation(35, pdf.w / 2, pdf.h / 2):
            largeur = pdf.get_string_width(filigrane)
            pdf.text(pdf.w / 2 - largeur / 2, pdf.h / 2, filigrane)

        pdf.set_text_color(*BLEU)
        pdf.set_font("Liberation", "B", 11)
        pdf.cell(
            0, 6, f"{filigrane} – commande {commande.reference}", new_x="LMARGIN", new_y="NEXT"
        )
        pdf.set_text_color(*DOUX)
        pdf.set_font("Liberation", "", 9)
        pdf.cell(0, 5, f"{ligne.quantite} × {ligne.libelle}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

        haut = pdf.get_y()
        if ligne.numero_debut:  # premier numéro, en haut à droite de la première feuille
            pdf.set_xy(pdf.l_margin + pdf.epw - 48, haut + 4)
            pdf.set_text_color(*ENCRE)
            pdf.set_font("Liberation", "B", 14)
            pdf.cell(44, 7, f"N° {ligne.numero_debut:07d}", align="R")
            pdf.set_xy(pdf.l_margin, haut)
        _en_tete(pdf, ligne.en_tete)
        pdf.ln(8)

        pdf.set_text_color(*ENCRE)
        pdf.set_font("Liberation", "B", 10)
        pdf.cell(0, 6, "À vérifier", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Liberation", "", 10)
        points = [
            "L'orthographe des noms, la qualification et le numéro d'inscription à l'Ordre.",
            "L'adresse, le téléphone et le courriel imprimés.",
        ]
        if ligne.numero_debut and ligne.numero_fin:
            nombre = _numero(ligne.numero_fin - ligne.numero_debut + 1)
            points.append(
                f"La numérotation : du {_numero(ligne.numero_debut)} au "
                f"{_numero(ligne.numero_fin)}, soit {nombre} feuilles numérotées."
            )
        for point in points:
            pdf.multi_cell(0, 5.5, f"•  {point}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        pdf.set_text_color(*DOUX)
        pdf.set_font("Liberation", "", 9)
        pdf.multi_cell(
            0,
            5,
            validation
            or "L'imprimeur reproduit exactement cette épreuve, mise en page finale comprise. "
            "Validez-la depuis le suivi de votre commande, ou écrivez-nous ce qu'il faut corriger.",
            new_x="LMARGIN",
            new_y="NEXT",
        )
    return bytes(pdf.output())


def reponse_epreuve(commande: Commande) -> Response:
    return _reponse(epreuve_pdf(commande), f"epreuve-{commande.reference}")
