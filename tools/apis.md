# APIs públicas sin llave para tu herramienta (RETO del Lab 4)

La común en clase es **festivos de Colombia**. Puedes cambiarla por una que le sirva a tu institución. Reglas: timeout de 5 s, validación con Pydantic, cada falla traducida a `ToolError` y un simulador en `tests/` (nunca la API real en las pruebas).

| API | Ejemplo de llamada | Pregunta que resuelve |
|---|---|---|
| Nager.Date · festivos | `https://date.nager.at/api/v3/PublicHolidays/2026/CO` | «¿El lunes hay clase?» |
| Open-Meteo · clima | `https://api.open-meteo.com/v1/forecast?latitude=2.44&longitude=-76.61&current=temperature_2m,precipitation` | «¿Llueve hoy en Popayán?» |
| datos.gov.co · TRM | `https://www.datos.gov.co/resource/32sa-8pi3.json?$order=vigenciadesde DESC&$limit=1` | «¿A cuánto está el dólar?» |
| OpenAlex · publicaciones | `https://api.openalex.org/works?search=agentes&per-page=3` | «Artículos sobre X» |
| Open Library · libros | `https://openlibrary.org/search.json?q=machine+learning&limit=3` | «¿Hay libros sobre X?» |
| Wikipedia · resumen | `https://es.wikipedia.org/api/rest_v1/page/summary/Popay%C3%A1n` | «¿Qué es X?» |

Estado: [HIPÓTESIS] hasta que el instructor confirme que cada URL responde (prueba de CC, 19-nov).
