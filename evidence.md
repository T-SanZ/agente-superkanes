# Evidencia: Drive del bootcamp frente a agente/
Fecha de revisión: 2026-12-03 (America/Bogota).

## Alcance y método
Solicitud: revisar tecnologías y decisiones del Drive contra la implementación en agente/, según aclaración del usuario. Inspección estática del código, configuración, guías, pruebas y documentación; sin cambiar aplicación, cargar secretos, ejecutar despliegues ni llamadas al modelo.
Se recorrieron todas las carpetas descubiertas (menos de 100 hijos cada una). Inventario: 26 archivos, 11 PDF, 1 DOCX, 2 chats de texto, 2 Forms, 9 videos y 1 JPEG.
Lectura textual disponible de los 11 PDF, DOCX y 2 chats. Forms: 403. Videos: fallos 413 o transporte cerrado; no se revisó su contenido audiovisual. JPEG: respuesta textual vacía; no inspeccionado visualmente. La extracción textual de diapositivas puede omitir gráficos. No se afirma revisión audiovisual completa.
No apareció un PDF específico S5: memoria se contrastó con glosario S4–S6 y guías locales.

## Hechos
- Ya hay código para Azure OpenAI, FastAPI/Pydantic, embeddings, chunking, RAG, JSON/Chroma/AI Search, herramientas, LangGraph, MemorySaver/SqliteSaver, evaluación, canario, logs/costos y LangSmith opcional.
- El prompt de consola conserva placeholders. El grafo utiliza system_prompt() del loop, que elige bootcamp o viajes. No hay perfil veterinario.
- El registro de herramientas ofrece calendario/festivos/documentos o viajes; no integra servicios de Superkanes.
- El extractor veterinary-dataset es independiente por diseño. La ingesta predeterminada carga corpus-ejemplo y data/equipo, no el dataset veterinario. No existe adaptador de sus metadatos (PMCID/DOI/licencia/sección) al RAG.
- data/preguntas.json y eval/preguntas.json son ejemplos del curso. No se encontraron eval/reporte.md ni eval/comparacion.md. eval/redteam.md sigue vacío. El costo en README se presenta dentro de un ejemplo de referencia.
- rag/hybrid.py implementa RRF pero recuperar() y buscar_documentos llaman store.search directamente.
- Las defensas envolver/con_canario/filtrar_salida están conectadas a rag.answer (/chat); agent.graph y tools.documentos no aplican esas mismas capas en /agent.
- ventana() limita lo enviado al modelo, pero el reducer operator.add conserva todos los mensajes en el estado. Al superar el límite vuelve a resumir el prefijo creciente: el almacenamiento y la entrada de resumen no quedan acotados.
- /agent acepta thread_id del cliente sin comprobar propietario autenticado. No hay autenticación/autorización en los endpoints inspeccionados.
- make_checkpointer ofrece RAM o SQLite. No hay PostgresSaver, volumen persistente cloud ni Store de largo plazo.
- No se encontraron implementaciones de Managed Identity/Key Vault, App Insights/OpenTelemetry, s7_identity.sh o teardown.sh. infra/README los menciona.
- deploy.sh usa secretref para Azure OpenAI (ya implementado), pero no transmite AI_SEARCH_ENDPOINT/KEY/INDEX, MEMORY_DB, CHROMA_PATH, DOMINIO ni LANGSMITH_* a la app. El soporte local no equivale al deploy reproducible de estas variantes.
- deploy.sh crea entornos con --logs-destination none. /metrics mantiene 1000 registros en RAM. LangSmith existe pero es opcional.
- LangSmith habilitado captura preguntas, respuestas y chunks sin aplicar la redacción de logs locales. Falta una decisión de qué datos pueden salir a ese proveedor.
- budget.sh existe: no se debe contar alertas como código ausente; su activación real no se comprobó.
- Loader acepta PDF con texto/TXT/MD; no DOCX ni OCR. S2 restringe el ejercicio a esos formatos, aunque prework menciona Word.
- pytest.ini limita pytest sin argumentos a tests/platform, no todos los labs.

