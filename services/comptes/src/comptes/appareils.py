"""Le nom d'un appareil, lu dans ce que le navigateur annonce : « Chrome sur Android ». Assez pour
que la personne le reconnaisse, rien de plus (ni modèle, ni version)."""

# Dans cet ordre : Edge et Opera s'annoncent aussi comme Chrome, et Chrome comme Safari.
NAVIGATEURS = (
    ("Telegram", "Telegram"),
    ("Opera Mini", "Opera Mini"),
    ("OPR/", "Opera"),
    ("Edg", "Edge"),
    ("SamsungBrowser", "Samsung Internet"),
    ("Firefox", "Firefox"),
    ("FxiOS", "Firefox"),
    ("CriOS", "Chrome"),
    ("Chrome", "Chrome"),
    ("Safari", "Safari"),
)
SYSTEMES = (
    ("Android", "Android"),
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Windows", "Windows"),
    ("Mac OS", "Mac"),
    ("Linux", "Linux"),
)


def nom_appareil(agent: str) -> str:
    navigateur = next((nom for signe, nom in NAVIGATEURS if signe in agent), "Navigateur")
    systeme = next((nom for signe, nom in SYSTEMES if signe in agent), "")
    return f"{navigateur} sur {systeme}" if systeme else navigateur
