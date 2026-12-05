# Guía · Crear el deployment de embeddings (10 minutos)

**Para qué:** el RAG convierte cada pedazo de tus documentos en un vector de 1.536 números. Ese trabajo lo hace un modelo de embeddings, que necesita su propio deployment, igual que el chat.

**Qué vas a tener al final:** en el **mismo recurso** donde ya tienes `chat`, un segundo deployment llamado **`embeddings`** con el modelo **text-embedding-3-small**, y `check_setup.py` todo en verde.

> **No crees un recurso ni un proyecto nuevo.** Con Azure for Students, crear recursos nuevos suele fallar por la política de regiones (`RequestDisallowedByAzure`). Usa el recurso que ya responde con `chat`.

---

## Paso 1 · Abre tu recurso (2')

1. Entra a **portal.azure.com** con la cuenta donde creaste el recurso del viernes.
2. En el buscador azul de arriba escribe el nombre de tu recurso o **Azure OpenAI** y ábrelo.
   - ¿No recuerdas cuál es? Es el del host de tu `.env`: en `AZURE_OPENAI_ENDPOINT=https://ESTE-NOMBRE.openai.azure.com/…`.
3. En la página del recurso, clic en **Go to Foundry portal** (o **Explore Foundry portal**).

> Si arriba a la derecha ves el interruptor **«New Foundry»** encendido, **apágalo**. La vista nueva te lleva a crear un proyecto, y ese no es el camino.

## Paso 2 · Crea el deployment (4')

4. En el menú izquierdo del portal: **Deployments** (Implementaciones) → **+ Deploy model** → **Deploy base model**.
5. En el buscador escribe **`text-embedding-3-small`**, selecciónalo y da clic en **Confirm**.
6. Llena el formulario exactamente así:

   | Campo | Valor |
   |---|---|
   | **Deployment name** | **`embeddings`** (en minúscula, sin espacios) |
   | **Deployment type** | **Global Standard** |
   | **Tokens per minute** | **50K** o más. Si la barra no deja, el máximo que permita |

7. Clic en **Deploy**. En 10 a 60 segundos el estado debe decir **Succeeded**.

## Paso 3 · Conecta tu repo (2')

8. Abre tu `.env` y revisa **solo** esta línea. La llave y el endpoint son los mismos del chat, porque es el mismo recurso:
   ```
   EMBEDDINGS_DEPLOYMENT=embeddings
   ```
9. Verifica:
   ```bash
   python check_setup.py
   ```
   Debe aparecer:
   ```
   [OK]    Modelo de embeddings 'embeddings' responde (dimensión 1536)
   ```
10. Toma un pantallazo de `TODO EN VERDE` y escribe **`✅ emb`** en el chat de la sesión.

---

## Si algo falla

| Lo que ves | Qué significa | Qué hacer |
|---|---|---|
| `404 no existe el deployment 'embeddings'` | El nombre del deployment no coincide | En Foundry → Deployments, copia el **nombre** exacto (no el del modelo) a `EMBEDDINGS_DEPLOYMENT` |
| `401 llave inválida` | La llave es de otro recurso | Usa la **KEY 1** del mismo recurso del endpoint |
| `429` o la barra de TPM queda en **0** | Sin cuota para ese modelo en esa región | Baja el TPM a lo que permita (10K alcanza para hoy). Si sigue en 0, avisa en el chat: `❌ emb 429` |
| No aparece `text-embedding-3-small` en el buscador | Ese modelo no está en la región de tu recurso | Usa **`text-embedding-3-large`**, con el mismo nombre de deployment `embeddings`. Funciona igual y cuesta más (sigue siendo centavos) |
| `RequestDisallowedByAzure` | Estás creando un recurso o proyecto nuevo | **Cancel.** Vuelve al Paso 1 y entra a tu recurso existente |
| `400 … deployment del tipo correcto` | Pusiste en `EMBEDDINGS_DEPLOYMENT` el deployment de chat | Debe ser el de embeddings: `embeddings` |

> **Si cambias de modelo de embeddings, vuelve a indexar.** Los vectores de modelos distintos no se pueden comparar: corre otra vez `python -m rag.ingest`.

---

## Opcional · Lo mismo por terminal (Azure CLI)

Si tienes `az` instalado, el Paso 2 es un solo comando. Cambia `MI-RECURSO` y `MI-GRUPO` por los tuyos:

```bash
az login --use-device-code
az cognitiveservices account list --query "[].{nombre:name, grupo:resourceGroup, region:location}" -o table

az cognitiveservices account deployment create \
  --name MI-RECURSO --resource-group MI-GRUPO \
  --deployment-name embeddings \
  --model-name text-embedding-3-small --model-version 1 --model-format OpenAI \
  --sku-name GlobalStandard --sku-capacity 50

az cognitiveservices account deployment show \
  --name MI-RECURSO --resource-group MI-GRUPO --deployment-name embeddings \
  --query properties.provisioningState -o tsv      # → Succeeded
```

`--sku-capacity 50` = 50.000 tokens por minuto. Si responde que no hay cuota, baja a `10`.

---

## Cuánto cuesta

text-embedding-3-small cuesta **US$0,02 por millón de tokens** (Global Standard, consultado el 13-nov-2026). Indexar 15 documentos de 10 páginas son unos 75.000 tokens: **menos de un centavo**. `python -m rag.ingest` imprime los tokens y el costo de cada indexación.

Fuentes: Microsoft Learn, «Azure OpenAI embeddings» y «Models sold directly by Azure · region availability»; azurespeed.com, precio de text-embedding-3-small por región. Consultados el 13-nov-2026.
