"""Une paire de clés Ed25519 jetable pour l'essai de charge : elle signe les jetons à la place du
service Comptes. Écrite dans le dossier donné (hors du dépôt), effacée à la fin de l'essai."""

import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

dossier = Path(sys.argv[1])
cle = Ed25519PrivateKey.generate()
(dossier / "privee.pem").write_bytes(
    cle.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
)
(dossier / "publique.pem").write_bytes(
    cle.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
)
