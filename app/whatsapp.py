"""Comunicação com a WhatsApp Cloud API: ler o que chegou no webhook e enviar respostas."""

import hashlib
import hmac
import logging

import httpx

log = logging.getLogger("whatsapp")


def signature_is_valid(raw_body: bytes, header: str | None, app_secret: str) -> bool:
    """Confere o cabeçalho X-Hub-Signature-256 enviado pela Meta.

    Se APP_SECRET não estiver configurado, a verificação é pulada (útil em testes locais).
    """
    if not app_secret:
        return True
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def extract_messages(payload: dict) -> list[dict]:
    """Transforma o JSON do webhook numa lista simples de mensagens recebidas.

    Cada item: {"id", "from", "kind": "text" | "choice" | "other", "value"}
    Atualizações de status (enviada, entregue, lida, falhou) são ignoradas aqui.
    """
    found = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for status in value.get("statuses", []):
                if status.get("status") == "failed":
                    for err in status.get("errors", []):
                        log.warning("Falha ao entregar mensagem: %s %s", err.get("code"), err.get("title"))
            for m in value.get("messages", []):
                item = {"id": m.get("id"), "from": m.get("from"), "kind": "other", "value": ""}
                if m.get("type") == "text":
                    item.update(kind="text", value=m["text"].get("body", ""))
                elif m.get("type") == "interactive":
                    interactive = m["interactive"]
                    reply = interactive.get("button_reply") or interactive.get("list_reply") or {}
                    item.update(kind="choice", value=reply.get("id", ""))
                elif m.get("type") == "button":  # clique em botão de modelo (template)
                    item.update(kind="choice", value=m["button"].get("payload", ""))
                found.append(item)
    return found


class WhatsAppClient:
    def __init__(self, token: str, phone_number_id: str, api_version: str, http: httpx.Client | None = None):
        self.url = f"https://graph.facebook.com/{api_version}/{phone_number_id}/messages"
        self.headers = {"Authorization": f"Bearer {token}"}
        self.http = http or httpx.Client(timeout=15)

    def send(self, to: str, message: dict) -> bool:
        payload = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to, **message}
        try:
            response = self.http.post(self.url, json=payload, headers=self.headers)
        except httpx.HTTPError as exc:
            log.error("Erro de conexão com a API do WhatsApp: %s", exc)
            return False
        if response.status_code >= 400:
            log.error("A API do WhatsApp recusou a mensagem (%s): %s", response.status_code, response.text)
            return False
        return True
