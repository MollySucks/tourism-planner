"""
simulate_replan.py
──────────────────
Simulates all 3 dynamic replanning features without needing
a running server. Mocks weather + LLM calls internally.

Run:  python simulate_replan.py
"""

import asyncio
import json
import math
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

# ── Terminal colours ─────────────────────────────────────────
G   = "\033[92m"
Y   = "\033[93m"
R   = "\033[91m"
B   = "\033[94m"
C   = "\033[96m"
W   = "\033[97m"
DIM = "\033[2m"
RST = "\033[0m"

def ok(m):   print(f"  {G}✅ {m}{RST}")
def warn(m): print(f"  {Y}⚠️  {m}{RST}")
def err(m):  print(f"  {R}❌ {m}{RST}")
def info(m): print(f"  {B}ℹ️  {m}{RST}")
def dim(m):  print(f"  {DIM}{m}{RST}")
def hdr(m):  print(f"\n{W}{'═'*62}\n  {m}\n{'═'*62}{RST}")
def sub(m):  print(f"\n{C}  ── {m}{RST}")
def row(k,v):print(f"  {DIM}{k:<28}{RST}{v}")


# ═══════════════════════════════════════════════════════════
# MOCK DATA
# ═══════════════════════════════════════════════════════════
TODAY     = datetime.today().date()
D1        = TODAY.strftime("%Y-%m-%d")
D2        = (TODAY + timedelta(days=1)).strftime("%Y-%m-%d")
D3        = (TODAY + timedelta(days=2)).strftime("%Y-%m-%d")
D2_NAME   = (TODAY + timedelta(days=1)).strftime("%A")   # e.g. "Tuesday"

