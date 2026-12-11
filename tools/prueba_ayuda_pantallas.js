// Prueba de ZarisAyuda.pantallaDeUrl (frontend/js/ayuda.js) sin navegador. La corre backend/smoke_ayuda.py:
//   node tools/prueba_ayuda_pantallas.js frontend/js/ayuda.js
const fs = require('fs');
const vm = require('vm');
const ctx = { window: {}, document: {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), ctx);
const Z = ctx.window.ZarisAyuda;
const casos = [
  ['https://zge.zaris.com.ar/frontend/admin_tablas?tabla=agentes', 'bo_maestros'],          // Pages quita el .html
  ['http://localhost:8080/frontend/admin_tablas.html?tabla=agentes', 'bo_maestros'],
  ['https://zge.zaris.com.ar/frontend/admin_tablas', 'bo_maestros'],
  ['https://zge.zaris.com.ar/frontend/admin_tablas_viejo.html', null],
  ['https://zge.zaris.com.ar/web-app/dist/#/reclamos/12', 'bo_reclamo_detalle'],
  ['https://zge.zaris.com.ar/web-app/dist/index.html#/turnos/mesa', 'bo_turnos_mesa'],
  ['https://zge.zaris.com.ar/web-app/dist/index.html#/noticias', 'bo_noticias'],
  ['https://zge.zaris.com.ar/web-app/dist/index.html#/noticias/nueva', 'bo_noticia_form'],
  ['https://zge.zaris.com.ar/web-app/dist/index.html#/noticias/12', 'bo_noticia_form'],
];
let mal = 0;
for (const [url, esperado] of casos) {
  const r = Z.pantallaDeUrl(url);
  const ok = r === esperado;
  if (!ok) mal++;
  console.log(`${ok ? 'OK  ' : 'FAIL'} ${url} → ${r}${ok ? '' : ' (esperado ' + esperado + ')'}`);
}
process.exit(mal ? 1 : 0);
