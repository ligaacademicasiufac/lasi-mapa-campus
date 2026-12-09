#!/usr/bin/env sh
# Mapa do Campus (LASI/UFAC): prepara o ambiente Python (fora da pasta do projeto) e abre o app no navegador.
set -e
cd "$(dirname "$0")"

SLUG="lasi-mapa-campus"
VENV="$HOME/.local/share/lasi/$SLUG/venv"
# A porta vem do ambiente, do arquivo .env (se existir) ou fica 5037.
if [ -z "${PORT:-}" ] && [ -f .env ]; then
  PORT="$(sed -n 's/^PORT=[[:space:]]*//p' .env | tail -n 1 | tr -d '\r')"
fi
PORT="${PORT:-5037}"
PY="$(command -v python3 || command -v python || true)"

if [ -z "$PY" ]; then
  echo "Python 3.11 ou mais novo não encontrado. Instale pelo gerenciador de pacotes ou em python.org."
  exit 1
fi

if [ ! -x "$VENV/bin/python" ]; then
  echo "Criando o ambiente Python em $VENV ..."
  mkdir -p "$(dirname "$VENV")"
  "$PY" -m venv "$VENV"
fi

echo "Conferindo as bibliotecas ..."
"$VENV/bin/python" -m pip install --disable-pip-version-check -q -r requirements.txt

(
  sleep 3
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "http://127.0.0.1:$PORT/"
  elif command -v open >/dev/null 2>&1; then open "http://127.0.0.1:$PORT/"
  fi
) >/dev/null 2>&1 &

echo "Abrindo http://127.0.0.1:$PORT/ (Ctrl+C para parar o app)"
exec "$VENV/bin/python" app.py
