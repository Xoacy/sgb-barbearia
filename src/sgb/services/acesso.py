"""Acesso por perfil (RF08)."""
from ..models import Acao, PermissaoNegadaError, TIPOS_USUARIO, ValidacaoError
from .base import ServicoBase


class AcessoService(ServicoBase):
    def autenticar(self, login: str, senha: str):
        for u in self.repo.listar("usuarios"):
            if u.login == (login or "").lower() and u.verificar_senha(senha):
                return u
        raise PermissaoNegadaError("Login ou senha inválidos, ou usuário desativado.")

    def criar_usuario(self, admin, tipo: str, nome: str, login: str, senha: str):
        self._exigir(admin, Acao.GERIR_ACESSOS)
        if tipo not in TIPOS_USUARIO:
            raise ValidacaoError("Perfil inexistente.")
        if any(u.login == login.lower() for u in self.repo.listar("usuarios")):
            raise ValidacaoError("Login já utilizado.")
        usuario = TIPOS_USUARIO[tipo](self.repo.proximo_id("U"), nome, login)
        usuario.definir_senha(senha)
        self.repo.salvar("usuarios", usuario)
        self._auditar(admin, "usuario", usuario.id, "criação", novo=usuario.perfil)
        self.repo.confirmar()
        return usuario

    def alterar_acesso(self, admin, usuario_id: str, ativo: bool):
        self._exigir(admin, Acao.GERIR_ACESSOS)
        usuario = self.repo.obter("usuarios", usuario_id)
        usuario.ativo = ativo
        self._auditar(admin, "usuario", usuario.id, "ativação" if ativo else "desativação")
        self.repo.confirmar()
        return usuario
