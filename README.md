# Desapet WhatsApp Bot

Customer service bot for **WhatsApp**, built in **Python** on the official **WhatsApp Cloud API (Meta)**.
It is a companion to Desapet, a pet products marketplace that runs inside Telegram.

> Bot de atendimento no WhatsApp feito em Python com a API oficial da Meta (Cloud API).
> Instruções em português mais abaixo.

## What it does

- Welcome menu with reply buttons (products, FAQ, talk to a human)
- Product catalog with categories and product details (interactive list messages)
- FAQ answers (how to buy, how to sell, shipping, payment, deadlines)
- "Buy" button that sends the customer to the Telegram marketplace
- Human handoff: the bot goes quiet until the customer types `menu`
- Webhook verification (`hub.challenge`) and request signature check (`X-Hub-Signature-256`)
- Ignores duplicate deliveries from Meta and logs failed message statuses (e.g. error 130497)
- Every screen respects the Cloud API limits (3 buttons, 20-char button titles, 10 list rows...)

## Stack

FastAPI · httpx · pytest · deployable on Railway (Procfile included)

## Project structure

```
app/
  main.py       # webhook routes (GET verify, POST messages, /health)
  bot.py        # conversation logic, returns the replies (no I/O, easy to test)
  messages.py   # builders for text, button and list messages
  whatsapp.py   # webhook parsing, signature check, Cloud API client
  catalog.py    # loads products from data/products.json
  config.py     # settings from environment variables
data/products.json   # SAMPLE products for the demo
tests/test_bot.py    # 16 tests simulating Meta's webhook payloads
```

## Tests

```bash
pip install -r requirements.txt
pytest
```

The tests send fake webhook payloads (same format Meta uses) and check every reply,
without calling the real API.

---

## Como rodar (português)

1. Instale as dependências: `pip install -r requirements.txt`
2. Copie `.env.example` para `.env` e preencha:
   - `WHATSAPP_TOKEN`: token de acesso da Meta
   - `PHONE_NUMBER_ID`: ID do número de telefone (Meta for Developers › WhatsApp › Configuração da API)
   - `VERIFY_TOKEN`: uma palavra que você inventa e coloca também no painel da Meta
   - `APP_SECRET`: chave secreta do app (opcional, recomendado)
   - `TELEGRAM_GROUP_URL`: link do grupo do Telegram
3. Rode: `uvicorn app.main:app --reload`
4. No painel da Meta, em **Webhook**, coloque a URL pública do servidor terminando em `/webhook`
   e o mesmo `VERIFY_TOKEN`. Depois assine o campo **messages**.

### Observações

- O número que envia as mensagens precisa ser **brasileiro** para conversar com números do Brasil.
  O número de teste da Meta (+1 555...) é bloqueado pela regra de mensagens entre países (erro 130497).
- O número usado na API não pode estar ativo no app do WhatsApp no celular.
- Os produtos em `data/products.json` são exemplos para demonstração.
- Quem pediu atendimento humano fica guardado em memória: se o servidor reiniciar, a pessoa volta para o bot.
