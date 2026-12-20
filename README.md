# Chocolate Delivery

Cross-platform chocolate ordering and delivery for customers and an administrator.

## Components

- **Mobile:** Flutter Android/iOS customer app with a role-gated native admin area in [`mobile/`](./mobile/)
- **Backend:** FastAPI with SQLite locally and PostgreSQL on Render in [`backend/`](./backend/)
- **Optional desktop admin:** Next.js dashboard in [`admin/`](./admin/)

The first backend startup deactivates any existing catalog items and creates **Single** and **Box** draft variants for **Toblerone** and **Dairy Milk Silk**. Existing order history is preserved. New variants start with zero price and stock, so they are not orderable until an administrator configures them. Customers choose a brand, select an available size, and add it to their cart. Admins can upload JPEG, PNG, or WebP product photos (up to 5 MB) from inventory. Product image files are stored locally during development; Render requires Firebase Storage configuration for durable image uploads.

## Run locally

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set ADMIN_PHONE plus local secrets.
set -a
source .env
set +a
uvicorn app.main:app --reload
```

The API is at <http://localhost:8000>; interactive docs are at <http://localhost:8000/docs>. Firebase Phone Auth sends login codes directly to users. Delivery-confirmation OTPs still use the development console sender unless a production SMS provider is configured.

### Optional desktop dashboard

```bash
cd admin
npm install
cp .env.example .env.local
npm run dev
```

Open <http://localhost:3000>. Set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` in `admin/.env.local`; set the matching origin in backend `CORS_ORIGINS`. The same Orders and Inventory functions are available in the Flutter app after the configured admin phone signs in.

### Flutter app

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

`10.0.2.2` is for the Android emulator. For a physical phone, use the computer's LAN IP and ensure both devices can reach it. Firebase Phone Auth must be enabled in Firebase Console, with the Android package `com.chocodelivery.app` and SHA-1/SHA-256 signing fingerprints registered. Build with the Firebase app settings from Firebase Console as `FIREBASE_API_KEY`, `FIREBASE_APP_ID`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_PROJECT_ID`, `FIREBASE_DATABASE_URL`, and `FIREBASE_STORAGE_BUCKET` dart-defines, along with `API_BASE_URL`.

## Render configuration

Use a persistent PostgreSQL database and configure the backend service with:

- `DATABASE_URL` — PostgreSQL connection URL
- `JWT_SECRET_KEY` and `OTP_HASH_SECRET` — long, unique secrets
- `ADMIN_PHONE` — phone number used to provision the administrator account
- `CORS_ORIGINS` — comma-separated admin dashboard origins
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` — Razorpay credentials; use test credentials until launch
- `FIREBASE_SERVICE_ACCOUNT_JSON`, `FIREBASE_PROJECT_ID`, `FIREBASE_DATABASE_URL`, `FIREBASE_STORAGE_BUCKET` — needed to verify Firebase login tokens and for realtime updates, push notifications, and persistent uploads

Firebase Phone Auth handles login OTP delivery. The current backend OTP adapter remains console-only for delivery-confirmation codes; configure a production SMS provider before public use of that flow. The admin personally completes deliveries by verifying the customer's delivery OTP. Worker accounts and workflows are disabled; legacy worker records are deactivated at startup. Products referenced by past orders cannot be permanently removed and should be hidden instead. Never commit secrets, Firebase service-account JSON, or uploaded customer data.

The native admin area is included in the mobile app and opens only for an admin role. The optional desktop dashboard must be deployed separately with `NEXT_PUBLIC_API_BASE_URL` set to the Render API URL; configure its origin in backend `CORS_ORIGINS`. Full setup and build notes are in [`SETUP_GUIDE.md`](./SETUP_GUIDE.md).

## Validation

```bash
cd backend && python3 -m unittest discover -s tests -v
cd ../mobile && flutter analyze lib
cd ../admin && npm run build
```
