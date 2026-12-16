import uuid
from urllib.parse import quote

def generate_upi_qr(upi_id: str, amount_cents: int, order_id: int, merchant_name: str = "Chocolate Delivery") -> str:
    amount_rupees = amount_cents / 100
    txn_ref = f"ORD{order_id}"
    params = {
        "pa": upi_id,
        "pn": quote(merchant_name),
        "am": f"{amount_rupees:.2f}",
        "cu": "INR",
        "tn": quote(f"Chocolate Delivery Order {order_id}"),
        "tr": txn_ref,
    }
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return f"upi://pay?{query}"

def generate_qr_code_url(upi_url: str) -> str:
    import base64
    return "https://api.qrserver.com/v1/create-qr-code/?data=" + quote(upi_url, safe="")
