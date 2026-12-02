"""Cliente: cadastro mínimo (RF01, seção 3.2 do PRD)."""
from .excecoes import ValidacaoError


class Cliente:
    def __init__(self, id: str, nome: str, telefone: str | None = None):
        self.id = id
        self.nome = nome
        self.telefone = telefone

    @property
    def nome(self) -> str:
        return self._nome

    @nome.setter
    def nome(self, valor: str) -> None:
        if not valor or not valor.strip():
            raise ValidacaoError("O nome de identificação do cliente é obrigatório.")
        self._nome = valor.strip()

    @property
    def telefone(self) -> str | None:
        return self._telefone

    @telefone.setter
    def telefone(self, valor: str | None) -> None:
        if valor in (None, ""):
            self._telefone = None
            return
        digitos = "".join(c for c in valor if c.isdigit())
        if not 8 <= len(digitos) <= 13:
            raise ValidacaoError("Telefone inválido.")
        self._telefone = digitos

    def __eq__(self, outro) -> bool:
        return isinstance(outro, Cliente) and self.id == outro.id

    def __hash__(self) -> int:
        return hash(self.id)

    def __str__(self) -> str:
        return self.nome

    def __repr__(self) -> str:
        return f"Cliente(id={self.id!r}, nome={self.nome!r})"
