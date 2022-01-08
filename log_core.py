import os
import json
import re
from datetime import datetime
from collections import defaultdict


class LogIndexer:
    def __init__(self, index_file="log_index.json"):
        self.index_file = index_file
        self.index = self._load_index()

    def _load_index(self):
        if os.path.exists(self.index_file):
            with open(self.index_file, "r") as f:
                return json.load(f)
        return {"by_level": {}, "by_source": {}, "by_date": {}, "search_index": {}}

    def _save_index(self):
        with open(self.index_file, "w") as f:
            json.dump(self.index, f, indent=2)

    def index_log(self, log_entry):
        level = log_entry.get("level", "INFO")
        source = log_entry.get("source", "unknown")
        timestamp = log_entry.get("timestamp", "")
        date = (
            timestamp.split("T")[0]
            if timestamp
            else datetime.now().isoformat().split("T")[0]
        )
        message = log_entry.get("message", "")

        if level not in self.index["by_level"]:
            self.index["by_level"][level] = []
        self.index["by_level"][level].append(log_entry["id"])

        if source not in self.index["by_source"]:
            self.index["by_source"][source] = []
        self.index["by_source"][source].append(log_entry["id"])

        if date not in self.index["by_date"]:
            self.index["by_date"][date] = []
        self.index["by_date"][date].append(log_entry["id"])

        words = re.findall(r"\w+", message.lower())
        for word in words:
            if word not in self.index["search_index"]:
                self.index["search_index"][word] = []
            self.index["search_index"][word].append(log_entry["id"])

        self._save_index()

    def search_by_level(self, level):
        return self.index["by_level"].get(level, [])

    def search_by_source(self, source):
        return self.index["by_source"].get(source, [])

    def search_by_date(self, date):
        return self.index["by_date"].get(date, [])

    def search(self, query):
        words = re.findall(r"\w+", query.lower())
        if not words:
            return []

        result_sets = []
        for word in words:
            if word in self.index["search_index"]:
                result_sets.append(set(self.index["search_index"][word]))

        if result_sets:
            return list(result_sets[0].intersection(*result_sets))
        return []


class LogStore:
    def __init__(self, storage_file="logs.json"):
        self.storage_file = storage_file
        self.logs = self._load_logs()
        self.next_id = max([l["id"] for l in self.logs], default=0) + 1

    def _load_logs(self):
        if os.path.exists(self.storage_file):
            with open(self.storage_file, "r") as f:
                return json.load(f)
        return []

    def _save_logs(self):
        with open(self.storage_file, "w") as f:
            json.dump(self.logs, f, indent=2)

    def add_log(self, level, message, source="app", metadata=None):
        log_entry = {
            "id": self.next_id,
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message,
            "source": source,
            "metadata": metadata or {},
        }
        self.next_id += 1
        self.logs.append(log_entry)
        self._save_logs()
        return log_entry

    def get_log(self, log_id):
        return next((log for log in self.logs if log["id"] == log_id), None)

    def get_all_logs(self, limit=100):
        return self.logs[-limit:]

    def delete_log(self, log_id):
        self.logs = [log for log in self.logs if log["id"] != log_id]
        self._save_logs()

    def clear_all(self):
        self.logs = []
        self._save_logs()


class AlertManager:
    def __init__(self, log_store):
        self.log_store = log_store
        self.alerts = []

    def create_alert(self, name, condition, action):
        alert = {
            "id": len(self.alerts) + 1,
            "name": name,
            "condition": condition,
            "action": action,
            "enabled": True,
            "triggered_count": 0,
        }
        self.alerts.append(alert)
        return alert

    def check_alerts(self):
        triggered = []
        for alert in self.alerts:
            if not alert["enabled"]:
                continue

            condition = alert["condition"]
            logs = self.log_store.get_all_logs()

            should_trigger = False
            if condition["type"] == "level":
                should_trigger = any(log["level"] == condition["value"] for log in logs)
            elif condition["type"] == "contains":
                should_trigger = any(
                    condition["value"] in log["message"] for log in logs
                )
            elif condition["type"] == "count":
                count = len(
                    [
                        log
                        for log in logs
                        if log["level"] == condition.get("level", "ERROR")
                    ]
                )
                should_trigger = count >= condition["value"]

            if should_trigger:
                alert["triggered_count"] += 1
                triggered.append(alert)

        return triggered

    def get_alerts(self):
        return self.alerts


if __name__ == "__main__":
    store = LogStore()
    indexer = LogIndexer()

    store.add_log("INFO", "Application started", "app")
    store.add_log("ERROR", "Database connection failed", "db", {"host": "localhost"})

    indexer.index_log(store.logs[0])
    indexer.index_log(store.logs[1])

    print(f"Total logs: {len(store.logs)}")
    print(f"Error logs: {indexer.search_by_level('ERROR')}")
