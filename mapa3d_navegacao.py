"""Navegação que ensina (pedido da equipe LASI, 07/12/2026; o briefing interno da equipe, seção A): tours por persona no modo
demonstração (static/tour/tour.js, LASI, MIT), checklist "O que dá para ver", ajuda "?" com 3 linhas em cada tela
da equipe.

Rodada 5 (08/12/2026, agente Descoberta, o briefing interno da equipe C e o briefing interno da equipe D7): tour.js 1.1. MOSTRAR lista o que
o mapa quer mostrar (25 itens na rodada 5, 28 com a maquete e o editor da rodada 6, cada um com quem se importa); cada passo diz o que mostra ("mostra") e todo item aparece
em pelo menos um tour. Um tour por ponto de vista: "Primeira visita" (sem login) e um por persona, cada um começando por
"Você é ...". No fim, "proximos" leva ao olhar de outra pessoa pela rota de entrada da demonstração
(/demonstracao/entrar/<papel>?tour=, que pede confirmação com POST e CSRF). O "O que dá para ver" agrupa os itens de
MOSTRAR por ponto de vista.

Os passos usam ids estáveis postos de propósito nos templates (id="tour-..."). Testes: tests/test_tours.py e
o testador de tours da LASI (README, "Tours da demonstração").
"""
from flask import current_app, request

# ---------------------------------------------------------------------------------------------- o que mostrar
# (id, título, perspectivas). Perspectivas: os papéis das personas da demonstração.
MOSTRAR = [
    {'id': 'achar-sala', 'titulo': 'Achar uma sala pela busca', 'perspectivas': ['visitante', 'estudante']},
    {'id': 'rota-passo-a-passo', 'titulo': 'Rota guiada até a sala', 'perspectivas': ['visitante', 'estudante']},
    {'id': 'andares-salas', 'titulo': 'Andares e salas divididas', 'perspectivas': ['visitante', 'estudante', 'ocupacao', 'patrimonio']},
    # rodada 6 (pedido do usuário, agente Maquete): a maquete do prédio e o trajeto que sobe de um andar ao outro
    {'id': 'maquete', 'titulo': 'Maquete do prédio', 'perspectivas': ['visitante', 'estudante']},
    {'id': 'trajeto-andares', 'titulo': 'Trajeto entre andares', 'perspectivas': ['visitante', 'estudante']},
    {'id': 'sem-escadas', 'titulo': 'Rota sem escadas', 'perspectivas': ['visitante', 'estudante']},
    {'id': 'ler-qr', 'titulo': 'Ler o QR da porta', 'perspectivas': ['visitante', 'estudante']},
    {'id': 'ir-com-camera', 'titulo': 'Ir com a câmera (AR)', 'perspectivas': ['visitante', 'estudante']},
    {'id': 'guia-3d', 'titulo': 'Guia 3D do lugar', 'perspectivas': ['visitante', 'admin']},
    {'id': 'banheiros', 'titulo': 'Banheiro mais perto', 'perspectivas': ['estudante', 'visitante', 'equipe']},
    {'id': 'reportar', 'titulo': 'Reportar um problema', 'perspectivas': ['estudante', 'visitante']},
    {'id': 'acompanhar', 'titulo': 'Acompanhar o que reportou', 'perspectivas': ['estudante']},
    {'id': 'fila-calor', 'titulo': 'Fila e mapa de calor', 'perspectivas': ['admin', 'equipe', 'ocupacao', 'leitura']},
    {'id': 'satelite', 'titulo': 'Vista de satélite', 'perspectivas': ['visitante']},
    {'id': 'pergaminho', 'titulo': 'Mapa em pergaminho', 'perspectivas': ['visitante']},
    {'id': 'historias', 'titulo': 'Histórias dos lugares', 'perspectivas': ['visitante', 'equipe']},
    {'id': 'salas-agora', 'titulo': 'Salas livres agora', 'perspectivas': ['estudante', 'ocupacao']},
    {'id': 'estacionamentos', 'titulo': 'Estacionamentos', 'perspectivas': ['visitante']},
    {'id': 'plantas-sugestao', 'titulo': 'Plantas e "Começar pela sugestão"', 'perspectivas': ['admin', 'equipe']},
    # rodada 6 (pedido do usuário, telas da agente Editor): medidas em metros, uso das salas e publicar só sem erro
    {'id': 'editar-salas', 'titulo': 'Editar medidas e classificar salas', 'perspectivas': ['admin', 'equipe']},
    {'id': 'levantamento', 'titulo': 'Levantamento em campo', 'perspectivas': ['equipe']},
    {'id': 'qr-codes', 'titulo': 'QR codes das portas', 'perspectivas': ['equipe', 'admin']},
    {'id': 'patrimonio', 'titulo': 'Patrimônio por sala', 'perspectivas': ['patrimonio']},
    {'id': 'ocupacao', 'titulo': 'Ocupação das salas', 'perspectivas': ['ocupacao']},
    {'id': 'indicadores', 'titulo': 'Indicadores do projeto', 'perspectivas': ['admin', 'leitura', 'ocupacao', 'patrimonio']},
    {'id': 'administracao', 'titulo': 'Contas, auditoria e operação', 'perspectivas': ['admin']},
    {'id': 'dados-abertos', 'titulo': 'Dados abertos', 'perspectivas': ['leitura', 'visitante']},
    {'id': 'como-funciona', 'titulo': 'Custo, privacidade e como roda', 'perspectivas': ['admin', 'leitura', 'visitante']},
]

