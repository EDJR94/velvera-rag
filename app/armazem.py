"""
ARMAZÉM: onde ficam os arquivos (os PDFs e os trechos já cortados).

No seu computador, é a pasta dados/. Na nuvem, é um bucket do Cloud Storage.
O resto do código não sabe a diferença: só chama listar, ler e escrever.
"""

from abc import ABC, abstractmethod
from pathlib import Path, PurePosixPath

from app.config import PASTA_DADOS, Configuracao


class Armazem(ABC):
    @abstractmethod
    def listar(self, prefixo: str) -> list[str]:
        """Os caminhos de todos os arquivos que começam com o prefixo (por exemplo "pdfs/")."""

    @abstractmethod
    def ler(self, caminho: str) -> bytes: ...

    @abstractmethod
    def escrever(self, caminho: str, conteudo: bytes) -> None: ...


class ArmazemPasta(Armazem):
    def __init__(self, pasta: Path = PASTA_DADOS):
        self.pasta = pasta

    def listar(self, prefixo: str) -> list[str]:
        base = self.pasta / prefixo
        if not base.exists():
            return []
        return sorted(p.relative_to(self.pasta).as_posix() for p in base.rglob("*") if p.is_file())

    def ler(self, caminho: str) -> bytes:
        return (self.pasta / caminho).read_bytes()

    def escrever(self, caminho: str, conteudo: bytes) -> None:
        destino = self.pasta / caminho
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)


class ArmazemBucket(Armazem):
    """Um bucket do Cloud Storage. As credenciais vêm do gcloud (no computador) ou do Cloud Run."""

    def __init__(self, bucket: str, projeto: str):
        from google.cloud import storage

        self._bucket = storage.Client(project=projeto or None).bucket(bucket)

    def listar(self, prefixo: str) -> list[str]:
        return sorted(b.name for b in self._bucket.list_blobs(prefix=prefixo) if not b.name.endswith("/"))

    def ler(self, caminho: str) -> bytes:
        return self._bucket.blob(caminho).download_as_bytes()

    def escrever(self, caminho: str, conteudo: bytes) -> None:
        self._bucket.blob(caminho).upload_from_string(conteudo)


def achar_pdf(armazem: Armazem, nome: str) -> str | None:
    """O caminho de um PDF pelo nome do arquivo (por exemplo "velvera_watch.pdf").

    O nome não pode ter pasta: assim um pedido não lê arquivo fora de pdfs/.
    """
    if not nome.lower().endswith(".pdf") or nome != PurePosixPath(nome).name:
        return None
    for caminho in armazem.listar("pdfs/"):
        if PurePosixPath(caminho).name == nome:
            return caminho
    return None


def criar_armazem(config: Configuracao) -> Armazem:
    if config.armazem == "bucket":
        if not config.bucket:
            raise ValueError("ARMAZEM=bucket, mas falta o nome do BUCKET no .env.")
        return ArmazemBucket(config.bucket, config.projeto)
    return ArmazemPasta()
