"""Arma «Obligación N.docx» con el formato del informe del área de comunicaciones:

  TEXTO DE LA OBLIGACIÓN (justificado)
  ┌──────────── OBLIGACION ESPECIFICA N ────────────┐
  │ ACTIVIDADES DESARROLLADAS │ MEDIO DE VERIFICACIÓN… │
  │ párrafos                  │ enlace «OBLIGACIÓN N»  │
  └─────────────────────────────────────────────────┘
  bloques: párrafo → enlaces → adjuntos → capturas
"""
from __future__ import annotations

from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips

AZUL = "156082"
ANCHO_IMAGEN_CM = 15.5
ALTO_MAX_CM = 19.0


def _bordes(celda) -> None:
    tcPr = celda._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for lado in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{lado}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), AZUL)
        b.append(e)
    tcPr.append(b)


def _hipervinculo(parrafo, url: str, texto: str) -> None:
    rid = parrafo.part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), rid); h.set(qn("w:history"), "1")
    r = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
    color = OxmlElement("w:color"); color.set(qn("w:val"), "0563C1")
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single")
    rPr.append(color); rPr.append(u); r.append(rPr)
    t = OxmlElement("w:t"); t.text = texto; t.set(qn("xml:space"), "preserve"); r.append(t)
    h.append(r); parrafo._p.append(h)


def _parrafo(contenedor, texto: str = "", negrita=False, centrado=False, justificado=True):
    p = contenedor.add_paragraph()
    if texto:
        run = p.add_run(texto); run.bold = negrita
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if centrado else (
        WD_ALIGN_PARAGRAPH.JUSTIFY if justificado else WD_ALIGN_PARAGRAPH.LEFT)
    return p


def _imagen(doc, ruta: Path) -> None:
    from PIL import Image

    with Image.open(ruta) as im:
        ancho, alto = im.size
    alto_cm = ANCHO_IMAGEN_CM * alto / max(ancho, 1)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if alto_cm > ALTO_MAX_CM:
        p.add_run().add_picture(str(ruta), height=Cm(ALTO_MAX_CM))
    else:
        p.add_run().add_picture(str(ruta), width=Cm(ANCHO_IMAGEN_CM))


def construir(ob, redaccion: dict, destino: Path) -> None:
    """ob: evidencias.Obligacion · redaccion: {'actividades': [...], 'verificacion': [...]}"""
    doc = docx.Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Twips(12240), Twips(15840)        # carta
    sec.top_margin = sec.bottom_margin = Twips(1417)
    sec.left_margin = sec.right_margin = Twips(1701)
    estilo = doc.styles["Normal"]
    estilo.font.name = "Calibri"; estilo.font.size = Pt(11)
    estilo.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    estilo.paragraph_format.space_after = Pt(8)

    _parrafo(doc, ob.texto_contrato)

    t = doc.add_table(rows=3, cols=2)
    t.autofit = False
    for fila in t.rows:
        fila.cells[0].width = Twips(4565); fila.cells[1].width = Twips(4566)
    cab = t.cell(0, 0).merge(t.cell(0, 1))
    cab.paragraphs[0].add_run(f"OBLIGACION ESPECIFICA {ob.numero}").bold = True
    cab.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for i, txt in enumerate(("ACTIVIDADES DESARROLLADAS", "MEDIO DE VERIFICACIÓN Y SU UBICACIÓN FÍSICA Y/O VIRTUAL")):
        p = t.cell(1, i).paragraphs[0]; p.add_run(txt).bold = True; p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    izq = t.cell(2, 0)
    actividades = redaccion.get("actividades") or ["NA"]
    # Alineado a la izquierda (como el original): justificado en media página deja huecos.
    izq.paragraphs[0].add_run(actividades[0])
    for parr in actividades[1:]:
        _parrafo(izq, parr, justificado=False)
    der = t.cell(2, 1).paragraphs[0]
    der.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if ob.carpeta:
        _hipervinculo(der, ob.carpeta.url, f"OBLIGACIÓN {ob.numero}")
    else:
        der.add_run("Ver evidencias a continuación.")
    for celda in (cab, t.cell(1, 0), t.cell(1, 1), izq, t.cell(2, 1)):
        _bordes(celda)

    doc.add_paragraph()
    enlaces = {e.id: e for e in ob.enlaces if e.id}
    capturas = {x.id: x for x in ob.capturas}
    adjuntos = {a.id: a for a in ob.adjuntos}
    for bloque in redaccion.get("verificacion", []):
        if bloque.get("texto"):
            _parrafo(doc, bloque["texto"])
        for lid in bloque.get("enlaces", []):
            if lid in enlaces:
                _hipervinculo(_parrafo(doc, justificado=False), enlaces[lid].url, enlaces[lid].titulo)
        for aid in bloque.get("adjuntos", []):
            if aid in adjuntos:
                run = _parrafo(doc, justificado=False).add_run(f"Archivo adjunto en esta carpeta: {adjuntos[aid].ruta.name}")
                run.italic = True; run.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
        for cid in bloque.get("capturas", []):
            if cid in capturas:
                _imagen(doc, capturas[cid].ruta)

    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(destino))
