"""Piezas COMPARTIDAS de la web pública (antes al inicio de `web/router.py`):
constantes (Play, días de reserva, deportes, países, extras, amenidades),
país y moneda de una cancha, firma HMAC de un bloque asegurado, qué pasarela
cobra en cada moneda, fotos (propias / de Google / OSM), galería, "Cómo
llegar" y la página 404 de "Cancha no disponible".

`web/router.py` las re-exporta: el resto del código sigue usando
`web.router._pais_de`, `PLAY_URL`, etc.
"""

from __future__ import annotations

import hashlib
import html
import json
import hmac
from urllib.parse import quote, urlsplit

from fastapi.responses import HTMLResponse

import config
from paises import pais_de_coordenadas, moneda_de_pais, simbolo_de_moneda
from web import catalogos, miniaturas, pago_hospedado, sesion, ui
from web.ui import e
from web.estilos_v2 import DEPORTES_ILUSTRADOS, FOTOS_REF
from config import MARCA  # noqa: E402 — nombre y dominio de marca (un solo lugar)


PLAY_URL = "https://play.google.com/store/apps/details?id=pe.ebim.pichangol"
DIAS_ADELANTE = 30
DIAS_TIRA = 14
MAX_SLOTS = 4
DEPORTES = {"futbol": ("Fútbol", "⚽"), "tenis": ("Tenis", "🎾"), "padel": ("Pádel", "🏓"),
            "pickleball": ("Pickleball", "🥒"), "voley": ("Vóley", "🏐"), "basquet": ("Básquet", "🏀"),
            "futsal": ("Futsal", "⚽")}
CIUDAD_DEFECTO = {"PE": (-12.046, -77.043), "EC": (-2.17, -79.92), "BO": (-16.5, -68.15)}
NOMBRE_PAIS = {"PE": "Perú", "EC": "Ecuador", "BO": "Bolivia"}
EXTRAS_NOMBRE = {"arbitro": "Árbitro", "pelotero": "Pelotero (recoge pelotas)",
                 "pelota": "Alquiler de pelota", "pecheras": "Petos / pecheras",
                 "hidratacion": "Hidratación"}
# Claves de amenidades = las del APP (`catalogos.AMENIDADES`; así los chips y
# el modal de filtros reconocen lo que guardan los dueños). Se conservan las
# claves viejas de la web para datos que las tuvieran.
AMENIDAD_NOMBRE = {**{k: v[0] for k, v in catalogos.AMENIDADES.items()},
                   "estacionamiento": "Estacionamiento", "vestuarios": "Vestuarios",
                   "iluminacion": "Iluminación", "techada": "Techada", "tribuna": "Tribuna", "seguridad": "Seguridad"}


# ── helpers ───────────────────────────────────────────────────────────────────

def _pais_de(c: dict) -> str:
    return pais_de_coordenadas(c.get("lat"), c.get("lng"))


def _moneda_de(c: dict) -> tuple[str, str]:
    """(símbolo, ISO) de la cancha: su moneda congelada o la del país."""
    iso = moneda_de_pais(_pais_de(c))
    sim = (c.get("moneda") or "").strip() or simbolo_de_moneda(iso)
    if sim == "S/":
        iso = "PEN"
    elif sim == "$":
        iso = "USD"
    elif sim.lower().startswith("bs"):
        iso = "BOB"
    return sim, iso


def _deporte(clave: str) -> tuple[str, str]:
    k = (clave or "").lower()
    return DEPORTES.get(k, ((clave or "Deporte").capitalize(), "🏟️"))


def _deportes_de(c: dict) -> list[str]:
    lst = [str(x).lower() for x in (c.get("deportes") or []) if x]
    p = (c.get("deporte") or "").lower()
    if p and p not in lst:
        lst.insert(0, p)
    return lst or ([p] if p else [])


def _zona(c: dict) -> str:
    """Zona visible = el BARRIO real (reverse-geocode), espejo de
    `Cancha.zonaMostrable` del app. El `distrito` es un enum legado de Lima
    (sanBorja/surco/laMolina, referencial) que NO se muestra: salía "Sanborja"
    en canchas de cualquier ciudad (pedido del director, sep-2026)."""
    return (c.get("barrio") or "").strip()


def _secreto() -> bytes:
    # Misma clave que las sesiones web (sin secretos configurados, una
    # aleatoria del proceso: nunca una constante conocida).
    return sesion._secreto()


def _firma(ids: list[str]) -> str:
    return hmac.new(_secreto(), "|".join(sorted(ids)).encode(), hashlib.sha256).hexdigest()[:32]


def _firma_ok(ids: list[str], firma: str) -> bool:
    return bool(ids) and hmac.compare_digest(_firma(ids), (firma or "")[:32])


