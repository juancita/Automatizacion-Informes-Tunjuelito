"""PASO 2 — Genera los entregables a partir de la carpeta del mes ya llena.

    Entregables NOVIEMBRE 2026/
      CPS 074-2026 NOMBRE/              ← ESTA es la carpeta que se sube al Drive
        OBLIGACIÓN 1/Obligación 1.docx  (+ los Excel/PDF de esa obligación)
        ...
      Resumen_Aplicativo.txt            ← para copiar al aplicativo (NO se entrega)
      Revision.txt                      ← avisos para revisar antes de entregar (NO se entrega)

Si ya había entregables, se guarda una copia en «Entregables …/_Respaldo <fecha>» antes de
reemplazarlos (por si ya se habían ajustado a mano en Word).
Uso: python generar_informe.py ["ruta/Informe NOVIEMBRE 2026"] [--sin-ia] [--config config.json]
"""
from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path

import comun as c
import evidencias as ev
import redaccion
import word

CARPETA_CACHE = ".memoria_ia"   # dentro de la carpeta del mes; evita repetir la IA


def elegir_carpeta(arg: str | None, base: Path) -> Path:
    if arg:
        p = Path(arg.strip('"'))
        if p.is_file():
            p = p.parent
        if p.exists():
            return p
        raise SystemExit(f"No existe la carpeta: {p}")
    opciones = sorted((p for p in base.glob(f"{c.PREFIJO_INFORME} *") if p.is_dir()),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    if not opciones:
        raise SystemExit("No encontré ninguna carpeta «Informe <MES> <AÑO>». Primero ejecuta 1_PREPARAR_CARPETAS.bat")
    if len(opciones) == 1:
        return opciones[0]
    print("\n¿Qué informe quieres generar?")
    for i, p in enumerate(opciones, start=1):
        print(f"  {i}. {p.name}")
    while True:
        r = input("Escribe el número (Enter = 1): ").strip() or "1"
        if r.isdigit() and 1 <= int(r) <= len(opciones):
            return opciones[int(r) - 1]


def mes_de_carpeta(p: Path, forzado: str | None = None) -> tuple[int, int]:
    if forzado:
        partes = forzado.split()
        mes = c.mes_desde_texto(partes[0])
        if mes:
            return mes, int(partes[1]) if len(partes) > 1 else datetime.now().year
    partes = p.name.split()
    try:
        return c.MESES.index(c.sin_tildes(partes[1]).upper()) + 1, int(partes[2])
    except (IndexError, ValueError):
        print(f"No reconozco el mes en el nombre «{p.name}».")
        return c.preguntar_mes()


def referencias(cfg: dict, base: Path, mes: int, anio: int) -> tuple[dict[int, str], str]:
    """Texto del informe del mes anterior por obligación (referencia de estilo para la IA).
    1.º lo que generó esta herramienta el mes anterior; 2.º el «informe_anterior» de config.json."""
    import json
    m_ant, a_ant = (12, anio - 1) if mes == 1 else (mes - 1, anio)
    cache = base / c.nombre_informe(m_ant, a_ant) / CARPETA_CACHE
    if cache.exists():
        refs = {}
        for f in cache.glob("obligacion_*.json"):
            try:
                red = json.loads(f.read_text(encoding="utf-8"))["redaccion"]
                refs[int(f.stem.split("_")[1])] = " ".join(red.get("actividades", []))
            except Exception:  # noqa: BLE001
                continue
        if refs:
            return refs, f"{c.MESES[m_ant - 1]} {a_ant} (generado con esta herramienta)"
    ant = cfg.get("informe_anterior") or {}
    return {int(k): v for k, v in (ant.get("obligaciones") or {}).items()}, ant.get("periodo", "")


def respaldar(salida: Path, cfg: dict) -> Path | None:
    cps = salida / cfg["carpeta_entregable"]
    if not cps.exists():
        return None
    destino = salida / f"_Respaldo {datetime.now():%Y-%m-%d %H.%M}"
    shutil.copytree(cps, destino / cfg["carpeta_entregable"])
    shutil.rmtree(cps)
    return destino


def escribir_resumen(ruta: Path, cfg: dict, mes: int, anio: int, resumenes: dict[int, str]) -> None:
    g, f = "=" * 70, "-" * 70
    l = [g, "RESUMEN PARA CARGUE MANUAL EN EL APLICATIVO",
         f"{cfg['nombre']} · Contrato {cfg['contrato']} · {c.MESES[mes - 1]} {anio}",
         f"Máximo {redaccion.LIMITE_APLICATIVO} caracteres por obligación. Copia el texto entre las líneas de guiones.",
         g, ""]
    for n, texto in resumenes.items():
        l += [f"OBLIGACIÓN {n}  ({len(texto)} caracteres)", f, texto, f, ""]
    ruta.write_text("\n".join(l), encoding="utf-8-sig")


def escribir_revision(ruta: Path, cfg: dict, mes: int, anio: int, generales: list[str],
                      por_ob: dict[int, tuple[str, list[str]]]) -> int:
    total = len(generales) + sum(len(a) for _, a in por_ob.values())
    l = ["REVISIÓN ANTES DE ENTREGAR (este archivo NO se entrega)",
         f"{cfg['nombre']} · {c.MESES[mes - 1]} {anio} · generado {datetime.now():%Y-%m-%d %H:%M}",
         f"Avisos: {total}", ""]
    if generales:
        l += ["GENERAL"] + [f"  - {a}" for a in generales] + [""]
    for n, (origen, avisos) in por_ob.items():
        l.append(f"OBLIGACIÓN {n}  · redacción: {origen}")
        l += [f"  - {a}" for a in avisos] or ["  (sin avisos)"]
        l.append("")
    l += ["Recuerda: el Word es un borrador bien armado. Léelo y ajústalo antes de subirlo."]
    ruta.write_text("\n".join(l), encoding="utf-8-sig")
    return total


def main() -> int:
    c.preparar_consola()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("carpeta", nargs="?", help="carpeta «Informe <MES> <AÑO>» (se puede arrastrar al .bat)")
    ap.add_argument("--sin-ia", action="store_true", help="no usar Gemini (texto tal cual)")
    ap.add_argument("--mes", help='mes del informe si la carpeta no lo dice en el nombre (p. ej. "noviembre 2026")')
    ap.add_argument("--config")
    ap.add_argument("--base", help="dónde buscar las carpetas del mes (por defecto, «Informes mensuales» al lado del paquete)")
    a = ap.parse_args()

    cfg = c.cargar_config(a.config)
    c.titulo(f"PASO 2 — Generar informe · {cfg['nombre']}")
    base = Path(a.base) if a.base else c.carpeta_trabajo(cfg)
    raiz = elegir_carpeta(a.carpeta, base)
    mes, anio = mes_de_carpeta(raiz, a.mes)
    print(f"\nCarpeta: {raiz}\nMes: {c.MESES[mes - 1]} {anio}")

    clave = None
    if not a.sin_ia:
        import clave as mod_clave
        clave = mod_clave.obtener_clave()

    print("\nLeyendo evidencias...")
    obligaciones, generales = ev.leer_informe(raiz, cfg, mes, anio)

    salida = raiz.parent / c.nombre_entregables(mes, anio)
    salida.mkdir(exist_ok=True)
    respaldo = respaldar(salida, cfg)
    if respaldo:
        print(f"  (Había entregables anteriores: copia guardada en «{respaldo.name}»)")
    cps = salida / cfg["carpeta_entregable"]

    refs, periodo_ref = referencias(cfg, raiz.parent, mes, anio)
    if refs:
        print(f"Referencia de estilo: informe de {periodo_ref}")
    resumenes: dict[int, str] = {}
    revision: dict[int, tuple[str, list[str]]] = {}
    for ob in obligaciones:
        print(f"\n▶ Obligación {ob.numero}: {len(ob.capturas)} captura(s), "
              f"{len([e for e in ob.enlaces if e.id])} enlace(s), {len(ob.adjuntos)} adjunto(s)")
        try:
            red, avisos, origen = redaccion.redactar(ob, cfg, mes, anio, clave, raiz / CARPETA_CACHE,
                                                     referencia=refs.get(ob.numero, ""))
        except Exception as e:  # noqa: BLE001 - la clave puede fallar a mitad de camino
            import gemini
            if isinstance(e, gemini.ClaveInvalida):
                print(f"  ✗ Google rechazó la clave guardada ({e}). Ejecuta CAMBIAR_CLAVE_GEMINI.bat. "
                      "Sigo sin IA.")
                clave = None
                red, avisos, origen = redaccion.sin_ia(ob), ["Salió sin IA: la clave de Gemini no es válida."], "sin IA"
            else:
                raise
        print(f"  redacción: {origen}")
        carpeta_ob = cps / f"OBLIGACIÓN {ob.numero}"
        destino = carpeta_ob / f"Obligación {ob.numero}.docx"
        try:
            word.construir(ob, red, destino)
        except PermissionError:
            avisos.append(f"No se pudo guardar «{destino.name}»: ¿está abierto en Word? Ciérralo y vuelve a ejecutar.")
            print("  ✗ No se pudo guardar el Word (¿está abierto?)")
        for adj in ob.adjuntos:
            shutil.copy2(adj.ruta, carpeta_ob / adj.ruta.name)
        avisos = ob.avisos + avisos
        print(f"  ✓ {destino.name}" + (f" · {len(avisos)} aviso(s)" if avisos else ""))
        resumenes[ob.numero] = red["resumen_aplicativo"]
        revision[ob.numero] = (origen, avisos)

    escribir_resumen(salida / "Resumen_Aplicativo.txt", cfg, mes, anio, resumenes)
    total = escribir_revision(salida / "Revision.txt", cfg, mes, anio, generales, revision)

    c.titulo("LISTO")
    print(f"  Entregables:  {cps}")
    print("  (esa es la carpeta que se sube al Drive)")
    print(f"  Fuera de ella: Resumen_Aplicativo.txt y Revision.txt ({total} aviso(s) para revisar)")
    c.abrir_carpeta(salida)
    c.pausa_final()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
