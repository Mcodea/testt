"""Abstraction de stockage des référentiels (lot 1 du référentiel par client, décision du 06/12/2026 § 8.6).

Le dépôt d'un référentiel (genvar/referentiel_depot.py) et le registre des référentiels (genvar/referentiels.py) ne
manipulent pas directement le système de fichiers : ils passent par un objet `Stockage`, adressé par des CLÉS relatives
(« Referentiel/head.json ») toujours écrites avec « / », quel que soit le système.

Une seule implémentation existe : `StockageLocal`, des fichiers dans un dossier local. Aucun réseau, aucune base
partagée : l'interface prépare seulement un autre support sans toucher aux appelants. Les packages d'échange (lot 4,
genvar/packages.py) écrivent aussi par cette interface. `StockageCollaboratif` décrit, sans l'implémenter, ce qu'un
futur support partagé entre postes devra offrir en plus (verrou avec bail, versions par clé, écriture conditionnelle).

Garanties de `StockageLocal` :
- écriture atomique : fichier provisoire dans le même dossier, fsync, puis remplacement d'un seul coup (os.replace) ;
  un fichier n'est jamais à moitié écrit, même sur coupure ;
- `remplacer=False` refuse d'écraser un fichier existant (révision publiée : immuable) ;
- verrou d'opération exclusif (création exclusive d'un fichier), levant `FileExistsError` si déjà pris ;
- une clé ne peut jamais sortir de la racine (« .. », chemin absolu ou lecteur refusés).
"""
from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from typing import Any, Iterator, Protocol


class Stockage(Protocol):
    """Opérations minimales attendues d'un support de stockage des référentiels."""

    def chemin(self, cle: str) -> str: ...

    def existe(self, cle: str) -> bool: ...

    def lire_json(self, cle: str) -> Any: ...

    def ecrire_json(self, cle: str, donnees: Any, *, remplacer: bool = True, indent: int | None = 1) -> None: ...

    def lire_octets(self, cle: str) -> bytes: ...

    def ecrire_octets(self, cle: str, octets: bytes, *, remplacer: bool = True) -> None: ...

    def lister(self, cle: str) -> list[str]: ...

    def deplacer(self, source: str, cible: str) -> None: ...

    def supprimer(self, cle: str) -> None: ...

    def verrou(self, cle: str) -> Any: ...


def _ecrire_atomique(chemin: str, ecrire, remplacer: bool) -> None:
    dossier = os.path.dirname(chemin)
    os.makedirs(dossier, exist_ok=True)
    if not remplacer and os.path.exists(chemin):
        raise FileExistsError(chemin)
    fd, provisoire = tempfile.mkstemp(prefix=".ogias-", suffix=".tmp", dir=dossier)
    try:
        with os.fdopen(fd, "wb") as f:
            ecrire(f)
            f.flush()
            os.fsync(f.fileno())                 # sur le disque avant le remplacement : rien de perdu sur coupure
        os.replace(provisoire, chemin)
    finally:
        if os.path.exists(provisoire):
            os.unlink(provisoire)


class StockageLocal:
    """Fichiers d'un dossier local ; `racine` est le dossier de données (ou tout autre dossier)."""

    def __init__(self, racine: str):
        self.racine = os.path.abspath(racine)

    def chemin(self, cle: str) -> str:
        parties = [p for p in str(cle).replace("\\", "/").split("/") if p not in ("", ".")]
        if not parties or ".." in parties or os.path.isabs(cle) or ":" in parties[0]:
            raise ValueError(f"Clé de stockage refusée : « {cle} ».")
        return os.path.join(self.racine, *parties)

    def existe(self, cle: str) -> bool:
        return os.path.exists(self.chemin(cle))

    def lire_json(self, cle: str) -> Any:
        with open(self.chemin(cle), encoding="utf-8") as f:
            return json.load(f)

    def ecrire_json(self, cle: str, donnees: Any, *, remplacer: bool = True, indent: int | None = 1) -> None:
        texte = json.dumps(donnees, ensure_ascii=False, indent=indent).encode("utf-8")
        _ecrire_atomique(self.chemin(cle), lambda f: f.write(texte), remplacer)

    def lire_octets(self, cle: str) -> bytes:
        with open(self.chemin(cle), "rb") as f:
            return f.read()

    def ecrire_octets(self, cle: str, octets: bytes, *, remplacer: bool = True) -> None:
        _ecrire_atomique(self.chemin(cle), lambda f: f.write(octets), remplacer)

    def lister(self, cle: str) -> list[str]:
        """Noms des entrées d'un dossier (liste vide s'il n'existe pas), triés."""
        try:
            return sorted(os.listdir(self.chemin(cle)))
        except OSError:
            return []

    def deplacer(self, source: str, cible: str) -> None:
        os.makedirs(os.path.dirname(self.chemin(cible)), exist_ok=True)
        os.replace(self.chemin(source), self.chemin(cible))

    def supprimer(self, cle: str) -> None:
        try:
            os.unlink(self.chemin(cle))
        except FileNotFoundError:
            pass

    @contextmanager
    def verrou(self, cle: str) -> Iterator[None]:
        """Verrou d'opération local : `FileExistsError` si une autre opération le détient."""
        f = self.chemin(cle)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        fd = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            yield
        finally:
            try:
                os.unlink(f)
            except OSError:
                pass


class StockageCollaboratif(Stockage, Protocol):
    """Interface À IMPLÉMENTER pour une future collaboration multiposte (décision § 8.6 : rien n'est construit, aucun
    réseau). Documentée dans docs/ARCHITECTURE_REFERENTIELS.md § 14.8 ; aucune classe ne l'implémente aujourd'hui.

    Un support partagé (dossier serveur, service) devra garantir, en plus de `Stockage` :
    - un VERROU À BAIL : pris pour une durée bornée, renouvelé tant que l'opération dure, repris d'office à
      expiration (un poste éteint ne bloque jamais les autres) ; le détenteur (poste, utilisateur, depuis) est lisible ;
    - une VERSION par clé (compteur ou empreinte) et une écriture CONDITIONNELLE : `ecrire_si_version` échoue si la
      clé a changé depuis la lecture, au lieu d'écraser (aucun écrasement silencieux, comme les packages) ;
    - la RÉSOLUTION DES CONFLITS reste celle des packages (genvar/packages.py) : révision publiée immuable, même
      numéro et autre empreinte = conflit bloquant, copie sous un nouvel identifiant avec provenance, jamais de fusion
      automatique."""

    def lire_avec_version(self, cle: str) -> tuple[bytes, str]: ...

    def ecrire_si_version(self, cle: str, octets: bytes, version: str) -> str: ...

    def verrou_a_bail(self, cle: str, limite: float) -> Any: ...   # limite : durée du bail, en secondes

    def detenteur_verrou(self, cle: str) -> dict | None: ...
