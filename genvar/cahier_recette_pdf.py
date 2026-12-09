"""Mise en page PDF du cahier de recette entrées-sorties et matériel automatismes (lot O9).

Produit directement par ReportLab (BSD), sans Word ni LibreOffice installé : même contenu que le Word
(`cahier_recette.contenu`), A4 portrait, marges 12 mm, page de garde sans en-tête, en-tête (logo, titre, référence)
et pied de page (texte, « Page X / Y ») sur les pages suivantes, sommaire avec numéros de page, tableaux denses à
en-tête répété. Polices standard du PDF (Helvetica, Courier) : aucun fichier de police embarqué ; un caractère
qu'elles n'ont pas est remplacé par un équivalent lisible, jamais supprimé en silence (« ? » en dernier recours).
Sortie reproductible (`invariant`) : même contenu, mêmes octets.
"""
from __future__ import annotations

import io
import unicodedata
from xml.sax.saxutils import escape

from . import personnalisation
from .cahier_recette import (COLONNES_MATERIEL, COLONNES_RESERVES, COLONNES_SIGNATURES, COLONNES_SITE,
                             LIGNES_RESERVE_MIN, ROLES_SIGNATURE, SECTIONS, TITRE_SITE, cellules_es, centrees_es,
                             colonnes_es)

GRIS_LIGNE = "#A0A8B8"
GRIS_TEXTE = "#5A6680"
ENCRE = "#14243B"
FOND_CLAIR = "#EEF1F6"
FOND_ALERTE = "#FFF4D6"
EQUIVALENTS = {"−": "-", "→": "->", "←": "<-", "≤": "<=", "≥": ">=", "≠": "!=", "×": "x", "□": "[ ]",
               " ": " ", " ": " "}


def texte_pdf(valeur) -> str:
    """Texte représentable par les polices standard (Windows-1252), échappé pour les paragraphes ReportLab."""
    sortie = []
    for c in str(valeur if valeur is not None else ""):
        c = EQUIVALENTS.get(c, c)
        try:
            c.encode("cp1252")
        except UnicodeEncodeError:
            c = unicodedata.normalize("NFKD", c).encode("cp1252", "ignore").decode("cp1252") or "?"
        sortie.append(c)
    return escape("".join(sortie))


