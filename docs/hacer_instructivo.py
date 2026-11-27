"""Genera docs/INSTRUCTIVO.pdf (va dentro del zip). Correr tras cambiar el texto:
    python3 docs/hacer_instructivo.py
"""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

AZUL = colors.HexColor("#156082")
SALIDA = Path(__file__).with_name("INSTRUCTIVO.pdf")
DESCARGA = ("https://github.com/juancita/Automatizacion-Informes-Tunjuelito/releases/"
            "download/ultima-version/")

e = getSampleStyleSheet()
T = ParagraphStyle("T", parent=e["Title"], textColor=AZUL, fontSize=20, spaceAfter=4)
H = ParagraphStyle("H", parent=e["Heading2"], textColor=AZUL, spaceBefore=14, spaceAfter=6)
P = ParagraphStyle("P", parent=e["BodyText"], fontSize=10.5, leading=14.5, spaceAfter=5)
PASO = ParagraphStyle("PASO", parent=P, leftIndent=16, bulletIndent=2)
NOTA = ParagraphStyle("NOTA", parent=P, fontSize=9.5, textColor=colors.HexColor("#444444"))
CODIGO = ParagraphStyle("C", parent=e["Code"], fontSize=8.6, leading=11, backColor=colors.HexColor("#F2F5F7"),
                        borderPadding=6, leftIndent=6, rightIndent=6, spaceBefore=4, spaceAfter=8)


def pasos(items):
    return [Paragraph(t, PASO, bulletText=f"{i}.") for i, t in enumerate(items, start=1)]


