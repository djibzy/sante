"""Le fond de carte de Bamako, servi par notre propre site (public/carte) : la page ne demande rien
à un autre serveur, et personne d'autre ne sait quel endroit est regardé.

Les rues, l'eau et les quartiers viennent d'Overture Maps, qui reprend OpenStreetMap (licence ODbL :
la carte affiche « © OpenStreetMap »). Aucun centre de santé n'est pris là : les centres viennent de
l'annuaire, vérifiés par l'équipe. À refaire une ou deux fois par an, depuis web/annuaire :

    uv run --no-project --with pyarrow --with shapely --with tippecanoe python outils/carte.py 2026-12-16.0

La version est celle de https://docs.overturemaps.org/release/ ; un mois ou deux seulement restent en
ligne. L'emprise doit rester celle de app/utils/carte.ts et de annuaire/referentiel.py.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import shapely

OUEST, SUD, EST, NORD = -8.15, 12.48, -7.83, 12.78
SORTIE = Path(__file__).resolve().parents[1] / "public" / "carte"
# Le zoom où une rue apparaît, et son rang (1 : grand axe). Ce qui n'est pas ici n'est pas dessiné.
RUES = {
    "motorway": (10, 1), "trunk": (10, 1), "primary": (10, 1), "secondary": (11, 2),
    "tertiary": (12, 3), "residential": (14, 4), "unclassified": (14, 4),
    "living_street": (14, 4), "pedestrian": (14, 4),
}  # fmt: skip
LIEUX = {"locality": 10, "borough": 11, "macrohood": 12, "neighborhood": 13, "microhood": 14}


def lire(version: str, theme: str, sorte: str, colonnes: list[str]) -> list[dict]:
    s3 = fs.S3FileSystem(
        anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY")
    )
    donnees = ds.dataset(
        f"overturemaps-us-west-2/release/{version}/theme={theme}/type={sorte}/", filesystem=s3
    )
    boite = (
        (pc.field("bbox", "xmin") < EST) & (pc.field("bbox", "xmax") > OUEST)
        & (pc.field("bbox", "ymin") < NORD) & (pc.field("bbox", "ymax") > SUD)
    )  # fmt: skip
    return donnees.to_table(columns=["geometry", *colonnes], filter=boite).to_pylist()


def element(ligne: dict, zoom: int, **proprietes: object) -> str:
    nom = (ligne.get("names") or {}).get("primary")
    forme = shapely.intersection(
        shapely.from_wkb(ligne["geometry"]), shapely.box(OUEST, SUD, EST, NORD)
    )
    return json.dumps(
        {
            "type": "Feature",
            "tippecanoe": {"minzoom": zoom},
            "properties": {**proprietes, **({"nom": nom} if nom else {})},
            "geometry": shapely.geometry.mapping(forme),
        },
        ensure_ascii=False,
    )


def couches(version: str) -> dict[str, list[str]]:
    rues = lire(version, "transportation", "segment", ["class", "subtype", "names"])
    eau = lire(version, "base", "water", ["subtype", "names"])
    lieux = lire(version, "divisions", "division", ["subtype", "names"])
    return {
        "rues": [
            element(r, RUES[r["class"]][0], rang=RUES[r["class"]][1])
            for r in rues if r["subtype"] == "road" and r["class"] in RUES
        ],
        "eau": [element(e, 10 if e["subtype"] in ("river", "lake") else 13) for e in eau],
        "lieux": [
            element(x, LIEUX[x["subtype"]], sorte=x["subtype"])
            for x in lieux if x["subtype"] in LIEUX and x["names"]
        ],
    }  # fmt: skip


def main(version: str) -> None:
    with tempfile.TemporaryDirectory() as dossier:
        arguments = []
        for nom, elements in couches(version).items():
            fichier = Path(dossier) / f"{nom}.geojsonl"
            fichier.write_text("\n".join(elements), encoding="utf-8")
            arguments += ["-L", f"{nom}:{fichier}"]
            print(f"{nom} : {len(elements)}")
        shutil.rmtree(SORTIE, ignore_errors=True)
        subprocess.run(
            ["tippecanoe", "-q", "-e", str(SORTIE), "-Z10", "-z14", "--no-tile-compression",
             "--no-feature-limit", "--no-tile-size-limit", "--drop-rate=1", "--coalesce",
             "--reorder", "--simplification=6", *arguments],
            check=True,
        )  # fmt: skip
    (SORTIE / "metadata.json").unlink()
    (SORTIE / "SOURCE.txt").write_text(
        f"Rues, eau et quartiers : © contributeurs d'OpenStreetMap (ODbL), par Overture Maps {version}.\n",
        encoding="utf-8",
    )
    tuiles = list(SORTIE.rglob("*.pbf"))
    print(f"{len(tuiles)} tuiles, {sum(t.stat().st_size for t in tuiles) / 1e6:.1f} Mo")


if __name__ == "__main__":
    main(sys.argv[1])
