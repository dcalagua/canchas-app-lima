"""Barra del MODO ANFITRIÓN (rediseño v3, dic-2026, aprobado por gerencia).

Barra BLANCA fija con filo superior azul: logo apilado azul, los accesos
planos — Hoy (con el contador de pagos por confirmar), Calendario, Ingresos,
Reportes, Publicar cancha — y el desplegable "Módulos" con TODOS los módulos de
`anfitrion.GRUPOS_MENU` en grilla de dos columnas, con un color por grupo; la pastilla
"Cambiar a jugador" y el avatar con el menú de la cuenta.

Va en TODA página `/anfitrion/*` con sesión: `ui.shell()` la pone sola y
`ui.cabecera(modo="anfitrion")` la devuelve para las páginas que la piden.
[tabs] sigue siendo la sub-navegación opcional (Reportes la usa).

Recepción (quien SOLO es encargado) no ve Ingresos, Reportes ni Publicar cancha
(`permisos.tabs_ocultas`) ni los módulos de `permisos.MENU_SOLO_DUENO`.

Un solo marcado para escritorio y celular. "Módulos" es un `<details>`: sin
JS sigue abriendo. Hasta 861 px todo entra en UNA fila (≤1360 px con textos
cortos, ≤1060 px con el logo sin letras). En ≤860 px los accesos van en UNA línea deslizable bajo el
logo y el panel de módulos ocupa la pantalla bajo la barra.
"""

from __future__ import annotations

import html as _html
import re as _re

# Ícono de línea de cada módulo (`web/iconos.py`), sobre el tinte azul de la
# marca. Decorativos (aria-hidden): el texto va al lado.
ICONOS: dict[str, str] = {
    "mis-canchas": "cancha", "cobros-club": "billete", "pagos-por-confirmar": "recibo", "encargados": "auricular",
    "reglas": "portapapeles", "disponibilidad": "interruptor", "fijas": "calendario", "reportes": "barras",
    "caja": "caja", "clientes": "comparar", "llenar": "etiqueta", "recordatorios": "campana", "bonos": "bono",
    "campeonatos": "trofeo", "academia": "academias", "cobros": "tarjeta", "plan-academia": "edificio",
    "tienda": "tienda", "bodega": "archivo", "boleador": "boleador", "verificador": "escudo",
}

# Color de los íconos de cada grupo de "Módulos" (v4.1).
COLOR_GRUPO: dict[str, str] = {"Mi club": "azul", "Negocio": "verde", "Academia": "indigo", "Comercio": "ambar", "Roles": "osc"}

# Textos cortos del desplegable (los del diseñador, sin jerga de un solo país:
# Culqi/Yape/Plin solo existen en Perú — regla MULTI-PAÍS).
DESC: dict[str, str] = {
    "mis-canchas": "Registra y administra canchas, agenda y reservas",
    "cobros-club": "Tu cobro en línea, medios de pago manuales y comisión",
    "pagos-por-confirmar": "Comprobantes de pago que debes revisar",
    "encargados": "Invita a recepción a operar agenda y pagos",
    "reglas": "Horarios, días cerrados, franjas y cancelación",
    "disponibilidad": "Abre o cierra turnos de tus canchas",
    "fijas": "Pensionados: mismo día y hora, cada semana",
    "reportes": "Resumen, ocupación, cobros y cancelaciones",
    "caja": "Cobrado, por cobrar y cierre de caja",
    "clientes": "Frecuentes, VIP, en riesgo y deudores",
    "llenar": "Horas libres de hoy y mañana: pon una promo",
    "recordatorios": "Avisa a tus clientes por chat o WhatsApp",
    "bonos": "Packs de horas prepagadas de tu local",
    "campeonatos": "Organiza torneos, invita y sortea",
    "academia": "Alumnos, cuotas y cobros",
    "cobros": "Quién debe, recordatorios y cobro en efectivo",
    "plan-academia": "Tu suscripción: prueba gratis y precio fijo al mes",
    "bodega": "Caja rápida, stock, pedidos y carta con QR (Pro)",
    "boleador": "Peloteo por turno: categoría, tarifa y zona",
    "verificador": "Rol de campo: visitas con foto, GPS y firma",
}

