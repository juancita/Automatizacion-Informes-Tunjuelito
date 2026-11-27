"""Redacción de cada obligación con Gemini (texto + capturas en UNA sola petición).

La IA mejora la redacción, ordena la evidencia y escribe el resumen del aplicativo.
Este módulo NO confía a ciegas: verifica que use todos los enlaces/capturas/adjuntos
(los que falten se agregan al final), que el resumen no pase de 1500 caracteres y
avisa de cifras que no aparecen en ninguna fuente.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import comun as c
import gemini

VERSION_PROMPT = "2026-11-27d"   # cambiarla invalida la caché
LIMITE_APLICATIVO = 1500

SISTEMA = """\
Eres asistente de redacción de informes mensuales de contratistas de una Alcaldía Local de Bogotá.
Redactas la evidencia de UNA obligación del contrato para un documento oficial de cuenta de cobro.

REGLAS (obligatorias):
1. Español institucional, claro y concreto. Primera persona del singular y tiempo pasado
   ("coordiné", "revisé y aprobé", "acompañé"). Sin adornos ni frases vacías.
2. Usa SOLO información de las fuentes: el borrador de la persona, el texto de cada enlace
   ("lo que se hizo"; a veces es la ÚNICA descripción de la actividad), las capturas, los enlaces y
   los adjuntos. NO inventes cifras, fechas, nombres, medios ni actividades. Si una cifra aparece
   como "CIFRA VERIFICADA", esa es la correcta y prevalece sobre la del borrador.
3. El informe es del mes indicado. No menciones otros meses salvo que la fuente lo diga
   expresamente para una actividad concreta.
