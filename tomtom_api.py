import math
import os
import time
import requests
import config

ROUTING_URL = "https://api.tomtom.com/routing/1/calculateRoute/"
FLOW_URL = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
INCIDENTS_URL = "https://api.tomtom.com/traffic/services/5/incidentDetails"

def get_key():
    key = os.environ.get("TOMTOM_KEY")
    if not key:
        raise SystemExit("TOMTOM_KEY is not set.")
    return key

def _get_json(url, params):
    started = time.perf_counter()
    try:
        res = requests.get(url, params=params, timeout=config.REQUEST_TIMEOUT)
    except requests.RequestException as e:
        raise RuntimeError(f"Network error ({type(e).__name__})") from None
    try:
        data = res.json()
    except ValueError:
        raise RuntimeError(f"Non-JSON reply (HTTP {res.status_code})") from None
    if res.status_code != 200:
        err = data.get("error") or data.get("detailedError") or {}
        msg = err.get("description") or err.get("message") or str(data)[:100]
        raise RuntimeError(f"TomTom error (HTTP {res.status_code}): {msg}")
    # How long TomTom took to answer, and how big the unpacked reply was.
    size = {"response_ms": round((time.perf_counter() - started) * 1000),
            "response_kb": round(len(res.content) / 1024, 2)}
    return data, size

<<<<<<< HEAD
def route(route, key, with_shape=False, signal_delay_exclusion_reason=None):
    points = [route["start"], route["end"]]
=======
def route(route, key, with_shape=False, with_raw=False):
    points = [route["start"]] + ([route["via"]] if route.get("via") else []) + [route["end"]]
>>>>>>> 6b1635b5a9b3a5fb25b8a031d1e3cb238d4e4c7f
    coords = ":".join(f"{p['lat']},{p['lon']}" for p in points)

    params = {
        "key": key,
        "traffic": "true",
        "travelMode": "car",
        "computeTravelTimeFor": "all",
        "sectionType": "traffic",
    }
    data, size = _get_json(f"{ROUTING_URL}{coords}/json", params)
    if not data.get("routes"):
        raise RuntimeError("TomTom returned no route")

    r = data["routes"][0]
    s = r["summary"]
    jams = [sec for sec in r.get("sections", []) if sec.get("sectionType") == "TRAFFIC"]

    def minutes(field):
        return round(s[field] / 60, 2) if s.get(field) is not None else None

    result = {
        "distance_km": round(s["lengthInMeters"] / 1000, 2),
        "live_min": minutes("travelTimeInSeconds"),
        "historic_min": minutes("historicTrafficTravelTimeInSeconds"),
        "no_traffic_min": minutes("noTrafficTravelTimeInSeconds"),
        "delay_min": round(s.get("trafficDelayInSeconds", 0) / 60, 2),
<<<<<<< HEAD
        "jam_sections": len(jams),         
        "signal_delay_estimate": _signal_delay_estimate(
            s, s["lengthInMeters"] / 1000, signal_delay_exclusion_reason
        ),
=======
        "jam_sections": len(jams),
        **size,
>>>>>>> 6b1635b5a9b3a5fb25b8a031d1e3cb238d4e4c7f
    }
    if with_raw:
        result["raw"] = data
    if with_shape:
        result["shape"] = [(p["latitude"], p["longitude"]) for leg in r["legs"] for p in leg["points"]]
    return result

def location_flow(point, key, with_shape=False, with_raw=False):
    params = {"key": key, "point": f"{point['lat']},{point['lon']}", "unit": "KMPH"}
    data, size = _get_json(FLOW_URL, params)
    f = data["flowSegmentData"]
    road = [(c["latitude"], c["longitude"]) for c in f.get("coordinates", {}).get("coordinate", [])]
    snapped_m = _distance_to_road_m(point["lat"], point["lon"], road)

    result = {
        "road_class": f.get("frc"),#FRC0 is a motorway, FRC6 a small local road
        "current_speed_kmh": f.get("currentSpeed"),
        "free_flow_speed_kmh": f.get("freeFlowSpeed"),
        "current_travel_s": f.get("currentTravelTime"),
        "free_flow_travel_s": f.get("freeFlowTravelTime"),
        "confidence": f.get("confidence"),
        "road_closed": f.get("roadClosure"),
        "snapped_m": round(snapped_m) if snapped_m is not None else None,
        **size,
    }
    if with_raw:
        result["raw"] = data
    if with_shape:
        result["shape"] = road
    return result

