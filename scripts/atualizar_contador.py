"""Atualiza o contador de commits públicos do perfil LuKeT."""
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
import json

USUARIO = "LuKeT-Dev-Py"
API = "https://api.github.com"
CABECALHO = Path(__file__).resolve().parents[1] / "assets/perfil/luket-commits.svg"


def paginas(caminho, **filtros):
    for pagina in range(1, 1001):
        query = urlencode({**filtros, "per_page": 100, "page": pagina})
        request = Request(
            f"{API}{caminho}?{query}",
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "LuKeT-profile-commit-counter",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urlopen(request, timeout=20) as resposta:
                itens = json.load(resposta)
        except HTTPError as erro:
            if erro.code == 409 and caminho.endswith("/commits"):
                return  # Repositório ainda vazio.
            raise
        if not isinstance(itens, list):
            raise RuntimeError("Resposta inesperada da API do GitHub")
        yield from itens
        if len(itens) < 100:
            return
    raise RuntimeError("Limite de paginação atingido; contador não atualizado")


def commits_do_repo(repo):
    nome = quote(repo["name"], safe="")
    return {
        c["sha"]
        for c in paginas(
            f"/repos/{USUARIO}/{nome}/commits",
            sha=repo["default_branch"],
            author=USUARIO,
        )
        if (c.get("author") or {}).get("login", "").casefold() == USUARIO.casefold()
    }


def contar():
    repos = [
        r for r in paginas(f"/users/{USUARIO}/repos", type="owner")
        if not r["private"] and r["owner"]["login"].casefold() == USUARIO.casefold()
    ]
    if not repos:
        raise RuntimeError("Nenhum repositório público encontrado")
    with ThreadPoolExecutor(max_workers=5) as pool:
        grupos = list(pool.map(commits_do_repo, repos))
    return len(set().union(*grupos))


def atualizar(total):
    anterior = CABECALHO.read_text(encoding="utf-8")
    padrao = r'(<text id="commit-count"[^>]*>)(?:[0-9.]+|—)(</text>)'
    valor = f"{total:,}".replace(",", ".")
    novo, encontrados = re.subn(
        padrao, lambda m: f"{m[1]}{valor}{m[2]}", anterior
    )
    if encontrados != 1:
        raise RuntimeError("Número do contador não encontrado no SVG")
    if novo != anterior:
        CABECALHO.write_text(novo, encoding="utf-8")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--somente-contar", action="store_true")
    args = parser.parse_args()
    total = contar()
    print(total)
    if not args.somente_contar:
        atualizar(total)