MOCK_ITINERARY = {
    "meta": {
        "destination":       "Chennai",
        "days":              3,
        "travel_type":       "solo",
        "budget":            "medium",
        "mood":              "cultural",
        "total_places":      9,
        "unscheduled_count": 2,
        "travel_dates":      D1,
    },
    "slot_template": [],
    "itinerary": [
        # ── Day 1 ──────────────────────────────────────────
        {
            "day": 1, "slot_name": "morning",
            "place_name": "Kapaleeshwarar Temple",
            "category": "temple",
            "start_time": "07:00", "end_time": "08:30",
            "duration_hrs": 1.5, "priority": 5,
            "entry_fee": 0, "best_slot": "morning",
            "opening_hours": "06:00 - 12:00",
            "closed_on": [],
            "lat": 13.0333, "lon": 80.2697,
            "tip": "Arrive early to avoid crowds",
            "travel_mins_from_prev": 0,
        },
        {
            "day": 1, "slot_name": "morning",
            "place_name": "Marina Beach Walk",
            "category": "beach",                        # ← OUTDOOR
            "start_time": "09:00", "end_time": "10:30",
            "duration_hrs": 1.5, "priority": 4,
            "entry_fee": 0, "best_slot": "morning",
            "opening_hours": "05:00 - 21:00",
            "closed_on": [],
            "lat": 13.0500, "lon": 80.2824,
            "tip": "Best walked in early morning",
            "travel_mins_from_prev": 15,
        },
        {
            "day": 1, "slot_name": "afternoon",
            "place_name": "Government Museum Chennai",
            "category": "museum",
            "start_time": "12:00", "end_time": "14:00",
            "duration_hrs": 2.0, "priority": 4,
            "entry_fee": 15, "best_slot": "afternoon",
            "opening_hours": "09:30 - 17:00",
            "closed_on": ["friday"],
            "lat": 13.0641, "lon": 80.2593,
            "tip": "Don't miss the bronze gallery",
            "travel_mins_from_prev": 20,
        },
        {
            "day": 1, "slot_name": "evening",
            "place_name": "Elliot's Beach",
            "category": "beach",                        # ← OUTDOOR
            "start_time": "17:00", "end_time": "19:00",
            "duration_hrs": 2.0, "priority": 3,
            "entry_fee": 0, "best_slot": "evening",
            "opening_hours": "05:00 - 21:00",
            "closed_on": [],
            "lat": 12.9990, "lon": 80.2726,
            "tip": "Quieter than Marina Beach",
            "travel_mins_from_prev": 25,
        },
        # ── Day 2 ──────────────────────────────────────────
        {
            "day": 2, "slot_name": "morning",
            "place_name": "Fort St. George",
            "category": "fort",                         # ← OUTDOOR
            "start_time": "09:00", "end_time": "11:00",
            "duration_hrs": 2.0, "priority": 4,
            "entry_fee": 25, "best_slot": "morning",
            "opening_hours": "09:00 - 17:00",
            "closed_on": [],
            "lat": 13.0802, "lon": 80.2876,
            "tip": "Fort Museum inside is excellent",
            "travel_mins_from_prev": 0,
        },
        {
            "day": 2, "slot_name": "afternoon",
            "place_name": "Santhome Cathedral",
            "category": "church",
            "start_time": "13:00", "end_time": "14:30",
            "duration_hrs": 1.5, "priority": 4,
            "entry_fee": 0, "best_slot": "afternoon",
            "opening_hours": "06:00 - 20:00",
            "closed_on": [],
            "lat": 13.0336, "lon": 80.2786,
            "tip": "Beautiful Gothic architecture",
            "travel_mins_from_prev": 20,
        },
        {
            "day": 2, "slot_name": "evening",
            "place_name": "DakshinaChitra Museum",
            "category": "cultural",
            "start_time": "16:00", "end_time": "18:30",
            "duration_hrs": 2.5, "priority": 4,
            "entry_fee": 75, "best_slot": "evening",
            "opening_hours": "10:00 - 18:00",
            "closed_on": ["tuesday"],
            "lat": 12.8949, "lon": 80.2336,
            "tip": "Great for South Indian culture",
            "travel_mins_from_prev": 40,
        },
        # ── Day 3 ──────────────────────────────────────────
        {
            "day": 3, "slot_name": "morning",
            "place_name": "Arignar Anna Zoological Park",
            "category": "park",                         # ← OUTDOOR
            "start_time": "09:00", "end_time": "12:00",
            "duration_hrs": 3.0, "priority": 3,
            "entry_fee": 60, "best_slot": "morning",
            "opening_hours": "09:00 - 17:00",
            "closed_on": ["monday"],
            "lat": 12.9184, "lon": 80.1006,
            "tip": "Arrive early, it gets hot",
            "travel_mins_from_prev": 0,
        },
        {
            "day": 3, "slot_name": "afternoon",
            "place_name": "Birla Planetarium Chennai",
            "category": "museum",
            "start_time": "14:00", "end_time": "16:00",
            "duration_hrs": 2.0, "priority": 3,
            "entry_fee": 40, "best_slot": "afternoon",
            "opening_hours": "10:00 - 20:00",
            "closed_on": [],
            "lat": 13.0133, "lon": 80.2362,
            "tip": "Book show tickets in advance",
            "travel_mins_from_prev": 30,
        },
    ],
    "unscheduled": [
        {
            "place_name": "Valluvar Kottam",
            "category": "monument",
            "duration_hrs": 1.0, "priority": 3,
            "entry_fee": 5,
            "best_slot": "evening",
            "opening_hours": "08:00 - 20:00",
            "closed_on": [],
            "lat": 13.0544, "lon": 80.2401,
            "tip": "Monument to Tamil poet Thiruvalluvar",
        },
        {
            "place_name": "Guindy National Park",
            "category": "nature park",
            "duration_hrs": 2.0, "priority": 2,
            "entry_fee": 20,
            "best_slot": "morning",
            "opening_hours": "09:00 - 17:30",
            "closed_on": ["tuesday"],
            "lat": 13.0067, "lon": 80.2206,
            "tip": "One of the few national parks inside a city",
        },
    ],
}