def caja(texto, color="#FFF6E0"):
    t = Table([[Paragraph(texto, P)]], colWidths=[16.2 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(color)),
                           ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#E0B84C")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


h = []
h += [Paragraph("Informe mensual automático", T),
      Paragraph("Cómo usar la herramienta (Windows). Tú cargas las evidencias; el programa arma un Word por "
                "obligación con buena redacción, el resumen para el aplicativo y una lista de cosas por revisar.", P)]

h += [Paragraph("1. Instalar (solo la primera vez)", H)]
h += pasos([
    f"Descarga el archivo <b>.zip</b> con tu nombre desde:<br/><font size=8.5>{DESCARGA}</font><br/>"
    "(o desde el enlace que te compartieron).",
    "Muévelo a <b>Documentos</b>, haz clic derecho → <b>Extraer todo…</b> → <b>Extraer</b>.",
    "Queda la carpeta <b>Informe-Mensual</b>. Adentro están los archivos que vas a usar: "
    "<b>1_PREPARAR_CARPETAS.bat</b>, <b>2_GENERAR_INFORME.bat</b> y <b>CAMBIAR_CLAVE_GEMINI.bat</b>. "
    "No muevas ni borres las carpetas <i>app</i> y <i>python</i>.",
])
h.append(caja("<b>Si Windows muestra «Windows protegió su PC»</b> al abrir un .bat: clic en <b>Más información</b> "
              "→ <b>Ejecutar de todas formas</b>. Pasa solo la primera vez porque el programa no viene de una tienda."))
h.append(Spacer(1, 6))
h.append(Paragraph("Tus informes se guardan en la carpeta <b>Informes mensuales</b>, al lado de <i>Informe-Mensual</i>. "
                   "Así, cuando haya una versión nueva, reemplazas la carpeta <i>Informe-Mensual</i> y no se pierde nada.", NOTA))

h += [Paragraph("2. Crear tu clave de Gemini (una sola vez)", H),
      Paragraph("Gemini es la inteligencia artificial de Google que mejora la redacción. Cada persona usa su propia "
                "clave: es <b>gratis</b> y no pide tarjeta.", P)]
h += pasos([
    "Abre en Chrome: <b>https://aistudio.google.com/apikey</b>",
    "Inicia sesión con tu cuenta de <b>Gmail</b> (la personal; el correo de la Alcaldía es de Microsoft y no sirve aquí).",
    "Si es la primera vez, Google muestra sus condiciones: marca la casilla de aceptación y pulsa <b>Continuar</b>.",
    "Pulsa el botón azul <b>Create API key</b> (o <b>Crear clave de API</b>). Si te pregunta por un proyecto, "
    "elige <b>Create API key in new project</b> (crear en un proyecto nuevo).",
    "Aparece la clave: una línea larga que empieza por <b>AIza</b>. Pulsa <b>Copiar</b> (el ícono de dos hojas).",
    "Haz doble clic en <b>2_GENERAR_INFORME.bat</b> (o en <b>CAMBIAR_CLAVE_GEMINI.bat</b>). En la ventana negra, "
    "pega la clave con <b>Ctrl + V</b> (o clic derecho) y pulsa <b>Enter</b>.",
    "Debe decir <b>✓ Clave guardada en este equipo</b>. <b>No se vuelve a pedir</b>, ni siquiera al actualizar el programa.",
])
h.append(caja("No compartas tu clave. Si la borras en Google, cambias de computador o el programa dice que fue "
               "rechazada, crea otra (pasos 1 a 5) y usa <b>CAMBIAR_CLAVE_GEMINI.bat</b>. "
               "Si no tienes clave, el programa funciona igual pero deja tus textos tal cual.", "#EAF3F8"))

h.append(PageBreak())
h += [Paragraph("3. Cada mes — Paso 1: preparar carpetas", H)]
h += pasos([
    "Doble clic en <b>1_PREPARAR_CARPETAS.bat</b>.",
    "Escribe el mes (por ejemplo <b>noviembre</b>) o pulsa Enter para el mes actual.",
    "Se abre la carpeta <b>Informe NOVIEMBRE 2026</b> con esto:",
])
h.append(Preformatted(
    "Informe NOVIEMBRE 2026\\\n"
    "   Link.txt                  <- todos los enlaces del mes\n"
    "   Obligacion 1\\\n"
    "      Que se hizo.txt        <- lo que hiciste, con tus palabras\n"
    "      Capturas\\             <- pantallazos (con cualquier nombre)\n"
    "      (aquí sueltos: Excel, PDF, Word de esa obligación)\n"
    "   Obligacion 2\\ ...", CODIGO))
h.append(Paragraph("Si ejecutas el paso 1 otra vez no borra nada: solo crea lo que falte.", NOTA))

h += [Paragraph("4. Durante el mes: cargar evidencias", H)]
h += pasos([
    "<b>Capturas</b>: guárdalas en la carpeta <i>Capturas</i> de la obligación. El nombre no importa; "
    "el programa las mira y las ordena por la fecha en que las tomaste.",
    "<b>Documentos</b> (Excel, PDF, Word): sueltos en la carpeta de la obligación. Se copian al entregable "
    "y el programa los lee (de los Excel cuenta él mismo las filas del mes).",
    "<b>Que se hizo.txt</b>: escribe lo que hiciste, sin preocuparte por la redacción. Incluye fechas, cifras y "
    "nombres de actividades. Si no hubo nada ese mes, escribe <b>NA</b>.",
    "<b>Link.txt</b>: por cada enlace, una línea con el nombre y las obligaciones, debajo el enlace, "
    "y un renglón en blanco antes del siguiente:",
])
h.append(Preformatted(
    "Piezas graficas Obligación 1 - 5 - 6\n"
    "https://gobiernobogota.sharepoint.com/...\n\n"
    "Publicaciones en la pag web 3\n"
    "https://gobiernobogota.sharepoint.com/...\n\n"
    "Comunicados Obligación 2 - 3\n"
    "https://gobiernobogota.sharepoint.com/...\n"
    "Redacté 8 comunicados para medios y la página web     <- opcional", CODIGO))
h += [Paragraph("• Las obligaciones van al final del nombre: «Obligación 1 - 5 - 6» o solo el número («… web 3»).", P),
      Paragraph("• Puedes pegar el enlace tal como lo copias de Outlook o SharePoint: el programa le quita lo que sobra.", P),
      Paragraph("• Debajo del enlace puedes escribir lo que hiciste (opcional). Si una obligación solo tiene enlaces, "
                "el informe se redacta con eso y con tu informe del mes anterior como guía.", P),
      Paragraph("• Si un enlace es la carpeta general de una obligación, escribe solo «Obligación 2» como nombre: "
                "irá en el cuadro «Medio de verificación».", P)]

h.append(PageBreak())
h += [Paragraph("5. Al final del mes — Paso 2: generar el informe", H)]
h += pasos([
    "Doble clic en <b>2_GENERAR_INFORME.bat</b> (también puedes arrastrar la carpeta del mes encima del archivo).",
    "Si tienes varias carpetas de meses, escribe el número del que quieres generar.",
    "Espera: el programa muestra el avance obligación por obligación (unos segundos por cada una).",
    "Al terminar se abre la carpeta <b>Entregables NOVIEMBRE 2026</b>:",
])
h.append(Preformatted(
    "Entregables NOVIEMBRE 2026\\\n"
    "   CPS 074-2026 ...\\          <- ESTA es la carpeta que se sube al Drive\n"
    "      OBLIGACIÓN 1\\Obligación 1.docx  (+ sus Excel/PDF)\n"
    "   Resumen_Aplicativo.txt     <- para copiar en el aplicativo (no se entrega)\n"
    "   Revision.txt               <- avisos para revisar (no se entrega)", CODIGO))

h += [Paragraph("6. Revisar y entregar", H)]
h += pasos([
    "Abre <b>Revision.txt</b>: dice qué revisar (cifras por confirmar, enlaces que faltan, capturas que parecen "
    "de otro mes, obligaciones que quedaron en NA).",
    "Abre cada <b>Obligación N.docx</b> y ajusta lo necesario. La IA redacta bien, pero <b>tú respondes por el "
    "contenido</b>: lee antes de entregar.",
    "Sube la carpeta <b>CPS …</b> al Drive / OneDrive como siempre.",
    "Copia cada texto de <b>Resumen_Aplicativo.txt</b> en el aplicativo (máximo 1.500 caracteres; ya vienen dentro del límite).",
])
h.append(caja("Si vuelves a ejecutar el paso 2 (por ejemplo, después de agregar una captura), el programa guarda "
              "una copia de los Word anteriores en <b>_Respaldo &lt;fecha&gt;</b> y solo vuelve a consultar a Gemini "
              "las obligaciones que cambiaron."))

h += [Paragraph("7. Problemas frecuentes", H)]
filas = [["Lo que pasa", "Qué hacer"],
         ["«Google rechazó la clave»", "Crea una clave nueva (sección 2) y usa CAMBIAR_CLAVE_GEMINI.bat."],
         ["«HTTP 429 … quota»", "Se acabó el cupo gratis del día. El programa prueba otros modelos; si todos fallan, "
                                "la obligación sale con tu texto tal cual. Vuelve a ejecutar más tarde o al día siguiente."],
         ["«No se pudo guardar … ¿está abierto?»", "Cierra el Word de esa obligación y ejecuta el paso 2 otra vez."],
         ["Una obligación salió en NA", "No encontró evidencias en su carpeta ni en Link.txt. Revisa el número de la carpeta."],
         ["La ventana se cierra sola", "Abre el .bat otra vez; si se repite, toma una foto del mensaje y envíala."]]
t = Table([[Paragraph(a, NOTA), Paragraph(b, NOTA)] for a, b in filas], colWidths=[5.2 * cm, 11 * cm])
t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B9CBD6")),
                       ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E3EEF4")),
                       ("VALIGN", (0, 0), (-1, -1), "TOP")]))
h.append(KeepTogether(t))

SimpleDocTemplate(str(SALIDA), pagesize=letter, leftMargin=2.3 * cm, rightMargin=2.3 * cm,
                  topMargin=2 * cm, bottomMargin=2 * cm, title="Informe mensual automático — Instructivo",
                  author="Equipo de comunicaciones — Alcaldía Local de Tunjuelito").build(h)
print(f"OK: {SALIDA}")
