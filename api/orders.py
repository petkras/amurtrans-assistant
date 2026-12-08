import hmac
import json
import os
from http.server import BaseHTTPRequestHandler
from bot.orders import KEY, STAGES, orders
from bot.session_store import UpstashSessionStore, SessionStoreUnavailable

class handler(BaseHTTPRequestHandler):
    def respond(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        code = os.getenv("CRM_ACCESS_CODE","")
        return bool(code) and hmac.compare_digest(self.headers.get("Authorization","").encode(), f"Bearer {code}".encode())

    def do_GET(self):
        if not self.authorized():
            return self.respond(403,{"error":"Введите код доступа"})
        try:
            self.respond(200, orders(UpstashSessionStore.from_env()))
        except (SessionStoreUnavailable, AttributeError):
            self.respond(503, {"error":"Реестр временно недоступен"})

    def do_POST(self):
        if not self.authorized():
            return self.respond(403,{"error":"Неверный код доступа"})
        length = int(self.headers.get("Content-Length","0"))
        if not 0 < length < 4096:
            return self.respond(400,{"error":"Некорректный запрос"})
        try:
            data = json.loads(self.rfile.read(length))
            number, stage, note = (data[k] for k in ("number","stage","note"))
            if not all(isinstance(v,str) for v in (number,stage,note)) or stage not in STAGES or len(note)>300:
                raise ValueError
        except (ValueError,TypeError,KeyError):
            return self.respond(400,{"error":"Проверьте статус и текст отклонения"})
        script = """
        local raw=redis.call('HGET',KEYS[1],ARGV[1])
        if not raw then return 0 end
        local order=cjson.decode(raw)
        order.stage=ARGV[2]
        order.note=ARGV[3]
        redis.call('HSET',KEYS[1],ARGV[1],cjson.encode(order))
        return 1
        """
        try:
            store=UpstashSessionStore.from_env()
            if not store.command("EVAL",script,1,KEY,number,stage,note):
                return self.respond(404,{"error":"Заявка не найдена"})
            self.respond(200,{"ok":True})
        except (SessionStoreUnavailable, AttributeError):
            self.respond(503,{"error":"Реестр временно недоступен"})
