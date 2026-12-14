import argparse
import csv
import json
import os
from itertools import combinations
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pymongo import MongoClient
import config
import context

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

REPORT_DIR = "reports"
REPORT_PATH = os.path.join(REPORT_DIR, "data_report.md")
FIELD_LIST_PATH = os.path.join(REPORT_DIR, "field_list.csv")

SLOT_MINUTES = 15
RUNS_PER_DAY = 96
GAP_MINUTES = 20
LOW_CONFIDENCE = 0.7
LIVE_CHANGE_SHARE = 0.10
RUSH_HOURS = {8, 9, 10, 17, 18, 19}
FULL_PERIOD_DAYS = 7
SHAPE_KEYS = {"points", "coordinates"}
SAME_READING_SHARE = 90
EXPECTED_BLANK = {"error_msg", "holiday_name"}
EXAMPLE_LENGTH = 60
LIMIT_ERROR = "enough credits"
FLOW_SHAPE_PATH = "flowSegmentData.coordinates"

USING = "Using now"
MAYBE = "Might use"
NO = "Not needed"

APIS = {
    "routing": {"label": "Routing", "per_run": len(config.ROUTES), "free_limit": 20000},
    "flow": {"label": "Traffic Flow", "per_run": len(config.LOCATIONS), "free_limit": 20000},
    "incidents": {"label": "Incident Details", "per_run": 1, "free_limit": 2500},
}

SUMMARY_NOTES = {
    "lengthInMeters": ("Length in metres", USING),
    "travelTimeInSeconds": ("Trip time with live traffic", USING),
    "trafficDelayInSeconds": ("Delay caused by current traffic", MAYBE),
    "trafficLengthInMeters": ("Length of road affected by traffic", MAYBE),
    "departureTime": ("Departure time used for the calculation", NO),
    "arrivalTime": ("Arrival time from the calculation", NO),
    "noTrafficTravelTimeInSeconds": ("Trip time on an empty road", USING),
    "historicTrafficTravelTimeInSeconds": ("Usual trip time for this time of week", USING),
    "liveTrafficIncidentsTravelTimeInSeconds": ("Trip time counting live incidents only", MAYBE),
}

RAW_NOTES = {
    "routing": {
        "formatVersion": ("Version of the reply format", NO),
        **{f"routes[].summary.{k}": v for k, v in SUMMARY_NOTES.items()},
        **{f"routes[].legs[].summary.{k}": (f"{v[0]}, for one part of the route", MAYBE)
           for k, v in SUMMARY_NOTES.items() if v[1] != NO},
        **{f"routes[].legs[].summary.{k}": (f"{v[0]}, for one part of the route", NO)
           for k, v in SUMMARY_NOTES.items() if v[1] == NO},
        "routes[].legs[].summary.originalWaypointIndexAtEndOfLeg": ("Which route point this part ends at", MAYBE),
        "routes[].legs[].points[].latitude": ("Route shape: latitude", NO),
        "routes[].legs[].points[].longitude": ("Route shape: longitude", NO),
        "routes[].sections[].startPointIndex": ("Where a slow stretch starts on the route shape", MAYBE),
        "routes[].sections[].endPointIndex": ("Where a slow stretch ends on the route shape", MAYBE),
        "routes[].sections[].sectionType": ("Kind of section; used to count jams", USING),
        "routes[].sections[].simpleCategory": ("Kind of problem: jam, road work, closure or other", MAYBE),
        "routes[].sections[].effectiveSpeedInKmh": ("Average speed through the slow stretch", MAYBE),
        "routes[].sections[].delayInSeconds": ("Delay caused by the slow stretch", MAYBE),
        "routes[].sections[].magnitudeOfDelay": ("Severity, from 0 (unknown) to 4 (closure)", MAYBE),
        "routes[].sections[].eventId": ("ID of the traffic event behind the slow stretch", MAYBE),
        "routes[].sections[].tec.effectCode": ("Standard code for the effect on traffic", NO),
        "routes[].sections[].tec.causes[].mainCauseCode": ("Standard code for the main cause", MAYBE),
        "routes[].sections[].tec.causes[].subCauseCode": ("Standard code for the detailed cause", NO),
    },
    "flow": {
        "flowSegmentData.frc": ("Road class, FRC0 (motorway) to FRC6 (local road)", USING),
        "flowSegmentData.currentSpeed": ("Current average speed in km/h", USING),
        "flowSegmentData.freeFlowSpeed": ("Speed on an empty road in km/h", USING),
        "flowSegmentData.currentTravelTime": ("Current time to cross this road segment, in seconds", USING),
        "flowSegmentData.freeFlowTravelTime": ("Empty-road time to cross this segment, in seconds", USING),
        "flowSegmentData.confidence": ("Data quality, from 0 to 1; higher is more reliable", USING),
        "flowSegmentData.roadClosure": ("Whether the road is closed", USING),
        "flowSegmentData.coordinates.coordinate[].latitude": ("Road shape: latitude; used for snapped distance", USING),
        "flowSegmentData.coordinates.coordinate[].longitude": ("Road shape: longitude; used for snapped distance", USING),
        "flowSegmentData.@version": ("TomTom software version", NO),
    },
    "incidents": {
        "incidents[].type": ("Always 'Feature'", NO),
        "incidents[].properties.id": ("Incident ID", USING),
        "incidents[].properties.iconCategory": ("Incident type, such as jam, accident or closure", USING),
        "incidents[].properties.magnitudeOfDelay": ("Severity of the delay", USING),
        "incidents[].properties.events[].description": ("Short description", USING),
        "incidents[].properties.startTime": ("When it started", USING),
        "incidents[].properties.endTime": ("When it is expected to end", USING),
        "incidents[].properties.from": ("Where it starts", USING),
        "incidents[].properties.to": ("Where it ends", USING),
        "incidents[].properties.length": ("Length in metres", USING),
        "incidents[].properties.delay": ("Delay in seconds", USING),
        "incidents[].properties.roadNumbers": ("Road numbers", USING),
        "incidents[].properties.roadNumbers[]": ("Road numbers", USING),
        "incidents[].properties.probabilityOfOccurrence": ("How likely it is: certain, probable, risk_of or improbable", USING),
        "incidents[].properties.lastReportTime": ("When it was last reported; empty in our data so far", NO),
        "incidents[].geometry.type": ("Point or LineString", USING),
        "incidents[].geometry.coordinates[]": ("Location, when the incident is a single point", USING),
        "incidents[].geometry.coordinates[][]": ("Location, when the incident is a stretch of road", USING),
    },
}

