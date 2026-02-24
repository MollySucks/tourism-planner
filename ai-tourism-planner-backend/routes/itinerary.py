import asyncio
import logging
import math
import re
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Body
from models.schemas import (
    TripRequest, ItineraryResponse, ItineraryMeta,
    ScheduledStop, PlaceCandidate, TimeSlot,
    PlaceEnrichRequest, PlaceEnrichResponse, UserRating
)
from services.llm_service import (
    generate_place_candidates_llm,
    suggest_alternates_llm,
    enrich_place_with_perplexity,
)
from services.places_service import geocode_city, geocode_place
from services.scheduler_service import build_day_slots, schedule_candidates
from services.weather_service import get_weather_forecast
from services.firebase_service import (
    save_itinerary, get_itinerary, update_itinerary,
    save_place_rating, get_user_itineraries
)

logger = logging.getLogger(__name__)
router  = APIRouter()

MAX_ENRICH = 15
MAX_PLACE_DISTANCE_KM = 60

_BEST_TIME_TO_SLOT: dict = {
    "morning":        "morning",
    "early morning":  "morning",
    "morning hours":  "morning",
    "sunrise":        "morning",
    "forenoon":       "morning",
    "afternoon":      "afternoon",
    "midday":         "afternoon",
    "noon":           "afternoon",
    "late morning":   "afternoon",
    "evening":        "evening",
    "sunset":         "evening",
    "dusk":           "evening",
    "late afternoon": "evening",
    "twilight":       "evening",
    "night":          "night",
    "nighttime":      "night",
    "after dark":     "night",
    "after sunset":   "night",
}

_NON_TOURIST_CATEGORIES: frozenset = frozenset({
    "college", "university", "institute", "institution",
    "school", "business school", "polytechnic",
    "hospital", "clinic", "bank",
    "government office", "government building",
    "police station", "fire station", "courthouse",
    "prison", "jail", "military base",
})

KNOWN_COORDS: dict[str, tuple[float, float]] = {
    # ── Madurai ──────────────────────────────────────────────────────
    "goripalayam dargah":                (9.9275,  78.1133),
    "uchi pillaiyar temple":             (9.9330,  78.1191),
    "vilachery pottery village":         (9.8973,  78.1476),
    "samanar hills":                     (9.9189,  78.0556),
    "aayiram kaal mandapam":             (9.9197,  78.1185),
    "nayak mahal thirumalai":            (9.9148,  78.1239),
    "madurai railway museum":            (9.9161,  78.1062),
    "madurai corporation ecopark":       (9.9355,  78.1382),
    # ── Kodaikanal — viewpoints / walks ──────────────────────────────
    "coakers walk kodaikanal":           (10.2301, 77.4940),
    "moir point":                        (10.2367, 77.4910),
    "moir point kodaikanal":             (10.2367, 77.4910),
    "moir point theni":                  (10.2367, 77.4910),
    "moier point":                       (10.2367, 77.4910),
    "moier point kodaikanal":            (10.2367, 77.4910),
    "echo point kodaikanal":             (10.2367, 77.4910),
    "echo point":                        (10.2367, 77.4910),
    "green valley view":                 (10.2355, 77.4952),
    "green valley view kodaikanal":      (10.2355, 77.4952),
    "mannavanur view point":             (10.1667, 77.4167),
    # ── Kodaikanal — lakes ────────────────────────────────────────────
    "berijam lake":                      (10.1700, 77.3990),
    "berijam lake kodaikanal":           (10.1700, 77.3990),
    "kodaikanal lake boathouse":         (10.2340, 77.4865),
    "kodaikanal lake boathouse kodaikan":(10.2340, 77.4865),
    # ── Kodaikanal — caves / rocks ────────────────────────────────────
    "dolmen circle kodaikanal":          (10.2381, 77.4891),
    "pillar rocks":                      (10.2227, 77.4804),
    "pillar rocks kodaikanal":           (10.2227, 77.4804),
    "guna cave":                         (10.2235, 77.4816),
    "guna cave kodaikanal":              (10.2235, 77.4816),
    # ── Kodaikanal — waterfalls ───────────────────────────────────────
    "silver cascade falls":              (10.2420, 77.5103),
    "silver cascade falls kodaikanal":   (10.2420, 77.5103),
    "bear shola falls":                  (10.2396, 77.4786),
    "bear shola falls kodaikanal":       (10.2396, 77.4786),
    "vattakanal falls":                  (10.2097, 77.4659),
    "vattakanal falls dindigul":         (10.2097, 77.4659),
    "liril falls":                       (10.2097, 77.4659),
    "fairy falls":                       (10.2237, 77.4668),
    "fairy falls kodaikanal":            (10.2237, 77.4668),
    "pambar falls":                      (10.1950, 77.4120),
    "thalaiyar falls":                   (10.1133, 77.4167),
    # ── Kodaikanal — parks / gardens ─────────────────────────────────
    "bryant park kodaikanal":            (10.2306, 77.4924),
    "bryant park entrance garden":       (10.2306, 77.4924),
    "chettiar park kodaikanal":          (10.2505, 77.4991),
    "kodai gardens":                     (10.2429, 77.4981),
    # ── Kodaikanal — religious / cultural ────────────────────────────
    "kurinji andavar temple":            (10.2532, 77.5020),
    "kurinji andavar temple kodaikanal": (10.2532, 77.5020),
    "la salette church":                 (10.2365, 77.4894),
    "la salette church kodaikanal":      (10.2365, 77.4894),
    "shembaganur museum":                (10.2340, 77.4940),
    "shembaganur museum of natural hist":(10.2340, 77.4940),
    # ── Kodaikanal — sports / recreation ─────────────────────────────
    "kodaikanal golf club":              (10.2145, 77.4708),
    "kodaikanal golf club kodaikanal":   (10.2145, 77.4708),
    "kodaikanal cricket club":           (10.2340, 77.4889),
    "kodaikanal cricket club kodaikana": (10.2340, 77.4889),
    # ── Kodaikanal — forests / trails ────────────────────────────────
    "pine forest kodaikanal":            (10.2134, 77.4586),
    # ── Kodaikanal — other ───────────────────────────────────────────
    "vattakanal viewpoint":              (10.2097, 77.4659),
    "vattakanal viewpoint dindigul":     (10.2097, 77.4659),
}

