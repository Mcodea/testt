"""Génère REGLES_DE_NOMMAGE.md depuis le code et le référentiel livrés (cahier V1-9-09).

    py outils/documenter_regles_nommage.py            # écrit le fichier
    py outils/documenter_regles_nommage.py --verifier # échoue si le fichier n'est pas à jour
"""
import os
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
from genvar import charte, chemins, cibles, coherence, identifiants, nommage     # noqa: E402
from genvar.catalogue import DOMAINES, SIGNIFICATION_FAMILLES, Catalogue   # noqa: E402
from genvar.modele import LONGUEUR_MAX_LIBELLE, LONGUEUR_MAX_NOM          # noqa: E402

FICHIER = RACINE / "REGLES_DE_NOMMAGE.md"


def _exemple_variables(catalogue):
    """Noms réels produits par le moteur pour une pompe PM01 d'un ouvrage fictif (aucune donnée réelle)."""
    from sorep_web.serveur import Application
    ancien = os.environ.get("SOREP_DATA_DIR")
    with tempfile.TemporaryDirectory(prefix="ogias-nommage-") as tmp:
        os.environ["SOREP_DATA_DIR"] = tmp
        try:
            app = Application()
            app.appeler("nouveau", {"mode": "Neuf"})
            app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
            app.appeler("fiche_ouvrage", {"action": "creer", "identification": {
                "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "01", "libelle": "Exemple",
                "automate": "Sch - M580", "revision": "A"}})
            ident = app.appeler("ajouter_equipement", {"type": "PM", "numero": "01", "se": "00"})["ident"]
            app.appeler("decider_proposition", {"ident_eq": ident, "decision": "retenir"})
            return [(v.famille, v.nom) for v in app.s.variables()], app.s.ouvrage.repere(app.s.ouvrage.equipement(ident))
        finally:
            if ancien is None:
                os.environ.pop("SOREP_DATA_DIR", None)
            else:
                os.environ["SOREP_DATA_DIR"] = ancien


PARTIES = {"ouvrage": "ouvrage", "equipement": "équipement", "les deux": "ouvrage ou équipement"}


