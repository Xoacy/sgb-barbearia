"""Cria data/sgb.json com a carga inicial (serviços, proprietário, atendente e 2 barbeiros)."""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from sgb.cli import BANCO, DADOS  # noqa: E402
from sgb.persistence import RepositorioJSON, carregar_dados_iniciais  # noqa: E402

repo = RepositorioJSON(BANCO)
carregar_dados_iniciais(repo, DADOS)
print(f"Banco pronto em {BANCO}: {len(repo.listar('usuarios'))} usuários, {len(repo.listar('servicos'))} serviços.")