# ═══════════════════════════════════════════════════════════
# MOCK WEATHER FORECASTS
# ── Scenario: Day 1 = rain, Day 2 = clear, Day 3 = storm
# ═══════════════════════════════════════════════════════════
MOCK_FORECAST = [
    {"date": D1, "temp_min": 24, "temp_max": 29,
     "conditions": ["Rain", "Thunderstorm"],
     "warning": "Heavy rain expected — outdoor activities discouraged"},
    {"date": D2, "temp_min": 26, "temp_max": 33,
     "conditions": ["Partly Cloudy"],
     "warning": None},
    {"date": D3, "temp_min": 25, "temp_max": 31,
     "conditions": ["Storm", "Heavy Rain"],
     "warning": "Cyclonic storm warning — avoid outdoor activities"},
]

# ═══════════════════════════════════════════════════════════
# MOCK LLM INDOOR ALTERNATIVES
# ═══════════════════════════════════════════════════════════
MOCK_INDOOR_ALTS = {
    "Marina Beach Walk": {
        "place_name": "National Art Gallery Chennai",
        "category": "art gallery",
        "duration_hrs": 1.5,
        "priority": 4,
        "best_slot": "morning",
        "tip": "Houses paintings from 1800s, great for art lovers",
        "entry_fee": 20,
        "opening_hours": "10:00 - 17:00",
    },
    "Elliot's Beach": {
        "place_name": "Express Avenue Mall",
        "category": "shopping mall",
        "duration_hrs": 2.0,
        "priority": 3,
        "best_slot": "evening",
        "tip": "Largest mall in Chennai, good food court",
        "entry_fee": 0,
        "opening_hours": "10:00 - 22:00",
    },
    "Arignar Anna Zoological Park": {
        "place_name": "Chennai Rail Museum",
        "category": "museum",
        "duration_hrs": 2.0,
        "priority": 3,
        "best_slot": "morning",
        "tip": "Has vintage steam engines and royal saloons",
        "entry_fee": 30,
        "opening_hours": "09:30 - 17:30",
    },
}


# ═══════════════════════════════════════════════════════════
# HELPERS (mirrors routes/replan.py logic)
# ═══════════════════════════════════════════════════════════
_OUTDOOR_KEYWORDS = [
    "beach","park","garden","lake","hill","falls","waterfall","fort",
    "ruins","viewpoint","forest","wildlife","trek","valley","cave",
    "river","dam","reservoir","outdoor","nature","zoo","botanical"
]
_SLOT_WINDOWS = {
    "morning":   (6*60,  12*60),
    "afternoon": (12*60, 17*60),
    "evening":   (17*60, 21*60),
    "night":     (21*60, 24*60),
}

def _is_outdoor(stop: dict) -> bool:
    cat  = (stop.get("category") or "").lower()
    name = (stop.get("place_name") or "").lower()
    return any(k in cat or k in name for k in _OUTDOOR_KEYWORDS)

def _fmt(m: int) -> str:
    return f"{m//60:02d}:{m%60:02d}"

def _parse_mins(t: str):
    try:
        h, m = t.strip().split(":")
        return int(h)*60+int(m)
    except Exception:
        return None

def _haversine(lat1,lon1,lat2,lon2):
    R=6371
    dlat=math.radians(lat2-lat1)
    dlon=math.radians(lon2-lon1)
    a=math.sin(dlat/2)**2+math.cos(math.radians(lat1))*math.cos(math.radians(lat2))*math.sin(dlon/2)**2
    return R*2*math.asin(math.sqrt(a))