# Páginas que no son un ítem del menú pero pertenecen a uno (para marcarlo).
_ALIAS = (
    ("/anfitrion/calendario", "mis-canchas"), ("/anfitrion/reservas", "mis-canchas"),
    ("/anfitrion/canchas", "mis-canchas"),
    ("/anfitrion/cancha/", "mis-canchas"), ("/anfitrion/local/", "mis-canchas"),
    ("/anfitrion/nueva", "mis-canchas"), ("/anfitrion/verificacion/", "mis-canchas"),
    ("/anfitrion/ocupacion", "reportes"), ("/anfitrion/cancelaciones", "reportes"),
)

_CHEV_ABAJO = ("<svg class='chev' viewBox='0 0 24 24' width='14' height='14' fill='none' stroke='currentColor' stroke-width='2.6' "
               "stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M6 9l6 6 6-6'/></svg>")


def e(s) -> str:
    return _html.escape(str(s if s is not None else ""), quote=True)


def clave_actual(ruta: str, items: list[tuple]) -> str:
    """Clave del módulo de la ruta: el ítem con el enlace más largo que la
    contiene (así /anfitrion/academia/plan es "plan-academia" y no "academia");
    si ninguno, los alias de `_ALIAS`. "" en el inicio /anfitrion."""
    ruta = (ruta or "").rstrip("/") or "/"
    mejor, largo = "", 0
    for it in items:
        k, href = it[0], it[5]
        if (ruta == href or ruta.startswith(href + "/")) and len(href) > largo:
            mejor, largo = k, len(href)
    if mejor:
        return mejor
    for pref, k in _ALIAS:
        p = pref.rstrip("/")
        if ruta == p or ruta.startswith(p + "/"):
            return k
    return ""


def _ocultas(ses: dict | None) -> frozenset:
    """Lo que esta cuenta no debe ver en la barra: quien SOLO es encargado
    (Recepción) no ve plata ni configuración (`permisos.MENU_SOLO_DUENO`) ni
    Encargados; sin la migración de encargados el ítem no existe; Plan Academia
    solo con el modelo de suscripción. Nunca rompe la página."""
    ocultar: set[str] = set()
    try:
        from web import encargados, permisos
        if not encargados.disponible():
            ocultar.add("encargados")
        elif ses and permisos.es_solo_encargado(ses.get("email") or ""):
            ocultar |= set(permisos.MENU_SOLO_DUENO) | {"encargados"}
    except Exception:  # noqa: BLE001 — la barra jamás tumba una página
        pass
    try:
        from web.anfitrion import _plan_academia_activo
        if not _plan_academia_activo():
            ocultar.add("plan-academia")
    except Exception:  # noqa: BLE001
        pass
    return frozenset(ocultar)


def _desc(k: str) -> str:
    if k == "tienda":
        from config import MARCA
        return f"Vende en el Marketplace {MARCA}"
    return DESC.get(k, "")


def _item(k: str, titulo: str, desc: str, href: str, sel: bool) -> str:
    from web import iconos
    return (f"<a class='anf-dd-it{' sel' if sel else ''}' role='menuitem' href='{e(href)}'"
            + (" aria-current='page'" if sel else "")
            + f"><span class='ic'>{iconos.svg(ICONOS.get(k, 'estrella'), 18, grueso=2.1)}</span>"
            f"<span class='tx'><b>{e(titulo)}</b><small>{e(_desc(k) or desc)}</small></span></a>")


def menu_html(ses: dict | None, ruta: str = "") -> str:
    """Contenido del desplegable "Módulos": un bloque por grupo (título +
    grilla de dos columnas). Un grupo sin ítems visibles no se pinta."""
    from web.anfitrion import GRUPOS_MENU
    items = [it for _g, its in GRUPOS_MENU for it in its]
    actual = clave_actual(ruta, items)
    ocultar = _ocultas(ses)
    out = ""
    for i, (nombre, its) in enumerate(GRUPOS_MENU):
        vis = [it for it in its if it[0] not in ocultar]
        if not vis:
            continue
        sel = any(it[0] == actual for it in vis)
        filas = "".join(_item(it[0], it[1], it[2], it[5], it[0] == actual) for it in vis)
        out += (f"<section class='anf-mod-g{' sel' if sel else ''}' data-color='{COLOR_GRUPO.get(nombre, 'azul')}' data-grupo='{i}' aria-labelledby='anfG{i}'>"
                f"<h2 class='anf-mod-t' id='anfG{i}'>{e(nombre)}</h2><div class='anf-mod-grid'>{filas}</div></section>")
    return out