## Decisiones que faltan cerrar con evidencia
1. Rol veterinario, usuario destinatario, límites, abstención y revisión profesional.
2. Corpus aprobado y curado; integración explícita del extractor, trazabilidad y separación de bibliografía/pacientes.
3. Elección de JSON/Chroma/AI Search con resultados comparables, no solo adaptadores disponibles.
4. Tamaño/solapamiento/k y uso o no de híbrida medidos con preguntas veterinarias.
5. Calidad mínima aceptable: hit@k, citas, abstención, ataques y evaluación del dominio.
6. Identidad de usuarios y propiedad de conversaciones; retención, borrado y persistencia.
7. Destino/retención/redacción de trazas y autorización para transmitir contenido.
8. Herramientas necesarias y permisos; aprobación humana solo si se incorporan acciones con efectos.
9. Configuración de despliegue reproducible, logs persistentes, presupuesto, rollback y costo real.

## Interpretación de las fuentes
S1 anunciaba Key Vault/identidad y App Insights. S7 concreta Chroma como laboratorio general y AI Search como demo; S8 construye trazas manuales y menciona App Insights/OpenTelemetry como herramientas equivalentes. Por tanto, estas ausencias no prueban incumplir los entregables finales.
El glosario declara memoria de largo plazo y human-in-the-loop fuera del laboratorio; multiagente no se presenta como necesidad. No se recomiendan como dependencias obligatorias.

## Comandos y resultados
- pwd y git status --short en raíz: no es repositorio Git.
- git -C superkanes_backend status --short: ?? specs/013-extractor-bibliografia/ (preservado).
- git -C superkanes_frontend status --short: limpio.
- git -C agente status --short: no es repositorio Git independiente.
- cat de constitución, README y archivos citados; rg/rg --files para inventario, integraciones y artefactos: resultados anteriores.
- python3 con importlib.util.find_spec: openai disponible; pytest, fastapi, langgraph, chromadb y langsmith ausentes en el Python disponible. No se instaló otro entorno.
- python3 con ast.parse de todos los .py propios excluyendo .venv, __pycache__, .git: 82 archivos con sintaxis válida.
- No se ejecutó pytest ni evaluación con modelos; no se afirma que las pruebas pasen.
- No se consultó estado cloud ni se confirmó URL, alertas o despliegue efectivo.

