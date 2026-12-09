"""Coleta em segundo plano para o botão "Atualizar dados" da área da equipe. Uma de cada vez."""
import threading

import coletar
import config


class Coleta:
    def __init__(self, pasta, ao_terminar):
        self.pasta = pasta
        self.ao_terminar = ao_terminar
        self._trava = threading.Lock()
        self._thread = None
        self.estado = {'rodando': False, 'linhas': [], 'inicio': None, 'fim': None, 'resultado': None, 'partes': []}

    def rodando(self):
        return bool(self._thread and self._thread.is_alive())

    def iniciar(self, partes):
        with self._trava:
            if self.rodando():
                return False
            self.estado = {'rodando': True, 'linhas': [], 'inicio': config.agora().isoformat(timespec='seconds'),
                           'fim': None, 'resultado': None, 'partes': list(partes)}
            self._thread = threading.Thread(target=self._rodar, args=(tuple(partes),), name='coleta-mapa', daemon=True)
            self._thread.start()
            return True

    def _linha(self, texto):
        with self._trava:
            self.estado['linhas'].append(texto)
            del self.estado['linhas'][:-300]

    def _rodar(self, partes):
        try:
            resultado = coletar.executar(partes, pasta=self.pasta, registrar=self._linha)
        except Exception as erro:  # noqa: BLE001 - mostra o erro na tela da equipe
            resultado = {'erro': {'ok': False, 'mensagem': str(erro)}}
            self._linha('Erro: %s' % erro)
        try:
            self.ao_terminar()
            self._linha('Dados recarregados no app.')
        except Exception as erro:  # noqa: BLE001
            self._linha('Não deu para recarregar os dados: %s' % erro)
        with self._trava:
            self.estado.update({'rodando': False, 'fim': config.agora().isoformat(timespec='seconds'), 'resultado': resultado})

    def copia(self):
        with self._trava:
            e = dict(self.estado)
            e['linhas'] = list(e['linhas'])
            e['rodando'] = self.rodando()
            return e
