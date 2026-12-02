"""Usuários internos: classe abstrata e perfis (RF08). Polimorfismo em `permissoes`."""
import hashlib
import hmac
import secrets
from abc import ABC, abstractmethod

from .disponibilidade import Disponibilidade
from .enums import Acao
from .excecoes import ValidacaoError


class Usuario(ABC):
    def __init__(self, id: str, nome: str, login: str, ativo: bool = True):
        self.id = id
        self.nome = nome
        self.login = login
        self.ativo = ativo
        self._salt = self._hash = None

    @property
    def nome(self) -> str:
        return self._nome

    @nome.setter
    def nome(self, valor: str) -> None:
        if not valor or not valor.strip():
            raise ValidacaoError("O nome do usuário é obrigatório.")
        self._nome = valor.strip()

    @property
    def login(self) -> str:
        return self._login

    @login.setter
    def login(self, valor: str) -> None:
        if not valor or " " in valor:
            raise ValidacaoError("Login inválido.")
        self._login = valor.lower()

    @property
    @abstractmethod
    def perfil(self) -> str:
        """Nome do perfil."""

    @property
    @abstractmethod
    def permissoes(self) -> frozenset:
        """Conjunto de ações permitidas ao perfil."""

    def pode(self, acao: Acao) -> bool:
        """Usuário desativado perde todo acesso (HU08)."""
        return self.ativo and acao in self.permissoes

    # --- credenciais (RNF02: senha nunca em texto legível) ---
    @staticmethod
    def _derivar(senha: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(salt), 100_000).hex()

    def definir_senha(self, senha: str) -> None:
        if not senha or len(senha) < 6:
            raise ValidacaoError("A senha deve ter ao menos 6 caracteres.")
        self._salt = secrets.token_hex(16)
        self._hash = self._derivar(senha, self._salt)

    def restaurar_credenciais(self, salt: str | None, hash_: str | None) -> None:
        self._salt, self._hash = salt, hash_

    @property
    def credenciais(self) -> tuple:
        return self._salt, self._hash

    def verificar_senha(self, senha: str) -> bool:
        if not self.ativo or not self._hash:
            return False
        return hmac.compare_digest(self._derivar(senha, self._salt), self._hash)

    def __eq__(self, outro) -> bool:
        return isinstance(outro, Usuario) and self.id == outro.id

    def __hash__(self) -> int:
        return hash(self.id)

    def __str__(self) -> str:
        return f"{self.nome} ({self.perfil})"

    def __repr__(self) -> str:
        return f"{type(self).__name__}(id={self.id!r}, login={self.login!r})"


class Administrador(Usuario):
    """Proprietário: todas as permissões."""
    perfil = "Proprietário"
    permissoes = frozenset(Acao)


class Atendente(Usuario):
    perfil = "Atendente"
    permissoes = frozenset({
        Acao.REGISTRAR_RESERVA, Acao.REMARCAR, Acao.CANCELAR, Acao.CONFIRMAR_CHEGADA,
        Acao.INICIAR_ATENDIMENTO, Acao.CONCLUIR_ATENDIMENTO, Acao.GERIR_FILA,
        Acao.REGISTRAR_RECEBIMENTO})


class Barbeiro(Usuario):
    """Profissional: possui disponibilidade (composição) e serviços habilitados (RF09)."""
    perfil = "Barbeiro"
    permissoes = frozenset({
        Acao.REGISTRAR_RESERVA, Acao.CONFIRMAR_CHEGADA, Acao.INICIAR_ATENDIMENTO,
        Acao.CONCLUIR_ATENDIMENTO})

    def __init__(self, id, nome, login, disponibilidade: Disponibilidade | None = None,
                 servicos_habilitados=None, ativo: bool = True):
        super().__init__(id, nome, login, ativo)
        self.disponibilidade = disponibilidade or Disponibilidade()
        self._servicos: set[str] = set(servicos_habilitados or [])

    @property
    def servicos_habilitados(self) -> frozenset:
        return frozenset(self._servicos)

    def habilitar(self, servico_id: str) -> None:
        self._servicos.add(servico_id)

    def executa(self, servico_id: str) -> bool:
        return servico_id in self._servicos


TIPOS_USUARIO = {"Administrador": Administrador, "Atendente": Atendente, "Barbeiro": Barbeiro}
