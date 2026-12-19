from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol, cast

from common.config import get_settings
from common.models import WeatherContext
from common.time_utils import utc_now_iso

_KNOWN_CITIES: dict[str, tuple[float, float, str]] = {
    "delhi": (28.6139, 77.2090, "Asia/Kolkata"),
    "new delhi": (28.6139, 77.2090, "Asia/Kolkata"),
    "bengaluru": (12.9716, 77.5946, "Asia/Kolkata"),
    "bangalore": (12.9716, 77.5946, "Asia/Kolkata"),
    "mumbai": (19.0760, 72.8777, "Asia/Kolkata"),
    "jaipur": (26.9124, 75.7873, "Asia/Kolkata"),
    "lucknow": (26.8467, 80.9462, "Asia/Kolkata"),
    "chandigarh": (30.7333, 76.7794, "Asia/Kolkata"),
    "shimla": (31.1048, 77.1734, "Asia/Kolkata"),
    "dehradun": (30.3165, 78.0322, "Asia/Kolkata"),
    "kolkata": (22.5726, 88.3639, "Asia/Kolkata"),
    "chennai": (13.0827, 80.2707, "Asia/Kolkata"),
    "hyderabad": (17.3850, 78.4867, "Asia/Kolkata"),
    "pune": (18.5204, 73.8567, "Asia/Kolkata"),
    "amritsar": (31.6340, 74.8723, "Asia/Kolkata"),
    "manipal": (13.3525, 74.7928, "Asia/Kolkata"),
    "london": (51.5072, -0.1276, "Europe/London"),
    "new york": (40.7128, -74.0060, "America/New_York"),
    "toronto": (43.6532, -79.3832, "America/Toronto"),
}

_WMO_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Light snow",
    73: "Moderate snow",
    80: "Rain showers",
    95: "Thunderstorm",
}


def _aqi_category(aqi: int | None) -> str | None:
    if aqi is None:
        return None
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 150:
        return "Unhealthy for Sensitive Groups"
    if aqi <= 200:
        return "Unhealthy"
    if aqi <= 300:
        return "Very Unhealthy"
    return "Hazardous"


def _http_get_json(url: str, timeout: float = 4.0) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "WinterSaathi/1.0 (+https://github.com/winter-saathi)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return cast(dict[str, Any], json.loads(resp.read().decode("utf-8")))


def resolve_city_coordinates(city: str, fallback_tz: str | None = None) -> tuple[float | None, float | None, str]:
    key = city.strip().lower()
    settings = get_settings()

    if not settings.is_mock:
        try:
            q = urllib.parse.urlencode({"name": city.strip(), "count": 1, "language": "en", "format": "json"})
            data = _http_get_json(f"{settings.geocoding_api_base}?{q}", timeout=4.0)
            results = data.get("results") or []
            if results:
                first = results[0]
                return (
                    float(first["latitude"]),
                    float(first["longitude"]),
                    str(first.get("timezone") or fallback_tz or "Asia/Kolkata"),
                )
        except Exception:
            pass

    if key in _KNOWN_CITIES:
        lat, lon, tz = _KNOWN_CITIES[key]
        return lat, lon, fallback_tz or tz
    return None, None, fallback_tz or "Asia/Kolkata"


@dataclass
class _CacheEntry:
    value: WeatherContext
    expires_at: float


class WeatherAdapter(Protocol):
    def get_weather(self, city: str, lat: float | None, lon: float | None) -> WeatherContext: ...