## Inventario de Drive
- [Prework_Bootcamp_AI_Agents_Cloud.pdf](https://drive.google.com/file/d/14tJmVSFREI94BOuMXOYZJr7zdcytznbW/view?usp=drivesdk) — application/pdf
- [S8 · Observa tu agente · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/13KqFHsSF-OaHD5zLmFlhnTGOL0aHGMBy/view?usp=drivesdk) — application/pdf
- [S9 · Demuestra · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/11esh5WF3iu5k7TSiYyauaosVprn1tlg3/view?usp=drivesdk) — application/pdf
- [S7 · Tu RAG con una base vectorial de verdad · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/1RvoJ8AZE2L7K57cEsewwEnGkSskrMCPK/view?usp=drivesdk) — application/pdf
- [S6 · ¿Es bueno y es seguro · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/1OUfQiye8GbdsDk2jdOH__n3En4VxSxei/view?usp=drivesdk) — application/pdf
- [Quiz S5 · Tu agente recuerda · Bootcamp AI Agents & Cloud](https://docs.google.com/forms/d/13wncpGk5O6oFm9-uz2dy0N5hWauMfLbWCK8oaTw7Y3g/edit?usp=drivesdk) — application/vnd.google-apps.form
- [Quiz S4 · Tu agente usa herramientas · Bootcamp AI Agents & Cloud](https://docs.google.com/forms/d/1mAghqrtEwlgExJus3XZ598V8pkrqPlwvFDPCtzIZetM/edit?usp=drivesdk) — application/vnd.google-apps.form
- [S4 · Tu agente usa herramientas · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/1izEwbsefS8HaedGCXapt_yHrDi-bZVuw/view?usp=drivesdk) — application/pdf
- [Glosario_S4-S6.pdf](https://drive.google.com/file/d/1lWpY-gJZFd5nszTxRLg0FAt-Bi8QLMK4/view?usp=drivesdk) — application/pdf
- [Sesion1_Bootcamp_AI_Agents_Cloud.pdf](https://drive.google.com/file/d/1nRwQxhZw03BPSvBFZ0reuGGXPTYKXECN/view?usp=drivesdk) — application/pdf
- [02_lab1_guia_imprimible.docx](https://docs.google.com/document/d/1DhYG4dHNlUfQxMuW3Nfx921Cm2zDm9ur/edit?usp=drivesdk&ouid=100217851192784405174&rtpof=true&sd=true) — application/vnd.openxmlformats-officedocument.wordprocessingml.document
- [S3 · Tu RAG como API + primer deploy · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/1RV01OC023dvH2imYlBGmhaxRz0vke8e3/view?usp=drivesdk) — application/pdf
- [Refuerzo · Embeddings en la práctica · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/130nuUmnRIiHBCgqqa2SqDW3xGtu9SIEX/view?usp=drivesdk) — application/pdf
- [S2 · Tu agente lee documentos (RAG) · Bootcamp AI Agents & Cloud.pdf](https://drive.google.com/file/d/1gg0hCCOqYUVje7VCwYA7L4HIcJqtiImn/view?usp=drivesdk) — application/pdf
- [Bootcamp de Inteligencia Artificial | Sesión final – Sábado 28 de noviembre - 2026/11/28 14:04 GMT-05:00 - Recording](https://drive.google.com/file/d/1RA6VBK_3LWTguSWLUV1D4lvRbUR0TIVH/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión final – Sábado 28 de noviembre - 2026/11/28 08:59 GMT-05:00 - Chat](https://drive.google.com/file/d/1fqfcva9BaApkLvkSrs9jR2DOIy6CIGcr/view?usp=drivesdk) — text/plain
- [Bootcamp de Inteligencia Artificial | Sesión final – Sábado 28 de noviembre - 2026/11/28 08:59 GMT-05:00 - Recording](https://drive.google.com/file/d/13u-twOXubjECE1aBXgK6k0RH9_hIAxaq/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión 5 – Viernes 27 de noviembre - 2026/11/27 18:15 GMT-05:00 - Chat](https://drive.google.com/file/d/1QisFR3hpO3SrGP2SX-Fgicbba8_4b-HT/view?usp=drivesdk) — text/plain
- [Bootcamp de Inteligencia Artificial | Sesión 5 – Viernes 27 de noviembre - 2026/11/27 18:15 GMT-05:00 - Recording](https://drive.google.com/file/d/1QqLIVnZjE4KIta4bqqwTcautk2b6R_hr/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión 4 – Sábado 21 de noviembre - 2026/11/21 08:01 GMT-05:00 - Recording](https://drive.google.com/file/d/135TPVeqFo9zeGy2iMuJatr3MXcZBVqgZ/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión 3 – Viernes 20 de noviembre - 2026/11/20 18:16 GMT-05:00 - Recording](https://drive.google.com/file/d/1icO-FOstjE5Wa5Y19AUtJpykhXaB6Neq/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión 1 – Viernes 13 de noviembre - 2026/11/13 18:03 GMT-05:00 - Recording](https://drive.google.com/file/d/1OLny3R5fNFXjJq3Jw5dvo6yYvSzTF8wK/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión 1 – Viernes 13 de noviembre - 2026/11/13 18:03 GMT-05:00 - Recording 2](https://drive.google.com/file/d/1hwUhA7BunYcXjBO8bhjfb-Kf8woTGjZa/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión 2 – Sabado 14 de noviembre - 2026/11/14 14:00 GMT-05:00 - Recording](https://drive.google.com/file/d/1RSqQQieNNoQScYV0WlU-E533iV__AWrp/view?usp=drivesdk) — video/mp4
- [Bootcamp de Inteligencia Artificial | Sesión 2 – Sabado 14 de noviembre - 2026/11/14 08:08 GMT-05:00 - Recording](https://drive.google.com/file/d/1W92s0TknOoQQBxp0MJurUWS4_gd1uOoC/view?usp=drivesdk) — video/mp4
- [INSTALCION.jpeg](https://drive.google.com/file/d/1HYYBlswfXH0Xxm1beSuAfYyyXJx38U2q/view?usp=drivesdk) — image/jpeg