def generer() -> str:
    cat = Catalogue.charger(chemins.fichier_catalogue_origine())
    c = charte.CHARTE_OGIAS
    ex = charte.exemple(c)
    variables, repere = _exemple_variables(cat)
    exemples = {}
    for famille, nom in variables:
        exemples.setdefault(famille, nom)
    familles = sorted({s["famille"] for s in cat.signaux})
    l = ["# Règles de nommage OGIAS", "",
         f"Document généré par `outils/documenter_regles_nommage.py` depuis le code et le référentiel livrés "
         f"(« {cat.version} ») : ne pas modifier à la main. Les exemples sont fictifs (lieu XTST).", "",
         "## 1. Repères", "",
         "La charte de nommage est un réglage propre à chaque utilisateur (Outils › Standards d'ingénierie). OGIAS "
         "livre seulement une charte d'EXEMPLE (standard « Exemple OGIAS »), à copier et adapter ; ce n'est pas une "
         "norme :", ""]
    l += [f"- {x}" for x in charte.decrire(c)]
    l += ["", f"Exemple : ouvrage **{ex['ouvrage']}**, équipement **{ex['equipement']}** "
          f"(longueur maximale d'un repère : {charte.LONGUEUR_MAX_REPERE} caractères).", ""]
    l += ["Chaque client compose son propre format (Outils › Standards › « Nouveau standard… » › « Composer le format "
          "du repère… ») en choisissant ses segments dans le catalogue ci-dessous, dans l'ordre voulu, avec un "
          f"séparateur et une longueur exacte par segment ; le repère ne dépasse jamais {charte.LONGUEUR_MAX_REPERE} "
          "caractères :", "", "| Segment | Partie | Longueur réglable | Caractères | Valeur |", "|---|---|---|---|---|"]
    for s in charte.catalogue():
        mini, maxi = s["longueur"]
        l.append(f"| {s['libelle']} | {PARTIES[s['partie']]} | {mini if mini == maxi else f'{mini} à {maxi}'} | "
                 + ", ".join(charte.CARACTERES[x][1] for x in s["caracteres"]) + " | "
                 + (", ".join(charte.SOURCES[x] for x in s["sources"]) or "texte saisi dans la charte") + " |")
    l += [""]
    l += ["## 2. Noms de variables", "",
          "Avec le nommage d'EXEMPLE livré, une variable se nomme **FAMILLE_REPÈRE_CODE** : la famille, le repère "
          "court de l'équipement dans l'ouvrage (sans le lieu), puis le code du signal du référentiel. Ce format, ses "
          "préfixes et ses longueurs se règlent par standard (brique « Nommage des variables » : gabarits, préfixes "
          "par famille et par nature d'E/S, séparateur, casse, longueurs ; voir `docs/AUDIT_OUVERTURE.md` § 6). "
          "Gabarits de l'exemple :", ""]
    l += [f"- {x}" for x in nommage.decrire(nommage.NOMMAGE_EXEMPLE)]
    l += ["",
          f"Exemple, pompe {repere} :", "", "| Famille | Signification | Nom produit |", "|---|---|---|"]
    for f in familles:
        if f in exemples:
            l.append(f"| {f} | {SIGNIFICATION_FAMILLES.get(f, '')} | `{exemples[f]}` |")
    l += ["", f"Avec l'exemple, un nom de variable fait au plus **{LONGUEUR_MAX_NOM} caractères**, n'emploie que des "
          "lettres, des chiffres et le tiret bas simple `_`, et est unique dans l'ouvrage. Le libellé de supervision "
          f"fait au plus {LONGUEUR_MAX_LIBELLE} caractères. Ces longueurs sont celles du STANDARD ; la limite de chaque "
          f"logiciel cible est distincte et signalée à l'export : {cibles.NOM_MAX_CONTROL_EXPERT} caractères par nom "
          f"pour Control Expert (export refusé au-delà, noms cités), {cibles.LIBELLE_MAX_TOPKAPI} caractères par "
          "libellé pour TOPKAPI (avertissement). Aucun nom n'est tronqué en silence.", "",
          "OGIAS ne renomme jamais une variable de lui-même : un nom en collision est signalé, pas modifié.", "",
          "### Règles d'un identifiant de variable (IEC 61131-3, Control Expert)", "",
          "Quel que soit le standard, un nom de variable produit par OGIAS respecte les règles d'un identifiant "
          "(`genvar/identifiants.py`, lot O4) :", ""]
    l += [f"- {x} ;" for x in identifiants.REGLES[:-1]] + [f"- {identifiants.REGLES[-1]}.", ""]
    l += ["Ces règles s'appliquent au gabarit, aux préfixes et au séparateur du nommage (séparateur « - » ou « . » "
          "refusé), aux codes qui entrent dans un nom, et aux noms produits (R-NOM-01 à R-NOM-03, R-NOM-06). Un "
          "standard dont la charte et le nommage produiraient ensemble un nom refusé (séparateur « - » ou « . » du "
          "repère repris par {repere}, repère commençant par un chiffre en tête du nom) est refusé : le repère n'est "
          "jamais transformé en silence.", "",
          f"Mots réservés ({len(identifiants.MOTS_RESERVES)}, comparés sans tenir compte de la casse ; sources : "
          "IEC 61131-3 éd. 2 et 3, mots-clés, types, opérateurs IL, qualificatifs SFC, fonctions et blocs standard ; "
          "Control Expert, mots-clés réservés) : "
          + ", ".join(f"`{m}`" for m in sorted(identifiants.MOTS_RESERVES)) + ".", "",
          "## 3. Règles de contrôle sur les noms", "", "| Règle | Titre | Gravité | Où corriger |", "|---|---|---|---|"]
    for r in coherence.REGLES.values():
        if r.code.startswith(("R-NOM-", "R-OUV-0")) or r.code in ("R-EQ-06", "R-EQ-07"):
            l.append(f"| {r.code} | {r.titre} | {r.gravite} | {r.corriger} |")
    l += ["", "## 4. Types d'équipement du référentiel", "", f"{len(cat.types)} types.", ""]
    for d in DOMAINES + ["Autres"]:
        types = [t for t in cat.types if (t.get("domaine") or "Autres") == d]
        if types:
            l += [f"**{d}** : " + ", ".join(f"`{t['code'].replace('--', '')}` {t['designation']}" for t in types), ""]
    return "\n".join(l).rstrip() + "\n"


def main(argv):
    texte = generer()
    if "--verifier" in argv:
        if not FICHIER.is_file() or FICHIER.read_text(encoding="utf-8") != texte:
            print("REGLES_DE_NOMMAGE.md n'est pas à jour : py outils/documenter_regles_nommage.py")
            return 1
        return 0
    FICHIER.write_text(texte, encoding="utf-8", newline="\n")
    print(f"Écrit : {FICHIER}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