CONTEXT_NOTES = {
    "run_time_ist": ("Time of the run, India time", USING),
    "observed_at": ("Time of the run, as a database date", USING),
    "weekday": ("Day of the week", USING),
    "is_weekend": ("Saturday or Sunday", USING),
    "is_holiday": ("Holiday label at collection time; recheck against the final list", MAYBE),
    "holiday_name": ("Holiday name at collection time", MAYBE),
    "rain_mm": ("Rain from Open-Meteo", USING),
    "temp_c": ("Temperature from Open-Meteo", USING),
    "weather": ("Weather description from Open-Meteo", USING),
    "source": ("Traffic data source", NO),
    "response_ms": ("How long the reply took", USING),
    "response_kb": ("Unpacked reply size", USING),
    "status": ("ok or error", USING),
    "error_msg": ("Error message; blank when the request worked", USING),
}

SAVED_NOTES = {
    "route_snapshots": {
        "route_name": ("Route name", USING),
        "road": ("Road name", USING),
        "direction": ("Direction of travel", USING),
        "distance_km": ("Route length", USING),
        "live_min": ("Trip time with live traffic", USING),
        "usual_min": ("Usual trip time for this time of week", USING),
        "no_traffic_min": ("Trip time on an empty road", USING),
        "delay_vs_usual_min": ("Live minus usual time", USING),
        "ratio_vs_usual": ("Live divided by usual time", USING),
        "ratio_vs_empty": ("Live divided by empty-road time", USING),
        "avg_speed_kmh": ("Average speed along the route", USING),
        "jam_sections": ("Number of slow stretches", USING),
        "route_changed": ("Route length moved over 5% from normal", USING),
    },
    "location_snapshots": {
        "location": ("Point name", USING),
        "current_speed_kmh": ("Current speed", USING),
        "free_flow_speed_kmh": ("Speed on an empty road", USING),
        "speed_ratio": ("Current divided by empty-road speed", USING),
        "current_travel_s": ("Current time to cross the segment", USING),
        "free_flow_travel_s": ("Empty-road time to cross the segment", USING),
        "confidence": ("Data quality, from 0 to 1", USING),
        "road_class": ("Road class", USING),
        "road_closed": ("Whether the road is closed", USING),
        "snapped_m": ("Distance from our point to TomTom's road", USING),
    },
    "incident_summaries": {
        "incidents_total": ("All incidents in the area", USING),
        "jams": ("Number of jams", USING),
        "major_jams": ("Number of major jams", USING),
        "road_closures": ("Road and lane closures", USING),
        "accidents": ("Number of accidents", USING),
        "road_works": ("Number of road works", USING),
        "other": ("Other incidents", MAYBE),
        "total_delay_min": ("Total reported delay", USING),
        "full_list_saved": ("Whether this run saved the full list", USING),
    },
    "incident_snapshots": {
        "incident_id": ("Incident ID", USING),
        "type": ("Incident type", USING),
        "severity": ("Severity of the delay", USING),
        "description": ("Short description", USING),
        "from": ("Where it starts", USING),
        "to": ("Where it ends", USING),
        "length_m": ("Length in metres", USING),
        "delay_s": ("Delay in seconds", USING),
        "roads": ("Road numbers", USING),
        "start_time": ("When it started", USING),
        "end_time": ("When it is expected to end", USING),
        "probability": ("How likely it is", USING),
        "last_report": ("When it was last reported; empty in our data so far", NO),
        "lat": ("Latitude of its midpoint", USING),
        "lon": ("Longitude of its midpoint", USING),
    },
}

AVAILABLE_NOT_REQUESTED = [
    ("Routing", "`sectionType=speedLimit`", "Speed limits along the route"),
    ("Routing", "`sectionType=urban`, `importantRoadStretch`", "Urban and important road stretches"),
    ("Routing", "`extendedRouteRepresentation=travelTime`, `distance`", "Time and distance at each point on the route"),
    ("Routing", "`maxAlternatives`", "Alternative routes and where they split off"),
    ("Traffic Flow", "`openLr=true`", "A standard code identifying the road segment"),
    ("Incident Details", "`events{code,iconCategory}`", "Detailed event codes"),
    ("Incident Details", "`timeValidity`, `numberOfReports`", "Present or future, and how many reports were received"),
    ("Incident Details", "`tmc{...}`", "Standard traffic location codes"),
    ("Incident Details", "`timeValidityFilter=future`", "Incidents planned for later, such as road works"),
]

