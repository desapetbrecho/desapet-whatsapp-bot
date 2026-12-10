"""Configuração do bot, lida das variáveis de ambiente (arquivo .env)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    # Token de acesso da Meta (nunca coloque no código, só no .env)
    whatsapp_token: str
    # ID do número de telefone (Phone number ID) que envia as mensagens
    phone_number_id: str
    # Palavra que você inventa e cadastra no painel da Meta para validar o webhook
    verify_token: str
    # Chave secreta do app (opcional). Se preenchida, o bot confere a assinatura de cada chamada.
    app_secret: str
    # Versão da Graph API
    graph_api_version: str
    # Link do grupo do Telegram para onde o cliente é levado na hora de comprar
    telegram_group_url: str


def get_settings() -> Settings:
    return Settings(
        whatsapp_token=os.getenv("WHATSAPP_TOKEN", ""),
        phone_number_id=os.getenv("PHONE_NUMBER_ID", ""),
        verify_token=os.getenv("VERIFY_TOKEN", ""),
        app_secret=os.getenv("APP_SECRET", ""),
        graph_api_version=os.getenv("GRAPH_API_VERSION", "v21.0"),
        telegram_group_url=os.getenv("TELEGRAM_GROUP_URL", "https://t.me/"),
    )
