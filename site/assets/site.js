(function () {
  'use strict';
  var raiz = document.documentElement;
  raiz.classList.add('js');
  var calmo = (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) ||
    navigator.webdriver === true;
  if (!calmo) raiz.classList.add('anima');
  function todos(sel, base) { return Array.prototype.slice.call((base || document).querySelectorAll(sel)); }

  // Menu no celular
  var topo = document.querySelector('.topo-in'), nav = document.querySelector('.topo nav');
  if (topo && nav) {
    var bt = document.createElement('button');
    bt.type = 'button'; bt.className = 'menu-bt';
    bt.setAttribute('aria-expanded', 'false'); bt.setAttribute('aria-controls', 'menu-site');
    bt.innerHTML = '<span class="menu-linhas" aria-hidden="true"></span><span>Menu</span>';
    nav.id = 'menu-site';
    topo.insertBefore(bt, nav);
    bt.addEventListener('click', function () {
      var aberto = bt.getAttribute('aria-expanded') === 'true';
      bt.setAttribute('aria-expanded', String(!aberto));
      nav.classList.toggle('aberto', !aberto);
    });
  }

  // Abas
  todos('[data-abas]').forEach(function (grupo) {
    var abas = todos('[role="tab"]', grupo);
    var paineis = abas.map(function (a) { return document.getElementById(a.getAttribute('aria-controls')); });
    function escolhe(i, foco) {
      abas.forEach(function (a, k) {
        var sel = k === i;
        a.setAttribute('aria-selected', String(sel));
        a.tabIndex = sel ? 0 : -1;
        if (paineis[k]) paineis[k].hidden = !sel;
      });
      if (foco) abas[i].focus();
    }
    var inicial = 0;
    abas.forEach(function (a, k) { if (a.getAttribute('data-padrao') === '1') inicial = k; });
    escolhe(inicial, false);
    abas.forEach(function (a, i) {
      a.addEventListener('click', function () { escolhe(i, false); });
      a.addEventListener('keydown', function (ev) {
        var n = abas.length, j = null;
        if (ev.key === 'ArrowRight') j = (i + 1) % n;
        else if (ev.key === 'ArrowLeft') j = (i - 1 + n) % n;
        else if (ev.key === 'Home') j = 0;
        else if (ev.key === 'End') j = n - 1;
        if (j !== null) { ev.preventDefault(); escolhe(j, true); }
      });
    });
  });

  // Carrossel de passos
  todos('ol.passos[data-carrossel]').forEach(function (lista) {
    var passos = todos(':scope > li', lista);
    if (passos.length < 2) return;
    var barra = document.createElement('div');
    barra.className = 'carrossel-nav';
    barra.setAttribute('role', 'group'); barra.setAttribute('aria-label', 'Escolha o passo');
    function botao(cls, txt, rot) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = cls; b.textContent = txt; b.setAttribute('aria-label', rot);
      barra.appendChild(b); return b;
    }
    var ant = botao('car-seta', '\u2039', 'Passo anterior');
    var nums = passos.map(function (p, i) {
      return botao('car-n', String(i + 1), 'Passo ' + (i + 1) + ': ' + (p.getAttribute('data-titulo') || ''));
    });
    var prox = botao('car-seta', '\u203a', 'Próximo passo');
    var rot = document.createElement('span'); rot.className = 'car-rotulo'; rot.setAttribute('aria-live', 'polite');
    barra.appendChild(rot);
    lista.parentNode.insertBefore(barra, lista);
    var atual = 0;
    function vai(i) {
      atual = (i + passos.length) % passos.length;
      passos.forEach(function (p, k) { p.hidden = k !== atual; });
      nums.forEach(function (b, k) { b.setAttribute('aria-current', k === atual ? 'step' : 'false'); });
      rot.textContent = (atual + 1) + ' de ' + passos.length + ': ' + (passos[atual].getAttribute('data-titulo') || '');
    }
    nums.forEach(function (b, i) { b.addEventListener('click', function () { vai(i); }); });
    ant.addEventListener('click', function () { vai(atual - 1); });
    prox.addEventListener('click', function () { vai(atual + 1); });
    lista.classList.add('carrossel-ativo');
    vai(0);
  });

  // Imagens ampliadas
  var figs = todos('a.ampliar');
  if (figs.length) {
    var caixa = document.createElement('div');
    caixa.className = 'lightbox'; caixa.hidden = true;
    caixa.setAttribute('role', 'dialog'); caixa.setAttribute('aria-modal', 'true');
    caixa.setAttribute('aria-label', 'Imagem ampliada');
    caixa.innerHTML = '<button type="button" class="lb-fechar" aria-label="Fechar">\u00d7</button>' +
      '<button type="button" class="lb-ant" aria-label="Imagem anterior">\u2039</button>' +
      '<figure><img alt=""><figcaption></figcaption></figure>' +
      '<button type="button" class="lb-prox" aria-label="Próxima imagem">\u203a</button>';
    document.body.appendChild(caixa);
    var img = caixa.querySelector('img'), cap = caixa.querySelector('figcaption'), atual = 0, origem = null;
    var botoes = todos('button', caixa);
    if (figs.length < 2) { caixa.querySelector('.lb-ant').hidden = true; caixa.querySelector('.lb-prox').hidden = true; }
    function mostra(i) {
      atual = (i + figs.length) % figs.length;
      var a = figs[atual], mini = a.querySelector('img');
      img.src = a.getAttribute('href');
      img.alt = mini ? mini.alt : '';
      cap.textContent = a.getAttribute('data-legenda') || '';
    }
    function fecha() { caixa.hidden = true; document.body.classList.remove('sem-rolagem'); if (origem) origem.focus(); }
    figs.forEach(function (a, i) {
      a.addEventListener('click', function (ev) {
        ev.preventDefault(); origem = a; mostra(i);
        caixa.hidden = false; document.body.classList.add('sem-rolagem');
        caixa.querySelector('.lb-fechar').focus();
      });
    });
    caixa.querySelector('.lb-fechar').addEventListener('click', fecha);
    caixa.querySelector('.lb-ant').addEventListener('click', function () { mostra(atual - 1); });
    caixa.querySelector('.lb-prox').addEventListener('click', function () { mostra(atual + 1); });
    caixa.addEventListener('click', function (ev) { if (ev.target === caixa) fecha(); });
    document.addEventListener('keydown', function (ev) {
      if (caixa.hidden) return;
      if (ev.key === 'Escape') fecha();
      else if (ev.key === 'ArrowLeft' && figs.length > 1) mostra(atual - 1);
      else if (ev.key === 'ArrowRight' && figs.length > 1) mostra(atual + 1);
      else if (ev.key === 'Tab') {
        var vis = botoes.filter(function (b) { return !b.hidden; });
        var p = vis[0], u = vis[vis.length - 1];
        if (ev.shiftKey && document.activeElement === p) { ev.preventDefault(); u.focus(); }
        else if (!ev.shiftKey && document.activeElement === u) { ev.preventDefault(); p.focus(); }
      }
    });
  }

  // Números que contam, barras que crescem e blocos que aparecem ao rolar
  function formata(v, casas) {
    return v.toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
  }
  function conta(el) {
    var alvo = parseFloat(el.getAttribute('data-alvo')), casas = parseInt(el.getAttribute('data-casas') || '0', 10);
    var pre = el.getAttribute('data-pre') || '', suf = el.getAttribute('data-suf') || '', final = el.textContent;
    if (isNaN(alvo)) return;
    var t0 = null;
    function quadro(t) {
      if (t0 === null) t0 = t;
      var p = Math.min(1, (t - t0) / 900), e = 1 - Math.pow(1 - p, 3);
      el.textContent = p < 1 ? pre + formata(alvo * e, casas) + suf : final;
      if (p < 1) requestAnimationFrame(quadro);
    }
    requestAnimationFrame(quadro);
  }
  var vistos = todos('[data-alvo], .barras');
  if (calmo || !('IntersectionObserver' in window)) {
    vistos.forEach(function (el) { el.classList.add('visivel'); });
  } else {
    var io = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (en) {
        if (!en.isIntersecting) return;
        var el = en.target;
        el.classList.add('visivel');
        if (el.hasAttribute('data-alvo')) conta(el);
        io.unobserve(el);
      });
    }, { threshold: 0.2 });
    vistos.forEach(function (el) { io.observe(el); });
    window.addEventListener('scroll', function () {
      var limite = window.innerHeight;
      var io2 = new IntersectionObserver(function (entradas) {
        entradas.forEach(function (en) {
          if (en.isIntersecting) { en.target.classList.add('visivel'); io2.unobserve(en.target); }
        });
      }, { threshold: 0.08 });
      todos('main > .bloco, main .pagina-corpo > .bloco').forEach(function (s) {
        if (s.getBoundingClientRect().top > limite) { s.classList.add('revelar'); io2.observe(s); }
      });
    }, { passive: true, once: true });
  }

  // Aberto no celular pelo proxy HTTPS (rodar\celular.ps1: sites em 9131-9137, sistemas em 9031-9037)? Então os
  // endereços 127.0.0.1 do computador viram o endereço deste mesmo computador na rede (5031 -> 9031, 8031 -> 9131).
  var celular = location.protocol === 'https:' && /^91\d\d$/.test(location.port);
  if (celular) {
    var troca = function (u) {
      var m = /^http:\/\/(?:127\.0\.0\.1|localhost):(50|80)(\d\d)(\/.*)?$/.exec(u || '');
      if (!m) return u;
      return 'https://' + location.hostname + ':' + (m[1] === '50' ? '90' : '91') + m[2] + (m[3] || '/');
    };
    [['a[href]', 'href'], ['form[action]', 'action'], ['[data-sondar]', 'data-sondar']].forEach(function (par) {
      todos(par[0]).forEach(function (el) {
        var antes = el.getAttribute(par[1]), depois = troca(antes);
        if (depois !== antes) el.setAttribute(par[1], depois);
      });
    });
  }

  // Sistema rodando neste computador? (não consulta em navegador automatizado: evita erro de rede nas capturas)
  if (navigator.webdriver !== true) todos('[data-sondar]').forEach(function (el) {
    var st = el.querySelector('.sl-estado');
    var ctl = ('AbortController' in window) ? new AbortController() : null;
    var t = setTimeout(function () { if (ctl) ctl.abort(); }, 2500);
    fetch(el.getAttribute('data-sondar'), { mode: 'no-cors', cache: 'no-store', signal: ctl ? ctl.signal : undefined })
      .then(function () { el.classList.add('no-ar'); if (st) st.textContent = celular ? 'No ar' : 'No ar neste computador'; })
      .catch(function () {
        el.classList.add('fora');
        if (st) st.textContent = celular ? 'Sem resposta: abra o sistema uma vez e aceite o certificado'
                                          : 'Desligado neste computador';
      })
      .then(function () { clearTimeout(t); });
  });

  // v3. Subabas: dica de que há mais para o lado e página atual sempre à vista
  todos('.subabas').forEach(function (s) {
    var trilho = s.querySelector('ul');
    if (!trilho) return;
    function confere() {
      s.classList.toggle('rola-mais', trilho.scrollWidth - trilho.clientWidth - trilho.scrollLeft > 2);
      s.classList.toggle('rola-menos', trilho.scrollLeft > 2);
    }
    var cur = trilho.querySelector('[aria-current="page"]');
    if (cur) {
      var li = cur.parentNode;
      if (li.offsetLeft + li.offsetWidth > trilho.clientWidth) trilho.scrollLeft = li.offsetLeft - 24;
    }
    trilho.addEventListener('scroll', confere, { passive: true });
    window.addEventListener('resize', confere);
    confere();
  });

  // v3. "Nesta página": destaca a seção que está no terço de cima da tela
  var linksIndice = todos('.indice a[href^="#"]');
  if (linksIndice.length) {
    var vistosIds = {}, alvosIndice = [];
    linksIndice.forEach(function (a) {
      var id = decodeURIComponent(a.getAttribute('href').slice(1));
      var h = document.getElementById(id);
      if (h && !vistosIds[id]) { vistosIds[id] = 1; alvosIndice.push(h); }
    });
    var escolhido = null;  // seção escolhida no índice: fica marcada até a pessoa rolar por conta própria
    var marcaIndice = function () {
      if (!alvosIndice.length) return;
      var limite = window.innerHeight * 0.3, ativo = alvosIndice[0];
      alvosIndice.forEach(function (h) { if (h.getBoundingClientRect().top <= limite) ativo = h; });
      var doc = document.documentElement;
      if (window.innerHeight + window.pageYOffset >= doc.scrollHeight - 4) ativo = alvosIndice[alvosIndice.length - 1];
      if (escolhido) ativo = escolhido;
      linksIndice.forEach(function (a) {
        if (a.getAttribute('href') === '#' + ativo.id) a.setAttribute('aria-current', 'true');
        else a.removeAttribute('aria-current');
      });
    };
    if ('IntersectionObserver' in window) {
      var ioIndice = new IntersectionObserver(marcaIndice, { rootMargin: '0px 0px -70% 0px' });
      alvosIndice.forEach(function (h) { ioIndice.observe(h); });
      var fimPagina = document.querySelector('.rodape');
      if (fimPagina) new IntersectionObserver(marcaIndice).observe(fimPagina);
    } else {
      window.addEventListener('scroll', marcaIndice, { passive: true });
    }
    marcaIndice();
    linksIndice.forEach(function (a) {
      a.addEventListener('click', function () {
        escolhido = document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));
        marcaIndice();
        var d = a.closest('details');
        if (d) d.open = false;
      });
    });
    ['wheel', 'touchstart', 'keydown'].forEach(function (tipo) {
      window.addEventListener(tipo, function () { if (escolhido) { escolhido = null; } }, { passive: true });
    });
  }

  // v3. Voltar ao topo: aparece depois de 1,5 tela de rolagem
  var botaoTopo = document.querySelector('.voltar-topo');
  if (botaoTopo) {
    var pendenteTopo = false;
    var confereTopo = function () {
      pendenteTopo = false;
      botaoTopo.hidden = window.pageYOffset < window.innerHeight * 1.5;
    };
    window.addEventListener('scroll', function () {
      if (!pendenteTopo) { pendenteTopo = true; requestAnimationFrame(confereTopo); }
    }, { passive: true });
    botaoTopo.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: calmo ? 'auto' : 'smooth' });
      var alvo = document.getElementById('conteudo');
      if (alvo) {
        if (!alvo.hasAttribute('tabindex')) alvo.setAttribute('tabindex', '-1');
        alvo.focus({ preventScroll: true });
      }
    });
    confereTopo();
  }

  // v3. Glossário: o termo abre a definição (clique, toque ou Enter; Esc fecha; no computador, também ao parar o mouse)
  var termos = todos('button.termo');
  if (termos.length) {
    var pop = document.createElement('div');
    pop.className = 'termo-pop'; pop.id = 'termo-pop'; pop.hidden = true; pop.tabIndex = -1;
    pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-labelledby', 'termo-pop-titulo');
    pop.innerHTML = '<p class="tp-titulo" id="termo-pop-titulo"></p><p class="tp-def"></p>' +
      '<p class="tp-rodape"><a class="tp-link" href="#">Ver no glossário</a>' +
      '<button type="button" class="tp-fechar">Fechar</button></p>';
    document.body.appendChild(pop);
    var aviso = document.createElement('div');
    aviso.className = 'sr'; aviso.setAttribute('aria-live', 'polite');
    document.body.appendChild(aviso);
    var termoAberto = null, porMouse = false, tEntra = null, tSai = null;
    var mouseFino = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
    var posiciona = function () {
      if (!termoAberto) return;
      if (window.matchMedia('(max-width: 600px)').matches) {
        pop.classList.add('folha');
        pop.style.removeProperty('left'); pop.style.removeProperty('top');
        return;
      }
      pop.classList.remove('folha');
      var r = termoAberto.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
      var largura = document.documentElement.clientWidth;
      var x = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), largura - w - 8);
      var y = r.bottom + 8;
      if (y + h > window.innerHeight - 8 && r.top - h - 8 > 8) y = r.top - h - 8;
      pop.style.setProperty('left', Math.round(x) + 'px');
      pop.style.setProperty('top', Math.round(y) + 'px');
    };
    var fechaTermo = function (devolve) {
      if (!termoAberto) return;
      var bt = termoAberto;
      termoAberto = null; pop.hidden = true;
      bt.setAttribute('aria-expanded', 'false');
      if (devolve) bt.focus();
    };
    var abreTermo = function (bt, comFoco) {
      if (termoAberto && termoAberto !== bt) fechaTermo(false);
      termoAberto = bt; porMouse = !comFoco;
      pop.querySelector('.tp-titulo').textContent = bt.getAttribute('data-termo') || bt.textContent;
      pop.querySelector('.tp-def').textContent = bt.getAttribute('data-def') || '';
      var link = pop.querySelector('.tp-link'), destino = bt.getAttribute('data-pagina');
      link.hidden = !destino;
      if (destino) link.setAttribute('href', destino);
      pop.hidden = false;
      bt.setAttribute('aria-expanded', 'true');
      posiciona();
      if (comFoco) {
        pop.focus();
        aviso.textContent = (bt.getAttribute('data-termo') || '') + ': ' + (bt.getAttribute('data-def') || '');
      }
    };
    termos.forEach(function (bt) {
      bt.setAttribute('aria-expanded', 'false');
      bt.setAttribute('aria-haspopup', 'dialog');
      bt.setAttribute('aria-controls', 'termo-pop');
      bt.addEventListener('click', function (ev) {
        ev.stopPropagation();
        if (termoAberto === bt && !porMouse) fechaTermo(true); else abreTermo(bt, true);
      });
      bt.addEventListener('mouseenter', function () {
        if (!mouseFino) return;
        clearTimeout(tSai);
        tEntra = setTimeout(function () { if (!termoAberto || porMouse) abreTermo(bt, false); }, 350);
      });
      bt.addEventListener('mouseleave', function () {
        clearTimeout(tEntra);
        if (porMouse) tSai = setTimeout(function () { if (porMouse) fechaTermo(false); }, 300);
      });
    });
    pop.addEventListener('mouseenter', function () { clearTimeout(tSai); });
    pop.addEventListener('mouseleave', function () {
      if (porMouse) tSai = setTimeout(function () { if (porMouse) fechaTermo(false); }, 300);
    });
    pop.addEventListener('click', function (ev) { ev.stopPropagation(); porMouse = false; });
    pop.querySelector('.tp-fechar').addEventListener('click', function () { fechaTermo(true); });
    pop.addEventListener('focusout', function (ev) {
      var para = ev.relatedTarget;
      if (termoAberto && para && !pop.contains(para) && para !== termoAberto) fechaTermo(false);
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && termoAberto) { ev.preventDefault(); fechaTermo(!porMouse || pop.contains(document.activeElement)); }
    });
    document.addEventListener('click', function () { if (termoAberto) fechaTermo(false); });
    window.addEventListener('resize', posiciona);
    window.addEventListener('scroll', function () { if (termoAberto) posiciona(); }, { passive: true });
  }
})();
