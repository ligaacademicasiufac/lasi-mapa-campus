// Prévia 3D do andar no editor de plantas (rodada 6, agente Editor, D4). Módulo ES carregado só quando a pessoa abre
// "Prévia do andar": o planta-editor.js põe este arquivo na página e espera o aviso "planta-previa:pronta". O three.js
// vem junto pelo maquete.js (função montarAndar da parte M); a página do editor sem a prévia aberta não baixa nada disso.
import { montarAndar } from './maquete.js';

window.plantaPrevia = { montarAndar };
document.dispatchEvent(new CustomEvent('planta-previa:pronta'));