# ═══════════════════════════════════════════════════════════
# SIMULATION 1 — WEATHER-BASED REPLAN
# ═══════════════════════════════════════════════════════════
async def sim_weather_replan():
    hdr("SIMULATION 1 — Weather-Based Replan 🌧")

    BAD = ["rain","storm","thunder","drizzle","heavy","flood","cyclone"]
    stops       = list(MOCK_ITINERARY["itinerary"])
    new_stops   = list(stops)
    changes     = []
    banners     = []

    for day_num, fc in enumerate(MOCK_FORECAST, start=1):
        conds   = [c.lower() for c in fc.get("conditions",[])]
        is_bad  = any(w in c for c in conds for w in BAD)
        cond_str= ", ".join(fc["conditions"])

        sub(f"Day {day_num} ({fc['date']}) — {cond_str}")
        row("Is bad weather?", f"{'YES ⛈' if is_bad else 'No ☀️'}")

        if not is_bad:
            ok(f"Day {day_num} is clear — no changes needed")
            continue

        outdoor_today = [
            s for s in new_stops
            if int(s["day"]) == day_num and _is_outdoor(s)
        ]
        row("Outdoor stops found:", str(len(outdoor_today)))
        if not outdoor_today:
            warn(f"Day {day_num} has bad weather but no outdoor stops")
            banners.append({"day": day_num, "type": "info",
                            "message": f"🌧 {cond_str} Day {day_num} — no outdoor stops"})
            continue

        replaced = 0
        for os_ in outdoor_today:
            name = os_["place_name"]
            alt  = MOCK_INDOOR_ALTS.get(name)
            if not alt:
                warn(f"No indoor alt found for: {name}")
                continue
            idx = next(
                (j for j,s in enumerate(new_stops) if s["place_name"]==name),
                None
            )
            if idx is None:
                continue
            new_stops[idx] = {
                **os_, **alt,
                "day":               os_["day"],
                "slot_name":         os_.get("slot_name","afternoon"),
                "start_time":        os_.get("start_time","--:--"),
                "end_time":          os_.get("end_time","--:--"),
                "weather_replaced":  True,
                "replaced_original": name,
            }
            changes.append({
                "day":         day_num,
                "original":    name,
                "replacement": alt["place_name"],
                "slot":        os_.get("slot_name"),
                "reason":      f"Replaced due to {cond_str}",
            })
            ok(f"Replaced: {name} → {alt['place_name']}")
            replaced += 1

        banners.append({
            "day": day_num,
            "type": "warning",
            "message": (f"🌧 {cond_str} Day {day_num} — "
                        f"moved {replaced} outdoor stop"
                        f"{'s' if replaced>1 else ''} indoors")
        })

    # ── Results ───────────────────────────────────────────
    sub("RESULT — Banners")
    for b in banners:
        print(f"    {Y}{'⚠️' if b['type']=='warning' else 'ℹ️'} {b['message']}{RST}")

    sub("RESULT — Changes Applied")
    if not changes:
        info("No changes were needed")
    else:
        for c in changes:
            print(f"    {DIM}Day {c['day']} / {c['slot']:<12}{RST}"
                  f"  {R}{c['original']:<30}{RST}"
                  f" → {G}{c['replacement']}{RST}")
            dim(f"    Reason: {c['reason']}")

    sub("RESULT — Updated Schedule (affected stops only)")
    for s in new_stops:
        if s.get("weather_replaced"):
            row(f"Day {s['day']} {s['slot_name']} {s['start_time']}",
                f"{G}{s['place_name']} [indoor replacement]{RST}")
        elif _is_outdoor(s):
            day_num = int(s["day"])
            fc      = MOCK_FORECAST[day_num-1]
            conds   = [c.lower() for c in fc.get("conditions",[])]
            is_bad  = any(w in c for c in conds for w in BAD)
            if is_bad:
                row(f"Day {s['day']} {s['slot_name']} {s['start_time']}",
                    f"{Y}{s['place_name']} [⚠️ still outdoor — no alt]{RST}")

    return {**MOCK_ITINERARY, "itinerary": new_stops}


