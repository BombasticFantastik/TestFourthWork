#!/usr/bin/env bash
# Смоук-тесты Subscription Manager API через curl.
#
# Сервер должен быть запущен заранее, например:
#   ./scripts/run_dev.sh
#
# Запуск:
#   ./scripts/smoke.sh
#   BASE_URL=http://127.0.0.1:8000/api/v1 ./scripts/smoke.sh
#
# Скрипт использует уникальный email, поэтому его можно запускать повторно
# без перезапуска сервера.
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8000/api/v1}"
ROOT_URL="${BASE_URL%/api/v1}"
EMAIL="${SMOKE_EMAIL:-smoke-$(date +%s)-$$@test.com}"
PASSWORD="${SMOKE_PASSWORD:-password123}"

PASS=0
FAIL=0
RESPONSE_BODY=""
RESPONSE_CODE=""

pass() {
    printf 'PASS  %s\n' "$1"
    PASS=$((PASS + 1))
}

fail() {
    printf 'FAIL  %s\n' "$1"
    FAIL=$((FAIL + 1))
}

request() {
    local method="$1"
    local path="$2"
    local body="${3:-}"
    local token="${4:-}"
    local args=(-sS -X "$method" "$BASE_URL$path" -H 'Content-Type: application/json')

    if [[ -n "$token" ]]; then
        args+=(-H "Authorization: Bearer $token")
    fi
    if [[ -n "$body" ]]; then
        args+=(-d "$body")
    fi

    local response
    response=$(curl "${args[@]}" -w $'\n%{http_code}')
    RESPONSE_BODY="${response%$'\n'*}"
    RESPONSE_CODE="${response##*$'\n'}"
}

expect_code() {
    local name="$1"
    local expected="$2"
    if [[ "$RESPONSE_CODE" == "$expected" ]]; then
        pass "$name (HTTP $expected)"
    else
        fail "$name: ожидался HTTP $expected, получен $RESPONSE_CODE; body=$RESPONSE_BODY"
    fi
}

json_field() {
    python3 -c 'import json,sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1" <<<"$RESPONSE_BODY"
}

expect_number() {
    local name="$1"
    local actual="$2"
    local expected="$3"
    if python3 -c 'import sys; raise SystemExit(0 if float(sys.argv[1]) == float(sys.argv[2]) else 1)' "$actual" "$expected"; then
        pass "$name = $expected"
    else
        fail "$name: ожидалось $expected, получено $actual"
    fi
}

if ! curl -sS --fail "$ROOT_URL/openapi.json" >/dev/null; then
    printf 'Сервер недоступен: %s\nСначала запустите ./scripts/run_dev.sh\n' "$ROOT_URL"
    exit 1
fi

printf 'Смоук-тесты: %s\n\n' "$BASE_URL"

request POST /auth/register "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"
expect_code "Регистрация" 201

request POST /auth/login "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"
expect_code "Авторизация" 200
TOKEN=$(json_field access_token)
if [[ -n "$TOKEN" ]]; then
    pass "Получен JWT"
else
    fail "JWT не получен"
fi

request POST /subscriptions \
    '{"title":"Spotify","amount":100.0,"period":"week","start_date":"2026-01-01"}' "$TOKEN"
expect_code "Создание week-подписки" 201

request POST /subscriptions \
    '{"title":"Netflix","amount":300.0,"period":"month","start_date":"2026-01-01"}' "$TOKEN"
expect_code "Создание month-подписки" 201

request GET "/analytics/expenses?date_from=2026-01-01&date_to=2026-01-31" "" "$TOKEN"
expect_code "Аналитика за январь" 200
expect_number "total_expenses" "$(json_field total_expenses)" "800.0"

request POST /subscriptions \
    '{"title":"X","amount":10.0,"period":"day"}' "$TOKEN"
expect_code "Неверный period" 400

request GET "/analytics/expenses?date_from=2026-02-01&date_to=2026-01-01" "" "$TOKEN"
expect_code "Неверный диапазон дат" 400

request GET /subscriptions
expect_code "Доступ без токена" 401

request POST /auth/logout "" "$TOKEN"
expect_code "Logout" 200

request GET /auth/me "" "$TOKEN"
expect_code "Отозванный токен" 401
if [[ "$(json_field detail)" == "Token revoked" ]]; then
    pass "Причина 401 = Token revoked"
else
    fail "Ожидался detail=Token revoked, получен: $RESPONSE_BODY"
fi

printf '\nИтого: %d passed, %d failed\n' "$PASS" "$FAIL"
[[ "$FAIL" -eq 0 ]]
