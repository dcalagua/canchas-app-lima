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