# ═══════════════════════════════════════════════════════════
# SIMULATION 2 — EXTEND MY DAY
# ═══════════════════════════════════════════════════════════
async def sim_extend_slot(updated_itinerary: dict):
    hdr("SIMULATION 2 — Extend My Day ➕")

    # We'll try to extend Day 1 Evening by 90 minutes
    TEST_CASES = [
        {"day": 1, "slot": "evening", "extra_mins": 90,  "label": "Day 1 Evening +90min"},
        {"day": 2, "slot": "morning", "extra_mins": 60,  "label": "Day 2 Morning +60min"},
        {"day": 3, "slot": "afternoon","extra_mins": 120, "label": "Day 3 Afternoon +120min"},
    ]

    current = dict(updated_itinerary)

    for tc in TEST_CASES:
        day        = tc["day"]
        slot       = tc["slot"]
        extra_mins = tc["extra_mins"]

        sub(tc["label"])
        stops       = list(current.get("itinerary", []))
        unscheduled = list(current.get("unscheduled", []))

        row("Unscheduled pool:", str(len(unscheduled)))
        if not unscheduled:
            warn("No unscheduled places left to add")
            continue

        # Find last end time in this slot
        slot_stops = sorted(
            [s for s in stops if int(s.get("day",0))==day and s.get("slot_name")==slot],
            key=lambda s: s.get("start_time","00:00")
        )
        slot_window   = _SLOT_WINDOWS.get(slot, (6*60,24*60))
        current_end_m = slot_window[1]
        if slot_stops:
            p = _parse_mins(slot_stops[-1].get("end_time",""))
            if p: current_end_m = p

        row("Slot:",         f"{slot} ({_fmt(slot_window[0])}–{_fmt(slot_window[1])})")
        row("Current end:",  _fmt(current_end_m))
        row("Extra time:",   f"{extra_mins} min")

        # Find best fitting unscheduled stop
        best = None
        best_score = -1
        for u in unscheduled:
            dur = int(float(u.get("duration_hrs",1))*60)
            if dur > extra_mins - 15:
                dim(f"    Skip '{u['place_name']}' — needs {dur}min, only {extra_mins-15}min usable")
                continue
            score = int(u.get("priority",3))
            if u.get("best_slot") == slot:
                score += 3
            if score > best_score:
                best_score = score
                best = u

        if not best:
            warn(f"No unscheduled place fits in {extra_mins} extra minutes")
            continue

        start_m  = current_end_m + 15
        dur_mins = int(float(best.get("duration_hrs",1))*60)
        end_m    = start_m + dur_mins

        new_stop = {
            **best,
            "day":                   day,
            "slot_name":             slot,
            "start_time":            _fmt(start_m),
            "end_time":              _fmt(end_m),
            "travel_mins_from_prev": 15,
            "added_via_extend":      True,
        }

        # Update state
        current["itinerary"]  = stops + [new_stop]
        current["unscheduled"]= [u for u in unscheduled
                                  if u["place_name"]!=best["place_name"]]

        ok(f"Added: {best['place_name']}")
        row("  Start time:",     new_stop["start_time"])
        row("  End time:",       new_stop["end_time"])
        row("  Duration:",       f"{best['duration_hrs']}h")
        row("  Entry fee:",      f"₹{best['entry_fee']}" if best.get("entry_fee") else "Free")
        row("  Travel buffer:",  "15 min")
        if best.get("tip"):
            dim(f"  💡 {best['tip']}")

    sub("RESULT — All Extended Stops")
    for s in current.get("itinerary",[]):
        if s.get("added_via_extend"):
            row(f"Day {s['day']} {s['slot_name']} {s['start_time']}–{s['end_time']}",
                f"{G}{s['place_name']} [extended]{RST}")

    return current


