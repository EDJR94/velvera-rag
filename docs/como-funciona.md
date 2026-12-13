# Como a aplicação funciona

Este texto é o mapa do repositório. Serve para explicar a Velvera numa aula: o que cada pasta faz,
em que ordem as coisas acontecem, e qual script dispara cada passo.

O plano das aulas está em [aulas.md](aulas.md). O passo a passo do Google Cloud está em
[google-cloud.md](google-cloud.md). O desenho para abrir no draw.io está em
[arquitetura.drawio](arquitetura.drawio). Aqui é a lógica, do PDF até a frase na tela.

A Velvera é uma empresa fictícia de eletrônicos. A pessoa pergunta em português. O assistente só
responde com o que está nos documentos da empresa, só com o que aquela pessoa pode ver, e mostra
de qual arquivo e de qual página tirou. Se não achar, ou se não conseguir provar um número, diz
que não encontrou.

Há dois momentos bem diferentes. O primeiro prepara os documentos e roda de vez em quando.
O segundo responde uma pergunta e roda toda vez que alguém escreve no chat.

## O mapa do repositório

```text
dados/            os PDFs, a ficha de cada um, e os trechos já cortados
app/              a aplicação. Nada aqui é um comando: os scripts e a API chamam daqui
  config.py       lê o .env. É o único lugar que sabe se estamos no computador ou na nuvem
  armazem.py      lê e grava arquivos, seja na pasta dados/ ou num bucket
  acesso.py       quem pode ver o quê, e se o documento ainda vale hoje
  documentos/     PDF vira texto, página por página
  corte/          quatro jeitos de partir esse texto em trechos
  modelos/        Gemini: embeddings e chat. Também tem um embedding que roda no computador
  indice/         o Qdrant: vetor denso e BM25 no mesmo índice
  busca/          achar os trechos: vetor, palavras, as duas juntas, reranking, tradução
  resposta/       junta busca + Gemini + a conferência dos números
  montagem.py     liga essas peças do jeito que o .env pediu
  api/            HTTP. A tela fala com ela. A tela não importa o resto do projeto
  tela/           o chat no Streamlit
scripts/          os comandos que você roda no terminal
avaliacao/        o gabarito e os placares
testes/           conferem a lógica sem internet e sem o Google
docs/             este texto, o plano das aulas e o Google Cloud
```

`app/montagem.py` é a cola. A API, o `scripts/perguntar.py` e o `scripts/avaliar_respostas.py`
montam o assistente por ali. Trocar o banco ou o corte no `.env` muda os três ao mesmo tempo.

## Primeiro fluxo: preparar os documentos

Isso acontece uma vez, e de novo só quando um PDF muda. A pergunta ainda não existe.

```text
baixar os PDFs públicos
  -> ler cada página e grudar a ficha (quem pode ver, até quando vale)
  -> cortar em trechos
  -> transformar cada trecho numa lista de números (o embedding)
  -> guardar no Qdrant: o vetor denso e o BM25 no mesmo índice
```

### 1. Os PDFs

