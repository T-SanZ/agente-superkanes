# Corpus veterinario público para Superkanes

Extractor independiente de Europe PMC. Descarga candidatos a casos publicados de perros y gatos con licencia **CC BY o CC0**, conserva los PDF originales y extrae texto por página con PyMuPDF. No necesita API key ni llama a modelos de IA. No modifica el RAG, las historias clínicas ni las dependencias del agente.

## Uso (macOS / Linux)

```bash
cd agente/veterinary-dataset
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python extractor.py --limit 50
.venv/bin/python analyze.py
```

`--limit` representa el total de documentos de la carpeta. Ejecutar después `--limit 100` intenta añadir los que falten. Repetir la búsqueda omite PMCID, DOI y PDF idénticos ya registrados. `--max-pages` limita páginas de búsqueda (25 resultados por página), no páginas del PDF. `--max-failures` detiene la ejecución tras 20 fallos de descarga por defecto; se puede reanudar.

```bash
.venv/bin/python extractor.py --limit 50 --species dog
.venv/bin/python extractor.py --limit 50 --species cat --keyword renal --output dataset/renal
.venv/bin/python analyze.py --output dataset/renal
.venv/bin/python -m unittest discover -s tests -v
```

El límite es global dentro de cada salida. Cambiar filtros no elimina registros anteriores. Para colecciones independientes utilizar otra salida. Las salidas fuera de `dataset/` requieren su propia exclusión de Git.

## Artefactos

- `pdfs/PMC….pdf`: bytes originales, SHA-256 en el registro.
- `texts/PMC….txt`: texto extraíble, con separadores de página y hash.
- `records/PMC….json`: registro completo por documento, fuente de reanudación.
- `metadata.json`: metadatos compactos para análisis.
- `dataset.jsonl`: un documento por línea, texto completo y arreglo `pages` con número, texto y `needs_ocr`.
- `last_run.json`: objetivo, total real, consulta y contadores de la última ejecución.
- `errors.log`: descargas fallidas, sin datos clínicos privados.

Los registros se confirman después de escribir PDF/TXT. Los agregados se reconstruyen al iniciar y después de cada alta; un cierre entre ambos no pierde los registros. Si se interrumpe una descarga se vuelve a descargar ese documento completo, no se reanuda por bytes. Un bloqueo impide escritores simultáneos. Los hashes se comprueban al reanudar; ante corrupción se detiene sin borrar evidencia. No editar manualmente los archivos del dataset. Consultar los agregados cuando el extractor termine.

Código de salida: `0` objetivo alcanzado; `2` colección incompleta (filtros, fallos o límite de búsqueda); `1` error fatal. Un total alcanzado no equivale a validación veterinaria ni extracción perfecta.

## Límites explícitos

- La selección por tipo de publicación y especie produce **candidatos**; todos tienen `manual_validation: false`. Puede incluir artículos sobre humanos que mencionan mascotas; revisar antes de usarlos.
- Clasificación por palabras clave de título/resumen; no interpreta clínicamente. Categorías no excluyentes.
- Sin OCR: las páginas vacías se conservan y marcan `needs_ocr`. Una página parcialmente escaneada puede tener texto y aún necesitar revisión. Incluso las páginas con texto quedan `needs_review` a nivel documental.
- Tablas, figuras, fórmulas y manuscritos no tienen conversión sin pérdida garantizada. El PDF es la evidencia original. No se descargan suplementos; `supplements_included: false`.
- Licencia tomada literalmente de metadatos Europe PMC y registrada con su fuente. No se aceptan NC/ND/SA ni valores desconocidos. La revisión de figuras de terceros y la validación de licencia en el original siguen pendientes.
- Se usan únicamente enlaces PDF públicos suministrados por Europe PMC. Si devuelven HTML, CAPTCHA o bloqueo, se registra el fallo sin sortear la protección.
- Revisar licencia de PyMuPDF antes de distribuir/integrar esta herramienta en otro producto. Este entorno es independiente del backend.

No copiar automáticamente este corpus al índice genérico del agente. La integración futura debe separar bibliografía pública de evidencia de pacientes, conservar citas y distinguir hechos clínicos de hipótesis. No se incluye entrenamiento ni extracción clínica estructurada por IA.

Fuentes: [Europe PMC REST](https://europepmc.org/RestfulWebService), [PyMuPDF extracción](https://pymupdf.readthedocs.io/en/latest/recipes-text.html).

## Extracción sin PDF: XML completo y HTML de lectura

```bash
.venv/bin/python extractor.py --format xml --limit 50
```

Usa el endpoint público `fullTextXML` de Europe PMC. Conserva `originals/PMC….xml`, genera `html/PMC….html` como **vista derivada**, y exporta TXT/JSONL. El HTML generado no es una descarga de la página de la editorial. Se verifica PMCID y licencia en el XML además de los metadatos de búsqueda. Incluye texto de cuerpo, secciones, tablas, pies de figura y referencias. Los vínculos a imágenes/suplementos se inventarían en `external_resources` con `downloaded: false`. No garantiza equivalencia visual con el PDF. `page_count` es null porque XML no tiene paginación; las citas futuras deberán referenciar secciones.

### HTML descargado manualmente

Colocar cada `articulo.html` junto a un `articulo.json` con estos metadatos (ejemplo ficticio):

```json
{"id":"PMC123","title":"Canine case report","license":"cc by","source_url":"https://example.org/article","doi":null}
```

```bash
.venv/bin/python import_html.py /ruta/a/los/articulos --output dataset/html-local
```

Importa `.html` y `.htm` del directorio indicado. Conserva bytes originales, no ejecuta scripts y exige contenedor de artículo, extensión mínima y encabezados. Estas comprobaciones no garantizan completitud: revisar cada importación. La licencia del archivo lateral queda marcada como pendiente de verificación. Menús y scripts se retiran de la extracción; las imágenes permanecen referenciadas, sin descargarse. Nunca abrir HTML originales no confiables dentro de la aplicación; la vista generada contiene solo texto escapado.

Los originales PDF anteriores siguen siendo compatibles. La colección cuenta documentos únicos entre formatos: para reprocesar todo en otro formato, usar una salida independiente. No se sobrescriben registros previos.

### Colección extraída el 3 de diciembre de 2026

Se obtuvieron 50 originales XML con licencia CC BY y sus vistas HTML/TXT/JSONL. Abrir `dataset/index.html` para recorrer la colección. `dataset/acquisition_run.json` conserva los resultados de descarga y `dataset/analysis.json` contiene los conteos. Se verificaron hashes y reanudación sin duplicados. Los 50 documentos siguen pendientes de revisión veterinaria; imágenes y suplementos no están descargados. La extracción no incorpora automáticamente documentos al RAG.
