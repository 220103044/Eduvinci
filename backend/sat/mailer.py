"""Sonuç e-postası: HTML tasarım + sağlayıcı (Brevo veya Resend) üzerinden HTTPS ile gönderim.

Render ücretsiz planı SMTP portlarını (25/465/587) kapattığı için SMTP kullanılmaz; sağlayıcıların HTTPS API'si kullanılır.
Ortam değişkenleri:
  EMAIL_PROVIDER   brevo | resend   (boşsa e-posta gönderilmez, durum 'disabled' kaydedilir)
  EMAIL_API_KEY    sağlayıcı API anahtarı
  EMAIL_FROM       gönderen adres (sağlayıcıda doğrulanmış olmalı), örn. eduvincitaly@gmail.com
  EMAIL_FROM_NAME  görünen ad (varsayılan: EduVinci)
  EMAIL_REPLY_TO   yanıt adresi (varsayılan: EMAIL_FROM)
  PUBLIC_SITE_URL  site adresi (varsayılan: https://www.eduvincitaly.com)
  SAT_WHATSAPP     WhatsApp numarası, ülke koduyla, + olmadan (varsayılan: 905325800656)"""
import asyncio
import html
import logging
import os
from datetime import datetime, timezone

import requests

log = logging.getLogger("sat.mailer")

NAVY, ACCENT, BG, MUTED = "#0F1B2D", "#C75B39", "#F7F5F0", "#5A5A5A"

DOMAIN_TR = {
    "algebra": "Cebir",
    "advanced_math": "İleri Matematik",
    "problem_solving_data_analysis": "Problem Çözme ve Veri Analizi",
    "geometry_trigonometry": "Geometri ve Trigonometri",
    "craft_and_structure": "Anlam ve Yapı",
    "information_and_ideas": "Bilgi ve Fikirler",
    "standard_english_conventions": "Standart İngilizce Kuralları",
    "expression_of_ideas": "Fikirlerin İfadesi",
}
TIPS = {
    "algebra": "Doğrusal denklem, eşitsizlik ve denklem sistemlerini hem cebirle hem grafikle çöz; sonucu Desmos'ta doğrulamayı alışkanlık yap.",
    "advanced_math": "İkinci dereceden fonksiyonlar, üstel modeller ve rasyonel ifadelerde çarpanlara ayırma ile ifade sadeleştirmeyi pekiştir.",
    "problem_solving_data_analysis": "Oran-yüzde, tablo ve grafik yorumlama ile örneklemden çıkarım sorularına odaklan.",
    "geometry_trigonometry": "Alan-hacim formüllerini, daire denklemlerini ve dik üçgen trigonometrisini tekrar et.",
    "craft_and_structure": "Bağlamdan kelime anlamı ve metin yapısı sorularında şıkkı metne dayandır; sık geçen akademik kelimeleri çalış.",
    "information_and_ideas": "Ana fikir, kanıt ve çıkarım sorularında yalnızca metinle desteklenen şıkkı seç; aşırı genellemelerden kaçın.",
    "standard_english_conventions": "Noktalama (virgül, noktalı virgül, iki nokta), özne-fiil uyumu ve fiil zamanlarını kural kural çalış.",
    "expression_of_ideas": "Geçiş sözcüklerini cümleler arasındaki ilişkiye (zıtlık, neden-sonuç, örnek) göre seç; not sorularında hedefe odaklan.",
}


def _cfg():
    return {
        "provider": (os.environ.get("EMAIL_PROVIDER") or "").strip().lower(),
        "key": os.environ.get("EMAIL_API_KEY", ""),
        "from": os.environ.get("EMAIL_FROM", ""),
        "name": os.environ.get("EMAIL_FROM_NAME", "EduVinci"),
        "reply": os.environ.get("EMAIL_REPLY_TO") or os.environ.get("EMAIL_FROM", ""),
        "site": (os.environ.get("PUBLIC_SITE_URL") or "https://www.eduvincitaly.com").rstrip("/"),
        "wa": "".join(c for c in os.environ.get("SAT_WHATSAPP", "905325800656") if c.isdigit()),
    }


def enabled() -> bool:
    c = _cfg()
    return bool(c["provider"] in ("brevo", "resend") and c["key"] and c["from"])


def _bar(label: str, correct: int, total: int) -> str:
    pct = round(100 * correct / total) if total else 0
    color = "#2F7D5B" if pct >= 70 else ("#C9962E" if pct >= 45 else ACCENT)
    return (
        f'<tr><td style="padding:10px 0 2px 0;font:14px Arial,sans-serif;color:{NAVY};">{html.escape(label)}</td>'
        f'<td align="right" style="padding:10px 0 2px 0;font:bold 14px Arial,sans-serif;color:{NAVY};">{correct}/{total}</td></tr>'
        f'<tr><td colspan="2" style="padding:0 0 6px 0;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
        f'<tr><td width="{max(pct, 2)}%" height="8" bgcolor="{color}" style="border-radius:4px;font-size:0;line-height:0;">&nbsp;</td>'
        f'<td width="{100 - max(pct, 2)}%" height="8" bgcolor="#E6E2D8" style="border-radius:4px;font-size:0;line-height:0;">&nbsp;</td></tr></table></td></tr>'
    )


