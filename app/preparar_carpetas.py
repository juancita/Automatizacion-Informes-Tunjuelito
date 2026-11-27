"""PASO 1 — Crea la carpeta del mes con una subcarpeta por obligación y las plantillas .txt.

    Informe NOVIEMBRE 2026/
      Link.txt
      Obligacion 1/
        Que se hizo.txt
        Capturas/
      ...

No borra ni sobrescribe nada: si la carpeta ya existe, solo agrega lo que falte.
Uso: python preparar_carpetas.py [--mes noviembre] [--anio 2026] [--base CARPETA] [--config config.json]
"""
from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

import comun as c

PLANTILLA_LINKS = """\
# ENLACES DEL INFORME — {mes} {anio}
#
# Escribe UN enlace por línea, separando con | así:
#     nombre del enlace | obligación | texto | enlace
#
# Ejemplos (las líneas que empiezan con # no se tienen en cuenta):
# OBLIGACIÓN 1 | 1 | | https://gobiernobogota-my.sharepoint.com/...
# Parrilla de contenidos 2026 | 1 | Programé y publiqué los contenidos de redes del mes | https://gobiernobogota.sharepoint.com/...
# Comunicados de {mes_min} | 3 | Redacté 8 comunicados para medios y la página web | https://gobiernobogota.sharepoint.com/...
#
# - El TEXTO es lo que hiciste con ese enlace. Si una obligación solo tiene enlaces (sin
#   capturas ni «Que se hizo.txt»), el informe se redacta con este texto. Si no hace falta, déjalo vacío.
# - Si el nombre es "OBLIGACIÓN N", ese enlace va en el cuadro "Medio de verificación"
#   (la carpeta de evidencias de esa obligación).
# - Un mismo enlace puede ir en varias obligaciones: escribe 1,3,6 en la obligación.
#
# Escribe tus enlaces debajo de esta línea:

"""

PLANTILLA_QUE_SE_HIZO = """\
# OBLIGACIÓN {n} — {mes} {anio}
#
{obligacion}
#
# Escribe debajo, con tus palabras, lo que hiciste este mes para esta obligación.
# No importa la redacción: el programa la mejora. Incluye fechas, cifras y nombres
# de actividades. Si una captura o un archivo necesita explicación, dilo aquí.
# Si no hubo actividad este mes, escribe: NA
# Si en esta obligación solo hay enlaces, puedes dejar esto vacío y escribir el texto en Link.txt.
#
# (Las líneas que empiezan con # no se tienen en cuenta.)

"""


def _comentar(texto: str) -> str:
    return "\n".join("# " + l for l in textwrap.wrap(texto, 88))


def preparar(cfg: dict, mes: int, anio: int, base: Path) -> tuple[Path, list[str]]:
    raiz = base / c.nombre_informe(mes, anio)
    creados: list[str] = []
    nombre_mes = c.MESES[mes - 1]

    def crear_dir(p: Path) -> None:
        if not p.exists():
            p.mkdir(parents=True)
            creados.append(str(p.relative_to(base)))

    def crear_txt(p: Path, contenido: str) -> None:
        if not p.exists():
            # utf-8-sig: el Bloc de notas de Windows lo abre bien con tildes.
            p.write_text(contenido, encoding="utf-8-sig")
            creados.append(str(p.relative_to(base)))

    crear_dir(raiz)
    crear_txt(raiz / c.NOMBRE_LINKS,
              PLANTILLA_LINKS.format(mes=nombre_mes, anio=anio, mes_min=nombre_mes.lower()))
    for o in cfg["obligaciones"]:
        carpeta = raiz / f"Obligacion {o['numero']}"
        crear_dir(carpeta)
        crear_dir(carpeta / c.NOMBRE_CAPTURAS)
        crear_txt(carpeta / c.NOMBRE_QUE_SE_HIZO, PLANTILLA_QUE_SE_HIZO.format(
            n=o["numero"], mes=nombre_mes, anio=anio, obligacion=_comentar(o["texto"])))
    return raiz, creados


def main() -> int:
    c.preparar_consola()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mes")
    ap.add_argument("--anio", type=int)
    ap.add_argument("--base", help="dónde crear la carpeta del mes (por defecto, «Informes mensuales» al lado del paquete)")
    ap.add_argument("--config")
    a = ap.parse_args()

    cfg = c.cargar_config(a.config)
    c.titulo(f"PASO 1 — Preparar carpetas · {cfg['nombre']}")
    if a.mes:
        mes = c.mes_desde_texto(a.mes) or 0
        anio = a.anio or __import__("datetime").date.today().year
        if not mes:
            raise SystemExit(f"Mes no válido: {a.mes}")
    else:
        mes, anio = c.preguntar_mes()

    base = Path(a.base) if a.base else c.carpeta_trabajo(cfg)
    base.mkdir(parents=True, exist_ok=True)
    raiz, creados = preparar(cfg, mes, anio, base)

    if creados:
        print(f"\n✓ Listo. Se creó/completó: {raiz}")
        print(f"  ({len(creados)} carpetas y archivos nuevos)")
    else:
        print(f"\n✓ La carpeta ya estaba completa: {raiz}  (no se cambió nada)")
    print(textwrap.dedent(f"""
        Qué sigue, durante el mes:
          1. En cada "Obligacion N\\{c.NOMBRE_CAPTURAS}" guarda los pantallazos (con cualquier nombre).
          2. Los Excel, PDF y otros documentos van sueltos en "Obligacion N".
          3. En "Obligacion N\\{c.NOMBRE_QUE_SE_HIZO}" escribe lo que hiciste.
          4. En "{c.NOMBRE_LINKS}" pon los enlaces: nombre | obligación | texto | enlace.
        Cuando todo esté cargado, ejecuta 2_GENERAR_INFORME.bat"""))
    c.abrir_carpeta(raiz)
    c.pausa_final()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
