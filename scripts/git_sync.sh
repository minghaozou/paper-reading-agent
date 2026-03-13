#!/bin/bash

cd "$(dirname "$0")/.."

echo "Pulling latest repo..."
git pull

echo "Processing inbox..."
python scripts/process_inbox.py

echo "Running daily discovery..."
python scripts/run_daily.py

echo "Committing results..."

git add .

git commit -m "auto: paper agent update"

git push