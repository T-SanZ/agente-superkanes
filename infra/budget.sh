#!/usr/bin/env bash
# S8 · presupuesto mensual con alertas al 50 %, 80 % y 100 % sobre el resource group del equipo.
#   BUDGET_USD=10 BUDGET_EMAIL=tu@correo bash infra/budget.sh
# Un presupuesto AVISA; no corta el gasto. Guía: docs/lab8.md
set -euo pipefail
[ -f .env ] && { set -a; . ./.env; set +a; }

TEAM="${TEAM_NAME:-equipo}"; TEAM="${TEAM//_/-}"; TEAM="$(echo "$TEAM" | tr '[:upper:]' '[:lower:]')"
RG="${RG:-rg-lumen-$TEAM}"
AMOUNT="${BUDGET_USD:-10}"
EMAIL="${BUDGET_EMAIL:?Pon BUDGET_EMAIL=tu@correo en el .env}"
SUB="$(az account show --query id -o tsv)"
START="$(date -u +%Y-%m-01)T00:00:00Z"
END="$(( $(date -u +%Y) + 1 ))-$(date -u +%m)-01T00:00:00Z"

alert() {
  printf '"al%s":{"enabled":true,"operator":"GreaterThanOrEqualTo","threshold":%s,"thresholdType":"Actual","contactEmails":["%s"]}' "$1" "$1" "$EMAIL"
}
BODY="{\"properties\":{\"category\":\"Cost\",\"amount\":$AMOUNT,\"timeGrain\":\"Monthly\",\"timePeriod\":{\"startDate\":\"$START\",\"endDate\":\"$END\"},\"notifications\":{$(alert 50),$(alert 80),$(alert 100)}}}"
az rest --method put \
  --url "https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.Consumption/budgets/bootcamp-$TEAM?api-version=2023-05-01" \
  --body "$BODY" -o none
echo "Presupuesto bootcamp-$TEAM: US\$$AMOUNT al mes sobre $RG · alertas 50/80/100 % a $EMAIL"
