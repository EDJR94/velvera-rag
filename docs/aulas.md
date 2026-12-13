# Plano das aulas

Treze aulas curtas. Cada uma termina com algo rodando. Nas aulas 1 a 11, o código roda no seu computador e
só o Gemini roda no Google Cloud, sem chave. As 12 e 13 levam o resto do projeto para a nuvem.

O que cada script faz, e o caminho de um PDF até a resposta, está em
[como-funciona.md](como-funciona.md). O desenho das duas páginas, para abrir no draw.io, está em
[arquitetura.drawio](arquitetura.drawio). Este arquivo é a ordem das aulas. Aquele é o mapa do repositório.

## 1. O que vamos construir

- A tela pronta: a gerência pergunta, a resposta vai aparecendo e a fonte abre o PDF na página.
  A mesma pergunta no terminal, com o caio e com a dora, mostra o que cada acesso esconde.
- O pedido do cliente e os quatro avisos (nível de acesso, validade, modelo aprovado e "não encontrei"): cada
  um vira uma parte do projeto.
- A conta antes do código: com 10 atendentes, o chat dá prejuízo, e com 24 empata.
- O caminho de uma pergunta: tradução, busca, resposta, conferência.
- As peças: LangChain, Gemini, Qdrant, FastAPI, Streamlit, Docker e Google Cloud.
- Quanto custa: o curso inteiro gasta centavos de dólar de Gemini, e conta nova do Google Cloud ganha US$ 300 de
  crédito.

## 2. Preparando o ambiente

- `uv sync`, `scripts/baixar_pdfs.py` (os 38 PDFs, numa versão fixa e conferidos) e os 8 internos.
- `uv run pytest`: 52 testes sem internet e sem o Google. É assim que se sabe que o ambiente está certo.
- O Google Cloud: projeto novo, faturamento e alerta de orçamento (que avisa, mas não bloqueia).
- O Gemini sem chave: `gcloud auth application-default login`. O código diz só o projeto e a região, e a
  biblioteca do Google acha o login sozinha (o ADC). No Cloud Run, a mesma linha vai usar a conta de serviço.
- Por que é melhor do que uma chave: nada para vazar no `.env` ou no git, a permissão vem dos papéis do IAM e
  cortar o acesso é tirar o papel.
- Quem já tem outro gcloud (o do trabalho): a pasta do curso no `CLOUDSDK_CONFIG`.
- `uv run python -m scripts.nuvem conferir`: o login certo e o Gemini respondendo.

## 3. Lendo os PDFs

- `app/documentos/leitor.py`: uma página vira um `Document` com texto e ficha.
- O que o PDF estraga: a rúpia e o "2" do SpO2 viram um caractere estranho, palavra quebrada com hífen,
  número da página no meio do texto. E a resposta de uma pergunta (a q30) que se perde porque era um ícone.
- `dados/fichas.json`: o nível de acesso e a validade de cada documento. Documento sem ficha não entra.

## 4. Cortando os documentos

- Por que cortar: o modelo só lê os trechos que a busca achou.
- Os quatro cortes em `app/corte/`: fixo (corta palavra no meio), recursivo (respeita parágrafo e frase),
  por página e semântico (corta quando o assunto muda, usando embeddings).
- O título do documento no começo de cada trecho: sem ele, "Battery life: 8 days" não diz de qual produto é.
- `uv run python -m scripts.ver_cortes`: a mesma página nos quatro cortes, lado a lado.

## 5. Embeddings

- Um texto vira uma lista de 768 números. Textos com o mesmo sentido ficam perto.
- `app/modelos/embeddings.py`: o Gemini Embedding 2, os prefixos de documento e de pergunta, e por que
  escrevemos a nossa classe em vez de usar a do LangChain.
- No Google Cloud, o gemini-embedding-2 recebe um texto por chamada: o código abre oito chamadas ao mesmo tempo.
- O cache em disco: a segunda rodada não pede nada ao Gemini.
- O embedding local, para testar sem o Google.

## 6. O banco de vetores no seu computador

- O Qdrant no Docker: `docker compose up -d qdrant` e o painel em localhost:6333/dashboard.
- `app/indice/banco.py`: a coleção, o vetor de cada trecho e o filtro de acesso e validade **antes** de
  comparar os vetores. Um trecho proibido nunca chega perto do modelo.