_KNOWN_KEYS: frozenset = frozenset(KNOWN_COORDS.keys())


def _coords_key(name: str) -> str:
    return re.sub(r'[^a-z0-9 ]', '', name.lower()).strip()[:35]


def _lookup_known(key: str) -> tuple[float, float] | None:
    fb = KNOWN_COORDS.get(key)
    if fb:
        return fb
    for k, v in KNOWN_COORDS.items():
        if k in key or key.startswith(k[:20]):
            return v
    return None


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.asin(math.sqrt(a))


def _canonical_name(name: str) -> str:
    base = name.split(",")[0].strip().lower()
    return re.sub(r'[^a-z0-9]', '', base)[:30]


def _filter_non_tourist_candidates(candidates: list) -> list:
    filtered, dropped = [], 0
    for c in candidates:
        cat = (c.get("category") or "").lower().strip()
        if cat in _NON_TOURIST_CATEGORIES:
            logger.info(f"[filter] dropping non-tourist: '{c.get('place_name')}' (cat='{cat}')")
            dropped += 1
        else:
            filtered.append(c)
    if dropped:
        logger.info(f"[filter] dropped {dropped} non-tourist candidate(s)")
    return filtered


def _dedup_candidates(candidates: list) -> list:
    seen: dict[str, dict] = {}
    for c in candidates:
        key = _canonical_name(c.get("place_name", ""))
        if key not in seen:
            seen[key] = c
        else:
            if int(c.get("priority", 3)) > int(seen[key].get("priority", 3)):
                seen[key] = c
    deduped = list(seen.values())
    removed = len(candidates) - len(deduped)
    if removed:
        logger.info(f"[dedup] removed {removed} duplicate(s) by name")
    return deduped


def _dedup_by_coords(candidates: list, radius_m: float = 100.0) -> list:
    kept: list[dict] = []
    radius_km = radius_m / 1000.0
    for c in candidates:
        c_lat, c_lon = c.get("lat"), c.get("lon")
        if c_lat is None or c_lon is None:
            kept.append(c)
            continue
        duplicate_of = None
        for existing in kept:
            e_lat, e_lon = existing.get("lat"), existing.get("lon")
            if e_lat is None or e_lon is None:
                continue
            if _haversine_km(c_lat, c_lon, e_lat, e_lon) <= radius_km:
                duplicate_of = existing
                break
        if duplicate_of is None:
            kept.append(c)
        else:
            c_pri  = int(c.get("priority", 3))
            ex_pri = int(duplicate_of.get("priority", 3))
            if c_pri > ex_pri:
                kept.remove(duplicate_of)
                kept.append(c)
    removed = len(candidates) - len(kept)
    if removed:
        logger.info(f"[coord-dedup] removed {removed} coord-duplicate(s)")
    return kept


def _remove_already_scheduled(unscheduled: list, scheduled: list) -> list:
    sched_names = {_canonical_name(s.get("place_name", "")) for s in scheduled}
    filtered    = [u for u in unscheduled if _canonical_name(u.get("place_name", "")) not in sched_names]
    removed     = len(unscheduled) - len(filtered)
    if removed:
        logger.info(f"[dedup] removed {removed} already-scheduled from unscheduled")
    return filtered


