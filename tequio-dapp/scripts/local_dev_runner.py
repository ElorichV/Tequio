#!/usr/bin/env python3
"""La Base de Tequio en local, sin Docker ni AWS.

- REST en http://localhost:8000 (mismas rutas que API Gateway HTTP API, ver backend/routes.json)
- WebSocket en ws://localhost:8001/?ticket=<ticket>
- DynamoDB y SSM simulados con moto en memoria (se pierden al reiniciar)
- Invoca exactamente las mismas Lambdas de backend/handlers con eventos de API Gateway v2
- Conciliación cada 15 s y relayer cada 10 s, igual que los EventBridge de TequioStack

Uso:
  python tequio-dapp/scripts/local_dev_runner.py                 # PEY_MODE=mock
  PEY_MODE=live PEY_API_KEY=... python tequio-dapp/scripts/local_dev_runner.py
"""

import argparse
import asyncio
import importlib
import json
import logging
import os
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

for k, v in {"AWS_DEFAULT_REGION": "us-east-1", "AWS_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "local",
             "AWS_SECRET_ACCESS_KEY": "local", "TABLE_NAME": "TequioTable", "PEY_MODE": "mock",
             "DEMO_ACCOUNT_ID": "puesto-rosa-01", "PUBLIC_BASE_URL": "http://localhost:8000",
             "ALLOW_SIGNUP": "true"}.items():
    os.environ.setdefault(k, v)

log = logging.getLogger("tequio.local")


def build_routes():
    table = json.loads((BACKEND / "routes.json").read_text())
    routes = []
    for module, keys in table.items():
        mod = importlib.import_module(f"handlers.{module}")
        for key in keys:
            method, path = key.split(" ", 1)
            names = re.findall(r"{(\w+)}", path)
            rx = re.compile("^" + re.sub(r"{\w+}", r"([^/]+)", path) + "$")
            routes.append((method, rx, names, key, mod))
    # Las rutas literales ganan sobre las de parámetros (p. ej. /api/webhooks/pey).
    routes.sort(key=lambda r: len(r[2]))
    return routes


def seed(pin: str, demo_max_cents: int | None) -> dict:
    from tequio import accounts, customer, db, pey, secrets_store
    from tequio.auth import Principal

    if os.environ["PEY_MODE"] == "live":
        if os.environ.get("PEY_API_KEY"):
            secrets_store.put(secrets_store.account_path(os.environ["DEMO_ACCOUNT_ID"], "pey", "api-key"), os.environ["PEY_API_KEY"])
        if os.environ.get("PEY_WEBHOOK_SECRET"):
            secrets_store.put(secrets_store.account_path(os.environ["DEMO_ACCOUNT_ID"], "pey", "webhook-secret"),
                              os.environ["PEY_WEBHOOK_SECRET"])
    res = accounts.create_account(
        {"displayName": "Centro de Copias y Papelería Rosa", "businessKeyword": "nopal", "loginHandle": "rosa",
         "pin": pin, "entityType": "PERSON", "accountMode": "MERCHANT"},
        account_id=os.environ["DEMO_ACCOUNT_ID"], demo_max_cents=demo_max_cents, show_public_stats=True,
    )
    bank_id = os.environ.get("PEY_BANK_ACCOUNT_ID") or "mockbank_rosa_01"
    db.table().put_item(Item={"PK": db.acc_pk(res["accountId"]), "SK": f"BANK#{bank_id}", "bankAccountId": bank_id,
                              "alias": "Caja Principal", "beneficiaryName": "Papelería Rosa",
                              "bankCode": "012", "bankName": "BBVA Mexico",
                              "clabeLast4": os.environ.get("PEY_BANK_CLABE_LAST4", "5713"),
                              "codiStatus": "ACTIVE", "isDefault": True, "entity": "PERSON"})
    pey.webhook_secret_for(res["accountId"]) if os.environ["PEY_MODE"] == "mock" else None

    # Cuenta demo Modo Cliente (CUSTOMER) con perfil CLABE de ejemplo (solo clabeLast4 en DynamoDB)
    cli = accounts.create_account(
        {"displayName": "Axel Cliente", "businessKeyword": "axel", "loginHandle": "cliente",
         "pin": pin, "entityType": "PERSON", "accountMode": "CUSTOMER"},
        account_id="cliente-axel-01",
    )
    customer.create_transfer_profile(
        Principal(user_id=cli["userId"], account_id=cli["accountId"], role="OWNER"),
        {"alias": "Mi cuenta reembolsos", "beneficiaryName": "Axel Linares",
         "clabe": "032180000118359719", "purpose": "REFUND"},
    )
    return res


