#!/usr/bin/env python3
"""Build a licensed, branded 16:9 photo pack from Wikimedia Commons."""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images" / "photo-pack"
API = "https://commons.wikimedia.org/w/api.php"
BOT_HANDLE = "@spyfol_bot"
HEADERS = {"User-Agent": "SpyBotPhotoPack/1.0 (Telegram game project; asset attribution in manifest)"}
SIZE = (1280, 720)

CATEGORIES = {
    "public_places": ("Общественные места", "modern public square city plaza architecture people"),
    "food": ("Еда и рестораны", "restaurant dining room elegant restaurant interior"),
    "transport": ("Транспорт", "modern train station transport terminal"),
    "work": ("Работа", "modern office workspace desk office interior"),
    "entertainment": ("Развлечения", "theatre stage concert hall entertainment venue"),
    "education": ("Образование", "university lecture hall classroom interior"),
    "health": ("Здоровье", "modern hospital corridor medical interior"),
    "nature": ("Природа", "dramatic ocean coast forest landscape"),
    "travel": ("Путешествия", "luxury hotel travel destination architecture"),
    "services": ("Услуги", "modern civic service building reception interior"),
    "military": ("Военные объекты", "military naval base exterior wide view"),
    "special": ("Особые места", "science fiction research facility futuristic interior"),
}
LOCATIONS = {
    "airport": ("Аэропорт", "international airport terminal interior wide angle"),
    "train_station": ("Железнодорожный вокзал", "grand railway station platforms hall"),
    "subway": ("Станция метро", "modern underground metro station platform"),
    "school": ("Школа", "school classroom interior desks blackboard"),
    "university": ("Университет", "university campus historic academic building"),
    "hospital": ("Больница", "hospital corridor modern clinical interior"),
    "police_station": ("Полицейский участок", "police station reception interior"),
    "fire_station": ("Пожарная часть", "fire station fire engine garage"),
    "restaurant": ("Ресторан", "fine dining restaurant interior tables"),
    "cafe": ("Кафе", "cozy modern coffee shop interior"),
    "hotel": ("Отель", "luxury hotel lobby reception interior"),
    "beach": ("Пляж", "wide sandy beach ocean coastline"),
    "zoo": ("Зоопарк", "zoo habitat visitor walkway animals"),
    "cinema": ("Кинотеатр", "cinema auditorium seats movie screen"),
    "museum": ("Музей", "museum exhibition gallery interior"),
    "bank": ("Банк", "modern bank lobby interior counter"),
    "shopping_mall": ("Торговый центр", "large shopping mall atrium interior"),
    "gym": ("Спортзал", "modern gym fitness equipment interior"),
    "space_station": ("Космическая станция", "international space station interior module"),
    "military_base": ("Военная база", "military base hangar wide view"),
    "submarine": ("Подводная лодка", "submarine control room interior"),
    "circus": ("Цирк", "circus tent arena interior performance"),
    "prison": ("Тюрьма", "prison corridor cell block interior"),
    "cruise_ship": ("Круизный лайнер", "cruise ship deck ocean view"),
    "construction_site": ("Стройка", "large construction site cranes building"),
}
ALLOWED = {"CC0", "CC BY", "CC BY-SA", "Public domain", "Public Domain", "CC-zero"}

def plain(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("value", ""))
    return str(value or "")

def commons_candidates(query: str, excluded: set[str] | None = None) -> list[dict[str, Any]]:
    words = query.split()
    variants = [
        query,
        " ".join(words[:4]),
        " ".join(words[:3]),
        " ".join(words[-3:]),
        " ".join(words[:2]),
    ]
    excluded = excluded or set()
    seen_titles: set[str] = set()
    results: list[dict[str, Any]] = []
    for search in dict.fromkeys(variants):
        params = {
            "action": "query", "format": "json", "generator": "search",
            "gsrsearch": search, "gsrnamespace": 6,
            "gsrlimit": 30, "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": 1800,
        }
        response = requests.get(API, params=params, headers=HEADERS, timeout=45)
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", {})
        for page in pages.values():
            title = page.get("title", "")
            if title in seen_titles:
                continue
            seen_titles.add(title)
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            if not str(info.get("mime", "")).startswith("image/"):
                continue
            meta = info.get("extmetadata", {})
            license_name = plain(meta.get("LicenseShortName"))
            normalized = license_name.lower().replace("-", " ").strip()
            # Do not use non-commercial or no-derivatives licenses.
            if "nc" in normalized.split() or "nd" in normalized.split():
                continue
            if not (
                normalized.startswith("cc0")
                or normalized.startswith("cc zero")
                or normalized.startswith("cc by")
                or "public domain" in normalized
            ):
                continue
            url = info.get("url")
            if url and url not in excluded:
                results.append({
                    "title": title,
                    "url": url,
                    "download_url": info.get("thumburl") or url,
                    "description_url": info.get("descriptionurl", ""),
                    "license": license_name,
                    "license_url": plain(meta.get("LicenseUrl")),
                    "artist": plain(meta.get("Artist")),
                    "credit": plain(meta.get("Credit")),
                })
        if results:
            break
        time.sleep(0.2)
    return results

