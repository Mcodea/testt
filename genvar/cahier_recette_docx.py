"""Mise en page Word (.docx) du cahier de recette entrées-sorties et matériel automatismes (lot O9).

Écrit sans bibliothèque externe, comme les classeurs (`export_xlsx`) : un .docx est une archive zip de fichiers XML
(WordprocessingML). On n'écrit que le nécessaire : styles, tableaux à largeur fixe et en-tête de tableau répété,
page de garde sans en-tête, en-tête (logo, titre, référence) et pied de page (texte, « Page X / Y ») sur les pages
suivantes, sommaire en champ Word (mis à jour par F9), logo en image PNG. A4 portrait, marges 12 mm.

Mêmes octets pour le même contenu : date fixe des membres de l'archive, aucun horodatage autre que la date d'édition.
"""
from __future__ import annotations

import zipfile
from collections.abc import Sequence

from . import personnalisation
from .cahier_recette import (COLONNES_MATERIEL, COLONNES_RESERVES, COLONNES_SIGNATURES, COLONNES_SITE,
                             LIGNES_RESERVE_MIN, ROLES_SIGNATURE, SECTIONS, TITRE_SITE, cellules_es, centrees_es,
                             colonnes_es)
from .export_xlsx import DATE_ZIP, _texte_xml

TWIP_MM = 56.6929                   # 1 mm en vingtièmes de point
EMU_MM = 36000                      # 1 mm en EMU (images)
LARGEUR_UTILE = 186                 # mm : 210 - 2 × 12
GRIS_LIGNE = "A0A8B8"
GRIS_TEXTE = "5A6680"
FOND_CLAIR = "EEF1F6"
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')


def _tw(mm: float) -> int:
    return round(mm * TWIP_MM)


def _x(texte) -> str:
    return _texte_xml("" if texte is None else texte)


def _run(texte, *, gras=False, taille=None, couleur=None, mono=False, italique=False) -> str:
    props = ""
    if mono:
        props += '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
    if gras:
        props += "<w:b/>"
    if italique:
        props += "<w:i/>"
    if couleur:
        props += f'<w:color w:val="{couleur.lstrip("#")}"/>'
    if taille:
        props += f'<w:sz w:val="{round(taille * 2)}"/><w:szCs w:val="{round(taille * 2)}"/>'
    return f'<w:r>{f"<w:rPr>{props}</w:rPr>" if props else ""}<w:t xml:space="preserve">{_x(texte)}</w:t></w:r>'


def _p(contenu="", *, style=None, align=None, avant=0, apres=0, garder=False, saut_avant=False) -> str:
    props = ""
    if style:
        props += f'<w:pStyle w:val="{style}"/>'
    if garder:
        props += "<w:keepNext/>"
    if saut_avant:
        props += "<w:pageBreakBefore/>"
    props += f'<w:spacing w:before="{avant}" w:after="{apres}"/>'
    if align:
        props += f'<w:jc w:val="{align}"/>'
    return f"<w:p><w:pPr>{props}</w:pPr>{contenu}</w:p>"


def _image(rid: str, ident: int, largeur_mm: float, hauteur_mm: float) -> str:
    cx, cy = round(largeur_mm * EMU_MM), round(hauteur_mm * EMU_MM)
    return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{ident}" name="Logo {ident}" descr="Logo"/><wp:cNvGraphicFramePr>'
            '<a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr><a:graphic>'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
            f'<pic:cNvPr id="{ident}" name="logo.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>'
            f'<a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr>'
            f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/>'
            '</a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


def taille_logo(octets: bytes, largeur_max: float, hauteur_max: float) -> tuple[float, float]:
    """(largeur, hauteur) en mm du logo réduit dans la boîte donnée, proportions gardées."""
    w, h = personnalisation.dimensions(octets)
    k = min(largeur_max / w, hauteur_max / h)
    return w * k, h * k


def _cellule(contenu: str, largeur_mm: float, *, fond=None, align=None, fusion=0, haut=False) -> str:
    props = f'<w:tcW w:w="{_tw(largeur_mm)}" w:type="dxa"/>'
    if fusion > 1:
        props += f'<w:gridSpan w:val="{fusion}"/>'
    if fond:
        props += f'<w:shd w:val="clear" w:color="auto" w:fill="{fond.lstrip("#")}"/>'
    props += f'<w:vAlign w:val="{"top" if haut else "center"}"/>'
    paragraphes = contenu if contenu.startswith("<w:p>") else _p(contenu, align=align)
    return f"<w:tc><w:tcPr>{props}</w:tcPr>{paragraphes}</w:tc>"


