from typing import List, Any
import logging, os, httpx, json, re
from groq import AsyncGroq

logger          = logging.getLogger(__name__)
groq_client     = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))
HOTELS_API_KEY  = os.getenv("HOTELS_API_KEY")
HOTELS_API_BASE = "https://hotels-api.com/api"


def _get(stop, field, default=None):
    if isinstance(stop, dict): return stop.get(field, default)
    return getattr(stop, field, default)


def _area_name(lat, lon, fallback):
    if lat is None or lon is None: return fallback
    if 12.9 <= lat <= 13.2 and 80.1 <= lon <= 80.35:
        if lat > 13.07:  return "North Chennai"
        if lat > 13.01:  return "Central Chennai"
        return "South Chennai"
    if 18.9 <= lat <= 19.3 and 72.7 <= lon <= 73.0:
        return "North Mumbai" if lat > 19.1 else "South Mumbai"
    if 28.4 <= lat <= 28.8 and 76.8 <= lon <= 77.4:
        return "North Delhi" if lat > 28.65 else "Central Delhi"
    if 12.8 <= lat <= 13.1 and 77.4 <= lon <= 77.8:
        return "Central Bangalore"
    return fallback


async def _fetch_hotels_api(lat: float, lon: float, budget: str) -> list:
    if not HOTELS_API_KEY:
        logger.warning("[hotel] HOTELS_API_KEY not set — skipping hotels-api.com")
        return []
    try:
        stars = {"low": "1,2,3", "medium": "3,4", "high": "4,5"}.get(budget, "3,4")
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(
                f"{HOTELS_API_BASE}/hotels",
                headers={"Authorization": f"Bearer {HOTELS_API_KEY}"},
                params={"lat": round(lat, 5), "lon": round(lon, 5),
                        "radius": 5, "limit": 5, "stars": stars}
            )
            r.raise_for_status()
            data   = r.json()
            hotels = data.get("hotels") or data.get("data") or (data if isinstance(data, list) else [])
            logger.info(f"[hotel] hotels-api.com returned {len(hotels)} hotels")
            return hotels[:5]
    except Exception as e:
        logger.warning(f"[hotel] hotels-api.com error: {e}")
        return []


async def _groq_pick(destination: str, area: str, budget: str,
                     days: list, hotels_raw: list) -> dict:
    budget_label = {
        "low":    "budget (under ₹1500/night)",
        "medium": "mid-range (₹1500–4000/night)",
        "high":   "luxury (above ₹4000/night)",
    }.get(budget, "mid-range")

    if hotels_raw:
        lines   = "\n".join(
            f"  - {h.get('name', h.get('hotel_name', '?'))} "
            f"| stars: {h.get('stars', h.get('rating', '?'))} "
            f"| address: {h.get('address', h.get('location', ''))}"
            for h in hotels_raw
        )
        context = f"Here are real hotels found near {area}, {destination}:\n{lines}"
    else:
        context = f"No hotels from API. Suggest 5 real well-known hotels near {area}, {destination}."

    prompt = f"""{context}

Trip: {budget_label} traveller. Day(s): {', '.join(map(str, days))}.

Pick the BEST hotel and 4 alternatives.
Reply ONLY with valid JSON — no markdown, no explanation:
{{
  "hotel_name": "best pick",
  "alternatives": ["2nd", "3rd", "4th", "5th"],
  "area_name": "{area}",
  "stars": "3-star / 4-star etc",
  "price_range": "₹XXXX–₹XXXX/night",
  "why": "one sentence why this area is ideal",
  "tip": "one practical booking tip"
}}"""

    try:
        resp = await groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=400,
        )
        raw = resp.choices[0].message.content.strip()
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
        return json.loads(raw)
    except Exception as e:
        logger.warning(f"[hotel] Groq pick failed: {e}")
        first = hotels_raw[0] if hotels_raw else {}
        return {
            "hotel_name":   first.get("name", first.get("hotel_name", f"Hotel near {area}")),
            "alternatives": [h.get("name", "") for h in hotels_raw[1:4]],
            "area_name":    area,
            "stars":        str(first.get("stars", first.get("rating", "N/A"))),
            "price_range":  {"low": "₹500–₹1,500", "medium": "₹1,500–₹4,000",
                             "high": "₹4,000–₹12,000"}.get(budget, "₹1,500–₹4,000") + "/night",
            "why":          f"Central location for Day(s) {', '.join(map(str, days))}.",
            "tip":          "Search on MakeMyTrip or Goibibo for live rates.",
        }


