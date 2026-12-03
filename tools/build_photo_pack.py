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
BOT_HANDLE = "@spyfol_bot"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SpyBotPhotoPack/1.0; +https://github.com/savvcek-cm/spy_bot)"}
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

def plain(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("value", ""))
    return str(value or "")

PHOTO_PAGES = {
    "categories/public_places.jpg": "https://unsplash.com/photos/city-plaza-view-from-modern-building-mwtSaJo53u0",
    "categories/food.jpg": "https://unsplash.com/photos/restaurant-dining-room-with-tables-and-chairs-4OcwZ7SwsJI",
    "categories/transport.jpg": "https://unsplash.com/photos/a-train-station-with-a-train-on-the-platform-VfNNv87c-vA",
    "categories/work.jpg": "https://unsplash.com/photos/a-construction-site-with-a-crane-and-a-building-under-construction-0fhmdWA7siI",
    "categories/entertainment.jpg": "https://unsplash.com/photos/cinema-lobby-with-warm-lighting-wc5WvT9sOc0",
    "categories/education.jpg": "https://unsplash.com/photos/empty-lecture-hall-with-chairs-and-projector-tGgGGYrbwTk",
    "categories/health.jpg": "https://unsplash.com/photos/empty-hospital-corridor-with-benches-and-doors-Pk-KuizxQv8",
    "categories/nature.jpg": "https://unsplash.com/photos/a-sandy-beach-next-to-a-forest-covered-hillside-ciqHKRUwIYo",
    "categories/travel.jpg": "https://unsplash.com/photos/a-group-of-people-walking-around-a-terminal-p8UZhYoYKSY",
    "categories/services.jpg": "https://unsplash.com/photos/fire-trucks-parked-in-a-station-garage-BhkTYawej9A",
    "categories/military.jpg": "https://unsplash.com/photos/aerial-view-of-military-barracks-and-sports-field-TLlHZjgFOxA",
    "categories/special.jpg": "https://unsplash.com/photos/a-view-of-the-inside-of-a-space-station-2jltCHzJqEo",
    "locations/airport.jpg": "https://unsplash.com/photos/modern-airport-terminal-interior-with-signage-41hSF3FjUOc",
    "locations/train_station.jpg": "https://unsplash.com/photos/train-station-interior-with-tracks-platforms-and-a-blue-train-XVl0RrGWwgI",
    "locations/subway.jpg": "https://unsplash.com/photos/a-train-station-with-a-person-standing-on-the-platform-IChQVwrY2cg",
    "locations/school.jpg": "https://unsplash.com/photos/a-person-stands-in-a-long-empty-hallway-w7ZNYP5btHE",
    "locations/university.jpg": "https://unsplash.com/photos/construction-site-with-crane-and-building-structures-19qZndwJMME",
    "locations/hospital.jpg": "https://unsplash.com/photos/well-lit-hospital-hallway-with-doors-at-the-end-of-the-corridor-jhSkpyCwJI0",
    "locations/police_station.jpg": "https://unsplash.com/photos/people-standing-outside-a-police-station-building-3rx2-APuDeQ",
    "locations/fire_station.jpg": "https://unsplash.com/photos/fire-trucks-are-parked-in-a-fire-station-1mDxMPysV_w",
    "locations/restaurant.jpg": "https://unsplash.com/photos/restaurant-dining-room-with-large-windows-overlooking-city-LbGN0D-5mog",
    "locations/cafe.jpg": "https://unsplash.com/photos/interior-space-seen-through-glass-with-reflections-and-spherical-lights-MA9HYFBBhik",
    "locations/hotel.jpg": "https://unsplash.com/photos/a-restaurant-with-tables-and-chairs-7hUS_IyOjFQ",
    "locations/beach.jpg": "https://unsplash.com/photos/rocky-coastline-meets-lush-green-forest-and-blue-ocean-pwdKhMRzkCw",
    "locations/zoo.jpg": "https://unsplash.com/photos/a-giraffe-stands-in-a-zoo-enclosure-089Y_IYBDCk",
    "locations/cinema.jpg": "https://unsplash.com/photos/empty-red-velvet-seats-in-a-classic-cinema-hall-4AdsJ1b2rXQ",
    "locations/museum.jpg": "https://unsplash.com/photos/view-through-glass-floor-to-museum-exhibits-below-T4WVCv9Z8qc",
    "locations/bank.jpg": "https://unsplash.com/photos/modern-bank-entrance-with-glass-doors-and-signage-2SRIOBZLuvc",
    "locations/shopping_mall.jpg": "https://unsplash.com/photos/interior-of-a-modern-shopping-mall-with-escalators-and-shops-brqQcWhP7UI",
    "locations/gym.jpg": "https://unsplash.com/photos/gym-interior-with-exercise-machines-MLVnEb4OtZo",
    "locations/space_station.jpg": "https://unsplash.com/photos/a-view-of-a-space-station-from-inside-a-space-station-OGXTwJHDkhg",
    "locations/military_base.jpg": "https://unsplash.com/photos/military-aircraft-and-a-drone-hang-in-display-2O9vin7JwMY",
    "locations/submarine.jpg": "https://unsplash.com/photos/interior-view-of-a-submarines-narrow-corridor-KqEYeN-AtSU",
    "locations/circus.jpg": "https://unsplash.com/photos/a-large-circus-tent-with-lights-around-it-4GiRohKfs3w",
    "locations/prison.jpg": "https://unsplash.com/photos/a-dark-hallway-in-a-prison-with-cells-z_9dDo19gd4",
    "locations/cruise_ship.jpg": "https://unsplash.com/photos/person-swimming-in-ocean-with-cruise-ship-in-distance-_mHYhhkbPXA",
    "locations/construction_site.jpg": "https://unsplash.com/photos/a-construction-site-with-cranes-and-a-building-under-construction-jmWFNK7ZvbY",
}


