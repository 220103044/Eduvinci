"""Genel güvenlik katmanı: güvenlik başlıkları, istek boyutu sınırı, IP başına hız sınırı ve
admin kaba kuvvet (brute-force) koruması. Tek süreçli (Render tek instance) bellek içi sayaç kullanır."""
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

MAX_BODY = 300_000          # genel POST gövde sınırı (bayt)
MAX_ADMIN_BODY = 25_000_000  # yalnız /sat/admin/import için (zip + şekiller)

# (yol öneki, pencere sn, en fazla istek) — yalnız POST için
POST_LIMITS = [
    ("/api/consultations", 600, 8),
    ("/api/contacts", 600, 8),
    ("/api/webinar-registrations", 600, 8),
    ("/api/sat/attempts", 600, 60),
]
AUTH_FAIL_WINDOW, AUTH_FAIL_MAX = 600, 10


def real_ip(request) -> str:
    """Render, Cloudflare arkasında çalışır: CF-Connecting-IP kenar sunucu tarafından yazılır (istemci uyduramaz)."""
    h = request.headers
    ip = h.get("cf-connecting-ip") or h.get("true-client-ip")
    if ip:
        return ip.strip()
    xff = h.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class Guard(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.hits = defaultdict(deque)   # (ip, kova) -> zaman damgaları
        self.fails = defaultdict(deque)  # ip -> başarısız admin denemeleri

    @staticmethod
    def _prune(dq, window, now):
        while dq and now - dq[0] > window:
            dq.popleft()

    def _gc(self):
        if len(self.hits) > 20000:
            self.hits.clear()
        if len(self.fails) > 20000:
            self.fails.clear()

    async def dispatch(self, request, call_next):
        now = time.time()
        path, method, ip = request.url.path, request.method, real_ip(request)
        self._gc()

        if method in ("POST", "PUT", "PATCH"):
            limit = MAX_ADMIN_BODY if path.endswith("/admin/import") else MAX_BODY
            try:
                clen = int(request.headers.get("content-length", "-1"))
            except ValueError:
                clen = -1
            if clen > limit:
                return JSONResponse({"detail": "İstek çok büyük"}, status_code=413)
            if clen < 0 and "transfer-encoding" in request.headers:  # chunked ile boyut sınırı aşılamasın
                return JSONResponse({"detail": "Content-Length gerekli"}, status_code=411)

        if method == "POST":
            for prefix, window, maxn in POST_LIMITS:
                if path.startswith(prefix):
                    dq = self.hits[(ip, prefix)]
                    self._prune(dq, window, now)
                    if len(dq) >= maxn:
                        return JSONResponse({"detail": "Çok fazla istek. Lütfen biraz sonra tekrar dene."}, status_code=429,
                                            headers={"Retry-After": str(window)})
                    dq.append(now)
                    break

        is_admin = "/admin/" in path or (request.headers.get("x-admin-token") is not None)
        if is_admin:
            f = self.fails[ip]
            self._prune(f, AUTH_FAIL_WINDOW, now)
            if len(f) >= AUTH_FAIL_MAX:
                return JSONResponse({"detail": "Çok fazla hatalı deneme"}, status_code=429, headers={"Retry-After": "600"})

        resp = await call_next(request)
        if is_admin and resp.status_code == 401:
            self.fails[ip].append(now)

        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Cache-Control"] = "no-store"
        return resp
