"""
Baixa os 38 PDFs públicos da Velvera direto do GitHub, numa versão fixa, e confere cada arquivo.

Os documentos vêm do RAG-Multi-Corpus (Uday Allu, Sonu Kedia e Tanmay Odapally, licença MIT).
Este repositório não redistribui os arquivos: cada pessoa baixa da fonte.

    uv run python -m scripts.baixar_pdfs
    uv run python -m scripts.baixar_pdfs --conferir   (só confere os que você já tem)
"""

import argparse
import hashlib
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

from app.config import PASTA_DADOS

REPOSITORIO = "udayallu/RAG-Multi-Corpus"
VERSAO = "39071af3f4dd25e59f5c59a6f9b6e8e99cd643b3"
PASTA_NA_FONTE = "datasets/Velvera Technologies/"
DESTINO = PASTA_DADOS / "pdfs" / "publicos"


def ler_url(url: str) -> bytes:
    pedido = urllib.request.Request(url, headers={"User-Agent": "velvera-rag"})
    with urllib.request.urlopen(pedido, timeout=60) as resposta:
        return resposta.read()


def sha_do_git(conteudo: bytes) -> str:
    """O mesmo código que o Git usa para cada arquivo. Se bater, o arquivo é idêntico ao da fonte."""
    return hashlib.sha1(f"blob {len(conteudo)}\0".encode() + conteudo).hexdigest()


def listar_pdfs_da_fonte() -> list[tuple[str, str, str]]:
    """(caminho na fonte, sha, nome local) de cada PDF da pasta da Velvera."""
    url = f"https://api.github.com/repos/{REPOSITORIO}/git/trees/{VERSAO}?recursive=1"
    arvore = json.loads(ler_url(url))["tree"]
    pdfs = []
    for item in arvore:
        caminho = item["path"]
        if caminho.startswith(PASTA_NA_FONTE) and caminho.endswith(".pdf"):
            nome = PurePosixPath(caminho).stem.strip() + ".pdf"
            pdfs.append((caminho, item["sha"], nome))
    return pdfs


def baixar(caminho: str, sha: str, nome: str) -> str:
    destino = DESTINO / nome
    if destino.exists() and sha_do_git(destino.read_bytes()) == sha:
        return "já tinha"
    url = f"https://raw.githubusercontent.com/{REPOSITORIO}/{VERSAO}/{urllib.parse.quote(caminho)}"
    conteudo = ler_url(url)
    if sha_do_git(conteudo) != sha:
        raise ValueError(f"{nome} veio diferente do esperado")
    destino.write_bytes(conteudo)
    return "baixado"


def main() -> None:
    argumentos = argparse.ArgumentParser()
    argumentos.add_argument("--conferir", action="store_true", help="só confere os arquivos que já existem")
    so_conferir = argumentos.parse_args().conferir

    DESTINO.mkdir(parents=True, exist_ok=True)
    pdfs = listar_pdfs_da_fonte()

    if so_conferir:
        problemas = [
            nome
            for _, sha, nome in pdfs
            if not (DESTINO / nome).exists() or sha_do_git((DESTINO / nome).read_bytes()) != sha
        ]
        print(f"{len(pdfs) - len(problemas)} de {len(pdfs)} PDFs iguais aos da fonte")
        for nome in problemas:
            print(f"  falta ou está diferente: {nome}")
        return

    with ThreadPoolExecutor(8) as fila:
        situacoes = list(fila.map(lambda pdf: baixar(*pdf), pdfs))
    print(f"{len(pdfs)} PDFs em {DESTINO} ({situacoes.count('baixado')} baixados agora)")


if __name__ == "__main__":
    main()
