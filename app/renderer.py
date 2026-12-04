"""Headless Chromium HTML/CSS renderer for Carousel slides and Phone/A4/B&W Posters.

Uses installed Chrome/Edge with HarfBuzz + Windows Nirmala UI for flawless Indic script shaping
(Devanagari, Tamil, Telugu, Marathi, Bengali, English), then quantizes PNGs for fast mobile loading.
"""

from __future__ import annotations

import html
import json
import os
from typing import Dict, List, Optional

from PIL import Image
from playwright.sync_api import sync_playwright

from app.analyzer import AnalysisResult

BROWSER_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_browser_executable() -> Optional[str]:
    for path in BROWSER_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def _optimize_png(path: str, grayscale: bool = False, colors: int = 192) -> None:
    """Quantize PNG to keep file sizes small for cheap phones while staying razor sharp."""
    img = Image.open(path)
    if grayscale:
        gray = img.convert("L")
        gray.save(path, format="PNG", optimize=True)
        return
    rgb = img.convert("RGB")
    quant = rgb.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    quant.save(path, format="PNG", optimize=True)


def get_svg_illustration(icon_name: str, monochrome: bool = False) -> str:
    """Return original vector SVG illustrations (no real logos, no real faces)."""
    primary = "#111827" if monochrome else "#0F172A"
    accent = "#111827" if monochrome else "#D97706"
    warn = "#000000" if monochrome else "#B91C1C"
    safe = "#111827" if monochrome else "#1D4ED8"
    bg_soft = "#F3F4F6" if monochrome else "#FEF3C7"
    bg_blue = "#E5E7EB" if monochrome else "#DBEAFE"

    svgs: Dict[str, str] = {
        "video_police": f'''
        <svg viewBox="0 0 180 140" width="180" height="140" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="42" y="10" width="96" height="120" rx="16" fill="{bg_soft}" stroke="{primary}" stroke-width="5"/>
          <rect x="52" y="24" width="76" height="82" rx="8" fill="#FFFFFF" stroke="{primary}" stroke-width="3"/>
          <circle cx="90" cy="54" r="14" fill="{primary}"/>
          <path d="M66 94 C66 77 114 77 114 94" fill="{primary}"/>
          <circle cx="138" cy="30" r="22" fill="{warn}" stroke="#FFFFFF" stroke-width="4"/>
          <path d="M129 21 L147 39 M147 21 L129 39" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round"/>
        </svg>''',
        "qr_trap": f'''
        <svg viewBox="0 0 180 140" width="180" height="140" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="35" y="14" width="110" height="110" rx="14" fill="#FFFFFF" stroke="{primary}" stroke-width="5"/>
          <rect x="50" y="29" width="28" height="28" fill="none" stroke="{primary}" stroke-width="6"/>
          <rect x="58" y="37" width="12" height="12" fill="{primary}"/>
          <rect x="102" y="29" width="28" height="28" fill="none" stroke="{primary}" stroke-width="6"/>
          <rect x="110" y="37" width="12" height="12" fill="{primary}"/>
          <rect x="50" y="81" width="28" height="28" fill="none" stroke="{primary}" stroke-width="6"/>
          <rect x="58" y="89" width="12" height="12" fill="{primary}"/>
          <rect x="96" y="76" width="34" height="34" rx="6" fill="{bg_soft}" stroke="{accent}" stroke-width="3" stroke-dasharray="5 3"/>
          <polygon points="90,34 114,76 66,76" fill="{accent}" stroke="#FFFFFF" stroke-width="3"/>
          <text x="90" y="68" text-anchor="middle" font-size="26" font-weight="900" fill="#FFFFFF">!</text>
        </svg>''',
        "apk_shield": f'''
        <svg viewBox="0 0 180 140" width="180" height="140" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="44" y="12" width="92" height="116" rx="14" fill="{bg_soft}" stroke="{primary}" stroke-width="5"/>
          <rect x="56" y="28" width="68" height="72" rx="8" fill="#FFFFFF" stroke="{primary}" stroke-width="3"/>
          <text x="90" y="62" text-anchor="middle" font-size="22" font-weight="900" fill="{warn}">.APK</text>
          <path d="M68 78 H112" stroke="{warn}" stroke-width="4" stroke-dasharray="6 4"/>
          <polygon points="138,14 166,64 110,64" fill="{accent}" stroke="#FFFFFF" stroke-width="3"/>
          <text x="138" y="56" text-anchor="middle" font-size="26" font-weight="900" fill="#FFFFFF">!</text>
        </svg>''',
        "briefcase_trap": f'''
        <svg viewBox="0 0 180 140" width="180" height="140" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="30" y="38" width="120" height="82" rx="12" fill="{bg_soft}" stroke="{primary}" stroke-width="5"/>
          <path d="M68 38 V22 H112 V38" fill="none" stroke="{primary}" stroke-width="5"/>
          <text x="90" y="88" text-anchor="middle" font-size="34" font-weight="900" fill="{primary}">₹ ?</text>
          <circle cx="144" cy="36" r="22" fill="{warn}" stroke="#FFFFFF" stroke-width="4"/>
          <path d="M135 27 L153 45 M153 27 L135 45" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round"/>
        </svg>''',
        "package_alert": f'''
        <svg viewBox="0 0 180 140" width="180" height="140" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="34" y="34" width="112" height="86" rx="10" fill="{bg_soft}" stroke="{primary}" stroke-width="5"/>
          <path d="M34 62 H146 M90 34 V120" stroke="{primary}" stroke-width="4"/>
          <polygon points="140,12 168,62 112,62" fill="{accent}" stroke="#FFFFFF" stroke-width="3"/>
          <text x="140" y="54" text-anchor="middle" font-size="26" font-weight="900" fill="#FFFFFF">!</text>
        </svg>''',
        "chart_trap": f'''
        <svg viewBox="0 0 180 140" width="180" height="140" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="28" y="18" width="124" height="104" rx="12" fill="#FFFFFF" stroke="{primary}" stroke-width="5"/>
          <polyline points="42,98 72,72 96,80 128,36" fill="none" stroke="{accent}" stroke-width="6" stroke-linecap="round"/>
          <polyline points="128,36 138,106" fill="none" stroke="{warn}" stroke-width="6" stroke-dasharray="6 4"/>
          <circle cx="138" cy="36" r="18" fill="{warn}"/>
          <text x="138" y="43" text-anchor="middle" font-size="22" font-weight="900" fill="#FFFFFF">!</text>
        </svg>''',
        "shield_help": f'''
        <svg viewBox="0 0 180 140" width="180" height="140" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <path d="M90 12 L148 34 V72 C148 104 122 124 90 132 C58 124 32 104 32 72 V34 Z"
                fill="{bg_blue}" stroke="{safe}" stroke-width="6"/>
          <polyline points="62,74 82,94 120,52" fill="none" stroke="{safe}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>''',
    }
    return svgs.get(icon_name, svgs["apk_shield"])


