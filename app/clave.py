"""Pide la clave de Gemini UNA vez, la verifica con Google y la guarda en el equipo.

Se guarda en %APPDATA%\\InformeMensual\\clave_gemini.txt (Windows), fuera del paquete:
así el zip se puede compartir sin la clave y no hay que volver a escribirla.
Uso directo (CAMBIAR_CLAVE_GEMINI.bat): python clave.py --cambiar
"""
from __future__ import annotations

import argparse

import comun as c
import gemini

GUIA = """
  Necesitas tu clave de Gemini (es gratis y se hace UNA sola vez):
    1. Entra a  https://aistudio.google.com/apikey  con tu cuenta de Google.
    2. Clic en «Create API key» (Crear clave de API) y acepta.
    3. Copia la clave (empieza por "AIza...").
  La guía paso a paso está en «INSTRUCTIVO.pdf», sección 2.
"""


def pedir_clave() -> str | None:
    """Pregunta hasta que la clave funcione. Enter vacío = seguir sin IA."""
    print(GUIA)
    while True:
        try:
            clave = input("  Pega aquí tu clave y presiona Enter (o solo Enter para seguir sin IA): ").strip()
        except EOFError:
            return None
        if not clave:
            print("  → Sin clave: el informe se genera con tus textos tal cual (sin mejorar la redacción).")
            return None
        clave = clave.strip("\"' ")
        print("  Verificando con Google...")
        try:
            gemini.validar_clave(clave)
        except gemini.ClaveInvalida as e:
            print(f"  ✗ Google rechazó la clave ({e}). Revisa que la copiaste completa.")
            continue
        except gemini.GeminiNoDisponible as e:
            print(f"  ⚠ No pude comprobarla (¿sin internet?: {e}). La guardo igual.")
        ruta = c.guardar_clave(clave)
        print(f"  ✓ Clave guardada en este equipo ({ruta}). No se volverá a pedir.")
        return clave


def obtener_clave() -> str | None:
    return c.leer_clave() or pedir_clave()


def main() -> int:
    c.preparar_consola()
    ap = argparse.ArgumentParser()
    ap.add_argument("--cambiar", action="store_true", help="borra la clave guardada y pide una nueva")
    a = ap.parse_args()
    c.titulo("Clave de Gemini")
    if a.cambiar:
        c.borrar_clave()
        print("  Se borró la clave anterior de este equipo.")
    pedir_clave()
    c.pausa_final()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
