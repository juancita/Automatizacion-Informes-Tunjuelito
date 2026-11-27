"""Piezas compartidas por los dos pasos del informe mensual (equipo).

- Configuración de la persona (config.json junto a los .bat).
- Meses en español y nombres de carpetas.
- Clave de Gemini: se pide UNA vez y se guarda en el equipo de la persona.
"""
from __future__ import annotations

import json
import os
import sys
import unicodedata
from datetime import date
from pathlib import Path

# Raíz del paquete = carpeta donde están los .bat (app/ está adentro).
RAIZ = Path(__file__).resolve().parent.parent

MESES = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO",
         "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]

PREFIJO_INFORME = "Informe"          # Informe NOVIEMBRE 2026
PREFIJO_ENTREGABLES = "Entregables"  # Entregables NOVIEMBRE 2026
NOMBRE_LINKS = "Link.txt"
NOMBRE_QUE_SE_HIZO = "Que se hizo.txt"
NOMBRE_CAPTURAS = "Capturas"
EXT_IMAGEN = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}


# ---------------------------------------------------------------- consola
def preparar_consola() -> None:
    """La consola de Windows a veces no es UTF-8: evita que una tilde tumbe el programa."""
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def titulo(texto: str) -> None:
    print("\n" + "=" * 64 + f"\n  {texto}\n" + "=" * 64)


def pausa_final() -> None:
    """Deja la ventana abierta para que la persona lea el resultado."""
    if os.environ.get("INFORME_SIN_PAUSA"):
        return
    try:
        input("\nPresiona Enter para cerrar esta ventana...")
    except EOFError:
        pass


def abrir_carpeta(ruta: Path) -> None:
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(ruta))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            os.system(f'open "{ruta}"')
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- texto
def sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def mes_desde_texto(texto: str) -> int | None:
    t = sin_tildes(texto.strip().upper())
    if t.isdigit() and 1 <= int(t) <= 12:
        return int(t)
    for i, m in enumerate(MESES, start=1):
        if m.startswith(t) and len(t) >= 3:
            return i
    return None


def nombre_informe(mes: int, anio: int) -> str:
    return f"{PREFIJO_INFORME} {MESES[mes - 1]} {anio}"


def nombre_entregables(mes: int, anio: int) -> str:
    return f"{PREFIJO_ENTREGABLES} {MESES[mes - 1]} {anio}"


def preguntar_mes(predeterminado: date | None = None) -> tuple[int, int]:
    """Pregunta el mes del informe. Enter = el mes en curso."""
    hoy = predeterminado or date.today()
    while True:
        r = input(f"\n¿De qué mes es el informe? (Enter = {MESES[hoy.month - 1]} {hoy.year}): ").strip()
        if not r:
            return hoy.month, hoy.year
        partes = r.replace("-", " ").replace("/", " ").split()
        mes = mes_desde_texto(partes[0])
        anio = int(partes[1]) if len(partes) > 1 and partes[1].isdigit() else hoy.year
        if mes:
            return mes, anio
        print("  No entendí el mes. Escríbelo así: noviembre   (o: noviembre 2026)")


# ---------------------------------------------------------------- carpeta de trabajo
def carpeta_trabajo(cfg: dict) -> Path:
    """Dónde viven las carpetas del mes: FUERA del paquete (al lado), para que al
    descargar una versión nueva y reemplazar el paquete no se pierda nada."""
    if cfg.get("carpeta_trabajo"):
        return Path(os.path.expandvars(os.path.expanduser(cfg["carpeta_trabajo"])))
    return RAIZ.parent / "Informes mensuales"


# ---------------------------------------------------------------- configuración
def cargar_config(ruta: str | Path | None = None) -> dict:
    ruta = Path(ruta) if ruta else RAIZ / "config.json"
    if not ruta.exists():
        raise SystemExit(f"No encuentro la configuración: {ruta}\n"
                         "Debe estar junto a los archivos .bat (pídela a quien te compartió la herramienta).")
    cfg = json.loads(ruta.read_text(encoding="utf-8"))
    cfg["obligaciones"] = sorted(cfg["obligaciones"], key=lambda o: o["numero"])
    return cfg


# ---------------------------------------------------------------- clave de Gemini
def ruta_clave() -> Path:
    """La clave vive en el equipo de la persona, NO dentro del paquete (que se comparte)."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / "InformeMensual" / "clave_gemini.txt"
    return Path.home() / ".informe_mensual" / "clave_gemini.txt"


def leer_clave() -> str | None:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    r = ruta_clave()
    if r.exists():
        clave = r.read_text(encoding="utf-8").strip()
        return clave or None
    return None


def guardar_clave(clave: str) -> Path:
    r = ruta_clave()
    r.parent.mkdir(parents=True, exist_ok=True)
    r.write_text(clave.strip(), encoding="utf-8")
    return r


def borrar_clave() -> None:
    r = ruta_clave()
    if r.exists():
        r.unlink()