def _base_css() -> str:
    return """
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Nirmala UI', 'Noto Sans Devanagari', 'Noto Sans Tamil', 'Noto Sans Telugu', 'Noto Sans Bengali', 'Segoe UI', Arial, sans-serif;
      -webkit-font-smoothing: antialiased;
      text-rendering: optimizeLegibility;
      background: #FFFDF7;
      color: #0F172A;
    }
    .brand-pill {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 10px 20px;
      border-radius: 999px;
      background: #0F172A;
      color: #FFFFFF;
      font-weight: 800;
      letter-spacing: 0.4px;
    }
    .brand-dot {
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: #F59E0B;
      display: inline-block;
    }
    """


def _build_carousel_slide_html(
    analysis: AnalysisResult,
    slide_text: str,
    index: int,
    total: int,
) -> str:
    is_first = index == 0
    is_last = index >= total - 2 and ("1930" in slide_text or index == total - 1)
    is_official = "1930" in slide_text or "cybercrime" in slide_text

    if is_first:
        bg = "#111827"
        fg = "#FFFFFF"
        card_bg = "#1E293B"
        border_col = "#F59E0B"
        badge_bg = "#F59E0B"
        badge_fg = "#111827"
        badge_text = f"▲ {analysis.ui['scam_alert']}"
        svg = get_svg_illustration(analysis.icon)
    elif is_official or is_last:
        bg = "#EFF6FF"
        fg = "#0F172A"
        card_bg = "#FFFFFF"
        border_col = "#1D4ED8"
        badge_bg = "#1D4ED8"
        badge_fg = "#FFFFFF"
        badge_text = f"✔ {analysis.ui['what_to_do']}"
        svg = get_svg_illustration("shield_help")
    else:
        bg = "#FFFBEB"
        fg = "#0F172A"
        card_bg = "#FFFFFF"
        border_col = "#D97706"
        badge_bg = "#FEF3C7"
        badge_fg = "#92400E"
        badge_text = f"! {analysis.scam_type}"
        svg = get_svg_illustration(analysis.icon)

    safe_slide = html.escape(slide_text)
    safe_badge = html.escape(badge_text)
    safe_aud = html.escape(analysis.audience_label)
    safe_lang = html.escape(analysis.language_name)

    return f"""<!DOCTYPE html>
<html lang="{html.escape(analysis.language)}">
<head>
<meta charset="utf-8" />
<style>
{_base_css()}
body {{
  width: 1080px;
  height: 1350px;
  background: {bg};
  color: {fg};
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 56px;
  border: 18px solid {border_col};
}}
.top-bar {{
  display: flex;
  justify-content: space-between;
  align-items: center;
}}
.slide-num {{
  font-size: 32px;
  font-weight: 800;
  padding: 10px 24px;
  border-radius: 999px;
  background: {card_bg};
  color: {fg};
  border: 3px solid {border_col};
}}
.main-card {{
  background: {card_bg};
  border: 6px solid {border_col};
  border-radius: 36px;
  padding: 54px 52px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 38px;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.12);
}}
.kicker {{
  display: inline-block;
  padding: 14px 30px;
  border-radius: 999px;
  background: {badge_bg};
  color: {badge_fg};
  font-size: 30px;
  font-weight: 800;
  border: 3px solid {border_col};
}}
.slide-text {{
  font-size: 64px;
  line-height: 1.32;
  font-weight: 900;
  color: {fg};
  word-break: break-word;
}}
.footer {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 26px;
  font-weight: 700;
}}
.meta-tag {{
  opacity: 0.88;
}}
</style>
</head>
<body>
  <div class="top-bar">
    <div class="brand-pill" style="font-size: 26px;"><span class="brand-dot"></span>SatarkAI • EnfoldAI</div>
    <div class="slide-num">{index + 1} / {total}</div>
  </div>
  <div class="main-card">
    <div class="kicker">{safe_badge}</div>
    <div>{svg}</div>
    <div class="slide-text">{safe_slide}</div>
  </div>
  <div class="footer">
    <span class="meta-tag">{safe_aud} • {safe_lang}</span>
    <span class="meta-tag">1930 • cybercrime.gov.in</span>
  </div>
</body>
</html>"""


