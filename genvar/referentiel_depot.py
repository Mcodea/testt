"""Référentiel métier OGIAS : dépôt versionné d'UN référentiel (types, signaux, règles, modèles).

Depuis le lot 1 du référentiel par client (docs/ARCHITECTURE_REFERENTIELS.md), plusieurs référentiels coexistent :
`Depot()` est celui de l'Atelier (fichiers historiques, comportement inchangé), `Depot(base, ident)` celui d'un autre
référentiel (Referentiel/clients/<ident>/), recensé par genvar/referentiels.py. Toute lecture et écriture passe par
une abstraction de stockage (genvar/stockage.py). Chaque opération du cycle est tracée dans le journal du référentiel
(journal_tracabilite.json, entrées chaînées par empreinte) ; une révision publiée n'est jamais réécrite (écriture
exclusive) et toute altération est détectée par son empreinte (`verifier_revisions`).

Cycle (décision du 9 novembre 2026, module 2 étendu à tout le référentiel) :
    révision publiée ──créer──▶ brouillon ──modifier / importer Excel──▶ contrôler ──valider──▶ publier ▶ révision n+1

- La révision PUBLIÉE est celle des fichiers en service (catalogue.json et referentiel_modeles.json du dossier de
  données). Elle n'est jamais modifiée directement : toute modification passe par le brouillon.
- Un seul brouillon à la fois, enregistré sur disque (brouillon.json) ; il garde l'empreinte de la révision dont il
  part : si la révision publiée change entre-temps, la publication est refusée.
- Valider fige l'empreinte du brouillon ; toute modification ultérieure annule la validation.
- Publier écrit les deux fichiers sous verrou, avec retour à l'état antérieur en cas d'échec, archive la révision
  (revisions/Rnnnn.json, immuable : jamais réécrite) et met à jour head.json. Un fichier en service modifié hors de ce cycle est
  détecté (empreinte) et bloque toute publication.
- Restaurer une ancienne révision crée un NOUVEAU brouillon : l'historique n'est jamais réécrit.
- Les ouvrages ne sont jamais lus ni modifiés ici : chacun garde son référentiel figé et l'adopte sur décision.
- Excel n'est qu'une interface d'échange (referentiel_excel) : la vérité est ce dépôt JSON. Aucune formule, macro
  ou lien externe n'est accepté dans un classeur importé ; une règle qui exige un algorithme reste décrite en texte.
"""
import copy
import hashlib
import json
import os
import zipfile
from contextlib import ExitStack, contextmanager
from datetime import datetime

from . import chemins, dictionnaire_es as _dico, lexique as _lexique, modeles as _modeles, politique_materiel
from .catalogue import Catalogue, PRESENCES, FAMILLES_CATALOGUE, TYPES_LOGIQUES, anomalies_interne
from .stockage import StockageLocal

JOURNAL = "journal_tracabilite.json"            # journal de traçabilité, un par référentiel (dans son dossier)

CHAMPS_INSTALLATION = {"adresse", "adresses", "voie", "module", "phys_min", "phys_max", "signal_min", "signal_max", "signal_type",
                       "brut_min", "brut_max", "analogique", "impulsion", "poids", "adresse_ip", "ip", "password",
                       "mot_de_passe"}


class DepotRefuse(ValueError):
    """Opération refusée ; ni la révision publiée ni le brouillon n'ont été modifiés."""


