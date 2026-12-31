#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

VERSION="${1:-1.0.2}"

echo "Construiesc backend $VERSION..."
docker build -t "popcorn-backend:$VERSION" ./services/backend

echo "Construiesc frontend $VERSION..."
docker build -t "popcorn-frontend:$VERSION" ./services/frontend

echo "Build finalizat cu succes."
