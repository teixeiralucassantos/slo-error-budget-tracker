import math
from collections import deque
from typing import Callable, Deque, Tuple


class ErrorBudgetTracker:
    """Rastreia o orcamento de erro de um SLO (Service Level Objective)
    dentro de uma janela deslizante, e calcula a taxa de consumo
    ('burn rate') desse orcamento -- a tecnica de alerta de SRE descrita
    no livro do Google SRE: em vez de alertar so quando o SLO ja foi
    violado, alerta-se quando o orcamento de erro esta sendo consumido
    MAIS RAPIDO do que o sustentavel para o periodo, dando tempo de agir
    antes que o SLO seja efetivamente violado.

    Um SLO de 99.9% de disponibilidade permite um orcamento de erro de
    0.1% das requisicoes na janela. O 'burn rate' e a razao entre a
    taxa de erro OBSERVADA e a taxa de erro maxima permitida pelo SLO:
    burn_rate=1.0 significa consumir o orcamento exatamente no ritmo
    sustentavel para a janela inteira; burn_rate=10.0 significa consumir
    10x mais rapido que o sustentavel (o orcamento acabaria em 1/10 do
    tempo da janela) -- um sinal de alerta critico mesmo que o SLO ainda
    nao tenha sido violado no agregado.
    """

    def __init__(self, slo_target: float, window_seconds: float, clock: Callable[[], float] = None):
        if not 0.0 < slo_target < 1.0:
            raise ValueError("slo_target deve estar entre 0 e 1 (exclusivo)")
        if window_seconds <= 0:
            raise ValueError("window_seconds deve ser positivo")
        self._slo_target = slo_target
        self._allowed_error_rate = 1.0 - slo_target
        self._window_seconds = window_seconds
        self._clock = clock or (lambda: 0.0)
        self._requests: Deque[Tuple[float, bool]] = deque()  # (timestamp, success)

    def _prune(self) -> None:
        cutoff = self._clock() - self._window_seconds
        while self._requests and self._requests[0][0] < cutoff:
            self._requests.popleft()

    def record_request(self, success: bool) -> None:
        self._prune()
        self._requests.append((self._clock(), success))

    def request_count(self) -> int:
        self._prune()
        return len(self._requests)

    def observed_error_rate(self) -> float:
        self._prune()
        if not self._requests:
            return 0.0
        error_count = sum(1 for _, success in self._requests if not success)
        return error_count / len(self._requests)

    def burn_rate(self) -> float:
        """Razao entre a taxa de erro observada e a taxa de erro maxima
        permitida pelo SLO. 0.0 se nao houver requisicoes na janela
        (sem dados, sem alerta)."""
        if self.request_count() == 0:
            return 0.0
        return self.observed_error_rate() / self._allowed_error_rate

    def error_budget_remaining_fraction(self) -> float:
        """Fracao do orcamento de erro da janela ainda nao consumida,
        de 0.0 (esgotado ou excedido) a 1.0 (orcamento intacto)."""
        remaining = 1.0 - self.burn_rate()
        return max(0.0, remaining)

    def is_budget_exhausted(self) -> bool:
        burn_rate = self.burn_rate()
        return burn_rate >= 1.0 or math.isclose(burn_rate, 1.0, rel_tol=1e-9)

    def is_fast_burn(self, fast_burn_threshold: float = 10.0) -> bool:
        """Sinaliza uma queima de orcamento rapida o suficiente para
        justificar um alerta critico imediato, mesmo que o orcamento
        agregado da janela inteira ainda nao tenha sido excedido."""
        return self.burn_rate() >= fast_burn_threshold