def pendientes(ses: dict | None) -> int:
    """Pagos por confirmar que esta cuenta puede revisar (contador de "Hoy").
    Una sola lectura por request (el tablero la deja memorizada). Nunca lanza."""
    if not ses:
        return 0
    try:
        from db import pg
        from web import cobro_directo_web as cdw
        email = ses.get("email") or ""
        return int(pg.memo_leer(("anf_pend", email), lambda: cdw.pendientes_operables(email)) or 0)
    except Exception:  # noqa: BLE001 — la barra jamás tumba una página
        return 0


def accesos(ses: dict | None, ruta: str = "") -> list[tuple[str, str, str, bool]]:
    """(clave, texto, enlace, activo) de los accesos planos que ve esta cuenta.
    Recepción no ve Ingresos ni Reportes (`permisos.tabs_ocultas`) ni Publicar cancha."""
    ruta = (ruta or "").rstrip("/") or "/"
    solo, sin_tabs = False, frozenset()
    try:
        from web import permisos
        email = (ses or {}).get("email") or ""
        solo = bool(email) and permisos.es_solo_encargado(email)
        sin_tabs = permisos.tabs_ocultas(email) if email else frozenset()
    except Exception:  # noqa: BLE001
        pass

    def en(*prefs: str) -> bool:
        return any(ruta == p or ruta.startswith(p + "/") for p in prefs)

    out = [("hoy", "Hoy", "/anfitrion", ruta == "/anfitrion"),
           ("calendario", "Calendario", "/anfitrion/calendario",
            en("/anfitrion/calendario", "/anfitrion/mis-canchas", "/anfitrion/canchas"))]
    if "ingresos" not in sin_tabs:
        out.append(("ingresos", "Ingresos", "/anfitrion/ingresos", en("/anfitrion/ingresos")))
        out.append(("reportes", "Reportes", "/anfitrion/reportes", en("/anfitrion/reportes", "/anfitrion/ocupacion", "/anfitrion/cancelaciones")))
    if not solo:
        out.append(("publicar", "Publicar cancha", "/anfitrion/nueva", en("/anfitrion/nueva")))
    return out


def _logo(ui) -> str:
    """El mismo wordmark azul de la barra pública; lleva al inicio del anfitrión."""
    return ui.wordmark(24, '/anfitrion', color='azul')


def _nav(ses: dict, ruta: str) -> str:
    planos = accesos(ses, ruta)
    n = pendientes(ses)
    out = ""
    for k, txt, href, sel in planos:
        cnt = ""
        if k == "hoy" and n:
            cnt = (f"<span class='anf-cnt' aria-label='{n} {'pago' if n == 1 else 'pagos'} por confirmar'>"
                   f"{n if n < 100 else '99+'}</span>")
        out += (f"<a class='anf-tab{' sel' if sel else ''}' data-tab='{k}' href='{href}'"
                + (" aria-label='Publicar cancha'" if k == "publicar" else "") + (" aria-current='page'" if sel else "")
                + (">" + (f"<span class='l'>{e(txt)}</span><span class='c' aria-hidden='true'>Publicar</span>" if k == "publicar" else e(txt)) + f"{cnt}</a>"))
    mods = menu_html(ses, ruta)
    if mods:
        en_modulo = not any(p[3] for p in planos) and "anf-dd-it sel" in mods
        out += (f"<details class='anf-dd{' sel' if en_modulo else ''}' id='anfMod'>"
                f"<summary class='anf-tab anf-dd-btn'><span>Módulos</span>{_CHEV_ABAJO}</summary>"
                f"<div class='anf-dd-panel' role='menu' aria-label='Módulos del modo anfitrión'>{mods}</div></details>")
    return out


