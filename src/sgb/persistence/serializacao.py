"""Conversão objetos ⇄ dicionários JSON."""
from datetime import datetime, time

from ..models import (Atendimento, Cliente, DecisaoFila, Disponibilidade, EntradaFila, EstadoAtendimento,
                      FilaPresencial, Intervalo, MeioPagamento, Origem, Recebimento, RegistroHistorico,
                      Servico, TIPOS_USUARIO, Barbeiro)

_dt = datetime.fromisoformat


def _t(s: str) -> time:
    return time.fromisoformat(s)


# ---------- usuários ----------
def usuario_para_dict(u) -> dict:
    salt, hash_ = u.credenciais
    d = {"tipo": type(u).__name__, "id": u.id, "nome": u.nome, "login": u.login, "ativo": u.ativo,
         "salt": salt, "hash": hash_}
    if isinstance(u, Barbeiro):
        disp = u.disponibilidade
        d["disponibilidade"] = {
            "dias": list(disp.dias), "abertura": disp.abertura.isoformat(timespec="minutes"),
            "fechamento": disp.fechamento.isoformat(timespec="minutes"),
            "pausas": [[a.isoformat(timespec="minutes"), b.isoformat(timespec="minutes")] for a, b in disp.pausas],
            "bloqueios": [[b.inicio.isoformat(), b.fim.isoformat()] for b in disp.bloqueios]}
        d["servicos"] = sorted(u.servicos_habilitados)
    return d


def usuario_de_dict(d: dict):
    cls = TIPOS_USUARIO[d["tipo"]]
    if cls is Barbeiro:
        dd = d["disponibilidade"]
        disp = Disponibilidade(dd["dias"], _t(dd["abertura"]), _t(dd["fechamento"]),
                               [(_t(a), _t(b)) for a, b in dd["pausas"]],
                               [Intervalo(_dt(a), _dt(b)) for a, b in dd["bloqueios"]])
        u = Barbeiro(d["id"], d["nome"], d["login"], disp, d["servicos"], d["ativo"])
    else:
        u = cls(d["id"], d["nome"], d["login"], d["ativo"])
    u.restaurar_credenciais(d.get("salt"), d.get("hash"))
    return u


# ---------- cadastros ----------
def cliente_para_dict(c) -> dict:
    return {"id": c.id, "nome": c.nome, "telefone": c.telefone}


def cliente_de_dict(d) -> Cliente:
    return Cliente(d["id"], d["nome"], d.get("telefone"))


def servico_para_dict(s) -> dict:
    return {"id": s.id, "nome": s.nome, "preco": str(s.preco), "duracao_min": s.duracao_min,
            "duracao_max": s.duracao_max, "ativo": s.ativo}


def servico_de_dict(d) -> Servico:
    return Servico(d["id"], d["nome"], d["preco"], d["duracao_min"], d["duracao_max"], d["ativo"])


# ---------- atendimentos ----------
def recebimento_para_dict(r) -> dict:
    return {"id": r.id, "valor": str(r.valor), "meio": r.meio.name, "data": r.data.isoformat(),
            "responsavel_id": r.responsavel_id, "chave": r.chave, "correcoes": list(r.correcoes)}


def recebimento_de_dict(d) -> Recebimento:
    return Recebimento(d["id"], d["valor"], MeioPagamento[d["meio"]], _dt(d["data"]),
                       d["responsavel_id"], d.get("chave"), d.get("correcoes"))


def atendimento_para_dict(a) -> dict:
    return {"id": a.id, "cliente_id": a.cliente.id, "barbeiro_id": a.barbeiro.id, "servico_id": a.servico.id,
            "inicio": a.intervalo.inicio.isoformat(), "fim": a.intervalo.fim.isoformat(),
            "origem": a.origem.name, "criado_por_id": a.criado_por_id, "estado": a.estado.name,
            "preco": str(a.preco), "desconto": str(a.desconto),
            "inicio_real": a.inicio_real.isoformat() if a.inicio_real else None,
            "fim_real": a.fim_real.isoformat() if a.fim_real else None,
            "motivo_cancelamento": a.motivo_cancelamento,
            "recebimentos": [recebimento_para_dict(r) for r in a.recebimentos]}


def atendimento_de_dict(d, repo) -> Atendimento:
    a = Atendimento(d["id"], repo.obter("clientes", d["cliente_id"]), repo.obter("usuarios", d["barbeiro_id"]),
                    repo.obter("servicos", d["servico_id"]), Intervalo(_dt(d["inicio"]), _dt(d["fim"])),
                    Origem[d["origem"]], d["criado_por_id"], preco=d["preco"])
    a.restaurar(EstadoAtendimento[d["estado"]], d["desconto"],
                _dt(d["inicio_real"]) if d["inicio_real"] else None,
                _dt(d["fim_real"]) if d["fim_real"] else None, d["motivo_cancelamento"],
                [recebimento_de_dict(r) for r in d["recebimentos"]])
    return a


# ---------- fila e histórico ----------
def fila_para_dict(f) -> dict:
    return {"entradas": [{"id": e.id, "cliente_id": e.cliente.id, "servico_id": e.servico.id,
                          "chegada": e.chegada.isoformat(),
                          "barbeiro_id": e.barbeiro_preferido.id if e.barbeiro_preferido else None}
                         for e in f],
            "decisoes": [{"quando": x.quando.isoformat(), "responsavel_id": x.responsavel_id,
                          "motivo": x.motivo, "entrada_id": x.entrada_id,
                          "de": x.posicao_anterior, "para": x.posicao_nova} for x in f.decisoes]}


def fila_de_dict(d, repo) -> FilaPresencial:
    entradas = [EntradaFila(e["id"], repo.obter("clientes", e["cliente_id"]),
                            repo.obter("servicos", e["servico_id"]), _dt(e["chegada"]),
                            repo.obter("usuarios", e["barbeiro_id"]) if e["barbeiro_id"] else None)
                for e in d.get("entradas", [])]
    decisoes = [DecisaoFila(_dt(x["quando"]), x["responsavel_id"], x["motivo"], x["entrada_id"], x["de"], x["para"])
                for x in d.get("decisoes", [])]
    return FilaPresencial(entradas, decisoes)


def historico_para_dict(h) -> dict:
    return {"quando": h.quando.isoformat(), "usuario_id": h.usuario_id, "entidade": h.entidade,
            "entidade_id": h.entidade_id, "acao": h.acao, "anterior": h.anterior, "novo": h.novo,
            "motivo": h.motivo}


def historico_de_dict(d) -> RegistroHistorico:
    return RegistroHistorico(_dt(d["quando"]), d["usuario_id"], d["entidade"], d["entidade_id"], d["acao"],
                             d["anterior"], d["novo"], d["motivo"])
