"""Barra del modo anfitrión (rediseño v3, dic-2026): blanca con filo azul,
accesos planos Hoy · Calendario · Ingresos · Reportes · Publicar cancha y "Módulos" con
todos los módulos de `anfitrion.GRUPOS_MENU` (antes: cinco desplegables,
`docs/plan/REDISENO_ANFITRION.md` fase F0)."""
import re

import pytest
from fastapi.testclient import TestClient

import config
from db.store import stores
from main import app
from web import nav_anfitrion as nav
from web import ui
from web.anfitrion import GRUPOS_MENU

SES = {"email": "dueno@x.com", "nombre": "Don Dueño"}
ITEMS = [it for _g, its in GRUPOS_MENU for it in its]


def _con_ruta(ruta, fn):
    tok = ui.RUTA_REQUEST.set(ruta)
    try:
        return fn()
    finally:
        ui.RUTA_REQUEST.reset(tok)


def test_cada_modulo_tiene_icono_y_el_menu_es_el_del_disenador(monkeypatch):
    from web import iconos
    assert set(nav.ICONOS) == {it[0] for it in ITEMS}
    assert all(iconos.existe(ico) for ico in nav.ICONOS.values())
    # Todos los módulos salen en "Módulos", cada uno con su ícono y bajo el título de su grupo.
    from web import encargados, permisos
    monkeypatch.setattr(encargados, "disponible", lambda: True)
    monkeypatch.setattr(permisos, "es_solo_encargado", lambda email: False)
    monkeypatch.setitem(stores.config, "acad_modelo", "suscripcion")
    html = nav.menu_html(SES, "/anfitrion")
    assert re.findall(r"<h2 class='anf-mod-t' id='anfG\d'>([^<]+)</h2>", html) == [g for g, _ in GRUPOS_MENU]
    for it in ITEMS:
        assert re.search(rf"<a class='anf-dd-it[^>]*href='{re.escape(it[5])}'[^>]*><span class='ic'><svg", html), it[0]
    assert [g for g, _ in GRUPOS_MENU] == ["Mi club", "Negocio", "Academia", "Comercio", "Roles"]
    assert [len(i) for _, i in GRUPOS_MENU] == [7, 7, 3, 2, 2]
    # Textos del desplegable sin jerga de un solo país (Culqi/Yape/Plin solo en Perú).
    assert not any(re.search(r"Culqi|Yape|Plin", d) for d in nav.DESC.values())


def test_marca_el_modulo_de_la_pagina_y_su_grupo(monkeypatch):
    monkeypatch.setitem(stores.config, "acad_modelo", "suscripcion")
    html = _con_ruta("/anfitrion/academia/plan", lambda: nav.menu_html(SES, "/anfitrion/academia/plan"))
    sel = re.findall(r"<section class='anf-mod-g sel'[^>]*><h2 class='anf-mod-t'[^>]*>([^<]+)", html)
    assert sel == ["Academia"]
    assert "aria-current='page'" in html and html.count("aria-current='page'") == 1
    assert re.search(r"class='anf-dd-it sel'[^>]*href='/anfitrion/academia/plan'", html)
    for ruta, clave in (("/anfitrion/calendario", "mis-canchas"), ("/anfitrion/ocupacion", "reportes"),
                        ("/anfitrion/cobros-club/devoluciones", "cobros-club"), ("/anfitrion/cobros/agregar", "cobros"),
                        ("/anfitrion", "")):
        assert nav.clave_actual(ruta, ITEMS) == clave, ruta


def test_recepcion_solo_ve_lo_que_su_rol_puede_abrir(monkeypatch):
    from web import encargados, permisos
    monkeypatch.setattr(encargados, "disponible", lambda: True)
    monkeypatch.setattr(permisos, "es_solo_encargado", lambda email: True)
    html = nav.menu_html(SES, "/anfitrion")
    for k in permisos.MENU_SOLO_DUENO | {"encargados"}:
        href = next(it[5] for it in ITEMS if it[0] == k)
        assert f"href='{href}'" not in html, k
    assert "href='/anfitrion/mis-canchas'" in html and "href='/anfitrion/pagos-por-confirmar'" in html
    # Plan Academia solo con el modelo de suscripción.
    monkeypatch.setitem(stores.config, "acad_modelo", "comision")
    assert "/anfitrion/academia/plan" not in nav.menu_html(SES, "/anfitrion")
    # Recepción tampoco ve los accesos de plata ni el de publicar.
    barra = _con_ruta("/anfitrion", lambda: nav.barra(SES))
    assert re.findall(r"data-tab='(\w+)'", barra) == ["hoy", "calendario"]
    menu = barra.split("<nav class='anf-nav'", 1)[1].split("</nav>", 1)[0]
    assert "href='/anfitrion/ingresos'" not in menu and "href='/anfitrion/reportes'" not in menu and "href='/anfitrion/nueva'" not in menu


