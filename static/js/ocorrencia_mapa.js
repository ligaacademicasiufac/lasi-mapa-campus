/* Ocorrências: mapa público (pontos e áreas aproximadas) e mapa da equipe (pontos e mapa de calor).
   Base do campus em /api/vista.json (sem tiles de fora). CSP estrita. */
(function () {
  'use strict';
  var caixa = document.querySelector('[data-oc-mapa]');
  if (!caixa || !window.maplibregl) { return; }
  var ml = window.maplibregl;
  var equipe = caixa.getAttribute('data-equipe') === '1';
  var semMovimento = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var ICONES = {
    'droplet': ['M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z'],
    'construction': ['M2 6h20v8H2z', 'M17 14v7', 'M7 14v7', 'M10 14 2.3 6.3', 'm14 6 7.7 7.7', 'm8 6 8 8'],
    'lightbulb': ['M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5', 'M9 18h6', 'M10 22h4'],
    'zap': ['M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z'],
    'shield-alert': ['M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z', 'M12 8v4', 'M12 16h.01'],
    'flag': ['M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528']
  };
  function svg(nome) {
    var ns = 'http://www.w3.org/2000/svg';
    var s = document.createElementNS(ns, 'svg');
    s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('aria-hidden', 'true');
    (ICONES[nome] || ICONES.flag).forEach(function (d) { var p = document.createElementNS(ns, 'path'); p.setAttribute('d', d); s.appendChild(p); });
    return s;
  }
  function marca(classe, rotulo, icone, texto, aoClicar) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'oc-marca ' + classe;
    b.setAttribute('aria-label', rotulo);
    b.title = rotulo;
    b.appendChild(svg(icone));
    if (texto) { var s = document.createElement('span'); s.textContent = texto; b.appendChild(s); }
    b.addEventListener('click', aoClicar);
    return b;
  }
  ml.setWorkerUrl(caixa.getAttribute('data-worker'));
  Promise.all([
    fetch(caixa.getAttribute('data-vista'), { headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); }),
    fetch(caixa.getAttribute('data-api'), { headers: { Accept: 'application/json' }, credentials: 'same-origin' }).then(function (r) { return r.json(); })
  ]).then(function (res) {
    var d = res[0], o = res[1];
    var c = d.camadas;
    var mapa = new ml.Map({
      container: caixa, attributionControl: false, bounds: d.limites, fitBoundsOptions: { padding: 16 }, minZoom: 14, maxZoom: 19.5,
      maxBounds: [[d.limites[0][0] - 0.004, d.limites[0][1] - 0.004], [d.limites[1][0] + 0.004, d.limites[1][1] + 0.004]],
      cooperativeGestures: true, dragRotate: false, fadeDuration: 0,
      // rodada 5 (08/12/2026): os avisos do MapLibre em português (antes "Use two fingers to move the map")
      locale: { 'NavigationControl.ZoomIn': 'Aproximar', 'NavigationControl.ZoomOut': 'Afastar',
        'CooperativeGesturesHandler.WindowsHelpText': 'Use Ctrl e a rolagem para aproximar',
        'CooperativeGesturesHandler.MacHelpText': 'Use ⌘ e a rolagem para aproximar',
        'CooperativeGesturesHandler.MobileHelpText': 'Use dois dedos para mover o mapa' },
      style: { version: 8, sources: { campus: { type: 'geojson', data: c.campus }, predios: { type: 'geojson', data: c.predios },
        vias: { type: 'geojson', data: c.vias }, verde: { type: 'geojson', data: c.verde }, mata: { type: 'geojson', data: c.mata },
        mascara: { type: 'geojson', data: c.mascara } },
      layers: [{ id: 'fundo', type: 'background', paint: { 'background-color': '#e4e6ee' } },
        { id: 'campus', type: 'fill', source: 'campus', paint: { 'fill-color': '#f1f3ec' } },
        { id: 'mata', type: 'fill', source: 'mata', paint: { 'fill-color': '#c4dcb7' } },
        { id: 'verde', type: 'fill', source: 'verde', paint: { 'fill-color': '#d9ebcf' } },
        { id: 'vias', type: 'line', source: 'vias', paint: { 'line-color': '#ffffff', 'line-width': 2.5 } },
        { id: 'mascara', type: 'fill', source: 'mascara', paint: { 'fill-color': '#e4e6ee' } },
        { id: 'predios', type: 'fill', source: 'predios', paint: { 'fill-color': '#c9caf2', 'fill-outline-color': '#8f91e6' } }] }
    });
    mapa.addControl(new ml.NavigationControl({ showCompass: false }), 'top-right');
    mapa.addControl(new ml.AttributionControl({ compact: true, customAttribution: '© colaboradores do OpenStreetMap (ODbL)' }), 'bottom-right');
    mapa.on('load', function () {
      if (equipe) {
        mapa.addSource('oc', { type: 'geojson', data: o });
        mapa.addLayer({ id: 'oc-calor', type: 'heatmap', source: 'oc', maxzoom: 19.5, paint: {
          'heatmap-weight': ['interpolate', ['linear'], ['get', 'peso'], 1, 0.4, 6, 1],
          'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 14, 18, 18, 46], 'heatmap-opacity': 0.75,
          'heatmap-color': ['interpolate', ['linear'], ['heatmap-density'], 0, 'rgba(255,255,255,0)', 0.25, '#fde68a', 0.5, '#fb923c', 0.8, '#dc2626', 1, '#7f1d1d'] } });
        mapa.addLayer({ id: 'oc-pontos', type: 'circle', source: 'oc', paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 14, 4, 18, 9],
          'circle-color': ['match', ['get', 'grupo'], 'seguranca', '#9f1239', 'outro', '#57534e', '#c2410c'],
          'circle-stroke-color': ['case', ['boolean', ['get', 'atrasada'], false], '#111827', '#ffffff'], 'circle-stroke-width': 2 } });
        mapa.on('click', 'oc-pontos', function (ev) { var f = ev.features[0]; if (f) { window.location.href = f.properties.url; } });
        mapa.on('mouseenter', 'oc-pontos', function () { mapa.getCanvas().style.setProperty('cursor', 'pointer'); });
        mapa.on('mouseleave', 'oc-pontos', function () { mapa.getCanvas().style.removeProperty('cursor'); });
        var b = document.querySelector('[data-oc-calor]');
        if (b) {
          b.hidden = false;
          b.addEventListener('click', function () {
            var lig = b.getAttribute('aria-pressed') !== 'true';
            b.setAttribute('aria-pressed', lig ? 'true' : 'false');
            mapa.setLayoutProperty('oc-calor', 'visibility', lig ? 'visible' : 'none');
          });
        }
        caixa.setAttribute('data-oc-pronto', String(o.features.length));
        return;
      }
      mapa.addSource('oc-areas', { type: 'geojson', data: o.areas });
      mapa.addLayer({ id: 'oc-areas', type: 'fill', source: 'oc-areas', paint: { 'fill-color': '#9f1239', 'fill-opacity': 0.14 } });
      mapa.addLayer({ id: 'oc-areas-borda', type: 'line', source: 'oc-areas', paint: { 'line-color': '#9f1239', 'line-width': 1.5, 'line-dasharray': [2, 2] } });
      var marcas = [];
      o.areas.features.forEach(function (f) {
        var p = f.properties;
        var el = marca('grp-seguranca', 'Área aproximada: ' + p.nome, 'shield-alert', p.n > 1 ? String(p.n) : '', function () {
          mapa.flyTo({ center: p.centro, zoom: 17, duration: semMovimento ? 0 : 900 });
        });
        new ml.Marker({ element: el }).setLngLat(p.centro).addTo(mapa);
        marcas.push(el);
      });
      o.pontos.features.forEach(function (f) {
        var p = f.properties;
        var el = marca('grp-' + p.grupo, p.nome + ', ' + p.lugar + ', ' + p.idade, p.icone, p.confirmacoes ? '+' + p.confirmacoes : '',
          function () { window.location.href = p.url; });
        new ml.Marker({ element: el }).setLngLat(f.geometry.coordinates).addTo(mapa);
        marcas.push(el);
      });
      // 08/12/2026: marcas no mesmo lugar ficam uma em cima da outra; a de baixo some até aproximar (a lista abaixo do
      // mapa tem todas). Alvos de toque inteiros (WCAG 2.5.8; o axe apontava "target-size").
      function separar() {
        var ocupados = [];
        marcas.forEach(function (el) {
          el.classList.remove('is-oculta');
          var c = el.getBoundingClientRect();
          if (!c.width || !c.height) { return; }
          var r = [c.left - 2, c.top - 2, c.right + 2, c.bottom + 2];
          if (ocupados.some(function (q) { return !(r[2] < q[0] || r[0] > q[2] || r[3] < q[1] || r[1] > q[3]); })) { el.classList.add('is-oculta'); } else { ocupados.push(r); }
        });
      }
      separar();
      mapa.on('moveend', separar);
      caixa.setAttribute('data-oc-pronto', String(o.pontos.features.length + o.areas.features.length));
    });
  }).catch(function () {
    var p = document.createElement('p');
    p.className = 'notice notice-warn';
    p.textContent = 'Não deu para abrir o mapa agora. A lista abaixo tem as mesmas ocorrências.';
    caixa.appendChild(p);
  });
})();