# tour -> persona que entra para fazê-lo (o resto: o próprio nome)
PAPEL_DO_TOUR = {'primeira-visita': 'visitante'}


def _proximo(tour, titulo, texto):
    papel = PAPEL_DO_TOUR.get(tour, tour)
    return {'titulo': titulo, 'texto': texto, 'url': '/demonstracao/entrar/%s?tour=%s' % (papel, tour)}


PROX = {
    'primeira-visita': ('Primeira visita', 'O mapa em 7 passos, sem login.'),
    'visitante': ('Tour do visitante', 'Chegar ao campus e achar o prédio.'),
    'estudante': ('Tour do estudante', 'Ir à sala, QR e reportar problemas.'),
    'admin': ('Tour da administração', 'Fila, plantas, guia 3D, contas e auditoria.'),
    'equipe': ('Tour da equipe de campo', 'Levantamento, QR codes, plantas e banheiros.'),
    'ocupacao': ('Tour de ocupação e IoT', 'Salas por horário e o que o público vê.'),
    'patrimonio': ('Tour do patrimônio', 'Bens por sala e conferência no celular.'),
    'leitura': ('Tour de somente leitura', 'Painel, indicadores e dados abertos.'),
}


def _proximos(*tours):
    return [_proximo(t, *PROX[t]) for t in tours]


def _p(pagina, seletor, titulo, texto, mostra=(), **extra):
    passo = {'pagina': pagina, 'seletor': seletor, 'titulo': titulo, 'texto': texto}
    if mostra:
        passo['mostra'] = list(mostra)
    passo.update(extra)
    return passo