def barra(ses: dict | None, tabs: str = "", volver: str = "/anfitrion") -> str:
    """Cabecera completa del modo anfitrión. [tabs] = sub-navegación opcional."""
    from web import ui
    ruta = ui.RUTA_REQUEST.get() or ""
    cuenta = ui.menu_cuenta(ses, volver, "anfitrion")
    # Pastilla suave: lleva al modo jugador.
    pill = ("<a class='anf-modo' href='/' title='Estás en modo anfitrión · cambiar a modo jugador'>"
            "<span class='l'>Cambiar a jugador</span><span class='c'>Jugador</span></a>")
    cuenta = cuenta.replace("<a class='host' href='/'>Cambiar a modo jugador</a>", pill)
    # En modo anfitrión "Perfil" lleva a Mi perfil del anfitrión (`web/anfitrion_perfil.py`).
    cuenta = _re.sub(r"(<a class='b' href=')/perfil('>)((?:(?!</a>).)*?)Perfil</a>", r"\1/anfitrion/perfil\2\3Mi perfil</a>", cuenta, count=1)
    nav = _nav(ses, ruta) if ses else ""
    sub = (f"<div class='anf-sub'><div class='wrap-xl'><nav class='anf-subtabs' aria-label='Secciones'>{tabs}</nav></div></div>"
           if tabs else "")
    return ("<header class='nav anf-cab'><div class='anf-barra'><div class='wrap-xl anf-barra-in'>"
            f"<div class='cab-logo'>{_logo(ui)}</div>"
            + (f"<nav class='anf-nav' id='anfNav' aria-label='Modo anfitrión'>{nav}</nav>" if nav else "<div class='anf-nav-vacia'></div>")
            + f"{cuenta}</div></div>{sub}</header><script src='{ui._seg().url_nav()}'></script>")


