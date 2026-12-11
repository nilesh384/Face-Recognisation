"""EXIF extraction from uploaded images."""
from __future__ import annotations

import io
from typing import Any

from PIL import Image, ExifTags


def extract_exif(data: bytes) -> dict[str, Any]:
    """Extract EXIF metadata from image bytes. Returns empty dict if none found."""
    try:
        img = Image.open(io.BytesIO(data))
        raw = img.getexif()
        if not raw:
            return {}

        exif: dict[str, Any] = {}
        for tag_id, value in raw.items():
            tag = ExifTags.TAGS.get(tag_id, str(tag_id))
            # Skip binary blobs
            if isinstance(value, bytes):
                continue
            exif[tag] = str(value) if not isinstance(value, (int, float, str)) else value

        # Extract GPS if present
        gps_info = _extract_gps(raw)
        if gps_info:
            exif["GPS"] = gps_info

        # Keep only useful fields
        useful = {
            "Make", "Model", "DateTime", "DateTimeOriginal",
            "Software", "Orientation", "GPS",
            "ExposureTime", "FNumber", "ISOSpeedRatings",
            "FocalLength", "Flash",
        }
        return {k: v for k, v in exif.items() if k in useful}

    except Exception:
        return {}


def _extract_gps(exif_data: Any) -> dict[str, Any] | None:
    try:
        gps_ifd = exif_data.get_ifd(0x8825)  # GPSInfo tag
        if not gps_ifd:
            return None

        gps: dict[str, Any] = {}
        gps_tags = ExifTags.GPSTAGS

        for key, val in gps_ifd.items():
            tag_name = gps_tags.get(key, str(key))
            gps[tag_name] = val

        # Convert to decimal degrees if lat/lon present
        if "GPSLatitude" in gps and "GPSLongitude" in gps:
            lat = _dms_to_decimal(gps["GPSLatitude"], gps.get("GPSLatitudeRef", "N"))
            lon = _dms_to_decimal(gps["GPSLongitude"], gps.get("GPSLongitudeRef", "E"))
            gps["latitude"] = round(lat, 6)
            gps["longitude"] = round(lon, 6)

        return gps
    except Exception:
        return None


def _dms_to_decimal(dms: tuple, ref: str) -> float:
    degrees, minutes, seconds = dms
    decimal = float(degrees) + float(minutes) / 60 + float(seconds) / 3600
    if ref in ("S", "W"):
        decimal = -decimal
    return decimal
