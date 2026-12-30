#!/usr/bin/env bash

set -e

cd "$(dirname "$0")/.."

MODE="${1:-on}"

case "$MODE" in
    on)
        echo "Activez scenariul controlat de defect..."
        VALUES="helm/popcorn/values-incident.yaml"
        ;;
    off)
        echo "Dezactivez defectul..."
        VALUES="helm/popcorn/values-demo.yaml"
        ;;
    *)
        echo "Utilizare: $0 [on|off]"
        exit 1
        ;;
esac

helm upgrade popcorn ./helm/popcorn \
    --namespace popcorn \
    -f "$VALUES" \
    --set monitoring.enabled=true \
    --wait --timeout 5m

echo "Operatiune finalizata."