INCIDENT_TYPES = {
    0: "Unknown", 1: "Accident", 2: "Fog", 3: "Dangerous conditions", 4: "Rain", 5: "Ice",
    6: "Jam", 7: "Lane closed", 8: "Road closed", 9: "Road works", 10: "Wind",
    11: "Flooding", 14: "Broken-down vehicle",
}
DELAY_SIZES = {0: "Unknown", 1: "Minor", 2: "Moderate", 3: "Major", 4: "Undefined"}

def _signal_delay_estimate(summary, distance_km, exclusion_reason=None):
    """Return an inferred signal/queue delay with enough context to audit it."""
    live_s = summary.get("travelTimeInSeconds")
    empty_road_s = summary.get("noTrafficTravelTimeInSeconds")
    historic_s = summary.get("historicTrafficTravelTimeInSeconds")

    estimate = {
        "eligible": not exclusion_reason,
        "exclusion_reason": exclusion_reason,
        "method": "trafficDelayInSeconds_vs_noTrafficTravelTimeInSeconds",
        "delay_seconds": None,
        "delay_minutes": None,
        "delay_per_km_seconds": None,
        "live_minus_historic_seconds": (
            round(live_s - historic_s, 2)
            if live_s is not None and historic_s is not None
            else None
        ),
    }
    if exclusion_reason or distance_km <= 0:
        return estimate

    reported_delay_s = summary.get("trafficDelayInSeconds")
    if reported_delay_s is None and live_s is not None and empty_road_s is not None:
        reported_delay_s = live_s - empty_road_s
    if reported_delay_s is None:
        return estimate

    delay_s = max(0, round(reported_delay_s, 2))
    estimate.update({
        "delay_seconds": delay_s,
        "delay_minutes": round(delay_s / 60, 2),
        "delay_per_km_seconds": round(delay_s / distance_km, 2),
    })
    return estimate

def area_incidents(box, key):
    return area_incidents_full(box, key)[0]

def area_incidents_full(box, key):
    # Returns (list of incidents, TomTom's raw reply, response size/time).
    fields = ("{incidents{type,geometry{type,coordinates},properties{id,iconCategory,magnitudeOfDelay,"
              "events{description},startTime,endTime,from,to,length,delay,roadNumbers,"
              "probabilityOfOccurrence,lastReportTime}}}")
    params = {
        "key": key,
        "bbox": f"{box['min_lon']},{box['min_lat']},{box['max_lon']},{box['max_lat']}",
        "fields": fields,
        "language": "en-GB",
        "timeValidityFilter": "present",
    }
    data, size = _get_json(INCIDENTS_URL, params)
    incidents = []
    for item in data.get("incidents", []):
        p = item.get("properties", {})
        geom = item.get("geometry", {})
        coords = geom.get("coordinates", [])
        if geom.get("type") == "LineString":
            shape = [(c[1], c[0]) for c in coords]
        elif coords:
            shape = [(coords[1], coords[0])]
        else:
            shape = []
        mid = shape[len(shape) // 2] if shape else (None, None)
        incidents.append({
            "incident_id": p.get("id"),
            "type": INCIDENT_TYPES.get(p.get("iconCategory"), "Unknown"),
            "severity": DELAY_SIZES.get(p.get("magnitudeOfDelay"), "Unknown"),
            "description": "; ".join(e.get("description", "") for e in p.get("events") or []),
            "from": p.get("from"),
            "to": p.get("to"),
            "length_m": round(p["length"]) if p.get("length") is not None else None,
            "delay_s": p.get("delay"),
            "roads": ", ".join(p.get("roadNumbers") or []),
            "start_time": p.get("startTime"),
            "end_time": p.get("endTime"),
            "probability": p.get("probabilityOfOccurrence"),
            "last_report": p.get("lastReportTime"),
            "lat": round(mid[0], 5) if mid[0] is not None else None,
            "lon": round(mid[1], 5) if mid[1] is not None else None,
            "shape": shape,
        })
    return incidents, data, size

def _distance_to_road_m(lat, lon, road):
    if not road:
        return None
    m_per_deg_lat = 111320
    m_per_deg_lon = 111320 * math.cos(math.radians(lat))
    xy = [((lo - lon) * m_per_deg_lon, (la - lat) * m_per_deg_lat) for la, lo in road]
    if len(xy) == 1:
        return math.hypot(*xy[0])
    best = float("inf")
    for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
        dx, dy = x2 - x1, y2 - y1
        length_sq = dx * dx + dy * dy
        t = 0 if length_sq == 0 else max(0, min(1, -(x1 * dx + y1 * dy) / length_sq))
        best = min(best, math.hypot(x1 + t * dx, y1 + t * dy))
    return best