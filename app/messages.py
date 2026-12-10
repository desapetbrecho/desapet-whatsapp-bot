"""Montagem das mensagens no formato da WhatsApp Cloud API.

Cada função devolve só o conteúdo da mensagem. O número do destinatário
e o campo "messaging_product" são adicionados na hora do envio.

Limites da API que o código respeita:
- botões de resposta: no máximo 3, título com até 20 caracteres
- lista: título do botão com até 20 caracteres, até 10 linhas no total,
  título da linha com até 24 e descrição com até 72 caracteres
- texto do corpo: até 1024 caracteres (interativas) e 4096 (texto simples)
"""

BUTTON_TITLE_MAX = 20
LIST_BUTTON_MAX = 20
ROW_TITLE_MAX = 24
ROW_DESCRIPTION_MAX = 72
SECTION_TITLE_MAX = 24
INTERACTIVE_BODY_MAX = 1024
MAX_BUTTONS = 3
MAX_ROWS = 10


def _cut(text: str, limit: int) -> str:
    """Corta o texto no limite da API, com reticências."""
    return text if len(text) <= limit else text[: limit - 1] + "…"


def text(body: str) -> dict:
    return {"type": "text", "text": {"body": body[:4096], "preview_url": True}}


def buttons(body: str, options: list[tuple[str, str]]) -> dict:
    """Mensagem com até 3 botões. options = [(id, título), ...]"""
    if len(options) > MAX_BUTTONS:
        raise ValueError("A API aceita no máximo 3 botões")
    return {
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": _cut(body, INTERACTIVE_BODY_MAX)},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": oid, "title": _cut(title, BUTTON_TITLE_MAX)}}
                    for oid, title in options
                ]
            },
        },
    }


def list_message(body: str, button_label: str, section_title: str, rows: list[dict]) -> dict:
    """Mensagem de lista. rows = [{"id", "title", "description" (opcional)}, ...]"""
    if len(rows) > MAX_ROWS:
        raise ValueError("A API aceita no máximo 10 linhas na lista")
    formatted = []
    for row in rows:
        item = {"id": row["id"], "title": _cut(row["title"], ROW_TITLE_MAX)}
        if row.get("description"):
            item["description"] = _cut(row["description"], ROW_DESCRIPTION_MAX)
        formatted.append(item)
    return {
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": _cut(body, INTERACTIVE_BODY_MAX)},
            "action": {
                "button": _cut(button_label, LIST_BUTTON_MAX),
                "sections": [{"title": _cut(section_title, SECTION_TITLE_MAX), "rows": formatted}],
            },
        },
    }
