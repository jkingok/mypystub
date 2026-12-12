# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "toga",
# ]
# ///
"""FuelWatch WA: compare true fuel prices after brand voucher discounts.

Fetches live RSS data from fuelwatch.wa.gov.au, provides collapsible
search filters, shows live countdowns to 6am expiry and 2:30pm release,
fetches brand logos with local caching, displays Min/Mean/Max net prices,
sorts by true price or crow-flies distance, and opens a map on tap.
"""

from __future__ import annotations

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
from dataclasses import dataclass
from datetime import datetime, timedelta
from datetime import time as dt_time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import toga
from toga.style import Pack

log = logging.getLogger(__name__)

FEED_URL = "https://www.fuelwatch.wa.gov.au/fuelwatch/fuelWatchRSS"
USER_AGENT = "FuelWatchMyPyStub/1.0 (https://www.fuelwatch.wa.gov.au)"
WA_TZ = ZoneInfo("Australia/Perth")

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


def app_storage_dir(subdir: str) -> Path:
    """Return a writable directory inside Toga app paths or user home."""
    app = toga.App.app
    if app is not None:
        base = Path(app.paths.cache if subdir == "icons" else app.paths.data)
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


def brand_icon_path(brand: str, fetch_remote: bool = True) -> Path:
    """Return cached brand logo PNG path, fetching remotely or building a badge."""
    clean_brand = brand.strip() or "Independent"
    slug = hashlib.md5(clean_brand.encode("utf-8")).hexdigest()[:12]
    icons_dir = app_storage_dir("icons")
    real_logo = icons_dir / f"logo_{slug}.png"
    if real_logo.exists():
        return real_logo

    fallback_badge = icons_dir / f"badge_{slug}.png"
    if fetch_remote:
        domain = _domain_for_brand(clean_brand)
        if domain:
            png_bytes = _fetch_remote_logo_png(domain)
            if png_bytes:
                real_logo.write_bytes(png_bytes)
                return real_logo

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


def get_current_coords() -> tuple[float, float] | None:
    """Read current latitude and longitude on iOS/Android, with a fallback."""
    if sys.platform == "ios":
        try:
            from rubicon.objc import ObjCClass  # type: ignore[import-not-found]

            CLLocationManager = ObjCClass("CLLocationManager")
            mgr = CLLocationManager.alloc().init()
            mgr.requestWhenInUseAuthorization()
            loc = mgr.location
            for _ in range(8):
                if loc is not None and loc.coordinate is not None:
                    break
                time.sleep(0.15)
                loc = mgr.location
            if loc is not None:
                coord = loc.coordinate
                lat = float(coord.latitude)
                lon = float(coord.longitude)
                if not (lat == 0.0 and lon == 0.0):
                    return (lat, lon)
        except Exception:
            log.debug("iOS location lookup failed", exc_info=True)
    elif sys.platform == "android":
        try:
            from android import mActivity  # type: ignore[import-not-found]
            from jnius import autoclass  # type: ignore[import-not-found]

            Context = autoclass("android.content.Context")
            loc_mgr = mActivity.getSystemService(Context.LOCATION_SERVICE)
            if loc_mgr is not None:
                for provider in ("gps", "network", "fused"):
                    loc = loc_mgr.getLastKnownLocation(provider)
                    if loc is not None:
                        return (float(loc.getLatitude()), float(loc.getLongitude()))
        except Exception:
            log.debug("Android location lookup failed", exc_info=True)
    return None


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


