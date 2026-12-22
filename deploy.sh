#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"

gcloud run deploy batik-classifier --source . --region us-central1 \
  --allow-unauthenticated --port 8080 --cpu 1 --memory 1Gi \
  --concurrency 2 --min-instances 0 --max-instances 3 --cpu-throttling
