# Chocolate Delivery Setup

## What you need

- Python 3.11+
- Flutter SDK and Android Studio for Android builds
- Node.js/npm for the admin dashboard
- A persistent PostgreSQL database for Render
- Razorpay credentials for UPI checkout
- Firebase project/service account for durable image storage and optional realtime/push

## 1. Start the backend locally

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set `ADMIN_PHONE`, `JWT_SECRET_KEY`, and `OTP_HASH_SECRET`. Then run:

```bash
set -a
source .env
set +a
uvicorn app.main:app --reload
```

API docs: <http://localhost:8000/docs>. Development OTPs are printed to the backend console. This adapter does not send SMS.

## 2. Open the admin dashboard

In another terminal:

```bash
cd admin
npm install
cp .env.example .env.local
```

Set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` in `.env.local`, and set the same dashboard origin (`http://localhost:3000`) in backend `CORS_ORIGINS`. Then run:

```bash
npm run dev
```

Open <http://localhost:3000> and sign in using the configured admin phone. During development, check the backend console for the OTP.

On first startup, the backend seeds draft entries named **Toblerone** and **Dairy Milk Silk**. In the dashboard inventory, set each product's price and stock, then use its image input to upload a JPEG, PNG, or WebP photo (up to 5 MB). Only upload photos you have permission to use.

## 3. Run/build the Flutter app

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

`10.0.2.2` is the Android-emulator address for the host computer. For a physical phone, use the computer's LAN IP instead. To build an APK for your deployed backend:

```bash
flutter build apk --release --dart-define=API_BASE_URL=https://your-api.onrender.com
```

The generated APK is under `mobile/build/app/outputs/flutter-apk/`. A production app-store release also needs proper signing credentials.

## 4. Deploy the backend and admin

Deploy the backend from `render.yaml` and configure a persistent PostgreSQL database. Set these Render environment variables:

- `DATABASE_URL`, `JWT_SECRET_KEY`, `OTP_HASH_SECRET`, `ADMIN_PHONE`
- `CORS_ORIGINS` with the deployed admin URL
- Razorpay keys and webhook secret for UPI
- Firebase service-account JSON, project ID, Realtime Database URL, and Storage bucket

Firebase Storage is required for product-image uploads on Render; the local filesystem is used only for development. Configure the admin deployment with `NEXT_PUBLIC_API_BASE_URL=https://your-api.onrender.com`.

The OTP implementation is console-only until an SMS provider is integrated; do not expose this setup as a public service. Use Razorpay test credentials until checkout has been verified end to end.

See the root [README](./README.md) for all environment settings and validation commands.
