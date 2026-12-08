import json
from datetime import datetime, timezone

KEY = "amurtrans:crm:orders"
STAGES = ("На согласовании", "Запланирован", "В пути", "Доставлен", "Закрыт")
FIELDS = ("origin", "destination", "cargo", "places", "weight", "date")

def register(store, event, values):
    number = f"AT-TG-{event}"
    order = {k: values.get(k, "") for k in FIELDS}
    order.update(number=number, stage=STAGES[0], note="", created=datetime.now(timezone.utc).isoformat())
    store.command("HSETNX", KEY, number, json.dumps(order, ensure_ascii=False))
    return number

def orders(store):
    return sorted((json.loads(v) for v in (store.command("HVALS", KEY) or [])),
                  key=lambda row: row["created"], reverse=True)
