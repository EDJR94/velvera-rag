"""
A TELA: um chat simples que conversa com a API.

    uv run streamlit run app/tela/tela.py         (depois abra http://localhost:8501)

A tela não sabe nada de RAG. Ela só manda a pergunta para a API e mostra a resposta
com as fontes. Por isso não importa nada do resto do projeto: poderia ser um site,
um app ou um bot, e a API seria a mesma.

Quem pergunta aqui é a gerência: um acesso só, que vê todos os documentos.
A resposta chega em fluxo (o texto vai aparecendo) e cada fonte abre o PDF na página.
"""

import json
from pathlib import Path

import httpx
import streamlit as st
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# A dora é a gerência nos usuários de teste: vê público, nível 1, nível 2 e gerência.
USUARIO = "dora"


class ConfiguracaoDaTela(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", env_file_encoding="utf-8", extra="ignore"
    )
    api_url: str = "http://localhost:8000"
    chave_da_api: SecretStr | None = None


config = ConfiguracaoDaTela()
cabecalhos = {"X-Chave": config.chave_da_api.get_secret_value()} if config.chave_da_api else {}

# Perguntas que existem no gabarito. Servem de exemplo, não de atalho mágico.
SUGESTOES = [
    "Qual a garantia dos smartwatches premium?",
    "Quantos dias dura a bateria do relógio Deluxe de 46 mm?",
    "Até quanto um gerente pode aprovar um reparo de goodwill?",
]

st.set_page_config(page_title="Assistente da Velvera", layout="centered")
st.markdown(
    """
    <style>
    [data-testid="stApp"],
    [data-testid="stAppViewContainer"],
    [data-testid="stHeader"],
    [data-testid="stBottom"] { background: #f7f7f6; }
    header[data-testid="stHeader"] { background: transparent; }
    #MainMenu, footer, [data-testid="stToolbar"] { visibility: hidden; }
    .block-container { max-width: 40rem; padding-top: 4.5rem; padding-bottom: 6rem; }
    .abertura h1 {
        font-size: 1.7rem; font-weight: 600; letter-spacing: -0.02em;
        color: #1a1a1a; line-height: 1.2; margin: 0 0 0.55rem 0;
    }
    .abertura p { color: #3f3f3f; font-size: 1rem; line-height: 1.5; margin: 0 0 1.4rem 0; }
    .st-key-exemplos [data-testid="stButton"] button {
        width: 100%; justify-content: flex-start; text-align: left;
        background: #fff; border: 1px solid #e2e2e0; border-radius: 6px;
        color: #1a1a1a; font-weight: 400; padding: 0.7rem 0.85rem;
        box-shadow: none;
    }
    .st-key-exemplos [data-testid="stButton"] button p { font-size: 0.95rem; }
    .st-key-exemplos [data-testid="stButton"] button:hover {
        border-color: #1a1a1a; background: #fff; color: #1a1a1a;
    }
    [data-testid="stChatInput"] > div {
        background: #fff; border-color: #d4d4d1;
    }
    [data-testid="stChatInput"] textarea { color: #1a1a1a !important; caret-color: #1a1a1a; }
    [data-testid="stChatInput"] textarea::placeholder { color: #6f6f6c !important; }
    [data-testid="stChatInputSubmitButton"] { color: #1a1a1a; }
    </style>
    """,
    unsafe_allow_html=True,
)

def api_no_ar() -> None:
    resposta = httpx.get(f"{config.api_url}/saude", timeout=5)
    resposta.raise_for_status()


try:
    api_no_ar()
except httpx.HTTPError as erro:
    st.error(f"Não consegui falar com a API em {config.api_url}. Ela está de pé? ({erro})")
    st.stop()

if "mensagens" not in st.session_state:
    st.session_state.mensagens = []
if "fila" not in st.session_state:
    st.session_state.fila = ""


@st.cache_data(show_spinner=False, ttl=3600)
def baixar_pdf(arquivo: str) -> bytes | None:
    try:
        resposta = httpx.get(f"{config.api_url}/documentos/{arquivo}", headers=cabecalhos, timeout=30)
        resposta.raise_for_status()
        return resposta.content
    except httpx.HTTPError:
        return None