`scripts/baixar_pdfs.py` baixa os 38 PDFs públicos do
[RAG-Multi-Corpus](https://github.com/udayallu/RAG-Multi-Corpus), numa versão fixa do Git,
e confere o conteúdo de cada arquivo. Eles caem em `dados/pdfs/publicos/`.

```bash
uv run python -m scripts.baixar_pdfs
uv run python -m scripts.baixar_pdfs --conferir    # não baixa de novo, só confere
```

Os 8 internos já vêm no repositório, em `dados/pdfs/internos/`. Foram inventados para o curso:
preço de peça, limite de aprovação, boletim técnico, campanha. `scripts/criar_internos.py`
só serve para recriar esses PDFs. No dia a dia você não roda.

São 46 PDFs no total. A Velvera não existe.

### 2. A ficha de cada documento

`dados/fichas.json` diz, para cada arquivo, duas coisas: o nível de acesso e o intervalo de
validade. `app/documentos/fichas.py` lê isso.

| Nível | O que é | Quem vê |
|---|---|---|
| publico | manuais, catálogos, políticas | todo mundo |
| nivel1 | boletins, problemas conhecidos, manual de garantia | caio, dora |
| nivel2 | preço de peça, prazo de escalonamento | caio, dora |
| gerencia | limite de aprovação, campanha | só a dora |

Documento sem ficha não entra no índice. Na dúvida, ninguém vê.

A validade está no mesmo arquivo. O manual de garantia de 2023 vence; o de 2026 passa a valer.
A busca usa a data de hoje. Um trecho vencido não volta, mesmo que o texto seja parecido com a pergunta.

Quem pode ver o quê está em `app/config.py` (`USUARIOS`) e a regra está em `app/acesso.py`.
A tela pergunta sempre como a dora, a gerência, que vê tudo. No terminal, `--usuario caio`
mostra o que fica escondido. Numa empresa de verdade isso viria do login.

### 3. Ler o PDF

`app/documentos/leitor.py`. Cada página vira um `Document` do LangChain: o texto da página
mais uma ficha (arquivo, número da página, título, nível, validade).

O PDF estraga o texto. O leitor conserta o que dá: a rúpia e o "2" de SpO2, palavra partida
no fim da linha (`pur-chase`), número de página grudado no fim. Ícone que virou um caractere
vazio não tem conserto. Tem pergunta do gabarito cuja resposta era um ícone e se perde aqui.
Isso é aula: o RAG não acha o que o leitor não guardou.

Quem chama o leitor é o indexador (`app/indice/indexador.py`), não um script separado.
Ele lista `pdfs/` no armazém, pede a ficha, e descarta o arquivo que não tem.

O armazém (`app/armazem.py`) é o que esconde onde o arquivo está. No computador é a pasta
`dados/`. Na nuvem é um bucket. O indexador chama `listar`, `ler` e `escrever` e não sabe
a diferença. `ARMAZEM=pasta` ou `ARMAZEM=bucket` no `.env`.

### 4. Cortar

O modelo não lê o PDF inteiro. Ele lê os trechos que a busca devolveu. Se o corte junta
"Deluxe 46mm" numa frase e "8 days" na seguinte, a resposta "8 dias" fica sem dono.
Se o corte é enorme, assuntos diferentes vão no mesmo trecho e a busca erra.

Os quatro cortes estão em `app/corte/`. Todos recebem as páginas de um documento e devolvem
trechos. Cada trecho leva o nome do arquivo, a página de onde veio, e o título do documento
no começo do texto. Sem o título, "Battery life: 8 days" não diz de qual produto é.

| Corte | Arquivo | O que faz |
|---|---|---|
| fixo | `corte/fixo.py` | a cada 800 caracteres, mesmo no meio da palavra. É a base ruim: os outros precisam ganhar dele |
| recursivo | `corte/recursivo.py` | tenta cortar entre parágrafos, depois linhas, depois palavras. É o mais comum no mercado |
| pagina | `corte/pagina.py` | uma página, um trecho. Não corta frase no meio, mas a página pode ter vários assuntos |
| semantico | `corte/semantico.py` | parte em frases, olha o embedding de cada uma e corta quando o assunto muda |

O semântico é o único que chama o Gemini na hora de cortar, porque precisa do embedding das frases.
Os outros são só texto.

`app/corte/base.py` faz o que é igual para todos: juntar as páginas, achar em que página o trecho
começou, pôr o título na frente e dar um id estável. O id estável importa: indexar de novo o mesmo
PDF não cria um trecho duplicado com outro id.

Para ver a diferença sem indexar:

```bash
uv run python -m scripts.ver_cortes
uv run python -m scripts.ver_cortes --arquivo velvera_watch.pdf --pagina 1
```

Ele imprime quantos trechos cada corte gera, o tamanho, e o texto da mesma página nos quatro jeitos.
Aula 4.

O `.env` começa com o corte semântico e a busca híbrida, sem reranking. O projeto começou com
reranking, que é o que o mercado mais usa, e o placar (`scripts/comparar.py`) tirou: a híbrida
sem ele trouxe a resposta inteira mais vezes nos quatro cortes, nas 51 perguntas do gabarito e
em mais 179 (`resultados/ampliado/`). O corte continua o semântico, mesmo sem ser o primeiro do
placar (o por página ficou um pouco na frente). A aula 9 mostra as duas coisas.

### 5. Embedding

`app/modelos/embeddings.py`. Um texto vira uma lista de 768 números. Textos com sentido parecido
ficam perto. É isso que a busca vetorial compara.

O modelo é o `gemini-embedding-2`, no Google Cloud, com o login do gcloud. Não tem chave no código.
O modelo pede um prefixo: documento (`title: none | text: ...`) ou pergunta
(`task: search result | query: ...`). Por isso a classe é nossa, e não a pronta do LangChain.

No Google Cloud esse modelo recebe um texto por chamada. Na indexação o código abre oito chamadas
ao mesmo tempo.

Cada vetor fica num cache em `.cache/embeddings.sqlite` (`app/cache.py`). A segunda indexação
dos mesmos trechos não chama o Gemini de novo.

`EMBEDDING=local` no `.env` troca pelo modelo que roda no computador
(`paraphrase-multilingual-MiniLM-L12-v2`, vetor de 384). A qualidade cai. Serve para o `comparar`
e o `indexar` sem projeto e sem login. A resposta escrita continua precisando do Gemini.

### 6. Indexar

```bash
docker compose up -d qdrant
uv run python -m scripts.indexar
uv run python -m scripts.indexar --corte recursivo
```

`scripts/indexar.py` lê o `.env` e chama `app/indice/indexador.py`, que faz a sequência inteira:

1. lista os PDFs no armazém
2. lê com a ficha (`documentos/`)
3. corta (`corte/`)
4. pede os embeddings e guarda no Qdrant (`indice/banco.py`): o vetor denso e o BM25 juntos

O banco apaga a coleção antes de guardar de novo. Rodar o indexar duas vezes não duplica: substitui.

O Qdrant é o índice da busca. Cada trecho tem dois vetores. O denso vem do Gemini e compara sentido.
O esparso é BM25, calculado pelo próprio Qdrant, e acha código e número ("VP-301"). A busca híbrida
pede os dois e o banco junta as listas com RRF. O texto do trecho fica no payload, ao lado do vetor.

Há uma segunda implementação para a aula da nuvem: `BancoGoogle`, o Agent Retrieval. Lá a híbrida
pede o vetor denso e a busca por texto, e o banco junta com RRF. Na `hibrida_rerank`, o VertexRanker
do Google reordena no fim.

- `BancoQdrant`: no Docker, em `localhost:6333`. O painel é `http://localhost:6333/dashboard`.
  A coleção se chama `velvera-semantico` (o `COLECAO` mais o `CORTE`).
- `BancoGoogle`: Agent Retrieval, no Google Cloud. Cobra por uso, não por servidor ligado.
  Antes de indexar lá, `uv run python -m scripts.nuvem criar-colecao`.

O filtro de acesso e de validade é criado junto com a coleção, nos campos do trecho. A busca
usa esse filtro dentro do banco, antes de comparar vetores. Um trecho que o caio não pode ver
não volta "e a gente esconde depois". Ele não volta.

## Segundo fluxo: responder uma pergunta

Isso roda a cada pergunta. Nada aqui relê o PDF. Os trechos já estão no Qdrant.

Há dois caminhos. Os dois passam por `app/resposta/assistente.py` e os dois conferem os números
antes de a resposta valer. O que muda é quem chama, o modelo, e se o texto aparece aos poucos.

### No terminal e na avaliação: `responder`

`scripts/perguntar.py` e `scripts/avaliar_respostas.py` usam este caminho. O modelo é o
`MODELO_CHAT` do `.env` (o padrão é o `gemini-3.8-flash`). A resposta sai inteira no fim.

```text
pergunta em português
  -> tradutor: a pergunta em inglês, completa
  -> busca, só nos trechos que a pessoa pode ver e que valem hoje
       vetor denso + BM25, no mesmo índice, juntos pelo RRF do Qdrant: ficam os 5 melhores
  -> Gemini lê esses 5 trechos numerados e devolve um JSON
       (achou? o texto? quais trechos usou?)
  -> conferência: todo número do texto precisa estar num trecho usado
  -> frase + arquivo + página
```

```bash
uv run python -m scripts.perguntar "Até quanto um gerente pode aprovar de reparo por cortesia?" --usuario dora
uv run python -m scripts.perguntar "E a do tablet?" --anterior "Qual a garantia de um smartphone?" --usuario caio
```

A tradução (`app/busca/tradutor.py`) existe porque os PDFs estão em inglês. A busca por palavras
e o reranqueador comparam palavras: "garantia" não encontra "warranty". O embedding até entende
as duas línguas, mas o resto da busca não. A tradução também completa a pergunta. "E a do tablet?"
sozinha não diz de quê. Com a anterior, vira "qual é a garantia padrão de um tablet?".

A tradução fica em `.cache/traducoes.sqlite`. A mesma pergunta não chama o Gemini de novo.

A busca está em `app/busca/`:

| Busca | Arquivo | O que faz |
|---|---|---|
| vetorial | `vetorial.py` | compara o vetor da pergunta com o vetor dos trechos. Entende sentido. Erra código e número exato ("VP-301", "8+ Gen 1") |
| palavras | `palavras.py` | BM25 no índice esparso do Qdrant. Acha "VP-301". Não entende sinônimo nem outra língua |
| hibrida | `hibrida.py` | o Qdrant junta o vetor denso e o BM25 com RRF. A conta usa a posição, não a nota, porque as duas notas não estão na mesma escala |
| vetorial_rerank, hibrida_rerank | `reranking.py` | pega 20 candidatos e um modelo pequeno (`ms-marco-MiniLM`), no seu computador, lê a pergunta e o trecho juntos e reordena. Fica com os `k` melhores (o padrão é 5) |

O reranqueador promete ser mais preciso, é mais lento e é em inglês. Ele não é melhora garantida.
Nestes documentos, com o embedding do Gemini, a híbrida sem reranking trouxe a resposta inteira
mais vezes nos quatro cortes, e por isso o `.env` usa `BUSCA=hibrida`. Um exemplo: o preço da
tela do One Pro. A tabela de peças diz "display assembly", e o reranqueador tira esse trecho
dos 5. A aula 9 é sobre medir isso, não sobre acreditar no nome.

O Gemini não recebe o PDF. Recebe os trechos numerados (`Excerpt 1:`, `Excerpt 2:`) e a instrução
de responder em português, em até três frases, com os números do jeito que estão no trecho
(não converter rúpia). A saída não é texto solto: é um objeto com `encontrou`, `resposta` e
`trechos_usados`. Isso é saída estruturada. Se ele achar que os trechos não respondem, `encontrou`
vem falso e a pessoa ouve "Não encontrei isso nos documentos que você pode ver."

A conferência (`conferir` no mesmo arquivo) é a trava contra invenção. Todo número da resposta
precisa aparecer nos trechos que ele disse que usou, ou na própria pergunta. "₹14,200" e "14.200"
viram o mesmo número, para o ponto e a vírgula não enganarem. Se o modelo inventar um preço,
esse número não está em trecho nenhum e a resposta não sai. No lugar, a pessoa ouve que havia
trechos parecidos, mas a resposta não foi confirmada.

Se ele acertar o texto e errar o número do trecho, a conferência procura o número nos outros
trechos que a busca trouxe. Às vezes o modelo cita o trecho 1 e o preço está no 3.

### Na tela: `responder_em_fluxo`

A tela não chama `responder`. Chama `responder_em_fluxo`, no mesmo arquivo. A ideia é a pessoa
não ficar 20 segundos olhando para uma tela parada.

Três diferenças, todas para o tempo:

1. Pergunta solta não passa pelo tradutor. A busca vetorial entende português, e uma chamada a
   menos tira vários segundos. "E a do tablet?" continua traduzindo, porque sem a pergunta
   anterior a busca não sabe o que completar.
2. Quem escreve é o `MODELO_RAPIDO` (o padrão é o `gemini-3.1-flash-lite`), não o modelo grande.
   Traduzir, quando traduz, e a avaliação continuam no `MODELO_CHAT`.
3. O modelo lê os 3 melhores trechos, cada um cortado em 500 caracteres, em texto, não em JSON.
   Com os 5 trechos inteiros em JSON, ele segurava a frase pronta por volta de 15 segundos e
   soltava tudo de uma vez. Em texto, a frase vai aparecendo.

A conferência é a mesma, no fim. Se o número não se confirmar, o texto que já apareceu é trocado
pela frase de recusa. A última linha que o modelo escreve (`TRECHOS: 1, 3`) não aparece para a
pessoa: ela só diz quais trechos entram na conferência.

A tela em si (`app/tela/tela.py`) não sabe nada disso. Ela manda a pergunta para a API e desenha
o que volta. Poderia ser um site. Por isso o Streamlit não importa `app.resposta` nem `app.busca`.

## A API e a tela

`app/api/main.py` sobe o assistente uma vez, quando o processo sobe (`montar_assistente`).
As rotas:

| Rota | O que faz |
|---|---|
| `GET /saude` | a API está de pé? Não pede chave |
| `GET /usuarios` | caio, dora e o que cada um vê |
| `POST /perguntar` | o caminho do terminal: a resposta inteira em JSON |
| `POST /perguntar/fluxo` | o caminho da tela: uma linha JSON por vez (aviso, texto até ali, fim) |
| `GET /documentos/{nome}` | o PDF de uma fonte, para a tela mostrar e para a pessoa baixar |

Se `CHAVE_DA_API` estiver no `.env`, tudo menos `/saude` pede o cabeçalho `X-Chave`.
Na nuvem isso impede um estranho de gastar a cota do Gemini.

A tela (`app/tela/tela.py`) manda sempre a usuária `dora`. Na barra lateral está escrito
gerência: um acesso só. Quando a resposta termina, cada fonte é um bloco com o nome, a página,
o trecho, o caminho `dados/pdfs/...` no computador, o botão de baixar e o PDF aberto nessa página.

```bash
uv run uvicorn app.api.main:app --reload     # http://localhost:8000/docs
uv run streamlit run app/tela/tela.py        # http://localhost:8501
```

Ou os dois juntos, com o Qdrant:

```bash
docker compose up --build
```

São duas imagens. A da API (`Dockerfile`) leva o código e o modelo do reranqueador, para o
servidor não baixar nada na subida. A da tela (`Dockerfile.tela`) leva só o Streamlit e
`app/tela/tela.py`. Os PDFs entram no container da API por um volume (`dados/pdfs`), senão
a fonte não abre. O login do gcloud entra só para leitura: o Gemini continua sem chave.

## Medir, em vez de achar que melhorou

`avaliacao/perguntas.json` é o gabarito: 51 perguntas com a resposta certa. `avaliacao/gabarito.py`
carrega. Os tipos:

| Tipo | O certo |
|---|---|
| publica | a resposta está num PDF público |
| interna | está num PDF interno, e a pessoa precisa ter o nível |
| vigencia | tem versão velha e nova; vale a da data |
| sequencia | depende da pergunta anterior |
| proibida | a resposta existe, mas a pessoa não pode ver: o certo é não responder |
| sem_resposta | não está em documento nenhum: o certo é dizer que não encontrou |

A data do placar é 1º de dezembro de 2026, fixa. Se fosse "hoje", o placar mudaria quando
um manual vencesse.

O placar da busca não usa o tradutor. Cada pergunta já traz a `consulta` em inglês. Assim um
erro de tradução não é confundido com um erro de busca. O placar das respostas usa o tradutor
de verdade, porque é o assistente inteiro.

```bash
uv run python -m scripts.comparar
uv run python -m scripts.avaliar_respostas
uv run python -m scripts.avaliar_respostas --ids q37 q48
```

`comparar` cruza os 4 cortes com as 5 buscas. Roda um Qdrant na memória, neste computador.
Escreve `resultados/comparacao.md`. As contas, em `avaliacao/placar_busca.py`:

- **acerto@5**: algum dos 5 trechos veio de um documento certo?
- **MRR**: em que posição veio o primeiro trecho certo. 1 significa sempre em primeiro.
- **evidência@5**: algum trecho contém a resposta inteira. É a que importa. Achar o PDF certo
  não adianta se o corte separou o produto do número.
- **vazamentos**: trecho que a pessoa não podia ver. Tem que ser zero.

`avaliar_respostas` gasta Gemini (uns 8 centavos nas 51). Escreve `resultados/respostas.md`.
A conta, em `avaliacao/placar_respostas.py`: para pergunta com resposta, acerta se respondeu,
com o valor certo e citando um documento certo. Para proibida e sem resposta, acerta se não
respondeu. Vazamento também tem que ser zero.

Quem ganhar o `comparar` é candidato a `CORTE` e `BUSCA` no `.env`. Foi assim que o reranking
saiu do padrão: a híbrida sem ele ganhou nos quatro cortes, e o `.env` passou para `BUSCA=hibrida`.
O reranking continua no código, para a aula 8 e para o placar.

## Os scripts, um por um

| Comando | Quando | O que chama | O que produz |
|---|---|---|---|
| `scripts.baixar_pdfs` | uma vez, no começo | a API do GitHub | `dados/pdfs/publicos/` |
| `scripts.criar_internos` | quase nunca | reportlab | `dados/pdfs/internos/` |
| `scripts.ver_cortes` | para olhar e para a aula 4 | leitor, fichas, os quatro cortes | texto no terminal |
| `scripts.indexar` | depois dos PDFs, e quando um PDF muda | indexador, embeddings, banco | a coleção no Qdrant, com vetor denso e BM25 |
| `scripts.comparar` | para escolher corte e busca | os quatro cortes, as cinco buscas, o gabarito, um Qdrant na memória | `resultados/comparacao.md` e `.csv` |
| `scripts.avaliar_respostas` | para ver se a resposta está certa, não só a busca | `montar_assistente` e o gabarito | `resultados/respostas.md` |
| `scripts.perguntar` | uma pergunta no terminal | `montar_assistente` | a frase, a consulta em inglês e as fontes |
| `scripts.nuvem` | a parte do Google Cloud | login, bucket, coleção do Agent Retrieval | nada em disco: cria, lista ou apaga a coleção |

`scripts.nuvem` tem quatro subcomandos: `conferir`, `criar-colecao`, `listar`, `apagar-colecao`.
O `conferir` é o primeiro depois do `gcloud auth`: diz se o login, o Gemini, o bucket e a coleção
estão certos, uma peça de cada vez.

Os testes (`uv run pytest`) não entram nesse fluxo. Eles falsificam o Gemini (`testes/conftest.py`,
o `ChatFalso`) e conferem se o nosso código faz a coisa certa com o que o modelo devolveria.
Rodam sem internet. Se um teste quebra, a lógica quebrou. Se o placar piora, o modelo ou o corte
piorou. São perguntas diferentes.

## O que o `.env` troca

`app/config.py` lê tudo. O código não tem `if producao`.

| Variável | Efeito |
|---|---|
| `PROJETO`, `REGIAO_DO_GEMINI` | onde o Gemini roda. Sem chave: o login do gcloud, ou a conta de serviço no Cloud Run |
| `EMBEDDING` | `gemini` ou `local` |
| `ARMAZEM` | `pasta` ou `bucket` |
| `BANCO` | `qdrant` ou `google` |
| `CORTE`, `BUSCA`, `K` | como cortar, como buscar, quantos trechos vão para o modelo no caminho do terminal |
| `MODELO_CHAT` | quem traduz e quem responde no terminal e na avaliação |
| `MODELO_RAPIDO` | quem escreve a resposta da tela |
| `CHAVE_DA_API` | se a API exige o cabeçalho `X-Chave` |

## Onde cada aula mora

| Aula | O que abrir |
|---|---|
| 1. O que vamos construir | a tela pronta, e este fluxo inteiro em uma passada |
| 2. Ambiente | `baixar_pdfs`, `pytest`, `nuvem conferir` |
| 3. Lendo os PDFs | `app/documentos/leitor.py`, `dados/fichas.json` |
| 4. Cortando | `app/corte/`, `scripts/ver_cortes.py` |
| 5. Embeddings | `app/modelos/embeddings.py`, `app/cache.py` |
| 6. Qdrant | `docker compose`, `app/indice/banco.py`, `scripts/indexar.py` |
| 7. Vetor e palavras | `app/busca/vetorial.py`, `palavras.py`, `tradutor.py` |
| 8. Híbrida e reranking | `app/busca/hibrida.py`, `reranking.py` |
| 9. O placar | `avaliacao/`, `scripts/comparar.py` |
| 10. Responder sem inventar | `app/resposta/assistente.py`, `scripts/perguntar.py`, `scripts/avaliar_respostas.py` |
| 11. API, tela, Docker | `app/api/main.py`, `app/tela/tela.py`, `docker-compose.yml` |
| 12 e 13. Nuvem | `scripts/nuvem.py` e [google-cloud.md](google-cloud.md) |

Na aula 1, o caminho de uma pergunta cabe em uma frase: traduz (no terminal), busca só o que
a pessoa pode ver, o modelo escreve com esses trechos, e um número que não está no trecho não sai.
O resto do curso é cada pedaço dessa frase.