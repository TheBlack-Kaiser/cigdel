from datetime import datetime, timedelta

def estimated_delivery_time() -> datetime:
    return datetime.utcnow() + timedelta(minutes=10)
