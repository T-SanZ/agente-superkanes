#!/usr/bin/env bash
# Configuración explícita, sin crear suscripción, ACR ni entorno compartido.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${RG:?Define RG}"
: "${APP:?Define APP}"
: "${ACR:?Define ACR}"
: "${CONTAINERAPPS_ENVIRONMENT:?Define CONTAINERAPPS_ENVIRONMENT}"
: "${SUPERKANES_API_URL:?Define la URL HTTPS del backend con /api/v1}"
: "${AZURE_OPENAI_ENDPOINT:?Define AZURE_OPENAI_ENDPOINT}"
: "${TAG:?Define TAG inmutable para esta entrega}"
command -v az >/dev/null
command -v docker >/dev/null
test -f data/clinical-index/current.json
az account show --query id -o none
az containerapp env show -n "$CONTAINERAPPS_ENVIRONMENT" -g "$RG" -o none
registry="$(az acr show -n "$ACR" --query loginServer -o tsv)"
image="$registry/$APP:$TAG"
az acr login -n "$ACR" >/dev/null
docker build --platform linux/amd64 -f Dockerfile.superkanes -t "$image" .
docker push "$image"
identity_args=()
if [[ -n "${AOAI_KEY_VAULT_URL:-}" ]]; then
  : "${AZURE_IDENTITY_ID:?Define identidad con permiso de lectura del secreto}"
  secret="aoai-key=keyvaultref:$AOAI_KEY_VAULT_URL,identity:$AZURE_IDENTITY_ID"
  identity_args=(--user-assigned "$AZURE_IDENTITY_ID")
else
  : "${AZURE_OPENAI_API_KEY:?Define clave o referencia Key Vault}"
  secret="aoai-key=$AZURE_OPENAI_API_KEY"
fi
envs=(CLINICAL_AUTH_MODE=superkanes SUPERKANES_API_URL="$SUPERKANES_API_URL"
  AZURE_OPENAI_ENDPOINT="$AZURE_OPENAI_ENDPOINT" AZURE_OPENAI_API_KEY=secretref:aoai-key
  CHAT_DEPLOYMENT="${CHAT_DEPLOYMENT:-chat}" EMBEDDINGS_DEPLOYMENT="${EMBEDDINGS_DEPLOYMENT:-embeddings}"
  REASONING_EFFORT="${REASONING_EFFORT:-minimal}" CLINICAL_MIN_SIMILARITY="${CLINICAL_MIN_SIMILARITY:-0.35}"
  CLINICAL_TOP_K="${CLINICAL_TOP_K:-6}" LANGSMITH_TRACING=false LOG_PROMPTS=0)
if az containerapp show -n "$APP" -g "$RG" >/dev/null 2>&1; then
  if [[ -n "${AZURE_IDENTITY_ID:-}" ]]; then
    az containerapp identity assign -n "$APP" -g "$RG" --user-assigned "$AZURE_IDENTITY_ID" -o none
  fi
  az containerapp secret set -n "$APP" -g "$RG" --secrets "$secret" -o none
  az containerapp update -n "$APP" -g "$RG" --image "$image" --set-env-vars "${envs[@]}" --min-replicas 1 --max-replicas 1 -o none
else
  : "${ACR_PULL_IDENTITY_ID:?Define identidad con AcrPull sobre ACR para el primer despliegue}"
  az containerapp create -n "$APP" -g "$RG" --environment "$CONTAINERAPPS_ENVIRONMENT" --image "$image" \
    --registry-server "$registry" --registry-identity "$ACR_PULL_IDENTITY_ID" \
    --user-assigned "$ACR_PULL_IDENTITY_ID" ${AZURE_IDENTITY_ID:+"$AZURE_IDENTITY_ID"} \
    --secrets "$secret" --env-vars "${envs[@]}" \
    --ingress external --target-port 8001 --min-replicas 1 --max-replicas 1 -o none
fi
fqdn="$(az containerapp show -n "$APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)"
curl --fail --retry 6 --retry-delay 10 --retry-all-errors --max-time 20 "https://$fqdn/readyz"
printf '\nAsistente: https://%s\n' "$fqdn"