async def _geocode(destination: str):
    try:
        async with httpx.AsyncClient(timeout=6) as c:
            r = await c.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": destination, "format": "json", "limit": 1},
                headers={"User-Agent": "ai-tourism-planner/1.0"},
            )
            d = r.json()
            if d: return float(d[0]["lat"]), float(d[0]["lon"])
    except Exception as e:
        logger.warning(f"[hotel] Geocode failed: {e}")
    return None, None


def _make_phase(num: int, days: list, lat, lon,
                picked: dict, hotels_raw: list) -> dict:
    clean = [{
        "name":    h.get("name")    or h.get("hotel_name") or "Unknown Hotel",
        "stars":   str(h.get("stars") or h.get("rating")  or ""),
        "address": h.get("address") or h.get("location")  or "",
        "lat":     h.get("lat")     or h.get("latitude")  or None,
        "lon":     h.get("lon")     or h.get("longitude") or None,
    } for h in hotels_raw]

    return {
        "phase":        num,
        "days":         days,
        "hotel_name":   picked.get("hotel_name",   ""),
        "alternatives": picked.get("alternatives", []),
        "hotels_list":  clean,
        "area_name":    picked.get("area_name",    ""),
        "stars":        picked.get("stars",        ""),
        "center_lat":   round(lat, 4) if lat else None,
        "center_lon":   round(lon, 4) if lon else None,
        "price_range":  picked.get("price_range",  ""),
        "why":          picked.get("why",          ""),
        "tip":          picked.get("tip",          ""),
    }


async def suggest_hotels(destination: str, days: int,
                         budget: str, itinerary: List[Any]) -> List[dict]:

    stops_with_coords = [s for s in itinerary if _get(s, "lat") and _get(s, "lon")]
    logger.info(f"[hotel] {len(itinerary)} stops, {len(stops_with_coords)} with coords")

    if not stops_with_coords:
        lat, lon = await _geocode(destination)
        area     = _area_name(lat, lon, destination)
        raw      = await _fetch_hotels_api(lat, lon, budget) if lat else []
        picked   = await _groq_pick(destination, area, budget, list(range(1, days + 1)), raw)
        return [_make_phase(1, list(range(1, days + 1)), lat, lon, picked, raw)]

    by_day: dict = {}
    for s in stops_with_coords:
        by_day.setdefault(int(_get(s, "day", 1)), []).append(s)

    sorted_days = sorted(by_day.keys())
    phase_size  = 3 if days >= 6 else 2 if days >= 3 else days
    phases      = []

    for i in range(0, len(sorted_days), phase_size):
        chunk  = sorted_days[i: i + phase_size]
        lats   = [_get(s, "lat") for d in chunk for s in by_day[d]]
        lons   = [_get(s, "lon") for d in chunk for s in by_day[d]]
        clat   = sum(lats) / len(lats)
        clon   = sum(lons) / len(lons)
        area   = _area_name(clat, clon, destination)
        raw    = await _fetch_hotels_api(clat, clon, budget)
        picked = await _groq_pick(destination, area, budget, chunk, raw)
        phases.append(_make_phase(len(phases) + 1, chunk, clat, clon, picked, raw))

    logger.info(f"[hotel] Built {len(phases)} phase(s)")
    return phases