def test_barra_blanca_con_accesos_planos_modulos_pastilla_y_avatar(monkeypatch):
    from web import cobro_directo_web, permisos
    monkeypatch.setattr(permisos, "es_solo_encargado", lambda email: False)
    monkeypatch.setattr(cobro_directo_web, "pendientes_operables", lambda email: 0)
    html = _con_ruta("/anfitrion/tienda", lambda: ui.cabecera(ses=SES, modo="anfitrion", volver="/anfitrion"))
    assert "class='nav anf-cab'" in html and "cl-barra" not in html
    # Cinco accesos planos + "Módulos" (un solo desplegable, sin botón aparte para el celular).
    assert re.findall(r"<a class='anf-tab[^']*' data-tab='(\w+)' href='([^']+)'", html) == [
        ("hoy", "/anfitrion"), ("calendario", "/anfitrion/calendario"), ("ingresos", "/anfitrion/ingresos"), ("reportes", "/anfitrion/reportes"),
        ("publicar", "/anfitrion/nueva")]
    assert html.count("<details") == 1 and "<details class='anf-dd sel' id='anfMod'>" in html and "<span>Módulos</span>" in html
    assert "anfNavBtn" not in html and "anf-cnt" not in html   # sin pagos por confirmar no hay contador
    assert "anf-dd-it sel" in html and "href='/anfitrion/tienda'" in html
    # Pastilla suave para volver al modo jugador; en el menú de la cuenta sigue "Cambiar a modo jugador".
    assert "class='anf-modo' href='/'" in html and "Cambiar a jugador" in html and "Cambiar a modo jugador" in html
    assert "id='btnMenu'" in html and "href='/anfitrion/perfil'" in html
    assert "onclick" not in html.split("<nav class='anf-nav'", 1)[1].split("</nav>", 1)[0]
    # El acceso de la página abierta va marcado; con pagos por confirmar, "Hoy" lleva el contador.
    monkeypatch.setattr(cobro_directo_web, "pendientes_operables", lambda email: 3)
    hoy = _con_ruta("/anfitrion", lambda: nav.barra(SES))
    assert "<a class='anf-tab sel' data-tab='hoy' href='/anfitrion' aria-current='page'>" in hoy
    assert "<span class='anf-cnt' aria-label='3 pagos por confirmar'>3</span>" in hoy
    cal = _con_ruta("/anfitrion/mis-canchas", lambda: nav.barra(SES))
    assert "<a class='anf-tab sel' data-tab='calendario'" in cal and "<details class='anf-dd' id='anfMod'>" in cal


def test_css_de_la_barra_blanca_con_filo_azul_y_pestanas_deslizables_en_el_celular():
    css = nav.CSS
    assert "background:#fff;border-top:3px solid #3056ED;border-bottom:1px solid #E5E9F5" in css
    assert "position:sticky" in css and "@media(max-width:860px)" in css and "overflow-x:auto" in css
    assert "#FF385C" not in css.upper() and "linear-gradient" not in css


@pytest.fixture
def cli(monkeypatch):
    from web import sesion
    monkeypatch.setattr(config, "GOOGLE_WEB_CLIENT_ID", "cid-web")
    monkeypatch.setattr(sesion, "_tokeninfo", lambda t: {"email": "dueno@x.com", "email_verified": "true", "aud": "cid-web",
                                                         "name": "Don Dueño", "exp": "9999999999"})
    c = TestClient(app, base_url="https://testserver")
    c.post("/web/sesion", json={"credential": "x"})
    return c


def test_toda_pagina_del_anfitrion_lleva_la_barra_y_el_jugador_no(cli):
    for ruta in ("/anfitrion", "/anfitrion/mis-canchas", "/anfitrion/tienda", "/anfitrion/academia", "/anfitrion/campeonatos",
                 "/anfitrion/boleador", "/anfitrion/verificador", "/anfitrion/bodega", "/anfitrion/reportes", "/anfitrion/cobros-club"):
        h = cli.get(ruta, follow_redirects=False)
        assert h.status_code == 200, ruta
        assert "class='nav anf-cab'" in h.text and "class='pcg-anf'" in h.text, ruta
        assert "class='cl-banda" not in h.text, ruta   # nada de la cabecera del jugador
    perfil = cli.get("/perfil").text
    assert "anf-cab" not in perfil and "pcg-anf" not in perfil
