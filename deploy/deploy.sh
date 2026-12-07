#!/bin/sh
set -eu

IMAGE="$1"
REGION="${AWS_REGION:-eu-north-1}"
REGISTRY="${IMAGE%%/*}"

export HOME="${HOME:-/root}"

cd "$(dirname "$0")"

sh fetch-env.sh .env
echo "IMAGE=$IMAGE" >> .env

aws ecr get-login-password --region "$REGION" \
| docker login --username AWS --password-stdin "$REGISTRY"

docker compose -f docker-compose.prod.yml pull web worker
docker compose -f docker-compose.prod.yml up -d --no-build --wait --wait-timeout 180
docker image prune -af
