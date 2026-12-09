/* Gaveta de ajuda da tela: botão "?" [data-lp-ajuda] + bloco <script type="application/json">. Trecho LASI, 07/12/2026.
 * Sem dependências e compatível com a CSP estrita: o texto entra com textContent (nada de innerHTML com dados).
 * JSON: {"titulo": "...", "sobre": "Ajuda desta tela", "linhas": ["até 3 frases"],
 *        "links": [{"rotulo": "...", "url": "/rota"}, {"rotulo": "Ver o tour desta tela", "tour": "equipe"},
 *                  {"rotulo": "O que dá para ver", "checklist": ""}]}
 * O valor de data-lp-ajuda é o id do bloco JSON (padrão: lp-ajuda-dados). Esc, Fechar e um clique fora fecham; o foco
 * volta para o "?". Os itens "tour" e "checklist" usam o tour da LASI (data-tour-iniciar / data-tour-checklist): a
 * gaveta fecha antes, para o tour aparecer por cima. */
(function () {
  'use strict';
  var COM_ESQUEMA = /^[a-z][a-z0-9+.-]*:/i;

  function seguro(u) {
    u = String(u == null ? '' : u).trim();
    return (!COM_ESQUEMA.test(u) || /^(https?|mailto):/i.test(u)) ? u : '#';
  }

  function el(tag, cls, txt) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt != null) e.textContent = String(txt);
    return e;
  }

  function ler(id) {
    var bloco = document.getElementById(id);
    if (!bloco) { console.warn('LASI ajuda: bloco JSON #' + id + ' não encontrado'); return null; }
    try { return JSON.parse(bloco.textContent); } catch (e) {
      console.warn('LASI ajuda: JSON inválido em #' + id);
      return null;
    }
  }

  function montar(d, id) {
    var g = el('dialog', 'lp-ajuda');
    g.id = id + '-gaveta';
    g.setAttribute('aria-labelledby', id + '-titulo');
    var caixa = el('div', 'lp-ajuda-caixa');
    var cab = el('div', 'lp-ajuda-cab');
    var tit = el('div');
    tit.appendChild(el('p', 'lp-ajuda-sobre', d.sobre || 'Ajuda desta tela'));
    var h = el('h2', 'lp-ajuda-titulo', d.titulo || document.title);
    h.id = id + '-titulo';
    tit.appendChild(h);
    var fechar = el('button', 'lp-ajuda-fechar', 'Fechar');
    fechar.type = 'button';
    fechar.setAttribute('data-lp-fechar', '');
    cab.appendChild(tit);
    cab.appendChild(fechar);
    caixa.appendChild(cab);
    var linhas = Array.isArray(d.linhas) ? d.linhas : [];
    if (linhas.length > 3) console.warn('LASI ajuda: use até 3 linhas (#' + id + ' tem ' + linhas.length + ')');
    if (linhas.length) {
      var ul = el('ul', 'lp-ajuda-linhas');
      linhas.slice(0, 3).forEach(function (t) { ul.appendChild(el('li', null, t)); });
      caixa.appendChild(ul);
    }
    var links = Array.isArray(d.links) ? d.links : [];
    if (links.length) {
      var lista = el('ul', 'lp-ajuda-links');
      links.forEach(function (l) {
        var a;
        if (l.tour != null) {
          a = el('button', 'lp-ajuda-acao', l.rotulo || 'Ver o tour desta tela');
          a.type = 'button';
          a.setAttribute('data-tour-iniciar', l.tour);
        } else if (l.checklist != null) {
          a = el('button', 'lp-ajuda-acao', l.rotulo || 'O que dá para ver');
          a.type = 'button';
          a.setAttribute('data-tour-checklist', l.checklist);
        } else {
          a = el('a', 'lp-ajuda-acao', l.rotulo || l.url);
          a.href = seguro(l.url);
        }
        var li = el('li');
        li.appendChild(a);
        lista.appendChild(li);
      });
      caixa.appendChild(lista);
    }
    g.appendChild(caixa);
    document.body.appendChild(g);

    var modal = typeof g.showModal === 'function';
    var origem = null, semFoco = false;
    g.lpAbrir = function (bt) {
      if (g.hasAttribute('open')) return;
      origem = bt;
      if (modal) g.showModal(); else g.setAttribute('open', '');
      bt.setAttribute('aria-expanded', 'true');
    };
    function aoFechar() {
      if (origem) {
        origem.setAttribute('aria-expanded', 'false');
        if (!semFoco) origem.focus();
      }
      semFoco = false;
    }
    function fecharG(sem) {
      if (!g.hasAttribute('open')) return;
      semFoco = !!sem;
      if (modal) g.close(); else { g.removeAttribute('open'); aoFechar(); }
    }
    g.addEventListener('close', aoFechar);
    g.addEventListener('click', function (ev) {
      var alvo = ev.target;
      // o conteúdo fica numa caixa interna: clique direto no <dialog> é clique no véu, fora da gaveta
      if (alvo === g || (alvo.closest && alvo.closest('[data-lp-fechar]'))) fecharG(false);
      else if (alvo.closest && alvo.closest('[data-tour-iniciar], [data-tour-checklist]')) fecharG(true);
    });
    if (!modal) {
      document.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape' && g.hasAttribute('open')) fecharG(false);
      });
    }
    return g;
  }

  function iniciar() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-lp-ajuda]'), function (bt) {
      if (bt.getAttribute('data-lp-pronto')) return;
      bt.setAttribute('data-lp-pronto', '1');
      var id = bt.getAttribute('data-lp-ajuda') || 'lp-ajuda-dados';
      var g = document.getElementById(id + '-gaveta');
      if (!g) {
        var d = ler(id);
        if (!d) { bt.hidden = true; return; }
        g = montar(d, id);
      }
      bt.setAttribute('aria-haspopup', 'dialog');
      bt.setAttribute('aria-controls', g.id);
      bt.setAttribute('aria-expanded', 'false');
      bt.addEventListener('click', function () { g.lpAbrir(bt); });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar);
  else iniciar();
})();
