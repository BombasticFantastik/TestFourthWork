"""Юнит-тесты бизнес-логики аналитики за период (FR-05)."""
from datetime import date

import pytest

from app.services import analytics_service

pytestmark = pytest.mark.unit


def _sub(amount: float, period: str, start: date, status: str = "active") -> dict:
    return {"amount": amount, "period": period, "start_date": start, "status": status}


def test_calculate_expenses_empty_list_returns_zero():
    total = analytics_service.calculate_expenses([], date(2026, 1, 1), date(2026, 1, 31))

    assert total == 0.0


def test_calculate_expenses_counts_only_active_subscriptions():
    subs = [
        _sub(10.0, "month", date(2026, 1, 1), status="active"),
        _sub(50.0, "month", date(2026, 1, 1), status="deleted"),  # не учитывается
        _sub(70.0, "month", date(2026, 1, 1), status="paused"),  # не учитывается
    ]

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 1, 31))

    assert total == 10.0


def test_calculate_expenses_skips_paused_and_continues_with_active():
    # paused стоит первым: mutation-тест continue -> break должен быть убит
    subs = [
        _sub(70.0, "month", date(2026, 1, 1), status="paused"),
        _sub(10.0, "month", date(2026, 1, 1), status="active"),
    ]

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 1, 31))

    assert total == 10.0


def test_week_subscription_two_charges_in_two_weeks():
    subs = [_sub(100.0, "week", date(2026, 1, 1))]  # списания: 1 и 8 января

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 1, 14))

    assert total == 200.0


def test_month_subscription_charges_in_full_year():
    subs = [_sub(300.0, "month", date(2026, 1, 1))]  # 12 списаний за год

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 12, 31))

    assert total == 3600.0


def test_year_subscription_single_charge_in_range():
    subs = [_sub(1200.0, "year", date(2025, 6, 15))]  # в 2026 списание только 15 июня

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 12, 31))

    assert total == 1200.0


def test_charges_before_period_are_not_counted():
    subs = [_sub(100.0, "month", date(2026, 1, 1))]  # списания 1 числа каждого месяца

    total = analytics_service.calculate_expenses(subs, date(2026, 6, 2), date(2026, 6, 30))

    assert total == 0.0  # списание 1 июня не входит в диапазон


def test_month_end_clamping_jan31_to_feb():
    # Привязка к start_date: 31.01, 28.02, 31.03 (а не 28.03)
    subs = [_sub(100.0, "month", date(2026, 1, 31))]

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 3, 31))

    assert total == 300.0


def test_monthly_billing_returns_to_anchor_after_short_month():
    subs = [_sub(100.0, "month", date(2026, 1, 31))]

    total = analytics_service.calculate_expenses(subs, date(2026, 3, 31), date(2026, 3, 31))

    assert total == 100.0


def test_monthly_billing_is_anchored_to_start_date():
    subs = [_sub(100.0, "month", date(2026, 1, 31))]

    total = analytics_service.calculate_expenses(subs, date(2026, 3, 29), date(2026, 3, 31))

    assert total == 100.0


def test_year_billing_keeps_leap_day_anchor():
    subs = [_sub(1200.0, "year", date(2024, 2, 29))]

    total = analytics_service.calculate_expenses(subs, date(2028, 2, 29), date(2028, 2, 29))

    assert total == 1200.0


def test_boundaries_are_inclusive():
    subs = [_sub(100.0, "week", date(2026, 1, 1))]  # списания: 1, 8, 15 января

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 8), date(2026, 1, 15))

    assert total == 200.0  # 8 и 15 января включаются


def test_equal_date_range_is_allowed_and_counts_charge():
    subs = [_sub(100.0, "month", date(2026, 1, 1))]

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 1, 1))

    assert total == 100.0


def test_count_charges_equal_date_range_counts_charge():
    charges = analytics_service.count_charges_in_range(
        date(2026, 1, 1), "month", date(2026, 1, 1), date(2026, 1, 1)
    )

    assert charges == 1


def test_count_charges_start_after_range_returns_zero():
    charges = analytics_service.count_charges_in_range(
        date(2026, 2, 1), "month", date(2026, 1, 1), date(2026, 1, 31)
    )

    assert charges == 0


def test_expenses_are_rounded_to_cents():
    # 0.104 + 0.104 = 0.208: округление до копеек дает 0.21, до тысячных — 0.208
    subs = [_sub(0.104, "month", date(2026, 1, 1)), _sub(0.104, "month", date(2026, 1, 1))]

    total = analytics_service.calculate_expenses(subs, date(2026, 1, 1), date(2026, 1, 31))

    assert total == 0.21


def test_calculate_expenses_invalid_range_raises():
    subs = [_sub(10.0, "month", date(2026, 1, 1))]

    with pytest.raises(
        analytics_service.InvalidDateRangeError,
        match="^date_from must not be greater than date_to$",
    ):
        analytics_service.calculate_expenses(subs, date(2026, 2, 1), date(2026, 1, 1))


def test_count_charges_invalid_range_raises():
    with pytest.raises(
        analytics_service.InvalidDateRangeError,
        match="^date_from must not be greater than date_to$",
    ):
        analytics_service.count_charges_in_range(
            date(2026, 1, 1), "month", date(2026, 2, 1), date(2026, 1, 1)
        )


def test_next_billing_date_unknown_period_raises():
    with pytest.raises(ValueError, match="^Unknown period: day$"):
        analytics_service.next_billing_date(date(2026, 1, 1), "day")


def test_next_billing_date_year():
    assert analytics_service.next_billing_date(date(2026, 6, 15), "year") == date(2027, 6, 15)


def test_next_billing_date_month():
    assert analytics_service.next_billing_date(date(2026, 1, 31), "month") == date(2026, 2, 28)


def test_next_billing_date_week():
    assert analytics_service.next_billing_date(date(2026, 1, 1), "week") == date(2026, 1, 8)


def test_billing_date_month_is_anchored():
    assert analytics_service.billing_date(date(2026, 1, 31), "month", 2) == date(2026, 3, 31)


def test_billing_date_year_is_anchored():
    assert analytics_service.billing_date(date(2024, 2, 29), "year", 4) == date(2028, 2, 29)


def test_billing_date_unknown_period_raises():
    with pytest.raises(ValueError, match="^Unknown period: day$"):
        analytics_service.billing_date(date(2026, 1, 1), "day", 0)
