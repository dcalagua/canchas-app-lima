"""Mejoras web v4 · ola 4 (modo anfitrión): dinero con extras, ocupación según
las reglas del club, fechas en el país de la cancha, permisos de Recepción en
los cobros del club, base de clientes paginada en el servidor y calendario con
los días fijos."""
import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import config
from main import app
from reservas import reglas
from web import anfitrion, anfitrion_bodega, anfitrion_negocio as ng, bodega_datos, datos, horarios, nav_anfitrion, permisos, sesion
from web import anfitrion_inicio

YO = "dueno@x.com"
LIMA = {"id": "c1", "nombre": "Cancha 1", "club": "Club Raqueta", "deporte": "tenis", "deportes": ["tenis"], "precio_hora": 60.0,
        "hora_apertura": "08:00", "hora_cierre": "22:00", "duracion_slot_min": 60, "lat": -12.1, "lng": -77.03, "moneda": "S/",
        "dueno": YO, "verificada": True}
LA_PAZ = {**LIMA, "id": "b1", "nombre": "Cancha LP", "club": "Club Paceño", "lat": -16.5, "lng": -68.13, "moneda": "Bs"}


def _hoy():
    return horarios.ahora_local("PE").date()


def _res(i, fecha, hora="19:00", **kw):
    r = {"id": f"r{i}", "cancha_id": "c1", "jugador": f"Jugador {i}", "usuario": f"j{i}@x.com", "telefono": "912345678", "nivel": "",
         "fecha": fecha, "hora_inicio": hora, "hora_fin": f"{(int(hora[:2]) + 1) % 24:02d}:00", "estado": "confirmada", "precio": 60, "sena": 0,
         "pagado": True, "medio_pago": "yape", "extras": [], "traida_por_app": True, "moneda": "S/"}
    r.update(kw)
    return r


@pytest.fixture
def cli(monkeypatch):
    est = {"canchas": [dict(LIMA)], "filas": []}
    traer = lambda ids, a, b: [dict(r) for r in est["filas"] if r["cancha_id"] in ids and a <= r["fecha"] <= b]  # noqa: E731
    monkeypatch.setattr(datos, "canchas_de_dueno", lambda e: list(est["canchas"]))
    monkeypatch.setattr(permisos, "canchas_para", lambda e, accion: list(est["canchas"]))
    monkeypatch.setattr(permisos, "es_solo_encargado", lambda e: False)
    monkeypatch.setattr(ng, "reservas_dueno", traer)
    monkeypatch.setattr(datos, "reservas_de_canchas", traer)
    monkeypatch.setattr(datos, "bloqueos_de", lambda ids, fechas: set())
    monkeypatch.setattr(config, "GOOGLE_WEB_CLIENT_ID", "cid-web")
    monkeypatch.setattr(sesion, "_tokeninfo", lambda t: {"email": YO, "email_verified": "true", "aud": "cid-web", "name": "Don Dueño", "exp": "9999999999"})
    c = TestClient(app, base_url="https://testserver")
    c.post("/web/sesion", json={"credential": "x"})
    c.est = est
    return c


def test_los_extras_cuentan_una_vez_en_reservas_resumen_y_ocupacion(cli):
    """La web y el app guardan los extras SOLO en el primer turno del bloque."""
    hoy = _hoy().isoformat()
    cli.est["filas"] = [_res(1, hoy, "19:00", extras=[{"clave": "piscina", "precio": 25, "cantidad": 2}]), _res(2, hoy, "20:00")]
    h = cli.get("/anfitrion/reservas").text
    assert "S/ 85.00</b>" in h and "S/ 60.00</b>" in h
    assert "S/ 145" in h             # cobrado = 60 + 25 + 60
    assert "wa.me/51912345678" in h   # celular local con el prefijo de su país
    cal = cli.get("/anfitrion/calendario").text
    assert '"precio": 85.0' in cal
    ocu = cli.get("/anfitrion/ocupacion?p=d30").text
    assert "S/ 145" in ocu