# ---------------------------------------------------------------------------------------------- tours por ponto de vista
TOURS = {
    'primeira-visita': {
        'titulo': 'Primeira visita',
        'passos': [
            _p('/', '#tour-busca', 'Para onde você vai?', 'Digite a sala, o bloco ou o curso. O mapa mostra onde fica.', ['achar-sala']),
            _p('/', '#tour-blocos', 'Tudo a um toque', 'Cada bloco abre uma tarefa: ir à sala, 3D, câmera, banheiros, reportar e guia.'),
            _p('/ir/sala:jersey-nazareno-sala-5?de=local:A06', '#tour-ir-passo', 'Passo a passo até a sala', 'Um passo por tela, com a planta e o andar certo.',
               ['rota-passo-a-passo']),
            _p('/vista', '#tour-mapa3d-andares', 'O campus em 3D', 'Toque num prédio e escolha o andar para ver as salas.', ['andares-salas']),
            _p('/camera', '#tour-camera-opcoes', 'A câmera do celular', 'No celular, leia o QR da porta ou siga a seta na câmera.',
               ['ler-qr', 'ir-com-camera']),
            _p('/maquete/A07?para=sala:jersey-nazareno-sala-5', '#tour-maquete', 'A maquete do prédio', 'Gire e aproxime. O caminho sobe a escada até a sala.',
               ['maquete', 'trajeto-andares']),
            _p('/sobre', '#tour-sobre', 'Aberto e sem licença paga', 'Código aberto, dados públicos e nada de rastreio de quem usa.',
               ['como-funciona']),
        ],
        'proximos': _proximos('visitante', 'estudante', 'admin', 'equipe'),
    },
    'visitante': {
        'titulo': 'Tour do visitante',
        'passos': [
            _p('/', '#tour-busca', 'Você é visitante', 'Você é visitante: ache o prédio pelo nome e veja como chegar.', ['achar-sala']),
            _p('/ir/sala:jersey-nazareno-sala-5?de=local:A06', '#tour-ir-sem-escadas', 'Sem escadas', 'Marque "Sem escadas" e a rota vai pelo elevador ou pela rampa.',
               ['rota-passo-a-passo', 'sem-escadas']),
            _p('/vista', '#tour-mapa3d-estilo', 'Veja de cima', 'Satélite mostra a foto do campus. Pergaminho, um mapa com cara de antigo.',
               ['satelite', 'pergaminho']),
            _p('/maquete/A07', '#tour-maquete', 'A maquete do prédio',
               'Gire, aproxime e escolha o andar. Cada sala com nome, ícone e cor.', ['andares-salas', 'maquete']),
            _p('/estacionamentos', '#tour-estac', 'Onde estacionar', 'Os estacionamentos e os blocos mais perto de cada um.', ['estacionamentos']),
            _p('/camera', '#tour-camera-ar', 'Siga a seta', 'No celular, a câmera mostra uma seta e a distância até o lugar.', ['ir-com-camera']),
            _p('/holograma/sala/jersey-nazareno-sala-2', '#tour-holo', 'O guia 3D', 'O guia conta a história da sala, com legendas. Funciona sem câmera.',
               ['guia-3d']),
            _p('/historias', '#tour-historias', 'Histórias do campus', 'Relatos de quem conhece cada lugar, com as fontes.', ['historias']),
            _p('/dados', '#tour-dados', 'Dados abertos', 'Tudo o que o mapa usa pode ser baixado e conferido.', ['dados-abertos']),
        ],
        'proximos': _proximos('estudante', 'equipe'),
    },
    'estudante': {
        'titulo': 'Tour do estudante',
        'passos': [
            _p('/', '#tour-bloco-ir', 'Você é estudante', 'Você é estudante: ache a sala da aula e chegue sem se perder.', ['rota-passo-a-passo']),
            _p('/ir?q=sala+5', '#tour-ir-resultados', 'Ache a sala', 'Digite o número da sala, o bloco ou o curso.', ['achar-sala']),
            _p('/ir/sala:jersey-nazareno-sala-5?de=local:A06', '#tour-ir-passo', 'Um passo por vez', 'Siga um passo por tela. O andar troca sozinho na planta.',
               ['rota-passo-a-passo', 'andares-salas']),
            _p('/maquete/A07?para=sala:jersey-nazareno-sala-5', '#tour-maquete-trajeto', 'Suba até o 1º andar', 'Na maquete o caminho sobe a escada. Próximo mostra cada passo.',
               ['trajeto-andares', 'maquete']),
            _p('/camera/qr', '#tour-qr-codigo', 'O QR da porta', 'O QR na porta abre a sala e o guia. Sem câmera, digite o código.', ['ler-qr']),
            _p('/agora', '#tour-agora', 'Salas livres agora', 'Veja qual sala está com turma e qual está livre.', ['salas-agora']),
            _p('/vista', '#tour-mapa3d-banheiro', 'Banheiro mais perto', 'Um toque mostra o banheiro mais perto de você.', ['banheiros']),
            _p('/ocorrencias/nova', '#tour-oc-categoria', 'Viu um problema?', 'Escolha o que aconteceu, marque onde e mande uma foto.', ['reportar']),
            _p('/ocorrencias/minhas', '#tour-oc-minhas', 'Acompanhe', 'Cada mudança aparece aqui e chega no seu e-mail da UFAC.', ['acompanhar']),
        ],
        'proximos': _proximos('visitante', 'equipe'),
    },
    'admin': {
        'titulo': 'Tour da administração',
        'passos': [
            _p('/equipe/', '#tour-painel', 'Você coordena', 'Você coordena o projeto: aqui estão os números e o que pede atenção.', ['indicadores']),
            _p('/equipe/ocorrencias/', '#tour-oc-calor', 'Fila e mapa de calor', 'Onde os problemas se repetem e o que está atrasado.', ['fila-calor']),
            _p('/equipe/ocorrencias/1', '#tour-oc-tratar', 'Tratar uma ocorrência', 'Mude a situação, encaminhe ao setor e avise quem reportou.'),
            # rodada 6: o editor das plantas (agente Editor); "Começar pela sugestão" segue no tour da equipe de campo
            # o editor só aparece depois do planta-editor.js: o passo que chega à tela aponta o selo da versão
            _p('/equipe/plantas/A07/0', '#ed-situacao', 'O editor do andar',
               'Medidas em metros e o uso de cada sala, conferidos ao vivo.', ['editar-salas']),
            _p('/equipe/plantas/A07', '#t-andares', 'Publicar sem erros',
               'Aprove cada andar. Sala fora do contorno ou sobreposta bloqueia o publicar.', ['editar-salas']),
            _p('/equipe/holograma', '#tour-holo-equipe', 'Guia 3D', 'Escolha a história de cada lugar, veja a prévia e publique.', ['guia-3d']),
            _p('/equipe/usuarios', '#tour-contas', 'Contas', 'Quem entra na equipe e com qual papel.', ['administracao']),
            _p('/equipe/auditoria', '#tour-auditoria', 'Auditoria', 'Cada ação da equipe fica registrada, com data e pessoa.', ['administracao']),
            _p('/equipe/operacao', '#tour-operacao', 'Operação', 'Cópia de segurança, saúde do sistema, rotinas e e-mails enviados.', ['administracao']),
        ],
        'proximos': _proximos('equipe', 'leitura'),
    },
    'equipe': {
        'titulo': 'Tour da equipe de campo',
        'passos': [
            _p('/equipe/levantamento/', '#tour-levantamento', 'Você é da equipe de campo',
               'Você é da equipe de campo: confira prédios e salas no lugar, pelo celular.', ['levantamento']),
            _p('/equipe/qrcodes', '#tour-qrcodes', 'QR codes das portas', 'Gere, imprima e marque quando o QR estiver na porta.', ['qr-codes']),
            _p('/equipe/plantas/', '#tour-plantas-sugestao', 'Começar pela sugestão',
               'O app desenha um rascunho no contorno. Você confere no prédio e envia para revisão.', ['plantas-sugestao']),
            # rodada 6: o editor das plantas (agente Editor)
            # o editor só aparece depois do planta-editor.js: o passo que chega à tela aponta o selo da versão
            _p('/equipe/plantas/A07/0', '#ed-situacao', 'O rascunho do andar',
               'Você desenha em rascunho. A coordenação confere e publica no mapa.', ['editar-salas']),
            _p('/equipe/plantas/A07/0', '#ed-item', 'Medidas e uso da sala',
               'Escolha a sala: largura e comprimento em metros, uso com cor e ícone.', ['editar-salas']),
            _p('/equipe/plantas/A07/0', '#ed-t-salvar', 'Salvar e conferir',
               'Sala fora do contorno ou sobreposta impede publicar. A conferência diz qual.', ['editar-salas']),
            _p('/equipe/mapa3d/', '#tour-m3-novo-banheiro', 'Banheiros por andar', 'Cadastre cada banheiro. Ele aparece no mapa 3D na hora.', ['banheiros']),
            _p('/equipe/ocorrencias/', '#tour-oc-fila', 'Ocorrências', 'Trate as de estrutura. As de segurança ficam com a coordenação.', ['fila-calor']),
            _p('/equipe/historias', '#tour-historias-equipe', 'Histórias', 'Grave o relato de quem conhece o lugar, com a autorização.', ['historias']),
        ],
        'proximos': _proximos('ocupacao', 'patrimonio'),
    },
    'ocupacao': {
        'titulo': 'Tour de ocupação e IoT',
        'passos': [
            _p('/equipe/ocupacao', '#tour-ocupacao', 'Você cuida da ocupação', 'Você cuida da ocupação: veja as salas do NURCA por dia e horário.',
               ['ocupacao']),
            _p('/agora', '#tour-agora', 'O que o público vê', 'Livre ou com turma, sem nenhum dado pessoal.', ['salas-agora']),
            _p('/vista', '#tour-mapa3d-andares', 'No mapa 3D', 'O cartão da sala mostra a turma de agora e a próxima.', ['andares-salas']),
            _p('/equipe/ocorrencias/', '#tour-oc-fila', 'Ocorrências', 'Ar-condicionado, luz e elétrica chegam aqui.', ['fila-calor']),
            _p('/equipe/', '#tour-painel', 'Painel', 'Os números do projeto e o que está atrasado.', ['indicadores']),
        ],
        'proximos': _proximos('patrimonio', 'leitura'),
    },
    'patrimonio': {
        'titulo': 'Tour do patrimônio',
        'passos': [
            _p('/equipe/patrimonio', '#tour-patrimonio', 'Você cuida do patrimônio', 'Você cuida do patrimônio: veja os bens de cada sala.',
               ['patrimonio']),
            _p('/equipe/patrimonio/conferencia/2', '#tour-conferencia', 'Conferência no celular',
               'Marque o que achou, o que mudou de sala e o estado.', ['patrimonio']),
            _p('/vista', '#tour-mapa3d-andares', 'Onde fica a sala', 'No 3D, escolha o andar para achar a sala.', ['andares-salas']),
            _p('/sala/jersey-nazareno-sala-2', '#tour-sala', 'O que o público vê', 'Só o resumo da sala, nunca o número do tombamento.'),
            _p('/equipe/', '#tour-painel', 'O resto é leitura', 'Painéis e listas da equipe, sem mudar nada.', ['indicadores']),
        ],
        'proximos': _proximos('leitura', 'admin'),
    },
    'leitura': {
        'titulo': 'Tour de somente leitura',
        'passos': [
            _p('/equipe/', '#tour-painel', 'Você acompanha', 'Você acompanha o projeto: vê tudo e não muda nada.', ['indicadores']),
            _p('/equipe/indicadores', '#tour-indicadores', 'Indicadores', 'Os números do projeto mês a mês, com a fonte.', ['indicadores']),
            _p('/equipe/ocorrencias/', '#tour-oc-calor', 'Ocorrências', 'A fila e o mapa de calor, sem mudar a situação.', ['fila-calor']),
            _p('/dados', '#tour-dados', 'Dados abertos', 'O que o mapa usa, para baixar e conferir.', ['dados-abertos']),
            _p('/sobre', '#tour-sobre', 'Custo e privacidade', 'Código aberto, sem licença paga e sem rastreio de quem usa.', ['como-funciona']),
        ],
        'proximos': _proximos('admin', 'primeira-visita'),
    },
}