def _pago_web_disponible(iso: str) -> bool:
    """¿La web puede cobrar en esa moneda? Soles: Culqi en la misma página (con
    llave pública cargada, aunque sea de prueba, el formulario se muestra: así
    lo revisa la pasarela). Dólares / bolivianos: la pasarela HOSPEDADA del
    país (`web/pago_hospedado.py`: Ecuador por la fachada `pasarela_ec`,
    Bolivia Libélula; en dev/QAS sin llaves, la simulada)."""
    if iso == "PEN":
        return bool(config.CULQI_PUBLIC_KEY)
    return bool(pago_hospedado.pasarela_para(iso))


def _pasarela_web(iso: str) -> str:
    """'culqi' en soles; la clave de la pasarela hospedada en $ / Bs."""
    return "culqi" if iso == "PEN" else pago_hospedado.pasarela_para(iso)


def _fotos(c: dict) -> list[str]:
    # FOTOS PROPIAS DE LOS LOCALES (`propiedad/fotos_locales.py`): un local que
    # ya tiene sus fotos (`ok`) o cuyo plazo venció (`vencido`) muestra SOLO
    # sus fotos propias, nunca las de Google guardadas en la fila.
    from propiedad import fotos_locales as _fl
    solo_propias = _fl.fotos_para(c)
    if solo_propias:
        return solo_propias
    crudas = sin_referenciales(_fotos_crudas(c))
    if solo_propias is None:
        return crudas
    # Plazo vencido y sin fotos propias: fuera las de Google. Las de EJEMPLO de la
    # marca (locales demo) sí valen: no cuestan nada y van con su etiqueta.
    return crudas if solo_referenciales(crudas) else []


def es_referencial(u: str) -> bool:
    """¿Es una foto de EJEMPLO de la marca (`static/brand/fotos/`), no del local?"""
    try:
        return urlsplit(str(u or "")).path.startswith("/static/brand/fotos/")
    except ValueError:
        return False


def solo_referenciales(fs: list[str]) -> bool:
    return bool(fs) and all(es_referencial(u) for u in fs)


def sin_referenciales(fs: list[str]) -> list[str]:
    """Con al menos una foto real, las de ejemplo desaparecen."""
    return [u for u in fs if not es_referencial(u)] or fs


ETIQUETA_REF = "<span class='ref'>Foto referencial</span>"


def ref_attr(dep: str | None) -> tuple[str, str]:
    """(atributos, etiqueta) del `.sinfoto` de un local REGISTRADO: foto de ejemplo
    de su deporte + "Foto referencial". Sin foto para ese deporte → solo la
    ilustración (`dep_attr`) y sin etiqueta: una ilustración no engaña a nadie."""
    attr = dep_attr(dep)
    return (attr + " data-ref", ETIQUETA_REF) if str(dep or "").strip().lower() in FOTOS_REF else (attr, "")


def _sinfoto_ficha(c: dict) -> str:
    """Portada de la ficha sin fotos. Un lugar SIN REGISTRAR (Google/OSM) conserva la
    ilustración: ahí una foto de ejemplo haría creer que el local se ve así."""
    dep = c.get("deporte")
    sin_registrar = str(c.get("id") or "").startswith(("gp_", "osm_"))
    attr, etiqueta = (dep_attr(dep), "") if sin_registrar else ref_attr(dep)
    return f"<div class='galeria una' id='galeria'><div class='sinfoto principal'{attr}>{_deporte(dep)[1]}{etiqueta}</div></div>"


def _fotos_crudas(c: dict) -> list[str]:
    """Portada + galería TAL CUAL están en la fila (el editor del dueño)."""
    out = []
    for u in [c.get("foto_url")] + list(c.get("fotos") or []):
        u = str(u or "").strip()
        if u.startswith("http") and u not in out:
            out.append(u)
    return out


def dep_attr(dep: str | None) -> str:
    """` data-dep='tenis'` para `.sinfoto`: la ilustración de cancha de ese
    deporte (`web/estilos_v2.py`). Un deporte sin ilustración → "" (emoji)."""
    d = str(dep or "").strip().lower()
    return f" data-dep='{d}'" if d in DEPORTES_ILUSTRADOS else ""


def _foto_card(c: dict) -> str:
    fs = _fotos(c)
    if fs:
        return miniaturas.img(fs[0], c.get("nombre") or "")
    return f"<div class='sinfoto'{dep_attr(c.get('deporte'))}>{_deporte(c.get('deporte'))[1]}</div>"


def _sin_google(c: dict) -> bool:
    """¿El local de la cancha ya no usa fotos de Google? (ok / vencido)."""
    from propiedad import fotos_locales as _fl
    est = _fl.estado_de_cancha(c)
    return bool(est and est.get("sin_google"))


def _es_osm(lugar_id) -> bool:
    """Lugar de OpenStreetMap (`osm_n123`; el APK puede mandar `gp_osm_…`)."""
    i = str(lugar_id or "")
    return i.startswith("osm_") or i.startswith("gp_osm_")


