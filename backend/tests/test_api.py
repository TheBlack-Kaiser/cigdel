import hashlib
import hmac
import json
import os
import tempfile
import unittest
from pathlib import Path


_test_directory = tempfile.TemporaryDirectory(prefix="cigdel-api-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_test_directory.name) / 'test.db'}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-not-for-production"
os.environ["OTP_HASH_SECRET"] = "test-otp-secret-not-for-production"
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "test-razorpay-webhook-secret"
os.environ["ADMIN_PHONE"] = "+919876543210"
os.environ["LOCAL_UPLOAD_DIR"] = str(Path(_test_directory.name) / "uploads")
os.environ.pop("RENDER", None)

from fastapi.testclient import TestClient

from app.main import _seed_chocolate_catalog, app
from app.entities import AppSetting, Product
from app.routers import delivery as delivery_router
from app.routers import users as users_router


class ApiFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.issued_otps: dict[str, str] = {}
        users_router.send_otp_sms = lambda phone, otp: cls.issued_otps.__setitem__(phone, otp)
        delivery_router.send_otp_sms = lambda phone, otp: cls.issued_otps.__setitem__(phone, otp)
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        from app.database import engine

        engine.dispose()
        _test_directory.cleanup()

    def _login(self, phone: str, name: str | None = None):
        response = self.client.post(
            "/api/users/send-otp",
            json={"phone": phone, "name": name},
        )
        self.assertEqual(response.status_code, 200, response.text)
        response = self.client.post(
            "/api/users/verify-otp",
            json={"phone": phone, "otp": self.issued_otps[phone]},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        return body["access_token"], body["user"]

    def test_customer_worker_admin_and_payment_flow(self):
        admin_token, admin = self._login("+919876543210")
        self.assertEqual(admin["role"], "admin")
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        from app.database import SessionLocal

        with SessionLocal() as db:
            legacy_product = Product(
                brand="Legacy catalog item",
                type="bar",
                price_cents=1000,
                stock_qty=5,
            )
            db.add(legacy_product)
            setting = db.get(AppSetting, "chocolate_catalog_initialized")
            db.delete(setting)
            db.commit()
            legacy_product_id = legacy_product.id
        _seed_chocolate_catalog()
        with SessionLocal() as db:
            self.assertFalse(db.get(Product, legacy_product_id).active)

        self.assertEqual(self.client.get("/api/products").status_code, 401)
        customer_token, customer = self._login("+919876543211", "Customer")
        customer_headers = {"Authorization": f"Bearer {customer_token}"}
        self.assertEqual(customer["role"], "customer")
        self.assertEqual(
            self.client.get("/api/products", headers=customer_headers).status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/api/products", headers=customer_headers).json(),
            [],
        )

        catalog = self.client.get("/api/products", headers=admin_headers).json()
        seeded_products = {product["brand"]: product for product in catalog}
        self.assertIn("Toblerone", seeded_products)
        self.assertIn("Dairy Milk Silk", seeded_products)
        draft_order = self.client.post(
            "/api/orders",
            headers=customer_headers,
            json={
                "delivery_address": "Hostel room 12",
                "payment_mode": "cod",
                "items": [
                    {"product_id": seeded_products["Toblerone"]["id"], "qty": 1}
                ],
            },
        )
        self.assertEqual(draft_order.status_code, 400)
        self.assertEqual(
            self.client.post(
                f"/api/products/{seeded_products['Toblerone']['id']}/image",
                headers=customer_headers,
                files={"image": ("photo.jpg", b"\xff\xd8\xffsample", "image/jpeg")},
            ).status_code,
            403,
        )
        image_upload = self.client.post(
            f"/api/products/{seeded_products['Toblerone']['id']}/image",
            headers=admin_headers,
            files={"image": ("toblerone.jpg", b"\xff\xd8\xffsample", "image/jpeg")},
        )
        self.assertEqual(image_upload.status_code, 200, image_upload.text)
        image_url = image_upload.json()["image_url"]
        self.assertTrue(image_url.endswith("/image"))
        self.assertEqual(
            self.client.get(image_url).content,
            b"\xff\xd8\xffsample",
        )

        product_response = self.client.post(
            "/api/products",
            headers=admin_headers,
            json={
                "brand": "Sample",
                "type": "box",
                "price_cents": 12000,
                "stock_qty": 8,
            },
        )
        self.assertEqual(product_response.status_code, 200, product_response.text)
        product_id = product_response.json()["id"]
        self.assertEqual(
            self.client.post(
                "/api/products",
                headers=customer_headers,
                json={
                    "brand": "Unauthorized",
                    "type": "bar",
                    "price_cents": 100,
                    "stock_qty": 1,
                },
            ).status_code,
            403,
        )

        worker_response = self.client.post(
            "/api/admin/workers",
            headers=admin_headers,
            json={"phone": "+919876543212", "name": "Worker"},
        )
        self.assertEqual(worker_response.status_code, 200, worker_response.text)
        worker_id = worker_response.json()["id"]
        worker_token, worker = self._login("+919876543212")
        self.assertEqual(worker["role"], "worker")
        worker_headers = {"Authorization": f"Bearer {worker_token}"}

        cod_order_response = self.client.post(
            "/api/orders",
            headers=customer_headers,
            json={
                "delivery_address": "Hostel A, Room 12",
                "payment_mode": "cod",
                "items": [{"product_id": product_id, "qty": 1}],
            },
        )
        self.assertEqual(cod_order_response.status_code, 201, cod_order_response.text)
        cod_order = cod_order_response.json()
        self.assertEqual(cod_order["status"], "pending")
        self.assertEqual(cod_order["user_id"], customer["id"])
        self.assertEqual(
            self.client.get(f"/api/orders/{cod_order['id']}", headers=worker_headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/api/admin/orders/{cod_order['id']}/assign",
                headers=admin_headers,
                json={"worker_id": worker_id},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                f"/api/delivery/orders/{cod_order['id']}/accept",
                headers=worker_headers,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/delivery/orders/{cod_order['id']}/status",
                headers=worker_headers,
                json={"status": "out_for_delivery"},
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                f"/api/delivery/orders/{cod_order['id']}/delivery-otp",
                headers=customer_headers,
            ).status_code,
            200,
        )
        upload_response = self.client.post(
            f"/api/delivery/orders/{cod_order['id']}/proof-photo",
            headers=worker_headers,
            files={"photo": ("proof.jpg", b"\xff\xd8\xffproof", "image/jpeg")},
        )
        self.assertEqual(upload_response.status_code, 200, upload_response.text)
        delivered = self.client.post(
            f"/api/delivery/orders/{cod_order['id']}/complete",
            headers=worker_headers,
            json={
                "otp": self.issued_otps["+919876543211"],
            },
        )
        self.assertEqual(delivered.status_code, 200, delivered.text)
        self.assertEqual(delivered.json()["status"], "delivered")
        self.assertEqual(
            self.client.get(
                "/api/delivery/earnings",
                headers=worker_headers,
            ).status_code,
            200,
        )
        proof_response = self.client.get(
            f"/api/delivery/orders/{cod_order['id']}/proof-photo",
            headers=customer_headers,
        )
        self.assertEqual(proof_response.status_code, 200)
        self.assertTrue(proof_response.content.startswith(b"\xff\xd8\xff"))

        upi_response = self.client.post(
            "/api/orders",
            headers=customer_headers,
            json={
                "delivery_address": "Hostel A, Room 12",
                "payment_mode": "upi",
                "items": [{"product_id": product_id, "qty": 1}],
            },
        )
        self.assertEqual(upi_response.status_code, 201, upi_response.text)
        upi_order = upi_response.json()
        from app.entities import Order

        with SessionLocal() as db:
            order = db.get(Order, upi_order["id"])
            order.gateway_order_id = "qr_test_order"
            db.commit()
        webhook_body = json.dumps(
            {
                "event": "qr_code.credited",
                "payload": {
                    "qr_code": {"entity": {"id": "qr_test_order"}},
                    "payment": {
                        "entity": {
                            "id": "pay_test_1",
                            "amount": upi_order["total_cents"],
                            "currency": "INR",
                            "status": "captured",
                        }
                    },
                },
            }
        ).encode()
        signature = hmac.new(
            os.environ["RAZORPAY_WEBHOOK_SECRET"].encode(),
            webhook_body,
            hashlib.sha256,
        ).hexdigest()
        webhook_response = self.client.post(
            "/api/payments/webhooks/razorpay",
            content=webhook_body,
            headers={"X-Razorpay-Signature": signature, "Content-Type": "application/json"},
        )
        self.assertEqual(webhook_response.status_code, 200, webhook_response.text)
        self.assertEqual(
            self.client.get(
                f"/api/orders/{upi_order['id']}",
                headers=customer_headers,
            ).json()["status"],
            "paid",
        )
        self.assertEqual(
            self.client.get(
                "/api/admin/reports/sales?period=daily",
                headers=admin_headers,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                "/api/admin/reports/sales.csv?period=daily",
                headers=admin_headers,
            ).status_code,
            200,
        )


if __name__ == "__main__":
    unittest.main()