def test_turnos_ofrecidos_respetan_reglas_y_dias_cerrados():
    hoy = _hoy()
    desde = hoy - timedelta(days=6)
    por_dia = len(ng._slots(LIMA))
    assert ng._turnos_ofrecidos([LIMA], desde, 7) == por_dia * 7
    semana = {d: {"apertura": "08:00", "cierre": "22:00"} for d in reglas.DIAS_SEMANA}
    semana[reglas.DIAS_SEMANA[6]] = None                                            # domingos cerrado
    semana[reglas.DIAS_SEMANA[0]] = {"apertura": "18:00", "cierre": "22:00"}        # lunes solo de noche
    con = {**LIMA, "reglas_reserva": {"horario_semana": semana}}
    esperado = por_dia * 5 + len(horarios.slots("18:00", "22:00", 60))
    assert ng._turnos_ofrecidos([con], desde, 7) == esperado


def test_cancelaciones_en_la_hora_del_pais_de_la_cancha(cli, monkeypatch):
    cli.est["canchas"] = [dict(LIMA), dict(LA_PAZ)]
    base = {"cancha_nombre": "X", "local": "Y", "jugador": "Ana", "usuario": "", "fecha": "2026-03-10", "hora_inicio": "10:00", "hora_fin": "11:00",
            "precio": 60, "moneda": "S/", "pagado": False, "sena": 0, "medio_pago": "", "cancelado_por": "", "cancelada_en": "2026-03-09T15:30:00+00:00"}
    monkeypatch.setattr(ng, "cancelaciones_de", lambda e: [{**base, "cancha_id": "c1"}, {**base, "cancha_id": "b1", "moneda": "Bs"}])
    h = cli.get("/anfitrion/cancelaciones").text
    assert "10:30" in h and "11:30" in h     # Lima UTC-5 · La Paz UTC-4


def test_fecha_de_pago_de_cuota_en_hora_local_sin_zona():
    ahora = ng._ahora_sin_zona("BO")
    assert ahora.tzinfo is None
    assert abs((horarios.ahora_local("BO").replace(tzinfo=None) - ahora).total_seconds()) < 5


def test_un_solo_bloqueo_en_lote_y_billetera_por_catalogo():
    assert ng._bloquear_lote is anfitrion._bloquear_lote
    js = anfitrion._JS_CUENTA_COBRO
    assert "'Yape'" not in js and "nomTipo()" in js


def test_hoy_cuenta_todas_las_reservas_aunque_pinte_nueve(cli):
    hoy = _hoy().isoformat()
    cli.est["filas"] = [_res(i, hoy, f"{8 + i:02d}:00", pagado=i < 4, medio_pago="tarjeta" if i < 4 else "efectivo") for i in range(12)]
    h = cli.get("/anfitrion").text
    assert h.count("<article class='anf-res-card'") == anfitrion_inicio.MAX_RESERVAS
    assert re.findall(r"data-ai-n='([^']*)'>(\d+)<", h) == [("", "12"), ("1", "4"), ("0", "8")]
    assert "Ver 3 más en la agenda" in h
    assert "S/ 480 por cobrar" in h          # Caja del día, con su estado real
    for ruta in ("/anfitrion/caja", "/anfitrion/llenar", "/anfitrion/bodega", "/mensajes"):
        assert f"href='{ruta}'" in h.split("Accesos rápidos")[1]


def test_ingresos_del_tablero_por_moneda(cli):
    cli.est["canchas"] = [dict(LIMA), dict(LA_PAZ)]
    hoy = _hoy().isoformat()
    cli.est["filas"] = [_res(1, hoy), _res(2, hoy, cancha_id="b1", precio=200, moneda="Bs")]
    h = cli.get("/anfitrion").text
    assert "Moneda de los ingresos" in h and re.search(r"últimos 7 días\)</small></h2><b>S/ 60</b>", h)
    b = cli.get("/anfitrion?m=BOB&cancha=b1").text
    assert re.search(r"últimos 7 días\)</small></h2><b>Bs 200</b>", b) and "name='m' value='BOB'" in b
    cli.est["canchas"] = [dict(LIMA)]
    assert "Moneda de los ingresos" not in cli.get("/anfitrion").text