def _tableau(colonnes: Sequence[tuple[str, float]], lignes: list[list[str]], *, accent: str, texte_accent: str,
             taille=7.0, entete=True, hauteur_mm=None, centrer=(), bordures=True, fonds=None, garder=False) -> str:
    """Tableau à largeur fixe ; `lignes` : contenus déjà formés en runs (ou texte brut). En-tête répété."""
    grille = "".join(f'<w:gridCol w:w="{_tw(w)}"/>' for _, w in colonnes)
    bord = ('<w:tblBorders>' + "".join(f'<w:{c} w:val="single" w:sz="4" w:space="0" w:color="{GRIS_LIGNE}"/>'
                                        for c in ("top", "left", "bottom", "right", "insideH", "insideV"))
            + "</w:tblBorders>") if bordures else ('<w:tblBorders>' + "".join(f'<w:{c} w:val="nil"/>' for c in (
                "top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders>")
    xml = (f'<w:tbl><w:tblPr><w:tblW w:w="{_tw(sum(w for _, w in colonnes))}" w:type="dxa"/>{bord}'
           '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="17" w:type="dxa"/><w:left w:w="57" w:type="dxa"/>'
           '<w:bottom w:w="17" w:type="dxa"/><w:right w:w="57" w:type="dxa"/></w:tblCellMar>'
           f'<w:tblLook w:val="04A0"/></w:tblPr><w:tblGrid>{grille}</w:tblGrid>')
    if entete:
        xml += '<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' + "".join(
            _cellule(_p(_run(t, gras=True, taille=taille, couleur=texte_accent), align="center" if i in centrer else None),
                     w, fond=accent) for i, (t, w) in enumerate(colonnes)) + "</w:tr>"
    for k, ligne in enumerate(lignes):
        hauteur = f'<w:trHeight w:val="{_tw(hauteur_mm)}" w:hRule="atLeast"/>' if hauteur_mm else ""
        xml += f"<w:tr><w:trPr><w:cantSplit/>{hauteur}</w:trPr>"
        for i, ((_, w), v) in enumerate(zip(colonnes, ligne)):
            contenu = v if isinstance(v, str) and v.startswith(("<w:r>", "<w:p>")) else _run(v, taille=taille)
            fond = (fonds[k][i] if fonds and fonds[k] else None)
            xml += _cellule(_p(contenu, align="center" if i in centrer else None, garder=garder)
                            if not contenu.startswith("<w:p>") else contenu, w, fond=fond)
        xml += "</w:tr>"
    return xml + "</w:tbl>"


def _paires(paires, accent, texte_accent, largeur_cle=42.0, taille=8.0, garder=False) -> str:
    """Tableau libellé / valeur (identification, périmètre, synthèse) : libellés sur fond clair."""
    lignes = [[_run(k, gras=True, taille=taille), _run(v, taille=taille)] for k, v in paires]
    return _tableau([("", largeur_cle), ("", LARGEUR_UTILE - largeur_cle)], lignes, accent=accent,
                    texte_accent=texte_accent, entete=False, fonds=[[FOND_CLAIR, None]] * len(lignes), garder=garder)


def _titre(numero: int, texte: str, saut=False) -> str:
    return _p(_run(f"{numero}. {texte}"), style="Titre1", garder=True, avant=240, apres=80, saut_avant=saut)


def _document(doc: dict) -> str:
    m = doc["meta"]
    accent = m["couleur"].lstrip("#")
    sur = personnalisation.texte_sur(m["couleur"])
    corps = []
    # ---------------------------------------------------------------- page de garde
    if doc["logo"]:
        lw, lh = taille_logo(doc["logo"], 70, 28)
        corps.append(_p(_image("rIdLogo", 1, lw, lh), avant=0, apres=120))
    if m["entreprise"]:
        corps.append(_p(_run(m["entreprise"], gras=True, taille=12, couleur=GRIS_TEXTE), apres=360))
    else:
        corps.append(_p("", apres=360))
    corps.append(_p(_run(m["titre"]), style="Titre", apres=80))
    corps.append(_p(_run(m["sous_titre"], gras=True, taille=14, couleur=accent), apres=200))
    corps.append(_tableau([("", LARGEUR_UTILE)], [[_run(m["perimetre_court"], gras=True, taille=9)]], accent=accent,
                          texte_accent=sur, entete=False, fonds=[["FFF4D6"]]))
    corps.append(_p("", apres=160))
    corps.append(_paires(doc["identification"], accent, sur, 46, 8.5))
    corps.append(_p(_run("Visa du document", gras=True, taille=9), avant=240, apres=60))
    visa = [[_run(r, taille=8), _run(m["redacteur"] if i == 0 else "", taille=8), "", "", ""]
            for i, r in enumerate(ROLES_SIGNATURE)]
    corps.append(_tableau(COLONNES_SIGNATURES, visa, accent=accent, texte_accent=sur, taille=8, hauteur_mm=11))
    # ---------------------------------------------------------------- sommaire (champ Word, entrées en cache)
    corps.append(_p(_run("Sommaire"), style="TitreSommaire", saut_avant=True, apres=120))
    entrees = [f"{i}. {s}" for i, s in enumerate(SECTIONS, 1)]
    debut = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> TOC \\o "1-1" '
             '\\h \\z \\u </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>')
    for i, e in enumerate(entrees):
        corps.append(_p((debut if i == 0 else "") + _run(e) +
                        ('<w:r><w:fldChar w:fldCharType="end"/></w:r>' if i == len(entrees) - 1 else ""),
                        style="TM1", apres=60))
    corps.append(_p(_run("Sommaire mis à jour par Word (touche F9) avec les numéros de page.", italique=True,
                         taille=7, couleur=GRIS_TEXTE), avant=120))
    # ---------------------------------------------------------------- 1. objet et périmètre
    corps.append(_titre(1, SECTIONS[0]))
    corps.append(_paires(doc["perimetre"], accent, sur, 24, 8))
    # ---------------------------------------------------------------- 2. matériel
    corps.append(_titre(2, SECTIONS[1]))
    if doc["materiel"]:
        lignes = [[_run(x["empl"], taille=7, mono=True), x["role"], _run(x["reference"], taille=7, mono=True),
                   x["designation"], x["voies"], "", "", ""] for x in doc["materiel"]]
        corps.append(_tableau(COLONNES_MATERIEL, lignes, accent=accent, texte_accent=sur, centrer=(4, 5, 6)))
    else:
        corps.append(_p(_run("Aucun matériel déclaré dans OGIAS pour cet ouvrage : rien à vérifier ici.", italique=True,
                             taille=8)))
    if doc.get("materiel_site"):                         # lot O10 : cahier SAT, matériel saisi par l'opérateur
        corps.append(_p(_run(TITRE_SITE, gras=True, taille=8.5, couleur=accent), garder=True, avant=160, apres=40))
        lignes = [[str(i), x["designation"], _run(x["repere"], taille=7, mono=True), x["reference"],
                   str(x["quantite"]), "", "", x["observation"]] for i, x in enumerate(doc["materiel_site"], 1)]
        corps.append(_tableau(COLONNES_SITE, lignes, accent=accent, texte_accent=sur, centrer=(0, 4, 5, 6)))
    # ---------------------------------------------------------------- 3. entrées-sorties
    corps.append(_titre(3, SECTIONS[2]))
    corps.append(_p(_run("À vérifier · ", gras=True, taille=7.5)
                    + _run(" · ".join(f"{k} : {v}" for k, v in doc["legende"]), taille=7.5), apres=60))
    mode = m.get("regroupement", "equipement")
    cols = colonnes_es(m["nature"], mode)
    carte = m["nature"] == "FAT" and mode == "carte"
    for g in doc["groupes"]:
        corps.append(_p(_run(g["repere"], gras=True, taille=8.5, couleur=accent)
                        + _run(f"  {g['libelle'] + ' · ' if g['libelle'] else ''}{len(g['lignes'])} point(s)", taille=8,
                               couleur=GRIS_TEXTE), garder=True, avant=120, apres=40))
        lignes = []
        for x in g["lignes"]:
            nom = (_run(x["nom"], taille=7, mono=True, gras=True) + "<w:r><w:br/></w:r>"
                   + _run(x["id"], taille=5.5, mono=True, couleur=GRIS_TEXTE))
            c = cellules_es(x, m["nature"], mode)
            if carte:                                     # N°, voie, nom, équipement, désignation, nature, adresse…
                lignes.append([c[0], _run(c[1], taille=7, mono=True), nom, _run(c[3], taille=7, mono=True), c[4], c[5],
                               _run(c[6], taille=7, mono=True), *c[7:10], _run(c[10], taille=6)])
            else:
                lignes.append([c[0], nom, c[2], c[3], _run(c[4], taille=7, mono=True),
                               _run(c[5], taille=7, mono=m["nature"] == "FAT"), c[6], *c[7:10], _run(c[10], taille=6)])
        corps.append(_tableau(cols, lignes, accent=accent, texte_accent=sur, centrer=centrees_es(m["nature"], mode)))
    # ---------------------------------------------------------------- 4. réserves
    corps.append(_titre(4, SECTIONS[3]))
    res = [[str(i), _run(x["id"], taille=6, mono=True) + "<w:r><w:br/></w:r>" + _run(x["point"], taille=7),
            x["constat"], "", x["visa"]] for i, x in enumerate(doc["reserves"], 1)]
    res += [[str(i), "", "", "", ""] for i in range(len(res) + 1, max(LIGNES_RESERVE_MIN, len(res) + 3) + 1)]
    corps.append(_tableau(COLONNES_RESERVES, res, accent=accent, texte_accent=sur, hauteur_mm=8, centrer=(0,)))
    # ---------------------------------------------------------------- 5. synthèse et signatures
    corps.append(_titre(5, SECTIONS[4]))
    corps.append(_paires(doc["synthese"], accent, sur, 60, 8, garder=True))       # synthèse et signatures ensemble
    corps.append(_p(_run("Recette prononcée : □ sans réserve    □ avec réserves (§ 4)    □ refusée", gras=True, taille=8.5),
                    avant=160, apres=80, garder=True))
    sign = [[_run(r, taille=8), "", "", "", ""] for r in ROLES_SIGNATURE]
    corps.append(_tableau(COLONNES_SIGNATURES, sign, accent=accent, texte_accent=sur, taille=8, hauteur_mm=18))
    corps.append(_p(_run(f"Édité par OGIAS {m['ogias']} le {m['date']}. {doc['perimetre'][4][1]}", italique=True,
                         taille=6.5, couleur=GRIS_TEXTE), avant=160))
    sect = ('<w:sectPr><w:headerReference w:type="default" r:id="rIdEntete"/>'
            '<w:footerReference w:type="default" r:id="rIdPied"/>'
            '<w:headerReference w:type="first" r:id="rIdEnteteGarde"/><w:footerReference w:type="first" r:id="rIdPiedGarde"/>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            f'<w:pgMar w:top="{_tw(22)}" w:right="{_tw(12)}" w:bottom="{_tw(18)}" w:left="{_tw(12)}" '
            f'w:header="{_tw(8)}" w:footer="{_tw(8)}" w:gutter="0"/><w:titlePg/></w:sectPr>')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {NS}><w:body>'
            + "".join(corps) + sect + "</w:body></w:document>")


