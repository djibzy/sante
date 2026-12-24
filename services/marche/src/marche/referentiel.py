"""Rayons du marché, types de boutique, et ce qui ne s'y vend pas."""

import re
import unicodedata

CATEGORIES: dict[str, str] = {
    "premiers-soins": "Premiers soins",
    "mesure": "Mesure",
    "bebe": "Bébé",
    "hygiene": "Hygiène",
    "naturel": "Naturel",
    "materiel-pro": "Matériel pro",
    "tenues": "Tenues",
    "papeterie": "Papeterie",
    "maison": "Maison",
}

TYPES_BOUTIQUE: dict[str, str] = {
    "pharmacie": "Pharmacie",
    "materiel": "Matériel médical",
    "nature": "Produits naturels",
    "epicerie": "Épicerie",
    "autre": "Autre boutique",
}

MOYENS_PAIEMENT: dict[str, str] = {
    "especes": "Espèces",
    "orange_money": "Orange Money",
    "moov_money": "Moov Money",
}

MOTIFS_SIGNALEMENT: dict[str, str] = {
    "medicament": "C'est un médicament",
    "promesse": "Promet de guérir",
    "trompeur": "Photo ou description trompeuse",
    "interdit": "Dangereux ou interdit",
}

# Un médicament ne se vend pas en ligne (décision D10, décret n° 04-557), même par une
# pharmacie. Ces noms arrêtent les cas connus ; l'équipe relit le reste avant la mise en vente.
# Liste à relire et à compléter avec un pharmacien. Sans accents, en minuscules.
_SUBSTANCES = r"""
medicaments? antibiotiques? corticoides? vaccins? serum_antitetanique
paracetamol\w* acetaminophene? ibuprofene? aspirine? acide_acetylsalicylique diclofenac
ketoprofene? naproxene? piroxicam meloxicam indometacine? acide_mefenamique celecoxib nimesulide
tramadol codeine? morphine? fentanyl pethidine? buprenorphine? nefopam metamizole? noramidopyrine
diazepam bromazepam alprazolam lorazepam clonazepam phenobarbital carbamazepine? haloperidol
amitriptyline? fluoxetine? sertraline? valproate
\w+cillin(?:e|es)? \w+floxacine? \w+mycin(?:e|es)? \w+cycline? \w+nidazole? \w+conazole?
cef(?:ixime|triaxone|uroxime|alexine?|adroxil|podoxime|otaxime|aclor) cotrimoxazole
sulfamethoxazole trimethoprime? nitrofurantoine? chloramphenicol gentamicine? acide_clavulanique
isoniazide? ethambutol pyrazinamide rifampicine? aciclovir
artem\w+ artesun\w+ lumefantrine quinine chloroquine? hydroxychloroquine? amodiaquine?
mefloquine? primaquine? sulfadoxine pyrimethamine atovaquone proguanil
albendazole? mebendazole? ivermectine? praziquantel niclosamide pyrantel
tenofovir lamivudine? efavirenz dolutegravir zidovudine? nevirapine?
insulines? metformine? glibenclamide gliclazide glimepiride
amlodipine? nifedipine? \w+(?:sartan|olol|statine?|prazole?) captopril enalapril lisinopril
ramipril perindopril furosemide hydrochlorothiazide spironolactone digoxine? warfarine? heparine?
clopidogrel methyldopa salbutamol beclometasone theophylline? montelukast
prednisone prednisolone? dexamethasone? betamethasone? hydrocortisone? clobetasol
cetirizine? loratadine? desloratadine? chlorpheniramine? promethazine? ranitidine? cimetidine?
domperidone metoclopramide loperamide phloroglucinol butylscopolamine bisacodyl
levonorgestrel ethinylestradiol misoprostol mifepristone ocytocine? oxytocine? sildenafil
tadalafil levothyroxine? povidone_iodee? pseudoephedrine
""".split()  # noqa: SIM905 - une liste se relit mieux en lignes
_MARQUES = r"""
doliprane efferalgan dafalgan panadol perfalgan tylenol prodafalgan litacold fervex actifed humex
rhinathiol rhinofebral nurofen advil spedifen brufen aspegic kardegic upsa aspro voltarene
cataflam bi_?profenid profenid ketum feldene mobic ponstyl nifluril novalgin acupan trabar tramal
topalgic contramal valium lexomil xanax rivotril gardenal tegretol depakine
augmentin clamoxyl amoxil orbenine bristopen flagyl fasigyne tiberal bactrim ciflox oflocet
zithromax rocephine oroken zinnat rovamycine rodogyl birodogyl vibramycine pyostacine
coartem riamet artefan lonart plasmotrim cofantrine arsucam camoquin nivaquine quinimax fansidar
malarone paluther paludrine savarine maloxine duocotecxin
zentel vermox fluvermal stromectol mectizan biltricide combantrin
maalox gaviscon rennie mopral inexium pariet zantac tagamet phosphalugel gastropulgite smecta
imodium ercefuryl motilium primperan vogalene spasfon buscopan debridat dulcolax
glucophage daonil diamicron amarel lantus novorapid mixtard
ventoline seretide symbicort celestene solupred cortancyl medrol diprosone betneval dermovate
zyrtec clarityne aerius polaramine phenergan toplexil
amlor loxen aldomet lasilix renitec coversyl triatec plavix lovenox tahor crestor
cytotec norlevo postinor microgynon viagra cialis levitra betadine biafine
fucidine pevaryl daktarin lamisil mycoster canesten nizoral locoid
strepsils drill vicks lysopaine
""".split()  # noqa: SIM905 - une liste se relit mieux en lignes
_MEDICAMENTS = re.compile(
    r"\b(?:" + "|".join(m.replace("_", r"[\s-]") for m in (*_SUBSTANCES, *_MARQUES)) + r")\b"
)
# Peut-être un médicament (un dosage, une forme) ou un complément permis : une personne regarde.
_DOUTEUX = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mg|mcg|ui)\b|"
    r"\b(?:comprimes?|gelules?|suppositoires?|injections?|injectables?|collyres?|antalgiques?|"
    r"antidouleurs?|anti-?inflammatoires?|antipaludiques?|paludisme|guerit|guerir|guerison|"
    r"soigne|traitement)\b"
)


def sans_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in decompose if not unicodedata.combining(c))


def nomme_un_medicament(*textes: str) -> bool:
    return any(_MEDICAMENTS.search(sans_accents(t)) for t in textes)


def est_douteux(*textes: str) -> bool:
    """À regarder par l'équipe. Un médicament aussi : un produit ajouté avant la liste peut en être un."""
    return nomme_un_medicament(*textes) or any(_DOUTEUX.search(sans_accents(t)) for t in textes)


def slug(texte: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", sans_accents(texte)).strip("-")[:80] or "boutique"
