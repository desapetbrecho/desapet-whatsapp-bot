"""Testes simulando o que a Meta envia para o webhook.

Nenhuma mensagem de verdade é enviada: o cliente do WhatsApp é trocado
por um "falso" que só guarda o que seria enviado.
"""

import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app import messages as msg
from app.config import Settings
from app.main import create_app

USER = "5561999990000"
TELEGRAM = "https://t.me/grupo-exemplo"


class FakeWhatsApp:
    def __init__(self):
        self.sent: list[tuple[str, dict]] = []

    def send(self, to, message):
        self.sent.append((to, message))
        return True


def make_settings(app_secret=""):
    return Settings(
        whatsapp_token="token-teste",
        phone_number_id="123",
        verify_token="palavra-secreta",
        app_secret=app_secret,
        graph_api_version="v21.0",
        telegram_group_url=TELEGRAM,
    )


@pytest.fixture
def setup():
    fake = FakeWhatsApp()
    client = TestClient(create_app(make_settings(), fake))
    return client, fake


_counter = 0


def _wrap(message: dict) -> dict:
    """Embala a mensagem no mesmo formato que a Meta usa no webhook."""
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "WABA_ID",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {"display_phone_number": "15550000000", "phone_number_id": "123"},
                            "contacts": [{"profile": {"name": "Cliente"}, "wa_id": USER}],
                            "messages": [message],
                        },
                    }
                ],
            }
        ],
    }


def _next_id():
    global _counter
    _counter += 1
    return f"wamid.teste{_counter}"


def text_event(body, msg_id=None):
    return _wrap({"from": USER, "id": msg_id or _next_id(), "type": "text", "text": {"body": body}})


def choice_event(choice_id, kind="button_reply"):
    return _wrap(
        {
            "from": USER,
            "id": _next_id(),
            "type": "interactive",
            "interactive": {"type": kind, kind: {"id": choice_id, "title": "x"}},
        }
    )


def send(client, payload):
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    return response


def last(fake):
    return fake.sent[-1][1]


def button_ids(message):
    return [b["reply"]["id"] for b in message["interactive"]["action"]["buttons"]]


def row_ids(message):
    return [r["id"] for r in message["interactive"]["action"]["sections"][0]["rows"]]


# ---------- validação do webhook ----------


def test_verificacao_do_webhook_aceita_token_certo(setup):
    client, _ = setup
    r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "palavra-secreta", "hub.challenge": "42"})
    assert r.status_code == 200 and r.text == "42"


def test_verificacao_do_webhook_recusa_token_errado(setup):
    client, _ = setup
    r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "errado", "hub.challenge": "42"})
    assert r.status_code == 403


def test_health(setup):
    client, _ = setup
    assert client.get("/health").json() == {"status": "ok"}


# ---------- conversa ----------


def test_oi_mostra_menu_principal(setup):
    client, fake = setup
    send(client, text_event("Oi"))
    assert fake.sent[-1][0] == USER
    assert button_ids(last(fake)) == ["produtos", "duvidas", "atendente"]


def test_fluxo_completo_de_compra(setup):
    client, fake = setup
    send(client, choice_event("produtos"))
    assert row_ids(last(fake)) == ["cat_comedouros", "cat_roupinhas", "cat_passeio"]

    send(client, choice_event("cat_comedouros", kind="list_reply"))
    assert row_ids(last(fake)) == ["prod_1", "prod_2"]

    send(client, choice_event("prod_1", kind="list_reply"))
    detail = last(fake)
    assert "Comedouro elevado duplo" in detail["interactive"]["body"]["text"]
    assert button_ids(detail) == ["comprar_prod_1", "produtos", "menu"]

    send(client, choice_event("comprar_prod_1"))
    assert TELEGRAM in last(fake)["text"]["body"]


def test_duvidas_frequentes(setup):
    client, fake = setup
    send(client, choice_event("duvidas"))
    assert "faq_pagamento" in row_ids(last(fake))
    send(client, choice_event("faq_pagamento", kind="list_reply"))
    assert "Pix" in last(fake)["interactive"]["body"]["text"]


def test_atendente_silencia_bot_ate_digitar_menu(setup):
    client, fake = setup
    send(client, choice_event("atendente"))
    sent_before = len(fake.sent)

    send(client, text_event("quero falar com uma pessoa"))
    assert len(fake.sent) == sent_before  # bot não responde

    send(client, text_event("menu"))
    assert button_ids(last(fake)) == ["produtos", "duvidas", "atendente"]