def _entete(doc: dict) -> str:
    m = doc["meta"]
    gauche = _p(_image("rIdLogo", 2, *taille_logo(doc["logo"], 34, 9))) if doc["logo"] else \
        _p(_run(m["entreprise"], gras=True, taille=7.5, couleur=GRIS_TEXTE))
    centre = _p(_run(m["titre_court"], gras=True, taille=8) + _run(f"  ·  {m['nature']}", gras=True, taille=8,
                                                                    couleur=m["couleur"]), align="center")
    droite = _p(_run(m["reference_doc"], taille=7, mono=True), align="right")
    cols = [("", 46), ("", 94), ("", 46)]
    tab = _tableau(cols, [[gauche, centre, droite]], accent="FFFFFF", texte_accent="000000", entete=False,
                   bordures=False)
    ligne = (f'<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="{m["couleur"].lstrip("#")}"/>'
             '</w:pBdr><w:spacing w:before="0" w:after="0"/><w:rPr><w:sz w:val="4"/></w:rPr></w:pPr></w:p>')
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:hdr {NS}>{tab}{ligne}</w:hdr>'


def _pied(doc: dict) -> str:
    m = doc["meta"]
    gauche = m["pied"] or f"{m['titre_court']} · {m['reference_doc']}"
    champ = lambda nom: (f'<w:fldSimple w:instr=" {nom} "><w:r><w:rPr><w:sz w:val="14"/></w:rPr><w:t>1</w:t></w:r>'  # noqa: E731
                         "</w:fldSimple>")
    p = (f'<w:p><w:pPr><w:pBdr><w:top w:val="single" w:sz="4" w:space="1" w:color="{GRIS_LIGNE}"/></w:pBdr>'
         f'<w:tabs><w:tab w:val="right" w:pos="{_tw(LARGEUR_UTILE)}"/></w:tabs><w:spacing w:before="0" w:after="0"/></w:pPr>'
         + _run(gauche, taille=7, couleur=GRIS_TEXTE) + "<w:r><w:tab/></w:r>" + _run("Page ", taille=7)
         + champ("PAGE") + _run(" / ", taille=7) + champ("NUMPAGES") + "</w:p>")
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:ftr {NS}>{p}</w:ftr>'


