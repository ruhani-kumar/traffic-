import os
from datetime import date, timedelta
from pymongo import MongoClient
import config
import context

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

VIEWS = {
    "routes_clean": {"source": "route_snapshots", "key": "route_name"},
    "points_clean": {"source": "location_snapshots", "key": "location"},
    "incidents_clean": {"source": "incident_summaries", "key": None},
}
HOLIDAY_YEARS = [2026, 2027]
SLOT_MINUTES = 15
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HIDDEN_FIELDS = ["_id", "is_holiday", "status", "error_msg", "source"]


def holiday_table():
    days = {}
    day = date(HOLIDAY_YEARS[0], 1, 1)
    while day.year <= HOLIDAY_YEARS[-1]:
        name = context.holiday_name(day)
        if name:
            days[day.isoformat()] = name
        day += timedelta(days=1)
    return days


def pipeline(key, holidays):
    tz = config.TIMEZONE
    dates = list(holidays)
    names = [holidays[d] for d in dates]
    group_id = {"slot": "$slot_ist", "key": f"${key}"} if key else "$slot_ist"
    return [
        {"$sort": {"observed_at": 1}},
        {"$match": {"status": "ok"}},
        {"$addFields": {"slot_ist": {"$dateTrunc": {"date": "$observed_at", "unit": "minute",
                                                    "binSize": SLOT_MINUTES, "timezone": tz}}}},
        {"$group": {"_id": group_id, "doc": {"$first": "$$ROOT"}}},
        {"$replaceRoot": {"newRoot": "$doc"}},
        {"$addFields": {
            "date_ist": {"$dateToString": {"date": "$observed_at", "format": "%Y-%m-%d", "timezone": tz}},
            "time_ist": {"$dateToString": {"date": "$slot_ist", "format": "%H:%M", "timezone": tz}},
            "hour_ist": {"$hour": {"date": "$observed_at", "timezone": tz}},
            "weekday_num": {"$isoDayOfWeek": {"date": "$observed_at", "timezone": tz}},
        }},
        {"$addFields": {
            "weekday": {"$arrayElemAt": [WEEKDAYS, {"$subtract": ["$weekday_num", 1]}]},
            "holiday_name": {"$let": {
                "vars": {"i": {"$indexOfArray": [dates, "$date_ist"]}},
                "in": {"$cond": [{"$gte": ["$$i", 0]}, {"$arrayElemAt": [names, "$$i"]}, ""]},
            }},
        }},
        {"$addFields": {
            "day_type": {"$switch": {
                "branches": [
                    {"case": {"$ne": ["$holiday_name", ""]}, "then": "Holiday"},
                    {"case": {"$gte": ["$weekday_num", 6]}, "then": "Weekend"},
                ],
                "default": "Working day",
            }},
            "complete_period": {"$and": [{"$gte": ["$date_ist", config.COMPLETE_DATA_START]},
                                         {"$lte": ["$date_ist", config.COMPLETE_DATA_END]}]},
        }},
        {"$project": {field: 0 for field in HIDDEN_FIELDS}},
    ]


def main():
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        raise SystemExit("MONGODB_URI is not set. Add your MongoDB Atlas connection string to .env.")
    client = MongoClient(uri, serverSelectionTimeoutMS=config.REQUEST_TIMEOUT * 1000)
    try:
        db = client[os.environ.get("MONGODB_DATABASE", "jadavpur_traffic")]
        existing = {info["name"]: info.get("type") for info in db.list_collections()}
        holidays = holiday_table()
        for name, view in VIEWS.items():
            if name in existing and existing[name] != "view":
                raise SystemExit(f"{name} already exists and is not a view; not touching it.")
            if name in existing:
                db.drop_collection(name)
            db.create_collection(name, viewOn=view["source"], pipeline=pipeline(view["key"], holidays))
            print(f"{name}: {db[name].count_documents({})} rows from {view['source']}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