class OpenMeteoWeatherAdapter:
    def __init__(self) -> None:
        self._cache: dict[str, _CacheEntry] = {}

    def clear_cache(self) -> None:
        self._cache.clear()

    def get_weather(self, city: str, lat: float | None, lon: float | None) -> WeatherContext:
        settings = get_settings()
        if lat is None or lon is None:
            lat, lon, _ = resolve_city_coordinates(city)
        if lat is None or lon is None:
            return WeatherContext(
                city=city,
                available=False,
                source="open-meteo",
                error="Could not resolve coordinates for city.",
            )

        cache_key = f"{round(lat, 2)}:{round(lon, 2)}"
        now_mono = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and cached.expires_at > now_mono:
            return cached.value

        try:
            weather_qs = urllib.parse.urlencode({
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,weather_code",
                "timezone": "UTC",
            })
            w_data = _http_get_json(f"{settings.weather_api_base}?{weather_qs}", timeout=4.0)
            current = w_data.get("current") or {}
            temp_c = current.get("temperature_2m")
            code = current.get("weather_code")
            condition = _WMO_CODES.get(int(code), "Winter conditions") if code is not None else None
            observed_at = str(current.get("time") or utc_now_iso())
            if not observed_at.endswith("Z"):
                observed_at = observed_at + "Z" if "T" in observed_at else utc_now_iso()

            aqi_val: int | None = None
            try:
                aqi_qs = urllib.parse.urlencode({
                    "latitude": lat,
                    "longitude": lon,
                    "current": "us_aqi",
                    "timezone": "UTC",
                })
                a_data = _http_get_json(f"{settings.aqi_api_base}?{aqi_qs}", timeout=3.0)
                raw_aqi = (a_data.get("current") or {}).get("us_aqi")
                if raw_aqi is not None:
                    aqi_val = int(round(float(raw_aqi)))
            except Exception:
                aqi_val = None

            ctx = WeatherContext(
                city=city,
                available=temp_c is not None,
                temp_c=float(temp_c) if temp_c is not None else None,
                condition=condition,
                aqi=aqi_val,
                aqi_category=_aqi_category(aqi_val),
                observed_at=observed_at,
                source="open-meteo",
            )
            self._cache[cache_key] = _CacheEntry(
                value=ctx, expires_at=now_mono + settings.weather_cache_ttl_sec
            )
            return ctx
        except Exception as exc:
            return WeatherContext(
                city=city,
                available=False,
                source="open-meteo",
                error=f"Weather/AQI provider unavailable: {exc}",
            )


class LocalMockWeatherAdapter:
    _MOCK_CITY_WEATHER: dict[str, tuple[float, str, int]] = {
        "delhi": (4.0, "Cold Wave & Dense Fog", 285),
        "new delhi": (4.0, "Cold Wave & Dense Fog", 285),
        "shimla": (1.5, "Freezing Mist", 48),
        "chandigarh": (4.5, "Cold Fog", 172),
        "jaipur": (6.2, "Chilly Morning Haze", 156),
        "lucknow": (5.0, "Cold Fog", 218),
        "bengaluru": (14.5, "Cool Mist", 68),
        "mumbai": (19.0, "Mild Haze", 112),
    }

    def get_weather(self, city: str, lat: float | None, lon: float | None) -> WeatherContext:
        temp_c, condition, aqi = self._MOCK_CITY_WEATHER.get(
            city.strip().lower(), (4.2, "Cold Winter Fog", 195)
        )
        return WeatherContext(
            city=city,
            available=True,
            temp_c=temp_c,
            condition=condition,
            aqi=aqi,
            aqi_category=_aqi_category(aqi),
            observed_at=utc_now_iso(),
            source="mock-winter-provider",
        )


_WEATHER_ADAPTER: WeatherAdapter | None = None


def get_weather_adapter() -> WeatherAdapter:
    global _WEATHER_ADAPTER
    if _WEATHER_ADAPTER is None:
        settings = get_settings()
        _WEATHER_ADAPTER = LocalMockWeatherAdapter() if settings.is_mock else OpenMeteoWeatherAdapter()
    return _WEATHER_ADAPTER


def set_weather_adapter_override(adapter: WeatherAdapter | None) -> None:
    global _WEATHER_ADAPTER
    _WEATHER_ADAPTER = adapter