def test_recepcion_no_ve_accesos_de_plata(cli, monkeypatch):
    monkeypatch.setattr(permisos, "es_solo_encargado", lambda e: True)
    acc = cli.get("/anfitrion").text.split("Accesos rápidos")[1]
    assert "href='/anfitrion/pagos-por-confirmar'" in acc and "href='/mensajes'" in acc
    for ruta in ("caja", "llenar", "bodega", "clientes", "disponibilidad"):
        assert f"href='/anfitrion/{ruta}'" not in acc.split("</section>")[0], ruta


def test_pestanas_de_primer_nivel_sin_volver_y_con_su_titulo(cli):
    cal = cli.get("/anfitrion/calendario").text
    assert "<h1>Calendario</h1>" in cal
    assert "aria-label='Volver'" in cli.get("/anfitrion/mis-canchas").text
    ing = cli.get("/anfitrion/ingresos").text
    assert "<h1>Ingresos</h1>" in ing and ing.count("Recargar saldo</a>") <= 1 and "O desde la app" not in ing
    items = [it for _g, its in anfitrion.GRUPOS_MENU for it in its]
    assert nav_anfitrion.clave_actual("/anfitrion/ingresos", items) == ""
    textos = " ".join(it[2] for it in items)
    assert not any(x in textos for x in ("Culqi", "Yape", "Plin"))


def test_recepcion_no_configura_cobros_del_club(cli, monkeypatch):
    from pagos import cobro_directo as cd
    from web import cobro_directo_web as cdw
    monkeypatch.setattr(datos, "canchas_de_dueno", lambda e: [])
    monkeypatch.setattr(permisos, "es_solo_encargado", lambda e: True)
    prohibido = lambda *a, **k: pytest.fail("no debió ejecutarse")  # noqa: E731
    monkeypatch.setattr(cdw, "conectar_culqi", prohibido)
    monkeypatch.setattr(cdw, "guardar_medios_club", prohibido)
    monkeypatch.setattr(cd, "borrar_culqi", prohibido)
    for ruta, cuerpo in (("culqi", {"public_key": "pk_test_x", "secret_key": "sk_test_x"}), ("culqi/desconectar", {}), ("medios", {"medios": []})):
        r = cli.post(f"/anfitrion/cobros-club/{ruta}", json=cuerpo)
        assert r.status_code == 403 and "Solo el dueño" in r.text, ruta


def test_clientes_paginados_y_busqueda_sobre_todos(cli):
    hoy = _hoy()
    n = ng.CLIENTES_POR_PAGINA + 15
    cli.est["filas"] = [_res(i, (hoy - timedelta(days=i % 20)).isoformat(), precio=1000 - i, jugador=f"Persona {i:03d}") for i in range(n)]
    h = cli.get("/anfitrion/clientes").text
    cuerpo = h.split("id='listaCli'")[1].split("</tbody>")[0]
    assert cuerpo.count("<tr>") == ng.CLIENTES_POR_PAGINA and f"Todos · {n}" in h and f"1–{ng.CLIENTES_POR_PAGINA} de {n}" in h
    ultimo = f"Persona {n - 1:03d}"
    assert ultimo not in cuerpo
    assert ultimo in cli.get("/anfitrion/clientes?pag=2").text
    b = cli.get(f"/anfitrion/clientes?q={ultimo}").text      # está en la página 2: la búsqueda igual lo encuentra
    assert ultimo in b.split("id='listaCli'")[1].split("</tbody>")[0] and f"Todos · {n}" in b
    assert "Ningún cliente coincide" in cli.get("/anfitrion/clientes?q=zzz").text
    f = cli.post("/anfitrion/clientes/ficha", json={"clave": f"j{n - 1}@x.com"}).json()["ficha"]
    assert f["nombre"] == ultimo and f["wa"] == "https://wa.me/51912345678" and len(f["historial"]) == 1
    assert cli.post("/anfitrion/clientes/ficha", json={"clave": "ajeno@x.com"}).status_code == 404
    cli.post("/web/salir")
    assert cli.post("/anfitrion/clientes/ficha", json={"clave": "j1@x.com"}).status_code == 401


