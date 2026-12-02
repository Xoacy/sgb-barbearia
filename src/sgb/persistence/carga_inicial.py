"""Carga inicial (seed) a partir de data/dados_iniciais.json."""
import json

from ..models import Barbeiro, Disponibilidade, Servico, TIPOS_USUARIO
from .repositorio import Repositorio


def carregar_dados_iniciais(repo: Repositorio, caminho: str) -> None:
    """Cria serviços e usuários iniciais se o repositório ainda estiver vazio."""
    if repo.listar("usuarios"):
        return
    with open(caminho, encoding="utf-8") as f:
        dados = json.load(f)
    for s in dados["servicos"]:
        repo.salvar("servicos", Servico(s["id"], s["nome"], s["preco"], s["duracao_min"], s["duracao_max"]))
    for u in dados["usuarios"]:
        cls = TIPOS_USUARIO[u["tipo"]]
        if cls is Barbeiro:
            usuario = Barbeiro(u["id"], u["nome"], u["login"], Disponibilidade(), u["servicos"])
        else:
            usuario = cls(u["id"], u["nome"], u["login"])
        usuario.definir_senha(u["senha_inicial"])
        repo.salvar("usuarios", usuario)
    repo.confirmar()
