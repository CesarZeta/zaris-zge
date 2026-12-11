// ZARIS — Ayuda del personal (base de conocimiento, fase 2, mig 154).
//
// Un panel único, sin dependencias, que montan el shell (index.html), el ingreso (frontend/login.html)
// y el shell de desarrollo (web-app). Se abre encima de la pantalla sin recargarla: lo cargado en un
// formulario del módulo queda intacto. Las respuestas se arman con textContent (texto plano).
//
// PANTALLAS_SHELL es la misma lista que PANTALLAS_INTERNO de backend/app/services/ayuda.py (sin las
// del ingreso); smoke_ayuda.py verifica que coincidan. Una entrada por línea. Rutas React relativas a
// `web-app/dist/index.html#`; el orden importa: las fijas antes que las que tienen un parámetro.
// Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
// Plan: planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md (Task 4)
(function () {
  'use strict';

  var BASE_REACT = 'web-app/dist/index.html#';

  var PANTALLAS_SHELL = [
    { codigo: 'bo_inicio', nombre: 'Inicio', rutas: ['/dashboard'], enlace: '/dashboard' },
    { codigo: 'bo_perfil', nombre: 'Mi perfil', rutas: ['/perfil'], enlace: '/perfil' },
    { codigo: 'bo_emergencias', nombre: 'Emergencias: tablero', rutas: ['/emergencias'], enlace: '/emergencias' },
    { codigo: 'bo_emergencia_recepcion', nombre: 'Emergencias: recepción de llamado', rutas: ['/emergencias/recepcion'], enlace: '/emergencias/recepcion' },
    { codigo: 'bo_emergencia_detalle', nombre: 'Emergencias: detalle de un evento', rutas: ['/emergencias/evento/:id'], enlace: null },
    { codigo: 'bo_reclamos', nombre: 'Reclamos', rutas: ['/reclamos'], enlace: '/reclamos' },
    { codigo: 'bo_reclamo_form', nombre: 'Reclamos: nuevo o editar', rutas: ['/reclamos/nuevo', '/reclamos/:id/editar'], enlace: '/reclamos/nuevo' },
    { codigo: 'bo_reclamo_detalle', nombre: 'Reclamos: detalle', rutas: ['/reclamos/:id'], enlace: null },
    { codigo: 'bo_ot_supervisor', nombre: 'Órdenes de trabajo: mesa del supervisor', rutas: ['/ot', '/ot/supervisor'], enlace: '/ot/supervisor' },
    { codigo: 'bo_ot_agente', nombre: 'Órdenes de trabajo: mesa del agente', rutas: ['/ot/agente'], enlace: '/ot/agente' },
    { codigo: 'bo_ot_auditoria', nombre: 'Órdenes de trabajo: auditoría', rutas: ['/ot/auditoria'], enlace: '/ot/auditoria' },
    { codigo: 'bo_turnos', nombre: 'Turnos: ubicaciones', rutas: ['/turnos'], enlace: '/turnos' },
    { codigo: 'bo_turnos_mesa', nombre: 'Turnos: mesa del día', rutas: ['/turnos/mesa'], enlace: '/turnos/mesa' },
    { codigo: 'bo_turnos_lista', nombre: 'Turnos: listado', rutas: ['/turnos/lista'], enlace: '/turnos/lista' },
    { codigo: 'bo_mis_turnos', nombre: 'Mis turnos', rutas: ['/turnos/mis-turnos'], enlace: '/turnos/mis-turnos' },
    { codigo: 'bo_turnos_agenda', nombre: 'Turnos: agenda', rutas: ['/turnos/agenda'], enlace: '/turnos/agenda' },
    { codigo: 'bo_turnos_atendidos', nombre: 'Turnos: atendidos', rutas: ['/turnos/atendidos'], enlace: '/turnos/atendidos' },
    { codigo: 'bo_turnos_consultas', nombre: 'Turnos: consultas', rutas: ['/turnos/consultas'], enlace: '/turnos/consultas' },
    { codigo: 'bo_turnos_prestaciones', nombre: 'Turnos: prestaciones', rutas: ['/turnos/prestaciones'], enlace: '/turnos/prestaciones' },
    { codigo: 'bo_entradas', nombre: 'Entradas', rutas: ['/entradas'], enlace: '/entradas' },
    { codigo: 'bo_tramites', nombre: 'Trámites: bandeja', rutas: ['/tramites'], enlace: '/tramites' },
    { codigo: 'bo_tramites_mi_bandeja', nombre: 'Trámites: mi bandeja', rutas: ['/tramites/mi-bandeja'], enlace: '/tramites/mi-bandeja' },
    { codigo: 'bo_tramite_nuevo', nombre: 'Trámites: nuevo', rutas: ['/tramites/nuevo'], enlace: '/tramites/nuevo' },
    { codigo: 'bo_tramites_config', nombre: 'Trámites: configuración de tipos', rutas: ['/tramites/config', '/tramites/config/:id'], enlace: '/tramites/config' },
    { codigo: 'bo_tramite_detalle', nombre: 'Trámites: detalle', rutas: ['/tramites/:numero'], enlace: null },
    { codigo: 'bo_agenda', nombre: 'Agenda', rutas: ['/agenda', '/agenda/timeline', '/agenda/mensual'], enlace: '/agenda' },
    { codigo: 'bo_agenda_eventos', nombre: 'Agenda: eventos', rutas: ['/agenda/eventos'], enlace: '/agenda/eventos' },
    { codigo: 'bo_agenda_disponibilidad', nombre: 'Agenda: disponibilidad', rutas: ['/agenda/disponibilidad'], enlace: '/agenda/disponibilidad' },
    { codigo: 'bo_agenda_conflictos', nombre: 'Agenda: conflictos', rutas: ['/agenda/conflictos'], enlace: '/agenda/conflictos' },
    { codigo: 'bo_agenda_config', nombre: 'Agenda: configuración', rutas: ['/agenda/config'], enlace: '/agenda/config' },
    { codigo: 'bo_contactos', nombre: 'Padrón', rutas: ['/contactos'], enlace: '/contactos' },
    { codigo: 'bo_ciudadanos', nombre: 'Padrón: vecinos', rutas: ['/ciudadanos', '/ciudadanos/buscar', '/ciudadanos/listado'], enlace: '/ciudadanos' },
    { codigo: 'bo_ciudadano_ficha', nombre: 'Padrón: ficha de un vecino', rutas: ['/ciudadanos/nuevo', '/ciudadanos/:id', '/ciudadanos/:id/editar', '/ciudadanos/:id/interacciones'], enlace: null },
    { codigo: 'bo_empresas', nombre: 'Padrón: empresas', rutas: ['/empresas', '/empresas/buscar', '/empresas/listado'], enlace: '/empresas' },
    { codigo: 'bo_empresa_ficha', nombre: 'Padrón: ficha de una empresa', rutas: ['/empresas/nuevo', '/empresas/:id', '/empresas/:id/editar', '/empresas/:id/interacciones'], enlace: null },
    { codigo: 'bo_datos', nombre: 'Datos', rutas: ['/bi'], enlace: '/bi' },
    { codigo: 'bo_datos_operativo', nombre: 'Datos: operativo', rutas: ['/bi/operativo', '/bi/operativo/*'], enlace: '/bi/operativo' },
    { codigo: 'bo_datos_ejecutivo', nombre: 'Datos: ejecutivo', rutas: ['/bi/ejecutivo'], enlace: '/bi/ejecutivo' },
    { codigo: 'bo_datos_atencion', nombre: 'Datos: atención', rutas: ['/bi/atencion'], enlace: '/bi/atencion' },
    { codigo: 'bo_datos_vecino360', nombre: 'Datos: Vecino 360', rutas: ['/bi/vecino360'], enlace: '/bi/vecino360' },
    { codigo: 'bo_datos_tramites', nombre: 'Datos: trámites', rutas: ['/bi/tramites/*'], enlace: '/bi/tramites/operativo' },
    { codigo: 'bo_datos_kpi', nombre: 'Datos: KPI de gestión', rutas: ['/bi/kpi'], enlace: '/bi/kpi' },
    { codigo: 'bo_encuestas', nombre: 'Encuestas', rutas: ['/encuestas'], enlace: '/encuestas' },
    { codigo: 'bo_encuestas_contacto', nombre: 'Encuestas: pedidos de contacto', rutas: ['/encuestas/contacto'], enlace: '/encuestas/contacto' },
    { codigo: 'bo_encuestas_envios', nombre: 'Encuestas: envíos', rutas: ['/encuestas/envios'], enlace: '/encuestas/envios' },
    { codigo: 'bo_encuestas_plantillas', nombre: 'Encuestas: plantillas', rutas: ['/encuestas/plantillas'], enlace: '/encuestas/plantillas' },
    { codigo: 'bo_maestros', nombre: 'Maestros', rutas: ['frontend/admin_tablas.html'], enlace: 'frontend/admin_tablas.html' },
    { codigo: 'bo_usuarios', nombre: 'Usuarios', rutas: ['/usuarios', '/usuarios/maestro'], enlace: '/usuarios' },
    { codigo: 'bo_usuarios_modulos', nombre: 'Usuarios: catálogo de módulos', rutas: ['/usuarios/permisos', '/usuarios/modulos'], enlace: '/usuarios/modulos' },
    { codigo: 'bo_accesos_super', nombre: 'Usuarios: accesos del super administrador', rutas: ['/usuarios/accesos-super'], enlace: '/usuarios/accesos-super' },
    { codigo: 'bo_config_sistema', nombre: 'Configuración: sistema', rutas: ['/config', '/config/sistema'], enlace: '/config/sistema' },
    { codigo: 'bo_config_identidad', nombre: 'Configuración: identidad', rutas: ['/config/identidad'], enlace: '/config/identidad' },
    { codigo: 'bo_municipios', nombre: 'Municipios', rutas: ['/municipios'], enlace: '/municipios' },
    { codigo: 'bo_municipio_alta', nombre: 'Municipios: alta', rutas: ['/municipios/alta'], enlace: '/municipios/alta' },
    { codigo: 'bo_super_administradores', nombre: 'Municipios: super administradores', rutas: ['/municipios/super-administradores'], enlace: '/municipios/super-administradores' },
    { codigo: 'bo_municipio_ficha', nombre: 'Municipios: ficha', rutas: ['/municipios/:id'], enlace: null },
    { codigo: 'bo_noticias', nombre: 'Noticias: listado', rutas: ['/noticias'], enlace: '/noticias' },
    { codigo: 'bo_noticia_form', nombre: 'Noticias: nueva o editar', rutas: ['/noticias/nueva', '/noticias/:id'], enlace: '/noticias/nueva' },
    { codigo: 'bo_accesos_hc', nombre: 'Usuarios: accesos a historias clínicas', rutas: ['/usuarios/accesos-historia-clinica'], enlace: '/usuarios/accesos-historia-clinica' }
  ];

  // Pantallas del ingreso (frontend/login.html): las marca el formulario visible, no una ruta.
  var NOMBRES_INGRESO = {
    bo_ingreso: 'Ingreso',
    bo_segundo_factor: 'Código de la app de autenticación',
    bo_vincular_app: 'Vincular la app de autenticación',
    bo_codigo_emergencia: 'Códigos de emergencia',
    bo_recuperar_clave: 'Recuperar la clave',
    bo_recuperar_usuario: 'Recuperar el usuario',
    bo_clave_temporal: 'Cambiar la clave temporal'
  };

  function _segmentos(ruta) { return ruta.split('/').filter(Boolean); }

  function _coincide(patron, ruta) {
    var p = _segmentos(patron), r = _segmentos(ruta);
    for (var i = 0; i < p.length; i++) {
      if (p[i] === '*') return r.length > i;
      if (i >= r.length) return false;
      if (p[i].charAt(0) !== ':' && p[i] !== r[i]) return false;
    }
    return p.length === r.length;
  }

  // Código de pantalla de una URL del iframe (absoluta o relativa), o null si no está en la lista.
  function pantallaDeUrl(url) {
    url = String(url || '');
    // Cloudflare Pages sirve `x.html` como `x` (CLAUDE.md §32): en prod el iframe no trae el .html.
    if (/frontend\/admin_tablas(\.html)?(?=[?#]|$)/i.test(url)) return 'bo_maestros';
    var i = url.indexOf('web-app/dist/');
    if (i === -1) return null;
    var h = url.indexOf('#', i);
    if (h === -1) return null;
    var ruta = url.slice(h + 1).split('?')[0];
    for (var k = 0; k < PANTALLAS_SHELL.length; k++) {
      var p = PANTALLAS_SHELL[k];
      for (var j = 0; j < p.rutas.length; j++) {
        if (p.rutas[j].charAt(0) === '/' && _coincide(p.rutas[j], ruta)) return p.codigo;
      }
    }
    return null;
  }

  // URL del shell a la que lleva «Ir a…», o null si la pantalla no es enlazable.
  function urlDePantalla(codigo) {
    for (var k = 0; k < PANTALLAS_SHELL.length; k++) {
      var p = PANTALLAS_SHELL[k];
      if (p.codigo !== codigo) continue;
      if (!p.enlace) return null;
      return p.enlace.indexOf('frontend/') === 0 ? p.enlace : BASE_REACT + p.enlace;
    }
    return null;
  }

  function nombreDePantalla(codigo) {
    if (NOMBRES_INGRESO[codigo]) return NOMBRES_INGRESO[codigo];
    for (var k = 0; k < PANTALLAS_SHELL.length; k++) {
      if (PANTALLAS_SHELL[k].codigo === codigo) return PANTALLAS_SHELL[k].nombre;
    }
    return '';
  }

  // ── Panel ─────────────────────────────────────────────────────
  var opts = null;
  var dom = null;
  var estado = { abierto: false, pantalla: null, todas: null, temas: [], generacion: 0, temporizador: null };

  function _el(tag, clase, texto) {
    var e = document.createElement(tag);
    if (clase) e.className = clase;
    if (texto != null) e.textContent = texto;
    return e;
  }

  var ICONO_CERRAR = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>';

  function _crear() {
    var fondo = _el('div', 'ayuda-fondo');
    fondo.hidden = true;
    var panel = _el('section', 'ayuda-panel');
    panel.hidden = true;
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-labelledby', 'ayuda-panel-titulo');
    var cab = _el('header', 'ayuda-panel__cab');
    var titulo = _el('h2', 'ayuda-panel__titulo', 'Ayuda');
    titulo.id = 'ayuda-panel-titulo';
    var cerrar = _el('button', 'ayuda-panel__cerrar');
    cerrar.type = 'button';
    cerrar.setAttribute('aria-label', 'Cerrar la ayuda');
    cerrar.innerHTML = ICONO_CERRAR;
    cab.appendChild(titulo);
    cab.appendChild(cerrar);
    var campo = _el('input', 'ayuda-panel__campo');
    campo.type = 'search';
    campo.maxLength = 100;
    campo.placeholder = '¿Qué necesitás saber?';
    campo.setAttribute('aria-label', 'Buscar en la ayuda');
    campo.autocomplete = 'off';
    var cuerpo = _el('div', 'ayuda-panel__cuerpo');
    cuerpo.setAttribute('aria-live', 'polite');
    panel.appendChild(cab);
    panel.appendChild(campo);
    panel.appendChild(cuerpo);
    document.body.appendChild(fondo);
    document.body.appendChild(panel);

    cerrar.addEventListener('click', cerrarPanel);
    fondo.addEventListener('click', cerrarPanel);
    campo.addEventListener('input', function () {
      clearTimeout(estado.temporizador);
      estado.temporizador = setTimeout(_buscar, 250);
    });
    document.addEventListener('keydown', function (e) {
      if (estado.abierto && e.key === 'Escape') { e.preventDefault(); cerrarPanel(); }
    });
    dom = { fondo: fondo, panel: panel, campo: campo, cuerpo: cuerpo };
  }

  function _respuesta(p) {
    var cont = _el('div', 'ayuda-preg__resp');
    String(p.respuesta || '').split(/\n\s*\n/).forEach(function (par) {
      if (par.trim()) cont.appendChild(_el('p', null, par.trim()));
    });
    var url = p.enlace ? urlDePantalla(p.enlace) : null;
    if (url && opts.irA && p.enlace !== estado.pantalla) {
      var ir = _el('button', 'ayuda-preg__ir', p.enlace_texto || 'Ir a la pantalla');
      ir.type = 'button';
      ir.addEventListener('click', function () { cerrarPanel(); opts.irA(p.enlace); });
      cont.appendChild(ir);
    }
    return cont;
  }

  function _pregunta(p) {
    var d = _el('details', 'ayuda-preg');
    d.appendChild(_el('summary', 'ayuda-preg__titulo', p.pregunta));
    d.appendChild(_respuesta(p));
    return d;
  }

  function _seccion(titulo, preguntas) {
    var s = _el('div', 'ayuda-seccion');
    s.appendChild(_el('h3', 'ayuda-seccion__titulo', titulo));
    preguntas.forEach(function (p) { s.appendChild(_pregunta(p)); });
    return s;
  }

  function _temas(preguntas) {
    var s = _el('div', 'ayuda-seccion');
    s.appendChild(_el('h3', 'ayuda-seccion__titulo', 'Todos los temas'));
    estado.temas.forEach(function (t) {
      var del = preguntas.filter(function (p) { return p.tema === t.codigo; });
      if (!del.length) return;
      var d = _el('details', 'ayuda-tema');
      d.appendChild(_el('summary', 'ayuda-tema__titulo', t.nombre + ' (' + del.length + ')'));
      del.forEach(function (p) { d.appendChild(_pregunta(p)); });
      s.appendChild(d);
    });
    return s;
  }

  function _mensaje(texto) {
    dom.cuerpo.replaceChildren(_el('p', 'ayuda-panel__aviso', texto));
  }

  function _pintarInicio() {
    var todas = estado.todas || [];
    var nodos = [];
    var deAca = estado.pantalla ? todas.filter(function (p) { return p.pantalla === estado.pantalla; }) : [];
    if (deAca.length) nodos.push(_seccion('Sobre esta pantalla — ' + nombreDePantalla(estado.pantalla), deAca));
    if (todas.length) nodos.push(_temas(todas));
    if (!nodos.length) return _mensaje('Todavía no hay preguntas de ayuda cargadas.');
    dom.cuerpo.replaceChildren.apply(dom.cuerpo, nodos);
  }

  async function _buscar() {
    var q = dom.campo.value.trim();
    var gen = ++estado.generacion;
    if (!q) {
      if (estado.todas) return _pintarInicio();
    }
    _mensaje('Cargando…');
    try {
      var r = await opts.buscar(q, estado.pantalla);
      if (gen !== estado.generacion || !estado.abierto) return;  // llegó otra búsqueda después
      estado.temas = r.temas || [];
      if (!q) { estado.todas = r.preguntas || []; return _pintarInicio(); }
      var lista = r.preguntas || [];
      if (lista.length) return dom.cuerpo.replaceChildren(_seccion('Resultados', lista));
      var nodos = [_el('p', 'ayuda-panel__aviso', 'No encontramos nada con esas palabras.')];
      if (estado.todas && estado.todas.length) nodos.push(_temas(estado.todas));
      dom.cuerpo.replaceChildren.apply(dom.cuerpo, nodos);
    } catch (e) {
      if (gen !== estado.generacion) return;
      _mensaje('No se pudo cargar la ayuda. Probá de nuevo en un momento.');
    }
  }

  function abrir() {
    if (!opts) return;
    if (!dom) _crear();
    estado.abierto = true;
    estado.todas = null;
    estado.pantalla = opts.pantallaActual ? opts.pantallaActual() : null;
    dom.panel.style.top = (opts.arriba || 0) + 'px';
    dom.panel.style.bottom = (opts.abajo || 0) + 'px';
    dom.fondo.style.top = dom.panel.style.top;
    dom.fondo.style.bottom = dom.panel.style.bottom;
    dom.campo.value = '';
    dom.fondo.hidden = false;
    dom.panel.hidden = false;
    if (opts.boton) opts.boton.setAttribute('aria-expanded', 'true');
    dom.campo.focus();
    _buscar();
  }

  function cerrarPanel() {
    if (!dom || !estado.abierto) return;
    estado.abierto = false;
    estado.generacion++;
    clearTimeout(estado.temporizador);
    dom.panel.hidden = true;
    dom.fondo.hidden = true;
    if (opts.boton) {
      opts.boton.setAttribute('aria-expanded', 'false');
      if (document.contains(opts.boton)) opts.boton.focus();
    }
  }

  // opciones: { boton, buscar(q, pantalla) → Promise<{temas, preguntas}>, pantallaActual() → código|null,
  //             irA?(codigo), arriba?: px, abajo?: px }
  function montar(opciones) {
    opts = opciones;
    if (opts.boton) {
      opts.boton.setAttribute('aria-haspopup', 'dialog');
      opts.boton.setAttribute('aria-expanded', 'false');
      opts.boton.addEventListener('click', function () { estado.abierto ? cerrarPanel() : abrir(); });
    }
  }

  window.ZarisAyuda = {
    montar: montar,
    abrir: abrir,
    cerrar: cerrarPanel,
    pantallaDeUrl: pantallaDeUrl,
    urlDePantalla: urlDePantalla,
    nombreDePantalla: nombreDePantalla
  };
})();
