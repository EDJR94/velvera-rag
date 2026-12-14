# Velvera RAG

O assistente de suporte da Velvera, uma empresa fictícia de eletrônicos. O atendente pergunta em português,
e o assistente responde usando só os documentos da empresa. Ele respeita o que cada pessoa pode ver e mostra
de onde tirou a resposta. Quando não acha, diz que não encontrou.

É o projeto do curso gratuito de RAG. O código roda no seu computador, e o Gemini roda no Google Cloud sem
chave nenhuma: o código usa o seu login do gcloud. Depois, o resto sobe para a nuvem. O curso inteiro gasta
centavos de dólar, e conta nova do Google Cloud ganha US$ 300 de crédito.

![A tela respondendo, com a fonte aberta na página do PDF](docs/tela.png)

## O que tem aqui

- **46 PDFs**: 38 públicos (manuais, catálogos, políticas) e 8 internos (preços de peças, limites de aprovação,
  boletins técnicos). Cada documento tem um nível de acesso e uma validade.
- **4 jeitos de cortar** os documentos e **5 jeitos de buscar**, com um placar que mostra qual combinação acerta mais.
  Foi ele que tirou o reranking do padrão.
- **Dois bancos de vetores** com a mesma cara por fora: Qdrant (no seu computador) e Agent Retrieval (no Google Cloud).
  Trocar de um para o outro é mudar uma linha do `.env`.
- **Gemini**, pelo Google Cloud e sem chave, para os embeddings, para traduzir a pergunta e para escrever a resposta.
- **FastAPI** (a API), **Streamlit** (a tela), **Docker** e **Cloud Run**.

## Como funciona

```text
pergunta em português
  -> tradutor (Gemini): a pergunta em inglês, completa ("E a do tablet?" vira a pergunta inteira)
  -> busca: só entre os trechos que a pessoa pode ver e que valem hoje
       Qdrant: vetor denso (Gemini) + BM25 no mesmo índice, juntos com RRF
  -> Gemini responde usando só os 5 melhores trechos
  -> conferência: todo número da resposta precisa estar num trecho, senão não mostra
  -> resposta (o texto vai aparecendo) + fontes (arquivo, página e o PDF para conferir)
```

O mapa completo, script por script e na ordem em que as coisas acontecem, está em
[docs/como-funciona.md](docs/como-funciona.md). É o texto para explicar o projeto numa aula.

## Pastas

```text
app/
  config.py      tudo que muda entre o computador e a nuvem vem do .env
  armazem.py     onde ficam os arquivos: a pasta dados/ ou um bucket do Cloud Storage
  acesso.py      quem pode ver o quê, e em que data
  documentos/    leitor de PDF e fichas (nível de acesso e validade de cada documento)
  corte/         fixo, recursivo, por página e semântico
  modelos/       Gemini (chat e embeddings) e um embedding local para testar sem o Google
  indice/        bancos de vetores (Qdrant e Agent Retrieval) e o indexador
  busca/         vetorial, palavras, híbrida, reranking e o tradutor
  resposta/      o assistente: busca, pergunta ao Gemini e confere
  api/           a API (FastAPI)
  tela/          a tela (Streamlit)
avaliacao/       o gabarito (51 perguntas com a resposta certa) e os placares
scripts/         baixar os PDFs, indexar, comparar, avaliar, perguntar, cuidar da nuvem
testes/          testes que rodam sem internet e sem o Google
dados/           as fichas dos documentos e os PDFs
docs/            como a aplicação funciona, o plano das aulas e o Google Cloud
exemplos/        um RAG em 9 blocos, a versão enxuta para estudar
```

## Um RAG em 9 blocos

Se você está começando, comece por `exemplos/chatbot_em_9_blocos.py`. São 9 blocos curtos, com umas 90 linhas no total:
o LLM sozinho, ler os PDFs, chunking, embedding, vector database, retrieval, generation, quem pode ver o quê e o chatbot.
Cada bloco roda sozinho no VS Code, como num notebook. O resto do repositório é o mesmo caminho, feito para produção.

## Começando no seu computador