PHOTO_IMAGES = {
    "categories/public_places.jpg": "https://images.unsplash.com/photo-1793182819388-ee7d2f0a18a4?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/food.jpg": "https://images.unsplash.com/photo-1765021097487-6da56c1ce412?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/transport.jpg": "https://images.unsplash.com/photo-1730916336986-f9d9fdccce82?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/work.jpg": "https://images.unsplash.com/photo-1722685652461-df410191410f?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/entertainment.jpg": "https://images.unsplash.com/photo-1792651431334-df768399d66f?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/education.jpg": "https://images.unsplash.com/photo-1772431176124-d0e3d2a78aed?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/health.jpg": "https://images.unsplash.com/photo-1777269749032-d8d458ae594d?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/nature.jpg": "https://images.unsplash.com/photo-1710018513942-03b3c41c89dd?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/travel.jpg": "https://images.unsplash.com/photo-1722952742691-00110e8898a6?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/services.jpg": "https://images.unsplash.com/photo-1774786679800-d83a76cd27fb?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/military.jpg": "https://images.unsplash.com/photo-1767022086667-3e3f1e0fcaf3?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "categories/special.jpg": "https://images.unsplash.com/photo-1703994643772-8bbbd8590c4c?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/airport.jpg": "https://images.unsplash.com/photo-1744659960424-76551077fe5a?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/train_station.jpg": "https://images.unsplash.com/photo-1784400577989-5590c5cf5b27?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/subway.jpg": "https://images.unsplash.com/photo-1646419688108-7dffbb2c6264?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/school.jpg": "https://images.unsplash.com/photo-1769488718464-882e6c1adfd9?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/university.jpg": "https://images.unsplash.com/photo-1769284022654-66c6b07dae78?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/hospital.jpg": "https://images.unsplash.com/photo-1755995083683-50d08cd83d09?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/police_station.jpg": "https://images.unsplash.com/photo-1767678928521-4912e0dab6f1?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/fire_station.jpg": "https://images.unsplash.com/photo-1744770194336-9ea55bb36e57?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/restaurant.jpg": "https://images.unsplash.com/photo-1772737869619-ad11a6f1121d?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/cafe.jpg": "https://images.unsplash.com/photo-1780533861393-e182a8c82b39?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/hotel.jpg": "https://images.unsplash.com/photo-1650611220093-d6bffd7f72ee?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/beach.jpg": "https://images.unsplash.com/photo-1769966603317-2e34fcd74f3a?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/zoo.jpg": "https://images.unsplash.com/photo-1666102937747-e0cced84a519?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/cinema.jpg": "https://images.unsplash.com/photo-1780147344191-49c92a340e50?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/museum.jpg": "https://images.unsplash.com/photo-1770910195343-5fd64cc284de?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/bank.jpg": "https://images.unsplash.com/photo-1760243875440-3556238664d6?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/shopping_mall.jpg": "https://images.unsplash.com/photo-1772760224872-db7c8f49404a?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/gym.jpg": "https://images.unsplash.com/photo-1790094181319-a1519b346648?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/space_station.jpg": "https://images.unsplash.com/photo-1710267224190-39b059315983?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/military_base.jpg": "https://images.unsplash.com/photo-1749745862035-e96767cd89e1?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/submarine.jpg": "https://images.unsplash.com/photo-1742163961842-393a43f4ea40?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/circus.jpg": "https://images.unsplash.com/photo-1678270852355-7f2bbbe8811e?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/prison.jpg": "https://images.unsplash.com/photo-1769527820210-dc8ef293f85b?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/cruise_ship.jpg": "https://images.unsplash.com/photo-1757465184767-a189e18cba45?auto=format&fit=crop&fm=jpg&q=85&w=2200",
    "locations/construction_site.jpg": "https://images.unsplash.com/photo-1659427921734-d4590f1e099f?auto=format&fit=crop&fm=jpg&q=85&w=2200",
}

def download_image(url: str) -> bytes:
    last_error: Exception | None = None
    for attempt in range(5):
        try:
            response = requests.get(url, headers=HEADERS, timeout=90)
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(min(2 ** attempt, 16))
                continue
            response.raise_for_status()
            return response.content
        except requests.RequestException as exc:
            last_error = exc
            time.sleep(min(2 ** attempt, 16))
    if last_error:
        raise last_error
    raise RuntimeError("Unable to download Unsplash image")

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
            source_page = PHOTO_PAGES.get(relative)
            if not source_page:
                raise RuntimeError(f"No Unsplash source page configured for {relative}")
            image_url = PHOTO_IMAGES.get(relative)
            if not image_url:
                raise RuntimeError(f"No Unsplash CDN image configured for {relative}")
            raw_image = download_image(image_url)
            selected = {
                "title": title,
                "description_url": source_page,
                "license": "Unsplash License",
                "license_url": "https://unsplash.com/license",
                "artist": "",
                "credit": "Photographer credit is available on the source page",
            }
        if len(raw_image) < 2_000:
            raise RuntimeError(f"Image unexpectedly small for {relative}")
        processed = process_image(raw_image, title)
        processed.save(target, "JPEG", quality=84, optimize=True, progressive=True)
        manifest["assets"][relative] = {
            "title": title,
            "source_title": selected["title"],
            "source_url": selected["description_url"],
            "image_url": image_url if relative != "main_cover.jpg" else "",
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
