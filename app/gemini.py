"""Cliente mínimo de Gemini por REST (sin librerías: solo la biblioteca estándar).

Mismos modelos y respaldos que el publicador (gemini_structurer.py):
gemini-3.6-flash → 3.8-flash → 2.5-flash → flash-lite-latest. Un reintento por modelo
ante saturación (429/500/503) o cuelgue; ante clave inválida se detiene de inmediato.
"""
from __future__ import annotations

import base64
import io
import json
import os
import ssl
import time
import urllib.error
import urllib.request

URL = "https://generativelanguage.googleapis.com/v1beta"
MODELOS = [m.strip() for m in os.environ.get(
    "GEMINI_MODELOS", "gemini-3.6-flash,gemini-3.8-flash,gemini-2.5-flash,gemini-flash-lite-latest"
).split(",") if m.strip()]
TIMEOUT_S = 120
REINTENTOS_POR_MODELO = 2
MAX_LADO_IMAGEN = 1600


class ClaveInvalida(Exception):
    pass


class GeminiNoDisponible(Exception):
    pass


def _contexto_ssl() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    try:  # en Mac (python.org) los certificados vienen de certifi
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:  # noqa: BLE001
        pass
    return ctx


def _peticion(metodo: str, ruta: str, clave: str, cuerpo: dict | None = None) -> dict:
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    req = urllib.request.Request(f"{URL}/{ruta}", data=datos, method=metodo, headers={
        "x-goog-api-key": clave, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S, context=_contexto_ssl()) as r:
        return json.loads(r.read().decode("utf-8"))


def _detalle_error(e: urllib.error.HTTPError) -> str:
    try:
        return json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")[:200]
    except Exception:  # noqa: BLE001
        return ""


def validar_clave(clave: str) -> None:
    """Lanza ClaveInvalida si Google rechaza la clave; GeminiNoDisponible si no hay conexión."""
    try:
        _peticion("GET", "models?pageSize=1", clave)
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            raise ClaveInvalida(_detalle_error(e) or f"HTTP {e.code}") from e
        raise GeminiNoDisponible(f"HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise GeminiNoDisponible(str(e)) from e


def imagen_a_parte(ruta) -> dict:
    """Reduce la imagen (máx. 1600 px, JPEG) para no pasar el límite de la petición."""
    from PIL import Image

    with Image.open(ruta) as im:
        im = im.convert("RGB")
        im.thumbnail((MAX_LADO_IMAGEN, MAX_LADO_IMAGEN))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}}


def generar_json(clave: str, partes: list[dict], instruccion_sistema: str,
                 avisar=print) -> tuple[dict, str]:
    """Envía texto+imágenes y devuelve (json, modelo_usado). Prueba los modelos en orden."""
    cuerpo = {
        "system_instruction": {"parts": [{"text": instruccion_sistema}]},
        "contents": [{"role": "user", "parts": partes}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
    }
    ultimo = ""
    for modelo in MODELOS:
        for intento in range(1, REINTENTOS_POR_MODELO + 1):
            try:
                r = _peticion("POST", f"models/{modelo}:generateContent", clave, cuerpo)
                texto = "".join(p.get("text", "") for p in
                                r["candidates"][0]["content"]["parts"]).strip()
                if texto.startswith("```"):
                    texto = texto.strip("`").removeprefix("json").strip()
                return json.loads(texto), modelo
            except urllib.error.HTTPError as e:
                detalle = _detalle_error(e)
                if e.code in (401, 403) or (e.code == 400 and "API key" in detalle):
                    raise ClaveInvalida(detalle or f"HTTP {e.code}") from e
                ultimo = f"{modelo}: HTTP {e.code} {detalle}"
                if e.code == 404:  # modelo retirado: pasar al siguiente sin reintentar
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                ultimo = f"{modelo}: sin respuesta ({e})"
            except (KeyError, IndexError, json.JSONDecodeError) as e:
                ultimo = f"{modelo}: respuesta inesperada ({e})"
            if intento < REINTENTOS_POR_MODELO:
                time.sleep(4 * intento)
        avisar(f"    · {ultimo} → probando otro modelo")
    raise GeminiNoDisponible(ultimo)
