# Bibliotecas de terceiros nesta pasta

Nada aqui é baixado de CDN quando o app roda. Cada pasta tem o texto da licença da biblioteca.

## leaflet/

Leaflet 1.9.4 (BSD-2-Clause), usado pelo mapa da página inicial, das páginas de prédio e sala e das rotas.
Licença em `leaflet/LICENSE.txt`.

## maplibre/

MapLibre GL JS **5.24.1** (BSD-3-Clause), usado pela vista do campus (`/vista`, `/estacionamentos`, `/pesquisa`, `/campus`).

- Origem: pacote npm oficial `maplibre-gl@5.24.1`,
  https://registry.npmjs.org/maplibre-gl/-/maplibre-gl-5.24.1.tgz (publicado em 11/11/2026, dist-tag `latest-5`).
- Integridade do pacote (npm): `sha512-HyiYBwtsbk3L1n1EPLJHWqdoyMiF80n7tEYXFZyu2m1TjvaNx6KMLiFeDdmszt1/mq2zvsR1TJuX/NMu5BonXQ==`
  (sha1 `e2cd747b3703d84e2221b8dac979f20cec0d0f49`), conferida no download em 06/12/2026.
- Arquivos copiados sem mudança de `package/dist/`:

| Arquivo | Bytes | SHA-256 |
|---|---|---|
| `maplibre-gl-csp.js` | 972874 | `2835432eb59578c24e9bc7fbcef6f6f03f2af3f60951b940db875125ff617ddb` |
| `maplibre-gl-csp-worker.js` | 457880 | `58534d0ebbe8535cd22d19eb3739788898667390ab9b22b87edfe55b9c85d0a5` |
| `maplibre-gl.css` | 70024 | `ab1e70d59ec40465bae7e7030da2f3ccf28133fd502e62bd598eefbadfd7a732` |
| `LICENSE.txt` | 5984 | `ee5fc05a0677eaf69601d2c7db0d9ecd6cc27c3abc1d0733bc9ed34707cf8ef2` |

Por que a versão 5 e o build "CSP": o app usa uma Content-Security-Policy sem `unsafe-eval` e sem workers `blob:`.
O build CSP da MapLibre carrega o worker de um arquivo do próprio site (`maplibregl.setWorkerUrl(...)`, liberado por
`worker-src 'self'`). A série 6 (6.21.0 é a mais nova em 06/12/2026) passou a ser só módulo ES e não traz mais os
arquivos `maplibre-gl-csp*.js`; a série 5 continua recebendo correções (dist-tag `latest-5`).

Os arquivos `.map` (mapas de código-fonte) não foram copiados: só o painel de desenvolvedor do navegador pede por eles.

Sem fontes remotas: os rótulos do mapa são marcadores HTML (o estilo não tem `glyphs` nem `sprite`).

Para atualizar: baixe o `.tgz` da versão nova da série 5 no registro do npm, confira o `integrity` publicado, copie os
quatro arquivos de `package/dist/` para `maplibre/` e atualize esta tabela.

## three/

three.js **0.185.0** (r185, MIT), usado só pelo guia 3D ("holograma", `/holograma/...`) e pela camada 3D do guia com
câmera (`/ar`). Pedido da equipe LASI de 07/12/2026. Desde a rodada 6 (08/12/2026) também pela maquete 3D do prédio
(`/maquete/<prédio>`, `static/js/maquete.js`), com os mesmos dois arquivos: os controles de girar, mover e aproximar são
do próprio app, então o `OrbitControls` (em `examples/jsm/controls/` do mesmo pacote) não foi copiado.

- Origem: pacote npm oficial `three@0.185.0`, https://registry.npmjs.org/three/-/three-0.185.0.tgz (publicado em
  25/06/2026). Integridade (npm): `sha512-+yRrcRO2iZa8uzvNNl0d7cL4huhgKgBvVJ0njcTe8xFqZ6DMAFZdCKDP91SEAuj25bNAj7k1QQdf+srZywVK6w==`
  (sha1 `1b60dc42a042712a79961b2a654617fd6bb2503b`), conferida no download em 07/12/2026
  (um script interno da equipe).
- Arquivos copiados sem mudança (build de módulo ES):

| Arquivo | Bytes | SHA-256 |
|---|---|---|
| `three.module.min.js` | 365552 | `86bcee248b64f44bcfc23c331ae74619061957d59cab040171dcb6fb5900beb6` |
| `three.core.min.js` | 385390 | `0e9dd2793e01d0d9eb4f2ab00b4ffcdd4488275ebebee5c31fa8d347bc29f0bf` |
| `LICENSE.txt` | 1081 | `8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc` |

Por que a 0.185.0: a mais nova em 07/12/2026 é a 0.187.0, mas a 0.186 e a 0.187 não trazem mais os arquivos `.min.js`
no pacote do npm (só `three.module.js` e `three.core.js`, 2,1 MB juntos). A 0.185.0 é a mais nova com o build mínimo
oficial (733 KB juntos, cerca de 190 KB com gzip no proxy). `three.module.min.js` importa `./three.core.min.js` por
caminho relativo: os módulos do app importam `../vendor/three/three.module.min.js`, sem import map (a CSP não aceita
script em linha).

O personagem é montado no próprio código (`static/js/holograma_guia3d.js`), sem arquivo glTF: por isso o `GLTFLoader`
(em `examples/jsm/loaders/` do mesmo pacote) não foi copiado. Para trocar o personagem por um modelo glTF, copie
`GLTFLoader.js` e `utils/BufferGeometryUtils.js` da mesma versão, troque o `import ... from 'three'` deles pelo caminho
relativo e registre aqui.

CSP: o build não usa `eval`, `new Function`, workers nem `blob:` (conferido nos dois arquivos em 07/12/2026), então as
páginas do guia 3D não precisam de `unsafe-eval` nem de `worker-src blob:`.

Para atualizar: `python baixar_three.py <versão>` (confere o `integrity` publicado e imprime esta tabela).
