#!/usr/bin/env bash
set -euo pipefail
# Deploy backend to Render (push triggers auto-deploy) and build mobile artifacts
git push origin main
echo "Backend deploy triggered via Render"
cd mobile && flutter build apk --release
echo "APK built at mobile/build/app/outputs/flutter-apk/app-release.apk"
