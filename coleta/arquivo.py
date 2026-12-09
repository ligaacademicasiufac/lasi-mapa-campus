"""Leitura e gravação dos arquivos JSON da pasta data/."""
import json
import os
from pathlib import Path


def gravar_json(caminho, dados):
    """Grava num arquivo temporário e troca no fim, para o app nunca ler um JSON pela metade."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(caminho.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dados, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, caminho)


def ler_json(caminho, padrao=None):
    try:
        return json.loads(Path(caminho).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return padrao
