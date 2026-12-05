#!/usr/bin/env bash
# Sesión 4 · Deploy del equipo en Azure Container Apps — dos caminos, un solo comando.
#
#   bash infra/deploy.sh                      # Codespaces, tu PC con Docker, o tu PC sin Docker (cuenta personal)
#   LOCATION=canadacentral bash infra/deploy.sh   # si tu suscripción no permite spaincentral
#   BUILD=cloud bash infra/deploy.sh          # forzar el build en la nube aunque tengas Docker
#
# Dónde se construye la imagen (BUILD=auto por defecto):
#   local  hay Docker → docker build + push AQUÍ. Es el camino de Azure for Students, donde el build
#          en la nube está bloqueado (ACR Tasks → TasksOperationsNotAllowed; medido el 14-nov).
#   cloud  no hay Docker → az acr build: Azure construye la imagen. Sirve con una cuenta personal de
#          Azure (pago por uso). El código sube SIN .env (lo excluye .dockerignore).
#
#   código ─build (local o en ACR)─► imagen en ACR ─► Container Apps ─► https://<app>.azurecontainerapps.io
#
# La segunda vez (redeploy) solo reconstruye, sube y actualiza la app: 2–4 min.
# Costo: ACR Basic ~US$0,167/día mientras exista · Container Apps escala a 0 (cuota gratis mensual).
# Al terminar el bootcamp: az group delete -n "$RG" --yes
set -euo pipefail

cd "$(dirname "$0")/.."
[ -f .env ] || { echo "[ERROR] No hay .env en $(pwd). Copia .env.example y llénalo (en Codespaces: arrastra tu .env al explorador)."; exit 1; }
set -a; . ./.env; set +a

TEAM="${TEAM_NAME:-equipo}"; TEAM="${TEAM//_/-}"; TEAM="$(echo "$TEAM" | tr '[:upper:]' '[:lower:]')"
APP="${APP:-agente-$TEAM}"
RG="${RG:-rg-lumen-$TEAM}"
ENV_NAME="${ENV_NAME:-env-lumen}"
LOCATION="${LOCATION:-spaincentral}"
TAG="${TAG:-$(git rev-parse --short HEAD 2>/dev/null || date +%s)}"
BUILD="${BUILD:-auto}"

step() { printf '\n▶ %s\n' "$*"; }

step "1/7 Herramientas y sesión de Azure"
command -v az >/dev/null || { echo "[ERROR] Falta Azure CLI. En Codespaces ya viene; en tu equipo: https://aka.ms/installazurecli"; exit 1; }
if [ "$BUILD" = "auto" ]; then
  if command -v docker >/dev/null && docker info >/dev/null 2>&1; then BUILD=local; else BUILD=cloud; fi
fi
if [ "$BUILD" = "local" ]; then
  command -v docker >/dev/null && docker info >/dev/null 2>&1 \
    || { echo "[ERROR] Docker no está corriendo. Abre Docker Desktop, o usa GitHub Codespaces."; exit 1; }
  echo "  build: local con Docker"
else
  echo "  build: en la nube (az acr build) · sin Docker. Si tu cuenta es Azure for Students, esto no funciona: usa Codespaces"
fi
az account show --query "{suscripcion:name, usuario:user.name}" -o table \
  || { echo "[ERROR] No has iniciado sesión. Corre: az login --use-device-code"; exit 1; }
az extension add --name containerapp --upgrade --only-show-errors >/dev/null
for ns in Microsoft.App Microsoft.ContainerRegistry; do
  state=$(az provider show -n "$ns" --query registrationState -o tsv 2>/dev/null || echo NotRegistered)
  if [ "$state" != "Registered" ]; then echo "  registrando $ns (1–3 min, solo la primera vez)…"; az provider register -n "$ns" --wait; fi
done

step "2/7 Índice del RAG (viaja dentro de la imagen) · VECTOR_STORE=${VECTOR_STORE:-json}"
case "${VECTOR_STORE:-json}" in
  json)   [ -f data/index.json ] || { echo "[ERROR] No existe data/index.json. Corre primero: python -m rag.ingest"; exit 1; }
          echo "  data/index.json · $(du -h data/index.json | cut -f1)" ;;
  chroma) [ -d data/chroma ] || { echo "[ERROR] No existe data/chroma/. Corre primero: python -m rag.ingest --store chroma"; exit 1; }
          echo "  data/chroma/ · $(du -sh data/chroma | cut -f1)" ;;
  aisearch) [ -n "${AI_SEARCH_ENDPOINT:-}" ] || { echo "[ERROR] Falta AI_SEARCH_ENDPOINT en el .env"; exit 1; }
          echo "  Azure AI Search · índice ${AI_SEARCH_INDEX:-lumen} (no viaja en la imagen)" ;;
  *) echo "[ERROR] VECTOR_STORE debe ser json, chroma o aisearch"; exit 1 ;;
