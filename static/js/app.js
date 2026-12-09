/* Mapa do Campus: pequenas melhorias de página. Tudo funciona sem JavaScript; isto só ajuda.
   Passada de interface (06/12/2026): menu do celular, "/" para buscar, avisos flutuantes, diálogo de confirmação,
   tabelas com ordenação e filtro, validação enquanto se digita e botões com progresso. Sem bibliotecas. */
(function () {
  'use strict';

  document.documentElement.classList.add('js');
  var calmo = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function pronto(fn) {
    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', fn); } else { fn(); }
  }

  function svg(nome) {
    var caminhos = {
      ordenar: "<path d='m21 16-4 4-4-4'/><path d='M17 20V4'/><path d='m3 8 4-4 4 4'/><path d='M7 4v16'/>",
      ok: "<circle cx='12' cy='12' r='10'/><path d='m9 12 2 2 4-4'/>",
      alerta: "<circle cx='12' cy='12' r='10'/><line x1='12' x2='12' y1='8' y2='12'/><line x1='12' x2='12.01' y1='16' y2='16'/>"
    };
    var ns = 'http://www.w3.org/2000/svg';
    var el = document.createElementNS(ns, 'svg');
    el.setAttribute('class', 'i');
    el.setAttribute('viewBox', '0 0 24 24');
    el.setAttribute('fill', 'none');
    el.setAttribute('stroke', 'currentColor');
    el.setAttribute('stroke-width', '1.75');
    el.setAttribute('stroke-linecap', 'round');
    el.setAttribute('stroke-linejoin', 'round');
    el.setAttribute('aria-hidden', 'true');
    var tmp = new DOMParser().parseFromString("<svg xmlns='" + ns + "'>" + (caminhos[nome] || '') + '</svg>', 'image/svg+xml');
    Array.prototype.forEach.call(tmp.documentElement.childNodes, function (n) { el.appendChild(document.importNode(n, true)); });
    return el;
  }

  // ------------------------------------------------------------------ avisos flutuantes (toasts)
  var hostToast = null;
  function toast(texto, tipo, elemento) {
    if (!hostToast) {
      hostToast = document.createElement('div');
      hostToast.className = 'toast-host';
      hostToast.setAttribute('role', 'status');
      hostToast.setAttribute('aria-live', 'polite');
      document.body.appendChild(hostToast);
    }
    var t = document.createElement('div');
    t.className = 'toast' + (tipo === 'erro' ? ' erro' : '');
    t.appendChild(svg(tipo === 'erro' ? 'alerta' : 'ok'));
    var s = elemento || document.createElement('span');
    if (!elemento) { s.textContent = texto; }
    t.appendChild(s);
    var fechar = document.createElement('button');
    fechar.type = 'button';
    fechar.className = 'toast-fechar';
    fechar.setAttribute('aria-label', 'Fechar o aviso');
    fechar.textContent = '×';
    fechar.addEventListener('click', function () { if (t.parentNode) { t.parentNode.removeChild(t); } });
    t.appendChild(fechar);
    hostToast.appendChild(t);
    // some sozinho depois de 8 s, a não ser que a pessoa esteja com o mouse ou o foco nele
    var sumir = function () {
      if (t.matches(':hover') || t.contains(document.activeElement)) { setTimeout(sumir, 2000); return; }
      if (t.parentNode) { t.parentNode.removeChild(t); }
    };
    setTimeout(sumir, 8000);
    return t;
  }
  window.LASI = window.LASI || {};
  window.LASI.toast = toast;

  // ------------------------------------------------------------------ diálogo de confirmação (no lugar do confirm())
  var dialogo = null;
  function confirmar(mensagem, rotuloSim, perigo) {
    return new Promise(function (resolver) {
      if (!window.HTMLDialogElement) { resolver(window.confirm(mensagem)); return; }
      if (!dialogo) {
        dialogo = document.createElement('dialog');
        dialogo.className = 'modal confirmar';
        dialogo.setAttribute('aria-labelledby', 'confirmar-titulo');
        dialogo.innerHTML = '<div class="modal-head"><h2 id="confirmar-titulo">Confirmar</h2></div>' +
          '<div class="modal-body"><p data-msg></p></div>' +
          '<div class="modal-foot"><button type="button" class="btn btn-secondary" data-nao>Cancelar</button>' +
          '<button type="button" class="btn btn-primary" data-sim>Confirmar</button></div>';
        document.body.appendChild(dialogo);
      }
      dialogo.querySelector('[data-msg]').textContent = mensagem;
      var sim = dialogo.querySelector('[data-sim]');
      var nao = dialogo.querySelector('[data-nao]');
      sim.textContent = rotuloSim || 'Confirmar';
      sim.className = 'btn ' + (perigo ? 'btn-danger' : 'btn-primary');
      function fim(valor) {
        sim.onclick = nao.onclick = null;
        dialogo.onclose = null;
        if (dialogo.open) { dialogo.close(); }
        resolver(valor);
      }
      sim.onclick = function () { fim(true); };
      nao.onclick = function () { fim(false); };
      dialogo.onclose = function () { fim(false); };
      dialogo.showModal();
      nao.focus();
    });
  }
  window.LASI.confirmar = confirmar;

  // PWA: o service worker guarda as páginas públicas e o extrato do mapa (só nas páginas públicas)
  var sw = document.body && document.body.getAttribute('data-sw');
  if (sw && 'serviceWorker' in navigator && window.isSecureContext) {
    window.addEventListener('load', function () { navigator.serviceWorker.register(sw, { scope: '/' }).catch(function () {}); });
  }

  pronto(function () {
    // botões que só fazem sentido com JavaScript
    document.querySelectorAll('.so-js[hidden]').forEach(function (el) { el.hidden = false; });

    // link para uma parte recolhida (ex.: #informar-erro): abre o <details> e leva até ele
    function abrirAlvo() {
      var id = decodeURIComponent((location.hash || '').slice(1));
      var alvo = id && document.getElementById(id);
      if (!alvo) { return; }
      var d = alvo.tagName === 'DETAILS' ? alvo : alvo.closest('details');
      if (d && !d.open) { d.open = true; alvo.scrollIntoView({ block: 'start', behavior: calmo ? 'auto' : 'smooth' }); }
    }
    abrirAlvo();
    window.addEventListener('hashchange', abrirAlvo);

    // menu do celular: o botão abre e fecha a lista das seções
    var botaoMenu = document.querySelector('[data-menu]');
    var cabecalho = document.querySelector('.app-header');
    if (botaoMenu && cabecalho) {
      botaoMenu.addEventListener('click', function () {
        var aberto = cabecalho.classList.toggle('menu-aberto');
        botaoMenu.setAttribute('aria-expanded', aberto ? 'true' : 'false');
        if (aberto) { var a = cabecalho.querySelector('.app-nav a'); if (a) { a.focus(); } }
      });
      document.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape' && cabecalho.classList.contains('menu-aberto')) {
          cabecalho.classList.remove('menu-aberto');
          botaoMenu.setAttribute('aria-expanded', 'false');
          botaoMenu.focus();
        }
      });
    }

    // menus em <details> (Trocar usuário): fecham ao clicar fora ou com Esc
    document.querySelectorAll('details[data-fecha-fora]').forEach(function (d) {
      document.addEventListener('click', function (ev) { if (d.open && !d.contains(ev.target)) { d.open = false; } });
      d.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape' && d.open) { d.open = false; var s = d.querySelector('summary'); if (s) { s.focus(); } }
      });
    });

    // "/" leva à busca da página (fora de campos de texto)
    var busca = document.querySelector('[data-atalho-busca]') || document.querySelector('main input[type="search"]');
    if (busca) {
      document.addEventListener('keydown', function (ev) {
        var alvo = ev.target;
        var digitando = alvo && (alvo.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(alvo.tagName));
        if (ev.key === '/' && !digitando && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
          ev.preventDefault();
          busca.focus();
          if (busca.select) { busca.select(); }
        }
      });
    }

    // no celular o menu e as abas da seção rolam para o lado: mostra o item da página atual sem rolar a página
    document.querySelectorAll('.app-nav, .secao-nav .tabs, .team-nav .tabs').forEach(function (faixa) {
      var atual = faixa.querySelector('[aria-current="page"]');
      if (!atual || faixa.scrollWidth <= faixa.clientWidth) { return; }
      var fim = atual.offsetLeft + atual.offsetWidth - faixa.offsetLeft;
      if (fim > faixa.clientWidth) { faixa.scrollLeft = fim - faixa.clientWidth + 16; }
    });

    // confirmações de sucesso viram avisos flutuantes: o próprio aviso flutua no pé da tela e some depois de 8 s
    // (o texto existe uma vez só, no mesmo lugar do HTML); erros e alertas ficam na página, junto do conteúdo
    document.querySelectorAll('.flashes .notice-ok[data-toast]').forEach(function (n) {
      n.classList.add('toast-flash');
      var fechar = document.createElement('button');
      fechar.type = 'button';
      fechar.className = 'toast-fechar';
      fechar.setAttribute('aria-label', 'Fechar o aviso');
      fechar.textContent = '×';
      fechar.addEventListener('click', function () { n.hidden = true; });
      n.appendChild(fechar);
      var sumir = function () {
        if (n.matches(':hover') || n.contains(document.activeElement)) { setTimeout(sumir, 2000); return; }
        n.hidden = true;
      };
      setTimeout(sumir, 8000);
    });

    // barras de progresso: a largura vem do atributo (a CSP não permite estilo inline no HTML)
    document.querySelectorAll('[data-largura]').forEach(function (el) {
      var v = parseInt(el.getAttribute('data-largura'), 10);
      if (!isNaN(v)) { el.style.width = Math.max(0, Math.min(100, v)) + '%'; }
    });

    // levantamento em campo: ponto da porta pelo GPS do celular
    document.querySelectorAll('[data-gps-porta]').forEach(function (b) {
      var estado = document.querySelector('[data-gps-porta-estado]');
      var lon = document.getElementById('porta_lon');
      var lat = document.getElementById('porta_lat');
      if (!('geolocation' in navigator) || !lon || !lat) { b.hidden = true; return; }
      b.addEventListener('click', function () {
        b.disabled = true;
        if (estado) { estado.textContent = 'Procurando a posição...'; }
        navigator.geolocation.getCurrentPosition(function (pos) {
          lon.value = pos.coords.longitude.toFixed(6);
          lat.value = pos.coords.latitude.toFixed(6);
          b.disabled = false;
          if (estado) {
            estado.textContent = 'Posição pronta (precisão de ' + Math.round(pos.coords.accuracy) + ' m). Ela é gravada quando você salvar.' +
              (pos.coords.accuracy > 25 ? ' A precisão está baixa: espere um pouco ao ar livre e tente de novo.' : '');
          }
        }, function (e) {
          b.disabled = false;
          if (estado) { estado.textContent = e.code === 1 ? 'O celular não permitiu usar a localização.' : 'Não deu para achar a posição agora.'; }
        }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
      });
    });

    // imprimir
    document.querySelectorAll('[data-imprimir]').forEach(function (b) {
      b.addEventListener('click', function () { window.print(); });
    });

    // confirmação antes de ações que apagam, tiram do ar ou recomeçam (diálogo do site; sem JavaScript o formulário
    // vai direto e a própria tela confirma o que pode ser desfeito)
    document.querySelectorAll('form[data-confirmar]').forEach(function (f) {
      f.addEventListener('submit', function (ev) {
        if (f.getAttribute('data-confirmado') === '1') { f.removeAttribute('data-confirmado'); return; }
        var msg = f.getAttribute('data-confirmar');
        if (!msg) { return; }
        ev.preventDefault();
        var botao = ev.submitter || f.querySelector('[type="submit"]');
        var perigo = !!(botao && /btn-danger/.test(botao.className));
        confirmar(msg, botao ? (botao.textContent || '').trim() : 'Confirmar', perigo).then(function (sim) {
          if (!sim) { return; }
          f.setAttribute('data-confirmado', '1');
          if (f.requestSubmit) { f.requestSubmit(botao && botao.form === f ? botao : undefined); } else { f.submit(); }
        });
      });
    });

    // marcar todas as caixas de um grupo
    document.querySelectorAll('[data-marcar]').forEach(function (b) {
      b.addEventListener('click', function () {
        var grupo = b.getAttribute('data-marcar');
        var caixas = document.querySelectorAll('input[type="checkbox"][data-grupo="' + grupo + '"]');
        var todas = Array.prototype.every.call(caixas, function (c) { return c.checked; });
        caixas.forEach(function (c) { c.checked = !todas; });
      });
    });

    // ações demoradas: o botão mostra que está trabalhando (e não aceita um segundo clique)
    document.querySelectorAll('form[data-progresso]').forEach(function (f) {
      f.addEventListener('submit', function (ev) {
        if (ev.defaultPrevented) { return; }
        var botao = ev.submitter || f.querySelector('[type="submit"]');
        if (!botao) { return; }
        setTimeout(function () {
          botao.setAttribute('aria-busy', 'true');
          botao.disabled = true;
          var giro = document.createElement('span');
          giro.className = 'spinner';
          giro.setAttribute('aria-hidden', 'true');
          botao.insertBefore(giro, botao.firstChild);
          var texto = f.getAttribute('data-progresso');
          if (texto) { botao.lastChild.textContent = texto; }
        }, 0);
      });
    });

    // validação enquanto se digita: o erro aparece junto do campo (o servidor confere de novo ao enviar)
    document.querySelectorAll('form[data-validar]').forEach(function (f) {
      var campos = f.querySelectorAll('input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]), select, textarea');
      function mensagem(c) {
        if (c.validity.valid) { return ''; }
        if (c.validity.valueMissing) { return c.getAttribute('data-erro-vazio') || 'Preencha este campo.'; }
        if (c.validity.typeMismatch && c.type === 'email') { return 'Confira o e-mail (ex.: nome@ufac.br).'; }
        if (c.validity.tooShort) { return 'Escreva pelo menos ' + c.minLength + ' caracteres.'; }
        if (c.validity.tooLong) { return 'Use no máximo ' + c.maxLength + ' caracteres.'; }
        if (c.validity.rangeUnderflow || c.validity.rangeOverflow) { return 'Use um número entre ' + (c.min || '...') + ' e ' + (c.max || '...') + '.'; }
        if (c.validity.patternMismatch) { return c.getAttribute('data-erro-formato') || 'Confira o formato.'; }
        return c.validationMessage;
      }
      function conferir(c, mostrarVazio) {
        var campo = c.closest('.field');
        if (!campo) { return true; }
        var saida = campo.querySelector('.erro-vivo');
        if (!saida) {
          saida = document.createElement('span');
          saida.className = 'erro-vivo';
          saida.id = (c.id || c.name || 'campo') + '-erro-vivo';
          saida.setAttribute('aria-live', 'polite');
          campo.appendChild(saida);
          var desc = c.getAttribute('aria-describedby');
          c.setAttribute('aria-describedby', (desc ? desc + ' ' : '') + saida.id);
        }
        var m = mensagem(c);
        if (m && c.validity.valueMissing && !mostrarVazio) { m = ''; }
        saida.textContent = m;
        if (m) { c.setAttribute('aria-invalid', 'true'); } else if (!campo.querySelector('.error-text')) { c.removeAttribute('aria-invalid'); }
        return !m;
      }
      campos.forEach(function (c) {
        c.addEventListener('input', function () { conferir(c, false); });
        c.addEventListener('blur', function () { if (c.value) { conferir(c, false); } });
      });
      f.addEventListener('submit', function (ev) {
        var primeiro = null;
        campos.forEach(function (c) { if (!conferir(c, true) && !primeiro) { primeiro = c; } });
        if (primeiro) { ev.preventDefault(); ev.stopImmediatePropagation(); primeiro.focus(); }
      });
    });

    // tabelas: ordenar pelo cabeçalho, filtrar enquanto se digita e estado vazio com um próximo passo
    document.querySelectorAll('table[data-tabela]').forEach(function (tab, n) {
      var corpo = tab.tBodies[0];
      if (!corpo) { return; }
      var linhas = Array.prototype.slice.call(corpo.rows);
      var caixa = tab.closest('.table-wrap');
      if (caixa && linhas.length > 12) { caixa.classList.add('com-rolagem'); }
      var vazia = null;
      if (linhas.length > 5 && tab.getAttribute('data-tabela') !== 'sem-filtro') {
        var barra = document.createElement('div');
        barra.className = 'tabela-ferramentas';
        var rotulo = document.createElement('label');
        rotulo.className = 'sr-only';
        rotulo.setAttribute('for', 'filtro-tabela-' + n);
        rotulo.textContent = 'Filtrar a tabela';
        var campo = document.createElement('input');
        campo.type = 'search';
        campo.className = 'input';
        campo.id = 'filtro-tabela-' + n;
        campo.placeholder = tab.getAttribute('data-filtro') || 'Filtrar a lista';
        var conta = document.createElement('span');
        conta.className = 'contagem';
        conta.setAttribute('aria-live', 'polite');
        barra.appendChild(rotulo);
        barra.appendChild(campo);
        barra.appendChild(conta);
        (caixa || tab).parentNode.insertBefore(barra, caixa || tab);
        var colunas = tab.tHead && tab.tHead.rows[0] ? tab.tHead.rows[0].cells.length : 1;
        vazia = document.createElement('tr');
        vazia.className = 'tabela-vazia';
        vazia.hidden = true;
        var td = document.createElement('td');
        td.colSpan = colunas;
        td.textContent = 'Nenhuma linha com esse filtro. ';
        var limpar = document.createElement('button');
        limpar.type = 'button';
        limpar.className = 'btn btn-secondary btn-sm';
        limpar.textContent = 'Limpar o filtro';
        limpar.addEventListener('click', function () { campo.value = ''; filtrar(); campo.focus(); });
        td.appendChild(limpar);
        vazia.appendChild(td);
        corpo.appendChild(vazia);
        // o texto fica na própria linha (antes num vetor paralelo, que desencontrava depois de ordenar)
        linhas.forEach(function (l) { l._texto = semAcento(l.textContent); });
        // rodada 5 (BRIEF_SIMPLES A.3): data-limite="10" mostra as 10 primeiras sem filtro; o filtro procura em todas e
        // o link "Mostrar todas (N)" (?todas=1) funciona também sem JavaScript
        var limite = parseInt(tab.getAttribute('data-limite') || '0', 10) || 0;
        var filtrar = function () {
          var q = semAcento(campo.value.trim());
          var vistas = 0;
          linhas.forEach(function (l, i) {
            var ok = q ? l._texto.indexOf(q) >= 0 : (!limite || i < limite);
            l.hidden = !ok;
            if (ok) { vistas += 1; }
          });
          vazia.hidden = vistas > 0;
          conta.textContent = q || vistas < linhas.length ? vistas + ' de ' + linhas.length : linhas.length + ' linhas';
        };
        tab._filtrar = filtrar;
        campo.addEventListener('input', filtrar);
        filtrar();
      }
      if (!tab.tHead || tab.getAttribute('data-ordenar') === 'nao') { return; }
      // coluna sem título visível (ex.: "Abrir" só para o leitor de tela) não ganha botão de ordenar: ele ficava com
      // 14 px de largura, só com o ícone, e ordenar uma coluna de botões não faz sentido
      var tituloVisivel = function (th) {
        return Array.prototype.some.call(th.childNodes, function (n) {
          if (n.nodeType === 3) { return n.textContent.trim() !== ''; }
          return n.nodeType === 1 && !n.classList.contains('sr-only') && n.textContent.trim() !== '';
        });
      };
      Array.prototype.forEach.call(tab.tHead.rows[0].cells, function (th, col) {
        if (th.hasAttribute('data-sem-ordem') || !tituloVisivel(th)) { return; }
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'ordenar';
        while (th.firstChild) { b.appendChild(th.firstChild); }
        b.appendChild(svg('ordenar'));
        th.appendChild(b);
        b.addEventListener('click', function () {
          var subir = th.getAttribute('aria-sort') !== 'ascending';
          Array.prototype.forEach.call(tab.tHead.rows[0].cells, function (o) { o.removeAttribute('aria-sort'); });
          th.setAttribute('aria-sort', subir ? 'ascending' : 'descending');
          var chave = function (l) {
            var c = l.cells[col];
            var v = c ? (c.getAttribute('data-ordem') || c.textContent).trim() : '';
            var num = parseFloat(v.replace(/\./g, '').replace(',', '.'));
            return /^-?[\d.,]+\s*(%|m|km)?$/.test(v) && !isNaN(num) ? num : semAcento(v);
          };
          linhas.sort(function (a, z) {
            var x = chave(a), y = chave(z);
            if (x === y) { return 0; }
            return (x > y ? 1 : -1) * (subir ? 1 : -1);
          });
          linhas.forEach(function (l) { corpo.appendChild(l); });
          if (vazia) { corpo.appendChild(vazia); }
          if (tab._filtrar) { tab._filtrar(); }               // as 10 primeiras da nova ordem (data-limite)
        });
      });
    });

    // "Usar minha localização" na tela de rotas: a posição vai só no pedido da rota
    document.querySelectorAll('[data-gps]').forEach(function (b) {
      var select = document.querySelector(b.getAttribute('data-gps'));
      var erro = b.parentElement.querySelector('[data-gps-erro]');
      if (!('geolocation' in navigator) || !select) { b.hidden = true; return; }
      b.addEventListener('click', function () {
        b.disabled = true;
        if (erro) { erro.hidden = true; }
        navigator.geolocation.getCurrentPosition(function (pos) {
          var valor = 'gps:' + pos.coords.latitude.toFixed(6) + ',' + pos.coords.longitude.toFixed(6);
          var op = select.querySelector('option[value^="gps:"]');
          if (!op) {
            op = document.createElement('option');
            var primeira = select.querySelector('option');
            if (primeira) { primeira.insertAdjacentElement('afterend', op); } else { select.appendChild(op); }
          }
          op.value = valor;
          op.textContent = 'Sua localização (precisão de ' + Math.round(pos.coords.accuracy) + ' m)';
          select.value = valor;
          b.disabled = false;
          var para = document.getElementById('para');
          if (para && para.value) { select.form.submit(); }
        }, function (e) {
          b.disabled = false;
          if (erro) {
            erro.textContent = e.code === 1 ? 'Você não permitiu usar a localização. Escolha a partida na lista.' : 'Não deu para achar sua localização agora. Escolha a partida na lista.';
            erro.hidden = false;
          }
        }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 });
      });
    });

    // andamento da coleta na área da equipe
    var andamento = document.querySelector('[data-andamento]');
    if (andamento && andamento.getAttribute('data-rodando') === '1') {
      var estado = andamento.querySelector('[data-andamento-estado]');
      var linhas = andamento.querySelector('[data-andamento-linhas]');
      var consultar = function () {
        fetch(andamento.getAttribute('data-andamento'), { headers: { Accept: 'application/json' } })
          .then(function (r) { return r.json(); })
          .then(function (d) {
            if (linhas) { linhas.hidden = !d.linhas.length; linhas.textContent = d.linhas.join('\n'); linhas.scrollTop = linhas.scrollHeight; }
            if (d.rodando) { setTimeout(consultar, 2000); } else {
              if (estado) { estado.textContent = 'Coleta terminada. Atualizando a página...'; }
              setTimeout(function () { window.location.reload(); }, calmo ? 400 : 1200);
            }
          })
          .catch(function () { setTimeout(consultar, 5000); });
      };
      setTimeout(consultar, 1500);
    }
  });

  function semAcento(t) {
    return (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }
})();
