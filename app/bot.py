"""Lógica da conversa.

O bot recebe o que o cliente mandou (texto ou clique em botão/lista)
e devolve a lista de mensagens que deve responder. Ele não envia nada
sozinho: quem envia é o app/main.py. Isso deixa a lógica fácil de testar.
"""

from dataclasses import dataclass, field

from app import messages as msg
from app.catalog import find_category, find_product

GREETINGS = {"oi", "ola", "olá", "bom dia", "boa tarde", "boa noite", "menu", "inicio", "início", "começar"}

FAQ = {
    "faq_comprar": (
        "Como comprar",
        "Para comprar, entre no grupo do Desapet no Telegram, escolha o produto e toque em Comprar. "
        "O pagamento é feito por Pix ou cartão, direto pelo bot. O valor fica retido até o produto "
        "chegar até você e você confirmar que está tudo certo.",
    ),
    "faq_vender": (
        "Como vender",
        "Para vender, fale com o bot do Desapet no Telegram e toque em Anunciar um Produto. "
        "Você envia as fotos, o preço e as medidas, e o anúncio é publicado automaticamente no grupo.",
    ),
    "faq_frete": (
        "Frete",
        "O frete é calculado na hora da compra, de acordo com o seu CEP e as medidas do produto. "
        "A etiqueta de envio é gerada automaticamente para o vendedor.",
    ),
    "faq_pagamento": (
        "Pagamento",
        "Aceitamos Pix e cartão de crédito. O pagamento fica protegido: o vendedor só recebe "
        "depois que o comprador confirma que recebeu o produto.",
    ),
    "faq_prazos": (
        "Prazos",
        "O vendedor tem até 7 dias para postar o produto. Depois da entrega, o comprador tem 48 horas "
        "para confirmar ou relatar algum problema. Se não houver manifestação, a entrega é confirmada.",
    ),
}


@dataclass
class ConversationState:
    """Guarda quem pediu atendimento humano. Fica em memória (reinicia junto com o servidor)."""

    human_mode: set[str] = field(default_factory=set)


class DesapetBot:
    def __init__(self, catalog: list[dict], telegram_url: str, state: ConversationState | None = None):
        self.catalog = catalog
        self.telegram_url = telegram_url
        self.state = state or ConversationState()

    # ---------- entrada ----------

    def handle(self, user_id: str, incoming: dict) -> list[dict]:
        """incoming = {"kind": "text", "value": "..."} ou {"kind": "choice", "value": "<id>"}"""
        kind, value = incoming.get("kind"), (incoming.get("value") or "").strip()

        # Em atendimento humano, o bot fica quieto até a pessoa digitar "menu".
        if user_id in self.state.human_mode:
            if kind == "text" and value.lower() == "menu":
                self.state.human_mode.discard(user_id)
                return [self.main_menu("Você voltou para o atendimento automático. 🐾")]
            return []

        if kind == "choice":
            return self.handle_choice(user_id, value)
        if kind == "text":
            if value.lower() in GREETINGS:
                return [self.main_menu()]
            return [
                msg.text("Não entendi sua mensagem. 😅 Use os botões abaixo, que eu te ajudo rapidinho."),
                self.main_menu(),
            ]
        # Áudio, imagem, figurinha etc.
        return [msg.text("Por enquanto eu só entendo texto e os botões. 🙂"), self.main_menu()]

    def handle_choice(self, user_id: str, choice_id: str) -> list[dict]:
        if choice_id == "menu":
            return [self.main_menu()]
        if choice_id == "produtos":
            return [self.categories_list()]
        if choice_id == "duvidas":
            return [self.faq_list()]
        if choice_id == "atendente":
            self.state.human_mode.add(user_id)
            return [
                msg.text(
                    "Certo! Vou te passar para o nosso atendimento. Uma pessoa da equipe vai te responder "
                    "por aqui assim que possível. Para voltar ao atendimento automático, digite *menu*."
                )
            ]
        if choice_id in FAQ:
            title, answer = FAQ[choice_id]
            return [msg.buttons(f"*{title}*\n\n{answer}", [("duvidas", "Outras dúvidas"), ("menu", "Menu")])]
        if choice_id.startswith("cat_"):
            category = find_category(self.catalog, choice_id)
            if category:
                return [self.products_list(category)]
        if choice_id.startswith("comprar_"):
            product = find_product(self.catalog, choice_id.removeprefix("comprar_"))
            if product:
                return [self.buy_message(product)]
        if choice_id.startswith("prod_"):
            product = find_product(self.catalog, choice_id)
            if product:
                return [self.product_detail(product)]
        # Botão antigo ou que não existe mais
        return [self.main_menu("Essa opção não está mais disponível. Escolha uma das opções abaixo:")]

    # ---------- telas ----------

    def main_menu(self, intro: str | None = None) -> dict:
        body = intro or (
            "Oi! 🐶🐱 Eu sou o assistente do *Desapet*, o lugar para comprar e vender itens pet.\n\n"
            "Como posso te ajudar?"
        )
        return msg.buttons(
            body,
            [("produtos", "Ver produtos"), ("duvidas", "Dúvidas"), ("atendente", "Falar com atendente")],
        )

    def categories_list(self) -> dict:
        rows = [
            {"id": c["id"], "title": c["name"], "description": f"{len(c['products'])} produto(s)"}
            for c in self.catalog
        ][: msg.MAX_ROWS]
        return msg.list_message("Escolha uma categoria:", "Ver categorias", "Categorias", rows)

    def products_list(self, category: dict) -> dict:
        rows = [
            {"id": p["id"], "title": p["name"], "description": f"{p['price']} · {p['condition']}"}
            for p in category["products"]
        ][: msg.MAX_ROWS]
        return msg.list_message(f"Produtos em *{category['name']}*:", "Ver produtos", category["name"], rows)

    def product_detail(self, product: dict) -> dict:
        body = (
            f"*{product['name']}*\n"
            f"💰 {product['price']}\n"
            f"📦 Estado: {product['condition']}\n\n"
            f"{product['description']}"
        )
        return msg.buttons(
            body,
            [(f"comprar_{product['id']}", "Quero comprar"), ("produtos", "Ver outros"), ("menu", "Menu")],
        )

    def buy_message(self, product: dict) -> dict:
        return msg.text(
            f"Ótima escolha! 🎉 A compra do *{product['name']}* é feita pelo nosso grupo no Telegram, "
            f"com pagamento protegido por Pix ou cartão:\n\n{self.telegram_url}\n\n"
            "Se precisar de ajuda, é só digitar *menu*."
        )

    def faq_list(self) -> dict:
        rows = [{"id": fid, "title": title} for fid, (title, _) in FAQ.items()]
        return msg.list_message("Sobre o que é a sua dúvida?", "Ver dúvidas", "Dúvidas frequentes", rows)