FREE_VS_PAID = [
    ("TomTom Routing", "Free", "20,000 requests a month", "Live, usual and empty-road times"),
    ("TomTom Traffic Flow Segment", "Free", "20,000 requests a month", "Speed, confidence and closure at a point"),
    ("TomTom Incident Details", "Free", "2,500 requests a month", "Jams, closures, accidents and road works"),
    ("TomTom Traffic Stats, O-D Analysis, Junction Analytics, Route Monitoring, Area Analytics", "Contact Sales", "Not free", "Not tested"),
    ("Google Routes, Essentials", "Paid, with a free allowance", "10,000 a month, then $5 per 1,000", "Needs a billing card"),
    ("Google Routes, Pro (traffic)", "Paid, with a free allowance", "5,000 a month, then $10 per 1,000", "Needs a billing card"),
]

CANNOT_GET = [
    ("Whether a signal is green or red right now", "Not in any reply",
     "Not possible from our data", "No product found; needs Police signal records"),
    ("How long one car waits at a signal", "Not in any reply",
     "Average delay per signal: extra time on the route part that contains the signal, and the delay left at night when roads are empty",
     "TomTom Junction Analytics (control delay and stops per junction, contract only)"),
    ("Whether a signal is fixed or dynamic, and its timing", "Not in any reply",
     "Look for jumps in night-time delay at the same clock times every day; the same jumps every day suggest a fixed plan. Confirm with the Police",
     "No product found; needs Police signal records"),
    ("Number of vehicles", "Replies give speeds and times, not counts",
     "A relative crowding index from current speed compared with empty-road speed; shows more or less crowded, not a count",
     "TomTom Traffic Stats (sample size of probe vehicles, a relative volume only)"),
    ("Google's or TomTom's internal weights", "Not published",
     "Our own weights, fitted from delay against hour, rain, festivals and incidents", "Not sold"),
]


def connect():
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        raise SystemExit("MONGODB_URI is not set. Add your MongoDB Atlas connection string to .env.")
    client = MongoClient(uri, serverSelectionTimeoutMS=config.REQUEST_TIMEOUT * 1000)
    return client, client[os.environ.get("MONGODB_DATABASE", "jadavpur_traffic")]


def period_filter(start, end):
    query = {}
    if start:
        query["$gte"] = start
    if end:
        query["$lt"] = (datetime.strptime(end, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    return {"run_time_ist": query} if query else {}


def load_rows(db, name, period):
    return list(db[name].find(period, {"_id": 0}).sort("run_time_ist", 1))


def parse_time(text):
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")


def slot_of(moment):
    minute = moment.minute - moment.minute % SLOT_MINUTES
    return moment.replace(minute=minute, second=0, microsecond=0)


def type_name(value):
    if isinstance(value, bool):
        return "true/false"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "text"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "list"
    if isinstance(value, datetime):
        return "date"
    return None


def is_blank(value):
    return value is None or value == "" or value == [] or value == {}


def walk(value, path, level, found):
    entry = found.setdefault(path, {"types": set(), "example": None, "filled": False})
    kind = type_name(value)
    if kind:
        entry["types"].add(kind)
    if not is_blank(value):
        entry["filled"] = True
        if not isinstance(value, (dict, list)) and entry["example"] is None:
            entry["example"] = value
    deepest = level
    if isinstance(value, dict):
        for key, item in value.items():
            deepest = max(deepest, walk(item, f"{path}.{key}" if path else key, level + 1, found))
    elif isinstance(value, list):
        for item in value:
            deepest = max(deepest, walk(item, f"{path}[]", level + 1, found))
    return deepest


def strip_shapes(value):
    if isinstance(value, dict):
        return {k: strip_shapes(v) for k, v in value.items() if k not in SHAPE_KEYS}
    if isinstance(value, list):
        return [strip_shapes(v) for v in value]
    return value


def profile_raw(db, period):
    profiles = {api: {"replies": 0, "depth": 0, "paths": {}, "bytes": 0, "bytes_no_shape": 0, "shapes_removed": 0} for api in APIS}
    for doc in db.raw_responses.find(period, {"api": 1, "response": 1, "shape_removed": 1, "_id": 0}, batch_size=200):
        profile = profiles.get(doc.get("api"))
        if profile is None:
            continue
        reply = doc.get("response") or {}
        found = {}
        profile["replies"] += 1
        profile["depth"] = max(profile["depth"], walk(reply, "", 0, found))
        if doc.get("shape_removed"):
            profile["shapes_removed"] += 1
        else:
            profile["bytes"] += len(json.dumps(reply, separators=(",", ":"), default=str))
            profile["bytes_no_shape"] += len(json.dumps(strip_shapes(reply), separators=(",", ":"), default=str))
        for path, entry in found.items():
            if not path:
                continue
            total = profile["paths"].setdefault(path, {"types": set(), "example": None, "filled": 0})
            total["types"] |= entry["types"]
            if entry["filled"]:
                total["filled"] += 1
            if total["example"] is None:
                total["example"] = entry["example"]
    return profiles


def leaf_paths(paths):
    names = list(paths)
    parents = set()
    for name in names:
        for i, ch in enumerate(name):
            if ch in ".[":
                parents.add(name[:i])
    return [n for n in names if n not in parents]


def example_text(value):
    if value is None:
        return ""
    return str(value)[:EXAMPLE_LENGTH]


def field_list(profiles, saved):
    rows = []
    for api, profile in profiles.items():
        for path in leaf_paths(profile["paths"]):
            entry = profile["paths"][path]
            meaning, need = RAW_NOTES[api].get(path, ("Not yet described", "Not yet decided"))
            filled = entry["filled"] + (profile["shapes_removed"] if path.startswith(FLOW_SHAPE_PATH) else 0)
            rows.append({
                "source": "TomTom reply", "where": APIS[api]["label"], "field": path,
                "type": ", ".join(sorted(entry["types"] - {"list", "object"})) or "always blank",
                "filled_pct": pct(filled, profile["replies"]),
                "example": example_text(entry["example"]), "meaning": meaning, "need": need,
            })
    for name, data in saved.items():
        usable = [r for r in data if r.get("status", "ok") == "ok"]
        columns = {}
        for row in usable:
            for key, value in row.items():
                entry = columns.setdefault(key, {"types": set(), "example": None, "filled": 0})
                kind = type_name(value)
                if kind:
                    entry["types"].add(kind)
                if not is_blank(value):
                    entry["filled"] += 1
                    if entry["example"] is None:
                        entry["example"] = value
        notes = {**CONTEXT_NOTES, **SAVED_NOTES.get(name, {})}
        for key, entry in columns.items():
            meaning, need = notes.get(key, ("Not yet described", "Not yet decided"))
            rows.append({
                "source": "Our saved rows", "where": name, "field": key,
                "type": ", ".join(sorted(entry["types"])) or "always blank",
                "filled_pct": pct(entry["filled"], len(usable)),
                "example": example_text(entry["example"]), "meaning": meaning, "need": need,
            })
    return rows


def pct(part, whole):
    return round(100 * part / whole, 1) if whole else 0.0


def avg(values):
    return sum(values) / len(values) if values else 0


def percentile(values, share):
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * share))]


