"""Lee la carpeta del mes: Link.txt, el texto de cada obligación, capturas y adjuntos.

Las CIFRAS de los Excel las cuenta este módulo (no la IA): filas cuyo mes y año
coinciden con el del informe. Se tolera lo que pasa en las hojas reales:
- la columna "Mes" dice "Octubre" pero hay filas de otro año → se descartan por año;
- fechas con día y mes invertidos (Excel las leyó al revés) → se aceptan si la
  columna "Mes" confirma el mes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import comun as c

# Parámetros que Outlook/SharePoint agregan al copiar un enlace desde el correo.
# (se comparan en minúscula: Outlook los pone a veces en mayúscula, a veces no)
_PARAMS_RASTREO = {"ct", "or", "cid", "si", "slsync", "ga", "clickparams", "xsdata", "sdata",
                   "wdprevioussession", "wdprevioussessionsrc"}
_RE_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_RE_TELEFONO = re.compile(r"(?<!\d)(?:\+?57\s?)?(?:3\d{2}|60\d)[\s-]?\d{3}[\s-]?\d{4}(?!\d)")
NOMBRES_LINKS = {"link.txt", "links.txt", "enlace.txt", "enlaces.txt"}


def enmascarar(texto: str) -> str:
    """Quita correos y celulares de terceros antes de mandar texto a la IA (no los necesita)."""
    return _RE_TELEFONO.sub("[teléfono]", _RE_CORREO.sub("[correo]", texto))


_RE_FECHA_TXT = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d\d)\b")


@dataclass
class Enlace:
    id: str
    obligaciones: list[int]
    titulo: str
    url: str
    es_carpeta: bool = False   # título "OBLIGACIÓN N" → va en el cuadro
    texto: str = ""            # lo que se dice de ese enlace (cuando no hay captura ni .txt)


@dataclass
class Adjunto:
    id: str
    ruta: Path
    resumen: str = ""          # lo que se le cuenta a la IA
    cifras: list[str] = field(default_factory=list)  # cifras verificadas (para validar)


@dataclass
class Captura:
    id: str
    ruta: Path


@dataclass
class Obligacion:
    numero: int
    texto_contrato: str
    borrador: str
    enlaces: list[Enlace]
    capturas: list[Captura]
    adjuntos: list[Adjunto]
    avisos: list[str] = field(default_factory=list)

    @property
    def carpeta(self) -> Enlace | None:
        return next((e for e in self.enlaces if e.es_carpeta), None)

    @property
    def vacia(self) -> bool:
        b = self.borrador.strip().upper()
        return (not b or b in {"NA", "N/A", "N.A."}) and not self.capturas and not self.adjuntos \
            and not [e for e in self.enlaces if not e.es_carpeta or e.texto]


# ---------------------------------------------------------------- texto
def leer_txt(ruta: Path) -> str:
    """Lee un .txt venga como venga (Bloc de notas puede guardar UTF-8, UTF-16 o ANSI)."""
    datos = ruta.read_bytes()
    for cod in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            texto = datos.decode(cod)
            if cod == "utf-16" and not datos.startswith((b"\xff\xfe", b"\xfe\xff")):
                continue
            return texto
        except UnicodeDecodeError:
            continue
    return datos.decode("utf-8", errors="replace")


def sin_comentarios(texto: str) -> str:
    lineas = [l.rstrip() for l in texto.splitlines() if not l.lstrip().startswith("#")]
    return "\n".join(lineas).strip()


# ---------------------------------------------------------------- enlaces
def limpiar_url(url: str) -> tuple[str, bool]:
    """Quita parámetros de rastreo de Outlook SIN tocar el resto (SharePoint es quisquilloso
    con la codificación: %2F debe seguir siendo %2F). Devuelve (url, se_limpió)."""
    url = url.strip().strip("<>\"'").replace("&amp;", "&")
    partes = urlsplit(url)
    if not partes.query:
        return url, False
    trozos = partes.query.split("&")
    limpios = [t for t in trozos if t.split("=", 1)[0].lower() not in _PARAMS_RASTREO]
    if len(limpios) == len(trozos):
        return url, False
    return urlunsplit(partes._replace(query="&".join(limpios))), True


_RE_OBLIG = re.compile(r"obligaci[oó]n(?:es)?\s*[:#.]?\s*(\d+(?:\s*(?:[-,/;]|y)\s*\d+)*)\s*$", re.I)
_RE_NUMS_FINAL = re.compile(r"(?<![\w])(\d{1,2}(?:\s*(?:[-,/;]|y)\s*\d{1,2})*)\s*$")


def titulo_y_obligaciones(linea: str) -> tuple[str, list[int]]:
    """«Piezas graficas Obligación 1 - 5 - 6» → ("Piezas graficas", [1, 5, 6]).
    También: «Publicaciones en la pag web 3», «Redes - Obligación 1 - 5», «Obligación 2»."""
    l = linea.strip()
    m = _RE_OBLIG.search(l) or _RE_NUMS_FINAL.search(l)
    if not m:
        return l, []
    nums = [int(x) for x in re.findall(r"\d+", m.group(1))]
    titulo = l[: m.start()].strip(" -–—:|,")
    return titulo, nums


def _nuevo_enlace(titulo: str, nums: list[int], url: str, texto: str, donde: str,
                  avisos: list[str]) -> Enlace | None:
    if not nums:
        avisos.append(f"{donde}: «{titulo[:60]}» no dice a qué obligación pertenece → se ignoró. "
                      "Escribe al final del nombre: Obligación 1 - 3")
        return None
    if " " in url.strip():
        avisos.append(f"{donde}: el enlace tiene espacios (¿quedó cortado o pegado con texto?).")
        url = url.split()[0]
    url, _ = limpiar_url(url)   # limpieza silenciosa: no hay nada que revisar
    if not titulo:  # la línea decía solo «Obligación 2» → carpeta de esa obligación (va en el cuadro)
        titulo = f"OBLIGACIÓN {nums[0]}"
    es_carpeta = bool(re.fullmatch(r"OBLIGACION\s*\d+", c.sin_tildes(titulo).upper()))
    return Enlace(id="", obligaciones=nums, titulo=titulo, url=url, es_carpeta=es_carpeta, texto=texto.strip())


def _linea_con_barras(l: str, donde: str, avisos: list[str]) -> Enlace | None:
    """Formato antiguo en una línea: nombre | obligación | texto | enlace (cualquier orden)."""
    partes = [p.strip() for p in re.split(r"\s*\|\s*", l) if p.strip()]
    url = next(p for p in partes if re.match(r"https?://", p, re.I))
    resto = [p for p in partes if p is not url]
    solo_num = r"(?:obligaci[oó]n\s*)?\d+(?:\s*[,y-]\s*\d+)*"
    num_i = next((i for i, p in enumerate(resto) if re.fullmatch(r"\d+(?:\s*[,y-]\s*\d+)*", p)), None)
    if num_i is None:
        num_i = next((i for i, p in enumerate(resto) if re.fullmatch(solo_num, p, re.I)), None)
    nums = [int(x) for x in re.findall(r"\d+", resto.pop(num_i))] if num_i is not None else []
    titulo = resto[0] if resto else ""
    return _nuevo_enlace(titulo, nums, url, " ".join(resto[1:]), donde, avisos)


def leer_links(ruta: Path) -> tuple[list[Enlace], list[str]]:
    """Formato principal (bloques separados por un renglón en blanco):

        Piezas graficas Obligación 1 - 5 - 6
        https://...
        (opcional) lo que se hizo con ese enlace, en las líneas de abajo

    También acepta el formato de una línea con barras: nombre | obligación | texto | enlace.
    """
    enlaces: list[Enlace] = []
    avisos: list[str] = []
    if not ruta.exists():
        return enlaces, [f"No hay archivo de enlaces ({c.NOMBRE_LINKS}): el informe saldrá sin enlaces."]
    nombre = ruta.name
    titulo_pend: tuple[str, int] | None = None   # (línea de título, número de línea)
    actual: Enlace | None = None                  # enlace del bloque, para pegarle el texto
    for n, linea in enumerate(leer_txt(ruta).splitlines(), start=1):
        l = linea.strip()
        if l.startswith("#"):
            continue
        if not l:                                 # renglón en blanco = fin del bloque
            if titulo_pend and not actual:
                avisos.append(f"{nombre}, línea {titulo_pend[1]}: «{titulo_pend[0][:60]}» no tiene enlace debajo → se ignoró.")
            titulo_pend, actual = None, None
            continue
        donde = f"{nombre}, línea {n}"
        if "|" in l and re.search(r"https?://", l, re.I):
            e = _linea_con_barras(l, donde, avisos)
            if e:
                enlaces.append(e)
            titulo_pend, actual = None, None
            continue
        url_m = re.match(r"https?://\S+", l, re.I)
        if url_m:
            if titulo_pend is None:
                avisos.append(f"{donde}: hay un enlace sin nombre ni obligación encima → se ignoró.")
                continue
            titulo, nums = titulo_y_obligaciones(titulo_pend[0])
            actual = _nuevo_enlace(titulo, nums, l, "", f"{nombre}, línea {titulo_pend[1]}", avisos)
            if actual:
                enlaces.append(actual)
            titulo_pend = None
            continue
        if actual:                                # texto debajo del enlace
            actual.texto = (actual.texto + " " + l).strip()
        elif titulo_pend:                         # varias líneas antes del enlace: la 1.ª es el título
            titulo, nums = titulo_y_obligaciones(l)
            if nums and not titulo_y_obligaciones(titulo_pend[0])[1]:
                titulo_pend = (f"{titulo_pend[0]} {l}", titulo_pend[1])
        else:
            titulo_pend = (l, n)
    if titulo_pend and not actual:
        avisos.append(f"{nombre}, línea {titulo_pend[1]}: «{titulo_pend[0][:60]}» no tiene enlace debajo → se ignoró.")
    return enlaces, avisos


# ---------------------------------------------------------------- adjuntos
def _fecha_de(valor) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        m = _RE_FECHA_TXT.search(valor)
        if m:
            d, mm, a = map(int, m.groups())
            try:
                return date(a, mm, d)
            except ValueError:
                return None
    return None


def resumir_excel(ruta: Path, mes: int, anio: int) -> tuple[str, list[str]]:
    from openpyxl import load_workbook

    nombre_mes = c.MESES[mes - 1]
    wb = load_workbook(ruta, read_only=True, data_only=True)
    lineas, cifras = [], []
    for ws in wb.worksheets:
        filas = [r for r in ws.iter_rows(values_only=True) if r and any(v not in (None, "") for v in r)]
        if not filas:
            continue
        enc = next((r for r in filas[:15] if sum(isinstance(v, str) and v.strip() != "" for v in r) >= 3), filas[0])
        del_mes = []
        for r in filas:
            textos = {c.sin_tildes(str(v)).strip().upper() for v in r if isinstance(v, str)}
            fechas = [f for f in (_fecha_de(v) for v in r) if f]
            mes_fila = next((m for m in c.MESES if m in textos), None)
            if mes_fila:
                # La columna «Mes» manda (las fechas pueden venir con día y mes invertidos);
                # de la fecha solo se toma el año.
                anio_fila = fechas[0].year if fechas else (anio if str(anio) in " ".join(map(str, r)) else None)
                ok = mes_fila == nombre_mes and anio_fila == anio
            else:
                ok = bool(fechas) and (fechas[0].month, fechas[0].year) == (mes, anio)
            if ok:
                del_mes.append(r)
        cab = " | ".join(str(v).strip() for v in enc if v not in (None, ""))[:300]
        lineas.append(f"  Hoja «{ws.title}» — columnas: {cab}")
        lineas.append(f"    CIFRA VERIFICADA: {len(del_mes)} filas de {nombre_mes.lower()} {anio} (de {len(filas)} filas en total)")
        if del_mes:
            cifras.append(str(len(del_mes)))
            for r in del_mes[:25]:
                celdas = [str(v).strip().replace("\n", " ")[:90] for v in r if v not in (None, "")]
                lineas.append("    · " + " | ".join(celdas)[:260])
            if len(del_mes) > 25:
                lineas.append(f"    … y {len(del_mes) - 25} filas más")
    return "\n".join(lineas) or "  (hoja vacía)", cifras


def resumir_pdf(ruta: Path) -> str:
    from pypdf import PdfReader

    lector = PdfReader(str(ruta))
    texto = " ".join((p.extract_text() or "") for p in lector.pages[:2])
    return f"  {len(lector.pages)} página(s). Inicio: " + re.sub(r"\s+", " ", texto)[:1500]


def resumir_docx(ruta: Path) -> str:
    import docx

    texto = " ".join(p.text for p in docx.Document(str(ruta)).paragraphs)
    return "  Inicio: " + re.sub(r"\s+", " ", texto)[:1500]


def resumir_adjunto(ruta: Path, mes: int, anio: int) -> tuple[str, list[str], str | None]:
    r, cifras, aviso = _resumir_adjunto(ruta, mes, anio)
    return enmascarar(r), cifras, aviso


def _resumir_adjunto(ruta: Path, mes: int, anio: int) -> tuple[str, list[str], str | None]:
    ext = ruta.suffix.lower()
    try:
        if ext in (".xlsx", ".xlsm"):
            r, cifras = resumir_excel(ruta, mes, anio)
            return r, cifras, None
        if ext == ".pdf":
            return resumir_pdf(ruta), [], None
        if ext == ".docx":
            return resumir_docx(ruta), [], None
        if ext in (".txt", ".csv"):
            return "  Inicio: " + leer_txt(ruta)[:1500], [], None
    except Exception as e:  # noqa: BLE001
        return "  (no se pudo leer el contenido)", [], f"No se pudo leer «{ruta.name}»: {e}"
    return "  (archivo adjunto; su contenido no se lee automáticamente)", [], None


# ---------------------------------------------------------------- carpeta del mes
def buscar_links(raiz: Path) -> Path:
    """Link.txt, Links.txt o Enlaces.txt (como la persona lo haya llamado)."""
    for p in sorted(raiz.iterdir()):
        if p.is_file() and p.name.lower() in NOMBRES_LINKS:
            return p
    return raiz / c.NOMBRE_LINKS


def carpeta_obligacion(raiz: Path, n: int) -> Path | None:
    """«2», «Obligacion 2», «OBLIGACIÓN 2»…: la subcarpeta cuyo único número es n."""
    for p in sorted(raiz.iterdir()):
        if p.is_dir() and not p.name.startswith((".", "_")):
            nums = re.findall(r"\d+", p.name)
            if len(nums) == 1 and int(nums[0]) == n:
                return p
    return None


def leer_informe(raiz: Path, cfg: dict, mes: int, anio: int) -> tuple[list[Obligacion], list[str]]:
    enlaces, avisos_generales = leer_links(buscar_links(raiz))
    numeros = {o["numero"] for o in cfg["obligaciones"]}
    for e in enlaces:
        fuera = [n for n in e.obligaciones if n not in numeros]
        if fuera:
            avisos_generales.append(f"{c.NOMBRE_LINKS}: «{e.titulo}» dice obligación {fuera}, que no existe en el contrato.")

    obligaciones = []
    for o in cfg["obligaciones"]:
        n = o["numero"]
        carpeta = carpeta_obligacion(raiz, n)
        avisos: list[str] = []
        # Cualquier .txt de la carpeta es el texto de «lo que se hizo» (el nombre no importa).
        txts = sorted(p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() == ".txt") if carpeta else []
        borrador = "\n\n".join(t for t in (sin_comentarios(leer_txt(p)) for p in txts) if t)

        imagenes, otros = [], []
        if carpeta:
            for p in sorted(carpeta.rglob("*")):
                if not p.is_file() or p.name.startswith((".", "~$")) or p in txts:
                    continue
                if p.suffix.lower() in c.EXT_IMAGEN:
                    if p.parent.name.lower() != c.NOMBRE_CAPTURAS.lower():
                        avisos.append(f"La imagen «{p.name}» no está en «{c.NOMBRE_CAPTURAS}»; se usó igual como captura.")
                    imagenes.append(p)
                else:
                    otros.append(p)
        # Sin nombre fijo: el orden es el de creación (el orden en que se tomaron).
        imagenes.sort(key=lambda p: (p.stat().st_mtime, p.name.lower()))
        capturas = [Captura(id=f"C{i}", ruta=p) for i, p in enumerate(imagenes, start=1)]

        adjuntos = []
        for i, p in enumerate(otros, start=1):
            resumen, cifras, aviso = resumir_adjunto(p, mes, anio)
            if aviso:
                avisos.append(aviso)
            adjuntos.append(Adjunto(id=f"A{i}", ruta=p, resumen=resumen, cifras=cifras))

        propios = [Enlace(**{**e.__dict__}) for e in enlaces if n in e.obligaciones]
        k = 0
        for e in propios:
            if not e.es_carpeta:
                k += 1
                e.id = f"L{k}"
        if sum(e.es_carpeta for e in propios) > 1:
            avisos.append("Hay más de un enlace «OBLIGACIÓN N»; en el cuadro se usa el primero.")

        ob = Obligacion(numero=n, texto_contrato=o["texto"], borrador=borrador, enlaces=propios,
                        capturas=capturas, adjuntos=adjuntos, avisos=avisos)
        textos_links = [e for e in propios if e.texto]
        if not borrador and not textos_links and not ob.vacia:
            avisos.append("No hay texto de lo que se hizo (ni en el .txt ni en los enlaces): se redactó con las "
                          "evidencias y el informe anterior como referencia. Revísalo con cuidado.")
        obligaciones.append(ob)
    return obligaciones, avisos_generales