def _section_block(sec: dict) -> str:
    rows = "".join(_bar(DOMAIN_TR.get(d, d), v["correct"], v["total"]) for d, v in (sec.get("domains") or {}).items())
    return (
        f'<tr><td style="padding:26px 0 4px 0;font:bold 12px Arial,sans-serif;letter-spacing:2px;color:{ACCENT};">'
        f'{html.escape(sec["name"]).upper()} · KONU ANALİZİ</td></tr>'
        f'<tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table></td></tr>'
    )


def _focus(result: dict):
    """En zayıf iki konuyu (doğru oranı en düşük, en az 3 soru) bulur."""
    cands = []
    for sec in result["sections"].values():
        for d, v in (sec.get("domains") or {}).items():
            if v["total"] >= 3:
                cands.append((v["correct"] / v["total"], d, v))
    cands.sort(key=lambda x: x[0])
    return [(d, v) for _, d, v in cands[:2]]


def render_result_email(name: str, result: dict, cfg=None):
    cfg = cfg or _cfg()
    first = html.escape((name or "").strip().split(" ")[0] or "Merhaba")
    order = result.get("section_order") or list(result["sections"])
    multi = len(order) > 1
    wa = f"https://wa.me/{cfg['wa']}?text=" + requests.utils.quote("Merhaba, SAT seviye belirleme sınavını çözdüm, sonucumu konuşmak istiyorum.")
    total_label = "Tahmini toplam SAT puanın (400–1600)" if multi else "Tahmini SAT puanın (200–800)"
    cards = ""
    if multi:
        cells = ""
        for k in order:
            s = result["sections"][k]
            cells += (
                f'<td width="50%" style="padding:0 6px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
                f'style="border:1px solid #E6E2D8;border-radius:10px;background:#FFFFFF;"><tr><td align="center" style="padding:16px 8px;">'
                f'<div style="font:bold 11px Arial,sans-serif;letter-spacing:2px;color:{MUTED};">{html.escape(s["name"]).upper()}</div>'
                f'<div style="font:bold 36px Georgia,serif;color:{NAVY};padding:4px 0;">{s["score"]}</div>'
                f'<div style="font:12px Arial,sans-serif;color:{MUTED};">{s["correct"]}/{s["total"]} doğru</div></td></tr></table></td>'
            )
        cards = f'<tr><td style="padding-top:22px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{cells}</tr></table></td></tr>'
    blocks = "".join(_section_block(result["sections"][k]) for k in order)
    focus = _focus(result)
    focus_html = ""
    if focus:
        items = "".join(
            f'<tr><td style="padding:8px 0;font:14px/1.5 Arial,sans-serif;color:{NAVY};"><b>{html.escape(DOMAIN_TR.get(d, d))}</b> '
            f'({v["correct"]}/{v["total"]}): {html.escape(TIPS.get(d, ""))}</td></tr>'
            for d, v in focus
        )
        focus_html = (
            f'<tr><td style="padding:26px 0 4px 0;font:bold 12px Arial,sans-serif;letter-spacing:2px;color:{ACCENT};">ÖNCELİKLİ ÇALIŞMA ALANLARIN</td></tr>'
            f'<tr><td><table role="presentation" width="100%" cellpadding="0" cellspacing="0">{items}</table></td></tr>'
        )
    year = datetime.now(timezone.utc).year
    body = f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SAT Seviye Belirleme Sonucun</title></head>
