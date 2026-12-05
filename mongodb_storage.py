from datetime import datetime
import os
from zoneinfo import ZoneInfo

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import CollectionInvalid, PyMongoError

import config

COLLECTIONS = {
    "routes": "route_snapshots",
    "locations": "location_snapshots",
    "incident_summary": "incident_summaries",
    "raw_responses": "raw_responses",
    "coverage_routes": "coverage_route_snapshots",
    "coverage_points": "point_snapshots",
    "incidents": "incident_snapshots",
    "incident_runs": "incident_runs",
}


def _collection(kind: str) -> Collection:
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        raise RuntimeError(
            "MONGODB_URI is not set. Add your MongoDB Atlas connection string to .env."
        )

    database_name = os.environ.get("MONGODB_DATABASE", "jadavpur_traffic")
    collection_name = COLLECTIONS.get(kind)
    if collection_name is None:
        raise ValueError(f"Unsupported MongoDB collection kind: {kind}")

<<<<<<< HEAD
    client = MongoClient(uri, serverSelectionTimeoutMS=config.REQUEST_TIMEOUT * 1000)
    database = client[database_name]
    try:
        collection_info = next(
            database.list_collections(filter={"name": collection_name}),
            None,
        )
        if collection_info is None and kind == "coverage_routes":
            try:
                database.create_collection(
                    collection_name,
                    timeseries={"timeField": "observed_at"},
                )
            except CollectionInvalid:
                # Another collector may have created it after list_collections.
                pass
            collection_info = next(
                database.list_collections(filter={"name": collection_name}),
                None,
            )

        timeseries = (collection_info or {}).get("options", {}).get("timeseries")
        if kind == "coverage_routes" and not timeseries:
            raise RuntimeError(
                f"MongoDB collection {collection_name!r} must be a time-series "
                "collection."
            )

        collection = database[collection_name]
        if not timeseries:
            collection.create_index("observed_at")
            if kind in {"routes", "coverage_routes"}:
                collection.create_index([("route_name", 1), ("observed_at", -1)])
            elif kind == "coverage_points":
                collection.create_index([("point_name", 1), ("observed_at", -1)])
        return collection
    except (PyMongoError, RuntimeError):
        client.close()
        raise
=======
    collection = client[database_name][collection_name]
    collection.create_index("observed_at")
    if kind in {"routes", "coverage_routes"}:
        collection.create_index([("route_name", 1), ("observed_at", -1)])
    elif kind == "coverage_points":
        collection.create_index([("point_name", 1), ("observed_at", -1)])
    elif kind == "locations":
        collection.create_index([("location", 1), ("observed_at", -1)])
    elif kind == "raw_responses":
        collection.create_index([("api", 1), ("name", 1), ("observed_at", -1)])
    return collection
>>>>>>> 6b1635b5a9b3a5fb25b8a031d1e3cb238d4e4c7f


def save(kind: str, rows: list[dict]) -> int:
    if not rows:
        return 0

    collection = _collection(kind)
    try:
        time_field = (
            collection.options().get("timeseries", {}).get("timeField", "observed_at")
        )
        documents = []
        for row in rows:
            document = dict(row)
            observed_at = datetime.strptime(
                row["run_time_ist"], "%Y-%m-%d %H:%M:%S"
            ).replace(tzinfo=ZoneInfo(config.TIMEZONE))
            document["observed_at"] = observed_at
            document[time_field] = observed_at
            documents.append(document)

        result = collection.insert_many(documents)
        return len(result.inserted_ids)
    finally:
        collection.database.client.close()


def save_incident_run(ctx: dict, incidents: list[dict]) -> None:
    collection = _collection("incident_runs")
    document = {
        **ctx,
        "observed_at": datetime.strptime(
            ctx["run_time_ist"], "%Y-%m-%d %H:%M:%S"
        ).replace(tzinfo=ZoneInfo(config.TIMEZONE)),
        "incident_count": len(incidents),
        "incidents": incidents,
    }
    try:
        collection.insert_one(document)
    finally:
        collection.database.client.close()


def has_rows_starting(kind: str, time_prefix: str) -> bool:
    # True if a document's run_time_ist starts with time_prefix,
    # e.g. "2026-11-02 18" = "anything saved during 6 pm on 2 Nov?"
    collection = _collection(kind)
    try:
        return collection.find_one({"run_time_ist": {"$regex": f"^{time_prefix}"}}, {"_id": 1}) is not None
    finally:
        collection.database.client.close()
