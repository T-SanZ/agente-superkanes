# Plan del Bootcamp AI Agents & Cloud · Lumen Innovations

El bootcamp tiene 9 sesiones en 3 semanas, en modalidad virtual. Cada equipo de 3 personas construye un solo proyecto: un agente de IA que crece sesión a sesión y termina desplegado en Azure.

## Sesiones

- Sesión 1 (viernes 13 de noviembre): LLM y system prompt. El agente aprende a conversar y a recordar.
- Sesión 2 (sábado 14 de noviembre, 9:00 a 13:00): RAG de punta a punta. Embeddings, chunking y búsqueda vectorial; el agente responde citando la fuente.
- Sesión 3 (sábado 14 de noviembre, en la tarde): documentos propios del equipo y primer despliegue como API con FastAPI en Azure Container Apps.
- Sesión 4 (viernes 20 de noviembre): tool calling. El agente llama herramientas y APIs externas.
- Sesión 5 (sábado 21 de noviembre, mañana): memoria y orquestación con LangGraph.
- Sesión 6 (sábado 21 de noviembre, tarde): evaluación de calidad y seguridad, con red-team entre equipos.
- Sesión 7 (viernes 27 de noviembre): servicios gestionados de Azure: AI Search y Key Vault.
- Sesión 8 (sábado 28 de noviembre, mañana): producción mínima, trazas y alertas de costo.
- Sesión 9 (sábado 28 de noviembre, tarde): demos finales y evaluación con la rúbrica.

## Cómo se trabaja

Cada sesión tiene un laboratorio con tres niveles: BASE (todos), RETO y EXTRA. Cada nivel tiene una prueba automática: `pytest tests/labN -k base`.
Cada sesión empieza en una rama `sN-start` y su solución está en `sN-end`. Quien se atrase puede saltar a la rama de inicio de la sesión siguiente.
Cada sesión cierra con un quiz de 5 preguntas. El tema con menor acierto abre la sesión siguiente.
