"""
BANCO DE VETORES: guarda cada trecho e acha os mais parecidos com uma pergunta.

  - BancoQdrant: um índice só, no Docker ou na memória. Guarda dois vetores por trecho:
    o denso (Gemini, sentido) e o esparso (BM25, palavras). A busca híbrida pede os dois
    e o Qdrant junta as listas com RRF. É o caminho do projeto.
  - BancoGoogle: o Agent Retrieval, na nuvem. Vetor e texto, juntos com RRF. O VertexRanker só entra
    na hibrida_rerank.

O texto do trecho fica no próprio banco, junto do vetor. A busca não lê outro arquivo.
"""

from abc import ABC, abstractmethod

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.acesso import Acesso


class BancoDeVetores(ABC):
    @abstractmethod
    def guardar(self, trechos: list[Document]) -> None: ...

    @abstractmethod
    def buscar(self, consulta: str, k: int, acesso: Acesso, modo: str = "vetorial") -> list[Document]:
        """Os k trechos da consulta, só entre os que o acesso permite.

        modo: "vetorial" (sentido), "palavras" (BM25) ou "hibrida" (os dois, fundidos com RRF).
        O BancoGoogle aceita também "hibrida_rerank": a híbrida reordenada pelo VertexRanker.
        """

    @abstractmethod
    def apagar_tudo(self) -> None: ...


class BancoQdrant(BancoDeVetores):
    """
    Qdrant. Com url, conversa com o Qdrant do Docker (http://localhost:6333).
    Sem url, roda dentro do Python, na memória: bom para testes e para o placar.

    Cada trecho entra com dois vetores. "denso" é o embedding do Gemini (cosseno).
    "bm25" é o texto passado pelo modelo esparso do Qdrant, com IDF calculado no índice.
    A híbrida pede os dois e o banco funde com RRF: cada lista contribui 1 / (posição),
    e quem aparece bem nas duas sobe. A nota do BM25 e a do cosseno não se misturam.
    """

    DENSO = "denso"
    BM25 = "bm25"
    MODELO_BM25 = "Qdrant/bm25"

    def __init__(self, embeddings: Embeddings, colecao: str, url: str | None = None):
        from qdrant_client import QdrantClient

        self.embeddings = embeddings
        self.colecao = colecao
        self._no_servidor = bool(url)
        self.cliente = QdrantClient(url=url) if url else QdrantClient(location=":memory:")

    def apagar_tudo(self) -> None:
        if self.cliente.collection_exists(self.colecao):
            self.cliente.delete_collection(self.colecao)

    def _garantir_colecao(self) -> None:
        from qdrant_client import models

        if self.cliente.collection_exists(self.colecao):
            return
        self.cliente.create_collection(
            self.colecao,
            vectors_config={
                self.DENSO: models.VectorParams(size=self.embeddings.dimensao, distance=models.Distance.COSINE),
            },
            sparse_vectors_config={
                self.BM25: models.SparseVectorParams(modifier=models.Modifier.IDF),
            },
        )
        if self._no_servidor:
            self.cliente.create_payload_index(self.colecao, "nivel", models.PayloadSchemaType.KEYWORD)
            self.cliente.create_payload_index(self.colecao, "vale_de", models.PayloadSchemaType.INTEGER)
            self.cliente.create_payload_index(self.colecao, "vale_ate", models.PayloadSchemaType.INTEGER)

    def guardar(self, trechos: list[Document]) -> None:
        from qdrant_client import models

        if not trechos:
            return
        self._garantir_colecao()
        vetores = self.embeddings.embed_documents([trecho.page_content for trecho in trechos])
        pontos = [
            models.PointStruct(
                id=trecho.id,
                vector={
                    self.DENSO: vetor,
                    self.BM25: models.Document(text=trecho.page_content, model=self.MODELO_BM25),
                },
                payload={"texto": trecho.page_content, **trecho.metadata},
            )
            for trecho, vetor in zip(trechos, vetores)
        ]
        for inicio in range(0, len(pontos), 64):
            self.cliente.upsert(self.colecao, points=pontos[inicio : inicio + 64])

    def buscar(self, consulta: str, k: int, acesso: Acesso, modo: str = "vetorial") -> list[Document]:
        from qdrant_client import models

        if k <= 0 or not self.cliente.collection_exists(self.colecao):
            return []
        filtro = models.Filter(
            must=[
                models.FieldCondition(key="nivel", match=models.MatchAny(any=list(acesso.niveis))),
                models.FieldCondition(key="vale_de", range=models.Range(lte=acesso.data)),
                models.FieldCondition(key="vale_ate", range=models.Range(gte=acesso.data)),
            ]
        )
        if modo == "hibrida":
            # Cada lista traz mais do que k. O RRF reordena e a resposta fica com k.
            candidatos = max(k, 20)
            resposta = self.cliente.query_points(
                self.colecao,
                prefetch=[
                    models.Prefetch(
                        query=self.embeddings.embed_query(consulta), using=self.DENSO, filter=filtro, limit=candidatos
                    ),
                    models.Prefetch(
                        query=models.Document(text=consulta, model=self.MODELO_BM25),
                        using=self.BM25,
                        filter=filtro,
                        limit=candidatos,
                    ),
                ],
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                limit=k,
            )
        elif modo == "palavras":
            resposta = self.cliente.query_points(
                self.colecao,
                query=models.Document(text=consulta, model=self.MODELO_BM25),
                using=self.BM25,
                query_filter=filtro,
                limit=k,
            )
        else:
            resposta = self.cliente.query_points(
                self.colecao,
                query=self.embeddings.embed_query(consulta),
                using=self.DENSO,
                query_filter=filtro,
                limit=k,
            )
        return self._ler(resposta.points)

    @staticmethod
    def _ler(pontos) -> list[Document]:
        trechos = []
        for ponto in pontos:
            ficha = dict(ponto.payload or {})
            texto = ficha.pop("texto", "")
            trechos.append(Document(id=str(ponto.id), page_content=texto, metadata=ficha))
        return trechos


