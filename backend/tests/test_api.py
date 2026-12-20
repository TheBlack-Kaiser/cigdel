import hashlib
import hmac
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


_test_directory = tempfile.TemporaryDirectory(prefix="cigdel-api-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_test_directory.name) / 'test.db'}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-not-for-production"
os.environ["OTP_HASH_SECRET"] = "test-otp-secret-not-for-production"
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "test-razorpay-webhook-secret"
os.environ["ADMIN_PHONE"] = "+919876543210"
os.environ["LOCAL_UPLOAD_DIR"] = str(Path(_test_directory.name) / "uploads")
os.environ.pop("RENDER", None)

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import engine, init_db
from app.entities import Order, Product
from app.main import app
from app.routers import admin as admin_router
from app.routers import delivery as delivery_router
from app.routers import users as users_router


class ApiFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.issued_otps: dict[str, str] = {}
        sender = lambda phone, otp: cls.issued_otps.__setitem__(phone, otp)
        users_router.send_otp_sms = sender
        admin_router.send_otp_sms = sender
        delivery_router.send_otp_sms = sender
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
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

    def test_firebase_login_uses_verified_phone_and_assigns_admin_by_config(self):
        phone = "+919876543213"
        with patch.object(
            users_router,
            "verify_firebase_id_token",
            return_value={"phone_number": phone},
        ):
            response = self.client.post(
                "/api/users/firebase-login",
                json={"id_token": "firebase-id-token", "name": "Firebase Customer"},
            )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["user"]["phone"], phone)
        self.assertEqual(body["user"]["role"], "customer")
        self.assertIsNone(body["firebase_custom_token"])

        with patch.object(
            users_router,
            "verify_firebase_id_token",
            return_value={"phone_number": "+919876543210"},
        ):
            admin_response = self.client.post(
                "/api/users/firebase-login",
                json={"id_token": "firebase-admin-token"},
            )
        self.assertEqual(admin_response.status_code, 200, admin_response.text)
        self.assertEqual(admin_response.json()["user"]["role"], "admin")

    def test_customer_admin_catalog_and_delivery_flow(self):
        admin_token, admin = self._login("+919876543210")
        self.assertEqual(admin["role"], "admin")
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        customer_phone = "+919876543211"
        customer_token, customer = self._login(customer_phone, "Customer")
        customer_headers = {"Authorization": f"Bearer {customer_token}"}
        self.assertEqual(customer["role"], "customer")

        catalog = self.client.get("/api/products", headers=admin_headers).json()
        products = {(product["brand"], product["type"]): product for product in catalog}
        self.assertEqual(
            set(products),
            {
                ("Toblerone", "single"),
                ("Toblerone", "box"),
                ("Dairy Milk Silk", "single"),
                ("Dairy Milk Silk", "box"),
            },
        )

        product = products[("Toblerone", "single")]
        updated = self.client.patch(
            f"/api/products/{product['id']}",
            headers=admin_headers,
            json={"price_cents": 1200, "stock_qty": 4, "active": True},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(
            self.client.get("/api/products", headers=customer_headers).json()[0]["type"],
            "single",
        )

        image_upload = self.client.post(
            f"/api/products/{product['id']}/image",
            headers=admin_headers,
            files={"image": ("toblerone.jpg", b"\xff\xd8\xffsample", "image/jpeg")},
        )
        self.assertEqual(image_upload.status_code, 200, image_upload.text)
        image_url = image_upload.json()["image_url"]
        self.assertEqual(self.client.get(image_url).content, b"\xff\xd8\xffsample")

        legacy_type = self.client.post(
            "/api/products",
            headers=admin_headers,
            json={"brand": "Legacy bar", "type": "bar", "price_cents": 100, "stock_qty": 1},
        )
        self.assertEqual(legacy_type.status_code, 422)

        order_response = self.client.post(
            "/api/orders",
            headers=customer_headers,
            json={
                "delivery_address": "Hostel A, Room 12",
                "payment_mode": "cod",
                "items": [{"product_id": product["id"], "qty": 1}],
            },
        )
        self.assertEqual(order_response.status_code, 201, order_response.text)
        order = order_response.json()
        self.assertEqual(order["status"], "pending")
        self.assertEqual(
            self.client.get("/api/admin/orders", headers=admin_headers).json()[0]["id"],
            order["id"],
        )

        premature_delivery = self.client.post(
            f"/api/admin/orders/{order['id']}/complete",
            headers=admin_headers,
            json={"otp": "000000"},
        )
        self.assertEqual(premature_delivery.status_code, 409)

        start_delivery = self.client.post(
            f"/api/admin/orders/{order['id']}/delivery-otp",
            headers=admin_headers,
        )
        self.assertEqual(start_delivery.status_code, 200, start_delivery.text)
        self.assertEqual(
            self.client.get(f"/api/orders/{order['id']}", headers=customer_headers).json()[
                "status"
            ],
            "out_for_delivery",
        )

        invalid_otp = self.client.post(
            f"/api/admin/orders/{order['id']}/complete",
            headers=admin_headers,
            json={"otp": "000000"},
        )
        self.assertEqual(invalid_otp.status_code, 400)
        completed = self.client.post(
            f"/api/admin/orders/{order['id']}/complete",
            headers=admin_headers,
            json={"otp": self.issued_otps[customer_phone]},
        )
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertEqual(completed.json()["status"], "delivered")
        self.assertEqual(
            self.client.get("/api/admin/orders", headers=admin_headers).json(),
            [],
        )

        removed_with_history = self.client.delete(
            f"/api/products/{product['id']}",
            headers=admin_headers,
        )
        self.assertEqual(removed_with_history.status_code, 204)
        hidden_products = self.client.get(
            "/api/products",
            headers=admin_headers,
        ).json()
        hidden_product = next(
            item for item in hidden_products if item["id"] == product["id"]
        )
        self.assertFalse(hidden_product["active"])
        removable = products[("Dairy Milk Silk", "box")]
        self.assertEqual(
            self.client.delete(
                f"/api/products/{removable['id']}",
                headers=admin_headers,
            ).status_code,
            204,
        )
        self.assertEqual(
            self.client.post(
                "/api/admin/workers",
                headers=admin_headers,
                json={"phone": "+919876543212", "name": "Worker"},
            ).status_code,
            404,
        )

        upi_product = products[("Toblerone", "box")]
        self.assertEqual(
            self.client.patch(
                f"/api/products/{upi_product['id']}",
                headers=admin_headers,
                json={"price_cents": 2400, "stock_qty": 3, "active": True},
            ).status_code,
            200,
        )
        upi_response = self.client.post(
            "/api/orders",
            headers=customer_headers,
            json={
                "delivery_address": "Hostel A, Room 12",
                "payment_mode": "upi",
                "items": [{"product_id": upi_product["id"], "qty": 1}],
            },
        )
        self.assertEqual(upi_response.status_code, 201, upi_response.text)
        upi_order = upi_response.json()
        self.assertEqual(
            self.client.post(
                f"/api/admin/orders/{upi_order['id']}/delivery-otp",
                headers=admin_headers,
            ).status_code,
            409,
        )

        with engine.begin() as connection:
            connection.execute(
                text("UPDATE orders SET gateway_order_id = :gateway_id WHERE id = :order_id"),
                {"gateway_id": "qr_test_order", "order_id": upi_order["id"]},
            )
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

    def test_legacy_bar_variant_migrates_to_single(self):
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints = ON")
            product_id = connection.execute(
                text("SELECT id FROM products WHERE brand = 'Toblerone' AND type = 'box'")
            ).scalar_one()
            connection.execute(
                text("UPDATE products SET type = 'bar' WHERE id = :product_id"),
                {"product_id": product_id},
            )
        init_db()
        with engine.connect() as connection:
            migrated_type = connection.execute(
                text("SELECT type FROM products WHERE id = :product_id"),
                {"product_id": product_id},
            ).scalar_one()
        self.assertEqual(migrated_type, "single")


if __name__ == "__main__":
    unittest.main()