def download_image(url: str) -> bytes:
    # Route Commons through a public image proxy first; GitHub runner IPs can
    # receive Wikimedia upload-host 429 responses during bulk photo builds.
    from urllib.parse import quote, urlsplit, urlunsplit
    parts = urlsplit(url)
    clean_url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    proxy_url = "https://images.weserv.nl/?url=" + quote(clean_url, safe="") + "&w=1800&output=jpg"
    last_error: Exception | None = None
    for candidate in (proxy_url, clean_url):
        for attempt in range(4):
            try:
                response = requests.get(candidate, headers=HEADERS, timeout=90)
                if response.status_code == 429 or response.status_code >= 500:
                    time.sleep(min(2 ** attempt, 12))
                    continue
                response.raise_for_status()
                return response.content
            except requests.RequestException as exc:
                last_error = exc
                time.sleep(min(2 ** attempt, 12))
    if last_error:
        raise last_error
    raise RuntimeError("Unable to download Wikimedia image through proxy or source")

def load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()

def process_image(raw: bytes, label: str) -> Image.Image:
    from io import BytesIO
    image = Image.open(BytesIO(raw)).convert("RGB")
    image = ImageOps.fit(image, SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.48))
    gray = ImageOps.grayscale(image)
    # Noir base with cool shadows and warm practical highlights.
    image = ImageOps.colorize(gray, black="#101923", white="#e8e5dc", blackpoint=8, whitepoint=245)
    warm = ImageOps.colorize(gray, black="#17202a", white="#e0b66d", blackpoint=100, whitepoint=255)
    mask = ImageOps.invert(gray).point(lambda p: max(0, min(105, int((p - 120) * 0.78))))
    image = Image.composite(warm, image, mask)
    image = ImageEnhance.Contrast(image).enhance(1.13)
    image = ImageEnhance.Color(image).enhance(0.82)

    overlay = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(25)
    text = BOT_HANDLE
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = 42, SIZE[1] - th - 50
    draw.rounded_rectangle((x - 17, y - 11, x + tw + 18, y + th + 13), radius=12, fill=(8, 14, 21, 180), outline=(222, 174, 87, 190), width=1)
    draw.rounded_rectangle((x - 17, y - 11, x - 11, y + th + 13), radius=3, fill=(222, 174, 87, 255))
    draw.text((x, y - 1), text, font=font, fill=(246, 242, 230, 245), stroke_width=0)
    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")

def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    used: set[str] = set()
    manifest: dict[str, Any] = {"generated_by": "tools/build_photo_pack.py", "style": "noir, cool blue shadows, warm amber practical lights", "aspect_ratio": "16:9", "watermark": BOT_HANDLE, "assets": {}}
    tasks = [("main_cover.jpg", "Главный экран", "noir detective office dark desk lamp cinematic interior")]
    tasks += [(f"categories/{key}.jpg", title, query) for key, (title, query) in CATEGORIES.items()]
    tasks += [(f"locations/{key}.jpg", title, query) for key, (title, query) in LOCATIONS.items()]

    for index, (relative, title, query) in enumerate(tasks, 1):
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            target.unlink()
        if relative == "main_cover.jpg" and (ROOT / "assets" / "images" / "main_cover.webp").is_file():
            selected = {
                "title": "Existing Spy Bot project cover",
                "description_url": "",
                "license": "Existing project asset",
                "license_url": "",
                "artist": "",
                "credit": "Existing repository asset",
            }
            raw_image = (ROOT / "assets" / "images" / "main_cover.webp").read_bytes()
        else:
            candidates = commons_candidates(query, used)
            selected = next((item for item in candidates if item["url"] not in used), None)
            if not selected:
                raise RuntimeError(f"No unused commercially reusable Commons image found for {relative} ({query})")
            raw_image = download_image(selected.get("download_url") or selected["url"])
            used.add(selected["url"])
        if len(raw_image) < 2_000:
            raise RuntimeError(f"Image unexpectedly small for {relative}")
        processed = process_image(raw_image, title)
        processed.save(target, "JPEG", quality=84, optimize=True, progressive=True)
        manifest["assets"][relative] = {
            "title": title,
            "source_title": selected["title"],
            "source_url": selected["description_url"],
            "license": selected["license"],
            "license_url": selected["license_url"],
            "artist": selected["artist"],
            "credit": selected["credit"],
            "width": SIZE[0],
            "height": SIZE[1],
        }
        print(f"[{index}/{len(tasks)}] {relative} <- {selected['title']} ({selected['license']})")
        time.sleep(0.15)

    (OUT / "ATTRIBUTION.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Built {len(tasks)} distinct images in {OUT}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"PHOTO PACK FAILED: {exc}", file=sys.stderr)
        raise
