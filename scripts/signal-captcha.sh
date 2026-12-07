#!/usr/bin/env bash
# Löst die Signal-Sperre "429 Rate Limit" (challenge_tokens) für die Absendernummer von Elite.
#
# Aufruf im Projektordner (dort, wo .env und docker-compose.yml liegen):
#   ./scripts/signal-captcha.sh
#
# Das Skript fragt nach
#   1. dem Token aus der Fehlermeldung (challenge_tokens) im Log von Elite und
#   2. dem Captcha-Link: https://signalcaptchas.org/challenge/generate.html öffnen,
#      Captcha lösen, Rechtsklick auf "Open Signal" → Link kopieren (beginnt mit signalcaptcha://).
# Die Nummer kommt aus SIGNAL_NUMBER in der .env, der Port aus SIGNAL_PORT (Standard 8087).
set -euo pipefail

ENV_FILE="${ENV_FILE:-.env}"
SIGNAL_PORT="${SIGNAL_PORT:-8087}"
SIGNAL_HOST="${SIGNAL_HOST:-127.0.0.1}"

if [[ -z "${SIGNAL_NUMBER:-}" ]]; then
  if [[ ! -f "$ENV_FILE" ]]; then
    echo "Keine $ENV_FILE gefunden. Bitte im Projektordner aufrufen oder SIGNAL_NUMBER setzen." >&2
    exit 1
  fi
  SIGNAL_NUMBER="$(grep -E '^[[:space:]]*SIGNAL_NUMBER=' "$ENV_FILE" | tail -n1 | cut -d= -f2- | tr -d " \t\r\"'")"
fi
if [[ -z "$SIGNAL_NUMBER" ]]; then
  echo "SIGNAL_NUMBER ist in $ENV_FILE leer." >&2
  exit 1
fi

echo "Absendernummer: $SIGNAL_NUMBER"
read -r -p "Token (challenge_tokens aus der Fehlermeldung): " TOKEN
read -r -p "Captcha-Link (signalcaptcha://...): " CAPTCHA

# Leerzeichen, Umbrüche und Anführungszeichen entfernen, die beim Kopieren mitkommen
TOKEN="$(printf '%s' "$TOKEN" | tr -d " \t\r\n\"'[]")"
CAPTCHA="$(printf '%s' "$CAPTCHA" | tr -d " \t\r\n\"'")"

if [[ -z "$TOKEN" || -z "$CAPTCHA" ]]; then
  echo "Token und Captcha-Link dürfen nicht leer sein." >&2
  exit 1
fi
if [[ "$CAPTCHA" != signalcaptcha://* ]]; then
  echo "Hinweis: Der Captcha-Link beginnt normalerweise mit signalcaptcha://" >&2
fi

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
printf '{"challenge_token":"%s","captcha":"%s"}\n' "$TOKEN" "$CAPTCHA" > "$TMP"

NUMBER_ENC="${SIGNAL_NUMBER//+/%2B}"
URL="http://${SIGNAL_HOST}:${SIGNAL_PORT}/v1/accounts/${NUMBER_ENC}/rate-limit-challenge"
echo "Sende an $URL ..."
STATUS="$(curl -sS -o /dev/stderr -w '%{http_code}' -X POST -H 'Content-Type: application/json' --data @"$TMP" "$URL")"
echo
echo "HTTP $STATUS"
case "$STATUS" in
  2??) echo "Erledigt. Der nächste Versand aus Elite sollte wieder klappen." ;;
  428) echo "Signal will eine weitere Prüfung. Am Handy mit dieser Nummer in der Signal-App eine Nachricht senden und die dort angezeigte Verifizierung lösen, oder bis zu 24 h ohne weitere Versuche warten." >&2; exit 1 ;;
  *)   echo "Fehlgeschlagen. Läuft der Signal-Container (docker compose --profile signal ps)?" >&2; exit 1 ;;
esac
