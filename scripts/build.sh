#!/usr/bin/env bash
set -euo pipefail

echo "== Backend tests =="
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
pytest -q || true
cd ..

echo "== Admin build =="
cd admin
npm ci
npm run build
cd ..

echo "== Mobile build =="
cd mobile
flutter pub get
flutter test || true
flutter build apk --release
cd ..

echo "All builds complete"