esac

step "3/7 Grupo de recursos $RG ($LOCATION)"
if az group show -n "$RG" >/dev/null 2>&1; then
  LOCATION="$(az group show -n "$RG" --query location -o tsv)"
else
  az group create -n "$RG" -l "$LOCATION" -o none \
    || { echo "[ERROR] Tu suscripción no permite $LOCATION (RequestDisallowedByAzure). Prueba: LOCATION=canadacentral bash infra/deploy.sh"; exit 1; }
fi

step "4/7 Registro de imágenes (ACR)"
ACR="$(az acr list -g "$RG" --query '[0].name' -o tsv 2>/dev/null || true)"
if [ -z "$ACR" ]; then
  ACR="acr$(echo "$TEAM$RANDOM" | tr -cd 'a-z0-9' | cut -c1-20)"
  az acr create -n "$ACR" -g "$RG" -l "$LOCATION" --sku Basic --admin-enabled true -o none
fi
LOGIN_SERVER="$(az acr show -n "$ACR" --query loginServer -o tsv)"
ACR_USER="$(az acr credential show -n "$ACR" --query username -o tsv)"
ACR_PASS="$(az acr credential show -n "$ACR" --query 'passwords[0].value' -o tsv)"
IMAGE="$LOGIN_SERVER/$APP:$TAG"
echo "  $LOGIN_SERVER"

step "5/7 Construir y subir la imagen (3–6 min la primera vez)"
if [ "$BUILD" = "local" ]; then
  echo "$ACR_PASS" | docker login "$LOGIN_SERVER" -u "$ACR_USER" --password-stdin >/dev/null
  docker build --platform linux/amd64 -t "$IMAGE" .
  docker push "$IMAGE"
else
  if ! az acr build -r "$ACR" -t "$APP:$TAG" --platform linux/amd64 . 2>&1 | tee /tmp/acr-build.log; then
    if grep -q "TasksOperationsNotAllowed" /tmp/acr-build.log 2>/dev/null; then
      echo "[ERROR] Tu suscripción no permite construir en la nube (Azure for Students)."
      echo "        Usa GitHub Codespaces (Code → Codespaces → Create) o instala Docker Desktop y repite."
    fi
    exit 1
  fi
fi

step "6/7 Container App $APP"
if ! az containerapp env show -n "$ENV_NAME" -g "$RG" >/dev/null 2>&1; then
  az containerapp env create -n "$ENV_NAME" -g "$RG" -l "$LOCATION" --logs-destination none -o none
fi
ENV_VARS=(AZURE_OPENAI_ENDPOINT="$AZURE_OPENAI_ENDPOINT" CHAT_DEPLOYMENT="${CHAT_DEPLOYMENT:-chat}"
          EMBEDDINGS_DEPLOYMENT="${EMBEDDINGS_DEPLOYMENT:-embeddings}" TEAM_NAME="$TEAM"
          REASONING_EFFORT="${REASONING_EFFORT:-}" VECTOR_STORE="${VECTOR_STORE:-json}"
          AZURE_OPENAI_API_KEY=secretref:aoai-key)
if az containerapp show -n "$APP" -g "$RG" >/dev/null 2>&1; then
  az containerapp secret set -n "$APP" -g "$RG" --secrets aoai-key="$AZURE_OPENAI_API_KEY" -o none
  az containerapp update -n "$APP" -g "$RG" --image "$IMAGE" --set-env-vars "${ENV_VARS[@]}" -o none
else
  az containerapp create -n "$APP" -g "$RG" --environment "$ENV_NAME" --image "$IMAGE" \
    --registry-server "$LOGIN_SERVER" --registry-username "$ACR_USER" --registry-password "$ACR_PASS" \
    --ingress external --target-port 8000 --min-replicas 0 --max-replicas 1 \
    --secrets aoai-key="$AZURE_OPENAI_API_KEY" --env-vars "${ENV_VARS[@]}" -o none
fi

step "7/7 Probando"
FQDN=$(az containerapp show -n "$APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)
for i in 1 2 3 4 5 6 7 8 9; do
  code=$(curl -s -o /dev/null -w '%{http_code}' "https://$FQDN/healthz" || true)
  [ "$code" = "200" ] && break; echo "  /healthz → $code (arrancando, reintento en 10 s)"; sleep 10
done
curl -s "https://$FQDN/healthz?deep=true"; echo
echo
echo "URL:   https://$FQDN"
echo "Docs:  https://$FQDN/docs"
echo "Logs:  az containerapp logs show -n $APP -g $RG --tail 50 --follow"
echo "Pega en el chat:  Equipo N: https://$FQDN"