def mb(num_bytes):
    return num_bytes / (1024 * 1024)


def table(headers, rows):
    def clean(cell):
        return str(cell).replace("|", "/").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(clean(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def api_rows(routes, locations, summaries):
    return {"routing": routes, "flow": locations, "incidents": summaries}


def run_times(routes, locations, summaries):
    return sorted({parse_time(r["run_time_ist"]) for r in routes + locations + summaries})


def changed_share(values):
    pairs = list(zip(values, values[1:]))
    return pct(sum(1 for a, b in pairs if a != b), len(pairs))


def storage_rows(db):
    rows = []
    for info in db.list_collections():
        name = info["name"]
        if name.startswith("system.") or info.get("type") == "view":
            continue
        stats = db.command("collStats", name)
        rows.append({"name": name, "type": info.get("type", "collection"),
                     "docs": db[name].estimated_document_count(), "size": stats.get("size", 0),
                     "storage": stats.get("storageSize", 0), "indexes": stats.get("totalIndexSize", 0)})
    return sorted(rows, key=lambda r: -r["size"])


def volume_section(apis, runs, stored, shapes_removed):
    run_count = len(runs)
    rows = []
    fetched_total = 0
    for api, data in apis.items():
        sizes = [r["response_kb"] for r in data if r.get("response_kb") is not None]
        fetched_total += sum(sizes)
        total_per_run = sum(sizes) / run_count if run_count else 0
        rows.append([APIS[api]["label"], len(data), APIS[api]["per_run"], f"{avg(sizes):.1f}",
                     f"{min(sizes, default=0):.1f}", f"{max(sizes, default=0):.1f}", f"{total_per_run:.1f}",
                     f"{total_per_run * RUNS_PER_DAY / 1024:.1f}"])
    per_run_kb = fetched_total / run_count if run_count else 0
    stored_raw = next((s for s in stored if s["name"] == "raw_responses"), {"size": 0, "storage": 0})
    raw_per_run = stored_raw["size"] / run_count if run_count else 0
    all_size = sum(s["size"] for s in stored)
    all_disk = sum(s["storage"] + s["indexes"] for s in stored)
    disk_per_run = all_disk / run_count if run_count else 0

    text = ["## 2. Data volume", "",
            "Sizes are the unpacked replies. Failed requests have no size, so they are left out of the size figures.", "",
            table(["API", "Requests so far", "Per run", "Average KB", "Smallest KB", "Largest KB", "KB per run", "MB per day at 96 runs"], rows), "",
            "### Fetched and stored", "",
            table(["Measure", "Per run", "Per day (96 runs)", "Per 7 days (672 runs)", "Per 30 days (2,880 runs)"], [
                ["Fetched from TomTom", f"{per_run_kb:.0f} KB", f"{per_run_kb * RUNS_PER_DAY / 1024:.1f} MB",
                 f"{per_run_kb * 672 / 1024:.0f} MB", f"{per_run_kb * 2880 / 1024:.0f} MB"],
                ["Raw JSON stored, before compression", f"{raw_per_run / 1024:.0f} KB", f"{mb(raw_per_run * RUNS_PER_DAY):.1f} MB",
                 f"{mb(raw_per_run * 672):.0f} MB", f"{mb(raw_per_run * 2880):.0f} MB"],
                ["Whole database on disk, with indexes", f"{disk_per_run / 1024:.0f} KB", f"{mb(disk_per_run * RUNS_PER_DAY):.1f} MB",
                 f"{mb(disk_per_run * 672):.0f} MB", f"{mb(disk_per_run * 2880):.0f} MB"],
            ]), "",
            "Fetched and stored differ because the incident reply is requested every run, but its full JSON is saved once an hour at most."
            + (f" On 13 Dec 2026 the repeated road shape was removed from {shapes_removed} stored Flow replies to free space; "
               "one copy per point is kept, so stored sizes are lower than fetched sizes." if shapes_removed else ""), "",
            "### What MongoDB holds now", "",
            table(["Collection", "Type", "Documents", "Data MB", "On disk MB", "Indexes MB"],
                  [[s["name"], s["type"], s["docs"], f"{mb(s['size']):.2f}", f"{mb(s['storage']):.2f}", f"{mb(s['indexes']):.2f}"] for s in stored]), "",
            f"Total: {mb(all_size):.1f} MB of data and {mb(all_disk):.1f} MB on disk, for the whole database whatever period is chosen. "
            "Atlas's free M0 plan allows 512 MB.", ""]
    return text, per_run_kb, mb(all_disk)


def timing_section(apis):
    rows = []
    for api, data in apis.items():
        times = [r["response_ms"] for r in data if r.get("response_ms") is not None]
        rows.append([APIS[api]["label"], len(times), f"{avg(times):.0f}", f"{percentile(times, 0.5):.0f}",
                     f"{percentile(times, 0.95):.0f}", f"{max(times, default=0):.0f}"])
    return ["## 3. Response time", "",
            "Measured from GitHub's machines or the laptop that ran the collection, from sending the request to receiving the reply.", "",
            table(["API", "Requests", "Average ms", "Middle value ms", "95% were under ms", "Slowest ms"], rows), ""]


def quota_section(apis, runs):
    last = runs[-1]
    month = last.strftime("%Y-%m")
    span = max((last - runs[0]).total_seconds() / 86400, 1 / RUNS_PER_DAY)
    rows = []
    for api, data in apis.items():
        used = sum(1 for r in data if r["run_time_ist"].startswith(month))
        rate = len(data) / span
        limit = APIS[api]["free_limit"]
        days_left = (limit - used) / rate if rate else 0
        reached = (last + timedelta(days=days_left)).strftime("%Y-%m-%d")
        rows.append([APIS[api]["label"], used, limit, f"{pct(used, limit)}%", f"{rate:.0f}", f"{days_left:.0f}", reached])
    return ["## 4. Free limit use", "",
            f"Counted from our saved rows for {month}, assuming the limit resets each calendar month. Retries and "
            "hand-run tools that do not save rows are missing, so check the final numbers on the TomTom dashboard.", "",
            table(["API", "Used this month", "Free limit", "Used", "Requests per day", "Days left at this rate", "Limit reached around"], rows), ""]


def structure_section(profiles):
    rows = []
    for api, profile in profiles.items():
        replies = profile["replies"]
        leaves = leaf_paths(profile["paths"])
        rows.append([APIS[api]["label"], replies, "Yes" if profile["depth"] > 1 else "No", profile["depth"], len(leaves),
                     f"{100 - pct(profile['bytes_no_shape'], profile['bytes']):.0f}%"])
    return ["## 5. JSON structure", "",
            "Depth counts each object or list inside another as one level. A field is a final value that holds data. "
            "The last column shows how much of each reply is map coordinates, measured on replies that still hold their shape.", "",
            table(["API", "Replies checked", "Nested?", "Depth", "Fields", "Map coordinates"], rows), ""]


def fields_section(fields):
    text = ["## 6. Field list", "",
            "Fields TomTom actually sent us. \"Filled\" is the share of replies with a value in that field; some fields "
            f"appear only when there is a jam or incident. Our own saved columns are in `{FIELD_LIST_PATH.replace(os.sep, '/')}`.", ""]
    for api in APIS:
        label = APIS[api]["label"]
        chosen = [f for f in fields if f["source"] == "TomTom reply" and f["where"] == label]
        text += [f"### {label}", "",
                 table(["Field", "Type", "Filled", "Example", "Meaning", "Need?"],
                       [[f"`{f['field']}`", f["type"], f"{f['filled_pct']}%", f["example"], f["meaning"], f["need"]] for f in chosen]), ""]
    counts = Counter(f["need"] for f in fields if f["source"] == "TomTom reply")
    text += ["### Available but not requested", "",
             "TomTom's documentation lists these options. We have not requested them, so they are not in our data.", "",
             table(["API", "Option", "What it adds"], AVAILABLE_NOT_REQUESTED), "",
             f"TomTom reply fields by need: {counts[USING]} using now, {counts[MAYBE]} might use, {counts[NO]} not needed. "
             "These are first judgement calls for the guides to review.", ""]
    return text


def runs_check(runs, routes, locations, summaries):
    filled = Counter(slot_of(r) for r in runs)
    first, last = slot_of(runs[0]), slot_of(runs[-1])
    slots = []
    current = first
    while current <= last:
        slots.append(current)
        current += timedelta(minutes=SLOT_MINUTES)

    by_day = defaultdict(lambda: {"expected": 0, "filled": 0, "runs": 0})
    for slot in slots:
        day = by_day[slot.date()]
        day["expected"] += 1
        day["filled"] += 1 if filled[slot] else 0
        day["runs"] += filled[slot]
    day_rows = [[day.isoformat(), day.strftime("%A"), context.holiday_name(day) or "-", v["expected"], v["filled"],
                 f"{pct(v['filled'], v['expected'])}%", v["runs"] - v["filled"]] for day, v in sorted(by_day.items())]

    rush = [s for s in slots if s.hour in RUSH_HOURS]
    rest = [s for s in slots if s.hour not in RUSH_HOURS]
    rush_filled = sum(1 for s in rush if filled[s])
    rest_filled = sum(1 for s in rest if filled[s])

    gaps = [(a, b) for a, b in zip(runs, runs[1:]) if b - a > timedelta(minutes=GAP_MINUTES)]
    route_counts = Counter(r["run_time_ist"] for r in routes)
    location_counts = Counter(r["run_time_ist"] for r in locations)
    summary_counts = Counter(r["run_time_ist"] for r in summaries)
    short = sum(1 for r in runs
                if route_counts[r.strftime("%Y-%m-%d %H:%M:%S")] < len(config.ROUTES)
                or location_counts[r.strftime("%Y-%m-%d %H:%M:%S")] < len(config.LOCATIONS)
                or summary_counts[r.strftime("%Y-%m-%d %H:%M:%S")] < 1)

    filled_total = sum(1 for s in slots if filled[s])
    text = ["### 7a. Did all the runs happen?", "",
            f"Each 15-minute slot from the first run to the last should hold a run. {filled_total} of {len(slots)} slots "
            f"have one ({pct(filled_total, len(slots))}%). Part days have fewer slots.", "",
            table(["Date", "Day", "Holiday", "Slots expected", "Slots filled", "Filled", "Extra runs"], day_rows), "",
            f"Rush hours (8-11 am, 5-8 pm): {rush_filled} of {len(rush)} slots filled ({pct(rush_filled, len(rush))}%). "
            f"Other hours: {rest_filled} of {len(rest)} ({pct(rest_filled, len(rest))}%).", "",
            f"Runs missing some routes, points or the incident summary: {short}.", "",
            f"Extra runs are second runs in the same slot, usually the hourly backup. Remove them before final analysis. Total: {len(runs) - filled_total}.", ""]
    if gaps:
        longest = sorted(gaps, key=lambda g: g[0] - g[1])[:15]
        text += [f"Gaps over {GAP_MINUTES} minutes: {len(gaps)}. Longest:", "",
                 table(["From", "To", "Minutes"],
                       [[a.strftime("%Y-%m-%d %H:%M"), b.strftime("%Y-%m-%d %H:%M"), round((b - a).total_seconds() / 60)] for a, b in longest]), ""]
    else:
        text += [f"Gaps over {GAP_MINUTES} minutes: none.", ""]
    return text, pct(filled_total, len(slots)), pct(rush_filled, len(rush)), len(gaps)


def limit_refusals(apis):
    rows = []
    for api, data in apis.items():
        days = sorted(r["run_time_ist"][:10] for r in data if LIMIT_ERROR in (r.get("error_msg") or ""))
        if days:
            rows.append([APIS[api]["label"], len(days), days[0], days[-1]])
    return rows


def requests_check(apis, profiles, summaries):
    rows = []
    errors = Counter()
    total = ok_total = 0
    for api, data in apis.items():
        ok = sum(1 for r in data if r.get("status") == "ok")
        total += len(data)
        ok_total += ok
        for r in data:
            if r.get("status") != "ok":
                errors[(APIS[api]["label"], r.get("error_msg", ""))] += 1
        expected_raw = sum(1 for r in data if r.get("full_list_saved")) if api == "incidents" else ok
        rows.append([APIS[api]["label"], len(data), ok, len(data) - ok, f"{pct(ok, len(data))}%", expected_raw, profiles[api]["replies"]])

    hours = defaultdict(lambda: {"saved": 0, "had_incidents": False})
    for r in summaries:
        hour = hours[r["run_time_ist"][:13]]
        hour["saved"] += 1 if r.get("full_list_saved") else 0
        hour["had_incidents"] = hour["had_incidents"] or bool(r.get("incidents_total"))
    missing = sum(1 for h in hours.values() if h["had_incidents"] and not h["saved"])
    repeated = sum(1 for h in hours.values() if h["saved"] > 1)

    refused = limit_refusals(apis)
    text = ["### 7b. Did the requests succeed?", "",
            table(["API", "Requests", "Succeeded", "Failed", "Success", "Raw replies expected", "Raw replies saved"], rows), ""]
    if refused:
        text += ["Requests TomTom refused because the monthly free limit was used up:", "",
                 table(["API", "Refused", "First day", "Last day"], refused), ""]
    if errors:
        text += ["Errors:", "", table(["API", "Error", "Times"], [[k[0], k[1], n] for k, n in errors.most_common(15)]), ""]
    else:
        text += ["Errors: none.", ""]
    text += [f"Hourly incident list: {len(hours)} hours covered, {missing} with incidents but no saved list, "
             f"{repeated} with more than one list.", ""]
    return text, pct(ok_total, total), total - ok_total


def blanks_check(fields):
    rows = [[f["where"], f["field"], f"{100 - f['filled_pct']:.1f}%", f["meaning"]]
            for f in fields if f["source"] == "Our saved rows" and f["filled_pct"] < 100 and f["field"] not in EXPECTED_BLANK]
    text = ["### 7c. Are the fields filled in?", "",
            "Share of blank values in our saved columns, counting successful requests only. Some are normally blank: "
            "many incidents have no end time, delay or road number. `error_msg` and `holiday_name` are left out because they are usually blank.", ""]
    text += [table(["Collection", "Field", "Blank", "Meaning"], sorted(rows, key=lambda r: (r[0], r[1]))), ""] if rows else ["No blank values.", ""]
    return text


def shared_readings(locations):
    readings = defaultdict(dict)
    for r in locations:
        if r.get("status") == "ok":
            readings[r["location"]][r["run_time_ist"]] = (r.get("current_speed_kmh"), r.get("current_travel_s"), r.get("free_flow_travel_s"))
    rows = []
    for a, b in combinations(readings, 2):
        common = set(readings[a]) & set(readings[b])
        same = pct(sum(1 for run in common if readings[a][run] == readings[b][run]), len(common))
        if same >= SAME_READING_SHARE:
            rows.append([a, b, f"{same}%"])
    return rows


def quality_check(routes, locations):
    route_rows = []
    bad = 0
    flat = []
    for route in config.ROUTES:
        name = route["name"]
        data = [r for r in routes if r.get("route_name") == name and r.get("status") == "ok"]
        live = [r["live_min"] for r in data if r.get("live_min") is not None]
        ratios = [r["ratio_vs_empty"] for r in data if r.get("ratio_vs_empty") is not None]
        changes = changed_share(live)
        if changes < 100 * LIVE_CHANGE_SHARE:
            flat.append(name)
        bad += sum(1 for r in data if any((r.get(k) or 0) <= 0 for k in ("live_min", "usual_min", "no_traffic_min", "distance_km")))
        route_rows.append([name, len(data), f"{min(live, default=0):.2f}", f"{avg(live):.2f}", f"{max(live, default=0):.2f}",
                           f"{avg(ratios):.2f}", f"{changes}%", sum(1 for r in data if r.get("route_changed"))])

    point_rows = []
    low_total = conf_total = 0
    for point in config.LOCATIONS:
        name = point["name"]
        data = [r for r in locations if r.get("location") == name and r.get("status") == "ok"]
        speeds = [r["current_speed_kmh"] for r in data if r.get("current_speed_kmh") is not None]
        conf = [r["confidence"] for r in data if r.get("confidence") is not None]
        snapped = [r["snapped_m"] for r in data if r.get("snapped_m") is not None]
        stretch = [r["free_flow_speed_kmh"] * r["free_flow_travel_s"] / 3600 for r in data
                   if r.get("free_flow_speed_kmh") and r.get("free_flow_travel_s")]
        low = sum(1 for c in conf if c < LOW_CONFIDENCE)
        low_total += low
        conf_total += len(conf)
        changes = changed_share(speeds)
        if changes < 100 * LIVE_CHANGE_SHARE:
            flat.append(name)
        bad += sum(1 for s in speeds if s < 0) + sum(1 for c in conf if not 0 <= c <= 1)
        point_rows.append([name, len(data), min(speeds, default=0), f"{avg(speeds):.1f}", max(speeds, default=0),
                           f"{avg(conf):.2f}", f"{pct(low, len(conf))}%", max(snapped, default=0), f"{avg(stretch):.1f}",
                           sum(1 for r in data if r.get("road_closed")), f"{changes}%"])

    shared = shared_readings(locations)
    shared_text = [table(["Point", "Point", "Runs with the same reading"], shared), "",
                   "These points gave the same speed and travel times, so they are probably reading the same stretch of road.", ""] if shared else []
    text = ["### 7d. Is the data believable?", "",
            f"\"Changed\" is how often a value differs from the previous run. Under {LIVE_CHANGE_SHARE:.0%} would suggest the data may not be live.", "",
            table(["Route", "Rows", "Lowest min", "Average min", "Highest min", "Average live/empty", "Changed", "Route changed"], route_rows), "",
            table(["Point", "Rows", "Lowest km/h", "Average km/h", "Highest km/h", "Average confidence",
                   f"Confidence under {LOW_CONFIDENCE}", "Farthest snap m", "Road stretch km", "Closed", "Changed"], point_rows), "",
            "Road stretch is the length TomTom's reading covers, worked out from empty-road speed and time. A long stretch means the "
            "speed is an average for that whole stretch, not for the exact point.", "",
            *shared_text,
            f"Impossible values (zero or negative times or lengths, negative speeds, confidence outside 0-1): {bad}.", "",
            f"Routes or points that barely change: {', '.join(flat) or 'none'}.", ""]
    return text, bad, flat, pct(low_total, conf_total), shared


def holiday_check(routes, locations, summaries):
    wrong = 0
    for row in routes + locations + summaries:
        day = parse_time(row["run_time_ist"]).date()
        if bool(context.holiday_name(day)) != bool(row.get("is_holiday")):
            wrong += 1
    return wrong


def build_report(db, start, end):
    period = period_filter(start, end)
    routes = load_rows(db, "route_snapshots", period)
    locations = load_rows(db, "location_snapshots", period)
    summaries = load_rows(db, "incident_summaries", period)
    incidents = load_rows(db, "incident_snapshots", period)
    if not routes and not locations and not summaries:
        raise SystemExit("No collected data found in MongoDB.")

    apis = api_rows(routes, locations, summaries)
    runs = run_times(routes, locations, summaries)
    profiles = profile_raw(db, period)
    stored = storage_rows(db)
    saved = {"route_snapshots": routes, "location_snapshots": locations,
             "incident_summaries": summaries, "incident_snapshots": incidents}
    fields = field_list(profiles, saved)
    covered = (runs[-1] - runs[0]).total_seconds() / 86400

    volume, per_run_kb, disk_mb = volume_section(apis, runs, stored, sum(p["shapes_removed"] for p in profiles.values()))
    run_text, slots_pct, rush_pct, gap_count = runs_check(runs, routes, locations, summaries)
    request_text, ok_pct, failed = requests_check(apis, profiles, summaries)
    quality_text, bad, flat, low_pct, shared = quality_check(routes, locations)
    wrong_labels = holiday_check(routes, locations, summaries)
    undescribed = [f["field"] for f in fields if f["meaning"] == "Not yet described"]
    refused = limit_refusals(apis)
    complete = (f"{datetime.strptime(config.COMPLETE_DATA_START, '%Y-%m-%d'):%d %b} to "
                f"{datetime.strptime(config.COMPLETE_DATA_END, '%Y-%m-%d'):%d %b %Y}")

    generated = datetime.now(ZoneInfo(config.TIMEZONE)).strftime("%Y-%m-%d %H:%M")
    status = "Preliminary" if covered < FULL_PERIOD_DAYS else "Full period"
    chosen = f" Period chosen: {start or 'first run'} to {end or 'last run'}." if start or end else ""
    summary = ["# Traffic data report", "",
               f"Generated {generated} IST. **{status}:** covers {covered:.1f} days, from "
               f"{runs[0].strftime('%Y-%m-%d %H:%M')} to {runs[-1].strftime('%Y-%m-%d %H:%M')} IST, with {len(runs)} runs.{chosen}", "",
               "## 1. Summary", "",
               f"- **Complete data:** every route, point and incident request was collected from {complete}."
               + (" We are continuing to collect data." if config.COLLECTION_ONGOING else ""),
               f"- **Volume:** about {per_run_kb:.0f} KB fetched per run, or {per_run_kb * 672 / 1024:.0f} MB per 7 days. The database uses {disk_mb:.1f} MB on disk so far.",
               f"- **Runs:** {slots_pct}% of 15-minute slots have a run ({rush_pct}% in rush hours), with {gap_count} gaps over {GAP_MINUTES} minutes.",
               f"- **Requests:** {ok_pct}% succeeded, {failed} failed.",
               *[f"- **Free limit used up:** TomTom refused {n} {label} requests from {first} to {last}."
                 for label, n, first, last in refused],
               f"- **Believability:** {bad} impossible values; {low_pct}% of flow readings have confidence under {LOW_CONFIDENCE}; "
               f"{len(flat)} routes or points barely change; {len(shared)} pairs of points give the same reading.",
               f"- **Holiday labels:** {wrong_labels} saved rows disagree with the current holiday list. {len(config.FESTIVAL_DAYS)} festival days are in `config.py`.",
               "- **Not available from these APIs:** signal status, a car's wait at a signal, signal timing, vehicle counts and internal weights (section 9)."]
    if undescribed:
        summary.append(f"- **Fields not yet described:** {', '.join(sorted(set(undescribed)))}.")
    summary.append("")

    parts = summary + volume + timing_section(apis) + quota_section(apis, runs) + structure_section(profiles) + fields_section(fields)
    parts += ["## 7. Completeness", ""] + run_text + request_text + blanks_check(fields) + quality_text
    parts += ["## 8. Free vs paid", "",
              "From the TomTom and Google pricing pages when last checked. Recheck before quoting. Paying mostly buys more requests, not more fields.", "",
              table(["Product", "Cost", "Allowance", "Notes"], FREE_VS_PAID), "",
              "## 9. What we can't get", "",
              "None of these is in the free replies. The third column is how we can estimate it from data we already have; "
              "estimates are averages, not measurements.", "",
              table(["Question", "Why not", "How we can estimate it", "Paid option"], CANNOT_GET), ""]
    return "\n".join(parts), fields


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", help="first day, YYYY-MM-DD")
    parser.add_argument("--end", help="last day, YYYY-MM-DD")
    args = parser.parse_args()
    client, db = connect()
    try:
        report, fields = build_report(db, args.start, args.end)
    finally:
        client.close()
    os.makedirs(REPORT_DIR, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)
    with open(FIELD_LIST_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["source", "where", "field", "type", "filled_pct", "example", "meaning", "need"])
        writer.writeheader()
        writer.writerows(fields)
    print(f"Saved {REPORT_PATH} and {FIELD_LIST_PATH}")


if __name__ == "__main__":
    main()
