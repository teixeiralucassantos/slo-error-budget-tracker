# SLO Error Budget Tracker

Rastreia o orcamento de erro de um SLO (Service Level Objective) dentro
de uma janela deslizante, calculando a taxa de consumo ("burn rate")
desse orcamento — a tecnica de alerta de SRE descrita no livro do
Google SRE para alertar antes que o SLO seja efetivamente violado.

## Funcionalidades

- `record_request(success)`: registra o resultado de uma requisicao
  dentro da janela deslizante configurada.
- `burn_rate()`: razao entre a taxa de erro observada e a taxa de erro
  maxima permitida pelo SLO (1.0 = consumindo exatamente no ritmo
  sustentavel; 10.0 = consumindo 10x mais rapido).
- `error_budget_remaining_fraction()`: fracao do orcamento ainda
  disponivel, de 0.0 (esgotado) a 1.0 (intacto).
- `is_budget_exhausted()` / `is_fast_burn(limiar)`: sinalizadores
  prontos para alertas — orcamento totalmente consumido, ou consumo
  rapido o suficiente para um alerta critico imediato.

## Problema resolvido

Um SLO de 99.9% de disponibilidade permite que 0.1% das requisicoes
falhem na janela — esse e o "orcamento de erro". Alertar apenas quando
o SLO ja foi violado no agregado da janela e tarde demais: se a janela
e de 30 dias, pode-se descobrir o problema apenas no dia 30. O conceito
de "burn rate" (taxa de queima) resolve isso detectando que o orcamento
esta sendo consumido MAIS RAPIDO do que o sustentavel MUITO antes da
janela inteira acabar — por exemplo, um burn rate de 10x significa que,
nesse ritmo, o orcamento de 30 dias se esgotaria em apenas 3 dias,
justificando um alerta critico mesmo que o SLO agregado ainda pareca
saudavel.

## Arquitetura

- `src/error_budget/tracker.py` — `ErrorBudgetTracker`: mantem uma
  `deque` de `(timestamp, sucesso)` podada a cada operacao; `burn_rate()`
  divide a taxa de erro observada pela taxa maxima permitida
  (`1 - slo_target`), usando `math.isclose` para evitar falsos negativos
  por imprecisao de ponto flutuante exatamente no limiar de 1.0.

## Instalacao

```powershell
pip install -r requirements.txt
```

## Uso

```python
from error_budget.tracker import ErrorBudgetTracker
import time

tracker = ErrorBudgetTracker(slo_target=0.999, window_seconds=86400 * 30, clock=time.time)

# a cada requisicao:
tracker.record_request(success=requisicao_teve_sucesso)

if tracker.is_fast_burn(fast_burn_threshold=10.0):
    disparar_alerta_critico_de_queima_rapida_de_orcamento()
```

## Testes

```powershell
pytest -v
```

13 testes cobrindo ausencia de consumo sem erros, burn rate exatamente
1.0 no limiar do orcamento, burn rate acima de 1.0 com erro excessivo,
orcamento restante nunca negativo, deteccao de queima rapida vs. consumo
lento e sustentavel, exclusao de requisicoes fora da janela e validacao
dos parametros do construtor.

## Limitacoes conhecidas

- Usa uma unica janela de observacao; alertas de burn rate de producao
  tipicamente combinam DUAS janelas (uma curta e uma longa) para reduzir
  falsos positivos de picos breves, o que este tracker nao implementa
  diretamente (pode ser composto criando duas instancias com janelas
  diferentes).
- Estado mantido em memoria de processo unico.

## Licenca

MIT