def fetch_prices(
    selected_fuels: list[tuple[str, str]],
    day: str,
    area_params: dict[str, str],
    suburb: str,
) -> list[StationPrice]:
    """Fetch stations across one or more selected fuel types."""
    combined: list[StationPrice] = []
    for fuel_label, product_code in selected_fuels:
        combined.extend(
            fetch_single_fuel(fuel_label, product_code, day, area_params, suburb)
        )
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
    current_coords: tuple[float, float] | None = None
    showing_settings = False
    filters_expanded = True
    active_screen = True

    def get_brand_icon(brand: str, allow_network: bool = False) -> toga.Icon:
        key = brand.strip() or "Independent"
        icon = icon_cache.get(key)
        if icon is None:
            icon = toga.Icon(str(brand_icon_path(key, fetch_remote=allow_network)))
            icon_cache[key] = icon
        return icon

    def go_back(widget: toga.Widget) -> None:
        nonlocal active_screen
        active_screen = False
        if stack:
            window.title, window.content = stack.pop()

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

    def tick_timers() -> None:
        """Update the 6am and 2:30pm countdown label every second."""
        while active_screen and window.content is screen:
            text = format_fuelwatch_timers()
            try:
                app.loop.call_soon_threadsafe(setattr, timer_label, "text", text)
            except Exception:  # noqa: BLE001
                break
            time.sleep(1.0)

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
        if not raw_stations:
            station_list.data = []
            stats_label.text = "Min: —  |  Mean: —  |  Max: —"
            return

        active_fuels = get_active_fuels()
        show_fuel_prefix = len(active_fuels) > 1
        sort_by_dist = str(sort_select.value or SORT_MODES[0]) == SORT_MODES[1]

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

    def load_prices(widget: toga.Widget | None = None) -> None:
        persist_current_prefs()
        chosen_pairs = get_active_fuels()
        fuel_summary = " + ".join(lbl for lbl, _ in chosen_pairs)
        area_label = str(area_select.value or AREAS[0][0])
        day_label = str(day_select.value or DAYS[0][0])
        sort_by_dist = str(sort_select.value or SORT_MODES[0]) == SORT_MODES[1]
        area_params = area_map[area_label]
        day_code = day_map[day_label]
        suburb_text = suburb_input.value

        status_label.text = f"Loading {fuel_summary}..."
        stats_label.text = "Min: —  |  Mean: —  |  Max: —"
        station_list.data = []

        def worker() -> None:
            nonlocal current_coords
            coords = current_coords
            if sort_by_dist and coords is None:
                coords = get_current_coords()
            try:
                items = fetch_prices(chosen_pairs, day_code, area_params, suburb_text)
            except Exception as exc:  # noqa: BLE001
                err_msg = f"Failed to load FuelWatch feed: {exc}"
                app.loop.call_soon_threadsafe(setattr, status_label, "text", err_msg)
                return

            unique_brands = {st.brand.strip() or "Independent" for st in items}
            resolved_paths: dict[str, str] = {}
            for brand in unique_brands:
                resolved_paths[brand] = str(brand_icon_path(brand, fetch_remote=True))

            def apply_results() -> None:
                nonlocal raw_stations, current_coords
                current_coords = coords
                raw_stations = items
                for brand, path_str in resolved_paths.items():
                    icon_cache[brand] = toga.Icon(path_str)
                    known_brands.add(brand)
                refresh_brand_dropdown()
                if not items:
                    station_list.data = []
                    stats_label.text = "Min: —  |  Mean: —  |  Max: —"
                    status_label.text = (
                        "No prices returned (tomorrow's prices release at 2:30pm AWST)."
                    )
                else:
                    render_sorted_stations()
                    if sort_by_dist and current_coords is None:
                        status_label.text += " (Location unavailable for distance sort)"

            app.loop.call_soon_threadsafe(apply_results)

        threading.Thread(target=worker, daemon=True).start()

    def on_sort_changed(widget: toga.Widget) -> None:
        sort_by_dist = str(sort_select.value or SORT_MODES[0]) == SORT_MODES[1]
        if sort_by_dist and current_coords is None:
            load_prices()
        else:
            render_sorted_stations()

    primary_fuel_select.on_change = load_prices
    extra_fuel_select.on_change = load_prices
    area_select.on_change = load_prices
    day_select.on_change = load_prices
    sort_select.on_change = on_sort_changed
    station_list.on_select = on_station_select
    brand_select.on_change = on_brand_changed
    discounts_list.on_select = on_discount_row_select

    search_fields_box = toga.Column(
        style=Pack(gap=6, margin_bottom=2),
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

    filters_btn = toga.Button("Hide Filters")

    def toggle_filters(widget: toga.Widget) -> None:
        nonlocal filters_expanded
        filters_expanded = not filters_expanded
        search_fields_box.style.display = "pack" if filters_expanded else "none"
        filters_btn.text = "Hide Filters" if filters_expanded else "Show Filters"

    filters_btn.on_press = toggle_filters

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

    def toggle_view(widget: toga.Widget) -> None:
        nonlocal showing_settings
        showing_settings = not showing_settings
        body_container.clear()
        if showing_settings:
            filters_btn.visibility = "hidden"
            refresh_brand_dropdown()
            on_brand_changed(brand_select)
            refresh_discounts_list()
            body_container.add(settings_view)
            toggle_btn.text = "‹ Prices"
        else:
            filters_btn.visibility = "visible"
            body_container.add(prices_view)
            toggle_btn.text = "Brand Discounts"

    toggle_btn.on_press = toggle_view

    header = toga.Row(
        style=Pack(gap=6, align_items="center", margin_bottom=4),
        children=[
            toga.Button(
                "‹ Back",
                on_press=go_back,
                visibility="visible" if stack is not None else "hidden",
            ),
            toga.Box(style=Pack(flex=1)),
            filters_btn,
            toggle_btn,
        ],
    )

    screen = toga.Column(
        style=Pack(flex=1, margin=8, gap=4),
        children=[header, body_container],
    )

    if stack is not None:
        stack.append((window.title, window.content))
    window.title = "FuelWatch WA"
    window.content = screen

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
        Standalone("FuelWatch WA", "au.gov.wa.fuelwatch.viewer").main_loop()


if __name__ == "__main__":
    main()
