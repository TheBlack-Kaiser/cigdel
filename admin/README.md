# Chocolate Delivery Admin

## Setup
```bash
cd admin
npm install
cp .env.example .env.local
npm run dev
```

Set `NEXT_PUBLIC_API_BASE_URL` in `.env.local` to the backend URL. Add the dashboard origin to backend `CORS_ORIGINS`.

The dashboard uses OTP login and supports inventory edits and product image uploads, order assignment/cancellation, worker management, and sales reports. The backend must be configured with a persistent database and Firebase Storage for durable product uploads on Render. The current OTP adapter prints codes to backend logs for development only.