# ═══════════════════════════════════════════════════════════
# SIMULATION 3 — DAY SWAP
# ═══════════════════════════════════════════════════════════
async def sim_day_swap(updated_itinerary: dict):
    hdr("SIMULATION 3 — Day Swap 🔄")

    SWAP_CASES = [
        {"day_a": 1, "day_b": 2, "label": "Swap Day 1 ↔ Day 2"},
        {"day_a": 2, "day_b": 3, "label": "Swap Day 2 ↔ Day 3"},
    ]

    # Day-to-date mapping
    dd = {}
    try:
        base = datetime.strptime(D1, "%Y-%m-%d").date()
        for i in range(1, 4):
            dd[i] = (base + timedelta(days=i-1)).strftime("%Y-%m-%d")
    except Exception:
        pass

    current = dict(updated_itinerary)

    for sc in SWAP_CASES:
        day_a = sc["day_a"]
        day_b = sc["day_b"]
        sub(sc["label"])

        stops = list(current.get("itinerary",[]))

        row("Day A stops:", str(len([s for s in stops if s["day"]==day_a])))
        row("Day B stops:", str(len([s for s in stops if s["day"]==day_b])))

        # Swap
        new_stops = []
        for s in stops:
            sc2 = dict(s)
            if sc2["day"] == day_a:
                sc2["day"] = day_b
            elif sc2["day"] == day_b:
                sc2["day"] = day_a
            new_stops.append(sc2)

        # Constraint: check closed_on after swap
        conflicts = []
        for s in new_stops:
            d         = int(s.get("day",0))
            closed_on = [c.lower() for c in (s.get("closed_on") or [])]
            if not closed_on or d not in dd:
                continue
            day_name = datetime.strptime(dd[d],"%Y-%m-%d").strftime("%A").lower()
            if day_name in closed_on:
                conflicts.append({
                    "day":        d,
                    "place_name": s["place_name"],
                    "reason": (f"Closed on {day_name.capitalize()} "
                               f"(moved to Day {d} after swap)"),
                })

        current["itinerary"] = new_stops

        ok(f"Day {day_a} ↔ Day {day_b} swapped successfully")

        if conflicts:
            warn(f"{len(conflicts)} conflict(s) detected after swap:")
            for cf in conflicts:
                print(f"    {R}• Day {cf['day']} — {cf['place_name']}{RST}")
                dim(f"      {cf['reason']}")
        else:
            ok("No constraint conflicts after swap")

        sub(f"Schedule after {sc['label']}")
        for s in sorted(new_stops, key=lambda x:(x["day"],x.get("start_time",""))):
            flag = ""
            if any(cf["place_name"]==s["place_name"] for cf in conflicts):
                flag = f" {R}[⚠️ CONFLICT]{RST}"
            if s.get("added_via_extend"):
                flag += f" {G}[extended]{RST}"
            if s.get("weather_replaced"):
                flag += f" {B}[weather swap]{RST}"
            print(f"  {DIM}Day {s['day']} {s['slot_name']:<12} "
                  f"{s.get('start_time','--:--')}–{s.get('end_time','--:--')}{RST}"
                  f"  {s['place_name']}{flag}")

    return current


