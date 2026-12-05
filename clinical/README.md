# Asistente clínico bibliográfico de Superkanes

Recupera casos publicados de perros/gatos del corpus `veterinary-dataset`. El veterinario aporta signos, antecedentes y evolución. Devuelve hasta tres posibilidades con extractos verificables, diferencias, información faltante y advertencia fija, o se abstiene. No consulta historias privadas ni escribe registros.

## Arranque local
Desde `agente/`, con Python 3.11 o superior:
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
# Solo en instalaciones nuevas (no sobrescribir un .env existente):
cp -n .env.example .env
# Completar endpoint, clave y deployments de Azure en .env.
.venv/bin/python -m clinical.ingest
.venv/bin/python -m clinical.run
```
Abrir http://127.0.0.1:8001. El modo local admite únicamente conexiones loopback; el runner desactiva confianza en X-Forwarded-For. No exponer este modo mediante proxy/túnel. La API clínica es independiente de la demo `app.main`.

La ingesta verifica originales y texto con SHA-256, licencias CC BY/CC0 y especie. Genera fragmentos por sección de 1200 caracteres con solapamiento 200, embeddings y un índice Chroma independiente. Activa un manifest mediante puntero atómico, conserva versiones anteriores y reanuda lotes incompletos. Los tokens reportados tras reanudación solo incluyen esa ejecución. No aprobará ni modificará la revisión manual de artículos.

`GET /readyz` comprueba configuración/índice, no disponibilidad remota del proveedor. `GET /healthz` solo comprueba proceso. Tras reindexar, reiniciar el proceso para cargar la versión nueva.

## Consulta y privacidad
No introducir nombres de personas, teléfonos, correos o identificadores. El caso se envía al proveedor Azure configurado para embeddings y generación; la política de retención del proveedor debe revisarse en el recurso antes de uso asistencial. Esta aplicación no lo persiste ni lo registra, y no conecta LangSmith al flujo clínico. Las métricas contienen únicamente duración, tokens, costo estimado y estado, con ventana de 1000 consultas en memoria.

La respuesta distingue caso actual, literatura y posibilidad. La similitud es una señal de recuperación, nunca probabilidad diagnóstica. Los 50 artículos originales están pendientes de revisión humana y no representan un catálogo completo ni frecuencias de enfermedades. Una cita literal válida no demuestra por sí sola una inferencia clínicamente correcta. Revisión veterinaria antes de utilizar resultados en atención.

Los parámetros 1200/200, top-k 6 y similitud mínima 0.35 son una configuración inicial, no una optimización clínica validada. Se combinan rankings semántico y léxico con RRF; se limita a dos fragmentos por artículo y se filtra por especie. Cambiar deployment/modelo de embeddings requiere reindexar. No cambiar un modelo bajo el mismo nombre sin regenerar el índice en un directorio nuevo.

## Acceso con Superkanes
Configurar `CLINICAL_AUTH_MODE=superkanes` y `SUPERKANES_API_URL=https://backend.example/api/v1`.
La página permite iniciar sesión; conserva el access token solo en memoria y lo descarta al salir. No conserva refresh token: al expirar debe iniciar sesión de nuevo. Cada consulta vuelve a verificar sesión, organización y perfil profesional mediante la API existente. Esto no comprueba una licencia profesional externa. No se consultan pacientes ni historias.

El proxy de login reutiliza login nativo de Superkanes; no crea usuarios ni un sistema de contraseñas independiente. Usar TLS al publicar el agente. Los administradores deben tener los permisos clínicos existentes y un perfil profesional, igual que el resto.

## Empaquetado y despliegue
```sh
docker compose --env-file .env -f compose.superkanes.yaml build
docker compose --env-file .env -f compose.superkanes.yaml up -d
```
El modo de contenedor exige sesión Superkanes y URL backend HTTPS accesible. La imagen incluye únicamente código y el índice público, no originales, historias, archivos privados ni .env. Usuario sin root, capacidades eliminadas en Compose.

`infra/deploy-superkanes.sh` requiere RG, APP, ACR, CONTAINERAPPS_ENVIRONMENT, TAG y variables del modelo/backend exportadas. No crea recursos compartidos; admite clave como secretref o referencia Key Vault con identidad ya autorizada. El primer despliegue requiere ACR_PULL_IDENTITY_ID con AcrPull. Configurar retención de logs del entorno y presupuesto con `infra/budget.sh` si se usa Azure. Logs clínicos carecen de contenido/identidad; no habilitar captura automática de cuerpos.

Rollback: conservar TAG e imagen anteriores; activar la revisión anterior de Container Apps o reconstruir con versión de índice anterior. No borrar índices/originales como rollback. No se ejecutan migraciones.

## Verificación
```sh
.venv/bin/python -m pytest -o addopts= tests/clinical
.venv/bin/python -m pytest -o addopts= tests
.venv/bin/python -m clinical.evaluate --live --output clinical/evaluation.json
```
La evaluación live usa únicamente casos sintéticos, consume llamadas al modelo y registra métricas técnicas/validez estructural, no garantiza diagnóstico correcto. `pytest` sin ruta conserva la selección histórica del curso (solo platform); usar los comandos explícitos anteriores.


## Chat con LangChain

El chat usa LangChain Core para mensajes y herramientas de solo lectura: `buscar_casos_similares`, `consultar_documento` y `buscar_bibliografia_pubmed`. El modelo elige hasta tres llamadas; las fuentes se validan y la telemetría permanece local. PubMed recibe especie y términos clínicos permitidos, nunca el borrador completo. `.env.example` incluye la configuración clínica y las variables opcionales de despliegue; no contiene credenciales. Compose fija el modo `superkanes` y solo pasa las variables declaradas en `compose.superkanes.yaml`; habilitar la demo requiere configurar explícitamente `CLINICAL_PUBLIC_DEMO_ENABLED=true` en el entorno del servicio.