def galeria_visor(clase: str, partes: str, fotos: list[str]) -> str:
    """Galería con fotos REALES lista para el visor ampliado de `ui.JS_NAV`
    (clic en una foto o en "Mostrar todas las fotos"): lleva TODAS las fotos en
    `data-fotos`, aunque el mosaico muestre solo las primeras."""
    from web import iconos
    n = len(fotos)
    boton = (f"<button type='button' class='gal-todas'>{iconos.svg('v3_fotos', 16)} Mostrar todas las fotos ({n})</button>"
             if n >= 2 else "")
    return (f"<div class='{clase}' data-fotos='{html.escape(json.dumps(fotos), quote=True)}'>"
            f"{partes}{boton}{ETIQUETA_REF if solo_referenciales(fotos) else ''}</div>")


def _galeria(c: dict) -> str:
    fs = _fotos(c)
    if not fs and _es_osm(c.get("id")):
        # Lugar de OpenStreetMap: nunca se le pide foto a Google.
        return _sinfoto_ficha(c)
    if not fs and _sin_google(c):
        # Local cuyo plazo para subir fotos propias venció: placeholder, sin
        # pedirle nada a Google (`propiedad/fotos_locales.py`).
        return _sinfoto_ficha(c)
    if not fs:
        # Sin fotos propias: la galería arranca con el placeholder y un script
        # pide a /web/foto la PRIMERA FOTO de Google del lugar (como el app).
        q = (f"id={quote(str(c.get('id') or ''))}&nombre={quote(str(c.get('nombre') or ''))}"
             f"&club={quote(str(c.get('club') or ''))}&lat={c.get('lat') or 0}&lng={c.get('lng') or 0}")
        return (_sinfoto_ficha(c) +
                "<script>(function(){fetch('/web/foto?" + q + "').then(function(r){return r.json();}).then(function(j){"
                "var f=(j&&j.fotos)||[];if(!f.length)return;var g=document.getElementById('galeria');if(!g)return;"
                "g.dataset.fotos=JSON.stringify(f);var T=f.length>1?'<button type=button class=gal-todas>Mostrar todas las fotos ('+f.length+')</button>':'';"
                "var esc=function(s){return String(s).replace(/[&<>\"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c];});};"
                "var g9=(j&&j.minis_g)||[],m=(j&&j.minis)||[];"
                "var im=function(i,cl,sz,ms){var x=ms[i]||{};return '<img'+(cl?' class='+cl:'')+' src=\"'+esc(x.s||f[i])+'\"'+(x.ss?' srcset=\"'+esc(x.ss)+'\" sizes=\"'+sz+'\"':'')+' alt=\"\" decoding=async'+(cl?'':' loading=lazy')+'>';};"
                "var P='" + miniaturas.SIZES_PRINCIPAL + "',S='" + miniaturas.SIZES_CHICA + "';"
                "if(f.length===1){g.innerHTML=im(0,'principal',P,g9);if(window.pcgGaleria)pcgGaleria();return;}"
                "var n=f.length>=5?5:(f.length>=3?3:2);g.className='galeria'+(n===5?' bento':(n===2?' par':''));"
                "g.innerHTML=im(0,'principal',P,g9)+f.slice(1,n).map(function(u,i){return im(i+1,'',S,m);}).join('')+T;if(window.pcgGaleria)pcgGaleria();"
                "}).catch(function(){});})();</script>")
    principal = miniaturas.img(fs[0], c.get("nombre") or "", w=960, sizes=miniaturas.SIZES_PRINCIPAL,
                               clase="principal", prioridad=True)
    if len(fs) == 1:
        return galeria_visor("galeria una", principal, fs)
    # Mosaico: 5 fotos → 1 grande + 4; 3-4 → 1 grande + 2; 2 → mitades.
    n = 5 if len(fs) >= 5 else (3 if len(fs) >= 3 else 2)
    partes = [principal] + [miniaturas.img(u, sizes=miniaturas.SIZES_CHICA) for u in fs[1:n]]
    clase = "galeria bento" if n == 5 else ("galeria par" if n == 2 else "galeria")
    return galeria_visor(clase, "".join(partes), fs)


def _maps(c: dict) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={c.get('lat')},{c.get('lng')}"


def _no_encontrada(que: str = "Cancha no disponible") -> HTMLResponse:
    r = ui.shell(que, (f"<div class='panel' style='text-align:center;margin-top:24px'><h1>{e(que)}</h1>"
                          "<p class='sub'>Puede que el enlace sea viejo o que el local haya dejado de "
                          f"publicar en {MARCA}.</p><div class='acciones' style='justify-content:center'>"
                          "<a class='btn' href='/canchas'>Ver canchas disponibles</a></div></div>"))
    r.status_code = 404   # nunca un "soft 404" (Google lo indexaría como página válida)
    return r