# "O que dá para ver" (C.7): os itens de MOSTRAR agrupados por ponto de vista, cada um com a tela que o mostra
URL_DO_ITEM = {
    'achar-sala': '/ir', 'rota-passo-a-passo': '/ir/sala:jersey-nazareno-sala-5?de=local:A06', 'sem-escadas': '/ir/sala:jersey-nazareno-sala-5?de=local:A06&sem_escadas=1', 'satelite': '/vista?fundo=satelite',
    'pergaminho': '/vista?fundo=pergaminho', 'maquete': '/maquete/A07', 'trajeto-andares': '/maquete/A07?para=sala:jersey-nazareno-sala-5', 'estacionamentos': '/estacionamentos', 'historias': '/historias', 'guia-3d': '/camera/guia-3d',
    'ler-qr': '/camera/qr', 'ir-com-camera': '/ar', 'andares-salas': '/vista', 'banheiros': '/banheiros', 'salas-agora': '/agora',
    'reportar': '/ocorrencias/nova', 'acompanhar': '/ocorrencias/minhas', 'fila-calor': '/equipe/ocorrencias/',
    'plantas-sugestao': '/equipe/plantas/', 'editar-salas': '/equipe/plantas/A07/0', 'levantamento': '/equipe/levantamento/', 'qr-codes': '/equipe/qrcodes',
    'patrimonio': '/equipe/patrimonio', 'ocupacao': '/equipe/ocupacao', 'indicadores': '/equipe/indicadores',
    'administracao': '/equipe/usuarios', 'dados-abertos': '/dados', 'como-funciona': '/sobre',
}
GRUPOS_CHECKLIST = [
    ('Para quem visita', ['achar-sala', 'rota-passo-a-passo', 'sem-escadas', 'maquete', 'satelite', 'pergaminho', 'estacionamentos', 'historias', 'guia-3d']),
    ('Para estudantes', ['ler-qr', 'ir-com-camera', 'andares-salas', 'trajeto-andares', 'banheiros', 'salas-agora', 'reportar', 'acompanhar']),
    ('Para a equipe', ['fila-calor', 'plantas-sugestao', 'editar-salas', 'levantamento', 'qr-codes', 'patrimonio', 'ocupacao', 'indicadores', 'administracao']),
    ('Para quem quer adotar', ['dados-abertos', 'como-funciona']),
]