def _merge_enrich_data(candidate: dict, enrich_data: dict) -> dict:
    c = dict(candidate)
    if enrich_data.get("opening_hours"):
        c["opening_hours"] = enrich_data["opening_hours"]
    if enrich_data.get("closed_on") is not None:
        c["closed_on"] = enrich_data["closed_on"]
    if enrich_data.get("avg_visit_duration_hrs"):
        c["duration_hrs"] = float(enrich_data["avg_visit_duration_hrs"])
    if enrich_data.get("best_time_to_visit"):
        btt  = enrich_data["best_time_to_visit"].lower().strip()
        slot = _BEST_TIME_TO_SLOT.get(btt) or next(
            (v for k, v in _BEST_TIME_TO_SLOT.items() if k in btt), None
        )
        if slot:
            c["best_slot"] = slot
    if enrich_data.get("entry_fee_indian")  is not None:
        c["entry_fee"]         = enrich_data["entry_fee_indian"]
    if enrich_data.get("entry_fee_foreign") is not None:
        c["entry_fee_foreign"] = enrich_data["entry_fee_foreign"]
    if enrich_data.get("local_tip"):
        c["tip"]         = enrich_data["local_tip"]
    if enrich_data.get("nearby_food"):
        c["nearby_food"] = enrich_data["nearby_food"]
    return c


async def _enrich_all_candidates(candidates: list, destination: str) -> list:
    sem = asyncio.Semaphore(5)

    async def _enrich_one(c: dict) -> dict:
        async with sem:
            try:
                data = await enrich_place_with_perplexity(c.get("place_name", ""), destination)
                return _merge_enrich_data(c, data) if data else c
            except Exception as e:
                logger.warning(f"[enrich] skip '{c.get('place_name')}': {e}")
                return c

    sorted_cands = sorted(candidates, key=lambda x: -int(x.get("priority", 3)))
    to_enrich, rest = sorted_cands[:MAX_ENRICH], sorted_cands[MAX_ENRICH:]
    enriched = list(await asyncio.gather(*[_enrich_one(c) for c in to_enrich]))
    logger.info(f"[enrich] {len(enriched)} enriched, {len(rest)} kept as-is")
    return enriched + rest


def _compute_day_dates(travel_dates: str, days: int) -> dict:
    try:
        start = datetime.strptime(travel_dates, "%Y-%m-%d").date()
        return {i: start + timedelta(days=i - 1) for i in range(1, days + 1)}
    except ValueError as e:
        logger.warning(f"[gen] Could not parse travel_dates '{travel_dates}': {e}")
        return {}


async def _geocode_candidates(candidates, destination, city_lat, city_lon) -> list:
    out, dropped = [], 0
    for raw in candidates:
        c    = dict(raw) if isinstance(raw, dict) else raw.model_dump()
        name = c.get("place_name", "?")
        key  = _coords_key(name)
        lat, lon, source = None, None, "none"

        known = _lookup_known(key)
        if known:
            lat, lon = known
            source   = "known_coords_priority"

        if lat is None:
            try:
                coords = await geocode_place(place_name=name, city=destination)
            except Exception as ge:
                logger.debug(f"[geocode] skip '{name}': {ge}")
                coords = None
            if coords:
                api_lat, api_lon = coords["lat"], coords["lon"]
                dist = _haversine_km(city_lat, city_lon, api_lat, api_lon)
                if dist <= MAX_PLACE_DISTANCE_KM:
                    lat, lon = api_lat, api_lon
                    source   = f"api ({dist:.1f}km)"

        if lat is None:
            fb = _lookup_known(key)
            if fb:
                lat, lon = fb
                source   = "known_coords_fallback"

        if lat is None:
            c["lat"] = None
            c["lon"] = None
            out.append(c)
            continue

        dist_final = _haversine_km(city_lat, city_lon, lat, lon)
        if dist_final > MAX_PLACE_DISTANCE_KM:
            logger.warning(f"[geocode] DROPPING '{name}': {dist_final:.0f}km from {destination}")
            dropped += 1
            continue

        c["lat"], c["lon"] = lat, lon
        out.append(c)

    if dropped:
        logger.warning(f"[geocode] {dropped} dropped (>{MAX_PLACE_DISTANCE_KM}km)")
    return out


