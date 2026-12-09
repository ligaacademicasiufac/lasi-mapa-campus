/* Mapa do Campus, pacote A: formulário de ponto da equipe. "Usar minha posição" (GPS do celular) e "Centro do prédio".
   A posição fica nos campos do formulário e só vai para o servidor quando a pessoa salva. */
(function () {
  'use strict';
  function iniciar() {
    var lat = document.getElementById('lat');
    var lon = document.getElementById('lon');
    var estado = document.querySelector('[data-gps-estado]');
    var gps = document.querySelector('[data-gps-ponto]');
    var centro = document.querySelector('[data-centro-predio]');
    var predio = document.querySelector('[data-predio]');
    if (!lat || !lon) { return; }
    function dizer(t) { if (estado) { estado.textContent = t; } }
    if (gps) {
      if (!('geolocation' in navigator)) { gps.hidden = true; } else {
        gps.addEventListener('click', function () {
          gps.disabled = true;
          dizer('Procurando a posição...');
          navigator.geolocation.getCurrentPosition(function (pos) {
            lat.value = pos.coords.latitude.toFixed(6);
            lon.value = pos.coords.longitude.toFixed(6);
            gps.disabled = false;
            dizer('Posição pronta (precisão de ' + Math.round(pos.coords.accuracy) + ' m).' +
              (pos.coords.accuracy > 25 ? ' Precisão baixa: espere um pouco ao ar livre e tente de novo.' : ''));
          }, function (e) {
            gps.disabled = false;
            dizer(e.code === 1 ? 'O celular não permitiu usar a localização.' : 'Não deu para achar a posição agora.');
          }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
        });
      }
    }
    if (centro && predio) {
      var atualizar = function () { centro.disabled = !predio.value; };
      predio.addEventListener('change', atualizar);
      atualizar();
      centro.addEventListener('click', function () {
        var op = predio.options[predio.selectedIndex];
        var c = op ? (op.getAttribute('data-centro') || '').split(',') : [];
        if (c.length === 2) {
          lon.value = parseFloat(c[0]).toFixed(6);
          lat.value = parseFloat(c[1]).toFixed(6);
          dizer('Centro de ' + op.textContent + '.');
        }
      });
    }
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', iniciar); } else { iniciar(); }
})();
