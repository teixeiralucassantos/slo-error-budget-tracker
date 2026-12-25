import pytest

from error_budget.tracker import ErrorBudgetTracker


def make_clock(start=0.0):
    state = {"now": start}

    def clock():
        return state["now"]

    def advance(seconds):
        state["now"] += seconds

    return clock, advance


def test_no_requests_means_zero_burn_rate():
    tracker = ErrorBudgetTracker(slo_target=0.999, window_seconds=3600)
    assert tracker.burn_rate() == 0.0
    assert tracker.error_budget_remaining_fraction() == 1.0


def test_all_successful_requests_consume_no_budget():
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=3600)
    for _ in range(100):
        tracker.record_request(success=True)
    assert tracker.burn_rate() == 0.0
    assert tracker.error_budget_remaining_fraction() == 1.0


def test_burn_rate_of_one_when_error_rate_equals_allowed_rate():
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=3600)  # 1% de orcamento
    for _ in range(99):
        tracker.record_request(success=True)
    tracker.record_request(success=False)  # 1 erro em 100 = 1% de erro, igual ao permitido
    assert tracker.burn_rate() == pytest.approx(1.0)


def test_burn_rate_above_one_when_error_rate_exceeds_allowed_rate():
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=3600)  # 1% permitido
    for _ in range(90):
        tracker.record_request(success=True)
    for _ in range(10):
        tracker.record_request(success=False)  # 10% de erro, 10x o permitido
    assert tracker.burn_rate() == pytest.approx(10.0)


def test_error_budget_remaining_fraction_decreases_with_errors():
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=3600)
    for _ in range(99):
        tracker.record_request(success=True)
    tracker.record_request(success=False)  # consome exatamente todo o orcamento (burn_rate=1.0)
    assert tracker.error_budget_remaining_fraction() == pytest.approx(0.0)


def test_error_budget_remaining_fraction_never_goes_negative():
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=3600)
    for _ in range(10):
        tracker.record_request(success=False)  # 100% de erro, muito acima do orcamento
    assert tracker.error_budget_remaining_fraction() == 0.0


def test_is_budget_exhausted_true_when_burn_rate_reaches_one():
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=3600)
    for _ in range(99):
        tracker.record_request(success=True)
    tracker.record_request(success=False)
    assert tracker.is_budget_exhausted() is True


def test_is_fast_burn_detects_rapid_consumption():
    tracker = ErrorBudgetTracker(slo_target=0.999, window_seconds=3600)  # 0.1% permitido
    for _ in range(80):
        tracker.record_request(success=True)
    for _ in range(20):
        tracker.record_request(success=False)  # 20% de erro, muito acima de 0.1%

    assert tracker.is_fast_burn(fast_burn_threshold=10.0) is True


def test_is_fast_burn_false_for_slow_steady_consumption():
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=3600)
    for _ in range(199):
        tracker.record_request(success=True)
    tracker.record_request(success=False)  # 0.5% de erro, abaixo do permitido de 1%

    assert tracker.is_fast_burn(fast_burn_threshold=10.0) is False


def test_old_requests_outside_window_are_excluded():
    clock, advance = make_clock()
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=60, clock=clock)
    tracker.record_request(success=False)

    advance(61)  # saiu da janela
    for _ in range(10):
        tracker.record_request(success=True)

    assert tracker.observed_error_rate() == 0.0  # o erro antigo nao conta mais


def test_request_count_reflects_window_contents():
    clock, advance = make_clock()
    tracker = ErrorBudgetTracker(slo_target=0.99, window_seconds=60, clock=clock)
    tracker.record_request(success=True)
    advance(61)
    tracker.record_request(success=True)
    assert tracker.request_count() == 1


def test_invalid_slo_target_raises():
    with pytest.raises(ValueError):
        ErrorBudgetTracker(slo_target=1.0, window_seconds=3600)
    with pytest.raises(ValueError):
        ErrorBudgetTracker(slo_target=0.0, window_seconds=3600)


def test_invalid_window_seconds_raises():
    with pytest.raises(ValueError):
        ErrorBudgetTracker(slo_target=0.99, window_seconds=0)
