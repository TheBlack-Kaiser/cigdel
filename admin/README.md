# Chocolate Delivery Admin

## Setup
```bash
cd admin
npm install
cp .env.example .env.local
npm run dev
```

Set `NEXT_PUBLIC_API_BASE_URL` in `.env.local` to the backend URL. Add the dashboard origin to backend `CORS_ORIGINS`.

This optional PC/browser dashboard uses OTP login and has only Orders and Inventory pages. Admins can personally complete ready orders by entering the customer's delivery OTP, maintain Single/Box stock variants, upload product images, and hide or remove inventory. A product with order history cannot be permanently removed. The same admin functions are available natively in the Flutter app after an administrator signs in.

The backend must be configured with a persistent database and Firebase Storage for durable product uploads on Render. The current OTP adapter prints codes to backend logs instead of sending SMS; configure a real SMS provider before public use.