def test_texto_desconhecido_responde_e_mostra_menu(setup):
    client, fake = setup
    send(client, text_event("asdfgh"))
    assert "Não entendi" in fake.sent[-2][1]["text"]["body"]
    assert button_ids(last(fake)) == ["produtos", "duvidas", "atendente"]


def test_audio_ou_imagem_recebe_aviso(setup):
    client, fake = setup
    send(client, _wrap({"from": USER, "id": _next_id(), "type": "audio", "audio": {"id": "1"}}))
    assert "só entendo texto" in fake.sent[-2][1]["text"]["body"]


def test_opcao_inexistente_volta_ao_menu(setup):
    client, fake = setup
    send(client, choice_event("prod_999"))
    assert button_ids(last(fake)) == ["produtos", "duvidas", "atendente"]


def test_mensagem_repetida_pela_meta_nao_e_respondida_duas_vezes(setup):
    client, fake = setup
    payload = text_event("oi", msg_id="wamid.repetida")
    send(client, payload)
    send(client, payload)
    assert len(fake.sent) == 1


def test_atualizacao_de_status_nao_gera_resposta(setup):
    client, fake = setup
    payload = {
        "object": "whatsapp_business_account",
        "entry": [{"id": "1", "changes": [{"field": "messages", "value": {"statuses": [
            {"id": "wamid.x", "status": "failed", "recipient_id": USER,
             "errors": [{"code": 130497, "title": "Business account is restricted from messaging users in this country."}]}
        ]}}]}],
    }
    send(client, payload)
    assert fake.sent == []


# ---------- segurança ----------


def test_assinatura_invalida_e_recusada():
    fake = FakeWhatsApp()
    client = TestClient(create_app(make_settings(app_secret="segredo"), fake))
    r = client.post("/webhook", json=text_event("oi"), headers={"X-Hub-Signature-256": "sha256=errada"})
    assert r.status_code == 403 and fake.sent == []


def test_assinatura_valida_e_aceita():
    fake = FakeWhatsApp()
    client = TestClient(create_app(make_settings(app_secret="segredo"), fake))
    body = json.dumps(text_event("oi")).encode()
    sig = "sha256=" + hmac.new(b"segredo", body, hashlib.sha256).hexdigest()
    r = client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"})
    assert r.status_code == 200 and len(fake.sent) == 1


# ---------- limites da API ----------


def _check_limits(message):
    if message["type"] == "text":
        assert len(message["text"]["body"]) <= 4096
        return
    inter = message["interactive"]
    assert len(inter["body"]["text"]) <= msg.INTERACTIVE_BODY_MAX
    if inter["type"] == "button":
        assert len(inter["action"]["buttons"]) <= msg.MAX_BUTTONS
        for b in inter["action"]["buttons"]:
            assert len(b["reply"]["title"]) <= msg.BUTTON_TITLE_MAX
    else:
        assert len(inter["action"]["button"]) <= msg.LIST_BUTTON_MAX
        rows = [r for s in inter["action"]["sections"] for r in s["rows"]]
        assert len(rows) <= msg.MAX_ROWS
        for s in inter["action"]["sections"]:
            assert len(s["title"]) <= msg.SECTION_TITLE_MAX
        for r in rows:
            assert len(r["title"]) <= msg.ROW_TITLE_MAX
            assert len(r.get("description", "")) <= msg.ROW_DESCRIPTION_MAX


def test_todas_as_telas_respeitam_os_limites_da_api(setup):
    client, fake = setup
    choices = ["menu", "produtos", "duvidas", "faq_comprar", "faq_vender", "faq_frete", "faq_pagamento",
               "faq_prazos", "cat_comedouros", "cat_roupinhas", "cat_passeio"]
    choices += [f"prod_{i}" for i in range(1, 6)] + [f"comprar_prod_{i}" for i in range(1, 6)]
    send(client, text_event("oi"))
    for c in choices:
        send(client, choice_event(c))
    send(client, choice_event("atendente"))
    for _, m in fake.sent:
        _check_limits(m)


def test_cortar_texto_longo():
    m = msg.buttons("x", [("a", "Um título bem comprido demais pro botão")])
    assert len(m["interactive"]["action"]["buttons"][0]["reply"]["title"]) == msg.BUTTON_TITLE_MAX
