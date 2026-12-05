# Preguntas frecuentes técnicas

## ¿Qué va en CHAT_DEPLOYMENT: el modelo o el deployment?
Va el nombre del deployment (por ejemplo `chat`), no el nombre del modelo (`gpt-5-mini`). Si pones el nombre del modelo, la API responde 404 DeploymentNotFound.

## ¿Qué significa cada error?
- 401: la llave es inválida. Copia la KEY 1 del mismo recurso del endpoint.
- 404: el deployment no existe o el endpoint está mal escrito.
- 429: sin cuota o límite de tokens por minuto alcanzado. Sube el TPM del deployment o espera 60 segundos.

## ¿Por qué el modelo no acepta temperature?
gpt-5-mini es un modelo de razonamiento: no acepta `temperature` y responde con error 400. En su lugar se usa `reasoning_effort=minimal`. El agente del repo omite el parámetro solo si el modelo lo rechaza.

## ¿Qué cliente de Python se usa?
El repo usa `OpenAI()` con la API v1 de Azure: el endpoint termina en `/openai/v1/` y no lleva `api-version`. Los tutoriales viejos usan `AzureOpenAI()` con `api_version`; ese código no aplica a este repo.

## ¿Para qué sirve el deployment de embeddings?
Convierte texto en vectores de 1.536 números (text-embedding-3-small). Con ellos el RAG encuentra los pedazos de documento más parecidos a la pregunta. El deployment se llama `embeddings` y va en `EMBEDDINGS_DEPLOYMENT`.

## ¿Cuánto cuestan los embeddings?
text-embedding-3-small cuesta US$0,02 por millón de tokens en Global Standard. Indexar 15 documentos cortos cuesta menos de un centavo de dólar.

## ¿Cómo verifico que todo funciona?
Corre `python check_setup.py`. Debe terminar en TODO EN VERDE, incluida la línea del modelo de embeddings.
