from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, Field

from app.cache import CacheEmDisco


class Consulta(BaseModel):
    consulta: str = Field(description="The question in English, complete, ready to be used as a search query")


INSTRUCAO = """Translate the user's question into English so it can be used as a search query over English documents.
Keep every detail: product names, model codes, numbers and units. Do not answer the question.
If the question depends on the previous one (for example "E a do tablet?"), use the previous question to make it complete."""


class Tradutor:
    """
    Os PDFs estão em inglês e as perguntas chegam em português.
    A busca por palavras e o reranqueador só funcionam bem na mesma língua do documento,
    então a primeira coisa é pedir ao Gemini a pergunta em inglês (e completa, se for "E a do tablet?").
    """

    def __init__(self, chat: BaseChatModel, cache: CacheEmDisco | None = None, nome_do_modelo: str = ""):
        self._chat = chat.with_structured_output(Consulta, method="json_schema")
        self._cache = cache
        self._nome = nome_do_modelo

    def traduzir(self, pergunta: str, anterior: str = "") -> str:
        chave = CacheEmDisco.chave("traducao", self._nome, anterior, pergunta)
        if self._cache:
            achado = self._cache.pegar([chave]).get(chave)
            if achado is not None:
                return achado.decode("utf-8")

        mensagem = f"Previous question: {anterior or '(none)'}\nQuestion: {pergunta}"
        consulta = self._chat.invoke([("system", INSTRUCAO), ("human", mensagem)]).consulta

        if self._cache:
            self._cache.guardar({chave: consulta.encode("utf-8")})
        return consulta