def _checklist():
    titulos = {m['id']: m['titulo'] for m in MOSTRAR}
    return [{'grupo': g, 'itens': [{'titulo': titulos[i], 'url': URL_DO_ITEM[i]} for i in ids]} for g, ids in GRUPOS_CHECKLIST]


CHECKLIST = _checklist()


def tours_demo():
    return {'tours': TOURS, 'checklist': CHECKLIST, 'mostrar': MOSTRAR}


def destino_do_tour(nome):
    """Primeira tela do tour com ?tour=<nome> (o tour.js começa sozinho), ou None se o tour não existe."""
    t = TOURS.get(nome)
    if not t:
        return None
    pagina = t['passos'][0]['pagina']
    return pagina + ('&' if '?' in pagina else '?') + 'tour=' + nome


def papel_do_tour(nome):
    return PAPEL_DO_TOUR.get(nome, nome) if nome in TOURS else None


# ---------------------------------------------------------------------------------------------- ajuda "?" da equipe
# (prefixo do endpoint, título, 3 linhas). O primeiro prefixo que casa vale.
AJUDA = [
    ('ocorrencias_equipe.detalhe', 'Uma ocorrência', [
        'Mude a situação e avise quem reportou: o e-mail sai pela caixa de saída.',
        'Encaminhar ao setor muda a situação para "Encaminhada".',
        'Notas internas e votos do público ficam só na linha do tempo da equipe.']),
    ('ocorrencias_equipe.', 'Ocorrências', [
        'Abertas primeiro; o prazo de cada categoria aparece em cada linha.',
        'Segurança: texto, foto e ponto exato só para a coordenação.',
        'O CSV sai sem e-mail e com a segurança em área aproximada.']),
    ('mapa3d_equipe.', 'Banheiros e salas no 3D', [
        'Cadastre cada banheiro por andar, com os tipos e, se der, o ponto da porta.',
        'A etiqueta da sala dá a cor dela no mapa 3D; o peso, o tamanho do nome.',
        'Rascunho não aparece no mapa público.']),
    # rodada 6: as telas da agente Editor (editor com medidas e usos, andares do prédio com a publicação)
    ('interior_equipe.editor', 'Editor da planta', [
        'Escolha a sala e digite largura e comprimento em metros. A área aparece na hora.',
        'Classifique pelo uso, com cor e ícone. "Classificar várias" muda várias salas juntas.',
        'Sala fora do contorno ou sobreposta impede publicar. A conferência diz qual e por quê.']),
    ('interior_equipe.predio', 'Andares do prédio', [
        'Cada andar mostra a versão publicada e o rascunho.',
        'Abra o andar para mudar as medidas e os usos das salas.',
        'Com sala fora do contorno ou sobreposta, publicar fica bloqueado.']),
    ('interior_equipe.', 'Plantas por andar', [
        'Situação, salas por uso e prédios: cada grupo com ícone e cor.',
        '"Começar pela sugestão" desenha um rascunho no contorno. Nada é publicado sozinho.',
        'Envie para revisão; a coordenação publica. Só a publicada vai ao mapa e à rota.']),
    ('levantamento.', 'Levantamento em campo', [
        'Confira o prédio e as salas no lugar, pelo celular.',
        'A posição só sai do aparelho quando você salva.',
        'Dados conferidos ganham a data da verificação.']),
    ('equipe.sala', 'Salas', [
        'Busque, ordene e filtre; o que falta aparece em cada linha.',
        'Sala restrita fica fora do mapa público.',
        'O andar e a porta ligam a sala ao 3D e à rota.']),
    ('equipe.bloco', 'Blocos', [
        'Ligue cada bloco do NURCA a um prédio do mapa.',
        'Andares conferidos em campo mudam a altura no 3D.',
        'O código do bloco aparece nos rótulos.']),
    ('equipe.local', 'Prédio', [
        'Dados do prédio que a equipe conferiu.',
        'Andares e acessibilidade aparecem no mapa 3D.',
        'A lista de exclusões tira o prédio do mapa público.']),
    ('equipe.qrcode', 'QR codes', [
        'Gere, imprima e marque quando instalar.',
        'QR danificado entra no lembrete diário.',
        'O QR da sala abre a sala, o guia 3D e "Reportar problema".']),
    ('acervo.placa', 'Placa 3D', [
        'Placa da porta em STL, com Braille.',
        'Confira o texto antes de imprimir.',
        'O QR da placa leva à página da sala.']),
    ('vista.', 'Vista e pontos', [
        'Estacionamentos, categoria dos prédios e laboratórios da PROPPI.',
        'Pontos da equipe (reprografia, cantina) aparecem no mapa.',
        'Rascunho e retirado não vão ao público.']),
    ('equipe.aviso', 'Avisos de erro', [
        'Correções de nome, lugar e horário que o público enviou.',
        'Meta K7: resolver em até 15 dias.',
        'Problemas no prédio (goteira, furto) vão para Ocorrências.']),
    ('acervo.equipe', 'Histórias', [
        'Grave o relato e registre a autorização assinada.',
        'A coordenação publica; a pessoa pode revogar.',
        'A história publicada pode ser contada pelo guia 3D.']),
    ('holograma.', 'Guia 3D (holograma)', [
        'Escolha a história e os fatos que o guia conta em cada lugar.',
        'Vídeo de pessoa só com o termo de autorização.',
        'A coordenação publica.']),
    ('acervo.patrimonio', 'Patrimônio', [
        'Bens por sala, importados da lista do patrimônio.',
        'A conferência no celular marca o que foi achado.',
        'O público vê só o resumo da sala, nunca o tombamento.']),
    ('ocupacao_equipe.', 'Ocupação', [
        'Ocupação planejada vem do NURCA.',
        'O piloto em tempo real só conta pessoas, sem imagem.',
        'O público vê só livre ou com turma.']),
    ('registros.', 'Registros', [
        'Reuniões, mapathons e rotas conferidas.',
        'Cada registro conta para um indicador.',
        'A lista de exclusões fica aqui.']),
    ('equipe.dados', 'Dados', [
        'Atualize os dados públicos (OSM, NURCA, PROPPI).',
        'A coleta roda também uma vez por semana.',
        'Na demonstração a coleta fica desligada.']),
    ('admin.', 'Administração', [
        'Contas, auditoria, operação e e-mails.',
        'Toda ação da equipe fica na auditoria, com IP truncado.',
        'Backup diário; o /saude mostra o estado.']),
    ('equipe.configuracoes', 'Configurações', [
        'Endereço público e textos do site.',
        'Mudanças ficam na auditoria.',
        'Só a administração mexe aqui.']),
    ('equipe.painel', 'Painel da equipe', [
        'Números do projeto e o que pede atenção hoje.',
        'Cada número abre a lista correspondente.',
        # (fora da demonstração, na demonstração): a faixa com Tour e Trocar só existe no modo demonstração
        ('Cada tela da equipe tem esta ajuda "?".', 'O botão Tour, na faixa do alto, mostra o tour da sua persona.')]),
]
# indicadores antes de "registros.", que também casaria com registros.indicadores_tela
AJUDA.insert(next(i for i, item in enumerate(AJUDA) if item[0] == 'registros.'), ('registros.indicadores', 'Indicadores', [
    'K1 a K12 do documento de indicadores.',
    'O histórico mensal fica guardado.',
    'Cada número diz de onde veio.']))


def ajuda_da_tela():
    """{'titulo', 'linhas', 'links'} da tela da equipe atual, ou None. Linha em par: (fora da demonstração, na demonstração)."""
    ep = (request.endpoint or '') if request else ''
    demo = current_app.config.get('AMBIENTE') == 'demonstracao'
    for prefixo, titulo, linhas in AJUDA:
        if ep.startswith(prefixo):
            links = [{'rotulo': 'O que dá para ver', 'checklist': ''}] if demo else []
            textos = [(l[1] if demo else l[0]) if isinstance(l, tuple) else l for l in linhas[:3]]
            return {'titulo': titulo, 'linhas': textos, 'links': links}
    return None


def tour_existe(nome):
    return bool(nome) and nome in TOURS


def registrar(app):
    """Chamado por mapa3d.py quando o app sobe."""
    app.jinja_env.globals.update(tours_demo=tours_demo, ajuda_da_tela=ajuda_da_tela, tour_existe=tour_existe)
    import demonstracao
    demonstracao.DESTINO_DO_TOUR = destino_do_tour