# ─────────────────────────────────────────────────────────────
# POST /api/itinerary/generate
# ─────────────────────────────────────────────────────────────
@router.post("/generate", response_model=ItineraryResponse)
async def generate_itinerary(req: TripRequest):
    try:
        logger.info(f"[gen] {req.destination} | {req.days}d | {req.travel_type.value} | {req.mood.value}")

        city_coords = await geocode_city(req.destination)
        if not city_coords:
            logger.warning(f"[gen] Could not geocode city '{req.destination}'")
            city_lat, city_lon = None, None
        else:
            city_lat = city_coords["lat"]
            city_lon = city_coords["lon"]

        raw_candidates = await generate_place_candidates_llm(req)
        raw_candidates = _dedup_candidates(
            [c if isinstance(c, dict) else c.model_dump() for c in raw_candidates]
        )
        raw_candidates = _filter_non_tourist_candidates(raw_candidates)

        if city_lat is not None:
            candidates = await _geocode_candidates(raw_candidates, req.destination, city_lat, city_lon)
        else:
            candidates = [c if isinstance(c, dict) else c.model_dump() for c in raw_candidates]

        candidates = _dedup_by_coords(candidates, radius_m=100.0)
        candidates = await _enrich_all_candidates(candidates, req.destination)

        slots     = build_day_slots(req.days)
        day_dates = _compute_day_dates(req.travel_dates, req.days) if req.travel_dates else {}

        scheduled, unscheduled = schedule_candidates(
            candidates, slots,
            avoid_crowded=req.avoid_crowded,
            accessibility_needs=req.accessibility_needs,
            day_dates=day_dates or None,
        )
        unscheduled = _remove_already_scheduled(unscheduled, scheduled)

        if unscheduled:
            still_unscheduled = []
            for failed in unscheduled:
                slot_name  = failed.get("best_slot", "morning")
                failed_dur = int(float(failed.get("duration_hrs", 1.0)) * 60)
                free_slot_caps: list[tuple[str, int]] = []
                seen_slots: set[str] = set()
                for s in slots:
                    sn, rm = s["slot_name"], s["remaining_mins"]
                    if rm >= failed_dur and sn not in seen_slots:
                        seen_slots.add(sn)
                        free_slot_caps.append((sn, rm))
                free_slot_caps.sort(key=lambda x: x[1], reverse=True)
                free_slots_ordered = [sn for sn, _ in free_slot_caps]

                alts = await suggest_alternates_llm(
                    destination=req.destination,
                    failed_place=failed,
                    scheduled_places=scheduled,
                    slot_name=slot_name,
                    free_slots=free_slots_ordered or None,
                )
                if not alts:
                    still_unscheduled.append(failed)
                    continue

                if city_lat is not None:
                    enriched_alts = await _geocode_candidates(alts, req.destination, city_lat, city_lon)
                else:
                    enriched_alts = [dict(a) if isinstance(a, dict) else a.model_dump() for a in alts]

                enriched_alts = await _enrich_all_candidates(enriched_alts, req.destination)
                enriched_alts = _dedup_candidates(enriched_alts)
                enriched_alts = _filter_non_tourist_candidates(enriched_alts)
                enriched_alts = _dedup_by_coords(enriched_alts, radius_m=100.0)
                for a in enriched_alts:
                    a["is_alternate"] = True

                alt_sched, alt_unsched = schedule_candidates(
                    enriched_alts, slots,
                    avoid_crowded=req.avoid_crowded,
                    accessibility_needs=req.accessibility_needs,
                    day_dates=day_dates or None,
                )
                scheduled.extend(alt_sched)
                if alt_unsched:
                    alt_unsched = _remove_already_scheduled(alt_unsched, scheduled)
                    still_unscheduled.extend(alt_unsched)

            unscheduled = still_unscheduled

        weather_warnings = []
        if req.travel_dates:
            try:
                forecast = await get_weather_forecast(req.destination, req.days)
                weather_warnings = [f["warning"] for f in forecast if f.get("warning")]
            except Exception as we:
                logger.warning(f"Weather skipped: {we}")

        slot_template = [
            TimeSlot(
                slot_id=s["slot_id"], day=s["day"],
                slot_name=s["slot_name"],
                start_time=s["start_time"], end_time=s["end_time"],
                available_mins=s["available_mins"],
                remaining_mins=s["remaining_mins"],
                meal_gap_after=s.get("meal_gap_after")
            )
            for s in slots
        ]

        stops_out: list[ScheduledStop] = []
        for s in sorted(scheduled, key=lambda x: (x["day"], x["start_time"])):
            try:
                stops_out.append(ScheduledStop(**s))
            except Exception as ve:
                logger.warning(f"Stop skipped (validation): {ve}")

        unscheduled_out = None
        if unscheduled:
            unscheduled_out = []
            for u in unscheduled:
                try:
                    unscheduled_out.append(PlaceCandidate(**u) if isinstance(u, dict) else u)
                except Exception:
                    pass

        unverified = sum(1 for s in stops_out if s.opening_hours_unverified)
        meta = ItineraryMeta(
            destination=req.destination, days=req.days,
            travel_type=req.travel_type.value, budget=req.budget.value,
            mood=req.mood.value, total_places=len(stops_out),
            unscheduled_count=len(unscheduled),
            hours_unverified_count=unverified,
        )

        logger.info(f"[gen] Done: {len(stops_out)} stops | {len(unscheduled)} unscheduled")
        return ItineraryResponse(
            success=True, meta=meta,
            slot_template=slot_template,
            itinerary=stops_out,
            unscheduled=unscheduled_out,
            weather_warnings=weather_warnings or None,
        )

    except Exception as e:
        logger.error(f"[gen] {type(e).__name__}: {e}")
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")