CSS = r"""
/* ═════════ MODO ANFITRIÓN · barra v3: blanca, filo azul, accesos planos ═════════ */
body.pcg-anf{background:var(--anf-fondo)}
header.anf-cab{display:contents}
body.pcg-anf{--anf-top:112px}
.anf-barra{position:sticky;top:0;z-index:30;background:#fff;border-top:3px solid #3056ED;border-bottom:1px solid #E5E9F5}
.anf-barra-in{display:flex;align-items:center;gap:16px;min-height:68px;position:relative}
.anf-barra .cab-logo{flex:none;display:flex;align-items:center}
.anf-nav{flex:1;display:flex;justify-content:center;align-items:center;gap:4px;min-width:0}
.anf-nav-vacia{flex:1}
.anf-tab{display:inline-flex;align-items:center;gap:6px;flex:none;padding:0 15px;min-height:40px;border-radius:999px;font-size:14.5px;font-weight:600;color:#5A6278;text-decoration:none;white-space:nowrap;cursor:pointer;user-select:none;list-style:none}
.anf-tab::-webkit-details-marker{display:none}
.anf-tab:hover{background:#F6F8FC;color:#1B2140}
.anf-tab:focus-visible{outline:2px solid #3056ED;outline-offset:2px}
.anf-tab.sel,.anf-dd.sel>.anf-tab,.anf-dd[open]>.anf-tab{color:#3056ED;background:#F3F5FF;font-weight:700}
.anf-dd.sel>.anf-tab,.anf-dd[open]>.anf-tab{box-shadow:inset 0 0 0 1.5px #3056ED}
.anf-cnt{display:inline-flex;align-items:center;justify-content:center;min-width:19px;height:19px;padding:0 5px;border-radius:999px;background:#3056ED;color:#fff;font-size:12px;font-weight:800;line-height:1}
.anf-dd{flex:none}
.anf-dd>.anf-tab{background:#F3F5FF;color:#2442C4;font-weight:700;box-shadow:inset 0 0 0 1px #CFD7EC}
.anf-dd>.anf-tab:hover{background:#E3E8FF;color:#2442C4}
.anf-dd>summary .chev{transition:transform .15s}
.anf-dd[open]>summary .chev{transform:rotate(180deg)}
.anf-dd-panel{position:absolute;top:calc(100% + 8px);left:50%;transform:translateX(-50%);width:min(780px,calc(100vw - 32px));max-height:calc(100vh - 110px);max-height:calc(100dvh - 110px);overflow-y:auto;overscroll-behavior:contain;background:#fff;border-radius:18px;box-shadow:0 8px 24px rgba(27,33,64,.10);border:1px solid #E5E9F5;padding:18px 18px 14px;z-index:50}
.anf-mod-g+.anf-mod-g{margin-top:14px;padding-top:14px;border-top:1px solid #E5E9F5}
.anf-mod-t{margin:0 0 6px;padding:0 10px;font-size:12px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#5A6278}
.anf-mod-g.sel .anf-mod-t{color:#2442C4}
.anf-mod-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2px 8px}
.anf-dd-it{display:flex;align-items:center;gap:12px;padding:8px 10px;border-radius:12px;text-decoration:none;color:#1B2140;min-height:48px;min-width:0}
.anf-dd-it:hover,.anf-dd-it:focus-visible{background:#F6F8FC}
.anf-dd-it.sel{background:#F3F5FF}
.anf-dd-it:focus-visible{outline:2px solid #3056ED;outline-offset:-2px}
.anf-dd-it .ic{width:36px;height:36px;border-radius:10px;display:inline-flex;align-items:center;justify-content:center;background:#3056ED;color:#fff;flex:none}
.anf-mod-g[data-color=verde] .ic{background:#16804A}.anf-mod-g[data-color=indigo] .ic{background:#4F46E5}
.anf-mod-g[data-color=ambar] .ic{background:#D97706}.anf-mod-g[data-color=osc] .ic{background:#2442C4}
.anf-dd-it .tx{flex:1;min-width:0;display:flex;flex-direction:column;gap:1px}
.anf-dd-it .tx b{font-size:14.5px;font-weight:700;line-height:1.25}
.anf-dd-it.sel .tx b{color:#2442C4}
.anf-dd-it .tx small{font-size:12.5px;color:#5A6278;line-height:1.3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.anf-cab .cab-der{height:auto;gap:10px;flex:none;margin-left:auto}
.anf-modo{display:inline-flex;align-items:center;background:#F3F5FF;color:#2442C4;border:1px solid #E3E8FF;font-weight:700;font-size:14px;border-radius:999px;padding:0 16px;min-height:40px;text-decoration:none;white-space:nowrap}
.anf-modo:hover{background:#E3E8FF}
.anf-modo .c{display:none}
/* el avatar ABRE el menú de la cuenta (sin ☰ aparte) */
.anf-cab .usr-pill{padding:0;border:0;background:transparent;box-shadow:none;min-width:44px;min-height:44px;display:inline-flex;align-items:center;justify-content:center;border-radius:50%;cursor:pointer}
.anf-cab .usr-pill>svg{display:none}
.anf-cab .usr-pill .av{display:inline-flex;width:40px;height:40px;border-radius:50%;overflow:hidden;background:#3056ED;color:#fff}
.anf-cab .usr-pill:hover,.anf-cab .usr-pill[aria-expanded=true]{box-shadow:none}
.anf-cab .usr-pill[aria-expanded=true] .av{box-shadow:0 0 0 3px #E3E8FF}
.anf-cab .usr-pill .ini{background:#3056ED;color:#fff}
.anf-cab .usr-pill:focus-visible{outline:2px solid #3056ED;outline-offset:2px}
.anf-sub{background:#fff;border-bottom:1px solid #E5E9F5}
.anf-subtabs{display:flex;gap:8px;overflow-x:auto;padding:10px 0;scrollbar-width:none}
.anf-subtabs::-webkit-scrollbar{display:none}
.anf-subtabs .cat{flex:none;padding:8px 14px;border-radius:999px;background:#fff;color:#5A6278;font-size:14px;font-weight:600;border:1px solid #E5E9F5;min-height:40px}
.anf-subtabs .cat:after,.anf-subtabs .cat:hover:after{display:none}
.anf-subtabs .cat .ico{display:none}
.anf-subtabs .cat:hover{border-color:#CFD7EC;color:#1B2140}
.anf-subtabs .cat.sel{background:#3056ED;border-color:#3056ED;color:#fff}
/* vistas: tarjetas blancas con borde suave sobre la superficie clara */
body.pcg-anf .panel{border:1px solid #E5E9F5;box-shadow:none;border-radius:18px}
body.pcg-anf .anf-hola{color:var(--anf-texto);letter-spacing:-.01em}
/* de 1360 a 861 px: una sola fila con textos cortos; el logo pierde las letras en ≤1060 px */
.anf-tab .c{display:none}
@media(max-width:1360px){
  .anf-barra-in{gap:10px}.anf-nav{gap:2px}.anf-tab{padding:0 11px;font-size:14px}
  .anf-tab .l,.anf-modo .l{display:none}.anf-tab .c,.anf-modo .c{display:inline}
  .anf-cab .cab-der{gap:4px}.anf-modo{padding:0 13px}
}
@media(max-width:1060px){.anf-barra .wm-cl .wm-txt{display:none}.anf-cab .cab-ic{display:none}.anf-tab{padding:0 10px}}
@media(max-width:860px){
  .anf-barra .wm-cl .wm-txt{display:block}.anf-modo .l{display:inline}.anf-modo .c{display:none}.anf-tab .l{display:inline}.anf-tab .c{display:none}
  .anf-barra-in{flex-wrap:wrap;gap:0 10px;min-height:0;padding-top:8px}
  .anf-barra .cab-logo{min-height:44px}
  .anf-cab .cab-der{gap:6px}
  .anf-modo{padding:0 13px;font-size:13.5px}
  .anf-nav{order:3;flex:1 0 100%;justify-content:flex-start;overflow-x:auto;scrollbar-width:none;padding:6px 0 8px;gap:2px;-webkit-overflow-scrolling:touch}
  .anf-nav::-webkit-scrollbar{display:none}
  .anf-tab{min-height:44px;padding:0 13px;font-size:15px}
  .anf-dd-panel{position:fixed;left:0;right:0;top:var(--anf-top);bottom:0;transform:none;width:auto;max-height:none;border-radius:0;border:0;border-top:1px solid #E5E9F5;box-shadow:none;padding:14px 12px 28px}
  .anf-mod-grid{grid-template-columns:minmax(0,1fr)}
  .anf-dd-it .tx small{white-space:normal}
}
/* celular: "Módulos" va tercero y queda fijo a un borde si la fila se desliza (siempre a la vista) */
@media(max-width:900px){
  .anf-nav>.anf-tab{order:4}.anf-nav>[data-tab=hoy]{order:1}.anf-nav>[data-tab=calendario]{order:2}
  .anf-nav>.anf-dd{order:3;position:sticky;left:0;right:0;z-index:2;border-radius:999px;box-shadow:0 0 0 5px #fff}
  .anf-nav.mas-der::after{order:9}
}
@media(max-width:430px){.anf-barra .wm-cl{gap:6px}.anf-barra .wm-cl .wm-ico{height:26px}.anf-barra .wm-cl .wm-txt{height:11px}.anf-modo{padding:0 11px}}
@media(max-width:360px){.anf-modo .l{display:none}.anf-modo .c{display:inline}}
/* v3.5: "Publicar cancha" → "Publicar" en pantallas chicas y aviso de que hay más pestañas a los lados */
@media(max-width:430px){.anf-tab .l{display:none}.anf-tab .c{display:inline}}
"""

