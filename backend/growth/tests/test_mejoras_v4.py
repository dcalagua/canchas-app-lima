"""MEJORAS WEB v4 (dic-2026): lo crítico de docs/plan/AUDITORIA_Y_PLAN_V4_PG.md.

  · OSM: un salón de recepciones ("Salder de Receptiones") no es una cancha;
  · cortacircuitos de Postgres: con la base caída cada página responde al instante;
  · un solo cálculo de país en el navegador, igual al del servidor (EC y BO);
  · correos: la pastilla de un pago rechazado no sale verde y todo va escapado;
  · el celular reserva el alto de la barra inferior con `.tabbar-esp`;
  · un único estado vacío en la portada (academias incluidas).

Lo propio de cada zona vive en `test_mejoras_v4_{publicas,jugador,anfitrion,torre}.py`.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

import config  # noqa: E402
import correos  # noqa: E402
import main  # noqa: E402
import paises  # noqa: E402
from db import pg  # noqa: E402
from web import descubrir, estilos_v3, explorador, osm, ui  # noqa: E402

from test_web_reservas import db  # noqa: E402,F401  (base web simulada)

anon = TestClient(main.app)


# ── OpenStreetMap ─────────────────────────────────────────────────────────────

def test_osm_descarta_locales_que_no_son_canchas():
    assert osm.deporte_osm("soccer", "Salder de Receptiones") is None
    for n in ("Salón de Eventos Los Álamos", "High School Saint George", "Recepciones El Dorado",
              "Unidad Educativa Bolívar", "Colegio San Martín", "Capilla Santa Rosa", "Mercado Central", "MINCETUR"):
        assert osm.deporte_osm("soccer", n) is None, n
    # Nombres de clubes de verdad que contienen un trozo de esas palabras.
    for n in ("Fútbol de Salón Los Pinos", "Club Salonika", "Deportivo Mercadal", "La Bombonera"):
        assert osm.deporte_osm("soccer", n) == "futbol", n


def test_osm_excluye_por_id_aunque_cambie_el_nombre():
    assert "w437677690" in osm.IDS_EXCLUIDOS
    fila = [-12.12, -77.0, "soccer", "Club Los Cedros", "lima"]
    assert osm.procesar([fila + ["w437677690", "pitch"]]) == []
    assert len(osm.procesar([fila + ["w1", "pitch"]])) == 1


def test_osm_archivo_real_sin_salones_y_con_canchas():
    _, lista = osm.cargar(osm.ARCHIVO)
    assert len(lista) > 1300
    assert not [c["nombre"] for c in lista if osm.NO_DEPORTIVOS.search(osm._sin_tildes(c["nombre"]))]
    assert not [c for c in lista if "salder" in c["nombre"].lower()]


def test_osm_radio_elegido_acotado():
    assert descubrir._radio_osm(0) == descubrir._radio_osm(None) == descubrir.RADIO_M  # sin elección, el de siempre
    assert descubrir._radio_osm(12000) == 12000
    assert descubrir._radio_osm(1) == descubrir.RADIO_OSM_MIN
    assert descubrir._radio_osm(10**9) == descubrir.RADIO_OSM_MAX


# ── Cortacircuitos de Postgres ────────────────────────────────────────────────

@pytest.fixture
def base_caida(monkeypatch):
    """Base que no responde; `intentos` cuenta cuántas veces se quiso conectar."""
    intentos = []
    estado = {"viva": False, "error": OSError("connection timeout expired")}

    class Conx:
        closed = False
        autocommit = False

    def conectar():
        intentos.append(1)
        if not estado["viva"]:
            raise estado["error"]
        return Conx()
    monkeypatch.setattr(pg, "_conn", conectar)
    monkeypatch.setattr(pg, "PAUSA_SEG", 15)
    monkeypatch.setattr(pg, "_corte", {"hasta": 0.0, "error_en": 0.0})
    return intentos, estado


def test_corte_no_reintenta_durante_la_pausa(base_caida):
    intentos, _ = base_caida
    with pytest.raises(OSError):
        pg._nueva_pool()
    for _ in range(20):
        with pytest.raises(pg.BaseEnPausa):
            pg._nueva_pool()
    assert len(intentos) == 1 and pg.error_hace_seg() is not None


def test_corte_se_recupera_solo(base_caida):
    intentos, estado = base_caida
    with pytest.raises(OSError):
        pg._nueva_pool()
    estado["viva"] = True
    pg._corte["hasta"] = 0.0  # terminó la pausa
    assert pg._nueva_pool().autocommit is True
    assert pg.error_hace_seg() is None and pg._nueva_pool() and len(intentos) == 3


def test_corte_un_solo_hilo_prueba_al_terminar_la_pausa(base_caida, monkeypatch):
    with pytest.raises(OSError):
        pg._nueva_pool()
    pg._corte["hasta"] = 0.0
    probando, seguir, n = threading.Event(), threading.Event(), []

    def lenta():
        n.append(1)
        probando.set()
        seguir.wait(5)
        raise OSError("sigue caída")
    monkeypatch.setattr(pg, "_conn", lenta)

    def probar():
        with pytest.raises(OSError):
            pg._nueva_pool()
    t = threading.Thread(target=probar)
    t.start()
    assert probando.wait(5)
    with pytest.raises(pg.BaseEnPausa):  # los demás no se cuelgan esperando
        pg._nueva_pool()
    seguir.set()
    t.join(5)
    assert len(n) == 1


def test_corte_ignora_la_falta_de_cupos(base_caida):
    """"Too many connections" = la base responde: el siguiente intento es válido."""
    intentos, estado = base_caida
    estado["error"] = OSError("FATAL: too many connections for role")
    for _ in range(3):
        with pytest.raises(OSError) as ex:
            pg._nueva_pool()
        assert not isinstance(ex.value, pg.BaseEnPausa)
    assert len(intentos) == 3


def test_salud_y_head_de_la_portada():
    assert "db_error_hace_seg" in anon.get("/health").json()
    r = anon.head("/")
    assert r.status_code == 200 and r.content == b""


# ── País en el navegador ──────────────────────────────────────────────────────

CIUDADES = {"Lima": (-12.05, -77.04), "Arequipa": (-16.40, -71.54), "Piura": (-5.19, -80.63), "Cusco": (-13.53, -71.97),
            "Quito": (-0.18, -78.47), "Guayaquil": (-2.19, -79.89), "Cuenca": (-2.90, -79.00), "Manta": (-0.95, -80.73),
            "La Paz": (-16.50, -68.15), "Santa Cruz": (-17.78, -63.18), "Cochabamba": (-17.39, -66.16), "Tarija": (-21.53, -64.73)}


def _js_pais() -> str:
    js = ui.JS_NAV
    ini = js.index("var CAJAS = ")
    return js[ini:js.index("return mejor; };", ini) + len("return mejor; };")]


def test_pais_sale_de_las_mismas_cajas_del_servidor():
    cajas = json.loads(re.search(r"var CAJAS = (\{.*?\});", _js_pais()).group(1))
    assert {k: tuple(v) for k, v in cajas.items()} == paises._CAJAS
    assert paises.pais_de_coordenadas(*CIUDADES["Quito"]) == "EC"
    assert paises.pais_de_coordenadas(*CIUDADES["La Paz"]) == "BO"
    # Una sola implementación: nadie la vuelve a escribir en su página.
    import glob
    for f in glob.glob(os.path.join(os.path.dirname(ui.__file__), "*.py")):
        src = open(f, encoding="utf-8").read()
        assert "function paisDe(" not in src and "function jpPaisDe(" not in src, f


@pytest.mark.skipif(not shutil.which("node"), reason="requiere node")
def test_pais_en_el_navegador_igual_que_el_servidor():
    prog = ("var window = {}; " + _js_pais() + " console.log(JSON.stringify("
            + json.dumps(list(CIUDADES.values())) + ".map(function(p){ return window.pcgPaisDe(p[0], p[1]); })));")
    out = json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True, timeout=30).stdout)
    assert dict(zip(CIUDADES, out)) == {n: paises.pais_de_coordenadas(*p) for n, p in CIUDADES.items()}


# ── Correos ───────────────────────────────────────────────────────────────────

def test_pastilla_de_un_pago_que_no_salio_nunca_es_verde():
    for t in ("Pago rechazado", "PAGO RECHAZADO", "Comprobante rechazado", "Pago vencido", "Pago anulado", "Pago cancelado",
              "Pago fallido", "Pago no confirmado"):
        assert correos._pastilla(t) == (correos._MAL_BG, correos._MAL_FG), t
    for t in ("Constancia de pago", "Pago confirmado", "Recibo"):
        assert correos._pastilla(t) == (correos._OK_BG, correos._OK_FG), t
    for t in ("Pago por confirmar", "Pago pendiente", "Recordatorio", ""):
        assert correos._pastilla(t) == (correos._TINTE, correos._AZUL_OSC), t


def test_correo_escapa_todo_lo_que_escribe_una_persona():
    x = "<img src=x onerror=alert(1)>\"'"
    html, _ = correos.plantilla(titulo=x, saludo=x, intro=x, datos=[(x, x)], lineas=[(x, x)], total=(x, x),
                                boton=(x, "javascript:alert(1)"), notas=[x], etiqueta=x)
    assert "<img src=x" not in html and "javascript:" not in html
    assert "&lt;img src=x" in html
    con_comilla, _ = correos.plantilla(titulo="t", saludo="s", intro="i", datos=[], lineas=[], total=None,
                                       boton=("Ver", "https://x.pe/?a='onmouseover='alert(1)"), notas=[], etiqueta="Aviso")
    assert "?a='onmouseover" not in con_comilla


# ── Barra inferior del celular ────────────────────────────────────────────────

def test_tabbar_reserva_su_alto_en_el_celular(db):  # noqa: F811
    html = anon.get("/canchas").text
    assert html.count("class='tabbar-esp'") == 1
    assert html.index("<footer") < html.index("class='tabbar-esp'") < html.index("class='tabbar'")
    css = estilos_v3.CSS
    assert ".tabbar,.tabbar-esp{display:none}" in css                       # escritorio: no ocupa nada
    assert re.search(r"\.tabbar-esp\{display:block;height:calc\(62px \+ env\(safe-area-inset-bottom", css)


# ── Portada: un solo estado vacío ─────────────────────────────────────────────

def test_academias_vacias_con_un_solo_mensaje(db, monkeypatch):  # noqa: F811
    monkeypatch.setattr(explorador.datos, "academias_publicas", lambda: [])
    html = anon.get("/canchas?deporte=academias").text
    assert html.count("class='expl-nada'") == 1 and "Todavía no hay academias publicadas" in html
    assert "id='vacio'" not in html and "id='academias'" not in html


def test_con_canchas_publicadas_solo_existe_el_aviso_del_filtro(db):  # noqa: F811
    html = anon.get("/").text
    assert html.count("id='vacio'") == 1 and "class='expl-nada'" not in html
    dep_vacio = anon.get("/canchas?deporte=voley").text
    assert dep_vacio.count("class='expl-nada'") + dep_vacio.count("id='vacio'") == 1


def _js_fn(nombre: str) -> str:
    """Cuerpo de una función del JS del explorador (hasta la siguiente del mismo nivel)."""
    return explorador._JS_EXPLORAR.split(f"function {nombre}(", 1)[1].split("\n  }\n", 1)[0]


def test_sin_nada_no_cuenta_los_esqueletos():
    js = _js_fn("aplicar")
    assert "sd.querySelectorAll('.lst:not(.esq)')" in js and "sd.querySelectorAll('.lst')" not in js
    assert "classList.toggle('sin-nada', !nr && !nd)" in js
    # Mientras cargan los esqueletos no se afirma "no encontramos nada".
    assert "sd.querySelector('.esq')" in _js_fn("pintarAviso")
    assert ".expl.sin-nada:not(.con-mapa)~.btn-mapa{opacity:0;visibility:hidden}" in estilos_v3.CSS
    assert ".expl.sin-nada .lista{padding-bottom:0}" in estilos_v3.CSS
    assert ".expl.sin-nada~.marca>.franja:first-child{margin-top:0}" in estilos_v3.CSS


def test_descubiertas_vacias_limpian_y_vuelven_a_contar():
    vacia = re.search(r"if\(!lista\.length\)\{(.*?)return; \}", _js_fn("pintarDescubiertas")).group(1)
    assert vacia.index("grid.innerHTML = ''") < vacia.index("sec.style.display = 'none'") < vacia.index("aplicar();")
    assert ".catch(function(){ pintarDescubiertas([]); })" in _js_fn("descubrir")


def test_tarjeta_sin_resultados_con_radar_en_css():
    css = estilos_v3.CSS
    assert ".expl-aviso.vacio-total{" in css and "@keyframes vacioPulso{" in css and "rgba(48,86,237,.24)" in css
    assert re.search(r"@media\(prefers-reduced-motion:reduce\)\{\.vacio-radar::before,\.vacio-radar::after\{animation:none\}", css)
    js = _js_fn("pintarAviso")
    assert "v.classList.toggle('vacio-total', !nd)" in js   # con descubiertas debajo sigue la línea compacta
    assert "vacio-radar" in js and "<h3>" in js and "vacio-acc" in js
    assert not re.search(r"[\U0001F300-\U0001FAFF]", js)


def test_vacio_por_deporte_ofrece_ver_todos_los_deportes(db):  # noqa: F811
    js = _js_fn("pintarAviso")
    assert "if(C.depNombre) bs.push('<a class=\"btn sec\" href=\"/canchas\">Ver todos los deportes</a>')" in js
    for ruta, nombre in (("/canchas?deporte=pickleball", "pickleball"), ("/canchas?deporte=voley", "vóley"),
                         ("/canchas", ""), ("/canchas?deporte=academias", "")):
        html = anon.get(ruta).text
        cfg = json.loads(re.search(r"window\.__explorar=(\{.*?\});</script>", html).group(1))
        assert cfg["depNombre"] == nombre, ruta
    # Deporte sin ningún local publicado: el mismo aviso (lo pinta el JS), no una segunda tarjeta.
    html = anon.get("/canchas?deporte=pickleball").text
    assert html.count("id='vacio'") == 1 and "class='expl-nada'" not in html


def test_portada_sin_restos_oscuros_ni_emojis_en_las_categorias(db):  # noqa: F811
    html = anon.get("/").text
    marca = html.split("class='marca'", 1)[1]
    for viejo in ("linear-gradient(135deg,#0B", "portada_noche", "50vw"):
        assert viejo not in marca, viejo
    assert all(len(c) == 2 and c[1].isprintable() and not re.search(r"[\U0001F300-\U0001FAFF]", c[1])
               for c in explorador.CATEGORIAS)
    # Contenido que exigen Culqi e INDECOPI.
    for texto in ("Libro de Reclamaciones", "Términos", "Devoluciones", "Privacidad", "RUC", "id='c_apoderado'"):
        assert texto in html, texto


# ── Acceso de revisión y Torre ────────────────────────────────────────────────

def test_entrar_acceso_de_revision_colapsado(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_WEB_CLIENT_ID", "cid.apps.googleusercontent.com")
    monkeypatch.setattr(config, "WEB_USUARIOS_PRUEBA", "rev@x.com:Clave-1234")
    anon.cookies.clear()
    h = anon.get("/entrar?volver=/canchas").text
    assert "<details id='revision'" in h and "location.hash==='#revision'" in h and "hashchange" in h
    assert "loading='lazy'" not in h.split("ent-form", 1)[0].split("<main", 1)[1]
    assert "pcgCargando('Entrando…')" in h and "href='/canchas'>‹ Explorar canchas" in h and "/entrar'>" in h


@pytest.mark.skipif(not shutil.which("node"), reason="requiere node")
def test_la_torre_escapa_los_datos_de_los_usuarios():
    from test_mejoras_v4_torre import _node
    out = _node("""console.log(JSON.stringify([esc(`<img src=x onerror="a('b')">`), jsa("');alert(1);('"), urlSegura('javascript:alert(1)')]));""")
    assert out[0] == "&lt;img src=x onerror=&quot;a(&#39;b&#39;)&quot;&gt;"
    assert not re.search("[<>\"']", out[1]) and out[2] == ""


# ── v4.2 · pulido visual ────────────────────────────────────────────────────

def test_academia_la_foto_real_va_antes_que_el_logo():
    from web import academia
    logo, f1, f2 = "https://x.test/logo.png", "https://x.test/1.jpg", "https://x.test/2.jpg"
    a = {"nombre": "Aca", "deporte": "tenis", "logoUrl": logo, "fotos": [f1, f2]}
    assert academia._fotos_academia(a) == [f1, f2, logo]
    assert "con-logo" not in academia._galeria(a)
    assert "con-logo" not in academia._galeria({**a, "fotos": [logo]})       # misma imagen como foto y logo: es una foto
    assert academia._fotos_academia({**a, "fotos": [logo, f1]}) == [logo, f1]
    assert "con-logo" in academia._galeria({**a, "fotos": []})               # solo el logo: entero, sin recortar


def test_legal_los_documentos_pasan_a_otra_linea_en_escritorio():
    from fastapi.testclient import TestClient
    from main import app
    h = TestClient(app).get("/legal/terminos").text
    assert "@media(min-width:640px){.doc-nav{flex-wrap:wrap" in h
    assert "Libro de Reclamaciones</a></nav>" in h


def test_torre_ver_ficha_en_una_sola_linea():
    from propiedad import panel
    src = open(panel.__file__, encoding="utf-8").read()
    assert '<span class="cq-est">${c.verificada' in src
    assert ".cq-est{display:flex;align-items:center;gap:8px}" in src and ".cq-est a{white-space:nowrap}" in src


def test_tiras_del_jugador_se_desvanecen_y_el_flotante_no_tapa():
    from web import jugador_partidos as jp, ui
    assert ".bil-nav,.lg-tabs,.lg-fil,.jp-chips" in ui.JS_NAV and ".jp-chips,.mk-cats,.doc-nav).mas-der" in ui.CSS
    assert ".jp-wrap.con-fab{padding-bottom:84px}" in jp._CSS_JY and "function libre()" in jp._JS_PARTIDOS


# ── v4.3 · fotos de ejemplo, mapa, marketplace y ficha ────────────────────────

_FOTOS_DIR = os.path.join(os.path.dirname(main.__file__), "static", "brand", "fotos")
_FOTOS = ("futbol", "futbol_2", "futbol_noche", "tenis", "tenis_2", "pickleball", "padel", "padel_2", "basquet", "voley",
          "clubhouse", "recepcion", "terraza", "academia_tenis")




def test_fotos_de_ejemplo_son_webp_ligeras_y_se_sirven():
    from PIL import Image
    assert {f[:-5] for f in os.listdir(_FOTOS_DIR) if f.endswith(".webp")} == set(_FOTOS)
    for n in _FOTOS:
        ruta = os.path.join(_FOTOS_DIR, n + ".webp")
        assert os.path.getsize(ruta) < 100 * 1024, n
        with Image.open(ruta) as im:
            assert im.format == "WEBP" and 700 <= im.width <= 960, n
    r = anon.get("/static/brand/fotos/futbol.webp")
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
    # Toda foto que pide el CSS existe.
    assert set(re.findall(r"/static/brand/fotos/(\w+)\.webp", ui.CSS)) <= set(_FOTOS)


def _cancha(**kw):
    return {"id": "c1", "nombre": "Fútbol 1", "club": "Club Uno", "deporte": "futbol", "deportes": ["futbol"], "precio_hora": 100,
            "lat": -12.1, "lng": -77.0, "dueno": "d@x.com", "verificada": True, "registrada": True, "fotos": [], **kw}


def test_etiqueta_foto_referencial_solo_sin_fotos_reales(monkeypatch):
    from web import comun
    monkeypatch.setattr(explorador, "_sin_google", lambda c: False)
    ref, real = "<span class='ref'>Foto referencial</span>", "https://x.test/real.jpg"
    demo = "https://pg.ebim.pe/static/brand/fotos/futbol.webp"
    for pinta in (lambda c: explorador._tarjeta([c], {}, ""), comun._galeria):
        h = pinta(_cancha())
        assert "data-dep='futbol' data-ref" in h and ref in h
        assert ref not in pinta(_cancha(fotos=[real]))
        assert ref in pinta(_cancha(fotos=[demo]))                 # galería de ejemplo de una demo
        mezcla = pinta(_cancha(fotos=[demo, real]))                # apenas hay una real, las de ejemplo se van
        assert ref not in mezcla and "brand/fotos" not in mezcla and real in mezcla
        # Sin foto de ese deporte queda la ilustración, que no necesita etiqueta.
        h = pinta(_cancha(deporte="natacion", deportes=["natacion"]))
        assert "data-dep='natacion'" in h and "data-ref" not in h and ref not in h
    # Lo NO registrado o sin verificar nunca lleva foto de ejemplo.
    assert "data-ref" not in comun._galeria(_cancha(id="osm_w1")) and "data-ref" not in comun._galeria(_cancha(id="gp_x"))
    assert "data-ref" not in explorador._tarjeta([_cancha(verificada=False)], {}, "")
    assert "data-ref" not in explorador._JS_EXPLORAR
    # Dos canchas de fútbol vecinas no muestran la misma foto.
    assert ".lst:nth-child(3n+2) :is(.sinfoto,.tn-sinfoto)[data-ref][data-dep=futbol]{background-image:url(/static/brand/fotos/futbol_2.webp)}" in ui.CSS
    assert ".lst:nth-child(3n) :is(.sinfoto,.tn-sinfoto)[data-ref][data-dep=futbol]{background-image:url(/static/brand/fotos/futbol_noche.webp)}" in ui.CSS


def test_plazo_de_fotos_vencido_quita_las_de_google_pero_no_las_de_ejemplo(monkeypatch):
    """En QAS las canchas demo tienen el plazo vencido: sin esto el SQL no se vería."""
    from propiedad import fotos_locales
    from web import comun
    google, demo = "https://lh3.googleusercontent.com/x", "https://pg.ebim.pe/static/brand/fotos/tenis.webp"
    monkeypatch.setattr(fotos_locales, "fotos_para", lambda c: [])
    assert comun._fotos(_cancha(fotos=[google])) == []
    assert comun._fotos(_cancha(fotos=[demo])) == [demo]
    assert comun._fotos(_cancha(fotos=[demo, google])) == []
    monkeypatch.setattr(fotos_locales, "fotos_para", lambda c: ["https://x.test/propia.jpg"])
    assert comun._fotos(_cancha(fotos=[demo])) == ["https://x.test/propia.jpg"]


def test_mapa_tu_ubicacion_es_un_punto_que_no_tapa_precios():
    js = explorador._JS_EXPLORAR
    assert ">Tú</span>" not in js and js.count("pinYo()") == 3
    assert 'title="Tu ubicación" aria-label="Tu ubicación"' in js and "zIndexOffset: -10000" in js
    yo = re.search(r"\.pin-precio\.yo,[^{]*\{([^}]*)\}", estilos_v3.CSS)[1]
    for x in ("width:16px", "height:16px", "border:3px solid #fff", "0 0 0 6px rgba(48,86,237,.22)"):
        assert x in yo, x
    assert ".leaflet-marker-icon.sel{z-index:10000!important}" in estilos_v3.CSS


def test_sql_de_fotos_para_qas_solo_toca_demos_sin_fotos_propias():
    raiz = os.path.join(os.path.dirname(main.__file__), "..", "..", "docs", "piloto", "qas_fotos_ejemplo_canchas.sql")
    if not os.path.exists(raiz):
        pytest.skip("sin docs/ (imagen del backend)")
    sql = open(raiz, encoding="utf-8").read()
    codigo = "\n".join(x.split("--")[0] for x in sql.splitlines()).lower()
    assert codigo.count("update ") == 1 and not re.search(r"\b(delete|drop|truncate|insert|alter)\b", codigo)
    assert r"c.id like 'demo\_%'" in codigo and "not like '%/static/brand/%'" in codigo
    assert codigo.count("begin;") == codigo.count("commit;") == 1
    usadas = {x for g in re.findall(r"array\[([^\]]+)\]", codigo) for x in re.findall(r"'(\w+)'", g)}
    assert usadas and usadas <= set(_FOTOS)


def test_ficha_sin_turno_el_boton_lleva_a_los_horarios(db):
    h = anon.get("/reservar/c_lima").text
    assert "id='btnPagar'>Elige un horario</button>" in h and "id='reservar'" in h
    assert "function irAPagar(){ if(Object.keys(sel).length) pagar(); else verHorarios(); }" in h
    assert h.count("addEventListener('click', irAPagar)") == 2 and "$('btnPagar').disabled = !n" not in h


def test_producto_sin_sesion_pide_entrar_antes_de_comprar(monkeypatch):
    from web import datos, jugador_market as jm
    monkeypatch.setattr(config, "GOOGLE_WEB_CLIENT_ID", "cid.apps.googleusercontent.com")
    monkeypatch.setattr(config, "CULQI_PUBLIC_KEY", "pk_test_x")
    monkeypatch.setattr(datos, "esta_verificado", lambda e: True)
    monkeypatch.setattr(jm, "perfiles", lambda es: {})
    monkeypatch.setattr(jm, "producto", lambda pid: {"id": pid, "nombre": "Pelota", "descripcion": "", "precio": 89.0, "moneda": "S/",
                        "categoria": "pelotas", "foto_url": "", "stock": 3, "activo": True, "vendedor_email": "v@x.com", "vendedor_nombre": "V"})
    anon.cookies.clear()
    h = anon.get("/marketplace/p1").text
    assert "Inicia sesión con Google para comprar" in h and "href='#loginBox'>Inicia sesión</a>" in h and "onGoogleCred" in h
    assert "data-pagar" not in h and "Comprar · S/" not in h and "checkout.culqi.com" not in h and "id='medioPago'" not in h
    assert ".mk-foto{aspect-ratio:4/3;max-height:440px" in jm._CSS


def test_enlace_de_revision_discreto(monkeypatch):
    from web import sesion
    monkeypatch.setattr(config, "GOOGLE_WEB_CLIENT_ID", "cid")
    monkeypatch.setattr(config, "WEB_USUARIOS_PRUEBA", "rev@x.com:Clave-1234")
    h = sesion.enlace_revision("/reservar/c1")
    assert "Acceso de revisión con usuario y contraseña" in h and "volver=%2Freservar%2Fc1#revision" in h
    assert "¿Eres revisor" not in h and "style=" not in h
