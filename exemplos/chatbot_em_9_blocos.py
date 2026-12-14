# Um RAG em 9 blocos: a versão enxuta do projeto, a do artigo "Crie seu primeiro chatbot com RAG".
#
# Cada "# %%" é um bloco. No VS Code ou no Cursor dá pra rodar um de cada vez, como num notebook.
# Ou roda tudo de uma vez, da raiz do repositório:
#   uv sync
#   uv run python -m scripts.baixar_pdfs
#   uv run python exemplos/chatbot_em_9_blocos.py
# Antes, troca o PROJETO do bloco 1 pelo id do seu projeto no Google Cloud.
# O bloco 5 chama o embedding uma vez por chunk (uns 260): leva perto de 1 minuto e meio.

# %% O LLM sozinho
# Precisa de: pip install langchain-google-genai google-genai pypdf langchain-text-splitters qdrant-client
# e do login do Google Cloud no terminal: gcloud auth application-default login
from langchain_google_genai import ChatGoogleGenerativeAI

PROJETO = "seu-projeto-no-google-cloud"

llm = ChatGoogleGenerativeAI(model="gemini-3.8-flash", vertexai=True, project=PROJETO, location="us")

pergunta = "Até quanto um gerente da Velvera pode aprovar num reparo de goodwill?"
print(llm.invoke(pergunta).text)

# %% Ler os PDFs
from pathlib import Path
from pypdf import PdfReader

paginas = []
for arquivo in sorted(Path("dados/pdfs").rglob("*.pdf")):
    for numero, pagina in enumerate(PdfReader(arquivo).pages, start=1):
        paginas.append({"arquivo": arquivo.name, "pagina": numero, "texto": pagina.extract_text()})

print(len(paginas), "páginas de", len({p["arquivo"] for p in paginas}), "PDFs")
print()
exemplo = next(p for p in paginas if p["arquivo"] == "goodwill_limits.pdf")
print(exemplo["texto"])

# %% Chunking
import json
from datetime import date
from langchain_text_splitters import RecursiveCharacterTextSplitter

fichas = json.load(open("dados/fichas.json"))  # o nível de acesso e a validade de cada PDF
cortador = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
hoje = date.today().isoformat()

chunks = []
for p in paginas:
    ficha = fichas[p["arquivo"]]
    if ficha.get("vale_ate", "9999") < hoje:  # documento vencido nem entra
        continue
    for texto in cortador.split_text(p["texto"]):
        chunks.append({"texto": texto, "arquivo": p["arquivo"], "pagina": p["pagina"], "nivel": ficha["nivel"]})

print(len(chunks), "chunks")
print()
print(next(c for c in chunks if c["arquivo"] == "goodwill_limits.pdf"))

# %% Embedding
from google import genai
from google.genai import types

cliente = genai.Client(
    enterprise=True, project=PROJETO, location="us",
    http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=5)),  # tenta de novo se falhar
)

def embedding(texto, tipo="documento"):
    # o gemini-embedding-2 quer saber se o texto é um pedaço de documento ou uma pergunta
    prefixo = "title: none | text: " if tipo == "documento" else "task: search result | query: "
    resposta = cliente.models.embed_content(
        model="gemini-embedding-2", contents=prefixo + texto,
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    return resposta.embeddings[0].values

vetor = embedding("Managers can approve up to INR 15,000.")
print(len(vetor), "números")
print([round(x, 3) for x in vetor[:6]], "...")

# %% Vector database
from qdrant_client import QdrantClient, models

banco = QdrantClient(":memory:")  # um Qdrant dentro do Python, sem instalar nada
banco.create_collection("velvera", vectors_config=models.VectorParams(size=768, distance=models.Distance.COSINE))

pontos = []
for i, chunk in enumerate(chunks):
    pontos.append(models.PointStruct(id=i, vector=embedding(chunk["texto"]), payload=chunk))
    if (i + 1) % 50 == 0 or i + 1 == len(chunks):
        print(i + 1, "de", len(chunks), "chunks viraram vetor")

banco.upsert("velvera", pontos)
print(banco.count("velvera").count, "chunks guardados no vector database")

# %% Retrieval
def retrieval(pergunta, k=3):
    return banco.query_points("velvera", query=embedding(pergunta, "pergunta"), limit=k).points

for chunk in retrieval(pergunta):
    print(round(chunk.score, 3), chunk.payload["arquivo"], "página", chunk.payload["pagina"])
    print("     ", chunk.payload["texto"][:80].replace("\n", " "), "...")

# %% Generation
def responder(pergunta, chunks_achados):
    trechos = "\n\n".join(
        f"[{c.payload['arquivo']}, página {c.payload['pagina']}]\n{c.payload['texto']}" for c in chunks_achados
    )
    prompt = f"""Você é o assistente da Velvera. Responda em português, em uma ou duas frases,
usando só os trechos abaixo. Diga de qual documento e página veio a resposta.
Se a resposta não estiver nos trechos, diga só: Não encontrei isso nos documentos.

{trechos}

Pergunta: {pergunta}"""
    return llm.invoke(prompt).text

print(responder(pergunta, retrieval(pergunta)))

# %% Quem pode ver o quê
NIVEIS = {
    "caio": ["publico", "nivel1", "nivel2"],              # atendente
    "dora": ["publico", "nivel1", "nivel2", "gerencia"],  # gerente
}

def retrieval(pergunta, usuario, k=3):
    so_o_que_pode_ver = models.Filter(must=[
        models.FieldCondition(key="nivel", match=models.MatchAny(any=NIVEIS[usuario]))
    ])
    return banco.query_points("velvera", query=embedding(pergunta, "pergunta"),
                              query_filter=so_o_que_pode_ver, limit=k).points

for usuario in NIVEIS:
    print(usuario, "→", [c.payload["arquivo"] for c in retrieval(pergunta, usuario)])

# %% Seu chatbot
def chatbot(pergunta, usuario):
    return responder(pergunta, retrieval(pergunta, usuario))

print("caio:", chatbot(pergunta, "caio"))
print()
print("dora:", chatbot(pergunta, "dora"))
