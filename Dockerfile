# A imagem da API. A tela tem a dela, bem menor: Dockerfile.tela
# No computador: docker compose up --build
# No Google Cloud: gcloud run deploy ... --source .   (veja docs/google-cloud.md)

FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /bin/uv
WORKDIR /projeto
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

# 1. As bibliotecas. Vêm antes do código: assim esta parte só é refeita quando o pyproject.toml muda.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-default-groups
ENV PATH="/projeto/.venv/bin:$PATH"

# 2. Os modelos locais vão dentro da imagem, para o servidor não baixar nada quando sobe.
ENV PASTA_MODELOS=/modelos
RUN python -c "from fastembed.rerank.cross_encoder import TextCrossEncoder as M; M('Xenova/ms-marco-MiniLM-L-6-v2', cache_dir='/modelos')" \
 && python -c "from qdrant_client import QdrantClient, models; c=QdrantClient(':memory:'); c.create_collection('t', vectors_config={'denso': models.VectorParams(size=4, distance=models.Distance.COSINE)}, sparse_vectors_config={'bm25': models.SparseVectorParams(modifier=models.Modifier.IDF)}); c.upsert('t', points=[models.PointStruct(id=1, vector={'denso':[1,0,0,0], 'bm25': models.Document(text='battery', model='Qdrant/bm25')}, payload={})])"

# 3. O código
COPY app ./app

# O Cloud Run diz a porta pela variável PORT
ENV PORT=8080
CMD ["sh", "-c", "uvicorn app.api.main:app --host 0.0.0.0 --port ${PORT}"]
