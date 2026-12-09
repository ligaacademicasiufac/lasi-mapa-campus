#!/usr/bin/env sh
# Mapa do Campus (LASI/UFAC) em modo demonstração (Linux ou macOS): usuários e dados de teste e troca de usuário com
# um clique. Usa data/demonstracao.db, uma cópia do banco do pacote (que nunca muda), e a pasta data/demonstracao.
# Uso: sh demonstrar.sh          (sh demonstrar.sh --novo recomeça do zero)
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

# só para este processo: modo demonstração com banco e pasta próprios, fora do Git
export AMBIENTE=demonstracao
export DB_PATH=data/demonstracao.db
export DATA_DIR=data/demonstracao
export PORT
NOVO=""
if [ "${1:-}" = "--novo" ]; then NOVO="--novo"; fi

echo "Preparando a demonstração (usuários e dados de teste) ..."
"$VENV/bin/python" gerenciar.py demo-preparar $NOVO

URL="http://127.0.0.1:$PORT/demonstracao"
(
  sleep 3
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL"
  elif command -v open >/dev/null 2>&1; then open "$URL"
  fi
) >/dev/null 2>&1 &

echo "Demonstração do Mapa do Campus em http://127.0.0.1:$PORT/ (Ctrl+C para parar)"
exec "$VENV/bin/python" app.py
