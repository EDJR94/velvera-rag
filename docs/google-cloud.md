# Levando o projeto para o Google Cloud

O Gemini roda no Google Cloud desde a aula 2, com o seu login do gcloud. Este guia começa por aí (o projeto e o
login) e depois leva o resto para a nuvem: os PDFs, os vetores e a API. O código é o mesmo do seu computador.
Mudam só algumas linhas do `.env`.

| Peça | No seu computador | No Google Cloud |
|---|---|---|
| PDFs e trechos | pasta `dados/` | bucket do **Cloud Storage** |
| Banco de vetores | Qdrant, no Docker | **Agent Retrieval** (o antigo Vector Search 2.0) |
| API | `uvicorn` ou Docker | **Cloud Run** |
| Gemini | no Google Cloud, com o seu login do gcloud | o mesmo, com a conta de serviço da API |
| Chave da API | arquivo `.env` | **Secret Manager** |

## Sem chave do Gemini: o login padrão (ADC)

O código não tem chave do Google. Ele diz só o projeto e a região, e a biblioteca do Google procura o login
sozinha, nesta ordem:

1. a variável `GOOGLE_APPLICATION_CREDENTIALS`, que aponta para um arquivo de chave (aqui não usamos);
2. o arquivo que o `gcloud auth application-default login` cria no seu computador;
3. a conta de serviço de quem está rodando o código. No Cloud Run, é a conta da API.

Esse jeito de achar o login se chama ADC (Application Default Credentials). No seu computador, quem chama o
Gemini é você. No Cloud Run, é a conta de serviço. A linha de código é a mesma nos dois.

Por que é melhor do que uma chave:

- não tem segredo no `.env`, no git ou na imagem do Docker para vazar;
- o que cada um pode fazer vem dos papéis do IAM: a conta da API pode chamar o Gemini e ler o bucket, e só;
- para cortar o acesso, você tira o papel ou roda `gcloud auth application-default revoke`. Não tem chave para
  trocar em lugar nenhum.

O código que usa isso está em `app/modelos/` (o Gemini) e em `app/config.py` (o projeto e a região).

## Quanto custa

Para este projeto, centavos de dólar. O Gemini cobra por uso, e o resto quase todo cabe no nível grátis:

| Serviço | Grátis por mês | O que este projeto usa |
|---|---|---|
| Gemini 3.8 Flash | não tem nível grátis | na região `us`, US$ 0,825 por milhão de tokens de entrada e US$ 4,125 por milhão de saída até 31/12/2026. Depois, US$ 1,65 e US$ 8,25. Na `global`, 10% menos |
| Gemini Embedding 2 | não tem nível grátis | US$ 0,20 por milhão de tokens |
| Cloud Storage | 5 GB em us-central1, us-east1 ou us-west1 | uns 5 MB de PDFs |
| Agent Retrieval | não tem nível grátis, cobra por uso | guardar uns 260 trechos e buscar: menos de 1 centavo de dólar |
| Cloud Run | 180 mil vCPU-segundos, 360 mil GiB-segundos, 2 milhões de pedidos | só liga quando alguém pergunta |
| Cloud Build | 2.500 minutos de build | uns 5 minutos por deploy |
| Artifact Registry | 0,5 GB de imagens | a imagem da API (uns 300 MB compactada) |
| Secret Manager | 6 versões de segredo, 10 mil leituras | 1 segredo |

Uma estimativa do Gemini neste projeto:

- indexar com o corte semântico: os 217 trechos e as 1.847 frases que ele compara para decidir onde cortar,
  uns 76 mil tokens de embedding, perto de 1,5 centavo de dólar;
- o `comparar` com os embeddings do Gemini nos 4 cortes: uns 5 centavos de dólar;
- uma pergunta (traduzir e responder): menos de meio centavo de dólar;
- a avaliação das 51 respostas: uns 8 centavos de dólar (medido em dezembro de 2026, quando eram 53: 74 mil tokens de entrada
  e 3,6 mil de saída). O raciocínio do modelo conta como saída, por isso o código pede raciocínio curto
  (`thinking_level="low"`).

O cache em `.cache/` guarda os embeddings e as traduções: rodar de novo não paga de novo. E conta nova do
Google Cloud ganha US$ 300 de crédito para usar em 90 dias (o teste grátis).

