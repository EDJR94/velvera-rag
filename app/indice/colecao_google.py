"""
A coleção do Agent Retrieval (Google Cloud).

Uma coleção é como uma tabela: cada trecho vira um "data object" com os campos abaixo
e um vetor. O esquema diz quais campos existem; campo fora do esquema é recusado.
Os campos "id" e "page_content" são os que a integração do LangChain grava.
"""

ESQUEMA_DOS_DADOS = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "page_content": {"type": "string"},
        "arquivo": {"type": "string"},
        "titulo": {"type": "string"},
        "pagina": {"type": "number"},
        "trecho": {"type": "number"},
        "corte": {"type": "string"},
        "nivel": {"type": "string"},
        "vale_de": {"type": "number"},
        "vale_ate": {"type": "number"},
    },
}


def _cliente():
    from google.cloud import vectorsearch_v1beta

    return vectorsearch_v1beta, vectorsearch_v1beta.VectorSearchServiceClient()


def caminho(projeto: str, regiao: str, colecao: str = "") -> str:
    base = f"projects/{projeto}/locations/{regiao}"
    return f"{base}/collections/{colecao}" if colecao else base


def existe(projeto: str, regiao: str, colecao: str) -> bool:
    from google.api_core.exceptions import NotFound

    _, cliente = _cliente()
    try:
        cliente.get_collection(name=caminho(projeto, regiao, colecao))
        return True
    except NotFound:
        return False


def criar(projeto: str, regiao: str, colecao: str, dimensao: int) -> None:
    tipos, cliente = _cliente()
    if existe(projeto, regiao, colecao):
        return
    pedido = tipos.CreateCollectionRequest(
        parent=caminho(projeto, regiao),
        collection_id=colecao,
        collection=tipos.Collection(
            display_name=colecao,
            data_schema=ESQUEMA_DOS_DADOS,
            vector_schema={"embedding": tipos.VectorField(dense_vector=tipos.DenseVectorField(dimensions=dimensao))},
        ),
    )
    cliente.create_collection(request=pedido).result()  # espera ficar pronta


def apagar(projeto: str, regiao: str, colecao: str) -> None:
    tipos, cliente = _cliente()
    if not existe(projeto, regiao, colecao):
        return
    pedido = tipos.DeleteCollectionRequest(name=caminho(projeto, regiao, colecao), force=True)
    cliente.delete_collection(request=pedido).result()


def listar(projeto: str, regiao: str) -> list[str]:
    _, cliente = _cliente()
    return [c.name.split("/")[-1] for c in cliente.list_collections(parent=caminho(projeto, regiao))]