def _build_poster_html(
    analysis: AnalysisResult,
    *,
    width: int,
    height: int,
    monochrome: bool = False,
) -> str:
    scale = width / 1080.0
    pad = int(42 * scale)
    border_w = int(14 * scale)

    bg = "#FFFFFF" if monochrome else "#FFFDF7"
    header_bg = "#000000" if monochrome else "#0F172A"
    header_fg = "#FFFFFF"
    accent = "#000000" if monochrome else "#D97706"
    warn_bg = "#F3F4F6" if monochrome else "#FEF3C7"
    safe_bg = "#111827" if monochrome else "#1E3A8A"
    safe_fg = "#FFFFFF"
    card_border = "#000000" if monochrome else "#0F172A"

    svg = get_svg_illustration(analysis.icon, monochrome=monochrome)
    signs_html = "".join(
        f"""
        <div class="sign-row">
          <div class="sign-badge">!</div>
          <div class="sign-text">{html.escape(sign)}</div>
        </div>
        """
        for sign in analysis.warning_signs[:3]
    )

    return f"""<!DOCTYPE html>
<html lang="{html.escape(analysis.language)}">
<head>
<meta charset="utf-8" />
<style>
{_base_css()}
body {{
  width: {width}px;
  height: {height}px;
  background: {bg};
  color: #0F172A;
  padding: {pad}px;
  border: {border_w}px solid {card_border};
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: {int(22 * scale)}px;
}}
.header {{
  background: {header_bg};
  color: {header_fg};
  border-radius: {int(24 * scale)}px;
  padding: {int(28 * scale)}px {int(32 * scale)}px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: {int(20 * scale)}px;
}}
.alert-kicker {{
  font-size: {int(26 * scale)}px;
  font-weight: 800;
  letter-spacing: 0.8px;
  color: {"#FFFFFF" if monochrome else "#FBBF24"};
  margin-bottom: {int(8 * scale)}px;
}}
.scam-title {{
  font-size: {int(46 * scale)}px;
  line-height: 1.2;
  font-weight: 900;
}}
.hero {{
  background: {warn_bg};
  border: {int(5 * scale)}px dashed {accent};
  border-radius: {int(24 * scale)}px;
  padding: {int(24 * scale)}px {int(28 * scale)}px;
  display: flex;
  align-items: center;
  gap: {int(26 * scale)}px;
}}
.hero-svg svg {{
  width: {int(155 * scale)}px;
  height: {int(120 * scale)}px;
}}
.hook-text {{
  font-size: {int(40 * scale)}px;
  line-height: 1.25;
  font-weight: 900;
  color: #000000;
}}
.target-pill {{
  margin-top: {int(10 * scale)}px;
  font-size: {int(24 * scale)}px;
  font-weight: 700;
  color: #1F2937;
}}
.signs-section {{
  display: flex;
  flex-direction: column;
  gap: {int(14 * scale)}px;
}}
.section-label {{
  font-size: {int(26 * scale)}px;
  font-weight: 900;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}}
.sign-row {{
  display: flex;
  align-items: center;
  gap: {int(18 * scale)}px;
  background: #FFFFFF;
  border: {int(4 * scale)}px solid {card_border};
  border-radius: {int(18 * scale)}px;
  padding: {int(16 * scale)}px {int(22 * scale)}px;
}}
.sign-badge {{
  min-width: {int(48 * scale)}px;
  height: {int(48 * scale)}px;
  border-radius: 50%;
  background: {accent};
  color: #FFFFFF;
  font-size: {int(30 * scale)}px;
  font-weight: 900;
  display: flex;
  align-items: center;
  justify-content: center;
}}
.sign-text {{
  font-size: {int(30 * scale)}px;
  line-height: 1.28;
  font-weight: 800;
}}
.official-box {{
  background: {safe_bg};
  color: {safe_fg};
  border-radius: {int(24 * scale)}px;
  padding: {int(26 * scale)}px {int(30 * scale)}px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: {int(20 * scale)}px;
}}
.helpline-big {{
  font-size: {int(58 * scale)}px;
  font-weight: 900;
  line-height: 1.05;
  color: {"#FFFFFF" if monochrome else "#FDE047"};
}}
.official-text {{
  font-size: {int(26 * scale)}px;
  line-height: 1.3;
  font-weight: 700;
}}
.bottom-strip {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: {int(22 * scale)}px;
  font-weight: 800;
}}
</style>
</head>
<body>
  <div class="header">
    <div>
      <div class="alert-kicker">▲ {html.escape(analysis.ui['scam_alert'])}</div>
      <div class="scam-title">{html.escape(analysis.scam_type)}</div>
    </div>
    <div class="brand-pill" style="font-size:{int(22 * scale)}px; padding:{int(10 * scale)}px {int(20 * scale)}px; background:#FFFFFF; color:#0F172A;">
      <span class="brand-dot" style="width:{int(14 * scale)}px;height:{int(14 * scale)}px;background:{accent};"></span>SatarkAI • EnfoldAI
    </div>
  </div>

  <div class="hero">
    <div class="hero-svg">{svg}</div>
    <div>
      <div class="hook-text">{html.escape(analysis.hook)}</div>
      <div class="target-pill">{html.escape(analysis.ui['who_targeted'])}: {html.escape(analysis.targets)}</div>
    </div>
  </div>

  <div class="signs-section">
    <div class="section-label">▲ {html.escape(analysis.ui['warning_signs'])}</div>
    {signs_html}
  </div>

  <div class="official-box">
    <div>
      <div style="font-size:{int(22 * scale)}px; font-weight:800; opacity:0.9;">✔ {html.escape(analysis.ui['what_to_do'])}</div>
      <div class="helpline-big">1930</div>
    </div>
    <div class="official-text">{html.escape(analysis.what_to_do)}</div>
  </div>

  <div class="bottom-strip">
    <span>{html.escape(analysis.ui['brand_tagline'])}</span>
    <span>{html.escape(analysis.audience_label)} • {html.escape(analysis.language_name)}</span>
  </div>
</body>
</html>"""