# ─────────────────────────────────────────────────────────────
# POST /api/itinerary/suggest   ← Smart alternate recommendations
# ─────────────────────────────────────────────────────────────
@router.post("/suggest")
async def suggest_alternates(req: dict = Body(...)):
    """
    Returns AI-generated alternate place suggestions for a given stop/slot.
    Called when user clicks Swap in Customize Mode.
    """
    try:
        destination      = req.get("destination", "")
        slot_name        = req.get("slot_name", "morning")
        failed_place     = req.get("current_stop", {})
        scheduled_places = req.get("scheduled_places", [])
        free_slots       = req.get("free_slots", [slot_name])

        if not destination:
            raise HTTPException(status_code=400, detail="destination is required")

        logger.info(
            f"[suggest] dest={destination} slot={slot_name} "
            f"replacing='{failed_place.get('place_name', '?')}'"
        )

        alts = await suggest_alternates_llm(
            destination=destination,
            failed_place=failed_place,
            scheduled_places=scheduled_places,
            slot_name=slot_name,
            free_slots=free_slots,
        )
        if not alts:
            return {"success": True, "alternates": [], "count": 0}

        city_coords = await geocode_city(destination)
        if city_coords:
            city_lat = city_coords["lat"]
            city_lon = city_coords["lon"]
            alts = await _geocode_candidates(
                [dict(a) if isinstance(a, dict) else a.model_dump() for a in alts],
                destination, city_lat, city_lon
            )
        else:
            alts = [dict(a) if isinstance(a, dict) else a.model_dump() for a in alts]

        alts = await _enrich_all_candidates(alts, destination)
        alts = _dedup_candidates(alts)
        alts = _filter_non_tourist_candidates(alts)
        alts = _dedup_by_coords(alts, radius_m=100.0)

        logger.info(f"[suggest] returning {len(alts)} alternates")
        return {"success": True, "alternates": alts, "count": len(alts)}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[suggest] {type(e).__name__}: {e}")
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")


