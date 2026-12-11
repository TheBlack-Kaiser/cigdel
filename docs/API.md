| Endpoint | Method | Description |
|---|---|---|
| /api/users/send-otp | POST | Send OTP to phone |
| /api/users/verify-otp | POST | Verify OTP, create user if new |
| /api/products | GET | List products |
| /api/products | POST | Admin: add product |
| /api/products/{id} | PUT | Admin: update stock/price |
| /api/orders | POST | Place order (returns UPI QR for upi mode) |
| /api/orders | GET | List orders |
| /api/payments/verify | POST | Verify UPI payment |
| /api/delivery/order | PATCH | Update delivery status |

API docs (once backend running): http://localhost:8000/docs