<body style="margin:0;padding:0;background:{BG};">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="{BG}"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;">
<tr><td align="center" style="padding:8px 0 20px 0;font:28px Georgia,serif;letter-spacing:1px;color:{NAVY};">EDUVINCI</td></tr>
<tr><td style="background:#FFFFFF;border-radius:14px;padding:32px 30px;border:1px solid #E6E2D8;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">
<tr><td style="font:15px/1.6 Arial,sans-serif;color:{NAVY};">{first}, ücretsiz SAT seviye belirleme sınavını tamamladın. İşte sonucun:</td></tr>
<tr><td align="center" style="padding:26px 0 0 0;font:bold 12px Arial,sans-serif;letter-spacing:2px;color:{MUTED};">{total_label.upper()}</td></tr>
<tr><td align="center" style="font:bold 76px Georgia,serif;line-height:1.1;color:{ACCENT};padding:6px 0;">{result["total_score"]}</td></tr>
<tr><td align="center" style="font:14px Arial,sans-serif;color:{MUTED};">olası aralık {result["total_low"]}–{result["total_high"]}</td></tr>
{cards}{blocks}{focus_html}
<tr><td align="center" style="padding:32px 0 8px 0;"><a href="{wa}" style="display:inline-block;background:{NAVY};color:#FFFFFF;font:bold 14px Arial,sans-serif;letter-spacing:1px;text-decoration:none;padding:15px 30px;border-radius:6px;">SONUCUMU DANIŞMANLA KONUŞ</a></td></tr>
<tr><td align="center" style="font:13px/1.5 Arial,sans-serif;color:{MUTED};padding-bottom:4px;">Hedef puanına giden yolu birlikte planlayalım.</td></tr>
</table></td></tr>
<tr><td style="padding:20px 8px;font:12px/1.6 Arial,sans-serif;color:{MUTED};text-align:center;">
Bu puan EduVinci'nin kendi modeline göre <b>tahminidir</b>; gerçek SAT puanıyla aynı olmayabilir. EduVinci, College Board ile bağlantılı değildir; SAT, College Board'un tescilli markasıdır.<br><br>
Bu e-posta, sınav formunda verdiğin adrese sonucunu iletmek amacıyla gönderilmiştir.
<a href="{cfg['site']}/kvkk" style="color:{MUTED};">Aydınlatma metni</a> · {cfg['site'].replace('https://', '').replace('http://', '')}<br>
© {year} EduVinci – Yurt Dışı Eğitim Danışmanlığı
</td></tr></table></td></tr></table></body></html>"""
    # düz metin alternatifi
    lines = [f"{(name or '').strip().split(' ')[0] or 'Merhaba'}, SAT seviye belirleme sonucun:", "",
             f"{total_label}: {result['total_score']} (olası aralık {result['total_low']}-{result['total_high']})"]
    for k in order:
        s = result["sections"][k]
        lines.append(f"- {s['name']}: {s['score']} ({s['correct']}/{s['total']} doğru)")
        for d, v in (s.get("domains") or {}).items():
            lines.append(f"    {DOMAIN_TR.get(d, d)}: {v['correct']}/{v['total']}")
    if focus:
        lines += ["", "Öncelikli çalışma alanların:"] + [f"- {DOMAIN_TR.get(d, d)}: {TIPS.get(d, '')}" for d, v in focus]
    lines += ["", f"Sonucunu danışmanla konuşmak için: {wa}", "",
              "Bu puan tahminidir; gerçek SAT puanıyla aynı olmayabilir. EduVinci, College Board ile bağlantılı değildir.",
              f"Aydınlatma metni: {cfg['site']}/kvkk"]
    return "SAT seviye belirleme sonucun", body, "\n".join(lines)


def _send_sync(to_email: str, to_name: str, subject: str, html_body: str, text_body: str):
    c = _cfg()
    if c["provider"] == "brevo":
        r = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": c["key"], "accept": "application/json", "content-type": "application/json"},
            json={"sender": {"name": c["name"], "email": c["from"]}, "to": [{"email": to_email, "name": to_name}],
                  "replyTo": {"email": c["reply"]}, "subject": subject, "htmlContent": html_body, "textContent": text_body},
            timeout=20,
        )
    else:  # resend
        r = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {c['key']}", "Content-Type": "application/json"},
            json={"from": f"{c['name']} <{c['from']}>", "to": [to_email], "reply_to": c["reply"],
                  "subject": subject, "html": html_body, "text": text_body},
            timeout=20,
        )
    if r.status_code >= 300:
        raise RuntimeError(f"{c['provider']} {r.status_code}: {r.text[:300]}")


async def deliver_result(db, attempt_id: str):
    """Tamamlanan denemenin sonucunu öğrencinin e-postasına gönderir ve durumu kayda yazar. Hata fırlatmaz."""
    now = lambda: datetime.now(timezone.utc)  # noqa: E731
    try:
        a = await db.sat_attempts.find_one({"id": attempt_id}, {"_id": 0})
        if not a or not a.get("result"):
            return
        if not enabled():
            await db.sat_attempts.update_one({"id": attempt_id}, {"$set": {"email": {"status": "disabled", "at": now()}}})
            log.warning("E-posta sağlayıcısı ayarlı değil; sonuç e-postası gönderilmedi (%s)", attempt_id)
            return
        subject, html_body, text_body = render_result_email(a["lead"]["name"], a["result"])
        await asyncio.to_thread(_send_sync, a["lead"]["email"], a["lead"]["name"], subject, html_body, text_body)
        await db.sat_attempts.update_one({"id": attempt_id}, {"$set": {"email": {"status": "sent", "at": now()}}})
    except Exception as exc:  # noqa: BLE001
        log.exception("Sonuç e-postası gönderilemedi (%s)", attempt_id)
        try:
            await db.sat_attempts.update_one({"id": attempt_id}, {"$set": {"email": {"status": "failed", "at": now(), "error": str(exc)[:300]}}})
        except Exception:  # noqa: BLE001
            pass
