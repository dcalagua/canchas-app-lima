"""PORTADA DE TENIS `/tenis` (pedido del director, 20-oct-2026: la gente del
tenis siente que la marca "suena a fútbol" y quiere hacer sus torneos y
alquilar canchas aquí). Es la puerta de entrada de raqueta: canchas de tenis
y pádel aprobadas, torneos vivos (cada uno con la marca de SU organizador),
busco partner, liga, boleadores y, para clubes, organizar un torneo o poner su
club. No hay datos nuevos: todo sale de las mismas tablas que el explorador."""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from marketing import campeonato_web
from web import campeonatos_logica as L
from web import catalogos, datos, horarios, iconos, miniaturas, sesion, ui
from web import router as _r
from web.ui import e
from web.comun import ETIQUETA_REF, es_referencial, ref_attr
from config import MARCA  # noqa: E402 — nombre y dominio de marca (un solo lugar)

router = APIRouter(include_in_schema=False)

_MAX_LOCALES = 8


def _locales(activas: list[str]) -> list[list[dict]]:
    canchas = [c for c in datos.canchas_publicas()
               if datos.reservable(c) and any(d in activas for d in _r._deportes_de(c))]
    return _r._agrupar_locales(canchas)[:_MAX_LOCALES]


def _por_hora(c: dict) -> float:
    """Precio por hora comparable: si cobra por turno, el equivalente por hora."""
    turno = float(c.get("precio_turno") or 0)
    if turno > 0:
        return horarios.precio_hora_equivalente(turno, int(c.get("duracion_slot_min") or 60))
    return float(c.get("precio_hora") or 0)


def _ic_deporte(dep: str, tam: int) -> str:
    return iconos.svg(dep, tam) or iconos.svg("cancha", tam)


def _tarjeta_local(cs: list[dict], activas: list[str]) -> str:
    c = cs[0]
    sim, _iso = _r._moneda_de(c)
    deps = []
    for x in cs:
        for d in _r._deportes_de(x):
            if d in activas and d not in deps:
                deps.append(d)
    # "desde" = la más barata POR HORA (una puede cobrar por turno de 1 h 30 y otra
    # por hora); se muestra con SU unidad, como en la ficha.
    con_precio = [x for x in cs if horarios.precio_publico(x)[0] > 0]
    precio = ""
    if con_precio:
        barato = min(con_precio, key=_por_hora)
        pvis, unidad = horarios.precio_publico(barato)
        precio = f"<span class='tn-precio'>desde {e(sim)} {float(pvis):.2f} <small>{e(unidad)}</small></span>"
    fotos = _r._fotos(c)
    dep = deps[0] if deps else "tenis"
    attr, etiqueta = ref_attr(dep)
    foto = (miniaturas.img(fotos[0], sizes="(max-width: 600px) 92vw, 320px", dims=False)
            + (ETIQUETA_REF if es_referencial(fotos[0]) else "") if fotos
            else f"<div class='tn-sinfoto'{attr}>{_ic_deporte(dep, 44)}{etiqueta}</div>")
    deps_txt = " · ".join(_r._deporte(d)[0] for d in deps)
    n = len(cs)
    return (f"<a class='tn-local' href='/reservar/{e(c['id'])}'>{foto}<div class='tn-cuerpo'>"
            f"<b>{e(_r._titulo_local(c))}</b><span>{e(_r._zona(c) or c.get('direccion') or '')}</span>"
            f"<span>{n} cancha{'s' if n != 1 else ''} · {e(deps_txt)}</span>{precio}</div></a>")