def _canonique(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def empreinte(donnees):
    return hashlib.sha256(_canonique(donnees).encode("utf-8")).hexdigest()


def maintenant():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def auteur_par_defaut():
    try:
        import getpass
        return os.environ.get("USERNAME") or getpass.getuser()
    except Exception:                                    # noqa: BLE001
        return ""


class Depot:
    """Dépôt versionné d'UN référentiel. `referentiel` : identifiant (genvar/referentiels.py) ; par défaut l'Atelier,
    dont les fichiers restent à leur emplacement historique (catalogue.json, referentiel_modeles.json, Referentiel/).
    Toute lecture et écriture passe par `stockage` (genvar/stockage.py), local par défaut."""

    def __init__(self, base=None, referentiel=None, stockage=None):
        self.base = base or chemins.dossier_donnees()
        self.referentiel = referentiel or chemins.REFERENTIEL_DEFAUT
        self.stockage = stockage or StockageLocal(self.base)
        self.cle_racine = chemins.cle_referentiel(self.referentiel)
        self.cle_catalogue = chemins.cle_catalogue(self.referentiel)
        self.cle_modeles = chemins.cle_modeles(self.referentiel)
        self.cle_head = self._cle("head.json")
        self.cle_brouillon = self._cle("brouillon.json")
        self.cle_journal = self._cle(JOURNAL)
        # chemins absolus, pour l'affichage et les outils d'avant le stockage abstrait
        self.racine = self.stockage.chemin(self.cle_racine)
        self.dossier_revisions = self.stockage.chemin(self._cle("revisions"))
        self.f_head = self.stockage.chemin(self.cle_head)
        self.f_brouillon = self.stockage.chemin(self.cle_brouillon)
        self.f_catalogue = self.stockage.chemin(self.cle_catalogue)
        self.f_modeles = self.stockage.chemin(self.cle_modeles)

    def _cle(self, *parties):
        return "/".join((self.cle_racine,) + parties)

    def _cle_revision(self, numero):
        return self._cle("revisions", f"R{int(numero):04d}.json")

    def _lire(self, cle):
        try:
            d = self.stockage.lire_json(cle)
        except (OSError, ValueError) as exc:
            raise DepotRefuse(f"Fichier du référentiel illisible : {cle.rsplit('/', 1)[-1]}.") from exc
        if not isinstance(d, dict):
            raise DepotRefuse(f"{cle.rsplit('/', 1)[-1]} : objet JSON attendu.")
        return d

    def _ecrire(self, cle, donnees, remplacer=True):
        try:
            self.stockage.ecrire_json(cle, donnees, remplacer=remplacer)
        except FileExistsError as exc:
            raise DepotRefuse(f"{cle.rsplit('/', 1)[-1]} existe déjà : une révision publiée est immuable, elle n'est "
                              "jamais réécrite.") from exc

    # ------------------------------------------------------------------ verrou
    @contextmanager
    def operation(self):
        """Verrou d'opération du référentiel (un seul écrivain à la fois)."""
        with ExitStack() as pile:
            try:
                pile.enter_context(self.stockage.verrou(self._cle(".operation.lock")))
            except FileExistsError as exc:
                raise DepotRefuse("Référentiel occupé : une autre opération est en cours (verrou local).") from exc
            yield

    def _exiger_actif(self):
        """Un référentiel archivé ne reçoit plus de brouillon (désarchivage explicite d'abord)."""
        from . import referentiels
        if referentiels.est_archive(self.stockage, self.referentiel):
            raise DepotRefuse("Référentiel archivé : il reste lisible, mais ne reçoit plus de brouillon. "
                              "Désarchivez-le d'abord.")

    # ------------------------------------------------------------------ journal de traçabilité
    def journal(self):
        """Entrées du journal de traçabilité, de la plus ancienne à la plus récente (liste vide s'il n'existe pas)."""
        if not self.stockage.existe(self.cle_journal):
            return []
        return list(self._lire(self.cle_journal).get("entrees", []))

    def tracer(self, action, motif="", empreinte_="", revision=None, auteur="", verrouiller=True):
        """Ajoute une entrée au journal (qui, quand, quoi, empreinte, motif), chaînée à la précédente par empreinte.
        Au mieux : un journal impossible à écrire n'annule jamais l'opération déjà faite. Ce journal sert la
        traçabilité ; il n'est PAS infalsifiable (aucun droit d'utilisateur, fichier local modifiable)."""
        if not verrouiller:
            self._tracer(action, motif, empreinte_, revision, auteur)
            return
        try:
            with self.operation():
                self._tracer(action, motif, empreinte_, revision, auteur)
        except (OSError, DepotRefuse):
            pass

    def _tracer(self, action, motif, empreinte_, revision, auteur):
        """Ajout au journal, verrou déjà pris ; au mieux (voir `tracer`)."""
        try:
            entrees = self.journal()
            entree = {"numero": len(entrees) + 1, "date": maintenant(), "auteur": auteur or auteur_par_defaut(),
                      "action": action, "motif": motif, "revision": revision, "empreinte": empreinte_ or "",
                      "precedent": empreinte(entrees[-1]) if entrees else ""}
            self._ecrire(self.cle_journal, {"referentiel": self.referentiel, "entrees": entrees + [entree]})
        except (OSError, DepotRefuse):
            pass

    def verifier_journal(self):
        """Ruptures de chaînage du journal (entrée modifiée, retirée ou insérée) ; liste vide si intact."""
        entrees, msg = self.journal(), []
        for i, e in enumerate(entrees):
            attendu = empreinte(entrees[i - 1]) if i else ""
            if e.get("precedent") != attendu or e.get("numero") != i + 1:
                msg.append(f"Journal du référentiel : entrée {i + 1} incohérente (modifiée, retirée ou insérée).")
        return msg

    # ------------------------------------------------------------------ révision publiée
    def publie(self):
        """{"catalogue": {...}, "modeles": {...}} : le référentiel en service. Seul l'Atelier se replie sur le socle
        livré quand ses fichiers n'existent pas encore ; un autre référentiel n'emprunte jamais le socle."""
        atelier = chemins.est_defaut(self.referentiel)
        if self.stockage.existe(self.cle_catalogue):
            c = self._lire(self.cle_catalogue)
            cat = Catalogue(c.get("types", []), c.get("signaux", []), c.get("version", ""), c.get("regles", []))
        elif atelier:
            cat = Catalogue.charger(chemins.fichier_catalogue_origine())
        else:
            raise DepotRefuse("Catalogue du référentiel absent : référentiel incomplet.")
        if self.stockage.existe(self.cle_modeles):
            ref = self._lire(self.cle_modeles)
        elif not atelier:
            raise DepotRefuse("Modèles du référentiel absents : référentiel incomplet.")
        elif os.path.isfile(_modeles.fichier_origine()):
            with open(_modeles.fichier_origine(), encoding="utf-8") as f:
                ref = json.load(f)
        else:
            ref = _modeles.vide()
        return {"catalogue": {"version": cat.version, "types": cat.types, "signaux": cat.signaux, "regles": cat.regles},
                "modeles": ref}

    def head(self):
        return self._lire(self.cle_head) if self.stockage.existe(self.cle_head) else None

    def _coherent(self):
        """Révision publiée + tête ; refuse si les fichiers en service ont été modifiés hors du cycle."""
        p, h = self.publie(), self.head()
        if h is not None:
            if empreinte(p) != h.get("empreinte"):
                raise DepotRefuse("Le référentiel en service a été modifié hors du cycle brouillon → publication "
                                  "(fichier édité à la main ?). Publication bloquée : restaurez une révision ou faites "
                                  "contrôler le fichier.")
            r = self.revision(int(h["revision"]))
            if empreinte(r["donnees"]) != h["empreinte"]:
                raise DepotRefuse("Historique des révisions incohérent : publication bloquée.")
        return p, h

    # ------------------------------------------------------------------ historique
    def revisions(self):
        """[{numero, date, auteur, motif, empreinte}] de la plus récente à la plus ancienne."""
        sortie = []
        for f in reversed(self.stockage.lister(self._cle("revisions"))):
            if f.startswith("R") and f.endswith(".json"):
                try:
                    d = self._lire(self._cle("revisions", f))
                    sortie.append({"numero": d["numero"], "date": d.get("date", ""), "auteur": d.get("auteur", ""),
                                   "motif": d.get("motif", ""), "empreinte": d.get("empreinte", "")[:16]})
                except (DepotRefuse, KeyError):
                    continue
        return sortie

    def revision(self, numero):
        cle = self._cle_revision(numero)
        if not self.stockage.existe(cle):
            raise DepotRefuse(f"Révision R{int(numero):04d} introuvable.")
        d = self._lire(cle)
        if "donnees" not in d:                      # révision archivée par la V0.27 (catalogue + modèles à plat)
            d["donnees"] = {"catalogue": d.get("catalogue", {}), "modeles": d.get("modeles", {})}
            d["empreinte"] = empreinte(d["donnees"])
        if d.get("empreinte") and empreinte(d["donnees"]) != d["empreinte"]:
            raise DepotRefuse(f"Révision R{int(numero):04d} altérée (empreinte).")
        return d

    def verifier_revisions(self):
        """Contrôle d'intégrité de TOUTES les révisions publiées (immuables) et de la tête ; liste des anomalies."""
        msg = []
        numeros = [f[1:-5] for f in self.stockage.lister(self._cle("revisions")) if f.startswith("R") and f.endswith(".json")]
        for n in numeros:
            try:
                d = self.revision(int(n))
                if int(d.get("numero", -1)) != int(n):
                    msg.append(f"Révision R{int(n):04d} : numéro interne {d.get('numero')} différent du fichier.")
            except (DepotRefuse, ValueError) as exc:
                msg.append(str(exc))
        h = self.head()
        if h is not None:
            try:
                if self.revision(int(h["revision"]))["empreinte"] != h.get("empreinte"):
                    msg.append("Tête du référentiel : empreinte différente de la révision publiée.")
            except (DepotRefuse, KeyError, ValueError) as exc:
                msg.append(f"Tête du référentiel : {exc}")
        return msg

    # ------------------------------------------------------------------ échanges par package (lot 4)
    def numeros_revisions(self):
        """Numéros des révisions publiées présentes, du plus ancien au plus récent (lecture seule)."""
        return sorted(int(f[1:-5]) for f in self.stockage.lister(self._cle("revisions"))
                      if len(f) > 6 and f.startswith("R") and f.endswith(".json") and f[1:-5].isdigit())

    def octets_revision(self, numero):
        """Octets exacts du fichier d'une révision publiée (transportés tels quels par un package)."""
        return self.stockage.lire_octets(self._cle_revision(numero))

    @staticmethod
    def lire_revision_octets(octets, numero):
        """Révision publiée lue depuis ses octets : numéro et empreinte contrôlés ; DepotRefuse sinon."""
        try:
            d = json.loads(octets.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise DepotRefuse(f"Révision R{int(numero):04d} illisible.") from exc
        if not isinstance(d, dict):
            raise DepotRefuse(f"Révision R{int(numero):04d} : objet JSON attendu.")
        if "donnees" not in d:                      # révision archivée par la V0.27 (catalogue + modèles à plat)
            d["donnees"] = {"catalogue": d.get("catalogue", {}), "modeles": d.get("modeles", {})}
            d["empreinte"] = d.get("empreinte") or empreinte(d["donnees"])
        if d.get("numero") != int(numero) or empreinte(d["donnees"]) != d.get("empreinte"):
            raise DepotRefuse(f"Révision R{int(numero):04d} altérée (numéro ou empreinte).")
        if not isinstance(d["donnees"].get("catalogue"), dict) or not isinstance(d["donnees"].get("modeles"), dict):
            raise DepotRefuse(f"Révision R{int(numero):04d} incomplète (catalogue ou modèles absents).")
        return d

    def importer_revisions(self, revisions, auteur="", motif="", action="import de package"):
        """Ajoute des révisions publiées venues d'un package (lot 4), OCTETS CONSERVÉS : `revisions` est une liste
        [(numéro, octets)] qui doit prolonger exactement l'historique local (R0001… pour un référentiel nouveau, la
        tête + 1… pour une mise à jour). Une révision existante n'est jamais réécrite (écriture exclusive). Les fichiers
        en service et la tête deviennent la dernière révision. Refusé (rien n'est modifié) : référentiel archivé,
        brouillon en cours, historique local incohérent, Atelier sans historique. Tout ou rien."""
        if not revisions:
            raise DepotRefuse("Aucune révision à importer.")
        with self.operation():
            h = self.head()
            locales = self.numeros_revisions()
            if h is None:
                if locales or chemins.est_defaut(self.referentiel):
                    raise DepotRefuse("Historique local sans tête : import refusé (contrôlez le référentiel).")
                depart = 0
            else:
                self._exiger_actif()
                self._coherent()
                if self.brouillon() is not None:
                    raise DepotRefuse("Un brouillon est en cours : publiez-le ou supprimez-le avant l'import.")
                depart = int(h["revision"])
                if not locales or locales[-1] != depart:
                    raise DepotRefuse("Tête du référentiel différente de sa dernière révision : import refusé.")
            lues = []
            for rang, (numero, octets) in enumerate(revisions):
                if int(numero) != depart + rang + 1:
                    raise DepotRefuse(f"Révision R{int(numero):04d} : l'historique local s'arrête à R{depart:04d}, les "
                                      "révisions importées doivent le prolonger sans trou.")
                lues.append((int(numero), octets, self.lire_revision_octets(octets, numero)))
            derniere = lues[-1][2]
            e = derniere["empreinte"]
            sauvegardes = {c: (self.stockage.lire_octets(c) if self.stockage.existe(c) else None)
                           for c in (self.cle_catalogue, self.cle_modeles, self.cle_head)}
            ecrites = []
            try:
                for numero, octets, _ in lues:
                    cle = self._cle_revision(numero)
                    if self.stockage.existe(cle):
                        raise DepotRefuse(f"R{numero:04d} existe déjà : une révision publiée n'est jamais réécrite.")
                    self.stockage.ecrire_octets(cle, octets, remplacer=False)
                    ecrites.append(cle)
                self._ecrire(self.cle_catalogue, derniere["donnees"]["catalogue"])
                self._ecrire(self.cle_modeles, derniere["donnees"]["modeles"])
                self._ecrire(self.cle_head, {"revision": lues[-1][0], "empreinte": e, "date": maintenant(),
                                             "auteur": derniere.get("auteur", ""), "motif": derniere.get("motif", "")})
                if empreinte(self.publie()) != e or self.verifier_revisions():
                    raise DepotRefuse("Contrôle après import : empreinte inattendue.")
            except Exception:
                for c, octets in sauvegardes.items():
                    if octets is None:
                        self.stockage.supprimer(c)
                    else:
                        self.stockage.ecrire_octets(c, octets)
                for cle in ecrites:
                    self.stockage.supprimer(cle)
                raise
            self._tracer(action, motif, e, lues[-1][0], auteur)
            return {"revision": lues[-1][0], "empreinte": e, "importees": [n for n, _, _ in lues]}

    def initialiser(self):
        """Installation vierge : le référentiel livré est publié comme révision R0001 (V1-3-21). Sans effet si l'historique
        existe déjà ; refuse en silence un dossier non inscriptible (le cycle s'initialisera au premier brouillon)."""
        try:
            with self.operation():
                self._initialiser_historique()
        except (OSError, DepotRefuse):
            return False
        return True

    def initialiser_copie(self, auteur, motif):
        """Référentiel créé par copie (genvar/referentiels.py) : ses fichiers deviennent la révision R0001."""
        with self.operation():
            if self.head() is not None or self.revisions():
                raise DepotRefuse("Historique déjà présent : un référentiel n'est créé qu'une fois.")
            self._initialiser_historique(auteur, motif, "création")

    def _initialiser_historique(self, auteur="", motif="Référentiel en service au démarrage du cycle de révisions",
                                action="initialisation"):
        """Première utilisation : la révision en service devient R0001 (rien n'est modifié)."""
        if self.head() is not None:
            return
        p = self.publie()
        anciennes = self.revisions()
        n = (max(r["numero"] for r in anciennes) + 1) if anciennes else 1
        e = empreinte(p)
        self._ecrire(self._cle_revision(n), {"numero": n, "date": maintenant(), "auteur": auteur, "motif": motif,
                                             "empreinte": e, "donnees": p}, remplacer=False)
        self._ecrire(self.cle_head, {"revision": n, "empreinte": e, "date": maintenant(), "auteur": auteur,
                                     "motif": motif})
        self._tracer(action, motif, e, n, auteur)

    # ------------------------------------------------------------------ brouillon
    def brouillon(self):
        return self._lire(self.cle_brouillon) if self.stockage.existe(self.cle_brouillon) else None

    def _brouillon_exige(self):
        b = self.brouillon()
        if b is None:
            raise DepotRefuse("Aucun brouillon : créez d'abord un brouillon depuis la révision publiée.")
        return b

    def creer_brouillon(self, auteur=""):
        with self.operation():
            self._exiger_actif()
            self._initialiser_historique()
            p, h = self._coherent()
            if self.brouillon() is not None:
                raise DepotRefuse("Un brouillon existe déjà : terminez-le ou abandonnez-le avant d'en créer un autre.")
            b = {"base_revision": int(h["revision"]), "base_empreinte": h["empreinte"], "cree_le": maintenant(),
                 "modifie_le": maintenant(), "auteur": auteur or auteur_par_defaut(), "etat": "brouillon",
                 "empreinte_validee": "", "journal": [], "donnees": p}
            self._ecrire(self.cle_brouillon, b)
            self._tracer("brouillon", f"Brouillon créé depuis R{int(h['revision']):04d}", h["empreinte"],
                         int(h["revision"]), b["auteur"])
            return b

    def restaurer_en_brouillon(self, numero, auteur=""):
        with self.operation():
            self._exiger_actif()
            self._initialiser_historique()
            _, h = self._coherent()
            if self.brouillon() is not None:
                raise DepotRefuse("Un brouillon existe déjà : terminez-le ou abandonnez-le avant une restauration.")
            ancien = self.revision(numero)["donnees"]
            b = {"base_revision": int(h["revision"]), "base_empreinte": h["empreinte"], "cree_le": maintenant(),
                 "modifie_le": maintenant(), "auteur": auteur or auteur_par_defaut(), "etat": "brouillon",
                 "empreinte_validee": "", "restauration_de": int(numero),
                 "journal": [f"{maintenant()} — contenu repris de la révision R{int(numero):04d}"], "donnees": ancien}
            self._ecrire(self.cle_brouillon, b)
            self._tracer("restauration", f"Brouillon repris de la révision R{int(numero):04d}", empreinte(ancien),
                         int(numero), b["auteur"])
            return b

    def abandonner(self):
        """Supprime le brouillon (la révision publiée n'est jamais touchée). Une copie est gardée dans
        `brouillons_supprimes/` (les 5 dernières) pour le récupérer après une erreur ; renvoie son nom."""
        with self.operation():
            if not self.stockage.existe(self.cle_brouillon):
                return ""
            nom = f"brouillon-{datetime.now():%Y%m%d-%H%M%S-%f}.json"
            self.stockage.deplacer(self.cle_brouillon, self._cle("brouillons_supprimes", nom))
            for ancien in self.brouillons_supprimes()[5:]:
                try:
                    self.stockage.supprimer(self._cle("brouillons_supprimes", ancien))
                except OSError:
                    pass
            self._tracer("abandon", f"Brouillon supprimé (copie gardée : {nom})", "", None, "")
            return nom

    def brouillons_supprimes(self):
        """Copies des brouillons supprimés, le plus récent d'abord (lecture seule)."""
        return sorted((f for f in self.stockage.lister(self._cle("brouillons_supprimes")) if f.startswith("brouillon-")),
                      reverse=True)

    def recuperer_brouillon(self, nom):
        """Remet en brouillon une copie supprimée, s'il n'y a pas déjà un brouillon en cours."""
        with self.operation():
            self._exiger_actif()
            if self.stockage.existe(self.cle_brouillon):
                raise DepotRefuse("Un brouillon est déjà en cours : publiez-le ou supprimez-le d'abord.")
            if nom not in self.brouillons_supprimes() or os.path.basename(nom) != nom:
                raise DepotRefuse("Copie de brouillon introuvable.")
            self.stockage.deplacer(self._cle("brouillons_supprimes", nom), self.cle_brouillon)
            self._tracer("récupération", f"Brouillon récupéré depuis {nom}", "", None, "")

    def remplacer_donnees(self, donnees, motif):
        """Nouveau contenu du brouillon (édition à l'écran ou import Excel contrôlé) ; annule la validation."""
        with self.operation():
            b = self._brouillon_exige()
            b["donnees"] = donnees
            b["etat"], b["empreinte_validee"] = "brouillon", ""
            b["modifie_le"] = maintenant()
            b.setdefault("journal", []).append(f"{maintenant()} — {motif}")
            b["journal"] = b["journal"][-200:]
            self._ecrire(self.cle_brouillon, b)
            return b

    # ------------------------------------------------------------------ objets métier
    @staticmethod
    def objets(donnees):
        c = donnees["catalogue"]
        return Catalogue(copy.deepcopy(c["types"]), copy.deepcopy(c["signaux"]), c.get("version", ""),
                         copy.deepcopy(c.get("regles", []))), copy.deepcopy(donnees["modeles"])

    # ------------------------------------------------------------------ contrôles
    def controler(self, donnees=None):
        """{"erreurs": [...], "alertes": [...]} : bloquants et points de conception du brouillon."""
        from . import audit_referentiel
        if donnees is None:
            donnees = self._brouillon_exige()["donnees"]
        cat, ref = self.objets(donnees)
        erreurs = list(cat.anomalies())
        e_mod, a_mod = controler_modeles(ref, cat)
        erreurs += e_mod
        alertes = a_mod + [f"{c.type} — {c.code} : {c.message}" for c in audit_referentiel.auditer(cat) if c.gravite != "Erreur"]
        erreurs += [f"{c.type} — {c.code} : {c.message}" for c in audit_referentiel.auditer(cat) if c.gravite == "Erreur"]
        if politique_materiel.CLE in ref:                # lot 3b : politique de sélection des matériels (facultative)
            e_pol, a_pol = politique_materiel.controler(ref[politique_materiel.CLE], self.referentiel)
            erreurs += e_pol
            alertes += a_pol
        return {"erreurs": erreurs, "alertes": alertes}

    def differences(self, avant=None, apres=None):
        from . import referentiel_excel as rx
        if avant is None:
            avant = self.publie()
        if apres is None:
            apres = self._brouillon_exige()["donnees"]
        e = lambda d: rx.etat(*self.objets(d))
        return (rx.differences(e(avant), e(apres), rx.ouvrages_par_type())
                + politique_materiel.differences(avant.get("modeles"), apres.get("modeles")))

    # ------------------------------------------------------------------ validation et publication
    def valider(self, auteur=""):
        with self.operation():
            b = self._brouillon_exige()
            _, h = self._coherent()
            if b["base_empreinte"] != h["empreinte"]:
                raise DepotRefuse("La révision publiée a changé depuis la création du brouillon : recréez-le.")
            c = self.controler(b["donnees"])
            if c["erreurs"]:
                raise DepotRefuse(f"Validation refusée : {len(c['erreurs'])} erreur(s), dont « {c['erreurs'][0]} ».")
            if empreinte(b["donnees"]) == h["empreinte"]:
                raise DepotRefuse("Le brouillon est identique à la révision publiée : rien à publier.")
            b["etat"], b["empreinte_validee"] = "validé", empreinte(b["donnees"])
            b["valide_par"], b["valide_le"] = auteur or auteur_par_defaut(), maintenant()
            self._ecrire(self.cle_brouillon, b)
            self._tracer("validation", "Brouillon validé", b["empreinte_validee"], None, b["valide_par"])
            return b

    def publier(self, motif, empreinte_attendue, auteur=""):
        if not (motif or "").strip():
            raise DepotRefuse("Indiquez le motif de la révision.")
        with self.operation():
            b = self._brouillon_exige()
            precedent, h = self._coherent()
            if b["base_empreinte"] != h["empreinte"]:
                raise DepotRefuse("La révision publiée a changé depuis la création du brouillon : recréez-le.")
            e = empreinte(b["donnees"])
            if b.get("etat") != "validé" or b.get("empreinte_validee") != e or e != empreinte_attendue:
                raise DepotRefuse("Publication refusée : brouillon non validé, ou modifié depuis sa validation.")
            if self.controler(b["donnees"])["erreurs"]:
                raise DepotRefuse("Publication refusée : le brouillon ne passe plus les contrôles.")
            n = int(h["revision"]) + 1
            cle_rev = self._cle_revision(n)
            if self.stockage.existe(cle_rev):
                raise DepotRefuse("Numéro de révision déjà utilisé : historique à contrôler.")
            donnees = copy.deepcopy(b["donnees"])
            donnees["catalogue"]["version"] = f"R{n:04d} du {datetime.now():%d/%m/%Y} — {motif.strip()[:80]}"
            e = empreinte(donnees)
            qui = auteur or auteur_par_defaut()
            sauvegardes = {c: (self.stockage.lire_octets(c) if self.stockage.existe(c) else None)
                           for c in (self.cle_catalogue, self.cle_modeles, self.cle_head)}
            try:
                self._ecrire(cle_rev, {"numero": n, "date": maintenant(), "auteur": qui, "motif": motif.strip(),
                                       "base": int(h["revision"]), "empreinte": e, "donnees": donnees}, remplacer=False)
                self._ecrire(self.cle_catalogue, donnees["catalogue"])
                self._ecrire(self.cle_modeles, donnees["modeles"])
                self._ecrire(self.cle_head, {"revision": n, "empreinte": e, "date": maintenant(), "auteur": qui,
                                             "motif": motif.strip()})
                if empreinte(self.publie()) != e:
                    raise DepotRefuse("Contrôle après publication : empreinte inattendue.")
            except Exception:
                for c, octets in sauvegardes.items():
                    if octets is None:
                        self.stockage.supprimer(c)
                    else:
                        self.stockage.ecrire_octets(c, octets)
                self.stockage.supprimer(cle_rev)
                raise
            self.stockage.supprimer(self.cle_brouillon)
            self._tracer("publication", motif.strip(), e, n, qui)
            return {"revision": n, "empreinte": e}

    # ------------------------------------------------------------------ état pour l'écran
    def etat(self):
        h = self.head()
        p = self.publie()
        b = self.brouillon()
        try:
            self._coherent()
            incoherence = ""
        except DepotRefuse as exc:
            incoherence = str(exc)
        c = p["catalogue"]
        sortie = {"revision": int(h["revision"]) if h else 0, "publie_le": h.get("date", "") if h else "",
                  "auteur": h.get("auteur", "") if h else "", "motif": h.get("motif", "") if h else "",
                  "empreinte": empreinte(p)[:16], "incoherence": incoherence,
                  "compteurs": {"types": len(c["types"]), "signaux": len(c["signaux"]), "regles": len(c.get("regles", [])),
                                "modeles": len(p["modeles"].get("modeles", {}))},
                  "brouillon": None}
        if b is not None:
            sortie["brouillon"] = {"etat": b["etat"], "base_revision": b["base_revision"], "cree_le": b["cree_le"],
                                   "modifie_le": b["modifie_le"], "auteur": b.get("auteur", ""),
                                   "empreinte": empreinte(b["donnees"]), "empreinte_validee": b.get("empreinte_validee", ""),
                                   "restauration_de": b.get("restauration_de"), "journal": b.get("journal", [])[-20:],
                                   "perime": bool(h) and b["base_empreinte"] != h.get("empreinte")}
        return sortie


# ============================================================================ contrôles des modèles
def controler_modeles(ref, cat):
    """(erreurs, alertes) du référentiel des modèles : index des types, noms, lignes, signaux propres, paramètres
    d'installation interdits (contrôles du module 2 sur le format en service). Un modèle proposé pour plusieurs
    types est une relation historique conservée : alerte, pas erreur."""
    msg, partages = [], []
    types, mods = ref.get("types", {}), ref.get("modeles", {})
    if not isinstance(types, dict) or not isinstance(mods, dict):
        return ["Référentiel des modèles : « types » et « modeles » doivent être des objets."], []
    for code, t in types.items():
        noms = t.get("modeles", [])
        if len(noms) != len(set(noms)):
            msg.append(f"Type de modèles {code} : modèle cité deux fois.")
        for n in noms:
            if n not in mods:
                msg.append(f"Type de modèles {code} : modèle « {n} » introuvable.")
            elif mods[n].get("type") != code:
                partages.append(f"Modèle « {n} » (type {mods[n].get('type')}) proposé aussi pour le type {code}.")
    for nom, m in mods.items():
        if m.get("nom") != nom:
            msg.append(f"Modèle « {nom} » : nom et clé différents.")
        ids, couples = set(), set()
        for l in m.get("lignes", []):
            if l.get("id") in ids:
                msg.append(f"Modèle « {nom} » : identifiant de ligne {l.get('id')} en double.")
            ids.add(l.get("id"))
            c = (l.get("role"), l.get("suffixe"))
            if c in couples:
                msg.append(f"Modèle « {nom} » : ligne {c[0]}_{c[1]} en double.")
            couples.add(c)
        cles = set()
        for s in m.get("signaux", []) or []:
            k = f"{s.get('famille')}_{s.get('code')}"
            if k in cles:
                msg.append(f"Modèle « {nom} » : signal {k} en double.")
            cles.add(k)
            if s.get("famille") not in FAMILLES_CATALOGUE or s.get("presence") not in PRESENCES:
                msg.append(f"Modèle « {nom} », signal {k} : famille ou présence inconnue.")
            if s.get("famille") == "ES" and s.get("es") not in ("ET", "ST", "EA", "SA"):
                msg.append(f"Modèle « {nom} », E/S {k} : nature ET, ST, EA ou SA obligatoire.")
            if s.get("type_logique") and s.get("type_logique") not in TYPES_LOGIQUES:
                msg.append(f"Modèle « {nom} », signal {k} : type logique inconnu.")
            for m_interne in anomalies_interne(s):
                msg.append(f"Modèle « {nom} », signal {k} : {m_interne}.")
        for champ in _champs_installation(m):
            msg.append(f"Modèle « {nom} » : « {champ} » est un paramètre d'installation, il appartient à la fiche "
                       "de l'équipement, pas au référentiel.")
        for l in m.get("lignes", []):
            if _lexique.alerte(l.get("suffixe")):
                partages.append(f"Modèle « {nom} », ligne {l.get('role')}_{l.get('suffixe')} : "
                                f"{_lexique.ALERTE_LONGUEUR} (plus de {_lexique.LONGUEUR_MAX_SUFFIXE} caractères).")
    e_lex, a_lex = _lexique.controler(ref.get("lexique", []))
    e_dic, a_dic = _dico.controler(ref.get("dictionnaire_es", []))
    a_dic += _dico.codes_non_standard(getattr(cat, "signaux", []), ref.get("dictionnaire_es", []))
    a_dic += _dico.codes_hors_regle_3_lettres(ref.get("dictionnaire_es", []), _dictionnaire_livre())
    if cat is not None and ref.get("correspondances"):
        from .adoption import controler_correspondances
        e_dic += controler_correspondances(ref["correspondances"], cat)
    return msg + e_lex + e_dic, partages + a_lex + a_dic


def _dictionnaire_livre():
    """Dictionnaire des E/S livré avec le programme : référence des codes existants (P3). Vide s'il est illisible."""
    try:
        with open(_modeles.fichier_origine(), encoding="utf-8") as f:
            return json.load(f).get("dictionnaire_es", [])
    except (OSError, ValueError, AttributeError):
        return []


def _champs_installation(objet, trouves=None):
    trouves = set() if trouves is None else trouves
    if isinstance(objet, dict):
        for k, v in objet.items():
            if k in CHAMPS_INSTALLATION:
                trouves.add(k)
            _champs_installation(v, trouves)
    elif isinstance(objet, list):
        for v in objet:
            _champs_installation(v, trouves)
    return sorted(trouves)


# ============================================================================ classeur : garde-fous
def classeur_sain(chemin):
    """Refuse formules, macros et liens externes dans un classeur importé (aucun calcul n'est exécuté)."""
    try:
        with zipfile.ZipFile(chemin) as z:
            noms = z.namelist()
            if any(n.lower().endswith("vbaproject.bin") for n in noms):
                raise DepotRefuse("Classeur refusé : il contient des macros.")
            if any(n.startswith("xl/externalLinks/") for n in noms):
                raise DepotRefuse("Classeur refusé : il contient des liens vers d'autres classeurs.")
            for n in noms:
                if n.startswith("xl/worksheets/") and n.endswith(".xml"):
                    xml = z.read(n)
                    if b"<f>" in xml or b"<f " in xml or b"<f/>" in xml:
                        raise DepotRefuse(f"Classeur refusé : formule dans {n.split('/')[-1]} (valeurs seulement).")
    except zipfile.BadZipFile as exc:
        raise DepotRefuse("Classeur illisible (fichier .xlsx attendu).") from exc


# ============================================================================ édition du brouillon (écran)
CHAMPS_SIGNAL_EDITABLES = ("information", "type_logique", "unite", "es", "alarme", "presence", "option", "statut",
                           "remarque", "organe", "source", "logique", "suffixe_es", "libelle_court", "unites_possibles")
CHAMPS_SIGNAL_FACULTATIFS = ("libelle_court", "unites_possibles")   # absents plutôt que vides (06/12/2026)
CHAMPS_REGLE_EDITABLES = ("libelle", "si", "propose", "mode", "logique", "gouvernance")
CHAMPS_TYPE_EDITABLES = ("designation", "categorie", "famille_biblio", "domaine", "options", "remarque")


def _signal_par_id(donnees, ident):
    """« TYPE.FAMILLE_CODE » (signal du type) → (index, signal)."""
    try:
        t, cle = ident.split(".", 1)
        fam, code = cle.split("_", 1)
    except ValueError as exc:
        raise DepotRefuse(f"Identifiant de signal « {ident} » illisible (TYPE.FAMILLE_CODE).") from exc
    for i, s in enumerate(donnees["catalogue"]["signaux"]):
        if s.get("type") == t and s.get("famille") == fam and s.get("code") == code:
            return i, s
    raise DepotRefuse(f"Signal {ident} absent du brouillon.")


def _nettoyer(champs, autorises):
    inconnus = set(champs) - set(autorises)
    if inconnus:
        raise DepotRefuse(f"Champ(s) non modifiable(s) : {', '.join(sorted(inconnus))}. Les identifiants ne se "
                          "renomment pas : supprimez puis recréez.")
    sortie = {}
    for k, v in champs.items():
        if k in ("si", "propose", "options", "unites_possibles"):
            v = [str(x).strip() for x in (v.split(";") if isinstance(v, str) else v) if str(x).strip()]
            if k not in ("options", "unites_possibles"):
                v = [x.upper() for x in v]
        elif k == "alarme":
            v = bool(v) and str(v).lower() not in ("non", "false", "0")
        elif isinstance(v, str):
            v = v.strip()
            if k in ("type_logique", "organe", "source", "suffixe_es"):
                v = v.upper()
        sortie[k] = v
    return sortie


def _sans_facultatif_vide(s):
    for k in CHAMPS_SIGNAL_FACULTATIFS:
        if k in s and not s[k]:
            del s[k]


def editer(donnees, action, cible="", champs=None):
    """Applique une modification élémentaire à une COPIE des données du brouillon et la renvoie avec un libellé
    de journal. Les contrôles complets sont faits à la validation ; ici, seulement l'intégrité des identifiants."""
    d = copy.deepcopy(donnees)
    champs = dict(champs or {})
    cat = d["catalogue"]
    if action == "modifier_signal":
        i, s = _signal_par_id(d, cible)
        s.update(_nettoyer(champs, CHAMPS_SIGNAL_EDITABLES))
        _sans_facultatif_vide(s)
        return d, f"signal {cible} modifié"
    if action == "ajouter_signal":
        t, fam, code = (str(champs.pop(k, "")).strip().upper() for k in ("type", "famille", "code"))
        if not (t and fam and code):
            raise DepotRefuse("Type, famille et code obligatoires pour un nouveau signal.")
        if not any(x["code"] == t for x in cat["types"]):
            raise DepotRefuse(f"Type {t} absent du brouillon.")
        if fam not in FAMILLES_CATALOGUE:
            raise DepotRefuse(f"Famille {fam} inconnue.")
        if any(s["type"] == t and s["famille"] == fam and s["code"] == code for s in cat["signaux"]):
            raise DepotRefuse(f"{t}.{fam}_{code} existe déjà.")
        s = {"type": t, "information": "", "famille": fam, "code": code, "type_logique": "BOOL", "unite": "",
             "es": "Interne", "alarme": False, "presence": "Option", "option": "", "statut": "Validé", "remarque": "",
             "organe": "", "source": "", "logique": ""}
        s.update(_nettoyer(champs, CHAMPS_SIGNAL_EDITABLES))
        _sans_facultatif_vide(s)
        rang = max([i for i, x in enumerate(cat["signaux"]) if x["type"] == t] + [len(cat["signaux"]) - 1])
        cat["signaux"].insert(rang + 1, s)
        return d, f"signal {t}.{fam}_{code} ajouté"
    if action == "supprimer_signal":
        i, s = _signal_par_id(d, cible)
        cle = f"{s['famille']}_{s['code']}"
        utilise = [r["id"] for r in cat.get("regles", []) if r.get("type") == s["type"] and cle in r.get("si", []) + r.get("propose", [])]
        if utilise:
            raise DepotRefuse(f"{cible} est utilisé par la règle {utilise[0]} : modifiez d'abord la règle.")
        del cat["signaux"][i]
        return d, f"signal {cible} supprimé"
    if action in ("modifier_regle", "supprimer_regle"):
        i = next((k for k, r in enumerate(cat.get("regles", [])) if r.get("id") == cible), None)
        if i is None:
            raise DepotRefuse(f"Règle {cible} absente du brouillon.")
        if action == "supprimer_regle":
            del cat["regles"][i]
            return d, f"règle {cible} supprimée"
        cat["regles"][i].update(_nettoyer(champs, CHAMPS_REGLE_EDITABLES))
        return d, f"règle {cible} modifiée"
    if action == "ajouter_regle":
        rid, t = str(champs.pop("id", "")).strip().upper(), str(champs.pop("type", "")).strip().upper()
        if not rid or not t:
            raise DepotRefuse("Identifiant et type obligatoires pour une nouvelle règle.")
        if any(r.get("id") == rid for r in cat.get("regles", [])):
            raise DepotRefuse(f"La règle {rid} existe déjà.")
        r = {"id": rid, "type": t, "libelle": "", "si": [], "propose": [], "mode": "proposition", "logique": ""}
        r.update(_nettoyer(champs, CHAMPS_REGLE_EDITABLES))
        cat.setdefault("regles", []).append(r)
        return d, f"règle {rid} ajoutée"
    if action in ("ajouter_lexique", "modifier_lexique", "supprimer_lexique"):
        lex = d["modeles"].setdefault("lexique", [])
        cle = _lexique.normaliser(cible if action != "ajouter_lexique" else champs.get("mot", ""))
        i = next((k for k, e in enumerate(lex) if _lexique.normaliser(e.get("mot")) == cle), None)
        if not cle:
            raise DepotRefuse("Mot ou expression du lexique obligatoire.")
        if action == "ajouter_lexique":
            if i is not None:
                raise DepotRefuse(f"« {champs.get('mot')} » est déjà dans le lexique.")
            inconnus = set(champs) - {"mot", "abreviation", "nature", "dictionnaire_es"}
            if inconnus:
                raise DepotRefuse(f"Champ(s) inconnu(s) : {', '.join(sorted(inconnus))}.")
            lex.append(_lexique.entree(champs.get("mot"), champs.get("abreviation"), champs.get("nature"),
                                       champs.get("dictionnaire_es")))
            return d, f"lexique « {champs.get('mot')} » ajouté"
        if i is None:
            raise DepotRefuse(f"« {cible} » absent du lexique du brouillon.")
        if action == "supprimer_lexique":
            del lex[i]
            return d, f"lexique « {cible} » supprimé"
        inconnus = set(champs) - {"abreviation", "nature", "dictionnaire_es"}
        if inconnus:
            raise DepotRefuse(f"Champ(s) non modifiable(s) : {', '.join(sorted(inconnus))}. Le mot ne se renomme "
                              "pas : supprimez puis recréez.")
        e = lex[i]
        lex[i] = _lexique.entree(e["mot"], champs.get("abreviation", e.get("abreviation")),
                                 champs.get("nature", e.get("nature")), champs.get("dictionnaire_es", e.get("dictionnaire_es")))
        return d, f"lexique « {cible} » modifié"
    if action in ("ajouter_correspondance", "supprimer_correspondance"):
        corr = d["modeles"].setdefault("correspondances", [])
        if action == "ajouter_correspondance":
            inconnus = set(champs) - {"type", "ancienne", "type_nouveau", "nouvelle", "motif"}
            if inconnus:
                raise DepotRefuse(f"Champ(s) inconnu(s) : {', '.join(sorted(inconnus))}.")
            c = {k: str(champs.get(k) or "").strip().upper() for k in ("type", "ancienne", "type_nouveau", "nouvelle")}
            c["type_nouveau"] = c["type_nouveau"] or c["type"]
            c["motif"] = str(champs.get("motif") or "").strip()
            if not (c["type"] and c["ancienne"] and c["nouvelle"]):
                raise DepotRefuse("Type, ancienne clé et nouvelle clé obligatoires.")
            if not c["motif"]:
                raise DepotRefuse("Le motif de la correspondance est obligatoire.")
            if any((x.get("type"), x.get("ancienne")) == (c["type"], c["ancienne"]) for x in corr):
                raise DepotRefuse(f"{c['type']}.{c['ancienne']} a déjà une correspondance (ambiguïté refusée).")
            corr.append(c)
            return d, f"correspondance {c['type']}.{c['ancienne']} → {c['type_nouveau']}.{c['nouvelle']} ajoutée"
        i = next((k for k, x in enumerate(corr) if f"{x.get('type')}.{x.get('ancienne')}" == str(cible).upper()), None)
        if i is None:
            raise DepotRefuse(f"Correspondance {cible} absente du brouillon (forme TYPE.ANCIENNE_CLE).")
        del corr[i]
        return d, f"correspondance {cible} supprimée"
    if action in ("ajouter_code_es", "modifier_code_es", "supprimer_code_es"):
        dico = d["modeles"].setdefault("dictionnaire_es", [])
        cle = (_dico.cle(_dico.entree(champs.get("code"), champs.get("nature"))) if action == "ajouter_code_es"
               else str(cible).strip().upper())
        i = next((k for k, e in enumerate(dico) if _dico.cle(e) == cle), None)
        if action == "ajouter_code_es":
            inconnus = set(champs) - {"code", "nature", "libelle", "categorie", "teletransmission", "types"}
            if inconnus:
                raise DepotRefuse(f"Champ(s) inconnu(s) : {', '.join(sorted(inconnus))}.")
            nouvelle = _dico.entree(**champs)
            erreurs = _dico.controler([nouvelle])[0]
            if erreurs:
                raise DepotRefuse(erreurs[0])
            if i is not None:
                raise DepotRefuse(f"Le code {cle} existe déjà dans le dictionnaire des E/S.")
            dico.append(nouvelle)
            return d, f"code {cle} ajouté au dictionnaire des E/S"
        if i is None:
            raise DepotRefuse(f"Code {cible} absent du dictionnaire des E/S du brouillon (forme NATURE.CODE).")
        if action == "supprimer_code_es":
            del dico[i]
            return d, f"code {cle} supprimé du dictionnaire des E/S"
        inconnus = set(champs) - {"libelle", "categorie", "teletransmission", "types"}
        if inconnus:
            raise DepotRefuse(f"Champ(s) non modifiable(s) : {', '.join(sorted(inconnus))}. Un code ne se renomme "
                              "pas : supprimez puis recréez.")
        dico[i] = _dico.entree(dico[i]["code"], dico[i]["nature"], **{k: champs.get(k, dico[i].get(k))
                                                                       for k in ("libelle", "categorie",
                                                                                 "teletransmission", "types")})
        return d, f"code {cle} modifié dans le dictionnaire des E/S"
    if action == "modifier_type":
        type_objet = next((x for x in cat["types"] if x["code"] == cible), None)
        if type_objet is None:
            raise DepotRefuse(f"Type {cible} absent du brouillon.")
        type_objet.update(_nettoyer(champs, CHAMPS_TYPE_EDITABLES))
        return d, f"type {cible} modifié"
    raise DepotRefuse(f"Modification « {action} » inconnue.")


# ============================================================================ vue de consultation
def modeles_utilises() -> dict[str, list[str]]:
    """{nom de modèle: [repères des ouvrages enregistrés qui l'emploient]} (lecture seule)."""
    sortie: dict[str, list[str]] = {}
    try:
        from . import projets
        for f in projets.lister():
            try:
                with open(f.chemin, encoding="utf-8") as h:
                    o = json.load(h)
            except (OSError, ValueError):
                continue
            o = o.get("ouvrage", o)
            for nom in sorted({e.get("modele") for e in o.get("equipements", []) if e.get("modele")}):
                sortie.setdefault(nom, []).append(f.repere)
    except Exception:                                   # noqa: BLE001 — un dossier illisible ne bloque rien
        return sortie
    return sortie


def ouvrages_utilisant():
    """{type: [{repere, revision}]} des ouvrages enregistrés (lecture seule des fichiers de projets)."""
    sortie: dict[str, list[dict]] = {}
    try:
        from . import projets
        for f in projets.lister():
            try:
                with open(f.chemin, encoding="utf-8") as h:
                    d = json.load(h)
            except (OSError, ValueError):
                continue
            o = d.get("ouvrage", d)
            version = (o.get("catalogue_snapshot") or {}).get("version", "") or "non figée (jamais enregistré)"
            for t in sorted({e.get("type") for e in o.get("equipements", [])}):
                n = sum(1 for e in o.get("equipements", []) if e.get("type") == t)
                sortie.setdefault(t, []).append({"repere": f.repere, "revision": version, "equipements": n})
    except Exception:                                   # noqa: BLE001 — information de confort
        return {}
    return sortie


def vue(donnees, reference=None):
    """Données de l'écran Référentiel, par type du catalogue. `reference` (révision publiée) sert à marquer ce
    que le brouillon a changé."""
    from . import audit_referentiel
    from .regles import regles_du_type
    cat, ref = Depot.objets(donnees)
    modifies = set()
    if reference is not None:
        from . import referentiel_excel as rx
        for x in rx.differences(rx.etat(*Depot.objets(reference)), rx.etat(cat, ref)):
            modifies.add((x["objet"], x["id"]))
    audit: dict[str, list[dict]] = {}
    for c in audit_referentiel.auditer(cat):
        audit.setdefault(c.type, []).append(c.dict())
    usages = ouvrages_utilisant()
    types = []
    for t in cat.types:
        code = t["code"]
        sig = cat.signaux_du_type(code, avec_ecartes=True)
        ident = lambda s: f"{code}.{s['famille']}_{s['code']}"
        porte = lambda s: s.get("famille") == "ES" or s.get("es") in ("ET", "ST", "EA", "SA")
        lignes_sig = [dict(s, id=ident(s), modifie=("signal", ident(s)) in modifies, physique=porte(s)) for s in sig]
        noms = list(dict.fromkeys(list(ref.get("types", {}).get(code, {}).get("modeles", [])) +
                                  [n for n, m in ref.get("modeles", {}).items() if m.get("type") == code]))
        mods = [{"nom": n, "statut": ref["modeles"][n].get("statut", "à valider"),
                 "lignes": ref["modeles"][n].get("lignes", []), "signaux_propres": "signaux" in ref["modeles"][n],
                 "modifie": ("modèle", n) in modifies or any(o == "ligne de modèle" for o, _ in modifies)}
                for n in noms if n in ref.get("modeles", {})]
        regles = [dict(r, modifie=("règle", r.get("id")) in modifies) for r in regles_du_type(cat, code)]
        types.append({"code": code, "designation": t.get("designation", ""), "domaine": t.get("domaine", ""),
                      "categorie": t.get("categorie", ""), "options": t.get("options", []),
                      "archivable": code in ref.get("types", {}),
                      "archive": bool(ref.get("types", {}).get(code, {}).get("archive")),
                      "modifie": ("type", code) in modifies or any(o == "signal" and i.startswith(code + ".") for o, i in modifies)
                      or any(r["modifie"] for r in regles),
                      "es": [s for s in lignes_sig if s["physique"]], "fonctionnelles": [s for s in lignes_sig if not s["physique"] or s["famille"] != "ES"],
                      "regles": regles, "modeles": mods, "audit": audit.get(code, []), "usages": usages.get(code, [])})
    return {"types": types, "nb_modifications": len(modifies),
            "lexique": [dict(e, cle=_lexique.normaliser(e.get("mot"))) for e in ref.get("lexique", [])],
            "dictionnaire_es": [dict(e, cle=_dico.cle(e)) for e in ref.get("dictionnaire_es", [])],
            "correspondances": [dict(e, cle=f"{e['type']}.{e['ancienne']}") for e in ref.get("correspondances", [])]}
