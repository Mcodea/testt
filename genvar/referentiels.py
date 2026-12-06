"""Registre des référentiels (lot 1 du référentiel par client, note docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md).

Un RÉFÉRENTIEL est un jeu complet et autonome : catalogue (types, signaux, règles), référentiel des modèles (modèles,
lexique, dictionnaire des E/S, correspondances) et son dépôt versionné (brouillon, révisions publiées, tête, journal).
Plusieurs référentiels coexistent dans le même dossier de données ; le registre les recense (referentiels.json).

- Identifiant technique STABLE : « atelier » pour le référentiel historique, un uuid (32 caractères hexadécimaux) pour
  les autres. Il ne change jamais (le nom affiché, lui, se modifie) et n'est jamais réutilisé : tous les identifiants
  attribués restent listés dans le registre.
- « Atelier (par défaut) » : les fichiers historiques (catalogue.json, referentiel_modeles.json, Referentiel/) en
  l'état, sans déplacement ni modification d'un octet. Il est inscrit au premier accès au registre (migration
  idempotente) ; un dossier de données en lecture seule fonctionne comme avant, registre tenu en mémoire.
- Les autres référentiels vivent sous Referentiel/clients/<identifiant>/ et sont créés par COPIE du socle livré
  (genvar/data, jamais modifié) ou d'une révision publiée d'un autre référentiel. La provenance est enregistrée
  (origine, source, révision, empreinte) ; « derive_de » est réservé à un héritage futur, sans moteur d'héritage.
- Cycle de vie : celui du dépôt (brouillon, validation, publication, révision, restauration) plus l'ARCHIVAGE : un
  référentiel archivé reste lisible (ouvrir, figer, copier) mais ne reçoit plus de brouillon et ne se choisit plus
  pour un nouvel ouvrage, jusqu'à son désarchivage explicite.
- Chaque opération est tracée dans le journal du référentiel (voir Depot.tracer).

Aucun droit d'utilisateur n'est géré : voir docs/ARCHITECTURE_REFERENTIELS.md, limites de sécurité.
"""
from __future__ import annotations

import copy
import json
import os
import uuid
from contextlib import ExitStack, contextmanager
from typing import Iterator

from . import chemins, modeles as _modeles
from .catalogue import Catalogue
from .referentiel_depot import Depot, DepotRefuse, auteur_par_defaut, empreinte, maintenant
from .stockage import Stockage, StockageLocal

FICHIER = "referentiels.json"
VERROU = ".referentiels.lock"
FORMAT = "ogias-registre-referentiels"
VERSION_FICHIER = 1
ATELIER = chemins.REFERENTIEL_DEFAUT
NOM_ATELIER = "Atelier (par défaut)"
SOCLE = "socle"
STATUTS = ("actif", "archivé")
ORIGINES = {"existant": "référentiel de l'atelier repris à la migration",
            "socle": "copie du socle livré",
            "copie": "copie d'un référentiel",
            "package": "import de package"}
LONGUEUR_MAX_NOM = 80


class RegistreRefuse(ValueError):
    """Opération refusée ; le registre et les référentiels n'ont pas été modifiés."""


def _provenance(origine: str, source: str | None = None, source_nom: str = "", source_revision: int | None = None,
                source_version: str = "", source_empreinte: str = "") -> dict:
    return {"origine": origine, "libelle": ORIGINES[origine], "source": source, "source_nom": source_nom,
            "source_revision": source_revision, "source_version": source_version,
            "source_empreinte": source_empreinte, "derive_de": None}


def provenance_package(source: str, source_nom: str, source_revision: int | None, source_version: str,
                       source_empreinte: str, package: dict) -> dict:
    """Provenance d'un référentiel importé d'un package (lot 4) : origine « package », référentiel d'origine (identifiant,
    nom, tête, empreinte) et package (identifiant, auteur, date, empreinte globale, version d'OGIAS, import)."""
    return {**_provenance("package", source, source_nom, source_revision, source_version, source_empreinte),
            "package": copy.deepcopy(package)}


def donnees_socle() -> dict:
    """{"catalogue", "modeles"} du référentiel livré (lecture seule), sous la forme d'une révision publiée."""
    cat = Catalogue.charger(chemins.fichier_catalogue_origine())
    f = _modeles.fichier_origine()
    if os.path.isfile(f):
        with open(f, encoding="utf-8") as h:
            ref = json.load(h)
    else:
        ref = _modeles.vide()
    return {"catalogue": {"version": cat.version, "types": cat.types, "signaux": cat.signaux, "regles": cat.regles},
            "modeles": ref}