Os preços do Agent Retrieval: US$ 0,06 a cada 100 mil leituras, US$ 0,18 a cada 100 mil escritas e
US$ 0,0004 por GB por hora guardado. Uma pergunta conta umas 23 leituras: os 20 candidatos e a varredura dos trechos
(1 leitura a cada 100). Mil perguntas custam menos de 2 centavos de dólar.

O Vector Search antigo (1.0) é diferente: cobra por hora o servidor ligado, uns US$ 68 por mês. Por isso
usamos o Agent Retrieval, que cobra só pelo uso.

Fontes: [Gemini](https://cloud.google.com/model-garden/pricing),
[Agent Retrieval](https://cloud.google.com/products/gemini-enterprise-agent-platform/pricing),
[Cloud Run](https://cloud.google.com/run/pricing), [Cloud Storage](https://cloud.google.com/storage/pricing),
[Cloud Build](https://cloud.google.com/build/pricing), [Artifact Registry](https://cloud.google.com/artifact-registry/pricing),
[Secret Manager](https://cloud.google.com/secret-manager/pricing),
[teste grátis](https://docs.cloud.google.com/free/docs/free-cloud-features).

## 0. Se você já usa o gcloud em outra conta

Se o gcloud do seu computador já aponta para outra conta (a do trabalho, por exemplo), use uma pasta de
configuração só para o curso. Assim nada do que você fizer aqui mexe na outra:

```bash
export CLOUDSDK_CONFIG=$HOME/.config/gcloud-curso
```

Rode esse `export` em todo terminal em que usar o `gcloud` no curso. E coloque a mesma pasta no `.env`:

```bash
CLOUDSDK_CONFIG=~/.config/gcloud-curso
```

Com ela no `.env`, o código e o Docker acham o login do curso mesmo num terminal sem o `export`. E o
`scripts.nuvem conferir` (no passo 1) para antes de chamar o Google se o login estiver ligado a outro projeto.

## 1. O projeto, o login e o Gemini (aula 2)

1. Crie um projeto novo em https://console.cloud.google.com/projectcreate e anote o **ID do projeto**.
2. Ligue o faturamento nele (Faturamento, no menu). O Gemini, o Cloud Run e o Agent Retrieval pedem um cartão,
   mesmo gastando centavos.
3. Crie um alerta de orçamento: Faturamento, Orçamentos e alertas, Criar orçamento. Coloque um valor baixo
   (R$ 10, por exemplo) e alertas em 50%, 90% e 100%. **O alerta avisa, mas não bloqueia o gasto.**

Instale o [gcloud](https://cloud.google.com/sdk/docs/install). No terminal, guarde o ID numa variável. Todos os
comandos daqui para frente usam `--project` com ela, então nada cai num projeto errado:

```bash
export PROJETO=seu-projeto-id
gcloud auth login
gcloud auth application-default login
gcloud auth application-default set-quota-project $PROJETO
gcloud services enable aiplatform.googleapis.com --project $PROJETO
```

- `gcloud auth login`: o login do próprio `gcloud`, para os comandos deste guia.
- `gcloud auth application-default login`: o login que o código Python usa (o passo 2 do ADC).
- `set-quota-project`: diz em qual projeto as chamadas contam.
- `services enable`: liga a API do Gemini (a Gemini Enterprise Agent Platform, o antigo Vertex AI).

Coloque o ID no `.env` (`PROJETO=seu-projeto-id`) e confira:

```bash
uv run python -m scripts.nuvem conferir
```

Tem que aparecer `Login: ok` e `Gemini: ok`. O `conferir` faz uma chamada de teste ao Gemini, que custa menos
de um milésimo de centavo de dólar.

O Gemini 3.8 Flash e o gemini-embedding-2 rodam na região `global` e nas multirregiões `us` e `eu`, e não em
us-central1. Por isso o `.env` tem duas regiões: `REGIAO_DO_GEMINI=us` e `REGIAO=us-central1`, a do
Agent Retrieval.

Por que `us` e não `global`: a `global` é 10% mais barata, mas nos nossos testes uma a cada três chamadas levou
mais de um minuto para responder. Na `us`, nenhuma passou de 6 segundos.

## 2. Os PDFs no bucket (aula 12)

Ligue as APIs do Cloud Storage e do Agent Retrieval:

```bash
gcloud services enable storage.googleapis.com vectorsearch.googleapis.com --project $PROJETO
```

1. No console, abra Cloud Storage, Buckets, Criar. Dê um nome único (por exemplo `velvera-pdfs-seunome`),
   região **us-central1** (é a do nível grátis), classe Standard, e deixe o acesso público bloqueado.
2. Dentro do bucket, crie a pasta `pdfs` e, dentro dela, suba as pastas `dados/pdfs/publicos` e
   `dados/pdfs/internos` (botão Enviar pasta).

Pelo terminal é um comando só:

```bash
gcloud storage cp -r dados/pdfs gs://velvera-pdfs-seunome/ --project $PROJETO
```

No fim, o bucket tem `pdfs/publicos/*.pdf` e `pdfs/internos/*.pdf`.

## 3. Os vetores no Agent Retrieval

No `.env` (o `PROJETO` já está lá desde o passo 1):

```bash
ARMAZEM=bucket
BUCKET=velvera-pdfs-seunome
BANCO=google
REGIAO=us-central1
```

Confira, crie a coleção e indexe:

```bash
uv run python -m scripts.nuvem conferir        # login, Gemini, bucket e coleção
uv run python -m scripts.nuvem criar-colecao   # uma vez
uv run python -m scripts.indexar               # lê os PDFs do bucket e guarda os trechos no Agent Retrieval
uv run python -m scripts.perguntar "Até quanto um gerente pode aprovar de reparo por cortesia?" --usuario dora
```

No Agent Retrieval a busca híbrida pede o vetor e o texto e junta com RRF. Com `BUSCA=hibrida_rerank`,
o VertexRanker do Google reordena no fim.

Para ver a coleção no console, procure por Agent Retrieval na busca do topo. O código que fala com ela está em
`app/indice/banco.py` (a classe `BancoGoogle`) e `app/indice/colecao_google.py`.

## 4. A API no Cloud Run (aula 13)

Ligue as APIs do Cloud Run, do build, das imagens e dos segredos:

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com --project $PROJETO
```

### A chave da API no Secret Manager

O Gemini não precisa de segredo: no Cloud Run, quem chama o Gemini é a conta de serviço da API. O único segredo
é a chave da nossa API, a que protege o endereço na internet. Ela não vai em variável de ambiente nem na imagem.
Vai para o Secret Manager, e o Cloud Run entrega para a API quando ela sobe.

Gere uma chave e coloque no seu `.env` como `CHAVE_DA_API`:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(24))"
```

Crie o segredo lendo do `.env` (assim a chave não aparece na tela nem fica no histórico):

```bash
grep '^CHAVE_DA_API=' .env | cut -d= -f2- | tr -d '\n' | gcloud secrets create chave-da-api --data-file=- --project $PROJETO
```

### Uma conta só para a API

A API roda com uma conta de serviço que só pode o que precisa: chamar o Gemini, buscar no Agent Retrieval, ler o
bucket e ler a chave da API.

```bash
gcloud iam service-accounts create velvera-api --project $PROJETO
export CONTA=velvera-api@$PROJETO.iam.gserviceaccount.com

gcloud projects add-iam-policy-binding $PROJETO --member serviceAccount:$CONTA --role roles/aiplatform.user
gcloud projects add-iam-policy-binding $PROJETO --member serviceAccount:$CONTA --role roles/vectorsearch.viewer
gcloud storage buckets add-iam-policy-binding gs://velvera-pdfs-seunome --member serviceAccount:$CONTA \
  --role roles/storage.objectViewer --project $PROJETO
gcloud secrets add-iam-policy-binding chave-da-api --member serviceAccount:$CONTA \
  --role roles/secretmanager.secretAccessor --project $PROJETO
```

### O deploy

```bash
gcloud run deploy velvera-api --source . --project $PROJETO --region us-central1 \
  --service-account $CONTA --allow-unauthenticated \
  --max-instances 1 --memory 1Gi \
  --set-env-vars BANCO=google,ARMAZEM=bucket,PROJETO=$PROJETO,REGIAO=us-central1,BUCKET=velvera-pdfs-seunome \
  --set-secrets CHAVE_DA_API=chave-da-api:latest
```

O que acontece: o `gcloud` manda o código (menos o que está no `.gcloudignore`), o Cloud Build monta a imagem
com o `Dockerfile`, guarda no Artifact Registry e o Cloud Run sobe a API. Na primeira vez ele pergunta se
pode criar o repositório de imagens: responda que sim.

- Nenhuma chave do Gemini no comando: dentro do Cloud Run, a biblioteca do Google acha a conta de serviço
  sozinha (o passo 3 do ADC).
- `--allow-unauthenticated`: o endereço fica aberto na internet. Quem protege é a `CHAVE_DA_API`: sem ela,
  a API responde 401 e ninguém gasta o seu Gemini.
- `--max-instances 1`: no máximo um servidor ligado, mesmo que chegue muita gente.
- Se você mudou `CORTE`, `BUSCA` ou os modelos no `.env`, coloque também no `--set-env-vars`: a API na nuvem não
  lê o seu `.env`.
- Sem pedidos, o Cloud Run desliga o servidor e não cobra. A primeira pergunta depois de um tempo parado
  demora alguns segundos a mais, enquanto ele liga.

No fim, ele mostra o endereço (algo como `https://velvera-api-xxxxx.us-central1.run.app`). Teste:

```bash
export API=https://velvera-api-xxxxx.us-central1.run.app
curl $API/saude
curl -H "X-Chave: $(grep '^CHAVE_DA_API=' .env | cut -d= -f2-)" $API/usuarios
```

E abra a tela no seu computador conversando com a API na nuvem:

```bash
API_URL=$API uv run streamlit run app/tela/tela.py
```

### Imagens antigas

Cada deploy guarda uma imagem nova no Artifact Registry, e só 0,5 GB é grátis. Para guardar só a mais
recente, crie uma regra de limpeza no repositório `cloud-run-source-deploy` (Artifact Registry, o repositório,
Editar, Políticas de limpeza: manter as 2 versões mais recentes).

## 5. Desligando tudo

Quando terminar o curso, o mais simples é apagar o projeto inteiro (ele fica 30 dias na lixeira e depois
some de vez):

```bash
gcloud projects delete $PROJETO
```

Ou apague peça por peça:

```bash
gcloud run services delete velvera-api --region us-central1 --project $PROJETO
uv run python -m scripts.nuvem apagar-colecao
gcloud storage rm -r gs://velvera-pdfs-seunome --project $PROJETO
gcloud artifacts repositories delete cloud-run-source-deploy --location us-central1 --project $PROJETO
gcloud secrets delete chave-da-api --project $PROJETO
```

No seu computador, apague o login que o código usava:

```bash
gcloud auth application-default revoke
```

Se você usou a pasta do passo 0, pode apagar a pasta `~/.config/gcloud-curso` inteira.

## Quando dá erro

| Erro | O que fazer |
|---|---|
| `Your default credentials were not found` | rode `gcloud auth application-default login`. Se usa a pasta do passo 0, com o mesmo `CLOUDSDK_CONFIG` do `.env` |
| `O login está ligado a OUTRO projeto` (no `conferir`) | confira o `CLOUDSDK_CONFIG` no `.env` e rode o `set-quota-project` do passo 1 |
| `PERMISSION_DENIED` ou `403` no seu computador | rode de novo `gcloud auth application-default login` e o `set-quota-project` |
| `API has not been used in project` | faltou ligar a API (`gcloud services enable`) ou ela ainda está ligando: espere 2 minutos |
| `404` ou `NOT_FOUND` no modelo do Gemini | confira `REGIAO_DO_GEMINI=us` no `.env`: esses modelos não rodam em us-central1 |
| O Gemini demora mais de um minuto para responder | se estiver com `REGIAO_DO_GEMINI=global`, troque para `us` |
| `429` ou `RESOURCE_EXHAUSTED` do Gemini | o Google pediu para esperar: o código espera e tenta de novo sozinho |
| `NotFound` na coleção | rode `uv run python -m scripts.nuvem criar-colecao` antes de indexar |
| O deploy falha com erro de permissão no build | dê à conta padrão do Compute Engine o papel `roles/run.builder` (Cloud Run Builder) |
| O Gemini dá `PERMISSION_DENIED` só no Cloud Run | faltou o papel `roles/aiplatform.user` na conta de serviço da API |
| A API no Cloud Run não sobe | veja os logs: Cloud Run, velvera-api, Registros. Quase sempre é permissão ou segredo |
