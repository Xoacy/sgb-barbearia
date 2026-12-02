# SGB – Sistema de Agendamento e Gestão para Barbearia

Projeto integrador (Análise e Engenharia de Sistemas + Algoritmos e Programação Avançada) – UniBalsas.
Sistema para a **Barbearia do Filho** (Balsas – MA): agenda por profissional integrada à fila presencial,
prevenção de conflitos de horário, recebimentos (dinheiro, PIX e cartão) e resumo gerencial.

## Integrantes

| Integrante | Registro acadêmico |
|---|---|
| Joacy Arruda | 25.1.08341 |
| Kawê Victor Lima de Oliveira | 26.1.16277 |
| Luiz Fernando Carvalho da Costa | 26.1.13589 |
| Matheus Gonçalves | 26.1.19115 |

## Requisitos

- Python 3.10 ou superior. O sistema usa apenas a biblioteca padrão (nenhuma dependência para executar).
- Opcional: `pytest` (`pip install pytest`) e Graphviz (`dot`) para regenerar os diagramas.

## Instalação e execução

```bash
git clone https://github.com/Xoacy/sgb-barbearia
cd sgb
pip install -e .                            # opcional; ou use PYTHONPATH=src
python scripts/seed.py                      # cria data/sgb.json (carga inicial)
python -m sgb demo                          # fluxo central: reserva, conflito, encaixe, pagamento, resumo
python -m sgb agenda --dia 2026-12-01       # agenda do dia
python -m sgb resumo --senha admin123       # resumo gerencial (proprietário)
python -m sgb web                           # interface web de demonstração: http://127.0.0.1:8000
```

Sem `pip install -e .`, use `PYTHONPATH=src python -m sgb demo` (Linux/macOS) ou
`$env:PYTHONPATH="src"; python -m sgb demo` (PowerShell).

Usuários da carga inicial (apenas demonstração): `francisco/admin123` (proprietário), `atendente/atende123`,
`barbeiro1/barba123`, `barbeiro2/barba456`.

## Testes automatizados

```bash
python -m unittest discover -s tests -t . -v     # unittest, sem dependências
python -m pytest                                   # alternativa com pytest
```

A suíte tem **146 testes** (todos passam) e cobre regras de negócio, pilares da POO, persistência, perfis de
acesso e 100 pares de reservas concorrentes para o mesmo intervalo (RNF05). Cobertura de linhas do núcleo (models, services e persistence): 99%; a interface (cli e web) é de demonstração.

## Estrutura

```
src/sgb/
  models/        classes de domínio (Usuario e perfis, Atendimento, Recebimento, Fila, Intervalo...)
  services/      regras de negócio (agenda, fila, financeiro, resumo, catálogo, acesso)
  persistence/   Repositorio (abstrato), RepositorioMemoria, RepositorioJSON, carga inicial
  cli.py         interface de linha de comando
  web.py         interface web de demonstração (http.server, relógio simulado)
tests/           test_models.py, test_services.py, test_persistence.py
data/            dados_iniciais.json (carga inicial); sgb.json é gerado
scripts/seed.py  cria o banco inicial
docs/            diagramas UML, rastreabilidade e alterações justificadas
```

## Pilares de POO (onde ver)

- **Encapsulamento:** `@property` com validação em `Cliente`, `Servico`, `Usuario`, `Recebimento`, `Disponibilidade`.
- **Herança:** `Administrador`, `Atendente` e `Barbeiro` herdam de `Usuario`; `RepositorioJSON` herda de `RepositorioMemoria`; os serviços herdam de `ServicoBase`.
- **Polimorfismo:** cada perfil sobrescreve `permissoes`; os repositórios são intercambiáveis.
- **Abstração:** `Usuario` e `Repositorio` são classes abstratas (`ABC`).
- **Métodos especiais:** `__eq__`, `__hash__`, `__str__`, `__repr__` (`Cliente`, `Usuario`, `Servico`), `__len__` (`Intervalo`, `FilaPresencial`), `__iter__` e `__contains__` (`FilaPresencial`).
- **Relacionamentos:** composição (`Atendimento` ◆ `Recebimento`; `Barbeiro` ◆ `Disponibilidade`), agregação (`FilaPresencial` ◇ `EntradaFila`), associação (`Atendimento` → `Cliente`, `Barbeiro`, `Servico`), herança.

## Documentação

- `docs/diagrama_01_usuarios.png … diagrama_05_persistencia.png` e `(ver acima)` (UML; gerados por `docs/gerar_diagramas.py`)
- `docs/RASTREABILIDADE.md`: requisito → classe/método → teste
- `docs/ALTERACOES_JUSTIFICADAS.md`: diferenças em relação ao PRD/SRS
- Documento Formal de Requisitos do SGB (v2.1, PDF): requisitos e diagrama de classes (TED 03)
