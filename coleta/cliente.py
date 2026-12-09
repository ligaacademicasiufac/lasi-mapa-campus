"""Cliente HTTP educado para os coletores.

Regras (brief do projeto e políticas dos serviços):
- User-Agent que identifica o projeto;
- timeout em toda requisição;
- no máximo 1 requisição por segundo para hosts da UFAC (e um intervalo mínimo para os demais);
- respeita o robots.txt de cada host (urllib.robotparser); se o robots.txt não responde por erro do
  servidor, considera tudo bloqueado, como manda a RFC 9309;
- guarda as respostas em cache no disco para não baixar de novo a mesma coisa.
"""
import hashlib
import threading
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlsplit

import requests

USER_AGENT = 'LASI-UFAC-MVP/1.0 (+https://github.com/ligaacademicasiufac)'
INTERVALO_UFAC = 1.1      # segundos entre requisições para *.ufac.br
INTERVALO_OUTROS = 1.0


class ErroColeta(Exception):
    """Falha de coleta com mensagem em português para o registro."""


class BloqueadoPeloRobots(ErroColeta):
    pass


class Cliente:
    def __init__(self, pasta_cache=None, validade_cache_h=12, timeout=40, sessao=None):
        self.pasta_cache = Path(pasta_cache) if pasta_cache else None
        self.validade = validade_cache_h * 3600
        self.timeout = timeout
        self.sessao = sessao or requests.Session()
        self.sessao.headers['User-Agent'] = USER_AGENT
        self._robots = {}
        self._ultimo = {}
        self._trava = threading.Lock()

    # ------------------------------------------------------------ robots.txt
    def permitido(self, url):
        partes = urlsplit(url)
        base = '%s://%s' % (partes.scheme, partes.netloc)
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                self._esperar(partes.netloc)
                r = self.sessao.get(base + '/robots.txt', timeout=self.timeout)
                if r.status_code >= 500:
                    rp.disallow_all = True
                elif r.status_code >= 400:
                    rp.allow_all = True
                else:
                    rp.parse(r.text.splitlines())
            except requests.RequestException:
                rp.disallow_all = True
            self._robots[base] = rp
        return self._robots[base].can_fetch(USER_AGENT, url)

    # ------------------------------------------------------------ ritmo
    def _esperar(self, host):
        intervalo = INTERVALO_UFAC if host.endswith('ufac.br') else INTERVALO_OUTROS
        with self._trava:
            agora = time.monotonic()
            falta = self._ultimo.get(host, 0) + intervalo - agora
            if falta > 0:
                time.sleep(falta)
            self._ultimo[host] = time.monotonic()

    # ------------------------------------------------------------ cache
    def _arquivo_cache(self, chave):
        if not self.pasta_cache:
            return None
        self.pasta_cache.mkdir(parents=True, exist_ok=True)
        return self.pasta_cache / hashlib.sha1(chave.encode('utf-8')).hexdigest()

    def _ler_cache(self, chave):
        arq = self._arquivo_cache(chave)
        if arq and arq.is_file() and time.time() - arq.stat().st_mtime < self.validade:
            return arq.read_bytes()
        return None

    def _gravar_cache(self, chave, conteudo):
        arq = self._arquivo_cache(chave)
        if arq:
            arq.write_bytes(conteudo)

    # ------------------------------------------------------------ requisições
    def baixar(self, url, usar_cache=True, timeout=None, checar_robots=True):
        """GET. Devolve os bytes. Erros viram ErroColeta."""
        if usar_cache:
            em_cache = self._ler_cache(url)
            if em_cache is not None:
                return em_cache
        if checar_robots and not self.permitido(url):
            raise BloqueadoPeloRobots('O robots.txt de %s não permite coleta automática deste endereço.' % urlsplit(url).netloc)
        self._esperar(urlsplit(url).netloc)
        try:
            r = self.sessao.get(url, timeout=timeout or self.timeout)
        except requests.RequestException as erro:
            raise ErroColeta('Sem resposta de %s (%s).' % (url, erro.__class__.__name__)) from erro
        if r.status_code != 200:
            raise ErroColeta('%s respondeu HTTP %d.' % (url, r.status_code))
        if usar_cache:
            self._gravar_cache(url, r.content)
        return r.content

    def texto(self, url, **kw):
        conteudo = self.baixar(url, **kw)
        return conteudo.decode('utf-8', errors='replace')

    def postar(self, url, dados, timeout=None, checar_robots=True):
        """POST de formulário (Overpass). Sem cache aqui: quem chama decide."""
        if checar_robots and not self.permitido(url):
            raise BloqueadoPeloRobots('O robots.txt de %s não permite este endereço.' % urlsplit(url).netloc)
        self._esperar(urlsplit(url).netloc)
        try:
            r = self.sessao.post(url, data=dados, timeout=timeout or self.timeout)
        except requests.RequestException as erro:
            raise ErroColeta('Sem resposta de %s (%s).' % (url, erro.__class__.__name__)) from erro
        return r
