"""Safety, PII redaction, URL defanging, and image sanitization for SatarkAI Scam Studio."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFilter

OFFICIAL_DOMAINS = {
    "cybercrime.gov.in",
    "sancharsaathi.gov.in",
    "rbi.org.in",
    "npci.org.in",
    "cert-in.org.in",
    "mha.gov.in",
    "pib.gov.in",
    "dot.gov.in",
    "trai.gov.in",
}

OFFICIAL_HELPLINES = {"1930", "112", "100", "1091", "181", "14440", "155260", "1944"}

NAME_ALLOWLIST = {
    "sir", "madam", "customer", "user", "member", "friend", "citizen", "applicant",
    "india", "indian", "police", "cyber", "crime", "bank", "officer", "inspector",
    "rbi", "cbi", "ed", "ncb", "trai", "sbi", "hdfc", "icici", "axis", "upi",
    "kyc", "otp", "pan", "aadhaar", "whatsapp", "telegram", "sms", "enfoldai", "satarkai",
    "chakshu", "sanchar", "saathi", "fedex", "dhl", "customs", "mumbai", "delhi",
    "bengaluru", "chennai", "hyderabad", "kolkata", "pune", "team", "hr", "manager",
    "account", "holder", "victim", "caller", "sender", "support", "helpdesk",
}

UPI_HANDLES = (
    "okaxis|okicici|okhdfcbank|oksbi|ybl|ibl|axl|paytm|ptyes|ptaxis|pthdfc|upi|apl|"
    "waaxis|wahdfcbank|waicici|wasbi|ikwik|pingpay|fbl|kotak|barodampay|cnrb|sbi|"
    "hdfcbank|icici|axisbank|indus|federal|dbs|hsbc|citi|airtel|jio|postbank|fam|"
    "slice|jupiteraxis|cred|freecharge|mobikwik|bajaj|mahb|unionbank|pnb|boi|canara"
)


@dataclass
class SafetyReport:
    """Summary of safety redactions and checks applied to an input/output."""

    sanitized_text: str
    redactions: List[str] = field(default_factory=list)
    defanged_urls: List[str] = field(default_factory=list)
    qr_codes_blurred: int = 0
    faces_blurred: int = 0
    official_sources_verified: bool = True

    def summary_items(self) -> List[str]:
        items: List[str] = []
        if self.redactions:
            items.append(f"Removed {len(self.redactions)} personal identifier(s)")
        if self.defanged_urls:
            items.append(f"Disabled {len(self.defanged_urls)} link(s)")
        if self.qr_codes_blurred:
            items.append(f"Blurred {self.qr_codes_blurred} scam QR code(s)")
        if self.faces_blurred:
            items.append(f"Blurred {self.faces_blurred} face(s)")
        if not items:
            items.append("No exposed PII or live links detected; safety guards active")
        return items


def _defang_domain(domain: str) -> str:
    clean = domain.lower().strip(".")
    if any(clean == off or clean.endswith("." + off) for off in OFFICIAL_DOMAINS):
        return domain
    return domain.replace(".", "[.]")


def defang_urls(text: str) -> Tuple[str, List[str]]:
    """Disable every non-official URL and suspicious bare domain."""
    defanged: List[str] = []

    def _replace_full_url(match: re.Match[str]) -> str:
        full = match.group(0)
        scheme = match.group("scheme") or ""
        host = match.group("host")
        rest = match.group("rest") or ""

        host_lower = host.lower().split(":")[0]
        if any(host_lower == off or host_lower.endswith("." + off) for off in OFFICIAL_DOMAINS):
            return full

        new_scheme = ""
        if scheme.lower().startswith("https://"):
            new_scheme = "hxxps://"
        elif scheme.lower().startswith("http://"):
            new_scheme = "hxxp://"
        elif scheme:
            new_scheme = scheme

        safe_host = host.replace(".", "[.]")
        result = f"{new_scheme}{safe_host}{rest}"
        defanged.append(result)
        return result

    url_pattern = re.compile(
        r"(?P<scheme>https?://)?(?P<host>(?:[a-zA-Z0-9\-]+\.)+(?:com|in|co\.in|org|net|xyz|top|tk|ml|ga|cf|info|biz|site|online|club|vip|ly|me|cc|io|app|link|click|live|shop|pay)(?::\d+)?)(?P<rest>/[^\s<>\"'\)\]]*)?",
        re.IGNORECASE,
    )
    out = url_pattern.sub(_replace_full_url, text)

    # Also catch explicit http(s):// with unusual TLDs or IP hosts
    ip_url_pattern = re.compile(r"https?://(?P<host>\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?)(?P<rest>/[^\s<>\"']*)?", re.I)

    def _replace_ip_url(match: re.Match[str]) -> str:
        full = match.group(0)
        scheme = "hxxps://" if full.lower().startswith("https://") else "hxxp://"
        safe_host = match.group("host").replace(".", "[.]")
        res = f"{scheme}{safe_host}{match.group('rest') or ''}"
        defanged.append(res)
        return res

    out = ip_url_pattern.sub(_replace_ip_url, out)
    return out, defanged


def sanitize_text(text: str) -> SafetyReport:
    """Remove PII (names, phone numbers, UPI IDs, accounts, emails) and defang links."""
    redactions: List[str] = []
    out = text or ""

    # 1. UPI IDs (must run before generic email redaction)
    upi_re = re.compile(rf"\b[a-zA-Z0-9._\-]{{2,}}@(?:{UPI_HANDLES})\b", re.IGNORECASE)

    def _sub_upi(m: re.Match[str]) -> str:
        redactions.append("UPI_ID")
        return "[UPI ID REMOVED]"

    out = upi_re.sub(_sub_upi, out)

    # 2. Email addresses (preserve official .gov.in / .org.in)
    email_re = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")

    def _sub_email(m: re.Match[str]) -> str:
        val = m.group(0).lower()
        domain = val.split("@", 1)[1]
        if any(domain == off or domain.endswith("." + off) for off in OFFICIAL_DOMAINS):
            return m.group(0)
        redactions.append("EMAIL")
        return "[EMAIL REMOVED]"

    out = email_re.sub(_sub_email, out)

    # 3. Defang URLs before numeric redaction so port/path numbers aren't misclassified
    out, defanged = defang_urls(out)

    # 4. Indian phone numbers (+91 / 0 / 10-digit starting 6-9) and international phone formats
    phone_re = re.compile(
        r"(?<![A-Za-z0-9])(?:\+91[\s\-]?|91[\s\-]|0)?[6-9]\d{2}[\s\-]?\d{3}[\s\-]?\d{4}(?![A-Za-z0-9])"
    )

    def _sub_phone(m: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", m.group(0))
        if digits in OFFICIAL_HELPLINES:
            return m.group(0)
        redactions.append("PHONE")
        return "[PHONE REMOVED]"

    out = phone_re.sub(_sub_phone, out)

    # Masked or spaced 10+ digit phone numbers or toll-free scam numbers like 1800-xxx-xxxx
    scam_toll_re = re.compile(r"\b(?:1800|1860)[\s\-]?\d{3,4}[\s\-]?\d{3,4}\b")
    out = scam_toll_re.sub(lambda _: (redactions.append("PHONE") or "[PHONE REMOVED]"), out)

    # 5. Card numbers / Aadhaar (12 digits grouped or ungrouped) / Bank account numbers (9-18 digits)
    aadhaar_card_re = re.compile(r"\b\d{4}[\s\-]\d{4}[\s\-]\d{4}(?:[\s\-]\d{4})?\b")
    out = aadhaar_card_re.sub(lambda _: (redactions.append("ID_OR_CARD") or "[ID/CARD REMOVED]"), out)

    # PAN & IFSC
    pan_re = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
    out = pan_re.sub(lambda _: (redactions.append("PAN") or "[PAN REMOVED]"), out)

    ifsc_re = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
    out = ifsc_re.sub(lambda _: (redactions.append("IFSC") or "[IFSC REMOVED]"), out)

    # Long account/reference numbers (9-18 continuous digits) unless preceded by currency sign
    acct_re = re.compile(r"(?<!₹)(?<!Rs\.)(?<!Rs )(?<!INR )\b\d{9,18}\b")

    def _sub_acct(m: re.Match[str]) -> str:
        val = m.group(0)
        if val in OFFICIAL_HELPLINES:
            return val
        redactions.append("ACCOUNT_NUMBER")
        return "[ACCOUNT REMOVED]"

    out = acct_re.sub(_sub_acct, out)

    # 6. Person names after common labels/salutations (English & Hindi)
    label_name_re = re.compile(
        r"\b(?P<prefix>(?:Dear|Hi|Hello|Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?|Name|Victim|Caller|Sender|From|Account\s*Holder|Customer\s*Name)\s*[:\-]?\s+)"
        r"(?P<name>[A-Z][a-z]{1,20}(?:\s+[A-Z][a-z]{1,20}){0,2})\b"
    )

    def _sub_label_name(m: re.Match[str]) -> str:
        name = m.group("name").strip()
        tokens = [t.lower().strip(".") for t in name.split()]
        if all(t in NAME_ALLOWLIST for t in tokens):
            return m.group(0)
        redactions.append("NAME")
        return f"{m.group('prefix')}[NAME REMOVED]"

    out = label_name_re.sub(_sub_label_name, out)

    # Hindi labelled names like "नाम: राजेश शर्मा" or "प्रिय अमित"
    hi_name_re = re.compile(
        r"(?P<prefix>(?:प्रिय|नाम|श्री|श्रीमती|प्रेषक|कॉलर)\s*[:\-]?\s+)"
        r"(?P<name>[\u0900-\u097F]{2,18}(?:\s+[\u0900-\u097F]{2,18})?)"
    )

    def _sub_hi_name(m: re.Match[str]) -> str:
        name = m.group("name").strip()
        hi_allow = {"महोदय", "महोदया", "ग्राहक", "मित्र", "नागरिक", "सर", "मैडम", "पुलिस", "बैंक"}
        if name.split()[0] in hi_allow:
            return m.group(0)
        redactions.append("NAME")
        return f"{m.group('prefix')}[NAME REMOVED]"

    out = hi_name_re.sub(_sub_hi_name, out)

    return SafetyReport(
        sanitized_text=out,
        redactions=redactions,
        defanged_urls=defanged,
    )


def _pixelate_region(img: Image.Image, box: Tuple[int, int, int, int], label: str) -> Image.Image:
    x1, y1, x2, y2 = box
    x1, y1 = max(0, int(x1)), max(0, int(y1))
    x2, y2 = min(img.width, int(x2)), min(img.height, int(y2))
    if x2 - x1 < 8 or y2 - y1 < 8:
        return img
    crop = img.crop((x1, y1, x2, y2))
    small = crop.resize((max(4, (x2 - x1) // 16), max(4, (y2 - y1) // 16)), Image.Resampling.NEAREST)
    pixelated = small.resize((x2 - x1, y2 - y1), Image.Resampling.NEAREST)
    blurred = pixelated.filter(ImageFilter.GaussianBlur(radius=6))
    img.paste(blurred, (x1, y1))

    draw = ImageDraw.Draw(img)
    draw.rectangle([x1, y1, x2, y2], outline="#D97706", width=4)
    badge_h = min(28, max(18, (y2 - y1) // 5))
    draw.rectangle([x1, y1, min(x2, x1 + 210), y1 + badge_h], fill="#111827")
    draw.text((x1 + 6, y1 + 4), label, fill="#FBBF24")
    return img


def sanitize_image_file(src_path: str, dst_path: str) -> Tuple[int, int]:
    """Blur any QR codes and faces in an uploaded image. Returns (qr_count, face_count)."""
    img = Image.open(src_path).convert("RGB")
    qr_count = 0
    face_count = 0

    try:
        import cv2
        import numpy as np

        arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

        # 1. QR code detection and blurring (multi + single + downscaled fallback)
        detector = cv2.QRCodeDetector()
        qr_boxes = []
        try:
            retval, _decoded, points, _ = detector.detectAndDecodeMulti(arr)
            if retval and points is not None:
                for pts in points:
                    qr_boxes.append(pts.reshape(-1, 2))
        except Exception:
            pass

        if not qr_boxes:
            try:
                ok, points = detector.detect(arr)
                if ok and points is not None:
                    qr_boxes.append(points.reshape(-1, 2))
            except Exception:
                pass

        if not qr_boxes and min(arr.shape[:2]) > 500:
            try:
                small = cv2.resize(arr, (arr.shape[1] // 2, arr.shape[0] // 2))
                ok, points = detector.detect(small)
                if ok and points is not None:
                    qr_boxes.append(points.reshape(-1, 2) * 2.0)
            except Exception:
                pass

        for pts in qr_boxes:
            xs = pts[:, 0]
            ys = pts[:, 1]
            pad = 16
            box = (int(xs.min()) - pad, int(ys.min()) - pad, int(xs.max()) + pad, int(ys.max()) + pad)
            img = _pixelate_region(img, box, "QR BLURRED (SAFETY)")
            qr_count += 1

        # 2. Face detection and blurring
        gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
        cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.exists(cascade_path):
            face_cascade = cv2.CascadeClassifier(cascade_path)
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(36, 36))
            for (x, y, w, h) in faces:
                pad = int(0.12 * max(w, h))
                img = _pixelate_region(img, (x - pad, y - pad, x + w + pad, y + h + pad), "FACE BLURRED")
                face_count += 1
    except ImportError:
        pass

    # 3. Blur any visible PII/URL text regions detected via OCR on the screenshot
    try:
        from rapidocr_onnxruntime import RapidOCR

        ocr_res, _ = RapidOCR()(src_path)
        if ocr_res:
            for item in ocr_res:
                if len(item) < 2:
                    continue
                pts, txt = item[0], str(item[1])
                rep = sanitize_text(txt)
                if rep.redactions or rep.defanged_urls:
                    xs = [p[0] for p in pts]
                    ys = [p[1] for p in pts]
                    box = (int(min(xs)) - 4, int(min(ys)) - 4, int(max(xs)) + 4, int(max(ys)) + 4)
                    img = _pixelate_region(img, box, "PII REDACTED")
    except Exception:
        pass

    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    img.save(dst_path, format="PNG", optimize=True)
    return qr_count, face_count
