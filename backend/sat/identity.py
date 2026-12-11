"""Aynı kişinin denemeyi tekrar çözmesini sunucu tarafında engellemek için kimlik normalleştirme.

Çerez/localStorage'a güvenilmez. Kimlik, normalleştirilmiş e-posta ve telefondan oluşur; IP adresi yalnızca
tuzlanmış özet (hash) olarak ve kaba bir hız sınırı için tutulur (paylaşılan ağlar nedeniyle tek başına kimlik sayılmaz)."""
import hashlib
import os
import re


def norm_email(email: str) -> str:
    """Küçük harf; gmail için noktalar ve +etiket yok sayılır (a.b+x@gmail.com == ab@gmail.com)."""
    e = (email or "").strip().lower()
    if "@" not in e:
        return e
    local, domain = e.rsplit("@", 1)
    local = local.split("+", 1)[0]
    if domain in ("gmail.com", "googlemail.com"):
        local = local.replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


def norm_phone(phone: str) -> str:
    """Yalnız rakamlar; ülke kodu/baştaki sıfır atılır, son 10 hane kullanılır (0532..., +90 532..., 90532... aynı kişi)."""
    d = re.sub(r"\D", "", phone or "")
    if d.startswith("00"):
        d = d[2:]
    return d[-10:] if len(d) >= 10 else d


def phone_ok(phone: str) -> bool:
    return len(norm_phone(phone)) >= 10


def ip_hash(ip: str) -> str:
    salt = os.environ.get("SAT_IP_SALT") or os.environ.get("ADMIN_TOKEN", "") or "eduvinci-sat"
    return hashlib.sha256(f"{salt}|{ip}".encode()).hexdigest()[:32]


def client_ip(request) -> str:
    """Gerçek istemci IP'si: Cloudflare (Render kenarı) başlığı öncelikli; istemcinin uydurabildiği XFF'e son çare güvenilir."""
    h = request.headers
    ip = h.get("cf-connecting-ip") or h.get("true-client-ip")
    if ip:
        return ip.strip()
    xff = h.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
