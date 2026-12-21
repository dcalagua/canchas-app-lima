"""PERFIL en la web (= pantalla Perfil del app): `GET /perfil`.

Movido tal cual desde `web/router.py`, que lo re-exporta.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from web import datos, iconos, jugador_ui, sesion, ui
from web.ui import e
from config import MARCA  # noqa: E402 — nombre y dominio de marca (un solo lugar)
from web.comun import PLAY_URL

router = APIRouter()


_CSS_PERFIL = """
.perf{display:grid;grid-template-columns:minmax(0,340px) minmax(0,1fr);gap:40px;align-items:start;max-width:1180px;margin:8px auto 40px}
.perf-lado{display:flex;flex-direction:column;gap:16px;min-width:0}
.perf-main{min-width:0}
.perf h1{font-size:34px;margin:0 0 6px;letter-spacing:-.02em;color:#1B2140}
.perf-sub{margin:0 0 22px;color:#5A6278;font-size:16px;overflow-wrap:anywhere}
.perf-id{background:#fff;border:1px solid #E5E9F5;border-radius:24px;box-shadow:0 8px 24px rgba(27,33,64,.10);padding:28px 22px 20px;text-align:center;min-width:0}
.perf-av{position:relative;width:104px;height:104px;margin:0 auto 14px}
.perf-av img,.perf-av .ini{width:104px;height:104px;border-radius:50%;object-fit:cover;display:flex;align-items:center;justify-content:center;background:#3056ED;color:#fff;font-size:42px;font-weight:700}
.perf-av .ok{position:absolute;right:0;bottom:2px;background:#16804A;color:#fff;border:3px solid #fff;border-radius:50%;width:30px;height:30px;display:flex;align-items:center;justify-content:center}
.perf-nom{display:block;font-size:22px;line-height:1.2;color:#1B2140;overflow-wrap:anywhere}
.perf-mail{display:block;color:#5A6278;font-size:14px;margin-top:4px;overflow-wrap:anywhere}
.perf-pills{display:flex;flex-wrap:wrap;justify-content:center;gap:6px;margin-top:10px}
.perf-pills:empty{display:none}
.perf-pills .pill{display:inline-flex;align-items:center;gap:5px}
.perf-pills .pill.ok{background:#EAF7EF;color:#16804A}
.perf-pills .pill.pro{background:#E3E8FF;color:#2442C4}
.perf-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;border-top:1px solid #E5E9F5;margin-top:18px;padding-top:16px}
.perf-stats b{display:block;font-size:22px;color:#1B2140}
.perf-stats small{display:block;font-size:12.5px;color:#5A6278;line-height:1.3;margin-top:2px}
.perf-nivel{background:#fff;border:1px solid #E5E9F5;border-radius:18px;padding:18px}
.perf-nivel h2{margin:0 0 4px;font-size:16px;color:#1B2140}
.perf-nivel p{margin:0 0 12px;color:#5A6278;font-size:13.5px;line-height:1.45}
.perf-niv{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.perf-niv span{display:inline-flex;align-items:center;gap:6px;background:#F3F5FF;color:#1B2140;border-radius:99px;padding:7px 12px;font-size:13.5px;font-weight:600}
.perf-niv svg{color:#3056ED}
.perf-nivel .btn{margin:0}
.perf-cuenta{display:flex;flex-direction:column;background:#fff;border:1px solid #E5E9F5;border-radius:18px;padding:6px}
.perf-lk{display:flex;align-items:center;gap:10px;min-height:46px;padding:0 12px;border:0;border-radius:12px;background:none;font:inherit;font-size:15px;font-weight:600;color:#1B2140;text-decoration:none;cursor:pointer;text-align:left}
.perf-lk:hover{background:#F6F8FC;text-decoration:none}
.perf-lk svg{color:#5A6278;flex:none}
.perf-lk.rojo,.perf-lk.rojo svg{color:#C13515}
.perf-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.perf-card{position:relative;display:flex;flex-direction:column;align-items:flex-start;gap:4px;min-width:0;background:#fff;border:1px solid #E5E9F5;border-radius:18px;padding:20px;color:#1B2140;text-decoration:none;font:inherit;text-align:left;cursor:pointer;box-shadow:0 1px 3px rgba(27,33,64,.06),0 4px 12px rgba(48,86,237,.05);transition:box-shadow .15s,transform .15s,border-color .15s}
.perf-card:hover{border-color:#CFD7EC;box-shadow:0 8px 24px rgba(27,33,64,.10);transform:translateY(-2px);text-decoration:none}
.perf-card:focus-visible,.perf-lk:focus-visible,.perf-grp summary:focus-visible{outline:none;box-shadow:0 0 0 3px rgba(48,86,237,.35)}
.pf-ic{display:inline-flex;color:#3056ED;margin-bottom:10px;flex:none}
.perf-card b{font-size:16px;line-height:1.25;overflow-wrap:anywhere}
.perf-card small{font-size:13.5px;color:#5A6278;line-height:1.4}
.pf-marcas{position:absolute;top:16px;right:16px;display:flex;gap:6px;align-items:center}
.perf .nov{background:#E3E8FF;color:#2442C4;font-size:12px;font-weight:800;letter-spacing:.4px;border-radius:99px;padding:4px 8px}
.perf .app{font-size:12px;font-weight:700;color:#2442C4;background:#F3F5FF;border-radius:99px;padding:3px 9px;white-space:nowrap}
.perf .bdg{background:#3056ED;color:#fff;font-size:12px;font-weight:800;border-radius:99px;min-width:22px;height:22px;padding:0 6px;display:inline-flex;align-items:center;justify-content:center}
.perf .bdg[hidden]{display:none}
details.perf-grp{margin-top:16px;background:#fff;border:1px solid #E5E9F5;border-radius:18px;padding:0 20px}
details.perf-grp>summary{list-style:none;display:flex;align-items:center;gap:14px;min-height:76px;cursor:pointer;border-radius:14px}
details.perf-grp>summary::-webkit-details-marker{display:none}
details.perf-grp>summary .pf-ic{margin:0}
details.perf-grp>summary .tx{flex:1;min-width:0}
details.perf-grp>summary b{display:block;font-size:16px;color:#1B2140}
details.perf-grp>summary small{display:block;font-size:13.5px;color:#5A6278}
details.perf-grp .chev{color:#5A6278;font-size:24px;line-height:1;transition:transform .15s}
details.perf-grp[open] .chev{transform:rotate(90deg)}
details.perf-grp .perf-grid{grid-template-columns:repeat(2,minmax(0,1fr));padding:0 0 20px}
details.perf-grp .perf-card{background:#F6F8FC;box-shadow:none}
.perf-ban{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap;margin-top:24px;background:#F3F5FF;border:1px solid #E5E9F5;border-radius:18px;padding:24px}
.perf-ban>div{flex:1 1 280px;min-width:0}
.perf-ban h2{margin:0 0 6px;font-size:19px;color:#1B2140}
.perf-ban p{margin:0;color:#5A6278;font-size:14.5px;line-height:1.45}
.perf-ban .btn{margin:0;flex:none}
@media(max-width:1100px){.perf-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:900px){.perf{display:flex;flex-direction:column;gap:16px;margin-top:0}.perf h1{font-size:28px}
  .perf-lado{display:contents}.perf-id{order:1}.perf-main{order:2}.perf-nivel{order:3}.perf-cuenta{order:4}}
@media(max-width:600px){.perf-grid,details.perf-grp .perf-grid{grid-template-columns:minmax(0,1fr);gap:12px}
  .perf-card{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;column-gap:14px;row-gap:2px;padding:16px}
  .perf-card .pf-ic{margin:0;grid-row:1 / span 2;grid-column:1}.perf-card b{grid-column:2}.perf-card small{grid-column:2}
  .pf-marcas{position:static;grid-column:3;grid-row:1 / span 2}.perf-ban .btn{width:100%}}
"""


def _tarjeta(icono: str, titulo: str, *, href: str = "", sub: str = "", app: str = "",
             badge: int = 0, nov: str = "", extra: str = "", onclick: str = "") -> str:
    """Tarjeta de módulo del Perfil (ícono de línea azul + título + descripción).
    [app] = qué se hace en la app: la tarjeta abre un modal "Esto está en la app"
    en vez de navegar."""
    marcas = extra
    if nov:
        marcas += f"<span class='nov'>{e(nov)}</span>"
    if badge:
        marcas += f"<span class='bdg'>{badge}</span>"
    if app:
        marcas += "<span class='app'>En la app</span>"
    cuerpo = (f"<span class='pf-ic' aria-hidden='true'>{iconos.svg(icono, 26)}</span>"
              + (f"<span class='pf-marcas'>{marcas}</span>" if marcas else "")
              + f"<b>{e(titulo)}</b>" + (f"<small>{e(sub)}</small>" if sub else ""))
    if app:
        return f"<button type='button' class='perf-card' data-app='{e(app)}' data-titulo='{e(titulo)}'>{cuerpo}</button>"
    if onclick:
        return f"<button type='button' class='perf-card' onclick=\"{onclick}\">{cuerpo}</button>"
    return f"<a class='perf-card' href='{e(href)}'>{cuerpo}</a>"


# Compatibilidad: `web/router.py` re-exporta estos nombres de la versión anterior.
_EMOJI_DEP: dict = {}
_item_perfil = _tarjeta


@router.get("/perfil", response_class=HTMLResponse)
def pagina_perfil(request: Request) -> HTMLResponse:
    """Perfil en la web = pantalla Perfil del app (pedido del director,
    29-sep-2026: "esto no lo veo en la web"): tarjeta de identidad con foto,
    PRO y verificado + Reservas / Deportes con nivel / Retos pendientes,
    atajos Mis reservas y Marketplace, "¿Tienes una cancha o academia?",
    nivel de jugador y el MISMO menú. Lo que la web aún no tiene abre un modal
    "Esto lo encuentras en la app" (nunca un enlace roto)."""
    ses = sesion.de_request(request)
    if not ses:
        if sesion.activo():
            return HTMLResponse("", status_code=302, headers={"Location": "/entrar?volver=%2Fperfil"})
        cuerpo = ("<div class='panel' style='max-width:520px;margin:40px auto;text-align:center'>"
                  "<h1 style='font-size:22px'>Perfil</h1>"
                  "<p class='sub'>En esta web aún no está activo el inicio de sesión. Tu perfil está en la app.</p>"
                  f"<div class='acciones' style='justify-content:center'><a class='btn' href='{PLAY_URL}'>Abrir {MARCA} en Google Play</a></div></div>")
        return ui.shell("Perfil", cuerpo, sesion=None)
    from db.store import stores as _st
    from retos.router import _auto_confirmar, _lado_retado, _lado_retador, _participantes
    email = (ses.get("email") or "").strip().lower()
    nombre = ses.get("nombre") or email
    datos.precargar_perfil(email)  # reservas, niveles, verificación, matrículas y boleador: un solo viaje
    reservas = len(datos.reservas_de_usuario(email))
    niveles = datos.niveles_de(email)
    try:
        _auto_confirmar()
    except Exception:  # noqa: BLE001
        pass
    retos = 0
    for r in _st.retos:
        if email not in _participantes(r):
            continue
        if email in _lado_retado(r) and r.estado in ("pendiente", "aceptado"):
            retos += 1
        elif email in _lado_retador(r) and r.estado == "aceptado":
            retos += 1
    pro = _st.pro_activo(email)
    verificado = datos.esta_verificado(email)
    puntos = datos.puntos_de(email)["disponibles"]
    matriculas = datos.tiene_matriculas(email)
    try:
        es_boleador = bool(datos.boleador(email))
    except Exception:  # noqa: BLE001
        es_boleador = False

    ini = e((nombre or "?")[:1].upper())
    foto = (f"<img src='{e(ses.get('foto'))}' alt='' referrerpolicy='no-referrer'>" if ses.get("foto")
            else f"<span class='ini'>{ini}</span>")
    def _stat(n: int, uno: str, varios: str) -> str:
        return f"<div><b>{n}</b><small>{uno if n == 1 else varios}</small></div>"
    ident = (
        "<div class='perf-id'><div class='perf-av'>" + foto
        + ("<span class='ok' title='Identidad verificada'>" + iconos.svg("v3_check", 16, grueso=3) + "</span>" if verificado else "")
        + f"</div><b class='perf-nom'>{e(nombre)}</b><small class='perf-mail'>{e(email)}</small>"
        + "<div class='perf-pills'>"
        + ("<span class='pill ok'>Identidad verificada</span>" if verificado else "")
        + ("<span class='pill pro'>" + iconos.svg("corona", 14) + " PRO</span>" if pro else "")
        + "</div><div class='perf-stats'>"
        + _stat(reservas, "Reserva", "Reservas")
        + _stat(puntos, "Punto", "Puntos")
        + _stat(len(niveles), "Deporte con nivel", "Deportes con nivel")
        + "</div></div>")
    if niveles:
        chips = "".join(f"<span>{jugador_ui.ic_deporte(n['deporte'], 16)} {e(n['deporte'].capitalize())} · {n['nivel']:.1f}</span>" for n in niveles)
        nivel = ("<div class='perf-nivel'><h2>Tu nivel de jugador</h2>"
                 "<p>Sube o baja solo con tus resultados en retos y campeonatos.</p>"
                 f"<div class='perf-niv'>{chips}</div><a class='btn sec' href='/mi-nivel'>Reevaluar / agregar deporte</a></div>")
    else:
        nivel = ("<div class='perf-nivel'><h2>Tu nivel de jugador</h2>"
                 "<p>Autoevalúate en 30 segundos y encuentra rivales de tu nivel.</p>"
                 "<a class='btn sec' href='/mi-nivel'>Autoevaluarme</a></div>")
    cuenta = ("<div class='perf-cuenta'>"
              "<button type='button' class='perf-lk' onclick=\"window.pcgSalir&&pcgSalir()\">"
              + iconos.svg("salir", 18) + "<span>Cierra la sesión</span></button>"
              "<a class='perf-lk rojo' href='/legal/eliminar-cuenta'>" + iconos.svg("basura", 18)
              + "<span>Eliminar mi cuenta</span></a></div>")

    t = _tarjeta
    mods = t("calendario", "Mis reservas", href="/mis-reservas", sub="Próximos partidos, comprobantes y cambios")
    mods += t("chat", "Mensajes", href="/mensajes", sub="Chat directo con locales y jugadores",
              extra="<span class='bdg' data-badge-mensajes hidden></span>")
    mods += t("billetera", "Mi billetera", href="/mi-billetera", sub="Saldo, recargas, cupones y movimientos")
    if matriculas:
        mods += t("academias", "Mis clases y pagos", href="/mis-clases", sub="Cuotas, pagos y comprobantes de tu academia")
    mods += t("bono", "Mis bonos", href="/mis-bonos", sub="Horas prepagadas en tus locales")
    mods += t("recibo", "Mis pagos", href="/mis-pagos", sub="Todo lo que pagaste, con comprobantes")
    mods += t("estrella", f"Mis puntos · {puntos}" if puntos > 0 else "Mis puntos",
              href="/mis-puntos", sub="Ganas puntos con cada reserva pagada")
    mods += t("futbol", "Juega ya", href="/partidos", sub="Partidos cerca, organiza el tuyo o busca partner")
    mods += t("usuarios", "Pichangas de mi club", href="/pichangas", sub="Convocatorias con cupos y lista de espera")
    mods += t("trofeo", "Campeonatos", href="/anfitrion/campeonatos", sub="Únete con un código o mira dónde participas")
    mods += t("tienda", "Marketplace", href="/marketplace", sub="Raquetas, pelotas e indumentaria", nov="NOVEDAD")
    mods += t("bodega", "Pedidos a la cancha", href="/mis-pedidos-bodega", sub="Lo que pediste a la bodega del local")
    mods += t("regalo", "Invita y gana", href="/referidos", sub="Comparte tu código con tus amigos")
    mods += t("novedades", "Novedades", href="/novedades", sub="Historias de tus contactos")
    mods += t("megafono", "Canales", href="/canales", sub="Sigue a tus locales y academias")
    mods += t("corona", f"{MARCA} Pro", href="/pro", sub="Retos sin límite, campeonatos, bodega y más")
    mods += t("tarjeta", "Métodos de pago", href="/cuenta/tarjetas", sub="Tus tarjetas guardadas")
    mods += t("globo", "Mi país", href="/mi-pais", sub="Define la moneda de tu saldo")
    mods += t("ajustes", "Configuración de la cuenta", href="/cuenta/configuracion", sub="Foto, nombre, celular e identidad")
    tenis = (
        t("medalla", f"Liga de tenis {MARCA}", href="/liga", sub="Ranking, retos y resultados")
        + t("boleador", "Soy boleador" if es_boleador else "Ser boleador", href="/anfitrion/boleador",
            sub="Bolea en las canchas de tu zona y cobra por turno"))
    grupo = ("<details class='perf-grp'" + (" open" if retos else "") + "><summary>"
             f"<span class='pf-ic' aria-hidden='true'>{iconos.svg('tenis', 26)}</span>"
             "<span class='tx'><b>Mundo tenis</b><small>Entrena, bolea y compite</small></span>"
             + (f"<span class='bdg' title='Retos pendientes'>{retos}</span>" if retos else "")
             + "<span class='chev' aria-hidden='true'>›</span></summary>"
             f"<div class='perf-grid'>{tenis}</div></details>")
    banner = ("<div class='perf-ban'><div><h2>¿Administras un complejo deportivo o academia?</h2>"
              "<p>¿Tienes una cancha o academia? Publícala y gestiona agenda, cobros y alumnos desde el modo anfitrión.</p></div>"
              "<a class='btn' href='/anfitrion'>Cambiar a modo anfitrión</a></div>")

    cuerpo = (
        f"<style>{_CSS_PERFIL}</style>"
        "<div class='perf'><aside class='perf-lado'>" + ident + nivel + cuenta + "</aside>"
        "<div class='perf-main'><h1>Perfil</h1>"
        f"<p class='perf-sub'>{e(nombre)} · {e(email)}</p>"
        f"<div class='perf-grid'>{mods}</div>{grupo}{banner}</div></div>"
        "<script>(function(){\n"
        "document.querySelectorAll('[data-app]').forEach(function(b){ b.addEventListener('click', function(ev){ ev.preventDefault();\n"
        "  pcgConfirmar({titulo: b.dataset.titulo, mensaje: b.dataset.app, confirmar: 'Abrir la app', cancelar: 'Ahora no'})\n"
        f"   .then(function(ok){{ if(ok) window.open({ui.json_js(PLAY_URL)}, '_blank', 'noopener'); }});\n"
        "}); });\n"
        "})();</script>")
    return ui.shell("Perfil", cuerpo, sesion=ses, titulo_tab=f"Perfil · {MARCA}", ancho=True)