def test_bonos_vacio_invita_a_crear(cli, monkeypatch):
    monkeypatch.setattr(ng, "ofertas_de_dueno", lambda e: [])
    monkeypatch.setattr(ng, "vendidos_de_dueno", lambda e: [])
    h = cli.get("/anfitrion/bonos").text
    assert "Aún no vendes bonos" in h and h.count("id='nuevoBono'") == 1


def test_bodega_filtra_pedidos_por_estado():
    ahora = bodega_datos.ahora()
    ped = lambda i, est: {"id": i, "estado": est, "creado": ahora, "items": [], "zona": f"Zona {i}", "cliente": "a@x.com", "cliente_nombre": "Ana",  # noqa: E731
                          "total": 5.0, "moneda": "S/", "pagado": False}
    cfg = {"zonas": ["Cancha 1"], "acepta_pedidos": True}
    peds = [ped("p1", "pendiente"), ped("p2", "entregado")]
    todos = anfitrion_bodega._vista_pedidos(peds, cfg)
    assert "Todos · 2" in todos and "Zona p1" in todos and "Zona p2" in todos
    solo = anfitrion_bodega._vista_pedidos(peds, cfg, "entregados")
    assert "Zona p2" in solo and "Zona p1" not in solo
    assert "Ningún pedido en este estado" in anfitrion_bodega._vista_pedidos(peds, cfg, "confirmados")
    assert "--esmeralda" not in anfitrion_bodega.CSS and "--noche" not in anfitrion_bodega.CSS and "--rojo" not in anfitrion_bodega.CSS


def test_ningun_ancestro_del_calendario_atrapa_los_dias_fijos():
    from web import estilos_v3_anfitrion as est
    assert "overflow:clip" in est.CSS and ".mc-cal-cab{top:var(--cab-h,73px);z-index:5}" in est.CSS
    assert "--cab-h" in nav_anfitrion.JS


# ── v4.1 · jerarquía y color semántico ───────────────────────────────────────

