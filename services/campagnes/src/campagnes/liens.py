"""Liens de publication déclarés par les bénévoles : publics, du bon réseau, sans jeton ni
paramètre de suivi. La clé canonique sert à ne compter une publication qu'une fois."""

import ipaddress
import re
from urllib.parse import parse_qsl, urlencode, urlsplit

from campagnes.referentiel import hotes

LONGUEUR_MAX = 1500
_CHEMIN_PRIVE = re.compile(
    r"/(sign-?in|login|oauth|auth|checkout|admin|account|settings|inbox|messages|direct)(/|$)",
    re.IGNORECASE,
)
_PARAMETRE_SENSIBLE = re.compile(
    r"(token|secret|password|passwd|session|code|key|signature|auth|access|email|phone|mail|sid)",
    re.IGNORECASE,
)
_SUIVI = re.compile(
    r"^(utm_.*|fbclid|igshid|si|ref|ref_src|feature|share_id|mibextid|rdid|_rdr|sfnsn)$",
    re.IGNORECASE,
)


class LienInvalide(ValueError):
    pass


def _hote(valeur: str) -> str:
    hote = valeur.lower().rstrip(".")
    for prefixe in ("www.", "m."):
        if hote.startswith(prefixe):
            hote = hote[len(prefixe) :]
    return hote


def est_du_reseau(valeur: str, reseau: str) -> bool:
    """Le lien mène-t-il à ce réseau (une page Facebook pour Facebook, une chaîne WhatsApp pour
    WhatsApp) ?"""
    try:
        nom = urlsplit(valeur.strip()).hostname or ""
    except ValueError:
        return False
    hote = _hote(nom)
    return bool(nom) and any(hote == h or hote.endswith("." + h) for h in hotes(reseau))


def lien_public(valeur: str, reseau: str | None = None) -> str:
    """Rend le lien nettoyé de ses espaces, ou lève LienInvalide."""
    valeur = valeur.strip()
    if not valeur:
        return ""
    if len(valeur) > LONGUEUR_MAX or re.search(r"[\x00-\x20]", valeur):
        raise LienInvalide("Lien invalide.")
    try:
        url = urlsplit(valeur)
        nom = url.hostname or ""
    except ValueError as exc:
        raise LienInvalide("Lien invalide.") from exc
    if url.scheme != "https" or url.username or url.password or url.fragment:
        raise LienInvalide("Utilisez un lien public en https, sans identifiant ni ancre.")
    if "." not in nom or nom == "localhost":
        raise LienInvalide("Utilisez un lien public.")
    try:
        ipaddress.ip_address(nom)
    except ValueError:
        pass
    else:
        raise LienInvalide("Utilisez un lien public.")
    if _CHEMIN_PRIVE.search(url.path):
        raise LienInvalide("Ce lien mène à une page privée ou de connexion.")
    if any(_PARAMETRE_SENSIBLE.search(cle) for cle, _ in parse_qsl(url.query, True)):
        raise LienInvalide("Retirez du lien les paramètres personnels ou de connexion.")
    if reseau:
        hote = _hote(nom)
        if not any(hote == h or hote.endswith("." + h) for h in hotes(reseau)):
            raise LienInvalide("Le lien ne correspond pas au réseau de la mission.")
    return valeur


def cle_publication(valeur: str) -> str | None:
    """Même publication, même clé : sans www, sans paramètres de suivi, sans barre finale."""
    if not valeur:
        return None
    url = urlsplit(valeur)
    hote = _hote(url.hostname or "")
    if hote == "twitter.com":
        hote = "x.com"
    chemin = url.path.rstrip("/")
    parametres = [(cle, v) for cle, v in parse_qsl(url.query, True) if not _SUIVI.match(cle)]
    if hote == "youtu.be":
        hote, parametres, chemin = "youtube.com", [("v", chemin.strip("/"))], "/watch"
    elif hote == "youtube.com":
        court = re.fullmatch(r"/shorts/([^/]+)", chemin)
        if court:
            parametres, chemin = [("v", court.group(1))], "/watch"
        else:
            parametres = [(cle, v) for cle, v in parametres if cle == "v"]
    requete = urlencode(sorted(parametres))
    return f"{hote}{chemin}" + (f"?{requete}" if requete else "")
