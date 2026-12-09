# Mapa do Campus (MVP 3.7 da LASI/UFAC). Construir a partir da pasta do MVP:
#   docker build -f deploy/Dockerfile -t mapa-campus .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    AMBIENTE=producao HOST=0.0.0.0 PORT=5037 TRUST_PROXY=1 DATA_DIR=/app/data

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# o extrato público que vem com o MVP vira semente: num volume vazio, o entrypoint copia na primeira vez
RUN mkdir -p /app/semente && cp -a /app/data/. /app/semente/ && rm -f /app/semente/.secret_key \
    && rm -rf /app/semente/cache /app/semente/logs /app/semente/backups /app/semente/outbox \
              /app/semente/uploads /app/semente/plantas_fundo /app/semente/acervo \
    && useradd --system --uid 10037 --home /app mapa && mkdir -p /app/data && chown -R mapa:mapa /app/data \
    && chmod +x /app/deploy/entrypoint.sh

USER mapa
VOLUME ["/app/data"]
EXPOSE 5037
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5037/saude', timeout=4).status == 200 else 1)"
ENTRYPOINT ["/app/deploy/entrypoint.sh"]
CMD ["python", "servir.py"]
