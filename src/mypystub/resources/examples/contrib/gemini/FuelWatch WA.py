# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "toga",
#     "togax-jkingok @ git+https://github.com/jkingok/togax-jkingok@v0.3.1",
# ]
# ///
"""FuelWatch WA: compare true fuel prices after brand voucher discounts.

Fetches live RSS data from fuelwatch.wa.gov.au, provides collapsible
search filters, shows live countdowns to 6am expiry and 2:30pm release,
fetches brand logos with local caching, displays Min/Mean/Max net prices,
sorts by true price or crow-flies distance, and opens a map on tap.

Feeds are cached until FuelWatch next publishes (6am and 2:30pm WA time), so
changing the sort or going back to a filter used earlier doesn't download
again. Distance sorting follows your location while it is selected; pull the
list down to refresh the location fix.

Back is the platform's own (the iOS ‹ in the bar, Android's Back) when
togax_jkingok is installed, as it is in MyPyStub; on a computer the screen has
a Back button.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import statistics
import struct
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
import zlib
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from datetime import time as dt_time
from pathlib import Path
from typing import Any

import toga
from toga.style import Pack
from togax_jkingok import Collapsible

back: Any = None  # Back where the platform puts it, if togax_jkingok is there
try:
    from togax_jkingok import back
except ImportError:  # not installed: a Back button on the screen instead
    pass

log = logging.getLogger(__name__)

FEED_URL = "https://www.fuelwatch.wa.gov.au/fuelwatch/fuelWatchRSS"
USER_AGENT = "FuelWatchMyPyStub/1.0 (https://www.fuelwatch.wa.gov.au)"
# Perth has had no daylight saving since 2009, so a fixed UTC+8 is exact. It
# also needs no time zone database: zoneinfo has none on Android or Windows
# unless the tzdata package is installed.
WA_TZ = timezone(timedelta(hours=8), "AWST")
# FuelWatch publishes tomorrow's prices at 2:30pm and they take effect at 6am
REFRESH_TIMES = (dt_time(6, 0), dt_time(14, 30))
# Don't ask the logo services again for a brand they had no logo for this soon
LOGO_RETRY = timedelta(days=7)
# Re-sort by distance once you have moved this far from the last sort
RESORT_KM = 0.5

FUEL_TYPES: list[tuple[str, str]] = [
    ("Unleaded Petrol (ULP)", "1"),
    ("Premium Unleaded (95)", "2"),
    ("98 RON", "6"),
    ("Diesel", "4"),
    ("Brand Diesel", "11"),
    ("LPG", "5"),
    ("E85", "10"),
]

AREAS: list[tuple[str, dict[str, str]]] = [
    ("All Metro Perth", {"StateRegion": "98"}),
    ("Metro: North of River", {"Region": "25"}),
    ("Metro: South of River", {"Region": "26"}),
    ("Metro: East / Hills", {"Region": "27"}),
    ("Peel (Mandurah / Rockingham)", {"StateRegion": "6"}),
    ("South-West (Bunbury / Busselton)", {"StateRegion": "8"}),
    ("Great Southern (Albany)", {"StateRegion": "3"}),
    ("Mid-West (Geraldton)", {"StateRegion": "5"}),
    ("Goldfields-Esperance", {"StateRegion": "2"}),
    ("Wheatbelt", {"StateRegion": "9"}),
    ("Pilbara", {"StateRegion": "7"}),
    ("Kimberley", {"StateRegion": "4"}),
    ("Gascoyne", {"StateRegion": "1"}),
]

DAYS: list[tuple[str, str]] = [
    ("Today", "today"),
    ("Tomorrow (after 2:30pm)", "tomorrow"),
    ("Yesterday", "yesterday"),
]

SORT_MODES: list[str] = [
    "Sort: True Price",
    "Sort: Distance (Crow Flies)",
]

BRAND_DOMAINS: dict[str, str] = {
    "7-Eleven": "7eleven.com.au",
    "Ampol": "ampol.com.au",
    "Astron": "astronenergy.com.au",
    "Atlas": "atlasfuel.com.au",
    "Better Choice": "betterchoice.com.au",
    "BP": "bp.com",
    "Burk": "burk.com.au",
    "Caltex": "caltex.com",
    "CGL fuel": "cglfuel.com.au",
    "Costco": "costco.com.au",
    "Dunning's": "dunnings.com.au",
    "Eagle": "eaglepetroleum.com.au",
    "EG Ampol": "ampol.com.au",
    "FastFuel 24/7": "fastfuel247.com.au",
    "Gull": "gull.com.au",
    "Liberty": "libertyconvenience.com.au",
    "Metro Petroleum": "metropetroleum.com.au",
    "Mobil": "mobil.com.au",
    "OTR": "otr.com.au",
    "Perrys": "perrysfuel.com.au",
    "Petro Fuels": "petrofuels.com.au",
    "Phoenix": "phoenixpetroleum.com.au",
    "Puma": "pumaenergy.com",
    "Reddy Express": "reddyexpress.com.au",
    "Shell": "shell.com.au",
    "Solo": "solo.com.au",
    "UGO": "ugofuel.com.au",
    "United": "unitedpetroleum.com.au",
    "Vibe": "vibepetroleum.com.au",
    "WA Fuels": "wafuels.com.au",
    "X Convenience": "xconvenience.com.au",
}

BRAND_COLOURS: dict[str, tuple[int, int, int]] = {
    "7-Eleven": (242, 101, 34),
    "Ampol": (214, 31, 38),
    "BP": (0, 128, 55),
    "Caltex": (227, 27, 35),
    "Costco": (200, 35, 51),
    "EG Ampol": (185, 28, 28),
    "Gull": (235, 110, 0),
    "Independent": (75, 85, 99),
    "Liberty": (15, 76, 129),
    "Metro Petroleum": (30, 64, 175),
    "Mobil": (29, 78, 216),
    "OTR": (220, 38, 38),
    "Puma": (185, 28, 28),
    "Reddy Express": (217, 119, 6),
    "Shell": (251, 191, 36),
    "United": (22, 101, 52),
    "Vibe": (234, 88, 12),
}

DEFAULT_BRANDS: list[str] = sorted(
    set(BRAND_DOMAINS.keys()) | set(BRAND_COLOURS.keys()) | {"PLB"}
)


@dataclass
class StationPrice:
    """Single station entry parsed from the FuelWatch RSS feed."""

    fuel_label: str
    price: float
    trading_name: str
    brand: str
    address: str
    location: str
    latitude: float | None
    longitude: float | None


def _next_occurrence(now: datetime, target_time: dt_time) -> datetime:
    """Return the next occurrence of a daily wall-clock time in WA."""
    candidate = datetime.combine(now.date(), target_time, tzinfo=now.tzinfo)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def _format_hms(delta: timedelta) -> str:
    """Format a positive timedelta as HH:MM:SS."""
    total_seconds = max(0, int(delta.total_seconds()))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_fuelwatch_timers(now: datetime | None = None) -> str:
    """Return formatted countdown text for 6:00am expiry and 2:30pm release."""
    current = now if now is not None else datetime.now(WA_TZ)
    next_6am = _next_occurrence(current, dt_time(6, 0))
    next_230pm = _next_occurrence(current, dt_time(14, 30))
    until_6am = _format_hms(next_6am - current)
    until_230pm = _format_hms(next_230pm - current)
    return f"6am Expire: {until_6am}  |  2:30pm Release: {until_230pm}"


def cache_expiry(fetched_at: datetime) -> datetime:
    """When a feed fetched at `fetched_at` goes stale: FuelWatch's next update."""
    local = fetched_at.astimezone(WA_TZ)
    return min(_next_occurrence(local, at) for at in REFRESH_TIMES)


