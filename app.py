from flask import Flask, request, jsonify
from datetime import datetime

from log_core import LogStore, LogIndexer, AlertManager

app = Flask(__name__)

log_store = LogStore()
log_indexer = LogIndexer()
alert_manager = AlertManager(log_store)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "timestamp": datetime.now().isoformat()})


@app.route("/logs", methods=["POST"])
def add_log():
    data = request.json

    level = data.get("level", "INFO")
    message = data.get("message", "")
    source = data.get("source", "api")
    metadata = data.get("metadata", {})

    log_entry = log_store.add_log(level, message, source, metadata)
    log_indexer.index_log(log_entry)

    return jsonify({"success": True, "log": log_entry})


@app.route("/logs", methods=["GET"])
def get_logs():
    limit = request.args.get("limit", 100, type=int)
    logs = log_store.get_all_logs(limit)
    return jsonify({"logs": logs})


@app.route("/logs/<int:log_id>", methods=["GET"])
def get_log(log_id):
    log = log_store.get_log(log_id)
    if log:
        return jsonify(log)
    return jsonify({"error": "Log not found"}), 404


@app.route("/logs/<int:log_id>", methods=["DELETE"])
def delete_log(log_id):
    log_store.delete_log(log_id)
    return jsonify({"success": True})


@app.route("/search", methods=["GET"])
def search():
    query = request.args.get("q", "")
    level = request.args.get("level")
    source = request.args.get("source")
    date = request.args.get("date")

    results = []

    if query:
        log_ids = log_indexer.search(query)
        results = [log_store.get_log(lid) for lid in log_ids if log_store.get_log(lid)]
    elif level:
        log_ids = log_indexer.search_by_level(level)
        results = [log_store.get_log(lid) for lid in log_ids if log_store.get_log(lid)]
    elif source:
        log_ids = log_indexer.search_by_source(source)
        results = [log_store.get_log(lid) for lid in log_ids if log_store.get_log(lid)]
    elif date:
        log_ids = log_indexer.search_by_date(date)
        results = [log_store.get_log(lid) for lid in log_ids if log_store.get_log(lid)]
    else:
        results = log_store.get_all_logs()

    return jsonify({"results": results, "count": len(results)})


@app.route("/alerts", methods=["GET"])
def get_alerts():
    return jsonify({"alerts": alert_manager.get_alerts()})


@app.route("/alerts", methods=["POST"])
def create_alert():
    data = request.json
    alert = alert_manager.create_alert(
        name=data["name"], condition=data["condition"], action=data.get("action", {})
    )
    return jsonify({"success": True, "alert": alert})


@app.route("/alerts/check", methods=["POST"])
def check_alerts():
    triggered = alert_manager.check_alerts()
    return jsonify({"triggered": triggered, "count": len(triggered)})


@app.route("/stats", methods=["GET"])
def get_stats():
    logs = log_store.get_all_logs(limit=1000)

    level_counts = {}
    source_counts = {}

    for log in logs:
        level = log.get("level", "UNKNOWN")
        source = log.get("source", "unknown")

        level_counts[level] = level_counts.get(level, 0) + 1
        source_counts[source] = source_counts.get(source, 0) + 1

    return jsonify(
        {"total_logs": len(logs), "by_level": level_counts, "by_source": source_counts}
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