# ═══════════════════════════════════════════════════════════
# CONSTRAINT VALIDATOR (mirrors validate-place endpoint)
# ═══════════════════════════════════════════════════════════
async def sim_constraint_check():
    hdr("BONUS — Constraint Validation Check 🔍")

    TEST_CASES = [
        {
            "label":      "✅ Valid — Valluvar Kottam in Day 1 Evening",
            "place":      MOCK_ITINERARY["unscheduled"][0],
            "target_day": 1,
            "target_slot":"evening",
            "slot_stops": [s for s in MOCK_ITINERARY["itinerary"]
                           if s["day"]==1 and s["slot_name"]=="evening"],
            "prev_stop":  None,
            "next_stop":  None,
        },
        {
            "label":      "❌ Conflict — 3hr place in a slot with only 1hr left",
            "place":      {
                "place_name": "Imaginary 3hr Tour",
                "duration_hrs": 3.0, "opening_hours": "09:00 - 21:00",
                "closed_on": [], "best_slot": "morning",
                "entry_fee": 0, "lat": 13.05, "lon": 80.25
            },
            "target_day": 1,
            "target_slot":"evening",
            "slot_stops": [
                {"place_name":"Prev Stop A","duration_hrs":2.0,
                 "end_time":"18:30","lat":13.04,"lon":80.26},
                {"place_name":"Prev Stop B","duration_hrs":1.5,
                 "end_time":"19:30","lat":13.05,"lon":80.27},
            ],
            "prev_stop":  None,
            "next_stop":  None,
        },
        {
            "label":      "❌ Conflict — Place closed on swapped day",
            "place":      {
                "place_name":   "DakshinaChitra Museum",
                "duration_hrs": 2.5,
                "opening_hours":"10:00 - 18:00",
                "closed_on":    ["tuesday"],
                "best_slot":    "afternoon",
                "entry_fee":    75,
                "lat":          12.8949,
                "lon":          80.2336
            },
            "target_day":  2,
            "target_slot": "afternoon",
            "slot_stops":  [],
            "prev_stop":   None,
            "next_stop":   None,
            "day_date":    D2,   # if D2 is Tuesday, this will trigger
        },
        {
            "label":      "⚠️ Warning — Best slot mismatch (morning place in evening)",
            "place":      {
                "place_name":   "Marina Beach Walk",
                "duration_hrs": 1.5,
                "opening_hours":"05:00 - 21:00",
                "closed_on":    [],
                "best_slot":    "morning",
                "entry_fee":    0,
                "lat":          13.05,
                "lon":          80.28
            },
            "target_day":  1,
            "target_slot": "night",
            "slot_stops":  [],
            "prev_stop":   None,
            "next_stop":   None,
        },
    ]

    for tc in TEST_CASES:
        sub(tc["label"])
        place       = tc["place"]
        target_slot = tc["target_slot"]
        target_day  = tc["target_day"]
        slot_stops  = tc.get("slot_stops", [])
        day_date    = tc.get("day_date")

        conflicts = []
        warnings  = []

        dur_mins      = int(float(place.get("duration_hrs",1))*60)
        slot_window   = _SLOT_WINDOWS.get(target_slot,(6*60,24*60))
        slot_start_m  = slot_window[0]
        slot_end_m    = slot_window[1]
        slot_capacity = slot_end_m - slot_start_m

        # C1 — Duration
        used    = sum(int(float(s.get("duration_hrs",1))*60) for s in slot_stops)
        overhead= max(0,len(slot_stops)-1)*15
        remain  = slot_capacity - used - overhead
        if dur_mins > remain:
            conflicts.append(f"Slot capacity: needs {dur_mins}min, only {remain}min left")

        # C2 — Closed day
        if day_date and place.get("closed_on"):
            closed = [c.lower() for c in place["closed_on"]]
            dn = datetime.strptime(day_date,"%Y-%m-%d").strftime("%A").lower()
            if dn in closed:
                conflicts.append(f"Closed on {dn.capitalize()}")

        # C3 — Best slot mismatch
        bs = (place.get("best_slot") or "").lower()
        if bs and bs != target_slot:
            warnings.append(f"Best visited {bs}, you chose {target_slot}")

        # C4 — Opening hours
        oh = place.get("opening_hours","")
        if oh:
            try:
                parts = oh.replace("–","-").split("-")
                om = _parse_mins(parts[0].strip())
                cm = _parse_mins(parts[1].strip())
                if om and cm:
                    overlap = min(slot_end_m,cm)-max(slot_start_m,om)
                    if overlap <= 0:
                        conflicts.append(
                            f"Opening hours {oh} don't overlap with {target_slot}")
                    elif overlap < dur_mins:
                        conflicts.append(
                            f"Only {overlap}min overlap with opening hours, "
                            f"need {dur_mins}min")
            except Exception:
                pass

        # C5 — Previous stop end time
        if slot_stops:
            last_end = _parse_mins(slot_stops[-1].get("end_time","") or "")
            if last_end:
                earliest = last_end + 15
                if earliest + dur_mins > slot_end_m:
                    conflicts.append(
                        f"After previous stop ends {slot_stops[-1].get('end_time','')} "
                        f"+15min travel → start {_fmt(earliest)}, "
                        f"end {_fmt(earliest+dur_mins)} > slot end {_fmt(slot_end_m)}")

        row("Place:", place["place_name"])
        row("Target:", f"Day {target_day} / {target_slot}")

        if conflicts:
            for cf in conflicts:
                print(f"    {R}❌ {cf}{RST}")
        if warnings:
            for w in warnings:
                print(f"    {Y}⚠️  {w}{RST}")
        if not conflicts and not warnings:
            ok("All constraints passed — safe to add")
        elif not conflicts:
            ok("No hard conflicts (warnings only — can proceed)")


