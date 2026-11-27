# Automatización de informes mensuales — Alcaldía Local de Tunjuelito

Herramienta para que los contratistas del equipo de comunicaciones armen su informe mensual
(un Word por obligación + resumen para el aplicativo) a partir de una carpeta de evidencias.
La redacción la mejora **Gemini** (cada persona usa su propia clave gratuita).

**Descarga (Windows):** pestaña *Releases* → **Última versión** → el `.zip` con tu nombre.
Dentro viene `INSTRUCTIVO.pdf` con el paso a paso.

## Flujo
1. `1_PREPARAR_CARPETAS.bat` → crea `Informe <MES> <AÑO>/` con `Link.txt` y una carpeta por obligación
   (`Que se hizo.txt` + `Capturas/`).
2. Durante el mes la persona carga capturas, documentos, textos y enlaces.
3. `2_GENERAR_INFORME.bat` → `Entregables <MES> <AÑO>/`:
   - `CPS …/OBLIGACIÓN N/Obligación N.docx` (+ adjuntos) — lo que se sube al Drive;
   - `Resumen_Aplicativo.txt` y `Revision.txt` — FUERA de la carpeta CPS (no se entregan).

`Link.txt` (o `Links.txt`): bloques separados por un renglón en blanco —
```
Piezas graficas Obligación 1 - 5 - 6
https://gobiernobogota.sharepoint.com/...
(opcional) lo que se hizo con ese enlace
```
Las obligaciones van al final del nombre («Obligación 1 - 5 - 6» o solo «3»). El rastreo de Outlook
se quita solo. Un bloque cuyo nombre es solo «Obligación N» va al cuadro «Medio de verificación».
También se acepta el formato antiguo de una línea: `nombre | obligación | texto | enlace`.

## Código (`app/`)
| Archivo | Qué hace |
|---|---|
| `preparar_carpetas.py` | Paso 1 (sin IA, no sobrescribe). |
| `generar_informe.py` | Paso 2: orquesta, respalda entregables anteriores, escribe resumen y revisión. |
| `evidencias.py` | Lee la carpeta (tolerante: carpetas `2` u `Obligacion 2`, cualquier `.txt`, `Link(s).txt`), cuenta filas del mes en los Excel, enmascara correos/teléfonos. |
| `redaccion.py` | Prompt de Gemini (texto + capturas en 1 petición), validación, caché `.memoria_ia/`, plan B sin IA. |
| `gemini.py` | REST sin librerías; modelos `3.6-flash → 3.8 → 2.5 → flash-lite-latest`. |
| `word.py` | Formato del informe (cuadro de 2 columnas, bordes `#156082`). |
| `clave.py` | Pide la clave una vez y la guarda en `%APPDATA%\InformeMensual\` (fuera del paquete). |

Referencia de estilo: el informe del mes anterior (la caché del mes anterior o `informe_anterior`
en la configuración de la persona). Nunca se copian cifras ni fechas de ese mes.

## Agregar una persona
1. Crear `personas/<contrato>_<nombre>.json` (copiar el de Verónica: nombre, contrato, carpeta
   del entregable, rol, texto de cada obligación y, opcional, `informe_anterior`).
2. Agregar el nombre del archivo a `matrix.persona` en `.github/workflows/empaquetar.yml`.
3. Push a `main`: GitHub Actions arma el zip en Windows, lo prueba y lo publica en **ultima-version**.

## Desarrollo (Mac/Linux)
```bash
pip install -r requirements.txt
cd app
python preparar_carpetas.py --config ../personas/074-2026_veronica_roa.json --base /tmp/prueba --mes noviembre
GEMINI_API_KEY=... python generar_informe.py "/tmp/prueba/Informe NOVIEMBRE 2026" --config ../personas/074-2026_veronica_roa.json
python ../docs/hacer_instructivo.py   # regenerar el PDF
```