class BancoGoogle(BancoDeVetores):
    """
    Agent Retrieval, o banco de vetores do Google Cloud (antes chamado Vector Search 2.0).
    A busca híbrida pede o vetor denso e a busca por texto, e o banco junta com RRF.
    Na hibrida_rerank, o VertexRanker do Google reordena no fim.
    Não tem servidor ligado: cobra pelo que guarda e pelas buscas.
    A coleção precisa existir antes: uv run python -m scripts.nuvem criar-colecao
    """

    def __init__(self, embeddings: Embeddings, projeto: str, regiao: str, colecao: str):
        if not projeto:
            raise ValueError("BANCO=google, mas falta o PROJETO no .env.")
        self.embeddings = embeddings
        self.projeto = projeto
        self.regiao = regiao
        self.colecao = colecao
        self._loja_aberta = None
        self._cliente_de_busca = None

    def _loja(self):
        if self._loja_aberta is None:
            from langchain_google_vertexai import VectorSearchVectorStore

            self._loja_aberta = VectorSearchVectorStore.from_components(
                project_id=self.projeto,
                region=self.regiao,
                collection_id=self.colecao,
                embedding=self.embeddings,
                api_version="v2",
                vector_field_name="embedding",
            )
        return self._loja_aberta

    def _busca(self):
        if self._cliente_de_busca is None:
            from google.cloud import vectorsearch_v1beta

            self._cliente_de_busca = vectorsearch_v1beta.DataObjectSearchServiceClient()
        return self._cliente_de_busca

    def apagar_tudo(self) -> None:
        from app.indice import colecao_google

        colecao_google.apagar(self.projeto, self.regiao, self.colecao)
        colecao_google.criar(self.projeto, self.regiao, self.colecao, self.embeddings.dimensao)
        self._loja_aberta = None

    def guardar(self, trechos: list[Document]) -> None:
        for inicio in range(0, len(trechos), 100):
            lote = trechos[inicio : inicio + 100]
            self._loja().add_documents(lote, ids=[trecho.id for trecho in lote])

    def buscar(self, consulta: str, k: int, acesso: Acesso, modo: str = "vetorial") -> list[Document]:
        if modo == "vetorial":
            return self._buscar_denso(consulta, k, acesso)
        return self._buscar_hibrido(
            consulta, k, acesso, com_vetor=modo != "palavras", reordenar=modo == "hibrida_rerank"
        )

    def _filtro(self, acesso: Acesso):
        from google.protobuf.struct_pb2 import Struct

        filtro = Struct()
        filtro.update(
            {
                "$and": [
                    {"nivel": {"$in": list(acesso.niveis)}},
                    {"vale_de": {"$lte": acesso.data}},
                    {"vale_ate": {"$gte": acesso.data}},
                ]
            }
        )
        return filtro

    def _buscar_denso(self, consulta: str, k: int, acesso: Acesso) -> list[Document]:
        trechos = self._loja().similarity_search(consulta, k=k, filter=self._filtro_dict(acesso))
        for trecho in trechos:
            id_guardado = trecho.metadata.pop("id", None)  # o LangChain grava o id também na ficha
            trecho.id = trecho.id or id_guardado
            self._inteiros(trecho.metadata)
        return trechos

    @staticmethod
    def _filtro_dict(acesso: Acesso) -> dict:
        return {
            "$and": [
                {"nivel": {"$in": list(acesso.niveis)}},
                {"vale_de": {"$lte": acesso.data}},
                {"vale_ate": {"$gte": acesso.data}},
            ]
        }

    def _buscar_hibrido(
        self, consulta: str, k: int, acesso: Acesso, com_vetor: bool, reordenar: bool = False
    ) -> list[Document]:
        """Texto (as palavras) e, na híbrida, o vetor. O RRF junta. Com reordenar, o VertexRanker reordena."""
        from google.cloud import vectorsearch_v1beta

        if k <= 0:
            return []
        filtro = self._filtro(acesso)
        # 10 já cobre os trechos que a resposta usa. 20 deixava o ranker lendo texto demais.
        candidatos = max(k, 10)
        saida = vectorsearch_v1beta.OutputFields(data_fields=["*"])
        buscas = []
        if com_vetor:
            vetor = self.embeddings.embed_query(consulta)
            buscas.append(
                vectorsearch_v1beta.Search(
                    vector_search=vectorsearch_v1beta.VectorSearch(
                        vector=vectorsearch_v1beta.DenseVector(values=vetor),
                        search_field="embedding",
                        top_k=candidatos,
                        filter=filtro,
                        output_fields=saida,
                    )
                )
            )
        buscas.append(
            vectorsearch_v1beta.Search(
                text_search=vectorsearch_v1beta.TextSearch(
                    search_text=consulta,
                    data_field_names=["page_content"],
                    top_k=candidatos,
                    filter=filtro,
                    output_fields=saida,
                )
            )
        )
        pesos = [1.0] * len(buscas)
        ranker = vectorsearch_v1beta.Ranker(rrf=vectorsearch_v1beta.ReciprocalRankFusion(weights=pesos))
        if reordenar:
            # Só na hibrida_rerank: o VertexRanker lê a pergunta e cada candidato juntos e reordena.
            ranker.vertex_ranker = vectorsearch_v1beta.VertexRanker(
                model="semantic-ranker-fast@latest",
                top_n=candidatos,
                text_record_spec=vectorsearch_v1beta.VertexRanker.TextRecordSpec(
                    query=consulta,
                    title_template="{titulo}",
                    content_template="{page_content}",
                ),
            )
        resposta = self._busca().batch_search_data_objects(
            vectorsearch_v1beta.BatchSearchDataObjectsRequest(
                parent=f"projects/{self.projeto}/locations/{self.regiao}/collections/{self.colecao}",
                searches=buscas,
                combine=vectorsearch_v1beta.BatchSearchDataObjectsRequest.CombineResultsOptions(
                    top_k=k, ranker=ranker
                ),
            )
        )
        if not resposta.results:
            return []
        return [self._documento(item.data_object) for item in resposta.results[0].results]

    @staticmethod
    def _documento(objeto) -> Document:
        dados = dict(objeto.data) if objeto.data else {}
        texto = str(dados.pop("page_content", ""))
        id_do_trecho = str(dados.pop("id", None) or objeto.data_object_id or objeto.name.rsplit("/", 1)[-1])
        BancoGoogle._inteiros(dados)
        return Document(id=id_do_trecho, page_content=texto, metadata=dados)

    @staticmethod
    def _inteiros(ficha: dict) -> None:
        for campo in ("pagina", "trecho", "vale_de", "vale_ate"):
            if campo in ficha and ficha[campo] is not None:
                ficha[campo] = int(ficha[campo])


def criar_banco(config, embeddings: Embeddings, colecao: str | None = None) -> BancoDeVetores:
    nome = colecao or f"{config.colecao}-{config.corte}"
    if config.banco == "google":
        return BancoGoogle(embeddings, config.projeto, config.regiao, nome)
    return BancoQdrant(embeddings, nome, url=config.qdrant_url)
