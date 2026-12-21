"""Capa visual v2 (21-dic-2026): ilustración por deporte, portada con imagen,
páginas de cuenta con pie compacto y torre con la marca configurada."""
from pathlib import Path

from fastapi.testclient import TestClient

import main
from config import MARCA
from web import comun, estilos_v2, ui

STATIC = Path(__file__).resolve().parents[1] / "static" / "brand"


def test_cada_deporte_ilustrado_tiene_su_svg_y_el_resto_conserva_el_emoji():
    for d in estilos_v2.DEPORTES_ILUSTRADOS:
        assert (STATIC / f"cancha_{d}.svg").is_file() and f"cancha_{d}.svg" in ui.CSS
        assert comun.dep_attr(d) == f" data-dep='{d}'"
    assert comun.dep_attr("ajedrez") == "" and comun.dep_attr(None) == ""
    assert comun.dep_attr("x' onclick='1") == ""   # nunca copia texto ajeno al atributo


def test_la_portada_lleva_titulo_visible_y_buscador_sin_banner():
    # Rediseño v3: sin banner oscuro; el buscador flota sobre blanco, luego las
    # categorías y el título visible (un solo <h1>) junto al catálogo.
    html = TestClient(main.app).get("/").text
    assert "class='hero-tx'" not in html and html.count("<h1") == 1
    assert html.index("id='btnBuscar'") < html.index("cl-fila-tabs") < html.index("class='expl-cab'")


def test_pie_compacto_solo_en_paginas_de_cuenta_y_conserva_lo_legal():
    tok = ui.RUTA_REQUEST.set("/mi-billetera")
    try:
        con = ui.shell("x", "<p>x</p>", sesion={"email": "a@b.pe"}).body.decode()
        sin = ui.shell("x", "<p>x</p>").body.decode()
        chat = ui.shell("x", "<p>x</p>", sesion={"email": "a@b.pe"}, pantalla="chat").body.decode()
    finally:
        ui.RUTA_REQUEST.reset(tok)
    assert "pcg-cta" in con and "/libro-de-reclamaciones" in con.split("class='pie-bajo'")[1]
    assert "pcg-cta" not in sin and "pcg-cta" not in chat


def test_la_torre_usa_la_marca_y_los_iconos_de_linea():
    html = TestClient(main.app).get("/admin").text
    assert "Pichang<" not in html and MARCA in html and "/marca/logo.png" in html
    assert html.count("<span class=\"ico\"><svg") == 10 and "#128C7E" not in html