def _vide(racine: str) -> str:
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:{racine} {NS}><w:p/></w:{racine}>'


STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/>
<w:sz w:val="16"/><w:szCs w:val="16"/><w:color w:val="14243B"/><w:lang w:val="fr-FR"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Titre"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:qFormat/>
<w:rPr><w:b/><w:sz w:val="44"/><w:szCs w:val="44"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Titre1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
<w:qFormat/><w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/><w:szCs w:val="24"/>
</w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TitreSommaire"><w:name w:val="TOC Heading"/><w:basedOn w:val="Normal"/>
<w:rPr><w:b/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TM1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/>
<w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="10546"/></w:tabs></w:pPr><w:rPr><w:sz w:val="20"/></w:rPr></w:style>
<w:style w:type="table" w:default="1" w:styleId="TableauNormal"><w:name w:val="Normal Table"/>
<w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="57" w:type="dxa"/>
<w:bottom w:w="0" w:type="dxa"/><w:right w:w="57" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>
</w:styles>"""

TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
<Override PartName="/word/header2.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
<Override PartName="/word/footer2.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>"""

SETTINGS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:defaultTabStop w:val="708"/>
<w:characterSpacingControl w:val="doNotCompress"/><w:compat><w:compatSetting w:name="compatibilityMode"
w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>"""

R_IMAGE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"


def _rels_document(avec_logo: bool) -> str:
    base = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
    rels = [("rIdStyles", "styles", "styles.xml"), ("rIdSettings", "settings", "settings.xml"),
            ("rIdEntete", "header", "header1.xml"), ("rIdEnteteGarde", "header", "header2.xml"),
            ("rIdPied", "footer", "footer1.xml"), ("rIdPiedGarde", "footer", "footer2.xml")]
    xml = "".join(f'<Relationship Id="{i}" Type="{base}{t}" Target="{c}"/>' for i, t, c in rels)
    if avec_logo:
        xml += f'<Relationship Id="rIdLogo" Type="{R_IMAGE}" Target="media/logo.png"/>'
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{xml}</Relationships>')


def _core(doc: dict) -> str:
    m = doc["meta"]
    j, mo, a = m["date"].split("/")
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{_x(m["titre"])} ({m["nature"]})</dc:title><dc:subject>{_x(m["reference_doc"])}</dc:subject>'
            f'<dc:creator>{_x(m["entreprise"] or "OGIAS")}</dc:creator><dc:language>fr-FR</dc:language>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{a}-{mo}-{j}T00:00:00Z</dcterms:created>'
            "</cp:coreProperties>")


def _app(doc: dict) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Properties '
            'xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
            f'<Application>OGIAS {_x(doc["meta"]["ogias"])}</Application></Properties>')


def ecrire(chemin: str, doc: dict) -> None:
    """Écrit le cahier `doc` (cahier_recette.contenu) en .docx dans `chemin`."""
    logo = doc.get("logo")
    membres = [("[Content_Types].xml", TYPES), ("_rels/.rels", RELS), ("docProps/core.xml", _core(doc)),
               ("docProps/app.xml", _app(doc)), ("word/document.xml", _document(doc)),
               ("word/_rels/document.xml.rels", _rels_document(bool(logo))), ("word/styles.xml", STYLES),
               ("word/settings.xml", SETTINGS), ("word/header1.xml", _entete(doc)), ("word/header2.xml", _vide("hdr")),
               ("word/footer1.xml", _pied(doc)), ("word/footer2.xml", _vide("ftr"))]
    if logo:
        membres.append(("word/_rels/header1.xml.rels",
                        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.'
                        'openxmlformats.org/package/2006/relationships"><Relationship Id="rIdLogo" '
                        f'Type="{R_IMAGE}" Target="media/logo.png"/></Relationships>'))
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, texte in membres:
            z.writestr(zipfile.ZipInfo(nom, DATE_ZIP), texte.encode("utf-8"), zipfile.ZIP_DEFLATED)
        if logo:
            z.writestr(zipfile.ZipInfo("word/media/logo.png", DATE_ZIP), logo, zipfile.ZIP_STORED)
