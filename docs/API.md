| Endpoint | Method | Description |
|---|---|---|
| /api/users/send-otp | POST | Send OTP to phone |
| /api/users/verify-otp | POST | Verify OTP, create user if new |
| /api/products | GET | List available variants to customers; admins see all inventory |
| /api/products | POST | Admin: add a Single or Box inventory variant |
| /api/products/{id} | PATCH | Admin: update product details, price, stock, or visibility |
| /api/products/{id} | DELETE | Admin: permanently remove only if no order references it |
| /api/products/{id}/image | POST | Admin: upload a product image |
| /api/orders | POST | Customer: place an order |
| /api/orders | GET | List the signed-in user's orders |
| /api/admin/orders | GET | Admin: list orders ready for delivery |
| /api/admin/orders/{id}/delivery-otp | POST | Admin: start delivery and send a customer OTP |
| /api/admin/orders/{id}/complete | POST | Admin: mark delivered after verifying the customer OTP |
| /api/delivery/orders/{id}/delivery-otp | POST | Customer: request a delivery OTP while order is out for delivery |
| /api/payments/webhooks/razorpay | POST | Verify payment updates from Razorpay |

API docs (once backend running): http://localhost:8000/docs

Worker endpoints are no longer registered. Existing worker records are deactivated at backend startup.
