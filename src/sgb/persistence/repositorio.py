"""Repositórios: contrato abstrato, versão em memória e versão JSON (RF11, persistência)."""
import json
import os
import tempfile
from abc import ABC, abstractmethod

from ..models import FilaPresencial, RegistroHistorico, RegistroNaoEncontradoError
from . import serializacao as ser

COLECOES = ("usuarios", "clientes", "servicos", "atendimentos")


class Repositorio(ABC):
    """Contrato de persistência: salvar, obter, listar, remover, histórico e confirmação."""

    @abstractmethod
    def salvar(self, colecao: str, obj) -> None: ...

    @abstractmethod
    def obter(self, colecao: str, id: str): ...

    @abstractmethod
    def listar(self, colecao: str) -> list: ...

    @abstractmethod
    def remover(self, colecao: str, id: str) -> None: ...

    @abstractmethod
    def proximo_id(self, prefixo: str) -> str: ...

    @abstractmethod
    def registrar_historico(self, registro: RegistroHistorico) -> None: ...

    @abstractmethod
    def historico(self) -> list: ...

    @abstractmethod
    def confirmar(self) -> None:
        """Torna as alterações duráveis (no-op em memória)."""

    @property
    @abstractmethod
    def fila(self) -> FilaPresencial: ...


class RepositorioMemoria(Repositorio):
    def __init__(self):
        self._dados = {c: {} for c in COLECOES}
        self._contadores: dict[str, int] = {}
        self._historico: list[RegistroHistorico] = []
        self._fila = FilaPresencial()

    def salvar(self, colecao, obj):
        self._dados[colecao][obj.id] = obj

    def obter(self, colecao, id):
        try:
            return self._dados[colecao][id]
        except KeyError:
            raise RegistroNaoEncontradoError(f"{colecao[:-1]} '{id}' não encontrado.") from None

    def listar(self, colecao):
        return list(self._dados[colecao].values())

    def remover(self, colecao, id):
        self.obter(colecao, id)
        del self._dados[colecao][id]

    def proximo_id(self, prefixo):
        self._contadores[prefixo] = self._contadores.get(prefixo, 0) + 1
        return f"{prefixo}{self._contadores[prefixo]:03d}"

    def registrar_historico(self, registro):
        self._historico.append(registro)

    def historico(self):
        return list(self._historico)

    def confirmar(self):
        pass

    @property
    def fila(self):
        return self._fila


class RepositorioJSON(RepositorioMemoria):
    """Persiste todo o estado em um arquivo JSON (gravação atômica)."""

    def __init__(self, caminho: str):
        super().__init__()
        self.caminho = caminho
        if os.path.exists(caminho):
            self._carregar()

    def confirmar(self):
        estado = {
            "contadores": self._contadores,
            "usuarios": [ser.usuario_para_dict(u) for u in self.listar("usuarios")],
            "clientes": [ser.cliente_para_dict(c) for c in self.listar("clientes")],
            "servicos": [ser.servico_para_dict(s) for s in self.listar("servicos")],
            "atendimentos": [ser.atendimento_para_dict(a) for a in self.listar("atendimentos")],
            "fila": ser.fila_para_dict(self._fila),
            "historico": [ser.historico_para_dict(h) for h in self._historico],
        }
        pasta = os.path.dirname(os.path.abspath(self.caminho))
        os.makedirs(pasta, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=pasta, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(estado, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.caminho)

    def _carregar(self):
        with open(self.caminho, encoding="utf-8") as f:
            e = json.load(f)
        self._contadores = e.get("contadores", {})
        for d in e.get("usuarios", []):
            self.salvar("usuarios", ser.usuario_de_dict(d))
        for d in e.get("clientes", []):
            self.salvar("clientes", ser.cliente_de_dict(d))
        for d in e.get("servicos", []):
            self.salvar("servicos", ser.servico_de_dict(d))
        for d in e.get("atendimentos", []):
            self.salvar("atendimentos", ser.atendimento_de_dict(d, self))
        self._fila = ser.fila_de_dict(e.get("fila", {}), self)
        self._historico = [ser.historico_de_dict(h) for h in e.get("historico", [])]
