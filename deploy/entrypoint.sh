#!/bin/sh
# Primeira subida com volume vazio: copia o extrato público e o banco vazio que vêm com o MVP.
set -e
if [ ! -f /app/data/osm_campus.json ]; then
  echo "Volume de dados vazio: copiando o extrato inicial do MVP."
  cp -a /app/semente/. /app/data/
fi
python gerenciar.py migrar
exec "$@"