def render_carousel_and_posters(analysis: AnalysisResult, output_dir: str) -> Dict:
    """Render all Carousel slides (PNG + PDF) and Static Posters (Phone, A4, B&W + PDF)."""
    carousel_dir = os.path.join(output_dir, "carousel")
    poster_dir = os.path.join(output_dir, "poster")
    os.makedirs(carousel_dir, exist_ok=True)
    os.makedirs(poster_dir, exist_ok=True)

    exe_path = find_browser_executable()
    slide_paths: List[str] = []
    alt_texts: List[Dict[str, str]] = []

    with sync_playwright() as p:
        launch_kwargs: Dict = {"headless": True}
        if exe_path:
            launch_kwargs["executable_path"] = exe_path
        elif os.name != "nt":
            launch_kwargs["args"] = ["--no-sandbox", "--disable-dev-shm-usage"]
        browser = p.chromium.launch(**launch_kwargs)

        try:
            # 1. Render Carousel slides (1080x1350)
            page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
            total = len(analysis.carousel_slides)
            for idx, slide_text in enumerate(analysis.carousel_slides):
                slide_html = _build_carousel_slide_html(analysis, slide_text, idx, total)
                page.set_content(slide_html, wait_until="load")
                out_png = os.path.join(carousel_dir, f"slide_{idx + 1:02d}.png")
                page.screenshot(path=out_png, type="png")
                _optimize_png(out_png, colors=160)
                slide_paths.append(out_png)
                alt_texts.append(
                    {
                        "file": os.path.basename(out_png),
                        "alt_text": f"SatarkAI (EnfoldAI) {analysis.scam_type} slide {idx + 1} of {total}: {slide_text}",
                        "word_count": len(slide_text.split()),
                    }
                )
            page.close()

            # 2. Render Phone Static Poster (1080x1350)
            page_phone = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
            page_phone.set_content(
                _build_poster_html(analysis, width=1080, height=1350, monochrome=False),
                wait_until="load",
            )
            poster_phone_path = os.path.join(poster_dir, "poster_phone.png")
            page_phone.screenshot(path=poster_phone_path, type="png")
            _optimize_png(poster_phone_path, colors=192)
            page_phone.close()

            # 3. Render A4 Print Poster (2480x3508 @ 300 DPI)
            page_a4 = browser.new_page(viewport={"width": 2480, "height": 3508}, device_scale_factor=1)
            page_a4.set_content(
                _build_poster_html(analysis, width=2480, height=3508, monochrome=False),
                wait_until="load",
            )
            poster_a4_path = os.path.join(poster_dir, "poster_a4.png")
            page_a4.screenshot(path=poster_a4_path, type="png")
            _optimize_png(poster_a4_path, colors=192)
            page_a4.close()

            # 4. Render Black & White Shop-Print Poster (2480x3508 high-contrast monochrome)
            page_bw = browser.new_page(viewport={"width": 2480, "height": 3508}, device_scale_factor=1)
            page_bw.set_content(
                _build_poster_html(analysis, width=2480, height=3508, monochrome=True),
                wait_until="load",
            )
            poster_bw_path = os.path.join(poster_dir, "poster_a4_bw.png")
            page_bw.screenshot(path=poster_bw_path, type="png")
            _optimize_png(poster_bw_path, grayscale=True)
            page_bw.close()
        finally:
            browser.close()

    # Build multi-page Carousel PDF
    carousel_pdf_path = os.path.join(carousel_dir, "carousel.pdf")
    if slide_paths:
        pil_slides = [Image.open(sp).convert("RGB") for sp in slide_paths]
        pil_slides[0].save(carousel_pdf_path, save_all=True, append_images=pil_slides[1:], resolution=150.0)

    # Build A4 Print PDF
    poster_a4_pdf_path = os.path.join(poster_dir, "poster_a4.pdf")
    Image.open(poster_a4_path).convert("RGB").save(poster_a4_pdf_path, resolution=300.0)

    # Save accessibility alt text files
    alt_json_path = os.path.join(carousel_dir, "alt_text.json")
    with open(alt_json_path, "w", encoding="utf-8") as f:
        json.dump(alt_texts, f, ensure_ascii=False, indent=2)

    poster_alt_path = os.path.join(poster_dir, "alt_text.txt")
    poster_alt = (
        f"SatarkAI (EnfoldAI) Scam Awareness Poster ({analysis.language_name}, {analysis.audience_label}). "
        f"Title: {analysis.scam_type}. Hook: {analysis.hook}. "
        f"Targets: {analysis.targets}. "
        f"Warning signs: {'; '.join(analysis.warning_signs)}. "
        f"Official help: {analysis.what_to_do}"
    )
    with open(poster_alt_path, "w", encoding="utf-8") as f:
        f.write(poster_alt)

    return {
        "carousel_slides": slide_paths,
        "carousel_pdf": carousel_pdf_path,
        "carousel_alt_json": alt_json_path,
        "poster_phone": poster_phone_path,
        "poster_a4": poster_a4_path,
        "poster_a4_bw": poster_bw_path,
        "poster_a4_pdf": poster_a4_pdf_path,
        "poster_alt_txt": poster_alt_path,
        "alt_texts": alt_texts,
        "poster_alt": poster_alt,
    }
