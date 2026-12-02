"""Gera os diagramas de classes UML (docs/diagrama_classes_dominio.png e diagrama_classes_servicos.png).
Requer Graphviz (comando `dot`). Uso: python docs/gerar_diagramas.py"""
import os
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))


def cls(nome, attrs=(), metodos=(), estereotipo=None, cor="#FFFFFF"):
    esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # noqa: E731
    topo = (f'<TR><TD BGCOLOR="{cor}"><FONT POINT-SIZE="11">«{estereotipo}»</FONT><BR/><B>{nome}</B></TD></TR>'
            if estereotipo else f'<TR><TD BGCOLOR="{cor}"><B>{nome}</B></TD></TR>')
    a = "<BR ALIGN=\"LEFT\"/>".join(esc(x) for x in attrs) + ("<BR ALIGN=\"LEFT\"/>" if attrs else "")
    m = "<BR ALIGN=\"LEFT\"/>".join(esc(x) for x in metodos) + ("<BR ALIGN=\"LEFT\"/>" if metodos else "")
    return (f'{nome} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4">{topo}'
            f'<HR/><TR><TD ALIGN="LEFT">{a or " "}</TD></TR><HR/><TR><TD ALIGN="LEFT">{m or " "}</TD></TR></TABLE>>];')


CAB = ('digraph G { rankdir=BT; node [shape=plaintext fontname="Helvetica" fontsize=12]; '
       'edge [fontname="Helvetica" fontsize=11]; nodesep=0.45; ranksep=0.6;')
HERANCA = '[arrowhead=empty]'


def g(*partes):
    return CAB + "\n".join(partes) + "}"


USUARIO = cls("Usuario", ["#id: str", "-nome: str", "-login: str", "+ativo: bool"],
              ["+perfil(): str {abstract}", "+permissoes(): frozenset {abstract}", "+pode(acao): bool",
               "+definir_senha(senha)", "+verificar_senha(senha): bool"], "abstract", "#E8EEF7")
BARBEIRO = cls("Barbeiro", ["-servicos_habilitados: set"], ["+habilitar(servico_id)", "+executa(servico_id): bool"])
CLIENTE = cls("Cliente", ["+id: str", "-nome: str", "-telefone: str"], ["+__eq__()", "+__str__()", "+__repr__()"])
SERVICO = cls("Servico", ["+id: str", "-nome: str", "-preco: Decimal", "-duracao_min: int", "-duracao_max: int",
                          "+ativo: bool"], ["+definir_duracao(min, max)", "+duracao_valida(min): bool", "+inativar()"])

d1 = g(USUARIO,
       cls("Administrador", [], ["+permissoes(): todas as Acao"]),
       cls("Atendente", [], ["+permissoes(): reservas, fila,", "recebimentos"]),
       BARBEIRO,
       cls("Disponibilidade", ["-dias", "-abertura: time", "-fechamento: time", "-pausas", "-bloqueios"],
           ["+comporta(intervalo): bool", "+motivo_indisponibilidade(intervalo)"]),
       "Administrador -> Usuario " + HERANCA + "; Atendente -> Usuario " + HERANCA + "; Barbeiro -> Usuario " + HERANCA + ";",
       'Disponibilidade -> Barbeiro [arrowhead=none arrowtail=diamond dir=both headlabel="1" taillabel="1" labeldistance=2];')

d2 = g(cls("Atendimento", ["+id: str", "-estado: EstadoAtendimento", "+origem: Origem", "-preco: Decimal",
                           "-desconto: Decimal", "+inicio_real: datetime", "+fim_real: datetime"],
           ["+confirmar_chegada()", "+iniciar(agora)", "+concluir(agora)", "+cancelar(motivo)",
            "+reprogramar(...)", "+aplicar_desconto(valor)", "+registrar_recebimento(...)",
            "+corrigir_recebimento(...)", "+saldo(): Decimal", "+situacao_financeira()"], None, "#FFF6E0"),
       cls("Recebimento", ["+id: str", "-valor: Decimal", "+meio: MeioPagamento", "+data: datetime",
                           "+responsavel_id: str", "-correcoes: list"], ["+corrigir(novo, motivo, ...)"]),
       cls("Intervalo", ["+inicio: datetime", "+fim: datetime"],
           ["+sobrepoe(outro): bool", "+contem(outro): bool", "+__len__(): int"], "value object"),
       cls("Barbeiro", [], [], None),
       CLIENTE, SERVICO,
       'Recebimento -> Atendimento [arrowhead=none arrowtail=diamond dir=both taillabel="0..*" headlabel="1"];',
       'Atendimento -> Barbeiro [arrowhead=vee label=" atendido por"];',
       'Atendimento -> Cliente [arrowhead=vee];',
       'Atendimento -> Servico [arrowhead=vee];',
       'Atendimento -> Intervalo [arrowhead=vee label=" previsto"];')

