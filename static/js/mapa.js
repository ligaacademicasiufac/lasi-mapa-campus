/* Mapa do Campus: mapas com Leaflet 1.9.4 (static/vendor/leaflet).
   Fundo: tiles do OpenStreetMap quando há internet (data-tiles). Sem internet, ou com TILE_URL=off,
   o mapa desenha as vias, os lagos e o contorno do campus a partir do extrato salvo (/api/mapa.json). */
(function () {
  'use strict';
  var LF = window.L;
  if (!LF) { return; }

  var ATRIB = '© <a href="https://www.openstreetmap.org/copyright" rel="noopener">colaboradores do OpenStreetMap</a>';
  var COR = { tinta: '#4f51c4', escuro: '#3d3fa6', roxo: '#787bf5', p200: '#d6d7fb', p300: '#b9bbf8', cinza: '#a2a2ad' };
  var ESTILO = {
    contorno: { color: COR.roxo, weight: 1.5, dashArray: '6 6', fill: false },
    contornoSemFundo: { color: COR.p300, weight: 1.5, fill: true, fillColor: '#f4f4f9', fillOpacity: 1 },
    predio: { color: COR.tinta, weight: 1.2, fillColor: COR.roxo, fillOpacity: 0.32 },
    semNome: { color: COR.p300, weight: 1, fillColor: COR.p200, fillOpacity: 0.55 },
    estac: { color: COR.cinza, weight: 1, fillColor: '#e6e6ee', fillOpacity: 0.8 },
    corredor: { color: '#8f91e6', weight: 0.8, fillColor: '#c9caf7', fillOpacity: 0.7 },
    agua: { color: '#c5cfe0', weight: 1, fillColor: '#e2e8f2', fillOpacity: 1 },
    lazer: { color: '#cfe3d4', weight: 1, fillColor: '#eaf4ec', fillOpacity: 1 },
    selecionado: { color: COR.escuro, weight: 3, fillColor: COR.tinta, fillOpacity: 0.62 },
    apagado: { opacity: 0.25, fillOpacity: 0.08 }
  };
  var cacheDados = {};

  function carregar(url) {
    if (!cacheDados[url]) {
      cacheDados[url] = fetch(url, { headers: { Accept: 'application/json' } }).then(function (r) {
        if (!r.ok) { throw new Error('HTTP ' + r.status); }
        return r.json();
      });
    }
    return cacheDados[url];
  }

  function esc(t) {
    return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function estiloVia(f, contorno) {
    var t = f.properties.tipo;
    var pe = ['footway', 'path', 'pedestrian', 'steps', 'cycleway'].indexOf(t) >= 0;
    var largura = pe ? 1.6 : (t === 'service' ? 4 : 6);
    if (pe) { return contorno ? { opacity: 0 } : { color: '#9a9aa8', weight: largura, dashArray: '3 4' }; }
    return contorno ? { color: '#d3d3dc', weight: largura + 2, lineCap: 'round' } : { color: '#ffffff', weight: largura, lineCap: 'round' };
  }

  /* Monta o mapa básico. opcoes: { mini, aoClicar(feature, camada) } */
  function montar(el, dados, opcoes) {
    opcoes = opcoes || {};
    var caixa = el.closest('.mapbox') || el.parentElement;
    var limites = LF.latLngBounds(dados.limites[0], dados.limites[1]);
    var mapa = LF.map(el, {
      zoomControl: false, minZoom: 14, maxZoom: 19, zoomSnap: 0.5,
      scrollWheelZoom: !opcoes.mini, dragging: !(opcoes.mini && LF.Browser.mobile),
      maxBounds: limites.pad(1.5), maxBoundsViscosity: 0.8, keyboard: true
    });
    mapa.attributionControl.setPrefix('<a href="https://leafletjs.com" rel="noopener">Leaflet</a>');
    LF.control.zoom({ position: 'topright', zoomInTitle: 'Aproximar', zoomOutTitle: 'Afastar' }).addTo(mapa);
    mapa.createPane('base').style.zIndex = 350;
    mapa.createPane('rotulos').style.zIndex = 450;
    mapa.getPane('rotulos').style.pointerEvents = 'none';

    var tiles = null;
    var urlTiles = el.getAttribute('data-tiles');
    if (urlTiles) {
      tiles = LF.tileLayer(urlTiles, { maxZoom: 19, attribution: ATRIB, crossOrigin: false }).addTo(mapa);
    } else {
      mapa.attributionControl.addAttribution(ATRIB);
    }
    var contorno = dados.contorno ? LF.geoJSON(dados.contorno, { pane: 'base', style: ESTILO.contorno, interactive: false }).addTo(mapa) : null;
    var contexto = LF.layerGroup([
      LF.geoJSON(dados.lazer, { pane: 'base', style: ESTILO.lazer, interactive: false }),
      LF.geoJSON(dados.agua, { pane: 'base', style: ESTILO.agua, interactive: false }),
      LF.geoJSON(dados.vias, { pane: 'base', style: function (f) { return estiloVia(f, true); }, interactive: false }),
      LF.geoJSON(dados.vias, { pane: 'base', style: function (f) { return estiloVia(f, false); }, interactive: false })
    ]);
    LF.geoJSON(dados.corredores, { pane: 'base', style: ESTILO.corredor, interactive: false }).addTo(mapa);

    var porChave = {};
    var estiloDe = function (f) {
      if (f.properties.tipo === 'estacionamento') { return ESTILO.estac; }
      return f.properties.sem_nome ? ESTILO.semNome : ESTILO.predio;
    };
    function ligar(f, camada) {
      var p = f.properties;
      if (p.chave) {
        (porChave[p.chave] = porChave[p.chave] || []).push(camada);
        camada.bindTooltip(esc(p.nome), { sticky: true, direction: 'top', className: 'mapa-dica' });
      }
      camada.on('click', function () { if (opcoes.aoClicar) { opcoes.aoClicar(f, camada); } });
    }
    LF.geoJSON(dados.estacionamentos, { style: estiloDe, onEachFeature: ligar }).addTo(mapa);
    var predios = LF.geoJSON(dados.predios, { style: estiloDe, onEachFeature: ligar }).addTo(mapa);
    var pontos = LF.geoJSON(dados.pontos, {
      pointToLayer: function (f, ll) {
        var oficial = f.properties.ponto === 'oficial';
        return LF.circleMarker(ll, {
          radius: oficial ? 7 : 5, color: '#fff', weight: 2,
          fillColor: oficial ? COR.tinta : (f.properties.ponto === 'parada' ? '#1e7a4c' : '#696973'), fillOpacity: 1
        });
      },
      onEachFeature: function (f, camada) {
        if (f.properties.chave) { (porChave[f.properties.chave] = porChave[f.properties.chave] || []).push(camada); }
        camada.bindTooltip(esc(f.properties.nome || ''), { direction: 'top', className: 'mapa-dica' });
        camada.on('click', function () { if (opcoes.aoClicar) { opcoes.aoClicar(f, camada); } });
      }
    }).addTo(mapa);

    (dados.rotulos || []).forEach(function (r) {
      LF.marker([r.lonlat[1], r.lonlat[0]], {
        pane: 'rotulos', interactive: false, keyboard: false,
        icon: LF.divIcon({ className: 'rotulo', iconSize: null, html: '<span>' + esc(r.codigo) + '</span>' })
      }).addTo(mapa);
    });
    function classeZoom() { caixa.classList.toggle('zoom-baixo', mapa.getZoom() < 17); }
    mapa.on('zoomend', classeZoom);

    // sem fundo: desenha o contexto do extrato salvo
    var semFundo = false;
    var aviso = caixa.querySelector('.mapa-offline');
    function modoSemFundo(ligado, mostrarAviso) {
      if (ligado === semFundo) { return; }
      semFundo = ligado;
      caixa.classList.toggle('sem-fundo', ligado);
      if (aviso) { aviso.hidden = !(ligado && mostrarAviso); }
      if (contorno) { contorno.setStyle(ligado ? ESTILO.contornoSemFundo : ESTILO.contorno); }
      if (ligado) { contexto.addTo(mapa); } else { contexto.remove(); }
    }
    if (!tiles) {
      modoSemFundo(true, false);
    } else {
      var carregados = 0, falhas = 0;
      tiles.on('tileload', function () { carregados += 1; if (semFundo) { modoSemFundo(false); } });
      tiles.on('tileerror', function () { falhas += 1; if (!carregados && falhas >= 2) { modoSemFundo(true, true); } });
      if (navigator.onLine === false) { modoSemFundo(true, true); }
    }

    // destaque
    var marcados = [];
    function limpar() {
      marcados.forEach(function (c) { if (c.setStyle && c.feature) { c.setStyle(estiloDe(c.feature)); } });
      marcados = [];
    }
    function destacar(chave, voar) {
      limpar();
      var camadas = porChave[chave] || [];
      camadas.forEach(function (c) {
        if (c.setStyle && c.feature && c.feature.geometry.type !== 'Point') { c.setStyle(ESTILO.selecionado); c.bringToFront(); marcados.push(c); }
      });
      if (!camadas.length) { return false; }
      var grupo = LF.featureGroup(camadas);
      var b = grupo.getBounds();
      if (voar !== false) {
        var semMovimento = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (semMovimento || voar === 'ja') { mapa.fitBounds(b, { maxZoom: 18, padding: [40, 40] }); } else { mapa.flyToBounds(b, { maxZoom: 18, padding: [40, 40], duration: 0.6 }); }
      }
      return true;
    }
    function filtrar(teste) {
      predios.eachLayer(function (c) {
        var ok = teste(c.feature);
        c.setStyle(ok ? estiloDe(c.feature) : LF.extend({}, estiloDe(c.feature), ESTILO.apagado));
      });
      marcados.forEach(function (c) { c.setStyle(ESTILO.selecionado); });   // o lugar escolhido continua destacado
    }

    // primeira vista: já no lugar certo (assim o navegador não pede tiles de uma vista que vai sumir)
    var foco = opcoes.foco && porChave[opcoes.foco];
    if (opcoes.limites) {
      mapa.fitBounds(opcoes.limites, { padding: [30, 30], maxZoom: 18 });
    } else if (foco && foco.length) {
      mapa.fitBounds(LF.featureGroup(foco).getBounds(), { padding: [40, 40], maxZoom: opcoes.zoomFoco || 18 });
    } else {
      var nucleo = LF.latLngBounds(dados.nucleo[0], dados.nucleo[1]);
      if (el.clientWidth < 600) { mapa.setView(nucleo.getCenter(), 17); } else { mapa.fitBounds(nucleo, { padding: [16, 16] }); }
    }
    classeZoom();
    return { mapa: mapa, destacar: destacar, filtrar: filtrar, porChave: porChave, pontos: pontos, dados: dados };
  }

  /* ---------------- mapa principal: busca, filtros e cartão do lugar escolhido ---------------- */
  function principal(el) {
    var cartao = document.getElementById('selecionado');
    var urlLocal = el.getAttribute('data-url-local');
    var urlRota = el.getAttribute('data-url-rota');
    var ctrl;

    function mostrarCartao(p) {
      if (!cartao) { return; }
      var html;
      // passada de interface: as salas primeiro (link direto para a lista de salas do prédio); no celular o cartão é
      // uma folha por baixo do mapa, com o botão de fechar
      var fechar = '<button type="button" class="btn btn-ghost btn-sm btn-icon cartao-fechar" data-fechar-cartao aria-label="Fechar">×</button>';
      if (p.chave) {
        var nome = esc(p.nome);
        var pagina = urlLocal.replace('__C__', encodeURIComponent(p.chave));
        html = fechar + '<p class="eyebrow">' + (p.codigo ? 'Bloco ' + esc(p.codigo) : 'Selecionado') + '</p>' +
          '<h2 class="cartao-titulo">' + nome + '</h2>' +
          '<div class="row mt-8">' +
          '<a class="btn btn-primary btn-sm" href="' + pagina + '#salas">Ver salas</a>' +
          '<a class="btn btn-secondary btn-sm" href="' + urlRota.replace('__P__', encodeURIComponent('local:' + p.chave)) + '">Como chegar</a>' +
          '<a class="btn btn-ghost btn-sm" href="' + pagina + '">Página do prédio</a></div>';
      } else if (p.ponto) {
        html = fechar + '<p class="eyebrow">Ponto do OpenStreetMap</p><h2 class="cartao-titulo">' + esc(p.nome) + '</h2>';
      } else {
        html = fechar + '<p class="eyebrow">Prédio sem nome</p><h2 class="cartao-titulo">Este prédio ainda não tem nome no OpenStreetMap</h2>';
      }
      cartao.innerHTML = html;
      cartao.hidden = false;
      var b = cartao.querySelector('[data-fechar-cartao]');
      if (b) { b.addEventListener('click', function () { cartao.hidden = true; el.focus({ preventScroll: true }); }); }
    }

    carregar(el.getAttribute('data-api')).then(function (dados) {
      var destaque = el.getAttribute('data-destaque');
      ctrl = montar(el, dados, {
        foco: destaque,
        aoClicar: function (f) {
          var p = f.properties;
          if (p.chave) { ctrl.destacar(p.chave, false); }
          mostrarCartao(p);
        }
      });
      if (destaque && ctrl.destacar(destaque, false)) {
        var camada = (ctrl.porChave[destaque] || [])[0];
        if (camada && camada.feature) { mostrarCartao(camada.feature.properties); }
      }
      var ponto = el.getAttribute('data-ponto');
      if (ponto) {
        ctrl.pontos.eachLayer(function (c) {
          if (c.feature && c.feature.properties.osm === ponto) {
            ctrl.mapa.setView(c.getLatLng(), 18);
            c.openTooltip();
            mostrarCartao(c.feature.properties);
          }
        });
      }
      ligarFiltros(dados);
    }).catch(function () {
      el.innerHTML = '<p class="notice notice-danger">Não deu para carregar o mapa. Use a lista de lugares.</p>';
    });

    function ligarFiltros(dados) {
      var grupo = document.querySelector('[data-filtros]');
      if (!grupo) { return; }
      var comSalas = {};
      (dados.com_salas || []).forEach(function (c) { comSalas[c] = true; });
      grupo.addEventListener('click', function (ev) {
        var b = ev.target.closest('[data-categoria]');
        if (!b) { return; }
        grupo.querySelectorAll('[data-categoria]').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        var cat = b.getAttribute('data-categoria');
        ctrl.filtrar(function (f) {
          if (cat === 'todas') { return true; }
          if (cat === 'com_salas') { return !!comSalas[f.properties.chave]; }
          return f.properties.categoria === cat;
        });
      });
    }

    // busca enquanto digita (a busca sem JavaScript continua funcionando pelo formulário)
    var form = document.querySelector('form[data-busca]');
    var caixa = document.getElementById('resultados');
    if (form && caixa) {
      var campo = form.querySelector('input[name="q"]');
      var tempo = null;
      var ultimo = '';
      campo.addEventListener('input', function () {
        clearTimeout(tempo);
        tempo = setTimeout(function () {
          var q = campo.value.trim();
          if (q === ultimo) { return; }
          ultimo = q;
          if (q.length < 2) { caixa.innerHTML = ''; return; }
          fetch(form.getAttribute('data-busca') + '?q=' + encodeURIComponent(q)).then(function (r) { return r.json(); }).then(function (d) {
            if (campo.value.trim() !== q) { return; }
            if (!d.resultados.length) {
              caixa.innerHTML = '<p class="small">Nada encontrado para "' + esc(q) + '". Tente o código do bloco (ex.: A07).</p>';
              return;
            }
            caixa.innerHTML = '<p class="small muted">' + d.resultados.length + ' resultado(s)</p><ul class="lista-resultados">' +
              d.resultados.map(function (r) {
                return '<li><a href="' + esc(r.url) + '" data-chave="' + esc(r.chave) + '" data-tipo="' + esc(r.tipo) + '">' +
                  '<span><strong>' + esc(r.titulo) + '</strong><span class="small muted">' + esc(r.subtitulo) + '</span></span></a></li>';
              }).join('') + '</ul>';
          }).catch(function () { /* sem rede: o formulário ainda funciona */ });
        }, 250);
      });
    }
    if (caixa) {
      caixa.addEventListener('click', function (ev) {
        var a = ev.target.closest('a[data-tipo="local"]');
        if (!a || !ctrl || ev.ctrlKey || ev.metaKey || ev.shiftKey) { return; }
        var chave = a.getAttribute('data-chave');
        if (ctrl.destacar(chave)) {
          ev.preventDefault();
          var camada = (ctrl.porChave[chave] || [])[0];
          if (camada && camada.feature) { mostrarCartao(camada.feature.properties); }
          if (cartao) { cartao.focus({ preventScroll: true }); }
          if (window.innerWidth < 900) { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
        }
      });
    }
  }

  /* ---------------- mini mapa da página do prédio e da sala ---------------- */
  function mini(el) {
    carregar(el.getAttribute('data-api')).then(function (dados) {
      var chave = el.getAttribute('data-destaque');
      var ctrl = montar(el, dados, { mini: true, foco: chave, zoomFoco: 18 });
      if (chave) { ctrl.destacar(chave, false); }
      var porta = (el.getAttribute('data-porta') || '').split(',');
      if (porta.length === 2 && !isNaN(parseFloat(porta[0])) && !isNaN(parseFloat(porta[1]))) {
        LF.circleMarker([parseFloat(porta[1]), parseFloat(porta[0])], { radius: 7, color: '#fff', weight: 2, fillColor: '#b42318', fillOpacity: 1 })
          .bindTooltip('Porta da sala', { direction: 'top', className: 'mapa-dica' }).addTo(ctrl.mapa);
      }
    }).catch(function () { el.innerHTML = ''; });
  }

  /* ---------------- mapa da rota ---------------- */
  function rota(el) {
    var bruto = document.getElementById('dados-rota');
    var r = {};
    try { r = JSON.parse(bruto ? bruto.textContent : '{}') || {}; } catch (e) { r = {}; }
    carregar(el.getAttribute('data-api')).then(function (dados) {
      var chave = el.getAttribute('data-destaque');
      var temRota = r.linha && r.linha.length > 1;
      var limites = temRota ? LF.latLngBounds(r.linha.map(function (c) { return [c[1], c[0]]; })) : null;
      var ctrl = montar(el, dados, { foco: chave, limites: limites });
      if (chave) { ctrl.destacar(chave, false); }
      if (!temRota || !r.partes || !r.partes.length) { return; }
      r.partes.forEach(function (p) {
        var ll = p.coords.map(function (c) { return [c[1], c[0]]; });
        LF.polyline(ll, { color: '#ffffff', weight: 9, opacity: 0.9, interactive: false }).addTo(ctrl.mapa);
        LF.polyline(ll, p.mapeado ? { color: COR.tinta, weight: 5, interactive: false }
          : { color: COR.tinta, weight: 4, dashArray: '2 8', lineCap: 'round', interactive: false }).addTo(ctrl.mapa);
      });
      var ini = r.linha[0], fim = r.linha[r.linha.length - 1];
      LF.circleMarker([ini[1], ini[0]], { radius: 9, color: '#fff', weight: 3, fillColor: '#1c1c1f', fillOpacity: 1 })
        .bindTooltip('Partida', { permanent: true, direction: 'right', className: 'mapa-dica' }).addTo(ctrl.mapa);
      LF.circleMarker([fim[1], fim[0]], { radius: 9, color: '#fff', weight: 3, fillColor: '#b42318', fillOpacity: 1 })
        .bindTooltip('Chegada', { permanent: true, direction: 'right', className: 'mapa-dica' }).addTo(ctrl.mapa);
    }).catch(function () { /* o passo a passo em texto continua na página */ });
  }

  function iniciar() {
    document.querySelectorAll('[data-mapa]').forEach(function (el) {
      var tipo = el.getAttribute('data-mapa');
      if (tipo === 'principal') { principal(el); } else if (tipo === 'mini') { mini(el); } else if (tipo === 'rota') { rota(el); }
    });
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', iniciar); } else { iniciar(); }
})();