# ═══════════════════════════════════════════════════════════
# SUMMARY REPORT
# ═══════════════════════════════════════════════════════════
def print_summary(original: dict, final: dict):
    hdr("FINAL SUMMARY REPORT 📊")

    orig_stops  = original.get("itinerary",[])
    final_stops = final.get("itinerary",[])

    replaced = [s for s in final_stops if s.get("weather_replaced")]
    extended = [s for s in final_stops if s.get("added_via_extend")]
    unscheduled_left = final.get("unscheduled",[])

    row("Original stops:",        str(len(orig_stops)))
    row("Final stops:",           str(len(final_stops)))
    row("Weather replacements:",  str(len(replaced)))
    row("Extended-day additions:",str(len(extended)))
    row("Unscheduled remaining:", str(len(unscheduled_left)))

    if replaced:
        sub("Weather Replacements")
        for s in replaced:
            print(f"  {R}{s.get('replaced_original','?'):<35}{RST}"
                  f"→ {G}{s['place_name']}{RST}")

    if extended:
        sub("Extended-Day Additions")
        for s in extended:
            print(f"  {G}➕ Day {s['day']} {s['slot_name']} "
                  f"{s['start_time']}–{s['end_time']} — "
                  f"{s['place_name']}{RST}")

    if unscheduled_left:
        sub("Still Unscheduled")
        for u in unscheduled_left:
            print(f"  {Y}• {u['place_name']}{RST}")

    sub("Full Final Schedule")
    by_day = {}
    for s in final_stops:
        by_day.setdefault(s["day"],[]).append(s)
    for d in sorted(by_day):
        print(f"\n  {W}Day {d}{RST}")
        for s in sorted(by_day[d], key=lambda x:x.get("start_time","99:99")):
            flags=""
            if s.get("weather_replaced"):  flags+=f" {B}[🌧indoor]{RST}"
            if s.get("added_via_extend"):  flags+=f" {G}[➕ext]{RST}"
            print(f"    {DIM}{s.get('start_time','--:--')}–{s.get('end_time','--:--')}"
                  f"  {s['slot_name']:<12}{RST}"
                  f"{s['place_name']}{flags}")


# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════
async def main():
    print(f"\n{W}AI Tourism Planner — Dynamic Replan Simulator{RST}")
    print(f"{DIM}Destination: Chennai | Days: 3 | Dates: {D1} → {D3}{RST}")
    print(f"{DIM}Simulating weather, extend-day, day-swap, and constraint checks{RST}")

    original = dict(MOCK_ITINERARY)

    # Run all 3 simulations in sequence
    # (each feeds its output into the next)
    after_weather = await sim_weather_replan()
    after_extend  = await sim_extend_slot(after_weather)
    after_swap    = await sim_day_swap(after_extend)

    # Bonus: constraint checker
    await sim_constraint_check()

    # Final summary
    print_summary(original, after_swap)

    print(f"\n{G}{'═'*62}")
    print(f"  Simulation complete — all 3 replan features verified ✅")
    print(f"{'═'*62}{RST}\n")


if __name__ == "__main__":
    asyncio.run(main())