def make_app(routes, ws_hub):
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import Response

    app = FastAPI(title="Tequio local", docs_url=None, redoc_url=None)
    app.add_middleware(CORSMiddleware, allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
                       allow_methods=["*"], allow_headers=["*"])

    @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE"])
    async def gateway(full_path: str, request: Request):
        path = "/" + full_path
        body = await request.body()
        for method, rx, names, key, mod in routes:
            m = rx.match(path)
            if method == request.method and m:
                event = {
                    "version": "2.0", "routeKey": key, "rawPath": path,
                    "headers": {k.lower(): v for k, v in request.headers.items()},
                    "queryStringParameters": dict(request.query_params) or None,
                    "pathParameters": dict(zip(names, m.groups())) or None,
                    "body": body.decode("utf-8", errors="replace"), "isBase64Encoded": False,
                    "requestContext": {"http": {"method": method, "path": path}},
                }
                res = await asyncio.to_thread(mod.handler, event, None)
                return Response(content=res.get("body") or "", status_code=res["statusCode"], headers=res.get("headers") or {})
        return Response(content='{"error":"NOT_FOUND"}', status_code=404, media_type="application/json")

    return app


class WsHub:
    def __init__(self):
        self.loop: asyncio.AbstractEventLoop | None = None
        self.by_account: dict[str, set] = {}

    def sink(self, account_id: str, msg: dict) -> None:
        if not self.loop:
            return
        data = json.dumps(msg, ensure_ascii=False, default=str)
        for conn in list(self.by_account.get(account_id, ())):
            asyncio.run_coroutine_threadsafe(self._send(conn, data), self.loop)

    async def _send(self, conn, data):
        try:
            await conn.send(data)
        except Exception:  # noqa: BLE001
            pass

    async def handler(self, conn):
        from urllib.parse import parse_qs, urlparse

        from handlers import ws as h_ws
        from tequio.http import ApiError

        ticket = (parse_qs(urlparse(conn.request.path).query).get("ticket") or [None])[0]
        conn_id = f"local-{id(conn)}"
        try:
            p = await asyncio.to_thread(h_ws.connect, conn_id, ticket)
        except ApiError:
            await conn.close(code=4401, reason="UNAUTHORIZED")
            return
        self.by_account.setdefault(p.account_id, set()).add(conn)
        try:
            async for _ in conn:
                await conn.send(json.dumps({"type": "pong", "ts": int(asyncio.get_running_loop().time())}))
        finally:
            self.by_account.get(p.account_id, set()).discard(conn)
            await asyncio.to_thread(h_ws.disconnect, conn_id)


async def periodic(name: str, every: float, fn):
    while True:
        await asyncio.sleep(every)
        try:
            out = await asyncio.to_thread(fn)
            if out and any(v for k, v in out.items() if k != "checked"):
                log.info("%s %s", name, out)
        except Exception:  # noqa: BLE001
            log.exception("%s failed", name)


async def main_async(args):
    import uvicorn
    import websockets

    from tequio import events, reconcile, relayer

    hub = WsHub()
    hub.loop = asyncio.get_running_loop()
    events.LOCAL_SINK = hub.sink
    app = make_app(build_routes(), hub)
    server = uvicorn.Server(uvicorn.Config(app, host=args.host, port=args.port, log_level="warning"))
    async with websockets.serve(hub.handler, args.host, args.ws_port):
        await asyncio.gather(server.serve(), periodic("reconcile", 15, reconcile.run_once),
                             periodic("relayer", 10, relayer.run_once))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--ws-port", type=int, default=8001)
    parser.add_argument("--pin", default=os.environ.get("DEMO_OWNER_PIN", "123456"), help="PIN local del dueño demo")
    parser.add_argument("--demo-max-cents", type=int, default=None,
                        help="Tope por venta (por defecto 1 en live, sin tope en mock)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

    mode = os.environ["PEY_MODE"]
    if mode == "live" and not os.environ.get("PEY_API_KEY"):
        sys.exit("PEY_MODE=live requiere PEY_API_KEY en el entorno")
    cap = args.demo_max_cents if args.demo_max_cents is not None else (1 if mode == "live" else None)

    from moto import mock_aws

    from tequio import db

    mock = mock_aws()
    mock.start()
    db.create_table()
    res = seed(args.pin, cap)
    print(json.dumps({
        "mode": mode,
        "rest": f"http://localhost:{args.port}",
        "websocket": f"ws://localhost:{args.ws_port}/?ticket=<POST /api/auth/ws-ticket>",
        "demoAccount": res["accountId"],
        "login": {"loginHandle": "rosa", "pin": "(el de --pin o DEMO_OWNER_PIN)"},
        "ownerSessionToken": res["sessionToken"],
        "demoMaxCents": cap,
        "realMoney": mode == "live",
    }, indent=2, ensure_ascii=False), flush=True)
    if mode == "live":
        print("ATENCION: PEY_MODE=live genera cobros CoDi reales. Usa $0.01 MXN.", flush=True)
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        pass
    finally:
        mock.stop()
        threading.Event().set()


if __name__ == "__main__":
    main()