# ─────────────────────────────────────────────────────────────
# POST /api/itinerary/enrich
# ─────────────────────────────────────────────────────────────
@router.post("/enrich", response_model=PlaceEnrichResponse)
async def enrich_place(req: PlaceEnrichRequest):
    try:
        data = await enrich_place_with_perplexity(req.place_name, req.city)
        return PlaceEnrichResponse(place_name=req.place_name, city=req.city, **data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")


# ─────────────────────────────────────────────────────────────
# POST /api/itinerary/save
# ─────────────────────────────────────────────────────────────
@router.post("/save")
async def save_user_itinerary(user_id: str, itinerary: dict = Body(...)):
    try:
        doc_id = await save_itinerary(user_id, itinerary)
        return {"success": True, "itinerary_id": doc_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")


# ─────────────────────────────────────────────────────────────
# PATCH /api/itinerary/update/{itinerary_id}
# ─────────────────────────────────────────────────────────────
@router.patch("/update/{itinerary_id}")
async def update_saved_itinerary(itinerary_id: str, patch: dict = Body(...)):
    """
    Update existing itinerary after user drag-and-drop / swap customization.
    Uses merge=True — does NOT create a new Firestore document.
    """
    try:
        ok = await update_itinerary(itinerary_id, patch)
        return {"success": True, "itinerary_id": itinerary_id, "updated": ok}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")


# ─────────────────────────────────────────────────────────────
# GET /api/itinerary/user/{user_id}
# ─────────────────────────────────────────────────────────────
@router.get("/user/{user_id}")
async def get_user_saved_itineraries(user_id: str):
    try:
        itineraries = await get_user_itineraries(user_id)
        return {"success": True, "itineraries": itineraries, "count": len(itineraries)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")


# ─────────────────────────────────────────────────────────────
# GET /api/itinerary/{itinerary_id}
# ─────────────────────────────────────────────────────────────
@router.get("/{itinerary_id}")
async def get_saved_itinerary(itinerary_id: str):
    data = await get_itinerary(itinerary_id)
    if not data:
        raise HTTPException(status_code=404, detail="Itinerary not found")
    # data = { id, user_id, itinerary: {...actual...}, created_at, updated_at }
    # Unwrap the nested itinerary so frontend gets the actual response object
    actual = data.get("itinerary", data)
    return {"success": True, "itinerary": actual}


# ─────────────────────────────────────────────────────────────
# POST /api/itinerary/rate
# ─────────────────────────────────────────────────────────────
@router.post("/rate")
async def rate_place(rating: UserRating):
    try:
        await save_place_rating(rating.user_id, rating.place_id, rating.rating, rating.review or "")
        return {"success": True, "message": "Rating saved"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")

# ─────────────────────────────────────────────────────────────
# Helper: parse "HH:MM" → total minutes from midnight
# ─────────────────────────────────────────────────────────────
def _parse_time_to_mins(t: str) -> int | None:
    """'09:30' → 570"""
    try:
        h, m = t.strip().split(":")
        return int(h) * 60 + int(m)
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────
# Helper: parse opening_hours string → (open_mins, close_mins)
# ─────────────────────────────────────────────────────────────
def _parse_opening_range(opening_hours: str) -> tuple[int, int] | None:
    """
    Handles formats like:
      '09:00 - 18:00'
      '9:00 AM - 6:00 PM'
      '6:00 AM - 9:00 PM'
    """
    try:
        oh = opening_hours.strip().lower()
        # Remove AM/PM and normalise
        import re as _re
        parts = _re.split(r'[-–to]', oh)
        if len(parts) < 2:
            return None

        def _to_mins(s: str) -> int:
            s = s.strip().replace("am","").replace("pm","").strip()
            h, m = (s.split(":") + ["0"])[:2]
            base = int(h) * 60 + int(m)
            # crude PM fix: if original had pm and hour < 12
            if "pm" in opening_hours.lower() and int(h) < 12:
                # check if this part had pm
                pass
            return base

        open_mins  = _to_mins(parts[0])
        close_mins = _to_mins(parts[1])
        return (open_mins, close_mins)
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────
# Helper: slot name → (start_mins, end_mins, available_mins)
# ─────────────────────────────────────────────────────────────
_SLOT_WINDOWS: dict[str, tuple[int, int]] = {
    "morning":   (6 * 60,      12 * 60),      # 06:00–12:00
    "afternoon": (12 * 60,     17 * 60),      # 12:00–17:00
    "evening":   (17 * 60,     21 * 60),      # 17:00–21:00
    "night":     (21 * 60,     24 * 60),      # 21:00–24:00
}


# ─────────────────────────────────────────────────────────────
# POST /api/itinerary/validate-place
# ─────────────────────────────────────────────────────────────
@router.post("/validate-place")
async def validate_place_for_slot(req: dict = Body(...)) -> dict:
    """
    Validate whether a new place can be added to a specific
    day/slot without breaking scheduling constraints.

    Request body:
    {
      "place":         { place_name, duration_hrs, opening_hours,
                         closed_on, best_slot, entry_fee,
                         lat, lon, category, accessibility },
      "target_day":    1,
      "target_slot":   "morning",
      "day_date":      "2026-03-01",      ← optional (for closed_on check)
      "slot_stops":    [...existing stops in that slot...],
      "prev_stop":     { ...last stop in previous slot },   ← optional
      "next_stop":     { ...first stop in next slot },      ← optional
      "all_stops":     [...all stops across all days],
      "budget":        "medium",                            ← optional
      "accessibility_needs": false                          ← optional
    }
    """
    conflicts: list[dict] = []   # {type, severity, message, detail}
    warnings:  list[dict] = []   # non-blocking issues

    place            = req.get("place", {})
    target_slot      = (req.get("target_slot") or "morning").lower()
    target_day       = int(req.get("target_day") or 1)
    day_date         = req.get("day_date")
    slot_stops       = req.get("slot_stops", [])      # stops already in this slot
    prev_stop        = req.get("prev_stop")            # last stop before this slot
    next_stop        = req.get("next_stop")            # first stop after this slot
    all_stops        = req.get("all_stops", [])
    budget           = (req.get("budget") or "medium").lower()
    accessibility_needs = bool(req.get("accessibility_needs", False))

    place_name    = place.get("place_name", "?")
    duration_hrs  = float(place.get("duration_hrs") or 1.0)
    duration_mins = int(duration_hrs * 60)
    opening_hours = place.get("opening_hours") or ""
    closed_on     = [c.lower() for c in (place.get("closed_on") or [])]
    best_slot     = (place.get("best_slot") or "").lower()
    entry_fee     = place.get("entry_fee")           # int or None
    p_lat         = place.get("lat")
    p_lon         = place.get("lon")
    p_accessible  = place.get("accessibility", True) # assume true if unknown

    slot_window   = _SLOT_WINDOWS.get(target_slot, (6 * 60, 24 * 60))
    slot_start_m  = slot_window[0]
    slot_end_m    = slot_window[1]
    slot_capacity = slot_end_m - slot_start_m        # total mins in slot


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 1 — Duration vs Slot Capacity
    # ═══════════════════════════════════════════════════════
    already_used = sum(
        int(float(s.get("duration_hrs", 1)) * 60)
        for s in slot_stops
    )
    # Add travel between existing stops (~15 min each gap)
    travel_overhead = max(0, len(slot_stops) - 1) * 15
    remaining_mins  = slot_capacity - already_used - travel_overhead

    if duration_mins > remaining_mins:
        conflicts.append({
            "type":     "slot_capacity",
            "severity": "error",
            "message":  f"Not enough time in {target_slot} slot",
            "detail":   (
                f"'{place_name}' needs {duration_mins}min but only "
                f"{remaining_mins}min remaining in {target_slot} "
                f"({slot_capacity}min total − {already_used}min used "
                f"− ~{travel_overhead}min travel overhead)"
            )
        })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 2 — Opening Hours vs Slot Window
    # ═══════════════════════════════════════════════════════
    if opening_hours:
        oh_range = _parse_opening_range(opening_hours)
        if oh_range:
            open_m, close_m = oh_range
            # Slot must overlap with opening window
            overlap_start = max(slot_start_m, open_m)
            overlap_end   = min(slot_end_m,   close_m)
            overlap_mins  = overlap_end - overlap_start

            if overlap_mins <= 0:
                conflicts.append({
                    "type":     "opening_hours",
                    "severity": "error",
                    "message":  f"Closed during {target_slot} slot",
                    "detail":   (
                        f"'{place_name}' opens {opening_hours} but "
                        f"{target_slot} slot runs "
                        f"{slot_start_m//60:02d}:{slot_start_m%60:02d}–"
                        f"{slot_end_m//60:02d}:{slot_end_m%60:02d} — no overlap"
                    )
                })
            elif overlap_mins < duration_mins:
                conflicts.append({
                    "type":     "opening_hours",
                    "severity": "error",
                    "message":  f"Not enough open time in {target_slot}",
                    "detail":   (
                        f"'{place_name}' is only open for {overlap_mins}min "
                        f"during {target_slot} but visit needs {duration_mins}min. "
                        f"Opening hours: {opening_hours}"
                    )
                })
            elif overlap_mins < duration_mins + 30:
                warnings.append({
                    "type":    "opening_hours",
                    "message": f"Tight opening window — only {overlap_mins}min overlap",
                    "detail":  f"Visit is {duration_mins}min, consider arriving early"
                })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 3 — Closed on This Day of Week
    # ═══════════════════════════════════════════════════════
    if closed_on and day_date:
        try:
            day_name = datetime.strptime(day_date, "%Y-%m-%d").strftime("%A").lower()
            if day_name in closed_on:
                conflicts.append({
                    "type":     "closed_day",
                    "severity": "error",
                    "message":  f"Closed on {day_name.capitalize()}",
                    "detail":   (
                        f"'{place_name}' is closed on "
                        f"{', '.join(c.capitalize() for c in closed_on)}. "
                        f"Your visit is on {day_name.capitalize()}."
                    )
                })
        except ValueError:
            pass


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 4 — Time Gap: Previous Stop End → New Place Start
    # ═══════════════════════════════════════════════════════
    # The last stop in the current slot (or prev_stop from prior slot)
    immediate_predecessor = slot_stops[-1] if slot_stops else prev_stop

    if immediate_predecessor:
        pred_end_str   = immediate_predecessor.get("end_time", "")
        pred_end_mins  = _parse_time_to_mins(pred_end_str)
        pred_name      = immediate_predecessor.get("place_name", "previous stop")
        pred_lat       = immediate_predecessor.get("lat")
        pred_lon       = immediate_predecessor.get("lon")

        if pred_end_mins is not None:
            # Estimate travel time (use haversine if coords available)
            travel_mins = 15  # default
            if pred_lat and pred_lon and p_lat and p_lon:
                dist_km    = _haversine_km(pred_lat, pred_lon, p_lat, p_lon)
                travel_mins = max(5, int(dist_km * 3))  # ~20 km/h city speed
                travel_mins = min(travel_mins, 120)      # cap at 2h

            earliest_start = pred_end_mins + travel_mins
            earliest_start_str = f"{earliest_start//60:02d}:{earliest_start%60:02d}"

            if earliest_start > slot_end_m - duration_mins:
                conflicts.append({
                    "type":     "time_gap_before",
                    "severity": "error",
                    "message":  f"Cannot fit after '{pred_name}'",
                    "detail":   (
                        f"'{pred_name}' ends at {pred_end_str}. "
                        f"Travel time: ~{travel_mins}min. "
                        f"Earliest start for '{place_name}': {earliest_start_str}. "
                        f"But {target_slot} slot ends at "
                        f"{slot_end_m//60:02d}:{slot_end_m%60:02d} — "
                        f"no room for {duration_mins}min visit."
                    )
                })
            elif travel_mins > 45:
                warnings.append({
                    "type":    "long_travel",
                    "message": f"Long travel from '{pred_name}': ~{travel_mins}min",
                    "detail":  (
                        f"Distance ~{dist_km:.1f}km. Consider reordering stops "
                        f"to reduce travel."
                    ) if (pred_lat and p_lat) else
                    f"Estimated ~{travel_mins}min travel between stops"
                })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 5 — Time Gap: New Place End → Next Stop Start
    # ═══════════════════════════════════════════════════════
    immediate_successor = next_stop  # first stop of next slot or manually provided

    if immediate_successor:
        succ_start_str  = immediate_successor.get("start_time", "")
        succ_start_mins = _parse_time_to_mins(succ_start_str)
        succ_name       = immediate_successor.get("place_name", "next stop")
        succ_lat        = immediate_successor.get("lat")
        succ_lon        = immediate_successor.get("lon")

        if succ_start_mins is not None:
            travel_to_next = 15
            if p_lat and p_lon and succ_lat and succ_lon:
                dist_km2       = _haversine_km(p_lat, p_lon, succ_lat, succ_lon)
                travel_to_next = max(5, int(dist_km2 * 3))
                travel_to_next = min(travel_to_next, 120)

            # Latest we can START this place so we finish in time for next stop
            latest_end   = succ_start_mins - travel_to_next
            latest_start = latest_end - duration_mins
            latest_start_str = f"{latest_start//60:02d}:{latest_start%60:02d}"

            if latest_start < slot_start_m:
                conflicts.append({
                    "type":     "time_gap_after",
                    "severity": "error",
                    "message":  f"Cannot finish before '{succ_name}' starts",
                    "detail":   (
                        f"'{succ_name}' starts at {succ_start_str}. "
                        f"Travel time to it: ~{travel_to_next}min. "
                        f"To make it in time, '{place_name}' must start by "
                        f"{latest_start_str} — but {target_slot} slot only "
                        f"begins at {slot_start_m//60:02d}:{slot_start_m%60:02d}."
                    )
                })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 6 — Duplicate in Schedule
    # ═══════════════════════════════════════════════════════
    existing_names = [
        re.sub(r'[^a-z0-9]', '', s.get("place_name", "").lower())
        for s in all_stops
    ]
    new_name_key = re.sub(r'[^a-z0-9]', '', place_name.lower())
    if new_name_key in existing_names:
        conflicts.append({
            "type":     "duplicate",
            "severity": "error",
            "message":  f"'{place_name}' already in schedule",
            "detail":   (
                f"This place appears to already exist in the itinerary. "
                f"Remove the existing entry first."
            )
        })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 7 — Best Slot Mismatch (warning only)
    # ═══════════════════════════════════════════════════════
    if best_slot and best_slot != target_slot:
        warnings.append({
            "type":    "best_slot_mismatch",
            "message": f"Best visited in {best_slot}, not {target_slot}",
            "detail":  (
                f"'{place_name}' is recommended for the {best_slot}. "
                f"You're adding it to {target_slot}. "
                f"Experience may be suboptimal (e.g. bad lighting, crowds)."
            )
        })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 8 — Accessibility
    # ═══════════════════════════════════════════════════════
    if accessibility_needs and p_accessible is False:
        conflicts.append({
            "type":     "accessibility",
            "severity": "error",
            "message":  f"'{place_name}' may not be accessible",
            "detail":   (
                f"Accessibility needs are enabled but this place is not "
                f"marked as wheelchair/accessibility friendly."
            )
        })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 9 — Budget vs Entry Fee
    # ═══════════════════════════════════════════════════════
    if entry_fee is not None and entry_fee > 0:
        fee_limits = {"low": 100, "medium": 500, "high": 9999}
        limit = fee_limits.get(budget, 9999)
        if entry_fee > limit:
            warnings.append({
                "type":    "budget",
                "message": f"Entry fee ₹{entry_fee} exceeds {budget} budget",
                "detail":  (
                    f"Your budget is set to '{budget}' (up to ₹{limit}). "
                    f"'{place_name}' costs ₹{entry_fee} to enter."
                )
            })


    # ═══════════════════════════════════════════════════════
    # CONSTRAINT 10 — Too Many Stops in Slot (fatigue)
    # ═══════════════════════════════════════════════════════
    if len(slot_stops) >= 4:
        warnings.append({
            "type":    "slot_overloaded",
            "message": f"{target_slot} already has {len(slot_stops)} stops",
            "detail":  (
                f"Adding more than 4 stops to a single slot may feel rushed. "
                f"Consider moving some to another slot."
            )
        })


    # ═══════════════════════════════════════════════════════
    # RESULT
    # ═══════════════════════════════════════════════════════
    valid = len(conflicts) == 0

    # Estimate start/end times if valid
    estimated_start = None
    estimated_end   = None
    if valid and immediate_predecessor:
        pred_end_m = _parse_time_to_mins(
            immediate_predecessor.get("end_time", "") or ""
        )
        if pred_end_m is not None:
            start_m = pred_end_m + 15  # default travel
            end_m   = start_m + duration_mins
            estimated_start = f"{start_m//60:02d}:{start_m%60:02d}"
            estimated_end   = f"{end_m//60:02d}:{end_m%60:02d}"

    logger.info(
        f"[validate] '{place_name}' → {target_slot} day{target_day}: "
        f"valid={valid} conflicts={len(conflicts)} warnings={len(warnings)}"
    )

    return {
        "valid":           valid,
        "place_name":      place_name,
        "target_slot":     target_slot,
        "target_day":      target_day,
        "conflicts":       conflicts,
        "warnings":        warnings,
        "estimated_start": estimated_start,
        "estimated_end":   estimated_end,
        "remaining_mins_in_slot": remaining_mins if valid else None,
    }


