"""Lizenz-Modell: Self-Host (gratis, MIT) vs. Cloud (Abo, signierter Key).

Cloud-Lizenz = HMAC-signiertes Token: base64url(payload).sig
payload: {"plan": "cloud", "sub": "<kunde>", "exp": <unix>, "max_seats": 1}
Secret: LICENSE_SECRET env (auf dem Cloud-Server), Default = gate_token-basiert.
"""
import base64
import hashlib
import hmac
import json
import os
import time

PLANS = {
    "selfhosted": {"name": "Lokal / Self-Host", "price": "0 €", "cloud": False},
    "cloud": {"name": "Notenmanager Cloud", "price": "monatlich", "cloud": True},
}


def _secret() -> bytes:
    return os.environ.get("LICENSE_SECRET", "notenmanager-cloud-default").encode()


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign(payload: dict) -> str:
    body = _b64e(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64e(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str) -> dict | None:
    """Gültigen Lizenz-Token prüfen → payload oder None."""
    try:
        body, sig = token.split(".")
        expect = _b64e(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expect):
            return None
        payload = json.loads(_b64d(body))
        if payload.get("exp", 0) < time.time():
            return {"ok": False, "fehler": "abgelaufen", "payload": payload}
        if payload.get("plan") not in PLANS:
            return None
        return {"ok": True, "payload": payload}
    except Exception:
        return None


def make_cloud_license(customer: str, days: int = 31) -> str:
    return sign({"plan": "cloud", "sub": customer, "exp": int(time.time()) + days * 86400})