def _tarjeta_torneo(c: dict) -> str:
    org = campeonato_web.organizador_de(c)
    pill = L.estado(c)[1]
    if pill and ord(pill[0]) > 0x2000 and " " in pill:   # el emoji del app no va en la interfaz web
        pill = pill.split(" ", 1)[1]
    pill = e(pill)
    logo = (f"<img src='{e(org['logo'])}' alt=''>" if org["logo"]
            else f"<span class='tn-em'>{_ic_deporte(str(c.get('deporte') or 'tenis'), 30)}</span>")
    meta = " · ".join(x for x in [_r._deporte(c.get("deporte") or "tenis")[0], str(c.get("categoria") or ""),
                                  str(c.get("fechas") or "")] if x)
    return (f"<a class='tn-torneo' href='/c/{e(c['id'])}'>{logo}<div class='tn-cuerpo'>"
            f"<b>{e(c.get('nombre') or 'Torneo')}</b>"
            + (f"<span>Organiza {e(org['nombre'])}</span>" if org["nombre"] else "")
            + f"<span>{e(meta)}</span>"
            + (f"<span class='tn-pill'>{pill}</span>" if pill else "")
            + "</div></a>")


_CSS = """
.tn-hero{background:var(--azul-suave);border:1px solid var(--azul-tinte);color:var(--noche);border-radius:24px;padding:34px 32px;margin:18px 0 8px}
.tn-hero h1{font-size:clamp(26px,5vw,38px);line-height:1.12;letter-spacing:-.02em;margin:0}
.tn-hero p{margin:10px 0 0;color:var(--tenue);font-size:16px;max-width:600px}
.tn-acc{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}
.tn-sec{margin:32px 0 12px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.tn-sec h2{font-size:21px;letter-spacing:-.02em;margin:0;min-width:0}
.tn-sec a{display:inline-flex;align-items:center;flex:none;white-space:nowrap;font-weight:700;color:var(--azul);font-size:14px}
.tn-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(250px,100%),1fr));gap:16px}
.tn-local,.tn-torneo,.tn-caja,.tn-vacio{background:#fff;border:1px solid var(--trazo);border-radius:18px;color:inherit;text-decoration:none;min-width:0}
.tn-local,.tn-torneo,.tn-caja{display:flex;flex-direction:column;overflow:hidden;transition:border-color var(--dur),box-shadow var(--dur)}
.tn-local:hover,.tn-torneo:hover,.tn-caja:hover{border-color:var(--borde-fuerte);box-shadow:var(--sombra-sm)}
.tn-local img,.tn-sinfoto{width:100%;aspect-ratio:4/3;object-fit:cover;display:flex;align-items:center;justify-content:center;color:var(--azul);background:var(--azul-suave)}
.tn-cuerpo{padding:14px 16px 16px;display:flex;flex-direction:column;gap:3px;min-width:0}
.tn-cuerpo b{font-size:15.5px;overflow-wrap:anywhere}
.tn-cuerpo span{color:var(--tenue);font-size:13.5px;overflow-wrap:anywhere}
.tn-cuerpo .tn-precio{color:var(--noche);font-weight:700;margin-top:4px}
.tn-torneo{flex-direction:row;align-items:center;gap:12px;padding:12px}
.tn-torneo img,.tn-em{width:60px;height:60px;border-radius:14px;flex:none}
.tn-torneo img{object-fit:contain;background:#fff;border:1px solid var(--trazo)}
.tn-em{background:var(--azul-suave);color:var(--azul);display:flex;align-items:center;justify-content:center}
.tn-torneo .tn-cuerpo{padding:0}
.tn-cuerpo .tn-pill{align-self:flex-start;background:var(--azul-tinte);color:var(--azul-osc);border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700;margin-top:4px}
.tn-caja{padding:18px;gap:6px}
.tn-caja .ic{width:44px;height:44px;border-radius:12px;background:var(--azul-suave);color:var(--azul);display:inline-flex;align-items:center;justify-content:center;margin-bottom:4px}
.tn-caja b{font-size:16px}
.tn-caja>span:last-child,.tn-vacio{color:var(--tenue);font-size:14px}
.tn-vacio{padding:18px}
@media(max-width:560px){.tn-hero{padding:24px 20px}.tn-acc .btn{flex:1 1 100%}}
"""