d3 = g(cls("FilaPresencial", ["-entradas: list", "-decisoes: list"],
           ["+adicionar(entrada)", "+reordenar(id, pos, motivo, ...)", "+primeiro()", "+__len__()", "+__iter__()",
            "+__contains__()"], None, "#FFF6E0"),
       cls("EntradaFila", ["+id: str", "+chegada: datetime"]),
       cls("DecisaoFila", ["+quando", "+responsavel_id", "+motivo", "+posicao_anterior", "+posicao_nova"], [],
           "frozen"),
       CLIENTE, SERVICO, cls("Barbeiro", [], [], None),
       'EntradaFila -> FilaPresencial [arrowhead=none arrowtail=odiamond dir=both taillabel="0..*"];',
       'DecisaoFila -> FilaPresencial [arrowhead=none arrowtail=diamond dir=both taillabel="0..*"];',
       'EntradaFila -> Cliente [arrowhead=vee]; EntradaFila -> Servico [arrowhead=vee]; '
       'EntradaFila -> Barbeiro [arrowhead=vee headlabel="0..1" style=dashed];')

d4 = g("rankdir=LR;", cls("ServicoBase", ["#repo: Repositorio", "#relogio: callable"],
           ["#_exigir(usuario, acao)", "#_auditar(...)"], "abstract", "#E8EEF7"),
       cls("AgendaService", [], ["+reservar(...)", "+remarcar(...)", "+cancelar(...)",
                                 "+cancelar_por_ausencia(...)", "+confirmar_chegada(...)", "+iniciar(...)",
                                 "+concluir(...)", "+conflitos(...)", "+horarios_livres(...)",
                                 "+impactos_de_atraso()"]),
       cls("FilaService", [], ["+chegar(...)", "+consultar(entrada_id)", "+encaixar(...)", "+reordenar(...)",
                               "+desistir(...)"]),
       cls("PagamentoService", [], ["+aplicar_desconto(...)", "+receber(...)", "+corrigir(...)"]),
       cls("ResumoService", [], ["+resumo(usuario, inicio, fim)"]),
       cls("CatalogoService", [], ["+cadastrar_servico(...)", "+alterar_servico(...)", "+inativar_servico(...)",
                                   "+adicionar_pausa(...)", "+adicionar_bloqueio(...)"]),
       cls("AcessoService", [], ["+autenticar(login, senha)", "+criar_usuario(...)", "+alterar_acesso(...)"]),
       "".join(f"{s} -> ServicoBase {HERANCA}; " for s in ("AgendaService", "FilaService", "PagamentoService",
                                                            "ResumoService", "CatalogoService", "AcessoService")),
       'FilaService -> AgendaService [arrowhead=vee label=" usa"];')

d5 = g(cls("Repositorio", [], ["+salvar(colecao, obj)", "+obter(colecao, id)", "+listar(colecao)",
                               "+remover(colecao, id)", "+proximo_id(prefixo)", "+registrar_historico(r)",
                               "+confirmar()", "+fila: FilaPresencial"], "abstract", "#E8EEF7"),
       cls("RepositorioMemoria", ["-_dados: dict"], ["(implementa todos os métodos)"]),
       cls("RepositorioJSON", ["+caminho: str"], ["+confirmar(): grava JSON atômico", "-_carregar()"]),
       cls("RegistroHistorico", ["+quando", "+usuario_id", "+entidade", "+acao", "+anterior", "+novo", "+motivo"],
           [], "frozen"),
       cls("ServicoBase", [], [], "abstract", "#E8EEF7"),
       "RepositorioMemoria -> Repositorio " + HERANCA + "; RepositorioJSON -> RepositorioMemoria " + HERANCA + ";",
       'ServicoBase -> Repositorio [arrowhead=vee style=dashed label=" usa"];',
       'Repositorio -> RegistroHistorico [arrowhead=vee label=" histórico 0..*"];')

for nome, dot in (("diagrama_01_usuarios", d1), ("diagrama_02_atendimento", d2), ("diagrama_03_fila", d3),
                  ("diagrama_04_servicos", d4), ("diagrama_05_persistencia", d5)):
    caminho = os.path.join(AQUI, nome)
    with open(caminho + ".dot", "w", encoding="utf-8") as f:
        f.write(dot)
    subprocess.run(["dot", "-Tpng", "-Gdpi=150", caminho + ".dot", "-o", caminho + ".png"], check=True)
    os.remove(caminho + ".dot")
    print("gerado", caminho + ".png")