def mostrar_fontes(fontes: list[dict], arquivos_locais: bool, chave: str) -> None:
    for i, fonte in enumerate(fontes):
        nome = fonte.get("titulo") or fonte["arquivo"]
        with st.expander(f"Fonte: {nome}, página {fonte['pagina']}"):
            st.markdown(f"**Página {fonte['pagina']}** de `{fonte['arquivo']}`")
            if arquivos_locais and fonte.get("caminho"):
                st.caption(f"No seu computador: dados/{fonte['caminho']}")
            st.text(fonte["trecho"])
            pdf = baixar_pdf(fonte["arquivo"])
            if pdf is None:
                st.caption("Não consegui abrir esse PDF na API.")
                continue
            st.download_button(
                "Baixar PDF",
                data=pdf,
                file_name=fonte["arquivo"],
                mime="application/pdf",
                key=f"baixar-{chave}-{i}",
            )
            from streamlit_pdf_viewer import pdf_viewer

            pdf_viewer(
                pdf,
                width="100%",
                height=480,
                scroll_to_page=int(fonte["pagina"]),
                scroll_behavior="instant",
                render_text=True,
                key=f"ver-{chave}-{i}",
            )


def mostrar(mensagem: dict, chave: str) -> None:
    with st.chat_message(mensagem["papel"]):
        st.markdown(mensagem["texto"])
        mostrar_fontes(mensagem.get("fontes", []), mensagem.get("arquivos_locais", False), chave)


def pedir(pedido: dict):
    """Lê a resposta em linhas JSON, conforme a API vai mandando."""
    timeout = httpx.Timeout(10, read=180)
    with httpx.stream(
        "POST", f"{config.api_url}/perguntar/fluxo", json=pedido, headers=cabecalhos, timeout=timeout
    ) as resposta:
        resposta.raise_for_status()
        for linha in resposta.iter_lines():
            if linha.strip():
                yield json.loads(linha)


def abertura() -> None:
    st.markdown(
        """
        <div class="abertura">
        <h1>Assistente da Velvera</h1>
        <p>Uso interno, acesso de gerência. Escreva a pergunta embaixo, ou comece por uma destas.
        A resposta sai dos documentos da empresa e indica a página.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="exemplos"):
        for i, texto in enumerate(SUGESTOES):
            if st.button(texto, key=f"exemplo-{i}", width="stretch"):
                st.session_state.fila = texto
                st.rerun()


digitada = st.chat_input("Pergunte sobre produtos, garantia, reparos...")
if not st.session_state.mensagens and not st.session_state.fila and not digitada:
    abertura()

pergunta = digitada or st.session_state.fila
st.session_state.fila = ""

for indice, mensagem in enumerate(st.session_state.mensagens):
    mostrar(mensagem, str(indice))

if pergunta:
    anteriores = [m["texto"] for m in st.session_state.mensagens if m["papel"] == "user"]
    pedido = {"pergunta": pergunta, "usuario": USUARIO, "anterior": anteriores[-1] if anteriores else ""}
    mostrar({"papel": "user", "texto": pergunta}, "nova-pergunta")
    st.session_state.mensagens.append({"papel": "user", "texto": pergunta})

    with st.chat_message("assistant"):
        situacao = st.empty()
        corpo = st.empty()
        final = None
        try:
            for evento in pedir(pedido):
                if evento["tipo"] == "status":
                    situacao.caption(evento["texto"])
                elif evento["tipo"] == "texto":
                    corpo.markdown(evento["texto"] + "▌")
                elif evento["tipo"] == "fim":
                    final = evento
        except httpx.HTTPError as erro:
            final = {"resposta": f"A API não respondeu ({erro}). Tente de novo.", "fontes": []}
        situacao.empty()
        if final is None:
            final = {"resposta": "A resposta foi interrompida. Tente de novo.", "fontes": []}
        corpo.markdown(final["resposta"])
        fontes = final.get("fontes") or []
        locais = bool(final.get("arquivos_locais"))
        mostrar_fontes(fontes, locais, "ao-vivo")

    st.session_state.mensagens.append(
        {
            "papel": "assistant",
            "texto": final["resposta"],
            "fontes": fontes,
            "arquivos_locais": locais,
        }
    )
