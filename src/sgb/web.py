"""Interface web de demonstração do SGB (apenas biblioteca padrão).

Uso: python -m sgb web [--porta 8000]
Os dados ficam em memória e o relógio é simulado (começa em 01/12/2026 08:00),
para a demonstração não depender do dia nem do horário reais.
"""
import json
import threading
from datetime import datetime, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .models import Barbeiro, Cliente, MeioPagamento, Origem, SGBError
from .persistence import RepositorioMemoria, carregar_dados_iniciais
from .services import AcessoService, AgendaService, FilaService, PagamentoService, ResumoService

INICIO = datetime(2026, 12, 1, 8, 0)
LOGINS = {"atendente": "atende123", "francisco": "admin123", "barbeiro1": "barba123", "barbeiro2": "barba456"}


class Demo:
    def __init__(self, dados: str):
        self.dados = dados
        self.trava = threading.RLock()
        self.reiniciar()

    def reiniciar(self):
        self.agora = INICIO
        r = self.repo = RepositorioMemoria()
        carregar_dados_iniciais(r, self.dados)
        rel = lambda: self.agora  # noqa: E731
        self.agenda = AgendaService(r, rel)
        self.fila = FilaService(r, self.agenda, rel)
        self.pag, self.resumo, self.acesso = PagamentoService(r, rel), ResumoService(r, rel), AcessoService(r, rel)

    def usuario(self, login):
        return self.acesso.autenticar(login, LOGINS[login])

    def barbeiros(self):
        return [u for u in self.repo.listar("usuarios") if isinstance(u, Barbeiro)]

    # ---------- estado para a tela ----------
    def estado(self):
        r = self.repo
        ats = []
        for a in self.agenda.agenda_do_dia(self.agora.date()):
            ats.append({"id": a.id, "cliente": a.cliente.nome, "barbeiro": a.barbeiro.nome, "barbeiro_id": a.barbeiro.id,
                        "servico": a.servico.nome, "inicio": f"{a.intervalo.inicio:%H:%M}", "fim": f"{a.intervalo.fim:%H:%M}",
                        "estado": a.estado.value, "origem": a.origem.value, "devido": str(a.valor_devido),
                        "recebido": str(a.total_recebido), "saldo": str(a.saldo), "financeiro": a.situacao_financeira.value,
                        "atrasado": a.atrasado(self.agora)})
        fila = []
        for e in r.fila:
            s = self.fila.consultar(e.id)
            fila.append({"id": e.id, "cliente": e.cliente.nome, "servico": e.servico.nome,
                         "chegada": f"{e.chegada:%H:%M}", "tipo": s.tipo, "barbeiro": s.barbeiro.nome if s.barbeiro else "",
                         "inicio": f"{s.inicio:%H:%M}" if s.inicio else "", "espera": s.espera_min})
        return {"agora": f"{self.agora:%d/%m/%Y %H:%M}",
                "barbeiros": [{"id": b.id, "nome": b.nome} for b in self.barbeiros()],
                "servicos": [{"id": s.id, "nome": s.nome, "preco": str(s.preco), "min": s.duracao_min, "max": s.duracao_max}
                             for s in r.listar("servicos")],
                "atendimentos": ats, "fila": fila, "historico": len(r.historico())}

    # ---------- ações ----------
    def agir(self, acao, d):
        quem = self.usuario(d.get("login", "atendente"))
        r = self.repo
        if acao == "reservar":
            b, s = r.obter("usuarios", d["barbeiro_id"]), r.obter("servicos", d["servico_id"])
            h, m = map(int, d["hora"].split(":"))
            c = Cliente(r.proximo_id("C"), d["cliente"].strip())
            r.salvar("clientes", c)
            at = self.agenda.reservar(quem, c, b, s, self.agora.replace(hour=h, minute=m), s.duracao_min)
            return f"Reserva {at.id} criada: {at}"
        if acao == "chegar":
            s = r.obter("servicos", d["servico_id"])
            pref = r.obter("usuarios", d["barbeiro_id"]) if d.get("barbeiro_id") else None
            c = Cliente(r.proximo_id("C"), d["cliente"].strip())
            r.salvar("clientes", c)
            e = self.fila.chegar(quem, c, s, pref)
            return f"{c.nome} entrou na fila ({e.id})"
        if acao == "encaixar":
            at = self.fila.encaixar(quem, d["id"])
            return f"Encaixado: {at}"
        if acao == "desistir":
            self.fila.desistir(quem, d["id"], "desistência do cliente")
            return "Cliente saiu da fila"
        if acao in ("confirmar_chegada", "cancelar", "iniciar", "concluir"):
            at = r.obter("atendimentos", d["id"])
            if acao == "confirmar_chegada":
                self.agenda.confirmar_chegada(quem, at.id)
            elif acao == "cancelar":
                self.agenda.cancelar(quem, at.id, d.get("motivo") or "pedido do cliente")
            else:  # só o barbeiro responsável inicia/conclui (RF08): a tela age como ele
                quem = self.usuario(at.barbeiro.login)
                getattr(self.agenda, acao)(quem, at.id)
            return f"{at.id}: {acao.replace('_', ' ')} por {quem.nome} ({quem.perfil}) → {at.estado.value}"
        if acao == "desconto":
            self.pag.aplicar_desconto(quem, d["id"], d["valor"])
            return f"Desconto de R$ {d['valor']} aplicado"
        if acao == "receber":
            self.pag.receber(quem, d["id"], d["valor"], MeioPagamento(d["meio"]))
            at = r.obter("atendimentos", d["id"])
            return f"Recebido R$ {d['valor']} ({d['meio']}). Situação: {at.situacao_financeira.value}, saldo R$ {at.saldo}"
        if acao == "avancar":
            self.agora += timedelta(minutes=int(d["min"]))
            return f"Relógio simulado: {self.agora:%H:%M}"
        if acao == "resumo":
            x = self.resumo.resumo(quem, self.agora.date(), self.agora.date())
            meios = ", ".join(f"{k.value} R$ {v}" for k, v in x.recebido_por_meio.items()) or "nenhum"
            return (f"Resumo: concluídos {x.concluidos}, cancelados {x.cancelados}, pendências {x.pendencias}; "
                    f"recebido R$ {x.total_recebido} ({meios})")
        if acao == "reiniciar":
            self.reiniciar()
            return "Demonstração reiniciada"
        raise ValueError("ação desconhecida")


