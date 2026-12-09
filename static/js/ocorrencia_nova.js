/* Ocorrências: formulário em 3 toques (pedido da equipe LASI, 07/12/2026).
   Sem JavaScript tudo aparece junto e o envio funciona. Com JavaScript: uma etapa por vez, a categoria avança sozinha,
   "Usar minha localização" (GPS) e "Marcar no mapa" (MapLibre só quando pedido), fotos comprimidas no navegador
   (até 1600 px, JPEG: a recompressão tira EXIF e GPS; o servidor tira de novo) e envio por fetch. CSP estrita. */
(function () {
  'use strict';

  function iniciar() {
    var form = document.querySelector('[data-oc-form]');
    if (!form || form.getAttribute('data-oc-pronto')) { return; }
    form.setAttribute('data-oc-pronto', '1');
    var passos = Array.prototype.slice.call(form.querySelectorAll('[data-oc-passo]'));
    var progresso = form.querySelector('[data-oc-progresso]');
    var seguranca = document.querySelector('[data-oc-seguranca]');
    var anonima = form.querySelector('[data-oc-anonima]');
    var lon = form.querySelector('[data-oc-lon]'), lat = form.querySelector('[data-oc-lat]');
    var precisao = form.querySelector('[data-oc-precisao]'), origem = form.querySelector('[data-oc-origem]');
    var estado = form.querySelector('[data-oc-lugar-estado]');
    var inputFotos = form.querySelector('[data-oc-fotos]');
    var previas = form.querySelector('[data-oc-previas]');
    var semMovimento = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var fotos = [];
    var atual = 0;
    var temErro = !!document.querySelector('.notice-danger');

    function dizer(t) { if (estado) { estado.textContent = t; } }
    function grupoEscolhido() {
      var r = form.querySelector('input[name="categoria"]:checked');
      return r ? r.getAttribute('data-grupo') : '';
    }
    function temLugar() {
      return (lon && lon.value && lat && lat.value) || !!form.querySelector('input[name="sala"]') ||
        !!(form.querySelector('select[name="local"]') && form.querySelector('select[name="local"]').value);
    }
    function atualizarSeguranca() {
      var seg = grupoEscolhido() === 'seguranca';
      if (seguranca) { seguranca.hidden = !seg; }
      if (anonima) { anonima.hidden = !seg; if (!seg) { anonima.querySelector('input').checked = false; } }
    }
    function mostrar(i, focar) {
      atual = Math.max(0, Math.min(passos.length - 1, i));
      passos.forEach(function (p, k) { p.hidden = k !== atual; });
      if (progresso) {
        progresso.hidden = false;
        progresso.textContent = 'Etapa ' + (atual + 1) + ' de ' + passos.length + ': ' + passos[atual].querySelector('legend').textContent.replace(/^\d+\.\s*/, '');
      }
      if (focar) {
        var alvo = passos[atual].querySelector('legend');
        passos[atual].setAttribute('tabindex', '-1');
        passos[atual].focus({ preventScroll: true });
        passos[atual].scrollIntoView({ block: 'start', behavior: semMovimento ? 'auto' : 'smooth' });
        void alvo;
      }
    }
    // botões Voltar / Continuar em cada etapa
    passos.forEach(function (p, k) {
      var barra = document.createElement('div');
      barra.className = 'row oc-navegar';
      if (k > 0) {
        var v = document.createElement('button');
        v.type = 'button';
        v.className = 'btn btn-ghost';
        v.textContent = 'Voltar';
        v.addEventListener('click', function () { mostrar(k - 1, true); });
        barra.appendChild(v);
      }
      if (k < passos.length - 1) {
        var c = document.createElement('button');
        c.type = 'button';
        c.className = 'btn btn-primary';
        c.textContent = 'Continuar';
        c.addEventListener('click', function () {
          if (k === 0 && !grupoEscolhido()) { aviso(p, 'Escolha o que aconteceu.'); return; }
          if (k === 1 && !temLugar()) { aviso(p, 'Use a sua localização, marque no mapa ou escolha o prédio.'); return; }
          mostrar(k + 1, true);
        });
        barra.appendChild(c);
      }
      if (barra.childNodes.length) {
        var enviar = p.querySelector('.oc-enviar');
        if (enviar) { p.insertBefore(barra, enviar); } else { p.appendChild(barra); }
      }
    });
    function aviso(p, texto) {
      var a = p.querySelector('.oc-aviso-passo');
      if (!a) {
        a = document.createElement('p');
        a.className = 'error-text oc-aviso-passo';
        a.setAttribute('role', 'alert');
        p.appendChild(a);
      }
      a.textContent = texto;
    }

    // toque 1: a categoria avança sozinha
    form.querySelectorAll('input[name="categoria"]').forEach(function (r) {
      r.addEventListener('change', function () {
        atualizarSeguranca();
        if (grupoEscolhido() === 'seguranca') { return; }     // segurança: a faixa de emergência fica à vista; "Continuar" avança
        setTimeout(function () { mostrar(temLugar() && form.querySelector('input[name="sala"]') ? 2 : 1, true); }, semMovimento ? 0 : 160);
      });
    });

    // toque 2: localização do celular
    var gps = form.querySelector('[data-oc-gps]');
    if (gps) {
      if (!('geolocation' in navigator)) { gps.hidden = true; } else {
        gps.addEventListener('click', function () {
          gps.disabled = true;
          dizer('Procurando a sua posição...');
          navigator.geolocation.getCurrentPosition(function (pos) {
            lon.value = pos.coords.longitude.toFixed(7);
            lat.value = pos.coords.latitude.toFixed(7);
            precisao.value = String(Math.round(pos.coords.accuracy));
            origem.value = 'gps';
            gps.disabled = false;
            dizer('Localização pronta (± ' + Math.round(pos.coords.accuracy) + ' m).');
            mostrar(2, true);
          }, function (e) {
            gps.disabled = false;
            dizer(e.code === 1 ? 'O celular não deixou usar a localização. Marque no mapa ou escolha o prédio.' : 'Não deu para achar a posição. Marque no mapa ou escolha o prédio.');
          }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 });
        });
      }
    }
    var local = form.querySelector('select[name="local"]');
    if (local) { local.addEventListener('change', function () { if (local.value && !(lon.value && lat.value)) { dizer('Prédio escolhido.'); } }); }

    // marcar no mapa (MapLibre só carrega aqui)
    var abrir = form.querySelector('[data-oc-mapa-abrir]');
    var picker = form.querySelector('[data-oc-picker]');
    var mapaPicker = null;
    function carregar(tag, atributos) {
      return new Promise(function (ok, erro) {
        var el = document.createElement(tag);
        Object.keys(atributos).forEach(function (k) { el.setAttribute(k, atributos[k]); });
        el.addEventListener('load', ok);
        el.addEventListener('error', erro);
        document.head.appendChild(el);
      });
    }
    if (abrir && picker) {
      abrir.addEventListener('click', function () {
        picker.hidden = false;
        if (mapaPicker) { mapaPicker.resize(); return; }
        abrir.disabled = true;
        dizer('Abrindo o mapa...');
        var pronto = window.maplibregl ? Promise.resolve() : Promise.all([
          carregar('link', { rel: 'stylesheet', href: abrir.getAttribute('data-css') }),
          carregar('script', { src: abrir.getAttribute('data-maplibre') })]);
        pronto.then(function () { return fetch(abrir.getAttribute('data-vista'), { headers: { Accept: 'application/json' } }); })
          .then(function (r) { return r.json(); })
          .then(function (d) {
            var ml = window.maplibregl;
            ml.setWorkerUrl(abrir.getAttribute('data-worker'));
            var c = d.camadas;
            mapaPicker = new ml.Map({
              container: form.querySelector('[data-oc-picker-mapa]'), attributionControl: false, center: d.centro, zoom: 16.4, minZoom: 14, maxZoom: 19.5,
              maxBounds: [[d.limites[0][0] - 0.004, d.limites[0][1] - 0.004], [d.limites[1][0] + 0.004, d.limites[1][1] + 0.004]],
              style: { version: 8, sources: { campus: { type: 'geojson', data: c.campus }, predios: { type: 'geojson', data: c.predios },
                vias: { type: 'geojson', data: c.vias }, verde: { type: 'geojson', data: c.verde }, mascara: { type: 'geojson', data: c.mascara } },
              layers: [{ id: 'fundo', type: 'background', paint: { 'background-color': '#e4e6ee' } },
                { id: 'campus', type: 'fill', source: 'campus', paint: { 'fill-color': '#f1f3ec' } },
                { id: 'verde', type: 'fill', source: 'verde', paint: { 'fill-color': '#d2e7c6' } },
                { id: 'vias', type: 'line', source: 'vias', paint: { 'line-color': '#ffffff', 'line-width': 3 } },
                { id: 'mascara', type: 'fill', source: 'mascara', paint: { 'fill-color': '#e4e6ee' } },
                { id: 'predios', type: 'fill', source: 'predios', paint: { 'fill-color': '#9fa1ee', 'fill-outline-color': '#4f51c4' } }] }
            });
            mapaPicker.addControl(new ml.NavigationControl({ showCompass: false }), 'top-right');
            mapaPicker.addControl(new ml.AttributionControl({ compact: true, customAttribution: '© colaboradores do OpenStreetMap' }), 'bottom-right');
            abrir.disabled = false;
            dizer('Arraste o mapa até o lugar e toque em "Usar este ponto".');
          })
          .catch(function () { abrir.disabled = false; dizer('Não deu para abrir o mapa. Escolha o prédio na lista.'); });
      });
      var usar = form.querySelector('[data-oc-picker-usar]');
      if (usar) {
        usar.addEventListener('click', function () {
          if (!mapaPicker) { return; }
          var c = mapaPicker.getCenter();
          lon.value = c.lng.toFixed(7);
          lat.value = c.lat.toFixed(7);
          precisao.value = '';
          origem.value = 'mapa';
          dizer('Ponto marcado no mapa.');
          picker.hidden = true;
          mostrar(2, true);
        });
      }
    }

    // toque 3: fotos comprimidas no navegador
    function comprimir(arquivo, max, qualidade) {
      return new Promise(function (ok, erro) {
        var url = URL.createObjectURL(arquivo);
        var img = new Image();
        img.addEventListener('load', function () {
          var k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
          var c = document.createElement('canvas');
          c.width = Math.max(1, Math.round(img.naturalWidth * k));
          c.height = Math.max(1, Math.round(img.naturalHeight * k));
          c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
          URL.revokeObjectURL(url);
          c.toBlob(function (b) { if (b) { ok(b); } else { erro(new Error('toBlob')); } }, 'image/jpeg', qualidade);
        });
        img.addEventListener('error', function () { URL.revokeObjectURL(url); erro(new Error('imagem')); });
        img.src = url;
      });
    }
    function prepararFoto(arquivo) {
      return comprimir(arquivo, 1600, 0.8).then(function (b) { return b.size > 1100000 ? comprimir(arquivo, 1280, 0.68) : b; });
    }
    if (inputFotos && previas) {
      inputFotos.addEventListener('change', function () {
        var lista = Array.prototype.slice.call(inputFotos.files || []).slice(0, 3);
        previas.innerHTML = '';
        fotos = [];
        if ((inputFotos.files || []).length > 3) { aviso(passos[2], 'No máximo 3 fotos: ficaram as 3 primeiras.'); }
        Promise.all(lista.map(prepararFoto)).then(function (blobs) {
          fotos = blobs;
          blobs.forEach(function (b, i) {
            var fig = document.createElement('figure');
            var img = document.createElement('img');
            img.src = URL.createObjectURL(b);
            img.alt = 'Prévia da foto ' + (i + 1);
            var cap = document.createElement('figcaption');
            cap.textContent = Math.round(b.size / 1024) + ' KB, sem localização';
            fig.appendChild(img);
            fig.appendChild(cap);
            previas.appendChild(fig);
          });
        }).catch(function () { aviso(passos[2], 'Uma das fotos não abriu. Use JPEG, PNG ou WebP.'); });
      });
    }

    // envio por fetch (com as fotos comprimidas); a resposta com erro troca o conteúdo da página
    var enviando = false;
    form.addEventListener('submit', function (ev) {
      if (!window.fetch || !window.FormData) { return; }
      ev.preventDefault();
      if (enviando) { return; }
      enviando = true;
      var botao = form.querySelector('[data-oc-enviar]');
      if (botao) { botao.setAttribute('aria-busy', 'true'); botao.disabled = true; }
      var fd = new FormData(form);
      fd.delete('fotos');
      fotos.forEach(function (b, i) { fd.append('fotos', b, 'foto-' + (i + 1) + '.jpg'); });
      fetch(form.getAttribute('action') || window.location.href, { method: 'POST', body: fd, credentials: 'same-origin' })
        .then(function (r) {
          if (r.redirected) { window.location.href = r.url; return null; }
          return r.text().then(function (html) {
            var doc = new DOMParser().parseFromString(html, 'text/html');
            var novo = doc.querySelector('main');
            var main = document.querySelector('main');
            if (novo && main) {
              main.innerHTML = novo.innerHTML;
              iniciar();
              var n = main.querySelector('.notice-danger');
              if (n) { n.setAttribute('tabindex', '-1'); n.focus(); }
            }
          });
        })
        .catch(function () {
          enviando = false;
          if (botao) { botao.removeAttribute('aria-busy'); botao.disabled = false; }
          aviso(passos[2], 'Não deu para enviar agora. Confira a conexão e tente de novo.');
        });
    });

    // começo: com erro, tudo aberto onde está o erro; com a sala do QR e a categoria, já na foto
    atualizarSeguranca();
    if (temErro) {
      var comErro = passos.findIndex(function (p) { return p.querySelector('.error-text, [aria-invalid="true"]'); });
      mostrar(comErro >= 0 ? comErro : 0, false);
    } else if (grupoEscolhido() && temLugar()) {
      mostrar(2, false);
    } else if (grupoEscolhido()) {
      mostrar(1, false);
    } else {
      mostrar(0, false);
    }
    form.querySelectorAll('.so-js[hidden]').forEach(function (el) { el.hidden = false; });
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', iniciar); } else { iniciar(); }
})();