Você precisa do [uv](https://docs.astral.sh/uv/), do [Docker](https://www.docker.com/products/docker-desktop/),
do [gcloud](https://cloud.google.com/sdk/docs/install) e de um projeto no Google Cloud.

```bash
uv sync                                    # instala tudo
uv run python -m scripts.baixar_pdfs       # baixa os 38 PDFs públicos (os 8 internos já vêm no repositório)
uv run pytest                              # os testes, para ver se está tudo certo
cp .env.exemplo .env                       # e coloque o PROJETO (o id do seu projeto no Google Cloud)
```

O Gemini não usa chave. Ele roda no seu projeto do Google Cloud, e o código usa o seu login do gcloud. Uma vez só:

```bash
gcloud auth application-default login
gcloud auth application-default set-quota-project seu-projeto-id
gcloud services enable aiplatform.googleapis.com --project seu-projeto-id
uv run python -m scripts.nuvem conferir    # o login e o Gemini estão ok?
```

Criar o projeto, ligar o faturamento e o alerta de gasto: o passo 1 de
[docs/google-cloud.md](docs/google-cloud.md). Se o seu computador já tem outro gcloud (o do trabalho, por
exemplo), veja antes o passo 0.

Depois, suba o banco, guarde os trechos e pergunte:

```bash
docker compose up -d qdrant                # o banco de vetores, no Docker
uv run python -m scripts.indexar           # lê os PDFs, corta e guarda no banco
uv run python -m scripts.perguntar "Até quanto um gerente pode aprovar de reparo por cortesia?" --usuario dora
```

E para usar pela tela:

```bash
docker compose up --build                  # o banco, a API e a tela
```

Abra http://localhost:8501. A tela fala pela gerência: um acesso só, que vê todos os documentos.
A resposta vai aparecendo enquanto o modelo escreve. Em cada fonte dá para ver o PDF aberto na
página do trecho, baixar o arquivo e, no seu computador, o caminho dele em `dados/pdfs/`.

A API fica em http://localhost:8000/docs e o painel do Qdrant em
http://localhost:6333/dashboard. O container da API usa o seu login do gcloud: a pasta dele entra só para leitura.

Sem Docker, dá para rodar a API e a tela direto (com o Qdrant de pé):

```bash
uv run uvicorn app.api.main:app --reload
uv run streamlit run app/tela/tela.py
```

## Os usuários de teste

| Usuário | Vê |
|---|---|
| caio | documentos públicos, nível 1 (boletins técnicos, problemas conhecidos, manual de garantia) e nível 2 (preços de peças, prazos de escalonamento) |
| dora | tudo, incluindo os documentos da gerência (limites de aprovação, campanhas) |

A tela usa a dora. No terminal, `--usuario caio` mostra o que fica escondido de quem não é da gerência.
Num sistema de verdade, isso viria do login da empresa.

## O placar

```bash
uv run python -m scripts.ver_cortes        # como cada jeito de cortar divide os mesmos documentos
uv run python -m scripts.comparar          # cada corte com cada busca, nas perguntas do gabarito
uv run python -m scripts.avaliar_respostas # o assistente inteiro, com o Gemini
```

O `comparar` roda tudo no seu computador, com um Qdrant na memória, e escreve `resultados/comparacao.md`:

- **acerto@5**: algum dos 5 trechos veio de um documento certo?
- **MRR**: em que posição veio o primeiro trecho certo? (1 = sempre em primeiro)
- **evidência@5**: algum trecho tem a resposta inteira? É a que mais importa: o documento certo não adianta
  se o corte separou "Deluxe 46mm" de "8 days".
- **vazamentos**: trechos que a pessoa não podia ver. Tem que ser zero.

A combinação que ganhar vai para o `.env` (`CORTE` e `BUSCA`).

### O resultado

evidência@5 nas 214 perguntas do gabarito que têm resposta (as outras 16 são para recusar):

| corte | vetorial | palavras | híbrida | vetorial + reranking | híbrida + reranking |
|---|---:|---:|---:|---:|---:|
| fixo | 95,3% | 91,1% | **97,2%** | 95,8% | 96,3% |
| recursivo | 96,3% | 89,7% | **98,6%** | 96,7% | 96,7% |
| por página | 96,7% | 93,5% | **99,5%** | 97,7% | 96,7% |
| semântico | 95,3% | 90,7% | **97,7%** | 96,3% | 95,3% |

Vazamentos: zero nas 20 combinações. A híbrida ganhou nos quatro cortes, e o reranking piorou a híbrida
nos quatro, por isso o padrão é `BUSCA=hibrida`. No corte, o por página trouxe a evidência em 4 perguntas a
mais que o semântico, mas manda 41% mais texto para o modelo a cada pergunta. O padrão ficou `CORTE=semantico`.

### Um erro que o placar achou

"Quanto custa o Wireless Dock?" O assistente respondeu ₹7,999 / $96, com a fonte do lado. O preço certo é
₹8,999. O ₹7,999 é do Desktop Hub, o produto de cima: no catálogo de acessórios o preço vem no fim do bloco
de cada produto, e o corte semântico corta antes do preço. Dos 11 trechos desse PDF, 7 começam com o preço
do produto de cima. A conferência não pega, porque o número está mesmo no trecho. Só o gabarito pegou.

## Testar sem o Google

Com `EMBEDDING=local` no `.env`, os embeddings rodam no seu computador. A qualidade é menor, mas o `comparar` e o
`indexar` funcionam sem projeto e sem login. A resposta sempre precisa do Gemini.

## No Google Cloud

O passo a passo está em [docs/google-cloud.md](docs/google-cloud.md): o projeto e o login (que o Gemini já usa
desde o começo), os PDFs num bucket, os vetores no Agent Retrieval e a API no Cloud Run, onde a conta de serviço
faz o papel do seu login. Os comandos usam sempre `--project`, e o guia ensina a apagar tudo no fim.

## Os documentos

Os 38 PDFs públicos são do [RAG-Multi-Corpus](https://github.com/udayallu/RAG-Multi-Corpus) (licença MIT),
baixados numa versão fixa e conferidos um a um pelo `scripts/baixar_pdfs.py`. Os 8 internos foram criados para
o curso (`scripts/criar_internos.py`). A Velvera não existe.
