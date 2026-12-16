# Chocolate Delivery

Cross-platform chocolate ordering and delivery for customers, delivery workers, and administrators.

## Components

- **Mobile:** Flutter Android/iOS app in [`mobile/`](./mobile/)
- **Backend:** FastAPI with SQLite locally and PostgreSQL on Render in [`backend/`](./backend/)
- **Admin:** Next.js dashboard in [`admin/`](./admin/)

The first backend startup deactivates any existing catalog items and creates draft entries for **Toblerone** and **Dairy Milk Silk**. Existing order history is preserved. The new products' price and stock start at zero, so they are not orderable until an administrator configures them. Admins can upload JPEG, PNG, or WebP product photos (up to 5 MB) from the inventory screen. Product image files are stored locally during development; Render requires Firebase Storage configuration for durable image uploads.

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

The API is at <http://localhost:8000>; interactive docs are at <http://localhost:8000/docs>. Development OTPs are printed to the backend console. This is not an SMS provider and should not be used for a public launch.

### Admin dashboard

```bash
cd admin
npm install
cp .env.example .env.local
npm run dev
```

Open <http://localhost:3000>. Set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` in `admin/.env.local`; set the matching origin in backend `CORS_ORIGINS`.

### Flutter app

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

`10.0.2.2` is for the Android emulator. For a physical phone, use the computer's LAN IP and ensure both devices can reach it. For production APKs, pass the deployed HTTPS API URL using `--dart-define=API_BASE_URL=...`.

## Render configuration

Use a persistent PostgreSQL database and configure the backend service with:

- `DATABASE_URL` — PostgreSQL connection URL
- `JWT_SECRET_KEY` and `OTP_HASH_SECRET` — long, unique secrets
- `ADMIN_PHONE` — phone number used to provision the administrator account
- `CORS_ORIGINS` — comma-separated admin dashboard origins
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` — Razorpay credentials; use test credentials until launch
- `FIREBASE_SERVICE_ACCOUNT_JSON`, `FIREBASE_PROJECT_ID`, `FIREBASE_DATABASE_URL`, `FIREBASE_STORAGE_BUCKET` — needed for realtime updates, push notifications, and persistent uploads
- `WORKER_EARNING_CENTS` — configured worker earning per completed delivery

The current OTP adapter is console-only; configure a real SMS provider before public use. Admin and delivery OTPs appear in backend logs while this development adapter is enabled. Never commit secrets, Firebase service-account JSON, or uploaded customer data.

Deploy the dashboard separately with `NEXT_PUBLIC_API_BASE_URL` set to the Render API URL. Configure that dashboard origin in backend `CORS_ORIGINS`. Full setup and build notes are in [`SETUP_GUIDE.md`](./SETUP_GUIDE.md).

## Validation

```bash
cd backend && python3 -m unittest discover -s tests -v
cd ../mobile && flutter analyze lib
cd ../admin && npm run build
```