- `uv run python -m scripts.indexar` e os trechos aparecendo no painel.

## 7. Buscando: vetores e palavras

- Por que traduzir a pergunta: os documentos estão em inglês (`app/busca/tradutor.py`).
- Busca vetorial: entende sentido, erra códigos e números exatos.
- Busca por palavras (BM25 no índice esparso do Qdrant): acha "VP-301", não entende sinônimo.
- O mesmo exemplo nas duas, com resultados diferentes.

## 8. Busca híbrida e reranking

- RRF: juntar duas listas usando só a posição (`app/busca/hibrida.py`).
- O reranqueador: um modelo pequeno que lê pergunta e trecho juntos. Mais preciso e mais lento, então só
  reordena os 20 melhores candidatos (`app/busca/reranking.py`).

## 9. Medindo: o placar

- O gabarito: 51 perguntas, com a resposta certa e a prova em inglês (`avaliacao/perguntas.json`).
- As medidas: acerto, MRR, evidência e vazamentos.
- `uv run python -m scripts.comparar`: 4 cortes vezes 5 buscas, e como ler a tabela.
- Os erros que ensinam: a pergunta diz "tela" e o documento diz "display assembly". Com os embeddings locais,
  ela falha em todas as combinações. Com o Gemini, a busca vetorial acha, e o reranqueador perde.
- O mesmo placar com os dois embeddings: com o Gemini, a busca híbrida sem reranking chega a 100% de evidência,
  e o reranqueador deixa de ajudar. Reranking não é melhora garantida: se mede.
- Escolher `CORTE` e `BUSCA` pelo número, não pelo gosto. Foi o que aconteceu aqui: o projeto começou com
  reranking, e o placar mostrou a híbrida sem ele na frente nos quatro cortes, também com 179 perguntas a mais
  (`resultados/ampliado/`). O `.env` passou para `BUSCA=hibrida`.

## 10. Respondendo sem inventar

- `app/resposta/assistente.py`: os trechos numerados, a saída estruturada (`RespostaDaIA`) e a regra de
  dizer que não encontrou.
- A conferência: todo número da resposta precisa estar num trecho. Se o modelo inventar um preço, a resposta
  não sai.
- `uv run python -m scripts.perguntar` e `uv run python -m scripts.avaliar_respostas`: o placar das respostas,
  incluindo as perguntas que **devem** ser recusadas.
- Um erro que ensina: na pergunta 22, o trecho com "IPX4" veio, mas o corte separou o nome do produto das
  características. Sem saber de qual fone era, o modelo disse que não encontrou. Melhor do que chutar.

## 11. A API, a tela e o Docker

- FastAPI (`app/api/main.py`): as rotas, a chave no cabeçalho, o assistente montado uma vez só.
  O fluxo entrega a resposta aos poucos, e `/documentos` devolve o PDF da fonte.
- Streamlit (`app/tela/tela.py`): a tela não sabe nada de RAG, só conversa com a API.
  Quem pergunta é a gerência. O texto vai aparecendo, e a fonte mostra o PDF na página.
- Docker: duas imagens (a API e a tela), por que a tela tem a dela e o `docker compose up --build`.
- O login do gcloud entrando no container da API só para leitura: o Gemini continua sem chave.

## 12. Google Cloud, parte 1: bucket e Agent Retrieval

- O projeto já existe desde a aula 2: agora é ligar o Cloud Storage e o Agent Retrieval.
- Os PDFs no bucket pelo console.
- O Agent Retrieval: por que ele e não o Vector Search antigo (cobra por uso, não por servidor ligado).
- Trocar três linhas do `.env`, criar a coleção, indexar e perguntar: o mesmo código, outro banco.

## 13. Google Cloud, parte 2: a API no Cloud Run

- Uma conta de serviço com o mínimo de permissão: chamar o Gemini, buscar no Agent Retrieval, ler o bucket e a
  chave da API.
- O Gemini continua sem chave: no Cloud Run, a conta de serviço faz o papel do seu login.
- O único segredo é a chave da nossa API, no Secret Manager.
- `gcloud run deploy --source .`: Cloud Build, Artifact Registry e Cloud Run.
- A tela no computador conversando com a API na nuvem.
- Desligar tudo (ou apagar o projeto) no fim.

O passo a passo dos comandos está em [google-cloud.md](google-cloud.md).