@router.get("/tenis", response_class=HTMLResponse)
def pagina_tenis(request: Request) -> HTMLResponse:
    ses = sesion.de_request(request)
    activas = catalogos.raquetas_activas()                     # las que la torre tiene prendidas
    locales = _locales(activas)
    torneos = datos.campeonatos_publicos(tuple(activas), 12)
    titulo = catalogos.titulo_raquetas()                       # "Tenis y pickleball"
    frase = catalogos.frase_deportes(activas)
    frase_o = catalogos.frase_deportes(activas, "o")
    reservar = "".join(f"<a class='btn' href='/canchas?deporte={d}'>{iconos.svg(d, 18)} Reservar {e(catalogos.NOMBRE_DEPORTE[d])}</a>" for d in activas)
    canchas_html = ("<div class='tn-grid'>" + "".join(_tarjeta_local(g, activas) for g in locales) + "</div>" if locales
                    else f"<div class='tn-vacio'>Aún no hay canchas de {frase_o} aprobadas cerca. "
                         "¿Tienes un club? <a href='/anfitrion/nueva'>Ponlo aquí</a>.</div>")
    torneos_html = ("<div class='tn-grid'>" + "".join(_tarjeta_torneo(c) for c in torneos) + "</div>" if torneos
                    else "<div class='tn-vacio'>No hay torneos abiertos ahora. Organiza el tuyo: inscripciones, "
                         "llave o grupos, resultados y afiche, con la marca de tu club.</div>")
    cajas = [
        ("usuarios", "Busco partner", "Encuentra con quién jugar singles, dobles o pelotear cerca de ti.", "/partidos?tab=partner"),
        ("medalla", "Liga de tenis", "Ranking por nivel, retos y temporadas.", "/liga"),
        ("boleador", "Boleadores", "Contrata un boleador al reservar, o regístrate para bolear y cobrar.", "/anfitrion/boleador"),
        ("trofeo", "Organiza tu torneo", "Con tu logo y tu nombre primero: inscripción con pago, fixture y página pública.", "/anfitrion/campeonatos"),
    ]
    cajas_html = "<div class='tn-grid'>" + "".join(
        f"<a class='tn-caja' href='{u}'><span class='ic'>{iconos.svg(ic, 24)}</span><b>{e(t)}</b><span>{e(d)}</span></a>"
        for ic, t, d, u in cajas) + "</div>"
    cuerpo = (f"<style>{_CSS}</style>"
              f"<section class='tn-hero'><h1>{e(titulo)}, en un solo lugar</h1>"
              "<p>Reserva tu cancha, encuentra partner, juega torneos y sube en la liga. "
              "Los clubes organizan sus torneos con su propia marca.</p>"
              f"<div class='tn-acc'>{reservar}"
              f"<a class='btn sec' href='/anfitrion/campeonatos'>{iconos.svg('trofeo', 18)} Organizar un torneo</a></div></section>"
              f"<div class='tn-sec'><h2>Canchas de {e(frase)}</h2><a href='/canchas?deporte={activas[0]}'>Ver todas ›</a></div>"
              f"{canchas_html}"
              "<div class='tn-sec'><h2>Torneos</h2><a href='/anfitrion/campeonatos'>Organizar ›</a></div>"
              f"{torneos_html}"
              "<div class='tn-sec'><h2>Juega más</h2></div>"
              f"{cajas_html}"
              "<div class='tn-sec'><h2>¿Tienes un club?</h2></div>"
              "<div class='tn-vacio'>Pon tus canchas para recibir reservas pagadas en línea, arma tus torneos y "
              "gestiona tu academia. <a href='/anfitrion/nueva'>Pon tu club</a> · <a href='/anfitrion'>Modo anfitrión</a></div>")
    return ui.shell(titulo, cuerpo, sesion=ses, ancho=True,
                    titulo_tab=f"{titulo} · {MARCA}",
                    desc=f"Reserva canchas de {frase}, encuentra partner, juega torneos y la liga.",
                    canonical="/tenis")
