#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

case "${1:-on}" in
    on)
        VALUES="helm/popcorn/values-incident.yaml"
        echo "Activez scenariul de defect..."
        ;;
    off)
        VALUES="helm/popcorn/values-demo.yaml"
        echo "Dezactivez scenariul de defect..."
        ;;
    *)
        echo "Utilizare: $0 on|off"
        exit 1
        ;;
esac

helm upgrade popcorn ./helm/popcorn \
    -n popcorn \
    --reuse-values \
    -f "$VALUES" \
    --wait --timeout 5m

kubectl exec -n popcorn deployment/backend -- \
    printenv FAULT_MODE APP_VERSION
