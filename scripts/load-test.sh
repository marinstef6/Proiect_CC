#!/usr/bin/env bash

URL="${1:-http://localhost:30080/api/info}"
SECONDS_TO_RUN="${2:-300}"
WORKERS="${3:-20}"

echo "Pornesc load test..."
echo "URL: $URL"
echo "Durata: $SECONDS_TO_RUN secunde"
echo "Workeri paraleli: $WORKERS"

END_TIME=$(( $(date +%s) + SECONDS_TO_RUN ))

worker() {
    while [ "$(date +%s)" -lt "$END_TIME" ]; do
        curl -s -o /dev/null \
            --max-time 2 "$URL"
    done
}

for ((i=1; i<=WORKERS; i++)); do
    worker &
done

wait

echo "Load test finalizat."