4. Relaciona lo hecho con el texto de la obligación del contrato.
5. "actividades": 1 a 4 párrafos para el cuadro "Actividades desarrolladas" (síntesis de lo hecho).
6. "verificacion": bloques en el orden en que deben aparecer debajo del cuadro. Cada bloque tiene
   "texto" (una o dos frases que presentan la evidencia, p. ej. "Agenda del equipo, semana del 4
   al 10 de noviembre:") y los ids de "enlaces" (L…), "adjuntos" (A…) y "capturas" (C…) que
   sustentan ese texto. Usa CADA id exactamente una vez. No escribas URLs en los textos.
   Agrupa en un mismo bloque las capturas que muestran lo mismo (p. ej. varias semanas de agenda
   pueden ir en bloques seguidos, uno por semana, si la captura permite distinguirlas).
7. "resumen_aplicativo": un solo texto de máximo 1400 caracteres que resuma la obligación para
   copiarlo en el aplicativo (sin URLs, sin viñetas largas).
8. "alertas": lista (puede ir vacía) de cosas que la persona debe revisar: captura que parece de
   otro mes o de otra obligación, cifra del borrador que no coincide con la verificada, evidencia
   que se menciona pero no está, captura ilegible.
9. "INFORME DEL MES ANTERIOR" es SOLO una referencia de estilo y de actividades recurrentes.
   Una actividad del mes anterior solo puede aparecer si las evidencias de ESTE mes (capturas,
   adjuntos, enlaces o borrador) la respaldan. NUNCA copies cifras, fechas, eventos ni nombres
   del mes anterior. Si te apoyaste en él para redactar, dilo en "alertas".
10. NO escribas nombres ni datos de ciudadanos o particulares (peticionarios, contactos,
   artistas, proveedores): di "un ciudadano", "el peticionario". Los nombres de entidades,
   dependencias y números de radicado sí van.
11. Si el borrador dice "NA" y no hay evidencias: actividades = ["NA"], verificacion = [],
   resumen_aplicativo = "NA".

Responde SOLO con JSON:
{"actividades": ["..."], "verificacion": [{"texto": "...", "enlaces": ["L1"], "adjuntos": ["A1"],
"capturas": ["C1"]}], "resumen_aplicativo": "...", "alertas": ["..."]}
"""


def _contexto(ob, cfg: dict, mes: int, anio: int, referencia: str = "") -> str:
    nombre_mes = c.MESES[mes - 1].lower()
    l = [f"ENTIDAD: {cfg.get('entidad', '')}",
         f"PERSONA: {cfg['nombre']} — {cfg.get('rol', '')}",
         f"MES DEL INFORME: {nombre_mes} de {anio}",
         f"\nOBLIGACIÓN {ob.numero} DEL CONTRATO:\n{ob.texto_contrato}",
         f"\nBORRADOR DE LA PERSONA (lo que hizo, con sus palabras):\n{ob.borrador or '(vacío)'}"]
    l.append("\nENLACES:")
    l += [f"  {e.id}: {e.titulo}" + (f" — lo que se hizo: {e.texto}" if e.texto else "")
          for e in ob.enlaces if e.id] or ["  (ninguno)"]
    if ob.carpeta and ob.carpeta.texto:
        l.append(f"  Sobre la carpeta general de la obligación: {ob.carpeta.texto}")
    if ob.carpeta:
        l.append("  (Además, la carpeta general de evidencias de la obligación va en el cuadro; no la uses.)")
    l.append("\nADJUNTOS (archivos que se entregan junto al informe):")
    for a in ob.adjuntos:
        l.append(f"  {a.id}: {a.ruta.name}\n{a.resumen}")
    if not ob.adjuntos:
        l.append("  (ninguno)")
    if referencia:
        l.append(f"\nINFORME DEL MES ANTERIOR (solo referencia de estilo; NO copiar datos):\n{referencia}")
    l.append(f"\nCAPTURAS: {len(ob.capturas)} (van a continuación, cada una precedida de su id)")
    return "\n".join(l)


def firma(ob, cfg: dict, mes: int, anio: int, referencia: str = "") -> str:
    """Huella de las entradas: si no cambia, se reutiliza la redacción guardada."""
    h = hashlib.sha256()
    h.update(f"{VERSION_PROMPT}|{mes}|{anio}|{cfg['nombre']}|{ob.texto_contrato}|{ob.borrador}|{referencia}".encode())
    for e in ob.enlaces:
        h.update(f"|{e.id}|{e.titulo}|{e.url}|{e.es_carpeta}|{e.texto}".encode())
    for x in [*ob.capturas, *ob.adjuntos]:
        st = x.ruta.stat()
        h.update(f"|{x.id}|{x.ruta.name}|{st.st_size}|{int(st.st_mtime)}".encode())
    return h.hexdigest()


def sin_ia(ob) -> dict:
    """Plan B: sin Gemini, el Word sale con el texto tal cual y todas las evidencias al final."""
    parrafos = [p.strip() for p in re.split(r"\n\s*\n", ob.borrador) if p.strip()]
    parrafos += [e.texto for e in ob.enlaces if e.texto and e.texto not in parrafos]
    parrafos = parrafos or ["NA"]
    con_texto = [e for e in ob.enlaces if e.id and e.texto]
    bloques = [{"texto": e.texto, "enlaces": [e.id]} for e in con_texto]
    if not ob.vacia:
        bloques.append({"texto": "Evidencias:" if not con_texto else "Otras evidencias:",
                        "enlaces": [e.id for e in ob.enlaces if e.id and not e.texto],
                        "adjuntos": [a.id for a in ob.adjuntos],
                        "capturas": [x.id for x in ob.capturas]})
    return {"actividades": parrafos,
            "verificacion": [b for b in bloques if any(b.get(k) for k in ("enlaces", "adjuntos", "capturas"))],
            "resumen_aplicativo": " ".join(parrafos)[:LIMITE_APLICATIVO],
            "alertas": []}


def _numeros(texto: str) -> set[str]:
    return {n.replace(".", "") for n in re.findall(r"\b\d{1,3}(?:\.\d{3})+\b|\b\d{2,}\b", texto)}


def revisar(ob, red: dict) -> list[str]:
    """Completa lo que falte y devuelve avisos para Revision.txt."""
    avisos: list[str] = []
    red.setdefault("actividades", [])
    if isinstance(red["actividades"], str):
        red["actividades"] = [red["actividades"]]
    bloques = [b for b in red.get("verificacion", []) if isinstance(b, dict)]
    validos = {"enlaces": {e.id for e in ob.enlaces if e.id},
               "adjuntos": {a.id for a in ob.adjuntos},
               "capturas": {x.id for x in ob.capturas}}
    usados = {k: set() for k in validos}
    for b in bloques:
        for k in validos:
            ids = [i for i in b.get(k, []) if i in validos[k] and i not in usados[k]]
            usados[k].update(ids)
            b[k] = ids
    faltan = {k: sorted(validos[k] - usados[k], key=lambda s: int(s[1:])) for k in validos}
    if any(faltan.values()):
        bloques.append({"texto": "Otras evidencias del periodo:", **faltan})
        n = sum(len(v) for v in faltan.values())
        avisos.append(f"La IA no ubicó {n} evidencia(s); quedaron al final del documento en «Otras evidencias»: revisa dónde van.")
    red["verificacion"] = bloques

    res = (red.get("resumen_aplicativo") or "").strip()
    if len(res) > LIMITE_APLICATIVO:
        res = res[: LIMITE_APLICATIVO - 3].rstrip() + "..."
        avisos.append(f"El resumen del aplicativo se recortó a {LIMITE_APLICATIVO} caracteres.")
    red["resumen_aplicativo"] = res or "NA"

    fuentes = ob.borrador + " " + " ".join(e.titulo + " " + e.texto for e in ob.enlaces) + " " + \
        " ".join(a.resumen + " " + a.ruta.name for a in ob.adjuntos)
    nuevos = _numeros(" ".join(red["actividades"]) + " " + res) - _numeros(fuentes)
    nuevos = {n for n in nuevos if not (len(n) == 4 and n.startswith("20"))}  # años
    if nuevos:
        avisos.append("Cifras que no están en tu texto ni en los adjuntos (pueden venir de una captura; "
                      f"verifícalas): {', '.join(sorted(nuevos, key=int))}.")
    avisos += [f"Revisión de la IA: {a}" for a in red.get("alertas", []) if a]
    return avisos


def redactar(ob, cfg: dict, mes: int, anio: int, clave: str | None, carpeta_cache: Path,
             referencia: str = "", avisar=print) -> tuple[dict, list[str], str]:
    """Devuelve (redacción, avisos, origen) — origen: 'gemini:<modelo>', 'caché' o 'sin IA'."""
    if ob.vacia:
        red = sin_ia(ob)
        avisos = revisar(ob, red)
        if referencia and referencia.strip().upper() not in ("NA", "N/A"):
            avisos.append("Quedó en NA porque no hay evidencias este mes. El mes anterior se reportó: "
                          f"«{referencia[:160]}…». ¿Faltó cargar algo?")
        return red, avisos, "sin evidencias (NA)"

    carpeta_cache.mkdir(parents=True, exist_ok=True)
    cache = carpeta_cache / f"obligacion_{ob.numero}.json"
    huella = firma(ob, cfg, mes, anio, referencia)
    if cache.exists():
        guardado = json.loads(cache.read_text(encoding="utf-8"))
        if guardado.get("firma") == huella:
            red = guardado["redaccion"]
            return red, revisar(ob, red), "caché (sin cambios desde la última vez)"

    if not clave:
        red = sin_ia(ob)
        return red, ["Salió SIN IA (no hay clave de Gemini): texto tal cual."] + revisar(ob, red), "sin IA"

    partes = [{"text": _contexto(ob, cfg, mes, anio, referencia)}]
    for x in ob.capturas:
        partes.append({"text": f"Captura {x.id}:"})
        partes.append(gemini.imagen_a_parte(x.ruta))
    try:
        red, modelo = gemini.generar_json(clave, partes, SISTEMA, avisar=avisar)
    except gemini.GeminiNoDisponible as e:
        red = sin_ia(ob)
        return red, [f"Gemini no respondió ({e}); salió con el texto tal cual. "
                     "Vuelve a ejecutar más tarde: solo se reintentan las que fallaron."] + revisar(ob, red), "sin IA"
    avisos = revisar(ob, red)
    cache.write_text(json.dumps({"firma": huella, "modelo": modelo, "redaccion": red},
                                ensure_ascii=False, indent=2), encoding="utf-8")
    return red, avisos, f"gemini ({modelo})"
