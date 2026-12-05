# Lab 8 · Observa tu agente: costo, trazas y prompts · Sesión 8 · 240'

| Ficha | |
|---|---|
| Tipo | Construye · 65 % de lab |
| Rama de inicio → fin | `s8-start` → `s8-end` (`s8-start` ya trae la Sesión 7 resuelta) |
| Entregable | `/chat` devuelve `X-Cost-USD` · `/metrics` con su costo y latencia reales · tag `v1.0` antes de las 12:00 |
| Rúbrica | R1 (manejo de costo) · R7 (despliegue) · R8 (README con costo medido) |

## Lo que vas a aprender

Al terminar podrás:
1. **Calcular** cuánto cuesta cada petición de tu agente (tokens × precio) y **mostrarlo** en cada respuesta.
2. **Trazar** una petición de punta a punta: cada llamada al modelo, sus tokens, su tiempo y la versión del prompt que respondió.
3. **Leer** el comportamiento de tu agente desplegado (`/metrics` y los logs de Azure) sin exponer datos de las personas.

## Escenario

Su agente responde, recuerda, usa herramientas y se defiende. Pero si mañana Lumen pregunta «¿cuánto nos cuesta cada pregunta?», «¿por qué esta respuesta tardó 8 segundos?» o «¿qué prompt estaba en producción el martes?», hoy no tienen cómo responder. Un agente que no se ve no se puede operar.

## Conceptos

### 1 · Log, métrica y traza

| | Qué es | Ejemplo en su agente | Para qué |
|---|---|---|---|
| **Log** | Una línea por evento | `{"rid":"a1b2","path":"/chat","costo_usd":0.0009,…}` | Investigar UNA petición |
| **Métrica** | Un número agregado en el tiempo | `costo_p50_usd`, `ms_p95` en `/metrics` | Ver la tendencia y alertar |
| **Traza** | El recorrido de una petición, paso a paso | embedding 40 ms → chat 900 ms → herramienta → chat 700 ms | Saber DÓNDE se fue el tiempo y el dinero |

### 2 · Cuánto cuesta una petición

`costo = tokens_entrada × precio_entrada + tokens_salida × precio_salida` (por millón). En un agente con herramientas, **una pregunta son varias llamadas** al modelo: la traza las suma. Los precios cambian: viven en variables de entorno (`PRICE_CHAT_IN`, `PRICE_CHAT_OUT`), no en el código.

> **Experiencia de campo** · *medido por CC el 20-nov (S4):* una pregunta que dispara una herramienta hace 2 vueltas al modelo y gasta casi el doble de tokens que una sin herramienta. Sin traza, eso no se ve.

### 3 · Qué prompt respondió (y qué no se guarda)

- Cada llamada guarda la **versión del prompt**: un hash de 8 caracteres de su parte estable. Si alguien cambia el system prompt, la versión cambia y se ve en `/metrics`.
- Por defecto los logs **no** guardan la pregunta ni la respuesta. Con `LOG_PROMPTS=1` se guarda un recorte de 200 caracteres con correos y números largos tapados. Es un interruptor que se prende para depurar y se apaga.

### 4 · En producción: lo mismo, con herramientas de la nube

Lo que hoy construyen a mano (Karpathy: primero el mecanismo, después el framework) es lo que hacen OpenTelemetry y Azure Application Insights: trazas con spans, métricas y tableros. Las líneas JSON que escribe su app ya se ven en Azure con `az containerapp logs show`.

## Laboratorio

| # | Nivel | Qué haces | Prueba / resultado esperado |
|---|---|---|---|
| P0 | — | `git switch s8-start` (o merge en su rama) · `pip install -r requirements.txt` | `pytest tests/lab8` → en rojo |
| P1 | Pre-calificación | Hoja R1–R8 del equipo | Su brecha en el chat |
| P2 | BASE 1 | `costo()` en `obs/costo.py` | `pytest tests/lab8 -k costo` |
| P3 | BASE 2 | `instrumentar()` en `obs/traza.py`: mide ms y lee `response.usage` de cada llamada | `pytest tests/lab8 -k traza` |
| P4 | BASE 3 | `linea_log()`: la línea por petición (tokens, costo, ms, versiones) | `pytest tests/lab8 -k base` → **5 passed** · `curl -i /chat` muestra `X-Cost-USD` |
| P5 | RETO 1 | `percentil()` y `resumen_metricas()` en `obs/metricas.py` | `GET /metrics` · `pytest -k metricas` |
| P6 | RETO 2 | `prompt_version()` y `redactar()` en `obs/prompts.py` | `pytest tests/lab8 -k reto` → **4 passed** |
| P7 | Medir | Corran sus 15 preguntas (`python -m eval.run`) con `uvicorn` arriba o contra su URL, y lean `/metrics` | Su costo p50 por pregunta en el chat |
| P8 | Deploy | `bash infra/deploy.sh` · `az containerapp logs show -n agente-<equipo> -g rg-lumen-<equipo> --tail 20` | Las líneas JSON en Azure · `/metrics` en la URL |
| P9 | Rúbrica | README «Nuestro asistente» con el costo **medido** | `pytest tests/lab8 -k rubrica` → 2 passed |
| P10 | EXTRA | Dockerfile de dos etapas sin root · `BUDGET_EMAIL=… bash infra/budget.sh` | `pytest tests/lab8 -k extra` |
| P11 | Freeze | 12:00 · `git tag v1.0 && git push origin v1.0` | El tag en GitHub |

## Paso a producción

- Las líneas de log ya son JSON: Log Analytics o App Insights las consultan sin cambiar el código.
- `/metrics` vive en memoria y se reinicia con la réplica: sirve para la demo; la historia está en los logs.
- Una alerta de costo (presupuesto) **avisa**, no corta. Lo que corta es apagar réplicas o poner tope a los tokens.

## Quiz

5 preguntas al final; una repasa la Sesión 4 (tool calling).

## Reto y tarea

- **Ensayo (12:00–12:35):** demo de 6' cronometrada; uno de los 6 minutos muestra `/metrics`.
- **Para las 14:00:** `/healthz` verde, `min-replicas=1`, video de 2' de respaldo.

## Sigue aprendiendo

- OpenTelemetry · [Observability primer](https://opentelemetry.io/docs/concepts/observability-primer/)
- Microsoft Learn · [Application Insights para Python (OpenTelemetry)](https://learn.microsoft.com/azure/azure-monitor/app/opentelemetry-enable?tabs=python)
- Hamel Husain · [Your AI product needs evals](https://hamel.dev/blog/posts/evals/) (las trazas alimentan los evals)

## Solución

Rama `s8-end`.