def criar_handler(demo: Demo, pagina: str):
    class H(BaseHTTPRequestHandler):
        def _json(self, codigo, obj):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/api/estado":
                with demo.trava:
                    return self._json(200, demo.estado())
            b = pagina.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            try:
                dados = json.loads(self.rfile.read(n) or b"{}")
                with demo.trava:
                    msg = demo.agir(self.path.rsplit("/", 1)[-1], dados)
                self._json(200, {"ok": True, "msg": msg})
            except SGBError as e:
                self._json(200, {"ok": False, "msg": f"{type(e).__name__}: {e}"})
            except (KeyError, ValueError, ArithmeticError, TypeError) as e:
                self._json(200, {"ok": False, "msg": f"Dados inválidos ({e})"})

        def log_message(self, *a):
            pass
    return H


def servir(porta=8000, dados=None, pagina=None):
    import os
    base = os.path.dirname(os.path.abspath(__file__))
    dados = dados or os.path.join(os.path.dirname(os.path.dirname(base)), "data", "dados_iniciais.json")
    with open(pagina or os.path.join(base, "web_pagina.html"), encoding="utf-8") as f:
        html = f.read()
    srv = ThreadingHTTPServer(("127.0.0.1", porta), criar_handler(Demo(dados), html))
    print(f"SGB web: http://127.0.0.1:{porta}  (Ctrl+C para sair)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