def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _contraste(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def _main(h):
    return h.split("<main", 1)[1].split("</main>", 1)[0]


def test_hoy_cifras_con_icono_de_color_semantico(cli, monkeypatch):
    from web import cobro_directo_web, iconos
    hoy = _hoy().isoformat()
    cli.est["filas"] = [_res(i, hoy, f"{8 + i:02d}:00") for i in range(7)]
    h = _main(cli.get("/anfitrion").text)
    cifras = h.split("<div class='ai-cifras'>")[1].split("<div class='ai-grid'>")[0]
    tarjetas = re.findall(r"<div class='ai-cifra'><span>([^<]+)</span>.*?<i class='ai-cifra-ic ai-c-(\w+)' aria-hidden='true'>(<svg.*?</svg>)</i></div>", cifras, re.S)
    assert [(t, c) for t, c, _s in tarjetas] == [("Reservas hoy", "azul"), ("Por confirmar", "ambar"), ("Cobrado hoy", "verde"), ("Ocupación hoy", "indigo")]
    for (_t, _c, svg), ico in zip(tarjetas, ("calendario", "recibo", "billete", "barras")):
        assert svg == iconos.svg(ico, 20, grueso=2.1)
    pct = int(re.search(r"<b>(\d+) %</b>", cifras).group(1))
    assert pct > 2 and f"<div class='ai-ocu' aria-hidden='true'><i style='width:{pct}%'></i></div>" in cifras
    # colores sólidos con el trazo blanco: 3:1 o más (elemento gráfico, WCAG 1.4.11)
    for clase, color in (("azul", "#3056ED"), ("ambar", "#D97706"), ("verde", "#16804A"), ("indigo", "#4F46E5")):
        assert f".ai-c-{clase}{{background:{color};color:#fff}}" in anfitrion_inicio.CSS
        assert _contraste(color, "#FFFFFF") >= 3
    # el número de "Por confirmar" solo se resalta si hay algo por confirmar
    assert "class='atento'" not in cifras
    monkeypatch.setattr(cobro_directo_web, "pendientes_operables", lambda e: 2)
    assert "<b class='atento' aria-label='2 por revisar'>2</b>" in cli.get("/anfitrion").text
    assert ".ai-cifra>b.atento{color:#B45309}" in anfitrion_inicio.CSS and _contraste("#B45309", "#FFFFFF") >= 4.5


def test_hoy_calendario_y_pendientes_antes_que_las_reservas(cli):
    cli.est["filas"] = [_res(1, _hoy().isoformat())]
    h = _main(cli.get("/anfitrion").text)
    orden = [h.index(x) for x in ("class='ai-saludo'", "class='ai-cifras'", "class='ai-grid'", "id='aiCalT'", "id='aiResT'", "class='ai-der'",
                                  "id='aiPendT'", "id='aiIngT'", "id='aiAccT'")]
    assert orden == sorted(orden)
    entre = h.split("class='ai-cifras'")[1].split("class='ai-grid'")[0]
    assert "<section" not in entre                       # nada se intercala entre las cifras y el calendario
    izq = h.split("class='ai-izq'")[1].split("class='ai-der'")[0]
    assert "id='aiRes'" in izq and "data-ai-f=''" in izq
    # una sola reserva: tarjeta de 420 px como mucho, nunca estirada a todo el ancho
    assert "class='anf-res-grid una'" in izq and "pocas" not in h
    assert ".anf-res-grid.una{grid-template-columns:minmax(0,420px)}" in anfitrion_inicio.CSS
    assert "repeat(auto-fill,minmax(min(270px,100%),1fr))" in anfitrion_inicio.CSS
    pend = h.split("id='aiPendT'")[1].split("</section>")[0]
    assert re.findall(r"class='ai-ico ai-c-(\w+)'", pend) == ["ambar", "azul", "indigo"]


def test_sin_canchas_bienvenida_en_dos_columnas(cli, monkeypatch):
    from web import jugador_billetera
    cli.est["canchas"] = []
    h = _main(cli.get("/anfitrion").text)
    assert "class='ai-bienv-grid'" in h and "Publica tu primera cancha o academia" in h and "Todo lo que desbloqueas al publicar" in h
    assert h.split("class='ai-pasos'")[1].split("</ol>")[0].count("<li>") == 3
    assert re.findall(r"class='ai-cap'><span class='ai-ico ai-c-(\w+)'", h) == ["azul", "verde", "indigo", "ambar"]
    assert "href='/anfitrion/nueva'>+ Registrar mi cancha" in h and "href='/anfitrion/academia'>Tengo una academia" in h
    assert "correo de Google" in h and "Accesos rápidos" in h and "ai-cifra" not in h
    assert "Yape" in h                                   # Perú
    monkeypatch.setattr(jugador_billetera, "pais_billetera", lambda e, c=None: ("EC", "elegido"))
    assert "Yape" not in _main(cli.get("/anfitrion").text)


def test_colores_sombras_y_graficos_restaurados():
    from web import estilos_v3_anfitrion as est
    css = est.CSS
    for clase, color in (("azul", "#3056ED"), ("verde", "#16804A"), ("naranja", "#D97706"), ("morado", "#4F46E5"), ("rojo", "#C13515")):
        assert f".va-ic.c-{clase},.va-ic.vn-c-{clase}{{background:{color};color:#fff!important}}" in css
        assert _contraste(color, "#FFFFFF") >= 3
    assert ".va-ic.suave,.va-ic.vn-c-tinta,.va-ic.vn-c-claro{background:#E3E8FF;color:#2442C4!important}" in css
    assert "box-shadow:0 1px 2px rgba(27,33,64,.04),0 4px 14px rgba(27,33,64,.04)" in css
    assert ".vn-ing-v{color:#3056ED" in css and ".vn-bar i{background:#A5BBFF" in css and ".aco-bar i{background:#A5BBFF" in css
    assert ".vn-bar.hoy i,.vn-bar.pico i{background:#3056ED}" in css
    assert ".va .btn.mc-agr{background:#F3F5FF;color:#2442C4;border:1px solid #93AEFF}" in css


def test_reportes_monto_en_cada_barra_con_valor_y_cifras_semanticas(cli):
    hoy = _hoy()
    cli.est["filas"] = [_res(i, (hoy - timedelta(days=i)).isoformat(), precio=50 + i) for i in range(3)]
    h = cli.get("/anfitrion/reportes?d=7").text
    graf = h.split("class='vn-barras'")[1].split("<details")[0]
    assert graf.count("<small>") == 3 and graf.count("class='vn-bar") - graf.count("class='vn-bar-c'") == 7
    assert "vn-graf muchas" in cli.get("/anfitrion/reportes?d=30").text and "vn-graf muchas" not in h
    caja = _main(cli.get("/anfitrion/caja").text)
    assert re.findall(r"<div class='va-kpi-c'><span class='va-ic vn-c-(\w+)'>", caja) == ["verde", "naranja", "azul", "morado"]


def test_barra_con_reportes_y_modulos_con_color_por_grupo(cli):
    h = cli.get("/anfitrion/ocupacion").text
    assert "<a class='anf-tab sel' data-tab='reportes' href='/anfitrion/reportes' aria-current='page'>" in h
    grupos = dict(re.findall(r"data-color='(\w+)' data-grupo='\d' aria-labelledby='anfG\d'><h2 [^>]*>([^<]+)", h))
    assert {v: k for k, v in grupos.items()} == nav_anfitrion.COLOR_GRUPO
    assert set(nav_anfitrion.COLOR_GRUPO) == {g for g, _its in anfitrion.GRUPOS_MENU}


# ── v4.2 · pulido tras comparar capturas ────────────────────────────────────

def test_tienda_los_tres_botones_caben_y_el_filtro_activo_es_solido():
    from web import ui
    css = ui.CSS + __import__("web.estilos_v_comercio", fromlist=["CSS"]).CSS
    assert "minmax(min(265px,100%),1fr)" in css
    assert ".va .vc-prod-acc .btn{flex:1 1 auto;min-width:0;" in css
    assert ".va .vc-prod-acc .vc-ico-btn{flex:0 0 38px;width:38px;padding:0}" in css
    assert ".va .va-seg button.sel{background:#3056ED;color:#fff" in css


def test_tarjeta_de_reserva_hora_y_precio_en_la_cabecera(cli):
    cli.est["filas"] = [_res(1, _hoy().isoformat(), "21:00", usuario="correo.bastante.largo@dominio.com")]
    h = cli.get("/anfitrion/reservas").text
    cab = re.search(r"<div class='anf-res-cab'>(.*?)</div>", h).group(1)
    assert "21:00–22:00" in cab and "S/ 60.00" in cab
    quien = h.split("<div class='quien'>")[1].split("<div class='acc'>")[0]
    assert "correo.bastante.largo@dominio.com" in quien and "S/" not in quien


def test_ocupacion_cuatro_cifras_con_su_color_solido(cli):
    cli.est["filas"] = [_res(1, _hoy().isoformat())]
    h = cli.get("/anfitrion/ocupacion").text
    kpis = h.split("Ocupación promedio")[0].rsplit("va-kpis", 1)[1] + h.split("Ocupación promedio")[1].split("Mapa de calor")[0]
    assert re.findall(r"va-ic[^'\"]*?c-(\w+)", kpis) == ["morado", "azul", "verde", "rojo"]


def test_modulos_a_la_vista_en_el_celular_y_flecha_de_los_selects():
    from web import ui
    movil = nav_anfitrion.CSS.split("@media(max-width:900px){", 1)[1].split("\n}", 1)[0]
    assert "[data-tab=calendario]{order:2}" in movil and ".anf-nav>.anf-dd{order:3;position:sticky" in movil
    sel = ui.CSS.split("body.pcg-anf select:not([multiple])", 1)[1].split("}", 1)[0]
    assert "padding-right:34px" in sel and "right 12px center" in sel and "appearance:none" in sel
