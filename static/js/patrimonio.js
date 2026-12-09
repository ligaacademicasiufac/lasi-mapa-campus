/* Mapa do Campus, pacote C (Acervo): conferência de patrimônio no celular.
   - Marca encontrado, não encontrado ou estado mudou sem recarregar a página (os formulários funcionam sem JavaScript).
   - Lê o código de barras da plaqueta e o QR code da porta com o BarcodeDetector do navegador, a partir de uma foto
     tirada pela câmera do celular (a página não pede acesso à câmera). Sem BarcodeDetector, os botões nem aparecem. */
(function () {
  'use strict';

  function pronto(fn) {
    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', fn); } else { fn(); }
  }

  var FORMATOS = ['code_128', 'code_39', 'code_93', 'codabar', 'ean_13', 'ean_8', 'itf', 'upc_a', 'upc_e', 'qr_code', 'data_matrix'];

  function detector() {
    if (!('BarcodeDetector' in window) || !window.createImageBitmap) { return Promise.resolve(null); }
    var getFormatos = window.BarcodeDetector.getSupportedFormats ? window.BarcodeDetector.getSupportedFormats() : Promise.resolve(FORMATOS);
    return getFormatos.then(function (suportados) {
      var usar = FORMATOS.filter(function (f) { return suportados.indexOf(f) >= 0; });
      return usar.length ? new window.BarcodeDetector({ formats: usar }) : null;
    }).catch(function () { return null; });
  }

  function lerFoto(det, arquivo) {
    return createImageBitmap(arquivo).then(function (img) { return det.detect(img); }).then(function (codigos) {
      return (codigos || []).map(function (c) { return (c.rawValue || '').trim(); }).filter(Boolean);
    });
  }

  function ligarLeitor(botao, entrada, estado, aoLer) {
    if (!botao || !entrada) { return; }
    detector().then(function (det) {
      if (!det) { return; }
      botao.hidden = false;
      botao.addEventListener('click', function () { entrada.value = ''; entrada.click(); });
      entrada.addEventListener('change', function () {
        var arq = entrada.files && entrada.files[0];
        if (!arq) { return; }
        if (estado) { estado.textContent = 'Lendo o código...'; }
        lerFoto(det, arq).then(function (valores) {
          if (!valores.length) {
            if (estado) { estado.textContent = 'Não achei código na foto. Chegue mais perto, com luz, e tente de novo.'; }
            return;
          }
          if (estado) { estado.textContent = ''; }
          aoLer(valores[0]);
        }).catch(function () { if (estado) { estado.textContent = 'Não deu para ler a foto.'; } });
      });
    });
  }

  /* ------------------------------------------------------------------ conferência */
  function conferencia() {
    var barra = document.querySelector('[data-barra-conferencia]');
    var feitos = document.querySelector('[data-feitos]');
    var mensagem = document.querySelector('[data-mensagem]');
    var extras = document.querySelector('[data-lista-extras]');
    var semExtras = document.querySelector('[data-sem-extras]');
    if (!feitos) { return; }

    function atualizarTopo(j) {
      if (typeof j.feitos === 'number') { feitos.textContent = j.feitos + ' de ' + j.total + ' conferidos'; }
      if (barra && typeof j.pct === 'number') { barra.style.width = j.pct + '%'; }
      if (mensagem) { mensagem.textContent = j.mensagem || ''; }
    }

    function aplicar(j) {
      var item = document.querySelector('[data-item="' + (window.CSS && CSS.escape ? CSS.escape(j.tombamento) : j.tombamento) + '"]');
      if (item && j.resultado !== 'outra_sala' && j.resultado !== 'novo') {
        item.setAttribute('data-resultado', j.resultado);
        var marca = item.querySelector('[data-marca]');
        if (marca) { marca.textContent = j.rotulo; }
        item.querySelectorAll('button[aria-pressed]').forEach(function (b) {
          var valor = b.getAttribute('value') || (b.closest('form').querySelector('input[name="resultado"]') || {}).value;
          b.setAttribute('aria-pressed', valor === j.resultado ? 'true' : 'false');
        });
        return;
      }
      if (extras) {
        var li = document.createElement('li');
        li.className = 'item-conferencia';
        li.setAttribute('data-resultado', j.resultado);
        var cab = document.createElement('div');
        cab.className = 'cabeca';
        var t = document.createElement('span');
        t.className = 'tomb';
        t.textContent = j.tombamento;
        var m = document.createElement('span');
        m.className = 'marca-atual';
        m.textContent = j.mensagem || j.rotulo;
        cab.appendChild(t);
        cab.appendChild(m);
        li.appendChild(cab);
        if (j.descricao) {
          var d = document.createElement('span');
          d.className = 'small';
          d.textContent = j.descricao;
          li.appendChild(d);
        }
        extras.insertBefore(li, extras.firstChild);
        if (semExtras) { semExtras.hidden = true; }
      }
    }

    function enviar(form, botao) {
      var fd = new FormData(form);
      if (botao && botao.name) { fd.set(botao.name, botao.value); }
      return fetch(form.action, { method: 'POST', body: fd, credentials: 'same-origin', headers: { Accept: 'application/json' } })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (r) {
          atualizarTopo(r.j);
          if (r.ok) { aplicar(r.j); }
          return r.ok;
        })
        .catch(function () {
          if (mensagem) { mensagem.textContent = 'Sem conexão: a marca não foi salva. Tente de novo.'; }
          return false;
        });
    }

    document.querySelectorAll('form[data-marcar]').forEach(function (form) {
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        enviar(form, ev.submitter || null);
      });
    });

    var ler = document.querySelector('form[data-ler-form]');
    if (ler) {
      var campo = ler.querySelector('[data-tombamento]');
      ler.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var desc = ler.querySelector('[name="descricao"]');
        enviar(ler, null).then(function (ok) {
          if (ok) {
            campo.value = '';
            if (desc) { desc.value = ''; }
            campo.focus();
          } else if (desc && !desc.value) {
            // bem sem cadastro: abre o campo da descrição para dizer o que é
            var dobra = desc.closest('details');
            if (dobra) { dobra.open = true; }
            desc.focus();
          } else {
            campo.focus();
          }
        });
      });
      ligarLeitor(ler.querySelector('[data-ler-codigo]'), ler.querySelector('[data-foto-codigo]'), ler.querySelector('[data-codigo-estado]'),
        function (valor) {
          campo.value = valor.replace(/\s+/g, '');
          campo.focus();
        });
    }
  }

  /* ------------------------------------------------------------------ início: abrir sala ou ler o QR da porta */
  function inicio() {
    var form = document.querySelector('[data-abrir-sala]');
    if (!form) { return; }
    var sel = form.querySelector('[data-sala-escolha]');
    var ir = form.querySelector('[data-ir-sala]');
    var estado = form.querySelector('[data-qr-estado]');
    if (ir && sel) {
      ir.addEventListener('click', function () {
        if (sel.value) { window.location.href = sel.value; } else if (estado) { estado.textContent = 'Escolha a sala na lista.'; }
      });
    }
    ligarLeitor(form.querySelector('[data-ler-qr]'), form.querySelector('[data-foto-qr]'), estado, function (valor) {
      var m = /(Q\d{4,6})\s*$/i.exec(valor);
      if (!m) { if (estado) { estado.textContent = 'Este QR code não é de uma sala do Mapa do Campus.'; } return; }
      window.location.href = form.action + '?codigo=' + encodeURIComponent(m[1].toUpperCase());
    });
  }

  pronto(function () { conferencia(); inicio(); });
})();