def ecrire(chemin: str, doc: dict) -> None:
    """Écrit le cahier `doc` (cahier_recette.contenu) en PDF dans `chemin`."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak, PageTemplate,
                                    Paragraph, Spacer, Table, TableStyle)
    from reportlab.platypus.tableofcontents import TableOfContents

    m = doc["meta"]
    accent = colors.HexColor(m["couleur"])
    sur = colors.HexColor(personnalisation.texte_sur(m["couleur"]))
    gris, ligne, encre = colors.HexColor(GRIS_TEXTE), colors.HexColor(GRIS_LIGNE), colors.HexColor(ENCRE)
    largeur, hauteur = A4
    marge = 12 * mm

    def style(nom, taille=7.0, gras=False, mono=False, couleur=encre, **k):
        police = ("Courier-Bold" if gras else "Courier") if mono else ("Helvetica-Bold" if gras else "Helvetica")
        return ParagraphStyle(nom, fontName=police, fontSize=taille, leading=taille * 1.2, textColor=couleur, **k)
    S = {"cel": style("cel"), "cel_g": style("cel_g", gras=True), "mono": style("mono", 6.8, mono=True),
         "mono_g": style("mono_g", 6.8, gras=True, mono=True), "id": style("id", 5.3, mono=True, couleur=gris),
         "ent": style("ent", 7, gras=True, couleur=sur), "ent_c": style("ent_c", 7, gras=True, couleur=sur, alignment=TA_CENTER),
         "c": style("c", 7, gras=True, alignment=TA_CENTER), "p8": style("p8", 8), "p8g": style("p8g", 8, gras=True),
         "titre": style("titre", 21, gras=True, spaceAfter=3 * mm), "sous": style("sous", 13, gras=True, couleur=accent,
                                                                                 spaceAfter=5 * mm),
         "ent_soc": style("ent_soc", 11, gras=True, couleur=gris, spaceAfter=9 * mm),
         "h1": style("h1", 12, gras=True, spaceBefore=4 * mm, spaceAfter=2 * mm, keepWithNext=1),
         "eq": style("eq", 8.5, gras=True, couleur=accent, spaceBefore=3 * mm, spaceAfter=1 * mm, keepWithNext=1),
         "note": style("note", 6.5, couleur=gris), "toc": style("toc", 10, leftIndent=0)}

    def P(texte, s="cel"):
        return Paragraph(texte_pdf(texte), S[s])

    def tableau(colonnes, lignes, *, entete=True, centrer=(), hauteur=None, fonds=None):
        donnees = ([[Paragraph(texte_pdf(t), S["ent_c" if i in centrer else "ent"]) for i, (t, _) in enumerate(colonnes)]]
                   if entete else []) + lignes
        t = Table(donnees, colWidths=[w * mm for _, w in colonnes], repeatRows=1 if entete else 0,
                  rowHeights=None if hauteur is None else [None] * (1 if entete else 0) + [hauteur] * len(lignes))
        regles = [("GRID", (0, 0), (-1, -1), 0.4, ligne), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                  ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                  ("TOPPADDING", (0, 0), (-1, -1), 1.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6)]
        if entete:
            regles.append(("BACKGROUND", (0, 0), (-1, 0), accent))
        for k, fond in enumerate(fonds or []):
            for i, f in enumerate(fond or []):
                if f:
                    regles.append(("BACKGROUND", (i, k), (i, k), colors.HexColor(f)))
        t.setStyle(TableStyle(regles))
        return t

    def paires(lst, cle=42, taille="p8"):
        lignes = [[P(k, "p8g" if taille == "p8" else "cel_g"), P(v, taille)] for k, v in lst]
        return tableau([("", cle), ("", 186 - cle)], lignes, entete=False, fonds=[[FOND_CLAIR, None]] * len(lignes))

    def logo(lmax, hmax):
        w, h = personnalisation.dimensions(doc["logo"])
        k = min(lmax / w, hmax / h)
        return Image(io.BytesIO(doc["logo"]), width=w * k, height=h * k)

    # ------------------------------------------------------------------ gabarit, en-tête, pied, numérotation
    class Gabarit(BaseDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Paragraph) and flowable.style.name == "h1":
                cle = f"s{len(self.titres)}"
                self.titres.append(cle)
                self.canv.bookmarkPage(cle)
                self.canv.addOutlineEntry(flowable.getPlainText(), cle, level=0)
                self.notify("TOCEntry", (0, flowable.getPlainText(), self.page, cle))

        def handle_documentBegin(self):
            self.titres = []
            super().handle_documentBegin()

    def entete(c, _doc):
        c.saveState()
        haut = hauteur - 8 * mm
        if doc["logo"]:
            w, h = personnalisation.dimensions(doc["logo"])
            k = min(34 * mm / w, 9 * mm / h)
            c.drawImage(ImageReader(io.BytesIO(doc["logo"])), marge, haut - h * k, w * k, h * k, mask="auto")
        elif m["entreprise"]:
            c.setFont("Helvetica-Bold", 7.5)
            c.setFillColor(gris)
            c.drawString(marge, haut - 6 * mm, _brut(m["entreprise"]))
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(encre)
        titre = f"{m['titre_court']}  ·  {m['nature']}"
        c.drawCentredString(largeur / 2, haut - 6 * mm, _brut(titre))
        c.setFont("Courier", 7)
        c.drawRightString(largeur - marge, haut - 6 * mm, _brut(m["reference_doc"]))
        c.setStrokeColor(accent)
        c.setLineWidth(0.8)
        c.line(marge, haut - 10 * mm, largeur - marge, haut - 10 * mm)
        c.setStrokeColor(ligne)
        c.setLineWidth(0.4)
        c.line(marge, 13 * mm, largeur - marge, 13 * mm)
        c.setFont("Helvetica", 7)
        c.setFillColor(gris)
        c.drawString(marge, 9 * mm, _brut(m["pied"] or f"{m['titre_court']} · {m['reference_doc']}"))
        c.restoreState()

    class Toile(canvas.Canvas):
        """Deuxième passage des pages : « Page X / Y » écrit une fois le nombre de pages connu."""
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for etat in self._pages:
                self.__dict__.update(etat)
                if self._pageNumber > 1:
                    self.setFont("Helvetica", 7)
                    self.setFillColor(encre)
                    self.drawRightString(largeur - marge, 9 * mm, f"Page {self._pageNumber} / {total}")
                super().showPage()
            super().save()

    gab = Gabarit(chemin, pagesize=A4, leftMargin=marge, rightMargin=marge, topMargin=22 * mm, bottomMargin=18 * mm,
                  title=f"{m['titre']} ({m['nature']})", author=m["entreprise"] or "OGIAS", subject=m["reference_doc"],
                  creator=f"OGIAS {m['ogias']}", invariant=1, lang="fr-FR")
    cadre_garde = Frame(marge, 15 * mm, largeur - 2 * marge, hauteur - 27 * mm, id="garde", showBoundary=0)
    cadre = Frame(marge, 18 * mm, largeur - 2 * marge, hauteur - 40 * mm, id="corps", showBoundary=0)
    gab.addPageTemplates([PageTemplate(id="garde", frames=[cadre_garde]),
                          PageTemplate(id="corps", frames=[cadre], onPage=entete)])

    # ------------------------------------------------------------------ contenu
    f: list = []
    if doc["logo"]:
        img = logo(70 * mm, 28 * mm)
        img.hAlign = "LEFT"
        f += [img, Spacer(1, 4 * mm)]
    f.append(Paragraph(texte_pdf(m["entreprise"]), S["ent_soc"]) if m["entreprise"] else Spacer(1, 12 * mm))
    f += [P(m["titre"], "titre"), P(m["sous_titre"], "sous"),
          tableau([("", 186)], [[P(m["perimetre_court"], "p8g")]], entete=False, fonds=[[FOND_ALERTE]]),
          Spacer(1, 5 * mm), paires(doc["identification"], 46), Spacer(1, 7 * mm), P("Visa du document", "p8g"),
          Spacer(1, 1.5 * mm),
          tableau(COLONNES_SIGNATURES, [[P(r, "p8"), P(m["redacteur"] if i == 0 else "", "p8"), "", "", ""]
                                        for i, r in enumerate(ROLES_SIGNATURE)], hauteur=11 * mm),
          NextPageTemplate("corps"), PageBreak()]
    sommaire = TableOfContents()
    sommaire.levelStyles = [ParagraphStyle("toc0", fontName="Helvetica", fontSize=10, leading=15, textColor=encre)]
    sommaire.dotsMinLevel = 0
    f += [Paragraph("Sommaire", style("sommaire", 12, gras=True, spaceAfter=3 * mm)), sommaire, Spacer(1, 4 * mm)]
    # 1. objet et périmètre
    f += [Paragraph(f"1. {texte_pdf(SECTIONS[0])}", S["h1"]), paires(doc["perimetre"], 24, "cel")]
    # 2. matériel
    f.append(Paragraph(f"2. {texte_pdf(SECTIONS[1])}", S["h1"]))
    if doc["materiel"]:
        f.append(tableau(COLONNES_MATERIEL, [[P(x["empl"], "mono"), P(x["role"]), P(x["reference"], "mono"),
                                              P(x["designation"]), P(x["voies"], "c"), "", "", ""]
                                             for x in doc["materiel"]], centrer=(4, 5, 6)))
    else:
        f.append(P("Aucun matériel déclaré dans OGIAS pour cet ouvrage : rien à vérifier ici.", "p8"))
    if doc.get("materiel_site"):                          # lot O10 : cahier SAT, matériel saisi par l'opérateur
        f += [Paragraph(texte_pdf(TITRE_SITE), S["eq"]),
              tableau(COLONNES_SITE, [[P(i, "c"), P(x["designation"]), P(x["repere"], "mono"), P(x["reference"]),
                                       P(x["quantite"], "c"), "", "", P(x["observation"])]
                                      for i, x in enumerate(doc["materiel_site"], 1)], centrer=(0, 4, 5, 6))]
    # 3. entrées-sorties
    f += [Paragraph(f"3. {texte_pdf(SECTIONS[2])}", S["h1"]),
          Paragraph("<b>À vérifier</b> · " + texte_pdf(" · ".join(f"{k} : {v}" for k, v in doc["legende"])), S["cel"])]
    mode = m.get("regroupement", "equipement")
    cols = colonnes_es(m["nature"], mode)
    centrer = centrees_es(m["nature"], mode)
    carte = m["nature"] == "FAT" and mode == "carte"
    for g in doc["groupes"]:
        f.append(Paragraph(f"{texte_pdf(g['repere'])}  <font color='{GRIS_TEXTE}' size='8' name='Helvetica'>"
                           f"{texte_pdf(g['libelle']) + ' · ' if g['libelle'] else ''}{len(g['lignes'])} point(s)</font>",
                           S["eq"]))
        lignes = []
        for x in g["lignes"]:
            nom = Paragraph(f"<font name='Courier-Bold' size='6.8'>{texte_pdf(x['nom'])}</font><br/>"
                            f"<font name='Courier' size='5.3' color='{GRIS_TEXTE}'>{texte_pdf(x['id'])}</font>", S["cel"])
            c = cellules_es(x, m["nature"], mode)
            if carte:                                     # N°, voie, nom, équipement, désignation, nature, adresse…
                lignes.append([P(c[0], "c"), P(c[1], "c"), nom, P(c[3], "mono"), P(c[4]), P(c[5], "c"), P(c[6], "mono"),
                               *[P(v, "c") for v in c[7:10]], P(c[10], "note")])
            else:
                lignes.append([P(c[0], "c"), nom, P(c[2]), P(c[3], "c"), P(c[4], "mono"),
                               P(c[5], "c" if m["nature"] == "FAT" else "mono"),
                               P(c[6], "c" if m["nature"] == "FAT" else "cel"),
                               *[P(v, "c") for v in c[7:10]], P(c[10], "note")])
        f.append(tableau(cols, lignes, centrer=centrer))
    # 4. réserves
    f.append(Paragraph(f"4. {texte_pdf(SECTIONS[3])}", S["h1"]))
    res = [[P(i, "c"), Paragraph(f"<font name='Courier' size='5.8'>{texte_pdf(x['id'])}</font><br/>"
                                 f"{texte_pdf(x['point'])}", S["cel"]), P(x["constat"]), "", P(x["visa"], "note")]
           for i, x in enumerate(doc["reserves"], 1)]
    res += [[P(i, "c"), "", "", "", ""] for i in range(len(res) + 1, max(LIGNES_RESERVE_MIN, len(res) + 3) + 1)]
    f.append(tableau(COLONNES_RESERVES, res, centrer=(0,), hauteur=8 * mm))
    # 5. synthèse et signatures : cases à cocher dessinées (cellules encadrées), lisibles à l'impression
    decision = Table([[P("Recette prononcée :", "p8g"), "", P("sans réserve", "p8"), "", P("avec réserves (§ 4)", "p8"),
                       "", P("refusée", "p8")]], colWidths=[34 * mm, 4 * mm, 30 * mm, 4 * mm, 38 * mm, 4 * mm, 30 * mm],
                     rowHeights=[4 * mm], hAlign="LEFT")
    decision.setStyle(TableStyle([("BOX", (i, 0), (i, 0), 0.8, encre) for i in (1, 3, 5)]
                                 + [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 3)]))
    f += [KeepTogether([Paragraph(f"5. {texte_pdf(SECTIONS[4])}", S["h1"]), paires(doc["synthese"], 60),
                        Spacer(1, 4 * mm), decision, Spacer(1, 3 * mm),
                        tableau(COLONNES_SIGNATURES, [[P(r, "p8"), "", "", "", ""] for r in ROLES_SIGNATURE],
                                hauteur=18 * mm)]),
          Spacer(1, 4 * mm), P(f"Édité par OGIAS {m['ogias']} le {m['date']}. {doc['perimetre'][4][1]}", "note")]
    gab.multiBuild(f, canvasmaker=Toile)


def _brut(texte: str) -> str:
    """Texte pour le dessin direct (drawString) : pas d'échappement XML, caractères du cp1252 seulement."""
    return texte_pdf(texte).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
