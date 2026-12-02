"""Interface de linha de comando: demonstração, agenda do dia e resumo."""
import argparse
import os
from datetime import date, datetime

from .models import Cliente, MeioPagamento
from .persistence import RepositorioJSON, RepositorioMemoria, carregar_dados_iniciais
from .services import AcessoService, AgendaService, FilaService, PagamentoService, ResumoService

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DADOS = os.path.join(RAIZ, "data", "dados_iniciais.json")
BANCO = os.path.join(RAIZ, "data", "sgb.json")


def demo(_args=None) -> None:
    """Percorre o fluxo central: reserva, conflito, encaixe, atendimento, pagamento e resumo."""
    agora = [datetime(2026, 12, 1, 8, 0)]
    repo = RepositorioMemoria()
    carregar_dados_iniciais(repo, DADOS)
    rel = lambda: agora[0]  # noqa: E731
    agenda = AgendaService(repo, rel)
    fila = FilaService(repo, agenda, rel)
    pag, resumo, acesso = PagamentoService(repo, rel), ResumoService(repo, rel), AcessoService(repo, rel)
    admin = acesso.autenticar("francisco", "admin123")
    atendente = acesso.autenticar("atendente", "atende123")
    b1, b2 = repo.obter("usuarios", "U003"), repo.obter("usuarios", "U004")
    corte, barba = repo.obter("servicos", "S001"), repo.obter("servicos", "S002")
    c = {n: Cliente(repo.proximo_id("C"), n) for n in ("Cliente A", "Cliente B", "Cliente C")}
    for cli in c.values():
        repo.salvar("clientes", cli)

    print("1) Reserva por telefone (Barbeiro 1, 08:30–09:10)")
    r1 = agenda.reservar(atendente, c["Cliente A"], b1, corte, datetime(2026, 12, 1, 8, 30), 40)
    print("  ", r1)
    print("2) Tentativa conflitante (08:45) é bloqueada:")
    try:
        agenda.reservar(atendente, c["Cliente B"], b1, corte, datetime(2026, 12, 1, 8, 45), 30)
    except Exception as e:  # noqa: BLE001
        print("  ", type(e).__name__, "-", e)
    print("3) Cliente presencial entra na fila e é encaixado com o Barbeiro 2")
    e1 = fila.chegar(atendente, c["Cliente C"], barba, b2)
    print("  ", repo.fila, "|", fila.consultar(e1.id).tipo)
    r2 = fila.encaixar(atendente, e1.id)
    print("  ", r2)
    print("4) Atendimento e pagamento parcial")
    agenda.iniciar(b2, r2.id)
    agora[0] = datetime(2026, 12, 1, 8, 25)
    agenda.concluir(b2, r2.id)
    pag.aplicar_desconto(atendente, r2.id, "5")
    pag.receber(atendente, r2.id, "10", MeioPagamento.DINHEIRO)
    print("  ", f"devido R$ {r2.valor_devido}, recebido R$ {r2.total_recebido}, saldo R$ {r2.saldo}",
          f"({r2.situacao_financeira.value})")
    pag.receber(atendente, r2.id, "10", MeioPagamento.PIX)
    print("5) Resumo do dia")
    res = resumo.resumo(admin, date(2026, 12, 1), date(2026, 12, 1))
    print("  ", f"concluídos={res.concluidos} pendências={res.pendencias} recebido=R$ {res.total_recebido}")
    print("6) Histórico:", len(repo.historico()), "registros de rastreabilidade")


def _banco() -> RepositorioJSON:
    repo = RepositorioJSON(BANCO)
    carregar_dados_iniciais(repo, DADOS)
    return repo


def agenda_cmd(args) -> None:
    repo = _banco()
    dia = date.fromisoformat(args.dia) if args.dia else date.today()
    itens = AgendaService(repo).agenda_do_dia(dia)
    print(f"Agenda de {dia:%d/%m/%Y}:" if itens else f"Sem atendimentos em {dia:%d/%m/%Y}.")
    for a in itens:
        print(" ", a)


def resumo_cmd(args) -> None:
    repo = _banco()
    admin = AcessoService(repo).autenticar(args.login, args.senha)
    ini = date.fromisoformat(args.inicio) if args.inicio else date.today()
    fim = date.fromisoformat(args.fim) if args.fim else ini
    r = ResumoService(repo).resumo(admin, ini, fim)
    print(f"Concluídos: {r.concluidos} | Cancelados: {r.cancelados} | Pendências: {r.pendencias}")
    print("Por serviço:", dict(r.por_servico))
    print("Recebido:", {m.value: str(v) for m, v in r.recebido_por_meio.items()}, "| Total:", r.total_recebido)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="sgb", description="SGB – Barbearia do Filho")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="demonstração do fluxo central (em memória)").set_defaults(f=demo)
    a = sub.add_parser("agenda", help="agenda do dia")
    a.add_argument("--dia", help="AAAA-MM-DD")
    a.set_defaults(f=agenda_cmd)
    r = sub.add_parser("resumo", help="resumo gerencial (exige login do proprietário)")
    r.add_argument("--login", default="francisco")
    r.add_argument("--senha", required=True)
    r.add_argument("--inicio")
    r.add_argument("--fim")
    r.set_defaults(f=resumo_cmd)
    w = sub.add_parser("web", help="interface web de demonstração (http://127.0.0.1:8000)")
    w.add_argument("--porta", type=int, default=8000)
    w.set_defaults(f=lambda a: __import__("sgb.web", fromlist=["servir"]).servir(a.porta))
    args = p.parse_args(argv)
    args.f(args)
