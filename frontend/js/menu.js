// ZARIS Shell — acordeón de navegación + datos de sesión

(async function () {

  // ── API base (se usa para identidad y refresh de modulos_permitidos) ──
  const _local = ['localhost', '127.0.0.1', '0.0.0.0'];
  const API = _local.includes(window.location.hostname)
    ? 'http://127.0.0.1:8000'
    : 'https://zaris-api-production-bf0b.up.railway.app';

  // ── Sesión ──────────────────────────────────────────────────
  const session = JSON.parse(localStorage.getItem('zaris_session') || 'null');
  let user      = session?.user;

  // Si la sesion fue cargada antes del feature de permisos por modulo
  // (sin modulos_permitidos), antes del cargo/foto (2026-06-12) o antes de
  // secretaria/equipos (2026-10-20), refresheamos contra /auth/me. Asi un
  // usuario con sesion vieja ve sidebar filtrado y su perfil completo sin re-loguear.
  if (user && (!Array.isArray(user.modulos_permitidos) || user.cargo_nombre === undefined
               || !Array.isArray(user.equipos))) {
    try {
      const token = session?.access_token || session?.state?.accessToken;
      if (token) {
        const res = await fetch(`${API}/api/v1/auth/me`, {
          headers: { 'Authorization': `Bearer ${token}` },
        });
        if (res.ok) {
          const me = await res.json();
          user = { ...user, ...me };
          // Persistir mantiene ambas shapes (§29)
          const updated = {
            ...(session || {}),
            user,
            state: { ...(session?.state || {}), user },
          };
          localStorage.setItem('zaris_session', JSON.stringify(updated));
        }
      }
    } catch (e) { /* fail-open: si no responde, no filtro */ }
  }

  // ── Super administrador (IT-01 F3) ──
  // El municipio en el que opera lo elige el selector del topbar y viaja como header
  // X-Municipio. La clave la comparte el iframe (mismo origen): web-app/src/lib/municipioActivo.ts.
  const MUNICIPIO_ACTIVO_KEY = 'zaris_municipio_activo';
  const esSuper = user?.es_super_admin === true;

  const avatarEl  = document.getElementById('topbar-avatar');
  const contextEl = document.getElementById('topbar-context');
  const infoEl    = document.getElementById('user-menu-info');

  const NIVELES = { 0: 'Super administrador', 1: 'Administrador', 2: 'Supervisor', 3: 'Atención', 4: 'Gestión', 5: 'Consultor' };

  // Escape HTML — el nombre/username viene de la DB y puede contener payloads
  // XSS (alta sin sanitizar). NUNCA interpolar datos de usuario en innerHTML sin esto.
  const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  // Persiste `user` en localStorage manteniendo las dos shapes (§29).
  function _persistUser() {
    try {
      const s = JSON.parse(localStorage.getItem('zaris_session') || 'null') || {};
      const updated = { ...s, user, state: { ...(s.state || {}), user } };
      localStorage.setItem('zaris_session', JSON.stringify(updated));
    } catch (e) { /* ignorar */ }
  }

  // Nombre de pila para la barra: el nombre puede venir como «Apellido, Nombre» (la barra
  // mostraba «Zarini,») o sin apellido («, mikeamigo»).
  function _nombreCorto(nombre) {
    const partes = String(nombre || '').split(',').map(s => s.trim()).filter(Boolean);
    const pila = nombre.includes(',') && partes.length > 1 ? partes[1] : (partes[0] || '');
    return pila.split(/\s+/)[0] || '';
  }
  // Render del usuario en topbar + dropdown. Función (no bloque inline) para
  // poder re-renderizar tras subir la foto sin recargar el shell.
  function _renderUserUI() {
    if (!user) return;
    const name     = (user.nombre || user.username || '').replace(/^\s*,\s*/, '');
    const initials = name.replace(/,/g, ' ').split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0] || '').join('').toUpperCase() || 'ZG';
    const nivel    = NIVELES[user.nivel_acceso] || 'Usuario';
    const cargo    = user.cargo_nombre || '';
    const foto     = user.foto_url || '';
    // Dónde trabaja (pedido 2026-10-20): secretaría, gestión y equipos del agente.
    const secretaria = user.area_nombre || '';
    const gestion    = user.subarea_nombre || '';
    const equipos    = Array.isArray(user.equipos) ? user.equipos.filter(Boolean) : [];
    const equiposTxt = equipos.length
      ? `${equipos.length > 1 ? 'Equipos' : 'Equipo'}: ${equipos.join(', ')}` : '';

    // Avatar: foto si hay (mig 88), sino iniciales.
    const avatarHtml = foto ? `<img src="${esc(foto)}" alt="">` : esc(initials);

    if (avatarEl)  avatarEl.innerHTML = avatarHtml;
    if (contextEl) {
      // En el topbar no entra todo: cargo + gestión en la 2da línea; el detalle
      // completo va en el tooltip y en el dropdown.
      const linea2 = [cargo ? `Cargo: ${cargo}` : '', gestion].filter(Boolean).join(' · ');
      const detalle = [cargo ? `Cargo: ${cargo}` : '', secretaria, gestion ? `Gestión: ${gestion}` : '', equiposTxt]
        .filter(Boolean).join('\n');
      contextEl.title = detalle;
      contextEl.innerHTML =
        `<span><strong>${esc(_nombreCorto(name))}</strong> · ${esc(nivel)}</span>` +
        (linea2 ? `<span class="topbar__context-cargo">${esc(linea2)}</span>` : '');
    }
    if (infoEl) {
      const org = [secretaria, gestion ? `Gestión: ${gestion}` : '', equiposTxt].filter(Boolean);
      infoEl.innerHTML = `
        <div class="user-menu__info-avatar">${avatarHtml}</div>
        <div>
          <div class="user-menu__info-name">${esc(name)}</div>
          <div class="user-menu__info-role">${esc(nivel)}</div>
          ${cargo ? `<div class="user-menu__info-cargo">Cargo: ${esc(cargo)}</div>` : ''}
          ${org.map(t => `<div class="user-menu__info-org">${esc(t)}</div>`).join('')}
        </div>`;
    }
  }
  _renderUserUI();

  // ── User menu dropdown ──────────────────────────────────────
  const trigger  = document.getElementById('user-menu-trigger');
  const dropdown = document.getElementById('user-menu-dropdown');
  const btnLogout = document.getElementById('btn-logout');

  function openMenu()  { dropdown.hidden = false; trigger.setAttribute('aria-expanded', 'true'); }
  function closeMenu() { dropdown.hidden = true;  trigger.setAttribute('aria-expanded', 'false'); }

  if (trigger) {
    trigger.addEventListener('click', function (e) {
      e.stopPropagation();
      dropdown.hidden ? openMenu() : closeMenu();
    });
  }

  document.addEventListener('click', function (e) {
    if (dropdown && !dropdown.hidden && !dropdown.contains(e.target) && e.target !== trigger) {
      closeMenu();
    }
  });

  function _cerrarSesion() {
    localStorage.removeItem('zaris_session');
    window.location.replace('frontend/login.html');
  }

  if (btnLogout) {
    btnLogout.addEventListener('click', _cerrarSesion);
  }

  // ── Foto de perfil (dropdown → "Cambiar foto…") ──────────────
  // Flujo espejo del logo del municipio (§26): el backend firma la URL de
  // upload, el navegador hace PUT del binario directo a Supabase Storage y
  // después se persiste la URL pública en usuarios.foto_url.
  const btnFoto      = document.getElementById('btn-foto');
  const btnFotoLabel = document.getElementById('btn-foto-label');
  const inputFoto    = document.getElementById('input-foto');

  function _setFotoLabel(txt) { if (btnFotoLabel) btnFotoLabel.textContent = txt; }
  function _resetFotoLabel()  { setTimeout(function () { _setFotoLabel('Cambiar foto…'); }, 3000); }

  if (btnFoto && inputFoto) {
    btnFoto.addEventListener('click', function (e) {
      e.stopPropagation();
      inputFoto.click();
    });
    inputFoto.addEventListener('change', async function () {
      const file = inputFoto.files && inputFoto.files[0];
      inputFoto.value = '';
      if (!file) return;
      if (file.type !== 'image/png' && file.type !== 'image/jpeg') {
        _setFotoLabel('Solo PNG o JPG'); _resetFotoLabel(); return;
      }
      if (file.size > 2 * 1024 * 1024) {
        _setFotoLabel('Máximo 2 MB'); _resetFotoLabel(); return;
      }
      _setFotoLabel('Subiendo…');
      try {
        const r1 = await fetch(`${API}/api/v1/auth/me/foto-upload-url`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ..._authHeaders() },
          body: JSON.stringify({ mime_type: file.type, tamano_bytes: file.size }),
        });
        if (!r1.ok) throw new Error('upload-url ' + r1.status);
        const signed = await r1.json();

        const r2 = await fetch(signed.upload_url, {
          method: 'PUT',
          headers: { 'Content-Type': file.type, 'x-upsert': 'true' },
          body: file,
        });
        if (!r2.ok) throw new Error('storage ' + r2.status);

        const r3 = await fetch(`${API}/api/v1/auth/me/foto`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json', ..._authHeaders() },
          body: JSON.stringify({ foto_url: signed.public_url }),
        });
        if (!r3.ok) throw new Error('persist ' + r3.status);

        user = { ...user, foto_url: signed.public_url };
        _persistUser();
        _renderUserUI();
        _setFotoLabel('Foto actualizada');
      } catch (err) {
        _setFotoLabel('Error al subir la foto');
      } finally {
        _resetFotoLabel();
      }
    });
  }

  // ── Modo oscuro (dropdown → toggle) ──────────────────────────
  // El data-theme inicial lo setea el script inline del <head> (sin flash).
  // Acá solo se maneja el toggle + la propagación al iframe del módulo.
  // Cada documento (shell, bundle React, módulos vanilla) también lee
  // localStorage al cargar, así el tema sobrevive a navegaciones del iframe.
  const THEME_KEY   = 'zaris_theme';
  const btnTheme    = document.getElementById('btn-theme');
  const themeSwitch = document.getElementById('theme-switch');

  function _temaActual() {
    try { return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light'; }
    catch (e) { return 'light'; }
  }
  function _aplicarTemaDoc(doc, tema) {
    try {
      if (!doc) return;
      if (tema === 'dark') doc.documentElement.dataset.theme = 'dark';
      else delete doc.documentElement.dataset.theme;
    } catch (e) { /* cross-origin: el doc se auto-aplica via su propio <head> */ }
  }
  function _aplicarTema(tema) {
    try { localStorage.setItem(THEME_KEY, tema); } catch (e) { /* ignorar */ }
    _aplicarTemaDoc(document, tema);
    const fr = document.getElementById('module-frame');
    try { _aplicarTemaDoc(fr && fr.contentWindow && fr.contentWindow.document, tema); } catch (e) { /* ignorar */ }
    if (themeSwitch) themeSwitch.classList.toggle('on', tema === 'dark');
  }

  if (btnTheme) {
    btnTheme.addEventListener('click', function (e) {
      e.stopPropagation();
      _aplicarTema(_temaActual() === 'dark' ? 'light' : 'dark');
    });
  }
  if (themeSwitch) themeSwitch.classList.toggle('on', _temaActual() === 'dark');

  // Re-aplicar el tema cada vez que el iframe navega (belt & suspenders: el
  // documento nuevo ya lo lee de localStorage, pero un HTML viejo cacheado
  // sin el bootstrap quedaría claro sin esto).
  (function () {
    const fr = document.getElementById('module-frame');
    if (!fr) return;
    fr.addEventListener('load', function () {
      try { _aplicarTemaDoc(fr.contentWindow && fr.contentWindow.document, _temaActual()); }
      catch (e) { /* ignorar */ }
    });
  })();

  // ── Mi perfil (dropdown → módulo React #/perfil) ─────────────
  // Datos del usuario, QR/link de la App del vecino y cambio de clave.
  // Se entra desde el ítem «Mi perfil» y también clickeando el bloque de
  // nombre/avatar del dropdown (#user-menu-info).
  function _irAlPerfil() {
    closeMenu();
    window.shellNavigate('web-app/dist/index.html#/perfil');
  }
  const btnPerfil = document.getElementById('btn-perfil');
  if (btnPerfil) btnPerfil.addEventListener('click', _irAlPerfil);
  if (infoEl) infoEl.addEventListener('click', _irAlPerfil);

  // Si el módulo del iframe (same-origin) actualiza la sesión — «Mi perfil»
  // refresca /auth/me y cambia la foto — el navegador dispara `storage` en
  // esta ventana: releemos `user` y re-renderizamos topbar + dropdown sin
  // recargar el shell. No es un canal nuevo iframe→shell: es el storage
  // compartido de siempre (§29).
  window.addEventListener('storage', function (e) {
    if (e.key !== 'zaris_session' || !e.newValue) return;
    try {
      const s = JSON.parse(e.newValue);
      const u = s?.state?.user || s?.user;
      if (u && typeof u === 'object') { user = u; _renderUserUI(); }
    } catch (err) { /* ignorar */ }
  });

  // ── Ayuda (lupa del topbar y menú del usuario → panel de frontend/js/ayuda.js) ──
  // Toma la pantalla del módulo abierto en el iframe (mismo origen) y pide las preguntas de los
  // módulos que la cuenta puede ver, en el municipio de la sesión (base de conocimiento, fase 2).
  if (window.ZarisAyuda) {
    const frameAyuda = document.getElementById('module-frame');
    window.ZarisAyuda.montar({
      boton: document.getElementById('topbar-ayuda'),
      arriba: 52,
      abajo: 30,
      pantallaActual: function () {
        let url = '';
        try { url = frameAyuda.contentWindow.location.href; } catch (e) { url = frameAyuda.getAttribute('src') || ''; }
        return window.ZarisAyuda.pantallaDeUrl(url);
      },
      buscar: async function (q, pantalla) {
        const p = new URLSearchParams();
        if (q) p.set('q', q);
        if (pantalla) p.set('pantalla', pantalla);
        const res = await fetch(`${API}/api/v1/ayuda?${p}`, { headers: _authHeaders() });
        if (res.status === 401) { _cerrarSesion(); throw new Error('Sesión vencida'); }
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      },
      irA: function (codigo) {
        const url = window.ZarisAyuda.urlDePantalla(codigo);
        if (url) window.shellNavigate(url);
      },
    });
    const btnAyuda = document.getElementById('btn-ayuda');
    if (btnAyuda) {
      btnAyuda.addEventListener('click', function () {
        closeMenu();
        window.ZarisAyuda.abrir();
      });
    }
  }

  // ── Auto-logout por inactividad (10 min) ─────────────────────
  // Mantener al usuario logueado mientras trabaja, pero cerrar la sesión si
  // deja el equipo desatendido. El timer se reinicia con cualquier actividad
  // del shell Y del iframe del módulo (ambos same-origin en prod y local).
  // Defensa en profundidad: el guard de <head> impide ver el shell sin sesión;
  // esto cierra la sesión que quedó abierta sin uso.
  //
  // La inactividad es de TODA la aplicación, no de cada pestaña (2026-12-10): las pestañas
  // comparten la sesión (localStorage), así que con dos abiertas la que nadie miraba cerraba
  // la sesión a los 10 min y se la llevaba también a la pestaña en uso, sin ningún 401
  // (hallazgo 10b de la prueba de cierre de IT-01). Cada pestaña anota su última actividad
  // en `zaris_ultima_actividad` (a lo sumo cada 5 s: mousemove dispara decenas por segundo)
  // y, al vencer su timer, mira la de todas antes de cerrar.
  const IDLE_MS = 10 * 60 * 1000;
  const ACTIVIDAD_KEY = 'zaris_ultima_actividad';
  const ACTIVIDAD_CADA_MS = 5000;
  let _idleTimer = null;
  let _ultimaPropia = 0;

  function _ultimaActividad() {
    let compartida = 0;
    try { compartida = Number(localStorage.getItem(ACTIVIDAD_KEY)) || 0; } catch (_) { /* sin storage */ }
    return Math.max(compartida, _ultimaPropia);
  }

  function _programarIdle(ms) {
    clearTimeout(_idleTimer);
    _idleTimer = setTimeout(_revisarIdle, ms);
  }

  function _revisarIdle() {
    const resta = IDLE_MS - (Date.now() - _ultimaActividad());
    if (resta > 1000) { _programarIdle(resta); return; }  // otra pestaña tuvo actividad
    _cerrarSesion();
  }

  function _resetIdle() {
    const ahora = Date.now();
    if (ahora - _ultimaPropia >= ACTIVIDAD_CADA_MS) {
      _ultimaPropia = ahora;
      try { localStorage.setItem(ACTIVIDAD_KEY, String(ahora)); } catch (_) { /* sin storage */ }
      _programarIdle(IDLE_MS);
    }
  }

  // Sesión cerrada en otra pestaña (botón, inactividad o un 401 de su módulo): esta también
  // va al login, en vez de seguir mostrando pantallas que van a fallar.
  window.addEventListener('storage', function (e) {
    if (e.key === 'zaris_session' && e.newValue === null) window.location.replace('frontend/login.html');
  });

  const _idleEvents = ['mousemove', 'mousedown', 'keydown', 'touchstart', 'scroll', 'wheel'];
  _idleEvents.forEach(ev =>
    document.addEventListener(ev, _resetIdle, { passive: true, capture: true })
  );

  // El usuario pasa la mayoría del tiempo dentro del iframe del módulo. Sin
  // escuchar su actividad, lo desloguearíamos aunque esté trabajando. Como el
  // iframe recarga su contenido al navegar entre módulos, re-enganchamos los
  // listeners en cada 'load' del iframe. try/catch por si algún módulo futuro
  // queda cross-origin (entonces solo perdemos la detección fina, no rompe).
  const _frame = document.getElementById('module-frame');
  function _engancharIframe() {
    try {
      const doc = _frame && _frame.contentWindow && _frame.contentWindow.document;
      if (!doc) return;
      _idleEvents.forEach(ev =>
        doc.addEventListener(ev, _resetIdle, { passive: true, capture: true })
      );
    } catch (_) { /* cross-origin: ignorar */ }
  }
  if (_frame) {
    _frame.addEventListener('load', _engancharIframe);
    _engancharIframe();
  }

  _resetIdle();

  // ── Acordeón ─────────────────────────────────────────────────
  document.querySelectorAll('[data-toggle]').forEach(btn => {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      const type   = btn.dataset.toggle;
      const parent = type === 'group'
        ? btn.closest('.nav__group')
        : btn.closest('.nav__item');
      if (!parent) return;
      const isOpen = parent.dataset.open === 'true';
      parent.dataset.open = isOpen ? 'false' : 'true';
      btn.setAttribute('aria-expanded', String(!isOpen));
    });
  });

  // ── Filtrado de modulos por permisos (CLAUDE.md §30) ─────────
  // user.modulos_permitidos viene de /auth/login y /auth/me. Si el usuario
  // tiene una sesion antigua sin ese campo, no filtramos (fail-open en UI;
  // el guard real esta en el backend con `require_modulo`).
  const modulosPermitidos = Array.isArray(user?.modulos_permitidos)
    ? new Set(user.modulos_permitidos)
    : null;

  // Muestra u oculta cada ítem según `permitidos` (y los encabezados que quedan vacíos). Se vuelve
  // a aplicar cuando el super administrador elige un municipio: sus módulos permitidos son los
  // del catálogo global, recortados a los habilitados en el municipio elegido (IT-01 F4).
  function _aplicarPermisos(permitidos) {
    // Soporta el sidebar plano nuevo (.nav-flat__item) y el legacy (.nav__link).
    // Para items con data-modulo-fallback (ej OT: ot_supervisor con fallback a
    // ot_agente/ot_auditoria) basta con que CUALQUIERA de los códigos esté
    // permitido para mostrar el item.
    document.querySelectorAll('.nav-flat__item[data-modulo], .nav__link[data-modulo]').forEach(link => {
      const principal = link.dataset.modulo;
      const fallback = (link.dataset.moduloFallback || '').split(',').map(s => s.trim()).filter(Boolean);
      const todos = [principal, ...fallback];
      link.hidden = !todos.some(m => permitidos.has(m));
    });
    // Ocultar encabezados de sección (.nav-flat__section) cuyos ítems quedaron
    // todos ocultos por permisos — sino el título queda huérfano sobre un bloque
    // vacío. Cada sección "posee" los .nav-flat__item que la siguen hasta el
    // próximo encabezado de sección.
    document.querySelectorAll('.nav-flat__section').forEach(section => {
      let algunoVisible = false;
      let el = section.nextElementSibling;
      while (el && !el.classList.contains('nav-flat__section')) {
        if (el.classList.contains('nav-flat__item') && !el.hidden) {
          algunoVisible = true;
          break;
        }
        el = el.nextElementSibling;
      }
      section.hidden = !algunoVisible;
    });
    // Legacy: ocultar grupos vacios del sidebar viejo
    document.querySelectorAll('.nav__panel, .nav__subpanel').forEach(panel => {
      const visible = panel.querySelectorAll('.nav__link:not([hidden])').length;
      if (visible === 0) {
        const group = panel.closest('.nav__group');
        if (group) group.hidden = true;
      }
    });
  }
  if (modulosPermitidos) _aplicarPermisos(modulosPermitidos);

  // Super administrador: recorta el sidebar a los módulos habilitados del municipio elegido.
  async function _aplicarModulosDelMunicipio() {
    if (!modulosPermitidos) return;
    try {
      const res = await fetch(`${API}/api/v1/config/identidad/actual`, { headers: _authHeaders() });
      if (!res.ok) return;
      const d = await res.json();
      // Backend viejo (sin la lista): no se recorta.
      if (!Array.isArray(d.modulos_habilitados) || !d.modulos_habilitados.length) return;
      const hab = new Set(d.modulos_habilitados);
      _aplicarPermisos(new Set([...modulosPermitidos].filter(m => hab.has(m))));
    } catch (e) { /* queda el sidebar completo */ }
  }

  // ── Shell navigation (iframe) ─────────────────────────────────
  // Un módulo con cambios sin guardar expone `window.zarisConfirmarSalida(seguir)` en su documento (CLAUDE.md
  // §14): el shell se lo pregunta antes de cambiar el iframe y el módulo llama a `seguir` solo si la persona
  // confirma. Sin la función (o si el iframe no es accesible) se navega directo.
  function _salirDelModulo(seguir) {
    const frame = document.getElementById('module-frame');
    try {
      const w = frame && frame.contentWindow;
      if (w && typeof w.zarisConfirmarSalida === 'function') {
        w.zarisConfirmarSalida(seguir);
        return;
      }
    } catch (e) { /* otro origen: se navega directo */ }
    seguir();
  }

  window.shellNavigate = function (url) {
    _salirDelModulo(function () {
      const frame = document.getElementById('module-frame');
      if (frame) frame.src = url || 'web-app/dist/index.html#/dashboard';
      _marcarItemDe(url);  // un salto entre módulos (ej. «Abrir» desde Interacciones) marca el destino
    });
  };

  // Handler para links del sidebar plano (nav-flat__item) y legacy (nav__link). La marca del ítem la pone
  // shellNavigate cuando la navegación sigue (con cambios sin guardar, el módulo puede frenarla).
  document.querySelectorAll('.nav-flat__item[href], .nav__link[href]').forEach(link => {
    link.addEventListener('click', function (e) {
      e.preventDefault();
      const href = link.getAttribute('href');
      _salirDelModulo(function () {
        document.querySelectorAll('.nav-flat__item, .nav__link').forEach(l => l.classList.remove('active'));
        link.classList.add('active');
        const frame = document.getElementById('module-frame');
        if (frame) frame.src = href;
      });
    });
  });

  // ── Identidad del topbar (nombre/logo municipio) ──
  // GET /api/v1/config/identidad es publico. Cualquier valor que falle queda
  // con los defaults del HTML. El nombre de la app ("GESTIÓN ESTADO") es
  // hardcoded del producto, no editable por usuario.
  (async function cargarIdentidad() {
    // El super administrador ve la identidad del municipio que eligió (la pinta el selector).
    if (esSuper) {
      const btnAlta = document.getElementById('topbar-altavecino');
      if (btnAlta) btnAlta.hidden = true;
      // Sin municipio elegido el iframe arranca vacío (index.html): si la elección no se pudo hacer, el inicio.
      _initSelectorMunicipio().finally(function () {
        const frame = document.getElementById('module-frame');
        if (frame && !frame.getAttribute('src')) window.shellNavigate('web-app/dist/index.html#/dashboard');
      });
      return;
    }
    try {
      const res = await fetch(`${API}/api/v1/config/identidad`);
      if (!res.ok) return;
      const data = await res.json();
      const muniNombreEl = document.getElementById('topbar-muni-nombre');
      const muniLogoEl = document.getElementById('topbar-muni-logo');
      if (muniNombreEl && data.municipio_nombre) muniNombreEl.textContent = data.municipio_nombre;
      if (muniLogoEl && data.municipio_logo_url) {
        muniLogoEl.src = data.municipio_logo_url;
        muniLogoEl.hidden = false;
        // Si la imagen falla al cargar, la ocultamos para no mostrar el icono roto.
        muniLogoEl.addEventListener('error', () => { muniLogoEl.hidden = true; }, { once: true });
      }
      // IT-05: la dirección del portal del vecino habilita el botón "Alta vecino" del topbar.
      _initAltaVecino(data.municipio_slug, data.app_vecinos_url);
    } catch (e) { /* fail-open: defaults del HTML */ }
  })();

  // ── Compartir alta de vecino (URL + QR) — IT-05 ───────────────────
  // El botón del topbar abre un modal con el enlace al registro y su QR. El registro vive en
  // el portal del vecino del municipio; sin esa dirección, el botón se oculta.
  function _initAltaVecino(slug, portal) {
    const btn = document.getElementById('topbar-altavecino');
    if (!btn) return;
    if (!/^https?:\/\//.test(portal || '')) { btn.hidden = true; return; }

    const url = `${portal.replace(/\/+$/, '')}/registro`;

    const overlay = document.getElementById('altavecino-overlay');
    const urlEl = document.getElementById('altavecino-url');
    const canvas = document.getElementById('altavecino-canvas');
    const abrir = document.getElementById('altavecino-abrir');
    const copiar = document.getElementById('altavecino-copiar');
    const descargar = document.getElementById('altavecino-descargar');
    const cerrar = document.getElementById('altavecino-close');
    if (!overlay || !urlEl || !canvas) return;

    urlEl.textContent = url;
    if (abrir) abrir.href = url;
    let qrPintado = false;

    function abrirModal() {
      overlay.hidden = false;
      // Pintar el QR una sola vez (la lib ZarisQR viene de qrcode.bundle.js).
      if (!qrPintado && window.ZarisQR) {
        try { window.ZarisQR.toCanvas(canvas, url, { width: 200, margin: 2 }); qrPintado = true; }
        catch (e) { /* si falla el QR, el enlace + copiar siguen sirviendo */ }
      }
    }
    function cerrarModal() { overlay.hidden = true; }

    btn.addEventListener('click', abrirModal);
    if (cerrar) cerrar.addEventListener('click', cerrarModal);
    overlay.addEventListener('click', (e) => { if (e.target === overlay) cerrarModal(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !overlay.hidden) cerrarModal(); });

    if (copiar) copiar.addEventListener('click', async () => {
      const prev = copiar.textContent;
      try { await navigator.clipboard.writeText(url); }
      catch (e) {
        const ta = document.createElement('textarea');
        ta.value = url; document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); } catch (_) {}
        document.body.removeChild(ta);
      }
      copiar.textContent = 'Copiado';
      setTimeout(() => { copiar.textContent = prev; }, 1800);
    });

    if (descargar) descargar.addEventListener('click', () => {
      try {
        const a = document.createElement('a');
        a.href = canvas.toDataURL('image/png');
        a.download = `registro-vecino-${slug || 'municipio'}.png`;
        document.body.appendChild(a); a.click(); document.body.removeChild(a);
      } catch (e) { /* noop */ }
    });
  }

  // ── Campana de notificaciones ─────────────────────────────────
  // Conectada a /api/v1/notificaciones (entregado 2026-05-18).
  // Polling cada 30s. Click en item: marca leida + navega al recurso.
  // Botón ✓ por item: marca leída SIN navegar; "Marcar todas como leídas" en el
  // header (pedido 2026-10-20: mirar una notificación no la marcaba).
  function _authToken() {
    const s = JSON.parse(localStorage.getItem('zaris_session') || 'null');
    return s?.state?.accessToken ?? s?.access_token ?? null;
  }
  function _authHeaders() {
    const t = _authToken();
    const h = t ? { 'Authorization': `Bearer ${t}` } : {};
    const m = esSuper ? localStorage.getItem(MUNICIPIO_ACTIVO_KEY) : null;
    if (m) h['X-Municipio'] = m;
    return h;
  }

  // ── Selector de municipio del super administrador (IT-01 F3) ──
  // Al entrar: la lista de municipios activos; queda elegido el guardado o, si no hay (o ya no
  // está activo), el de las direcciones sin prefijo. Cada elección se registra en el backend
  // (POST /super/seleccion, que devuelve la identidad para el topbar) y recarga el módulo.
  function _pintarMunicipio(nombre, logoUrl) {
    const nombreEl = document.getElementById('topbar-muni-nombre');
    const logoEl = document.getElementById('topbar-muni-logo');
    if (nombreEl) nombreEl.textContent = nombre || '';
    if (logoEl) {
      if (logoUrl) { logoEl.src = logoUrl; logoEl.hidden = false; } else { logoEl.hidden = true; }
    }
  }
  async function _seleccionarMunicipio(id, recargar) {
    try {
      const res = await fetch(`${API}/api/v1/super/seleccion`, {
        method: 'POST',
        headers: { ..._authHeaders(), 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_municipio: Number(id) }),
      });
      if (!res.ok) return false;
      const data = await res.json();
      localStorage.setItem(MUNICIPIO_ACTIVO_KEY, String(data.id_municipio));
      _pintarMunicipio(data.nombre, data.logo_url);
      await _aplicarModulosDelMunicipio();
      // El query param fuerza la recarga aunque el hash sea el mismo.
      if (recargar) window.shellNavigate(`web-app/dist/index.html?m=${data.id_municipio}#/dashboard`);
      return true;
    } catch (e) { return false; }
  }
  async function _initSelectorMunicipio() {
    const wrap = document.getElementById('topbar-municipio-wrap');
    const sel = document.getElementById('topbar-municipio');
    if (!wrap || !sel) return;
    let lista = [];
    try {
      const res = await fetch(`${API}/api/v1/super/municipios`, { headers: _authHeaders() });
      if (!res.ok) return;
      // IT-01 F4: sin los de baja; el modelo sí (el super cura sus catálogos). Backend viejo: `activo`.
      lista = (await res.json()).filter(m => (m.estado ? m.estado !== 'baja' : m.activo));
    } catch (e) { return; }
    if (!lista.length) return;
    // Agrupado por país y provincia, en el orden en que lo devuelve el backend.
    const grupoDe = m => (m.estado === 'modelo' ? 'Modelo'
      : `${m.pais_nombre || m.codigo_pais || ''} · ${m.provincia_nombre || 'sin provincia'}`);
    const etiqueta = m => (m.estado === 'modelo' ? `Modelo — ${m.nombre}` : m.nombre);
    const grupos = [...new Set(lista.map(grupoDe))];
    sel.innerHTML = grupos.map(g => `<optgroup label="${esc(g).replace(/"/g, '&quot;')}">`
      + lista.filter(m => grupoDe(m) === g)
          .map(m => `<option value="${m.id_municipio}">${esc(etiqueta(m))}</option>`).join('')
      + '</optgroup>').join('');
    const previo = localStorage.getItem(MUNICIPIO_ACTIVO_KEY);
    // Sin elección en esta sesión: el municipio de la dirección (`<sub>.zge.zaris.com.ar`);
    // en la dirección sin prefijo, el de `direccion_base` (San Andrés, el de prueba y demo).
    const sub = (location.hostname.match(/^([a-z0-9-]+)\.zge\.zaris\.com\.ar$/i) || [])[1];
    const deLaDireccion = (sub && lista.find(m => (m.subdominio || '').toLowerCase() === sub.toLowerCase()))
      || lista.find(m => m.direccion_base) || lista[0];
    const elegido = lista.some(m => String(m.id_municipio) === previo)
      ? previo
      : String(deLaDireccion.id_municipio);
    sel.value = elegido;
    wrap.hidden = false;
    // Primera vez (o el guardado ya no vale): el módulo cargó sin municipio, se recarga.
    await _seleccionarMunicipio(elegido, previo !== elegido);
    sel.addEventListener('change', () => _seleccionarMunicipio(sel.value, true));

    // Otra pestaña cambió de municipio (la elección ya la registró ella): esta la sigue, repinta
    // la identidad y recarga el módulo. Sin esto la pantalla mostraba un municipio y cada request
    // salía con el header del otro (I2 de la revisión final de F3).
    window.addEventListener('storage', async function (e) {
      if (e.key !== MUNICIPIO_ACTIVO_KEY || !e.newValue || e.newValue === sel.value) return;
      const id = e.newValue;
      const m = lista.find(x => String(x.id_municipio) === id);
      sel.value = id;
      _pintarMunicipio(m ? m.nombre : '', null);
      try {
        const res = await fetch(`${API}/api/v1/config/identidad/actual`, { headers: _authHeaders() });
        if (res.ok) {
          const d = await res.json();
          _pintarMunicipio(d.municipio_nombre || (m && m.nombre), d.municipio_logo_url);
        }
      } catch (err) { /* queda el nombre de la lista */ }
      await _aplicarModulosDelMunicipio();
      window.shellNavigate(`web-app/dist/index.html?m=${id}#/dashboard`);
    });
  }
  function _fmtFechaRelativa(iso) {
    const d = new Date(iso);
    const diffMin = Math.round((Date.now() - d.getTime()) / 60000);
    if (diffMin < 1) return 'ahora';
    if (diffMin < 60) return `hace ${diffMin} min`;
    const diffHr = Math.round(diffMin / 60);
    if (diffHr < 24) return `hace ${diffHr} h`;
    return d.toLocaleDateString('es-AR', { day: '2-digit', month: 'short' });
  }
  function _escapeHtml(s) {
    return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  // Ítems cargados en el dropdown: el ✓ y "Marcar todas" re-renderizan desde acá
  // sin volver a pedir la lista.
  let _notifItems = [];
  // Último contador del backend: puede haber no leídas más viejas que las 20
  // que muestra la lista, y "Marcar todas" tiene que seguir disponible.
  let _noLeidas = 0;
  const _ICONO_CHECK = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>';
  function _actualizarMarkAll() {
    const markAll = document.getElementById('notif-menu-mark-all');
    if (markAll) markAll.disabled = !(_noLeidas > 0 || _notifItems.some(n => !n.leida));
  }
  function _renderNotifList(items) {
    _notifItems = items || [];
    const list = document.getElementById('notif-menu-list');
    _actualizarMarkAll();
    if (!list) return;
    if (_notifItems.length === 0) {
      list.innerHTML = '<p class="notif-menu__empty">Sin notificaciones</p>';
      return;
    }
    list.innerHTML = _notifItems.map(n => {
      const cls = n.leida ? 'notif-menu__row' : 'notif-menu__row notif-menu__row--unread';
      const dot = n.leida ? '' : '<span class="notif-menu__dot" aria-label="No leída"></span>';
      const msg = n.mensaje ? `<p class="notif-menu__item-msg">${_escapeHtml(n.mensaje)}</p>` : '';
      const mark = n.leida ? '' :
        `<button type="button" class="notif-menu__mark" data-mark="${n.id_notificacion}" title="Marcar como leída" aria-label="Marcar como leída">${_ICONO_CHECK}</button>`;
      return `<div class="${cls}">
        <button type="button" class="notif-menu__item" data-id="${n.id_notificacion}" data-url="${_escapeHtml(n.url_destino || '')}">
          <div class="notif-menu__item-body">
            <p class="notif-menu__item-title">${_escapeHtml(n.titulo)}</p>
            ${msg}
            <p class="notif-menu__item-date">${_escapeHtml(_fmtFechaRelativa(n.fecha_alta))}</p>
          </div>
          ${dot}
        </button>
        ${mark}
      </div>`;
    }).join('');
    // Bind click handlers (event delegation seria mas limpia pero esto es chico)
    list.querySelectorAll('.notif-menu__item').forEach(btn => {
      btn.addEventListener('click', () => _onClickNotif(parseInt(btn.dataset.id, 10), btn.dataset.url));
    });
    list.querySelectorAll('.notif-menu__mark').forEach(btn => {
      // stopPropagation: el re-render saca el botón del DOM y el click-outside
      // del document cerraría el dropdown (dd.contains(target) da false).
      btn.addEventListener('click', (e) => { e.stopPropagation(); void _marcarLeida(parseInt(btn.dataset.mark, 10), btn); });
    });
  }
  async function _marcarLeida(id, btn) {
    if (btn) btn.disabled = true;
    try {
      const res = await fetch(`${API}/api/v1/notificaciones/${id}/leer`, { method: 'PATCH', headers: _authHeaders() });
      // 404 = no existe o ya estaba leída en un backend viejo: igual sale de la lista de pendientes.
      if (!res.ok && res.status !== 404) throw new Error(`HTTP ${res.status}`);
      _notifItems = _notifItems.map(n => n.id_notificacion === id ? { ...n, leida: true } : n);
      _renderNotifList(_notifItems);
    } catch (e) {
      if (btn) { btn.disabled = false; btn.title = 'No se pudo marcar. Probá de nuevo.'; btn.classList.add('notif-menu__mark--error'); }
    }
    void _refrescarNotifBadge();
  }
  async function _onClickNotif(id, url) {
    const item = _notifItems.find(n => n.id_notificacion === id);
    if (!item || !item.leida) {
      try {
        await fetch(`${API}/api/v1/notificaciones/${id}/leer`, { method: 'PATCH', headers: _authHeaders() });
      } catch (e) { /* fail-open */ }
    }
    _closeNotif();
    void _refrescarNotifBadge();
    if (url && url.startsWith('#/')) {
      // Navegar el iframe al bundle React. El shell vanilla mantiene contexto.
      window.shellNavigate(`web-app/dist/index.html${url}`);
    } else if (url && /^frontend\/[a-z0-9_-]+\.html(\?[^#]*)?$/i.test(url)) {
      // Módulo vanilla (ej. «agente nuevo» → Maestros → Agentes, 2026-10-20).
      window.shellNavigate(url);
    }
  }
  async function _refrescarNotifBadge() {
    const badge = document.getElementById('topbar-bell-badge');
    if (!badge || !_authToken()) return;
    try {
      const res = await fetch(`${API}/api/v1/notificaciones/count`, { headers: _authHeaders() });
      if (!res.ok) { badge.hidden = true; return; }
      const data = await res.json();
      const n = data?.no_leidas ?? 0;
      _noLeidas = n;
      _actualizarMarkAll();
      if (n > 0) {
        badge.textContent = n > 9 ? '9+' : String(n);
        badge.hidden = false;
      } else {
        badge.hidden = true;
      }
    } catch (e) { /* fail-open: dejar oculto */ }
  }
  async function _cargarNotifLista() {
    const list = document.getElementById('notif-menu-list');
    if (!list || !_authToken()) return;
    list.innerHTML = '<p class="notif-menu__empty">Cargando…</p>';
    // Timeout duro: si el fetch o el res.json() se cuelgan (red lenta, proxy,
    // Railway cold-start), abortamos a los 12s para no dejar "Cargando…" eterno.
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 12000);
    try {
      const res = await fetch(`${API}/api/v1/notificaciones?limit=20`, {
        headers: _authHeaders(),
        signal: ctrl.signal,
      });
      if (!res.ok) { list.innerHTML = '<p class="notif-menu__empty">Error al cargar</p>'; return; }
      const data = await res.json();
      _renderNotifList(data?.items || []);
    } catch (e) {
      const msg = e && e.name === 'AbortError'
        ? 'No se pudo cargar (tiempo agotado)'
        : 'Sin conexion';
      list.innerHTML = `<p class="notif-menu__empty">${msg}</p>`;
    } finally {
      clearTimeout(timer);
    }
  }
  // Cierre del dropdown: el contenido del shell es un <iframe>, y los clicks
  // dentro del iframe NO se propagan al document del shell, asi que el listener
  // click-outside del shell por si solo no alcanza. Solucion robusta (no
  // depende del contentDocument del iframe, que puede cambiar al navegar):
  // un OVERLAY invisible full-screen en el body que captura el primer click en
  // cualquier lado y cierra. Para que los clicks DENTRO del dropdown sigan
  // funcionando, elevamos el contenedor .notif-menu por encima del overlay
  // mientras esta abierto (z-index dinamico, evita el problema de stacking
  // context del topbar porque movemos el contenedor entero, no solo el panel).
  // El overlay va en z-index 900. Elevamos el TOPBAR (no el .notif-menu) por
  // encima del overlay mientras el dropdown esta abierto. El topbar es sticky
  // y su padre (.app) no crea stacking context, asi que su z-index compite
  // directo con el del overlay (a nivel body). Elevar .notif-menu NO sirve
  // porque queda confinado dentro del stacking context del topbar (z-index 100).
  const _OVERLAY_Z = 900;
  function _mostrarOverlayNotif() {
    const topbar = document.querySelector('.topbar');
    if (topbar) topbar.style.zIndex = String(_OVERLAY_Z + 1);
    let ov = document.getElementById('notif-menu-overlay');
    if (!ov) {
      ov = document.createElement('div');
      ov.id = 'notif-menu-overlay';
      ov.style.cssText = 'position:fixed;inset:0;z-index:' + _OVERLAY_Z + ';background:transparent;';
      // mousedown + pointerdown: cubrimos ambos caminos de evento para cerrar
      // al clickear afuera (incluido el area del iframe del modulo).
      const cerrar = function () { _closeNotif(); };
      ov.addEventListener('pointerdown', cerrar);
      ov.addEventListener('mousedown', cerrar);
      document.body.appendChild(ov);
    }
    ov.style.display = 'block';
  }
  function _ocultarOverlayNotif() {
    const ov = document.getElementById('notif-menu-overlay');
    if (ov) ov.style.display = 'none';
    const topbar = document.querySelector('.topbar');
    if (topbar) topbar.style.zIndex = '';
  }
  function _openNotif() {
    const dd = document.getElementById('notif-menu-dropdown');
    const bell = document.getElementById('topbar-bell');
    if (!dd) return;
    dd.hidden = false;
    if (bell) bell.setAttribute('aria-expanded', 'true');
    _mostrarOverlayNotif();
    void _cargarNotifLista();
  }
  function _closeNotif() {
    const dd = document.getElementById('notif-menu-dropdown');
    const bell = document.getElementById('topbar-bell');
    if (!dd) return;
    dd.hidden = true;
    if (bell) bell.setAttribute('aria-expanded', 'false');
    _ocultarOverlayNotif();
  }
  (function _initNotif() {
    const bell = document.getElementById('topbar-bell');
    const dd = document.getElementById('notif-menu-dropdown');
    const markAll = document.getElementById('notif-menu-mark-all');
    if (!bell || !dd) return;

    bell.addEventListener('click', function (e) {
      e.stopPropagation();
      dd.hidden ? _openNotif() : _closeNotif();
    });
    document.addEventListener('click', function (e) {
      if (!dd.hidden && !dd.contains(e.target) && e.target !== bell && !bell.contains(e.target)) {
        _closeNotif();
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !dd.hidden) _closeNotif();
    });
    // #5 — Cerrar el dropdown al navegar entre modulos. Los clicks dentro del
    // iframe NO se propagan al document del shell, asi que el click-outside no
    // alcanza: el panel quedaba "pegado" sobre el contenido del modulo. Cerramos
    // (a) al clickear cualquier nav-link y (b) al perder el foco la ventana del
    // shell (el foco se va al iframe cuando el usuario opera el modulo).
    document.querySelectorAll('.nav-flat__item, .nav__link').forEach(function (link) {
      link.addEventListener('click', function () { if (!dd.hidden) _closeNotif(); });
    });
    window.addEventListener('blur', function () { if (!dd.hidden) _closeNotif(); });
    var frame = document.getElementById('module-frame');
    if (frame) {
      frame.addEventListener('load', function () { if (!dd.hidden) _closeNotif(); });
    }
    if (markAll) {
      const _labelMarkAll = markAll.textContent.trim();
      markAll.addEventListener('click', async function (e) {
        e.stopPropagation();
        markAll.disabled = true;
        try {
          const res = await fetch(`${API}/api/v1/notificaciones/leer-todas`, { method: 'PATCH', headers: _authHeaders() });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          _noLeidas = 0;
          _renderNotifList(_notifItems.map(n => ({ ...n, leida: true })));
        } catch (err) {
          markAll.textContent = 'No se pudo. Reintentar';
          markAll.disabled = false;
          setTimeout(() => { markAll.textContent = _labelMarkAll; }, 4000);
        }
        void _refrescarNotifBadge();
      });
    }

    // Polling de badge cada 30s. Tambien refrescar al volver de background.
    void _refrescarNotifBadge();
    setInterval(_refrescarNotifBadge, 30000);
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) void _refrescarNotifBadge();
    });
  })();

  // ── Reloj del topbar ──────────────────────────────────────────
  // Formato "mar 13 may, 14:32". Refresca cada 30s (granularidad de minuto).
  const MESES = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
  const DIAS  = ['dom','lun','mar','mié','jue','vie','sáb'];
  function _fmtFechaHora(d) {
    const dia  = DIAS[d.getDay()];
    const num  = d.getDate();
    const mes  = MESES[d.getMonth()];
    const hh   = String(d.getHours()).padStart(2, '0');
    const mm   = String(d.getMinutes()).padStart(2, '0');
    return `${dia} ${num} ${mes}, ${hh}:${mm}`;
  }
  function _refrescarReloj() {
    // El reloj vive en la statusbar inferior (movido desde el centro de la
    // topbar, 2026-06-12). Se mantiene el fallback al id viejo por si algún
    // HTML cacheado sigue sirviendo la topbar con reloj.
    const el = document.getElementById('statusbar-clock') || document.getElementById('topbar-clock');
    if (!el) return;
    const d = new Date();
    el.textContent = _fmtFechaHora(d);
    el.setAttribute('datetime', d.toISOString());
  }
  _refrescarReloj();
  setInterval(_refrescarReloj, 30000);

  // ── Statusbar: estado del servidor (ping /api/health cada 60s) ──
  function _setEstadoApi(estado, label) {
    const wrap = document.getElementById('statusbar-api');
    const txt = document.getElementById('statusbar-api-label');
    if (!wrap || !txt) return;
    wrap.classList.remove('ok', 'err');
    if (estado) wrap.classList.add(estado);
    txt.textContent = label;
  }
  async function _refrescarEstadoApi() {
    if (!document.getElementById('statusbar-api')) return;
    const ctrl = new AbortController();
    const timer = setTimeout(function () { ctrl.abort(); }, 8000);
    try {
      const res = await fetch(API + '/api/health', { cache: 'no-store', signal: ctrl.signal });
      if (res.ok) {
        _setEstadoApi('ok', 'Servidor operativo');
      } else {
        _setEstadoApi('err', 'Servidor con problemas (' + res.status + ')');
      }
    } catch (e) {
      _setEstadoApi('err', 'Sin conexión con el servidor');
    } finally {
      clearTimeout(timer);
    }
  }
  void _refrescarEstadoApi();
  setInterval(_refrescarEstadoApi, 60000);
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) void _refrescarEstadoApi();
  });

  // ── Versión, «Acerca de» y aviso de versión nueva (planes/PLAN_VERSIONADO.md) ──
  // La versión de esta pantalla la escribe el build en frontend/js/version.js; la publicada
  // está en /version.json. Si difieren, un aviso fijo con «Actualizar»: no se recarga sola,
  // para no perder un formulario a medio completar (César, 2026-11-03). En local es «dev».
  const VERSION_LOCAL = (window.ZARIS_VERSION && window.ZARIS_VERSION.version) || 'dev';
  const COMMIT_LOCAL = (window.ZARIS_VERSION && window.ZARIS_VERSION.commit) || '';
  const versionTexto = VERSION_LOCAL === 'dev' ? 'desarrollo' : `v${VERSION_LOCAL}`;
  const svEl = document.getElementById('statusbar-version');
  if (svEl) {
    svEl.textContent = `zaris-zge · ${versionTexto}`;
    if (COMMIT_LOCAL) svEl.title = `Publicación ${COMMIT_LOCAL}`;
  }

  async function _buscarVersionNueva() {
    if (VERSION_LOCAL === 'dev') return;
    try {
      const base = window.location.pathname.replace(/\/[^/]*$/, '');
      const res = await fetch(`${base}/version.json?t=${Date.now()}`, { cache: 'no-store' });
      if (!res.ok) return;
      const pub = await res.json();
      if (pub && pub.version && pub.version !== VERSION_LOCAL) {
        const aviso = document.getElementById('version-aviso');
        if (aviso) aviso.hidden = false;
      }
    } catch (e) { /* sin red: se vuelve a mirar en el próximo intento */ }
  }
  const btnActualizar = document.getElementById('version-aviso-btn');
  if (btnActualizar) btnActualizar.addEventListener('click', function () { window.location.reload(); });
  setTimeout(_buscarVersionNueva, 15000);
  setInterval(_buscarVersionNueva, 5 * 60000);
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) void _buscarVersionNueva();
  });

  const acercaOverlay = document.getElementById('acerca-overlay');
  const btnAcerca = document.getElementById('btn-acerca');
  if (btnAcerca && acercaOverlay) {
    btnAcerca.addEventListener('click', async function () {
      closeMenu();
      const v = document.getElementById('acerca-version');
      const s = document.getElementById('acerca-servidor');
      if (v) v.textContent = COMMIT_LOCAL ? `${versionTexto} (${COMMIT_LOCAL})` : versionTexto;
      acercaOverlay.hidden = false;
      if (s) {
        s.textContent = 'consultando…';
        try {
          const res = await fetch(API + '/api/health', { cache: 'no-store' });
          const d = res.ok ? await res.json() : null;
          const vs = d && (d.version === 'dev' ? 'desarrollo' : `v${d.version}`);
          s.textContent = d ? (d.commit ? `${vs} (${d.commit})` : vs) : 'sin respuesta';
        } catch (e) { s.textContent = 'sin conexión'; }
      }
    });
    const cerrarAcerca = function () { acercaOverlay.hidden = true; };
    const btnCerrarAcerca = document.getElementById('acerca-close');
    if (btnCerrarAcerca) btnCerrarAcerca.addEventListener('click', cerrarAcerca);
    acercaOverlay.addEventListener('click', function (e) { if (e.target === acercaOverlay) cerrarAcerca(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !acercaOverlay.hidden) cerrarAcerca(); });
  }

  // ── Auto-cargar el módulo pedido por URL ──────────────────────
  // Un acceso standalone (vanilla o bundle React) redirige al shell con
  // ?modulo=<ruta>, y los links de los mails traen /#/<ruta React> (trámite,
  // reclamo, evento). El <head> de index.html guarda ese destino en
  // sessionStorage ('zaris_destino') para que sobreviva al login.
  // La whitelist acepta:
  //   - frontend/<nombre>.html(?...)?
  //   - web-app/dist/index.html(#/...)?
  // y evita open redirects rechazando cualquier otro path.
  // Con el token vencido el destino se conserva: el módulo da 401, el login
  // vuelve al shell y recién ahí se abre y se borra.
  function _tokenVencido() {
    try {
      const t = _authToken();
      if (!t) return true;
      const p = JSON.parse(atob(t.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
      return typeof p.exp === 'number' && p.exp * 1000 <= Date.now();
    } catch (e) { return false; }
  }
  // Abre `mod` en el iframe si pasa la whitelist y marca su ítem del sidebar.
  // Devuelve false si no la pasa (no navega).
  function _abrirDestino(mod) {
    const isVanilla = /^frontend\/[a-z0-9_-]+\.html(\?.*)?$/i.test(mod || '');
    const isReact   = /^web-app\/dist\/index\.html(#\/.*)?$/i.test(mod || '');
    if (!mod || !(isVanilla || isReact)) return false;
    const frame = document.getElementById('module-frame');
    if (frame) frame.src = mod;
    _marcarItemDe(mod);
    return true;
  }
  // Marca el ítem del sidebar del módulo de `mod`, si existe (deep links y shellNavigate entre módulos).
  // Vanilla: sin la query. React: el módulo (#/tramites/X → #/tramites).
  function _marcarItemDe(mod) {
    if (!mod) return;
    const isReact = /^web-app\/dist\/index\.html(#\/.*)?$/i.test(mod);
    const linkPath = mod.split('?')[0].split('#')[0];
    const linkFull = mod.split('?')[0];                      // vanilla con query
    const linkModulo = isReact ? mod.replace(/^(web-app\/dist\/index\.html#\/[^/?]+).*$/i, '$1') : '';
    document.querySelectorAll('.nav-flat__item[href], .nav__link[href]').forEach(l => {
      const href = l.getAttribute('href') || '';
      if (href === mod || href === linkFull || href === linkPath || href === linkModulo) {
        document.querySelectorAll('.nav-flat__item, .nav__link').forEach(o => o.classList.remove('active'));
        l.classList.add('active');
      }
    });
  }
  try {
    const mod = sessionStorage.getItem('zaris_destino');
    if (_abrirDestino(mod)) {
      if (!_tokenVencido()) sessionStorage.removeItem('zaris_destino');
    } else if (mod) {
      sessionStorage.removeItem('zaris_destino');
    }
    // La barra de direcciones queda limpia: un F5 abre el inicio, como siempre.
    if (location.search || location.hash) history.replaceState(null, '', location.pathname);
  } catch (e) { /* ignorar */ }
  // Link de mail abierto en la misma pestaña del shell: solo cambia el hash,
  // la página no se recarga y el bloque de arriba no corre.
  window.addEventListener('hashchange', function () {
    if (location.hash.indexOf('#/') !== 0) return;
    _abrirDestino('web-app/dist/index.html' + location.hash);
    history.replaceState(null, '', location.pathname);
  });

})();
