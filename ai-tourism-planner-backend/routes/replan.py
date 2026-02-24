import logging
import re
from datetime import datetime, timedelta
from fastapi import APIRouter, Body, HTTPException
from services.weather_service import get_weather_forecast
from services.llm_service import suggest_indoor_alternatives_llm
from routes.itinerary import _haversine_km, _parse_time_to_mins, _SLOT_WINDOWS

logger = logging.getLogger(__name__)
router = APIRouter()

_OUTDOOR_KEYWORDS = [
    "beach","park","garden","lake","hill","falls","waterfall","fort",
    "ruins","viewpoint","forest","wildlife","trek","valley","cave",
    "river","dam","reservoir","outdoor","nature","zoo","botanical"
]

def _is_outdoor(stop: dict) -> bool:
    cat  = (stop.get("category") or "").lower()
    name = (stop.get("place_name") or "").lower()
    return any(k in cat or k in name for k in _OUTDOOR_KEYWORDS)

def _fmt(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"

def _day_dates(travel_dates: str, days: int) -> dict[int, str]:
    out = {}
    try:
        base = datetime.strptime(travel_dates, "%Y-%m-%d").date()
        for i in range(1, days + 1):
            out[i] = (base + timedelta(days=i - 1)).strftime("%Y-%m-%d")
    except Exception:
        pass
    return out


# ─────────────────────────────────────────────────────────────
# POST /api/replan/weather
# ─────────────────────────────────────────────────────────────
@router.post("/weather")
async def weather_replan(req: dict = Body(...)):
    itinerary_obj = req.get("itinerary", {})
    destination   = req.get("destination", "")
    travel_dates  = req.get("travel_dates")
    days          = int(req.get("days", 1))

    if not destination:
        raise HTTPException(400, "destination required")

    stops       = list(itinerary_obj.get("itinerary", []))
    unscheduled = list(itinerary_obj.get("unscheduled") or [])

    # ── 1. Fetch forecast ────────────────────────────────────
    try:
        forecast = await get_weather_forecast(destination, days)
    except Exception as e:
        raise HTTPException(500, f"Weather fetch failed: {e}")

    dd = _day_dates(travel_dates, days) if travel_dates else {}

    # Map forecast to day numbers by date
    forecast_by_day: dict[int, dict] = {}
    for i, fc in enumerate(forecast):
        day_num = i + 1
        forecast_by_day[day_num] = fc

    changes    = []
    banners    = []
    new_stops  = list(stops)

    BAD_WORDS = ["rain", "storm", "thunder", "drizzle", "heavy", "flood", "cyclone"]

    for day_num, fc in forecast_by_day.items():
        conds   = [c.lower() for c in (fc.get("conditions") or [])]
        is_bad  = any(w in c for c in conds for w in BAD_WORDS)
        if not is_bad:
            continue

        cond_str = ", ".join(c.title() for c in conds)

        # ── 2. Find outdoor stops this day ───────────────────
        outdoor_today = [
            s for s in new_stops
            if int(s.get("day", 0)) == day_num and _is_outdoor(s)
        ]
        if not outdoor_today:
            banners.append({
                "day":     day_num,
                "type":    "info",
                "message": f"🌧 {cond_str} expected Day {day_num} — no outdoor stops affected"
            })
            continue

        # ── 3. Ask LLM for indoor alternatives ───────────────
        try:
            alts = await suggest_indoor_alternatives_llm(
                destination=destination,
                outdoor_stops=outdoor_today,
                weather_reason=cond_str,
                scheduled_places=new_stops
            )
        except Exception as e:
            logger.warning(f"[replan/weather] LLM failed: {e}")
            alts = []

        replaced_count = 0
        for i, os_ in enumerate(outdoor_today):
            alt = alts[i] if i < len(alts) else None
            if not alt:
                continue
            idx = next((j for j, s in enumerate(new_stops)
                        if s.get("place_name") == os_.get("place_name")), None)
            if idx is None:
                continue
            new_stops[idx] = {
                **os_,
                **alt,
                "day":               os_["day"],
                "slot_name":         os_.get("slot_name", "afternoon"),
                "start_time":        os_.get("start_time", "--:--"),
                "end_time":          os_.get("end_time", "--:--"),
                "weather_replaced":  True,
                "replaced_original": os_.get("place_name"),
            }
            changes.append({
                "day":         day_num,
                "original":    os_.get("place_name"),
                "replacement": alt.get("place_name"),
                "slot":        os_.get("slot_name"),
                "reason":      f"Outdoor place replaced due to {cond_str}",
            })
            replaced_count += 1

        if replaced_count:
            banners.append({
                "day":     day_num,
                "type":    "warning",
                "message": (f"🌧 {cond_str} expected Day {day_num} — "
                            f"moved {replaced_count} outdoor stop"
                            f"{'s' if replaced_count > 1 else ''} indoors")
            })
        else:
            banners.append({
                "day":     day_num,
                "type":    "warn_no_alt",
                "message": (f"🌧 {cond_str} expected Day {day_num} — "
                            f"{len(outdoor_today)} outdoor stop"
                            f"{'s' if len(outdoor_today) > 1 else ''} flagged "
                            f"but no indoor alternatives found")
            })

    updated = {**itinerary_obj, "itinerary": new_stops}
    logger.info(f"[replan/weather] {len(changes)} replacements")
    return {
        "success":           True,
        "updated_itinerary": updated,
        "changes":           changes,
        "banners":           banners,
        "total_replaced":    len(changes),
        "no_bad_weather":    len(changes) == 0 and not banners,
    }


# ─────────────────────────────────────────────────────────────
# POST /api/replan/extend-slot
# ─────────────────────────────────────────────────────────────
@router.post("/extend-slot")
async def extend_slot(req: dict = Body(...)):
    itinerary_obj = req.get("itinerary", {})
    day           = int(req.get("day", 1))
    slot          = (req.get("slot") or "evening").lower()
    extra_mins    = int(req.get("extra_mins", 60))

    stops       = list(itinerary_obj.get("itinerary", []))
    unscheduled = list(itinerary_obj.get("unscheduled") or [])

    if not unscheduled:
        return {"success": False, "message": "No unscheduled places to add", "added": None}

    # Last end time in slot
    slot_stops = sorted(
        [s for s in stops if int(s.get("day", 0)) == day and s.get("slot_name") == slot],
        key=lambda s: s.get("start_time") or "00:00"
    )
    slot_window   = _SLOT_WINDOWS.get(slot, (6 * 60, 24 * 60))
    current_end_m = slot_window[1]
    if slot_stops:
        parsed = _parse_time_to_mins(slot_stops[-1].get("end_time") or "")
        if parsed:
            current_end_m = parsed

    # Find best fitting unscheduled stop
    best = None
    best_score = -1
    for u in unscheduled:
        dur = int(float(u.get("duration_hrs", 1)) * 60)
        if dur > extra_mins - 15:   # need 15 min travel buffer
            continue
        score = int(u.get("priority", 3))
        if u.get("best_slot") == slot:
            score += 3
        if score > best_score:
            best_score = score
            best = u

    if not best:
        return {
            "success": False,
            "message": f"No unscheduled place fits in {extra_mins} extra minutes",
            "added":   None
        }

    start_m  = current_end_m + 15
    dur_mins = int(float(best.get("duration_hrs", 1)) * 60)
    end_m    = start_m + dur_mins

    new_stop = {
        **best,
        "day":                   day,
        "slot_name":             slot,
        "start_time":            _fmt(start_m),
        "end_time":              _fmt(end_m),
        "travel_mins_from_prev": 15,
        "is_alternate":          False,
        "added_via_extend":      True,
    }

    new_stops       = stops + [new_stop]
    new_unscheduled = [u for u in unscheduled
                       if u.get("place_name") != best.get("place_name")]

    updated = {**itinerary_obj, "itinerary": new_stops, "unscheduled": new_unscheduled}
    logger.info(f"[replan/extend] Added '{best.get('place_name')}' → day{day}/{slot}")
    return {
        "success":           True,
        "updated_itinerary": updated,
        "added":             new_stop,
        "message":           (f"Added '{best.get('place_name')}' to "
                              f"Day {day} {slot} "
                              f"({_fmt(start_m)}–{_fmt(end_m)})")
    }


# ─────────────────────────────────────────────────────────────
# POST /api/replan/swap-days
# ─────────────────────────────────────────────────────────────
@router.post("/swap-days")
async def swap_days(req: dict = Body(...)):
    itinerary_obj = req.get("itinerary", {})
    day_a         = int(req.get("day_a", 1))
    day_b         = int(req.get("day_b", 2))
    travel_dates  = req.get("travel_dates")

    if day_a == day_b:
        return {"success": False, "message": "Cannot swap a day with itself"}

    stops = list(itinerary_obj.get("itinerary", []))
    days  = int((itinerary_obj.get("meta") or {}).get("days", 7))
    dd    = _day_dates(travel_dates, days) if travel_dates else {}

    # Swap day numbers
    new_stops = []
    for s in stops:
        sc = dict(s)
        d  = int(sc.get("day", 0))
        if d == day_a:
            sc["day"] = day_b
        elif d == day_b:
            sc["day"] = day_a
        new_stops.append(sc)

    # Re-check closed_on after swap
    conflicts = []
    for s in new_stops:
        d         = int(s.get("day", 0))
        closed_on = [c.lower() for c in (s.get("closed_on") or [])]
        if not closed_on or d not in dd:
            continue
        day_name = datetime.strptime(dd[d], "%Y-%m-%d").strftime("%A").lower()
        if day_name in closed_on:
            conflicts.append({
                "day":        d,
                "place_name": s.get("place_name"),
                "reason":     (f"Closed on {day_name.capitalize()} "
                               f"(moved to Day {d} after swap)"),
            })

    updated = {**itinerary_obj, "itinerary": new_stops}
    msg = f"✅ Day {day_a} ↔ Day {day_b} swapped"
    if conflicts:
        msg += (f" — ⚠️ {len(conflicts)} place"
                f"{'s' if len(conflicts) > 1 else ''} may be closed on new day")

    logger.info(f"[replan/swap] day{day_a}↔day{day_b}: {len(conflicts)} conflicts")
    return {
        "success":           True,
        "updated_itinerary": updated,
        "conflicts":         conflicts,
        "message":           msg,
        "swapped_days":      [day_a, day_b],
    }