def app_storage_dir(subdir: str) -> Path:
    """Return a writable directory inside Toga app paths or user home."""
    app = toga.App.app
    if app is not None:
        base = Path(app.paths.cache if subdir != "data" else app.paths.data)
    else:
        base = Path.home() / ".fuelwatch_mypystub" / subdir
    base.mkdir(parents=True, exist_ok=True)
    return base


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    """Build a single PNG chunk with CRC32."""
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _encode_rgba_png(width: int, height: int, pixels: bytearray) -> bytes:
    """Encode raw RGBA bytes into a valid PNG image byte string."""
    stride = width * 4
    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)
        start = y * stride
        raw_rows.extend(pixels[start : start + stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def _brand_rgb(brand: str) -> tuple[int, int, int]:
    """Return a consistent brand RGB colour."""
    if brand in BRAND_COLOURS:
        return BRAND_COLOURS[brand]
    digest = hashlib.md5(brand.encode("utf-8")).digest()
    return (
        45 + (digest[0] % 150),
        45 + (digest[1] % 150),
        45 + (digest[2] % 150),
    )


def _write_fallback_badge(out_path: Path, brand: str) -> None:
    """Generate a local rounded-square fallback PNG badge."""
    size = 48
    r, g, b = _brand_rgb(brand)
    accent_r = min(255, int(r * 0.72))
    accent_g = min(255, int(g * 0.72))
    accent_b = min(255, int(b * 0.72))

    pixels = bytearray(size * size * 4)
    radius = 10.0
    half = size / 2.0
    for y in range(size):
        for x in range(size):
            dx = max(0.0, abs(x + 0.5 - half) - (half - radius))
            dy = max(0.0, abs(y + 0.5 - half) - (half - radius))
            dist = math.hypot(dx, dy)
            idx = (y * size + x) * 4
            if dist > radius:
                pixels[idx : idx + 4] = b"\x00\x00\x00\x00"
            elif y >= int(size * 0.68):
                pixels[idx : idx + 4] = bytes((accent_r, accent_g, accent_b, 255))
            else:
                pixels[idx : idx + 4] = bytes((r, g, b, 255))

    out_path.write_bytes(_encode_rgba_png(size, size, pixels))


def _domain_for_brand(brand: str) -> str | None:
    """Resolve a FuelWatch brand name to its corporate domain."""
    if brand in BRAND_DOMAINS:
        return BRAND_DOMAINS[brand]
    lower = brand.lower().strip()
    if lower in ("", "independent"):
        return None
    for known, dom in BRAND_DOMAINS.items():
        if known.lower() == lower:
            return dom
    slug = "".join(ch for ch in lower if ch.isalnum())
    return f"{slug}.com.au" if slug else None


def _fetch_remote_logo_png(domain: str) -> bytes | None:
    """Fetch a PNG logo for a domain from unauthenticated logo APIs."""
    endpoints = (
        f"https://api.companyenrich.com/logo/{urllib.parse.quote(domain)}",
        f"https://logos.hunter.io/{urllib.parse.quote(domain)}",
    )
    for url in endpoints:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = resp.read()
                if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) > 120:
                    return data
        except Exception:
            log.debug("Logo fetch failed: %s", url, exc_info=True)
            continue
    return None


def _icon_paths(brand: str) -> tuple[Path, Path, Path]:
    """The downloaded logo, fallback badge and last-try marker for `brand`."""
    clean_brand = brand.strip() or "Independent"
    slug = hashlib.md5(clean_brand.encode("utf-8")).hexdigest()[:12]
    icons_dir = app_storage_dir("icons")
    return (
        icons_dir / f"logo_{slug}.png",
        icons_dir / f"badge_{slug}.png",
        icons_dir / f"tried_{slug}",
    )


def needs_logo_fetch(brand: str) -> bool:
    """Whether to ask the logo services for `brand`: no logo, and not tried lately."""
    real_logo, _, tried = _icon_paths(brand)
    if real_logo.exists():
        return False
    if tried.exists():
        return time.time() - tried.stat().st_mtime >= LOGO_RETRY.total_seconds()
    return True


def brand_icon_path(brand: str, fetch_remote: bool = True) -> Path:
    """Return cached brand logo PNG path, fetching remotely or building a badge."""
    clean_brand = brand.strip() or "Independent"
    real_logo, fallback_badge, tried = _icon_paths(clean_brand)
    if real_logo.exists():
        return real_logo

    if fetch_remote and needs_logo_fetch(clean_brand):
        domain = _domain_for_brand(clean_brand)
        png_bytes = _fetch_remote_logo_png(domain) if domain else None
        if png_bytes:
            real_logo.write_bytes(png_bytes)
            return real_logo
        tried.touch()

    if not fallback_badge.exists():
        _write_fallback_badge(fallback_badge, clean_brand)
    return fallback_badge


def prefs_path() -> Path:
    """Return a writable path for storing app preferences and discounts."""
    return app_storage_dir("data") / "prefs.json"


def load_prefs() -> dict[str, Any]:
    """Load saved brand discounts and fuel selections."""
    path = prefs_path()
    default_primary = "Unleaded Petrol (ULP)"
    default_extra = "None"
    if not path.exists():
        return {
            "discounts": {},
            "primary_fuel": default_primary,
            "extra_fuel": default_extra,
        }
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            discounts = {
                str(k): float(v)
                for k, v in (raw.get("discounts") or {}).items()
                if abs(float(v)) > 1e-6
            }
            valid_labels = {label for label, _ in FUEL_TYPES}
            primary = str(raw.get("primary_fuel") or default_primary)
            if primary not in valid_labels:
                primary = default_primary
            extra = str(raw.get("extra_fuel") or default_extra)
            if extra != "None" and extra not in valid_labels:
                extra = default_extra
            return {
                "discounts": discounts,
                "primary_fuel": primary,
                "extra_fuel": extra,
            }
    except (OSError, ValueError, TypeError):
        pass
    return {
        "discounts": {},
        "primary_fuel": default_primary,
        "extra_fuel": default_extra,
    }


def save_prefs(discounts: dict[str, float], primary_fuel: str, extra_fuel: str) -> None:
    """Persist brand discounts and selected fuel types to disk."""
    cleaned_discounts = {k: v for k, v in sorted(discounts.items()) if abs(v) > 1e-6}
    payload = {
        "discounts": cleaned_discounts,
        "primary_fuel": primary_fuel,
        "extra_fuel": extra_fuel,
    }
    prefs_path().write_text(json.dumps(payload, indent=2), encoding="utf-8")


def parse_coord(raw: str | None) -> float | None:
    """Parse a float coordinate string, returning None if missing or invalid."""
    if not raw:
        return None
    try:
        val = float(raw.strip())
    except ValueError:
        return None
    if math.isnan(val) or math.isinf(val):
        return None
    return val


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate as-the-crow-flies distance in kilometres between two points."""
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def fetch_single_fuel(
    fuel_label: str,
    product: str,
    day: str,
    area_params: dict[str, str],
    suburb: str,
) -> list[StationPrice]:
    """Download and parse FuelWatch RSS XML for one fuel type."""
    params: dict[str, str] = {"Product": product, "Day": day}
    clean_suburb = suburb.strip()
    if clean_suburb:
        params["Suburb"] = clean_suburb
        params["Surrounding"] = "yes"
    else:
        params.update(area_params)

    url = f"{FEED_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_bytes = resp.read()

    root = ET.fromstring(xml_bytes)
    results: list[StationPrice] = []
    for item in root.findall("./channel/item"):
        price_text = (item.findtext("price") or "").strip()
        if not price_text:
            continue
        try:
            price_val = float(price_text)
        except ValueError:
            continue
        results.append(
            StationPrice(
                fuel_label=fuel_label,
                price=price_val,
                trading_name=(item.findtext("trading-name") or "Unknown").strip(),
                brand=(item.findtext("brand") or "Independent").strip(),
                address=(item.findtext("address") or "").strip(),
                location=(item.findtext("location") or "").strip(),
                latitude=parse_coord(item.findtext("latitude")),
                longitude=parse_coord(item.findtext("longitude")),
            )
        )
    return results


class FeedCache:
    """Downloaded feeds, kept until FuelWatch next updates its prices.

    Saved to `path` too, so reopening the app doesn't download them again.
    """

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[datetime, list[StationPrice]]] = {}
        self._load()

    @staticmethod
    def key(
        fuel_label: str,
        product: str,
        day: str,
        area_params: dict[str, str],
        suburb: str,
    ) -> str:
        """The cache key for one feed request."""
        query = [product, day, sorted(area_params.items()), suburb.strip().lower()]
        return json.dumps([fuel_label, *query])

    def get(self, key: str, now: datetime | None = None) -> list[StationPrice] | None:
        """The stations saved under `key`, or None if missing or stale."""
        current = now if now is not None else datetime.now(WA_TZ)
        with self._lock:
            entry = self._entries.get(key)
        if entry is None or current >= cache_expiry(entry[0]):
            return None
        return entry[1]

    def put(
        self, key: str, stations: list[StationPrice], now: datetime | None = None
    ) -> None:
        """Save a freshly downloaded feed."""
        fetched = now if now is not None else datetime.now(WA_TZ)
        with self._lock:
            self._entries[key] = (fetched, stations)
        self._save()

    def expires(self, keys: list[str]) -> datetime | None:
        """When the first of `keys` goes stale, or None if none are cached."""
        with self._lock:
            times = [self._entries[k][0] for k in keys if k in self._entries]
        return min((cache_expiry(t) for t in times), default=None)

    def _load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            now = datetime.now(WA_TZ)
            for key, entry in raw.items():
                fetched = datetime.fromisoformat(entry["fetched"])
                if now < cache_expiry(fetched):
                    stations = [StationPrice(**st) for st in entry["stations"]]
                    self._entries[key] = (fetched, stations)
        except (OSError, ValueError, TypeError, KeyError):
            log.debug("Ignoring unreadable feed cache", exc_info=True)

    def _save(self) -> None:
        if self.path is None:
            return
        with self._lock:
            payload = {
                key: {
                    "fetched": fetched.isoformat(),
                    "stations": [asdict(st) for st in stations],
                }
                for key, (fetched, stations) in self._entries.items()
            }
        try:
            self.path.write_text(json.dumps(payload), encoding="utf-8")
        except OSError:
            log.debug("Couldn't save the feed cache", exc_info=True)


def feed_keys(
    selected_fuels: list[tuple[str, str]],
    day: str,
    area_params: dict[str, str],
    suburb: str,
) -> list[str]:
    """The cache keys for a search."""
    return [
        FeedCache.key(label, product, day, area_params, suburb)
        for label, product in selected_fuels
    ]


def cached_prices(
    cache: FeedCache,
    selected_fuels: list[tuple[str, str]],
    day: str,
    area_params: dict[str, str],
    suburb: str,
) -> list[StationPrice] | None:
    """A search's stations if every feed it needs is cached and fresh."""
    combined: list[StationPrice] = []
    for key in feed_keys(selected_fuels, day, area_params, suburb):
        stations = cache.get(key)
        if stations is None:
            return None
        combined.extend(stations)
    return combined


def fetch_prices(
    selected_fuels: list[tuple[str, str]],
    day: str,
    area_params: dict[str, str],
    suburb: str,
    cache: FeedCache | None = None,
) -> list[StationPrice]:
    """Fetch stations across one or more fuel types, using `cache` when fresh."""
    combined: list[StationPrice] = []
    for fuel_label, product_code in selected_fuels:
        key = FeedCache.key(fuel_label, product_code, day, area_params, suburb)
        stations = cache.get(key) if cache is not None else None
        if stations is None:
            stations = fetch_single_fuel(
                fuel_label, product_code, day, area_params, suburb
            )
            if cache is not None:
                cache.put(key, stations)
        combined.extend(stations)
    return combined


def parse_adjustment(text: str) -> float:
    """Normalise user input like '4', '-4', or '-4c' into a negative c/L delta."""
    cleaned = text.strip().lower().removesuffix("c").strip()
    if not cleaned:
        return 0.0
    val = float(cleaned)
    return -abs(val) if val > 0 else val


def format_discount_tag(adj: float) -> str:
    """Format a non-zero discount as e.g. ' (-4c)' or ' (-4.5c)'."""
    if abs(adj) <= 1e-6:
        return ""
    if abs(adj - round(adj)) < 1e-6:
        return f" ({round(adj)}c)"
    return f" ({adj:g}c)"


def build_map_url(station: StationPrice) -> str:
    """Build a map URL from coordinates when available, falling back to address."""
    query_parts = [
        p for p in (station.trading_name, station.address, station.location) if p
    ]
    query = urllib.parse.quote_plus(" ".join(query_parts))
    if station.latitude is not None and station.longitude is not None:
        coords = f"{station.latitude},{station.longitude}"
        if sys.platform in ("ios", "darwin"):
            return f"https://maps.apple.com/?q={query}&ll={coords}"
        return f"https://www.google.com/maps/search/?api=1&query={coords}"
    if sys.platform in ("ios", "darwin"):
        return f"https://maps.apple.com/?q={query}"
    return f"https://www.google.com/maps/search/?api=1&query={query}"


def open_external_url(url: str) -> None:
    """Open a URL via native OS APIs on mobile or webbrowser on desktop."""
    if sys.platform == "ios":
        try:
            from rubicon.objc import ObjCClass  # type: ignore[import-not-found]

            ns_url = ObjCClass("NSURL").URLWithString_(url)
            shared_app = ObjCClass("UIApplication").sharedApplication
            if ns_url is not None and shared_app is not None:
                shared_app.openURL_options_completionHandler_(ns_url, {}, None)
                return
        except Exception:
            log.debug("iOS URL open failed: %s", url, exc_info=True)
    elif sys.platform == "android":
        try:
            from android import mActivity  # type: ignore[import-not-found]
            from jnius import autoclass  # type: ignore[import-not-found]

            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
            mActivity.startActivity(intent)
            return
        except Exception:
            log.debug("Android URL open failed: %s", url, exc_info=True)
    webbrowser.open(url)


def build(app: toga.App) -> None:
    """Construct the FuelWatch UI on the app's main thread."""
    window = app.main_window
    assert isinstance(window, toga.MainWindow)
    stack: list[Any] | None = getattr(window, "content_stack", None)

    prefs = load_prefs()
    discounts: dict[str, float] = prefs["discounts"]
    known_brands: set[str] = set(DEFAULT_BRANDS) | set(discounts.keys())
    icon_cache: dict[str, toga.Icon] = {}
    raw_stations: list[StationPrice] = []
    feed_cache = FeedCache(app_storage_dir("feeds") / "feeds.json")
    load_seq = 0  # only the latest search's results are shown
    data_expires: datetime | None = None
    current_coords: tuple[float, float] | None = None
    sorted_coords: tuple[float, float] | None = None  # where the last sort was
    location_service: Any = None
    tracking = False
    asked_permission = False
    showing_settings = False
    active_screen = True
    platform_back = back is not None and back.system_back()
    remove_handler: Any = None

    def get_brand_icon(brand: str, allow_network: bool = False) -> toga.Icon:
        key = brand.strip() or "Independent"
        icon = icon_cache.get(key)
        if icon is None:
            icon = toga.Icon(str(brand_icon_path(key, fetch_remote=allow_network)))
            icon_cache[key] = icon
        return icon

    def can_go_back() -> bool:
        """Back closes Brand Discounts, then leaves for MyPyStub's list."""
        return window.content is screen and (showing_settings or bool(stack))

    def go_back(widget: Any = None) -> bool:
        nonlocal active_screen
        if not can_go_back():
            return False
        if showing_settings:
            toggle_view()
            return True
        active_screen = False
        stop_location()
        if stack:
            window.title, window.content = stack.pop()
        if remove_handler is not None:
            remove_handler()  # Back is MyPyStub's again
        if back is not None:
            back.update()
        return True

    fuel_code_map = dict(FUEL_TYPES)
    fuel_names = [label for label, _ in FUEL_TYPES]
    extra_fuel_names = ["None"] + fuel_names
    area_map = dict(AREAS)
    day_map = dict(DAYS)

    primary_fuel_select = toga.Selection(
        items=fuel_names,
        value=prefs["primary_fuel"],
        style=Pack(flex=1),
    )
    extra_fuel_select = toga.Selection(
        items=extra_fuel_names,
        value=prefs["extra_fuel"],
        style=Pack(flex=1),
    )
    area_select = toga.Selection(
        items=[label for label, _ in AREAS],
        style=Pack(flex=1),
    )
    day_select = toga.Selection(
        items=[label for label, _ in DAYS],
        style=Pack(flex=1),
    )
    sort_select = toga.Selection(
        items=SORT_MODES,
        style=Pack(flex=1),
    )
    suburb_input = toga.TextInput(
        placeholder="Optional suburb (overrides area)",
        style=Pack(flex=1),
    )
    timer_label = toga.Label(
        format_fuelwatch_timers(),
        style=Pack(font_size=11),
    )
    stats_label = toga.Label(
        "Min: —  |  Mean: —  |  Max: —",
        style=Pack(font_weight="bold", margin_top=2),
    )
    status_label = toga.Label(
        "Loading prices...",
        style=Pack(margin_bottom=4),
    )
    station_list = toga.DetailedList(style=Pack(flex=1))

    def tick() -> None:
        """Update the countdowns, and reload once FuelWatch has new prices."""
        nonlocal data_expires
        timer_label.text = format_fuelwatch_timers()
        if data_expires is not None and datetime.now(WA_TZ) >= data_expires:
            data_expires = None
            load_prices()

    def tick_timers() -> None:
        """Tick every second while this screen is showing."""
        while active_screen and window.content is screen:
            try:
                app.loop.call_soon_threadsafe(tick)
            except Exception:  # noqa: BLE001
                break
            time.sleep(1.0)

    def distance_sort() -> bool:
        return str(sort_select.value or SORT_MODES[0]) == SORT_MODES[1]

    def on_location(service: Any = None, **kwargs: Any) -> None:
        """Keep the latest fix, and re-sort once you've moved far enough."""
        nonlocal current_coords
        # Newer Toga passes `position`; older releases pass `location`
        fix = kwargs.get("position") or kwargs.get("location")
        if fix is None:
            return
        current_coords = (float(fix.lat), float(fix.lng))
        if not distance_sort():
            return
        if sorted_coords is None or (
            haversine_km(*sorted_coords, *current_coords) >= RESORT_KM
        ):
            render_sorted_stations()

    async def start_location() -> bool:
        """Ask for permission if needed, then follow the location."""
        nonlocal location_service, tracking, asked_permission
        try:
            service = app.location
            if not service.has_permission and not asked_permission:
                asked_permission = True
                await service.request_permission()
                # iOS can answer before the user does, so give them time
                for _ in range(120):
                    if service.has_permission:
                        break
                    await asyncio.sleep(0.25)
            if not service.has_permission:
                return False
            service.on_change = on_location
            if not tracking:
                service.start_tracking()
                tracking = True
            location_service = service
        except Exception:
            log.debug("Location isn't available", exc_info=True)
            return False
        return True

    async def refresh_location() -> None:
        """Get a fresh fix now, and re-sort by it."""
        nonlocal sorted_coords
        if not await start_location():
            if distance_sort():
                render_sorted_stations()
            return
        try:
            here = await asyncio.wait_for(location_service.current_location(), 15)
        except Exception:
            log.debug("No location fix", exc_info=True)
            return
        sorted_coords = None  # force a re-sort
        on_location(position=here)

    def stop_location() -> None:
        nonlocal tracking
        if tracking and location_service is not None:
            try:
                location_service.stop_tracking()
            except Exception:
                log.debug("Couldn't stop location tracking", exc_info=True)
        tracking = False

    def get_active_fuels() -> list[tuple[str, str]]:
        primary = str(primary_fuel_select.value or fuel_names[0])
        extra = str(extra_fuel_select.value or "None")
        chosen: list[tuple[str, str]] = [(primary, fuel_code_map[primary])]
        if extra != "None" and extra != primary:
            chosen.append((extra, fuel_code_map[extra]))
        return chosen

    brand_select = toga.Selection(
        items=sorted(known_brands),
        style=Pack(flex=1),
    )
    discount_input = toga.TextInput(
        placeholder="Discount in cents (e.g. -4 or 4)",
        style=Pack(width=190),
    )
    settings_status = toga.Label("", style=Pack(margin_top=4))
    discounts_list = toga.DetailedList(style=Pack(flex=1))

    def refresh_brand_dropdown() -> None:
        current = brand_select.value
        items = sorted(known_brands)
        brand_select.items = items
        if current in items:
            brand_select.value = current

    def refresh_discounts_list() -> None:
        rows = []
        for brand in sorted(discounts.keys()):
            adj = discounts[brand]
            if abs(adj) <= 1e-6:
                continue
            rows.append(
                {
                    "icon": get_brand_icon(brand, allow_network=False),
                    "title": f"{brand}: {adj:+.1f}c / L",
                    "subtitle": "Tap row to edit or clear",
                    "brand": brand,
                }
            )
        if not rows:
            rows.append(
                {
                    "title": "No brand discounts set",
                    "subtitle": "Pick a brand above and enter e.g. -4 for 4c/L off",
                    "brand": "",
                }
            )
        discounts_list.data = rows

    def on_brand_changed(widget: toga.Widget) -> None:
        brand = str(brand_select.value or "")
        adj = discounts.get(brand, 0.0)
        discount_input.value = f"{adj:.1f}" if abs(adj) > 1e-6 else ""

    def on_discount_row_select(widget: toga.Widget) -> None:
        row = discounts_list.selection
        if row is None:
            return
        brand = getattr(row, "brand", "")
        if brand and brand in known_brands:
            brand_select.value = brand
            on_brand_changed(brand_select)

    def on_station_select(widget: toga.Widget) -> None:
        row = station_list.selection
        if row is None:
            return
        map_url = getattr(row, "map_url", "")
        if map_url:
            open_external_url(map_url)

    def persist_current_prefs() -> None:
        save_prefs(
            discounts,
            str(primary_fuel_select.value or fuel_names[0]),
            str(extra_fuel_select.value or "None"),
        )

    def apply_discount(widget: toga.Widget) -> None:
        brand = str(brand_select.value or "").strip()
        if not brand:
            return
        try:
            adj = parse_adjustment(discount_input.value)
        except ValueError:
            settings_status.text = "Enter a number in cents, e.g. -4 or 4."
            return
        if abs(adj) <= 1e-6:
            discounts.pop(brand, None)
            settings_status.text = f"Cleared discount for {brand}."
        else:
            discounts[brand] = adj
            settings_status.text = f"Saved {adj:+.1f}c/L for {brand}."
        persist_current_prefs()
        refresh_discounts_list()
        render_sorted_stations()

    def clear_all_discounts(widget: toga.Widget) -> None:
        discounts.clear()
        persist_current_prefs()
        discount_input.value = ""
        settings_status.text = "Cleared all brand discounts."
        refresh_discounts_list()
        render_sorted_stations()

    def render_sorted_stations() -> None:
        nonlocal sorted_coords
        if not raw_stations:
            station_list.data = []
            stats_label.text = "Min: —  |  Mean: —  |  Max: —"
            return

        active_fuels = get_active_fuels()
        show_fuel_prefix = len(active_fuels) > 1
        sort_by_dist = distance_sort()
        if sort_by_dist:
            sorted_coords = current_coords

        enriched: list[tuple[float, float | None, float, StationPrice]] = []
        for st in raw_stations:
            adj = discounts.get(st.brand, 0.0)
            net_price = round(st.price + adj, 1)
            dist_km: float | None = None
            if (
                current_coords is not None
                and st.latitude is not None
                and st.longitude is not None
            ):
                dist_km = haversine_km(
                    current_coords[0],
                    current_coords[1],
                    st.latitude,
                    st.longitude,
                )
            enriched.append((net_price, dist_km, adj, st))

        net_prices = [item[0] for item in enriched]
        min_p = min(net_prices)
        mean_p = statistics.mean(net_prices)
        max_p = max(net_prices)
        stats_label.text = (
            f"Min: {min_p:.1f}c  |  Mean: {mean_p:.1f}c  |  Max: {max_p:.1f}c"
        )

        if sort_by_dist and current_coords is not None:
            enriched.sort(
                key=lambda item: (
                    item[1] if item[1] is not None else float("inf"),
                    item[0],
                    item[3].trading_name,
                )
            )
        else:
            enriched.sort(
                key=lambda item: (item[0], item[3].price, item[3].trading_name)
            )

        rows = []
        for net_price, dist_km, adj, st in enriched:
            brand_tag = f"{st.brand}{format_discount_tag(adj)}"
            dist_tag = f" • {dist_km:.1f} km" if dist_km is not None else ""
            where = ", ".join(p for p in (st.address, st.location) if p)
            fuel_tag = f"[{st.fuel_label}] " if show_fuel_prefix else ""
            rows.append(
                {
                    "icon": get_brand_icon(st.brand, allow_network=False),
                    "title": f"{net_price:.1f}c — {fuel_tag}{st.trading_name}",
                    "subtitle": f"{brand_tag}{dist_tag} • {where}",
                    "map_url": build_map_url(st),
                }
            )
        station_list.data = rows
        active_count = sum(1 for v in discounts.values() if abs(v) > 1e-6)
        mode_note = (
            "crow-flies distance"
            if (sort_by_dist and current_coords is not None)
            else "true price"
        )
        status_label.text = (
            f"{len(rows)} entries sorted by {mode_note} "
            f"({active_count} brand discount{'s' if active_count != 1 else ''} active)"
        )
        if sort_by_dist and current_coords is None:
            status_label.text += " (waiting for a location fix; pull to retry)"

    def show_results(items: list[StationPrice], keys: list[str]) -> None:
        """Show a search's stations, then fetch any logos still missing."""
        nonlocal raw_stations, data_expires
        raw_stations = items
        data_expires = feed_cache.expires(keys)
        brands = {st.brand.strip() or "Independent" for st in items}
        known_brands.update(brands)
        refresh_brand_dropdown()
        if not items:
            station_list.data = []
            stats_label.text = "Min: —  |  Mean: —  |  Max: —"
            status_label.text = (
                "No prices returned (tomorrow's prices release at 2:30pm AWST)."
            )
        else:
            render_sorted_stations()
        missing = sorted(b for b in brands if needs_logo_fetch(b))
        if missing:
            threading.Thread(target=fetch_logos, args=(missing,), daemon=True).start()

    def fetch_logos(brands: list[str]) -> None:
        """Download missing logos, then redraw the list with them."""
        paths = {b: str(brand_icon_path(b, fetch_remote=True)) for b in brands}

        def apply_logos() -> None:
            for brand, path_str in paths.items():
                icon_cache[brand] = toga.Icon(path_str)
            if raw_stations and not showing_settings:
                render_sorted_stations()

        app.loop.call_soon_threadsafe(apply_logos)

    def load_prices(widget: toga.Widget | None = None) -> None:
        """Show the search's prices, downloading only feeds that are stale."""
        nonlocal load_seq
        persist_current_prefs()
        chosen_pairs = get_active_fuels()
        fuel_summary = " + ".join(lbl for lbl, _ in chosen_pairs)
        area_label = str(area_select.value or AREAS[0][0])
        day_label = str(day_select.value or DAYS[0][0])
        area_params = area_map[area_label]
        day_code = day_map[day_label]
        suburb_text = suburb_input.value
        keys = feed_keys(chosen_pairs, day_code, area_params, suburb_text)
        load_seq += 1
        seq = load_seq

        cached = cached_prices(
            feed_cache, chosen_pairs, day_code, area_params, suburb_text
        )
        if cached is not None:
            show_results(cached, keys)
            return

        status_label.text = f"Loading {fuel_summary}..."
        stats_label.text = "Min: —  |  Mean: —  |  Max: —"
        station_list.data = []

        def worker() -> None:
            try:
                items = fetch_prices(
                    chosen_pairs, day_code, area_params, suburb_text, feed_cache
                )
            except Exception as exc:  # noqa: BLE001
                err_msg = f"Failed to load FuelWatch feed: {exc}"

                def show_error() -> None:
                    if seq == load_seq:
                        status_label.text = err_msg

                app.loop.call_soon_threadsafe(show_error)
                return

            def apply_results() -> None:
                if seq == load_seq:  # a newer search has started since
                    show_results(items, keys)

            app.loop.call_soon_threadsafe(apply_results)

        threading.Thread(target=worker, daemon=True).start()

    def on_sort_changed(widget: toga.Widget) -> None:
        """Re-sort what's shown; sorting never downloads the feed again."""
        render_sorted_stations()
        if distance_sort():
            asyncio.ensure_future(refresh_location())
        else:
            stop_location()

    async def on_pull(widget: toga.Widget, **kwargs: Any) -> None:
        """Pull to refresh: a fresh location fix, and any feeds that are stale."""
        if distance_sort():
            await refresh_location()
        load_prices()

    primary_fuel_select.on_change = load_prices
    extra_fuel_select.on_change = load_prices
    area_select.on_change = load_prices
    day_select.on_change = load_prices
    sort_select.on_change = on_sort_changed
    station_list.on_select = on_station_select
    # Toga awaits an async handler, and stops the spinner when it returns
    station_list.on_refresh = on_pull  # pyright: ignore[reportAttributeAccessIssue]
    brand_select.on_change = on_brand_changed
    discounts_list.on_select = on_discount_row_select

    search_fields_box = Collapsible(
        "Filters",
        open=True,
        style=Pack(margin_bottom=2),
        children=[
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[
                    toga.Label("Fuel:", style=Pack(width=56)),
                    primary_fuel_select,
                ],
            ),
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[
                    toga.Label("Also:", style=Pack(width=56)),
                    extra_fuel_select,
                ],
            ),
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[toga.Label("Area:", style=Pack(width=56)), area_select],
            ),
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[toga.Label("Day:", style=Pack(width=56)), day_select],
            ),
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[toga.Label("Order:", style=Pack(width=56)), sort_select],
            ),
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[
                    suburb_input,
                    toga.Button("Search", on_press=load_prices),
                ],
            ),
        ],
    )

    prices_view = toga.Column(
        style=Pack(flex=1, gap=6),
        children=[
            search_fields_box,
            timer_label,
            stats_label,
            status_label,
            station_list,
            toga.Label(
                "Data: FuelWatch WA • Logos: CompanyEnrich / Hunter",
                style=Pack(font_size=10, margin_top=2),
            ),
        ],
    )

    settings_view = toga.Column(
        style=Pack(flex=1, gap=6),
        children=[
            toga.Label(
                "Set voucher or loyalty discounts per brand (e.g. Ampol -4c):",
                style=Pack(margin_bottom=2),
            ),
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[toga.Label("Brand:", style=Pack(width=56)), brand_select],
            ),
            toga.Row(
                style=Pack(gap=6, align_items="center"),
                children=[
                    discount_input,
                    toga.Button("Save", on_press=apply_discount),
                    toga.Button("Clear All", on_press=clear_all_discounts),
                ],
            ),
            settings_status,
            discounts_list,
        ],
    )

    body_container = toga.Column(style=Pack(flex=1), children=[prices_view])

    toggle_btn = toga.Button("Brand Discounts")

    def toggle_view(widget: toga.Widget | None = None) -> None:
        nonlocal showing_settings
        showing_settings = not showing_settings
        body_container.clear()
        if showing_settings:
            refresh_brand_dropdown()
            on_brand_changed(brand_select)
            refresh_discounts_list()
            body_container.add(settings_view)
            toggle_btn.text = "‹ Prices"
        else:
            body_container.add(prices_view)
            toggle_btn.text = "Brand Discounts"
        if back is not None:
            back.update()  # Back now closes Brand Discounts, or leaves

    toggle_btn.on_press = toggle_view

    header_items: list[toga.Widget] = [toga.Box(style=Pack(flex=1)), toggle_btn]
    if stack is not None and not platform_back:
        header_items.insert(0, toga.Button("‹ Back", on_press=go_back))
    header = toga.Row(
        style=Pack(gap=6, align_items="center", margin_bottom=4),
        children=header_items,
    )

    screen = toga.Column(
        style=Pack(flex=1, margin=8, gap=4),
        children=[header, body_container],
    )

    if stack is not None:
        stack.append((window.title, window.content))
    window.title = "FuelWatch WA"
    window.content = screen
    if back is not None and platform_back:
        # Asked before MyPyStub's own handler while this screen shows
        remove_handler = back.add_handler(app, can_go_back, go_back)
        back.update()

    threading.Thread(target=tick_timers, daemon=True).start()
    load_prices()


class Standalone(toga.App):
    """Standalone desktop entry point when run via `uv run`."""

    def startup(self) -> None:
        self.main_window = toga.MainWindow()
        build(self)


def main() -> None:
    """Take over the active MyPyStub window or start a standalone Toga app."""
    app = toga.App.app
    if app is not None:
        app.loop.call_soon_threadsafe(build, app)
    else:
        if back is not None and sys.platform == "android":
            back.prepare()  # Android's Back needs it before the app is made
        Standalone("FuelWatch WA", "au.gov.wa.fuelwatch.viewer").main_loop()


if __name__ == "__main__":
    main()