JS = r"""
(function(){
  var nav = document.getElementById('anfNav'); if(!nav) return;
  var dd = document.getElementById('anfMod');
  var barra = nav.closest('.anf-barra');
  /* alto real de la barra (una o dos filas): lo usan los encabezados fijos de las vistas */
  function alto(){ if(barra) document.documentElement.style.setProperty('--cab-h', barra.offsetHeight + 'px'); }
  alto(); window.addEventListener('resize', alto);
  /* celular: deja a la vista el acceso activo dentro de la fila deslizable */
  var act = nav.querySelector('.anf-tab.sel, .anf-dd.sel');
  if(act && act.offsetLeft + act.offsetWidth - nav.offsetLeft > nav.clientWidth - 24){ nav.scrollLeft = Math.max(0, act.offsetLeft - nav.offsetLeft - 16); }
  if(!dd) return;
  var sum = dd.querySelector('summary');
  function tope(){ if(barra) document.body.style.setProperty('--anf-top', Math.round(barra.getBoundingClientRect().bottom) + 'px'); }
  dd.addEventListener('toggle', function(){
    if(sum) sum.setAttribute('aria-expanded', dd.open ? 'true' : 'false');
    if(dd.open){ tope(); var s = dd.querySelector('.anf-dd-it.sel'); if(s && s.scrollIntoView) s.scrollIntoView({block:'nearest'}); }
  });
  document.addEventListener('click', function(ev){ if(dd.open && !dd.contains(ev.target)) dd.open = false; });
  document.addEventListener('keydown', function(ev){ if(ev.key === 'Escape' && dd.open){ dd.open = false; if(sum) sum.focus(); } });
  window.addEventListener('resize', function(){ if(dd.open) tope(); });
})();
"""