def est_archive(stockage: Stockage, ident: str) -> bool:
    """Lecture seule du registre (aucune migration) : vrai si le référentiel est archivé. Sans registre lisible, aucun
    référentiel n'est archivé (comportement d'avant les référentiels)."""
    try:
        d = stockage.lire_json(FICHIER) if stockage.existe(FICHIER) else {}
    except (OSError, ValueError):
        return False
    entrees = d.get("referentiels", []) if isinstance(d, dict) else []
    return any(isinstance(r, dict) and r.get("ident") == ident and r.get("statut") == "archivé" for r in entrees)


class Registre:
    """Liste des référentiels d'un dossier de données (par défaut celui de l'atelier)."""

    def __init__(self, base: str | None = None, stockage: Stockage | None = None):
        self.base = base or chemins.dossier_donnees()
        self.stockage: Stockage = stockage or StockageLocal(self.base)
        self.lecture_seule = False

    # ------------------------------------------------------------------ fichier du registre
    @contextmanager
    def _verrou(self) -> Iterator[None]:
        with ExitStack() as pile:
            try:
                pile.enter_context(self.stockage.verrou(VERROU))
            except FileExistsError as exc:
                raise RegistreRefuse("Registre des référentiels occupé : une autre opération est en cours.") from exc
            except OSError as exc:
                raise RegistreRefuse("Dossier de données non inscriptible : registre des référentiels inchangé.") from exc
            yield

    def _lire(self) -> dict | None:
        if not self.stockage.existe(FICHIER):
            return None
        try:
            d = self.stockage.lire_json(FICHIER)
        except (OSError, ValueError) as exc:
            raise RegistreRefuse("Registre des référentiels illisible : aucun écrasement effectué (une copie existe "
                                 f"dans {FICHIER}.bak).") from exc
        if not isinstance(d, dict) or not isinstance(d.get("referentiels"), list):
            raise RegistreRefuse("Registre des référentiels mal formé : aucun écrasement effectué.")
        return d

    def _ecrire(self, d: dict) -> None:
        """Écriture atomique ; l'état précédent est gardé dans referentiels.json.bak."""
        if self.stockage.existe(FICHIER):
            self.stockage.ecrire_octets(FICHIER + ".bak", self.stockage.lire_octets(FICHIER))
        self.stockage.ecrire_json(FICHIER, d, indent=2)

    def _entree_atelier(self) -> dict:
        depot = Depot(self.base, ATELIER, stockage=self.stockage)
        try:
            donnees, h = depot.publie(), depot.head()
            e = empreinte(donnees)
            version = donnees["catalogue"].get("version", "")
        except (OSError, ValueError):
            h, e, version = None, "", ""
        return {"ident": ATELIER, "nom": NOM_ATELIER, "client": "", "statut": "actif", "cree_le": maintenant(),
                "cree_par": "", "emplacement": chemins.cle_referentiel(ATELIER), "stockage": "historique",
                "provenance": _provenance("existant", source_revision=int(h["revision"]) if h else None,
                                          source_version=version, source_empreinte=e),
                "archive_le": "", "archive_par": "", "motif_archivage": ""}

    def _charger(self) -> dict:
        """Contenu du registre ; au premier accès, inscrit l'Atelier (migration idempotente, jamais destructive).
        Dossier non inscriptible : registre tenu en mémoire, rien n'est écrit (comportement d'avant)."""
        d = self._lire()
        if d is not None and any(r.get("ident") == ATELIER for r in d["referentiels"]):
            return d
        try:
            with self._verrou():
                d = self._lire()
                if d is None:
                    d = {"format": FORMAT, "version": VERSION_FICHIER, "par_defaut": ATELIER,
                         "identifiants_attribues": [], "referentiels": []}
                if any(r.get("ident") == ATELIER for r in d["referentiels"]):
                    return d
                atelier = self._entree_atelier()
                d["referentiels"].insert(0, atelier)
                d.setdefault("identifiants_attribues", [])
                if ATELIER not in d["identifiants_attribues"]:
                    d["identifiants_attribues"].insert(0, ATELIER)
                d.setdefault("par_defaut", ATELIER)
                self._ecrire(d)
            Depot(self.base, ATELIER, stockage=self.stockage).tracer(
                "migration", "Référentiel existant inscrit comme « Atelier (par défaut) » (fichiers inchangés)",
                atelier["provenance"]["source_empreinte"], atelier["provenance"]["source_revision"])
        except (OSError, RegistreRefuse):
            self.lecture_seule = True
            if d is None:
                d = {"format": FORMAT, "version": VERSION_FICHIER, "par_defaut": ATELIER,
                     "identifiants_attribues": [ATELIER], "referentiels": [self._entree_atelier()]}
        return d

    def _modifier(self, d: dict) -> None:
        try:
            self._ecrire(d)
        except OSError as exc:
            raise RegistreRefuse("Dossier de données non inscriptible : registre des référentiels inchangé.") from exc

    @staticmethod
    def _entree(d: dict, ident: str) -> dict:
        for r in d["referentiels"]:
            if r.get("ident") == ident:
                return r
        raise RegistreRefuse(f"Référentiel « {ident} » introuvable.")

    # ------------------------------------------------------------------ consultation
    def lister(self, inclure_archives: bool = True) -> list[dict]:
        """Référentiels inscrits (copies), l'Atelier en tête."""
        return [copy.deepcopy(r) for r in self._charger()["referentiels"]
                if inclure_archives or r.get("statut") != "archivé"]

    def obtenir(self, ident: str) -> dict:
        return copy.deepcopy(self._entree(self._charger(), ident))

    def par_defaut(self) -> str:
        return self._charger().get("par_defaut", ATELIER)

    def exiger_choisissable(self, ident: str) -> dict:
        """Référentiel proposable pour un NOUVEL ouvrage : inscrit et actif (lot 2). Un référentiel archivé reste
        utilisable pour rouvrir ou figer un ouvrage existant, pas pour en créer un."""
        r = self.obtenir(ident)
        if r.get("statut") == "archivé":
            raise RegistreRefuse(f"Le référentiel « {r['nom']} » est archivé : il ne peut pas être choisi pour un "
                                 "nouvel ouvrage (désarchivez-le d'abord).")
        return r

    def depot_de(self, ident: str) -> Depot:
        """Dépôt versionné du référentiel (brouillon, révisions, journal)."""
        self.obtenir(ident)
        return Depot(self.base, ident, stockage=self.stockage)

    def catalogue_de(self, ident: str) -> Catalogue:
        """Catalogue en service du référentiel. Atelier sur stockage local : exactement Catalogue.charger() (repli
        sur le socle livré tant que catalogue.json n'existe pas) ; sinon lu par le stockage du dépôt."""
        depot = self.depot_de(ident)
        if ident == ATELIER and isinstance(self.stockage, StockageLocal):
            return Catalogue.charger(referentiel=ident, base=self.base)
        cat, _ = Depot.objets(depot.publie())
        cat.chemin = depot.f_catalogue
        return cat

    def modeles_de(self, ident: str) -> dict:
        """Référentiel des modèles en service. Atelier sur stockage local : exactement modeles.charger()."""
        depot = self.depot_de(ident)
        if ident == ATELIER and isinstance(self.stockage, StockageLocal):
            return _modeles.charger(referentiel=ident, base=self.base)
        return depot.publie()["modeles"]

    # ------------------------------------------------------------------ création
    def _nouvel_identifiant(self, d: dict) -> str:
        pris = set(d.get("identifiants_attribues", [])) | {r.get("ident") for r in d["referentiels"]}
        while True:
            ident = uuid.uuid4().hex
            if ident not in pris and not self.stockage.existe(chemins.cle_referentiel(ident)):
                return ident

    def _nom_libre(self, d: dict, nom: str, sauf: str = "") -> str:
        nom = " ".join(str(nom or "").split())
        if not nom:
            raise RegistreRefuse("Le nom du référentiel est obligatoire.")
        if len(nom) > LONGUEUR_MAX_NOM:
            raise RegistreRefuse(f"Nom du référentiel : {LONGUEUR_MAX_NOM} caractères au plus.")
        if any(r.get("nom", "").casefold() == nom.casefold() and r.get("ident") != sauf for r in d["referentiels"]):
            raise RegistreRefuse(f"Un référentiel s'appelle déjà « {nom} ».")
        return nom

    def _source(self, d: dict, source: str, revision: int | None) -> tuple[dict, dict]:
        """(données, provenance) de la source d'une copie : socle livré ou révision publiée d'un référentiel."""
        if source == SOCLE:
            if revision is not None:
                raise RegistreRefuse("Le socle livré n'a pas de révision à choisir.")
            donnees = donnees_socle()
            return donnees, _provenance("socle", SOCLE, "Socle livré", None, donnees["catalogue"].get("version", ""),
                                        empreinte(donnees))
        r = self._entree(d, source)
        depot = Depot(self.base, source, stockage=self.stockage)
        h = depot.head()
        try:
            if revision is None and h is None:
                donnees, numero = depot.publie(), None          # Atelier dont le cycle n'a jamais démarré
            else:
                numero = int(revision if revision is not None else h["revision"])
                donnees = depot.revision(numero)["donnees"]     # révision publiée, empreinte contrôlée
        except DepotRefuse as exc:
            raise RegistreRefuse(f"Copie refusée : {exc}") from exc
        return donnees, _provenance("copie", source, r.get("nom", ""), numero,
                                    donnees["catalogue"].get("version", ""), empreinte(donnees))

    def creer_par_copie(self, nom: str, source: str = SOCLE, client: str = "", revision: int | None = None,
                        auteur: str = "", motif: str = "") -> dict:
        """Nouveau référentiel, copie du socle livré (`source="socle"`) ou d'une révision publiée d'un référentiel
        (la dernière par défaut). La copie devient sa révision R0001 ; la source n'est jamais modifiée."""
        qui = auteur or auteur_par_defaut()
        d = self._charger()
        with self._verrou():
            d = self._lire() or d
            nom = self._nom_libre(d, nom)
            donnees, provenance = self._source(d, source, revision)
            ident = self._nouvel_identifiant(d)
            depot = Depot(self.base, ident, stockage=self.stockage)
            libelle = (f"Création par copie du socle livré ({provenance['source_version'] or 'sans version'})"
                       if source == SOCLE else
                       f"Création par copie de « {provenance['source_nom']} »"
                       + (f" R{provenance['source_revision']:04d}" if provenance["source_revision"] else ""))
            try:
                depot.stockage.ecrire_json(depot.cle_catalogue, donnees["catalogue"], remplacer=False)
                depot.stockage.ecrire_json(depot.cle_modeles, donnees["modeles"], remplacer=False)
                depot.initialiser_copie(qui, (motif.strip() + " — " if motif and motif.strip() else "") + libelle)
            except (OSError, DepotRefuse) as exc:
                raise RegistreRefuse(f"Création du référentiel impossible : {exc}") from exc
            entree = {"ident": ident, "nom": nom, "client": " ".join(str(client or "").split()), "statut": "actif",
                      "cree_le": maintenant(), "cree_par": qui, "emplacement": chemins.cle_referentiel(ident),
                      "stockage": "client", "provenance": provenance,
                      "archive_le": "", "archive_par": "", "motif_archivage": ""}
            d["referentiels"].append(entree)
            d.setdefault("identifiants_attribues", []).append(ident)
            self._modifier(d)
        if source != SOCLE:
            Depot(self.base, source, stockage=self.stockage).tracer(
                "copie", f"Copié vers « {nom} » ({ident})", provenance["source_empreinte"],
                provenance["source_revision"], qui)
        return copy.deepcopy(entree)

    def nom_disponible(self, nom: str, suffixe: str = "import") -> str:
        """Nom libre dérivé de `nom` (lecture seule) : `nom` s'il est libre, sinon « nom (suffixe) », « nom (suffixe
        2) »… Sert à l'import de package : un nom déjà pris n'est jamais repris en silence."""
        d = self._lire() or {"referentiels": []}
        pris = {str(r.get("nom", "")).casefold() for r in d["referentiels"]} | {NOM_ATELIER.casefold()}
        nom = " ".join(str(nom or "").split())[:LONGUEUR_MAX_NOM] or "Référentiel importé"
        candidat, n = nom, 1
        while candidat.casefold() in pris:
            fin = f" ({suffixe})" if n == 1 else f" ({suffixe} {n})"
            candidat, n = nom[:LONGUEUR_MAX_NOM - len(fin)] + fin, n + 1
        return candidat

    def inscrire_import(self, nom: str, client: str, revisions: list[tuple[int, bytes]], provenance: dict,
                        ident: str | None = None, auteur: str = "", motif: str = "") -> dict:
        """Nouveau référentiel venu d'un package (lot 4). `ident` (celui du poste d'origine) est conservé s'il n'a
        jamais été attribué sur ce poste ; `ident=None` attribue un nouvel identifiant (import comme copie). Les
        révisions publiées sont écrites telles quelles (octets et empreintes), la dernière devient la tête. La
        provenance (origine « package ») est enregistrée ; le journal du nouveau référentiel note l'import."""
        qui = auteur or auteur_par_defaut()
        d = self._charger()
        with self._verrou():
            d = self._lire() or d
            nom = self._nom_libre(d, nom)
            if ident is None:
                ident = self._nouvel_identifiant(d)
            else:
                chemins.valider_identifiant(ident)
                pris = set(d.get("identifiants_attribues", [])) | {r.get("ident") for r in d["referentiels"]}
                if ident == ATELIER or ident in pris or self.stockage.existe(chemins.cle_referentiel(ident)):
                    raise RegistreRefuse(f"L'identifiant « {ident} » est déjà attribué sur ce poste : importez le "
                                         "référentiel comme copie.")
            depot = Depot(self.base, ident, stockage=self.stockage)
            try:
                depot.importer_revisions(revisions, qui, motif or "Import de package")
            except (OSError, DepotRefuse) as exc:
                raise RegistreRefuse(f"Import du référentiel impossible : {exc}") from exc
            entree = {"ident": ident, "nom": nom, "client": " ".join(str(client or "").split()), "statut": "actif",
                      "cree_le": maintenant(), "cree_par": qui, "emplacement": chemins.cle_referentiel(ident),
                      "stockage": "client", "provenance": copy.deepcopy(provenance),
                      "archive_le": "", "archive_par": "", "motif_archivage": ""}
            d["referentiels"].append(entree)
            d.setdefault("identifiants_attribues", []).append(ident)
            self._modifier(d)
        return copy.deepcopy(entree)

    # ------------------------------------------------------------------ nom, client, archivage
    def renommer(self, ident: str, nom: str | None = None, client: str | None = None, auteur: str = "") -> dict:
        """Change le nom affiché et/ou le client ; l'identifiant ne change jamais."""
        self._charger()
        with self._verrou():
            d = self._lire()
            if d is None:
                raise RegistreRefuse("Dossier de données non inscriptible : registre des référentiels inchangé.")
            r = self._entree(d, ident)
            avant = (r["nom"], r.get("client", ""))
            if nom is not None:
                r["nom"] = self._nom_libre(d, nom, sauf=ident)
            if client is not None:
                r["client"] = " ".join(str(client).split())
            if (r["nom"], r.get("client", "")) == avant:
                return copy.deepcopy(r)
            self._modifier(d)
        Depot(self.base, ident, stockage=self.stockage).tracer(
            "renommage", f"« {avant[0]} » (client « {avant[1]} ») → « {r['nom']} » (client « {r['client']} »)",
            auteur=auteur)
        return copy.deepcopy(r)

    def _changer_statut(self, ident: str, statut: str, motif: str, auteur: str) -> dict:
        if not (motif or "").strip():
            raise RegistreRefuse("Indiquez le motif.")
        qui = auteur or auteur_par_defaut()
        self._charger()
        depot = Depot(self.base, ident, stockage=self.stockage)
        with self._verrou():
            d = self._lire()
            if d is None:
                raise RegistreRefuse("Dossier de données non inscriptible : registre des référentiels inchangé.")
            r = self._entree(d, ident)
            if r.get("statut") == statut:
                raise RegistreRefuse(f"Le référentiel « {r['nom']} » est déjà {statut}.")
            if statut == "archivé" and ident == d.get("par_defaut", ATELIER):
                raise RegistreRefuse("Le référentiel par défaut ne s'archive pas.")
            try:
                with depot.operation():
                    if statut == "archivé" and depot.brouillon() is not None:
                        raise RegistreRefuse(f"Un brouillon est en cours sur « {r['nom']} » : publiez-le ou "
                                             "supprimez-le avant l'archivage.")
                    r["statut"] = statut
                    r["archive_le"], r["archive_par"] = (maintenant(), qui) if statut == "archivé" else ("", "")
                    r["motif_archivage"] = motif.strip() if statut == "archivé" else ""
                    self._modifier(d)
                    h = depot.head() or {}
                    depot.tracer("archivage" if statut == "archivé" else "désarchivage", motif.strip(),
                                 h.get("empreinte", ""), h.get("revision"), qui, verrouiller=False)
            except DepotRefuse as exc:
                raise RegistreRefuse(str(exc)) from exc
        return copy.deepcopy(r)

    def archiver(self, ident: str, motif: str, auteur: str = "") -> dict:
        return self._changer_statut(ident, "archivé", motif, auteur)

    def desarchiver(self, ident: str, motif: str, auteur: str = "") -> dict:
        return self._changer_statut(ident, "actif", motif, auteur)

