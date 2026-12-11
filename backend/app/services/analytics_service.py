"""Бизнес-логика аналитики расходов за произвольный период (FR-05).

Подписка — это регулярный платеж: первое списание происходит в start_date,
последующие — через неделю/месяц/год (по полю period). Аналитика считает
сумму всех списаний активных подписок, попавших в диапазон
[date_from, date_to] (границы включаются).
"""
import calendar
from datetime import date, timedelta


class InvalidDateRangeError(Exception):
    """Некорректный диапазон дат (FR-05 -> 400)."""


def add_months(d: date, months: int) -> date:
    """Сдвиг даты на months месяцев с "прилипанием" к концу короткого месяца
    (31 января + 1 месяц -> 28/29 февраля)."""
    total = d.month - 1 + months
    year = d.year + total // 12
    month = total % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def billing_date(start_date: date, period: str, index: int) -> date:
    """Дата index-го списания (0 -> start_date), привязанная к стартовой дате.

    Именно привязка к start_date, а не последовательный сдвиг, не дает
    «уползать» дате после короткого месяца: 31.01 -> 28.02 -> 31.03.
    """
    if period == "week":
        return start_date + timedelta(weeks=index)
    if period == "month":
        return add_months(start_date, index)
    if period == "year":
        return add_months(start_date, 12 * index)
    raise ValueError(f"Unknown period: {period}")


def next_billing_date(current: date, period: str) -> date:
    """Дата следующего списания для заданной периодичности."""
    return billing_date(current, period, 1)


def count_charges_in_range(start_date: date, period: str, date_from: date, date_to: date) -> int:
    """Количество списаний подписки, попадающих в диапазон [date_from, date_to]."""
    if date_from > date_to:
        raise InvalidDateRangeError("date_from must not be greater than date_to")
    charges = 0
    index = 0
    billing = billing_date(start_date, period, index)
    while billing <= date_to:
        if billing >= date_from:
            charges += 1
        index += 1
        billing = billing_date(start_date, period, index)
    return charges


def calculate_expenses(subscriptions: list[dict], date_from: date, date_to: date) -> float:
    """Сумма списаний активных подписок за период [date_from, date_to] (FR-05).

    Подписки в статусах paused и deleted в расчете не участвуют.
    """
    if date_from > date_to:
        raise InvalidDateRangeError("date_from must not be greater than date_to")
    total = 0.0
    for subscription in subscriptions:
        if subscription["status"] != "active":
            continue
        start = subscription["start_date"]
        charges = count_charges_in_range(start, subscription["period"], date_from, date_to)
        total += subscription["amount"] * charges
    return round(total, 2)
