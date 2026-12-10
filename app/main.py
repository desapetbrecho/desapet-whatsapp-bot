"""Servidor do webhook (FastAPI).

Rotas:
- GET  /webhook  -> a Meta chama uma vez para validar o webhook
- POST /webhook  -> a Meta chama a cada mensagem recebida
- GET  /health   -> para conferir se o servidor está no ar
"""

import json
import logging
from collections import deque

from fastapi import FastAPI, Query, Request, Response

from app.bot import DesapetBot
from app.catalog import load_catalog
from app.config import Settings, get_settings
from app.whatsapp import WhatsAppClient, extract_messages, signature_is_valid

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("desapet-whatsapp")


def create_app(settings: Settings | None = None, client: WhatsAppClient | None = None) -> FastAPI:
    settings = settings or get_settings()
    client = client or WhatsAppClient(settings.whatsapp_token, settings.phone_number_id, settings.graph_api_version)
    bot = DesapetBot(load_catalog(), settings.telegram_group_url)
    # A Meta pode reenviar a mesma mensagem. Guardamos os últimos IDs para não responder duas vezes.
    seen_ids: deque[str] = deque(maxlen=1000)

    app = FastAPI(title="Desapet WhatsApp Bot")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/webhook")
    def verify(
        mode: str = Query(None, alias="hub.mode"),
        token: str = Query(None, alias="hub.verify_token"),
        challenge: str = Query(None, alias="hub.challenge"),
    ):
        if mode == "subscribe" and settings.verify_token and token == settings.verify_token:
            log.info("Webhook validado pela Meta")
            return Response(content=challenge or "", media_type="text/plain")
        return Response(status_code=403)

    @app.post("/webhook")
    async def receive(request: Request):
        raw = await request.body()
        if not signature_is_valid(raw, request.headers.get("X-Hub-Signature-256"), settings.app_secret):
            log.warning("Assinatura inválida, chamada ignorada")
            return Response(status_code=403)
        try:
            payload = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            return Response(status_code=400)

        for incoming in extract_messages(payload):
            if incoming["id"] in seen_ids:
                continue
            seen_ids.append(incoming["id"])
            for reply in bot.handle(incoming["from"], incoming):
                client.send(incoming["from"], reply)

        # A Meta espera um 200 rápido; se não receber, ela tenta de novo.
        return {"status": "received"}

    return app


app = create_app()
