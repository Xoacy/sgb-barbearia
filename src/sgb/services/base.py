"""Infraestrutura comum dos serviços: permissões e auditoria (RF08, RF11)."""
from datetime import datetime

from ..models import Acao, PermissaoNegadaError, RegistroHistorico, Usuario
from ..persistence import Repositorio


class ServicoBase:
    def __init__(self, repo: Repositorio, relogio=datetime.now):
        self.repo = repo
        self.relogio = relogio

    def _exigir(self, usuario: Usuario, acao: Acao) -> None:
        """RF08: impede a operação fora do perfil, mesmo por acesso direto à função."""
        if usuario is None or not usuario.pode(acao):
            raise PermissaoNegadaError("Operação não permitida para este usuário.")

    def _auditar(self, usuario: Usuario, entidade: str, entidade_id: str, acao: str,
                 anterior="", novo="", motivo="") -> None:
        self.repo.registrar_historico(RegistroHistorico(
            self.relogio(), usuario.id, entidade, entidade_id, acao, str(anterior), str(novo), motivo))
