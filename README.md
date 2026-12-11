# Cigerrate Delivery
# Cross-platform cigarette delivery app for hostels

## Stack
- **Mobile:** Flutter (iOS + Android) — see `mobile/`
- **Backend:** FastAPI (Python) — see `backend/`
- **Admin:** React dashboard — see `admin/` (scaffold)

## Backend setup (Python available)
```bash
cd "backend"
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

## Endpoints
- POST /api/users/send-otp — send OTP to phone
- POST /api/users/verify-otp?phone=&otp= — verify OTP
- GET /api/products — list stock (box/single)
- POST /api/products — admin add product
- POST /api/orders — place order (returns UPI QR URL for upi mode)
- POST /api/payments/verify — verify UPI payment
- PATCH /api/delivery/order — update delivery status

## Compliance
Add 18+ age gate at signup, health warning, and follow local tobacco delivery laws.
