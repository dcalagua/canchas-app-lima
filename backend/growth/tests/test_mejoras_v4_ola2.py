"""Mejoras web v4 · ola 2: ficha, /lugar, academia, /tenis, /entrar, /ayuda y legales."""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

import config  # noqa: E402
from tests.test_web_reservas import client, db  # noqa: E402,F401
from web import datos, estilos_v3, mapa_ficha, portal_tenis, ui  # noqa: E402

EMOJI = re.compile("[\U0001F300-\U0001FAFF⭐♥]")


def test_avatar_sin_referer_y_con_inicial_de_respaldo():
    h = ui._avatar({"nombre": "Ana", "email": "a@x.com", "foto": "https://lh3.googleusercontent.com/a"})
    assert "referrerpolicy='no-referrer'" in h and "data-ini='A'" in h
    assert ui._avatar({"email": "b@x.com"}) == "<span class='ini'>B</span>"
    assert "img.dataset.ini !== undefined" in ui.JS_NAV and "pcgAvatar" in ui.JS_NAV and "#B9D9CC" not in ui.JS_NAV


def test_campana_visible_en_el_celular_y_libro_con_separacion():
    css = estilos_v3.CSS
    assert ".cab-ic:not([href='/notificaciones']){display:none}" in css
    assert ".pie-bajo a.libro-b{display:inline-flex" in css


def test_ficha_barra_activa_mapa_bajo_demanda_y_medio_en_espera(db):
    h = client.get("/reservar/c_lima").text
    assert re.search(r"id='btnPagarBarra'>Ver horarios libres<", h)
    assert "id='medioBox' class='en-espera'" in h and "Elige tu horario" in h
    assert "id='btnPagar' disabled" in h                       # el botón que paga sigue pidiendo un turno
    # Leaflet solo se pide al abrir el mapa, con SRI.
    assert "<script defer src='https://unpkg.com" not in h and "s.integrity" in h and "data-lat='" in h
    assert "var(--tinta)" not in h and "#EEF8F1" not in h


def test_ficha_sin_reserva_en_linea_tambien_abre_el_mapa(db):
    h = client.get("/reservar/c_pend").text
    assert "id='btnLlegar'" in h and mapa_ficha.JS in h


def test_lugar_descubierto_con_mapa_y_columna_de_reclamo(db):
    h = client.get("/lugar/gp_x?nombre=Loza%20Norte&direccion=Jr.%20Lima%2012&lat=-12.05&lng=-77.04&deporte=futbol").text
    assert "class='mapa-ficha open'" in h and "<aside class='resumen'>" in h and h.count("<h1") == 1
    # El nombre viaja escapado en el mapa.
    x = client.get("/lugar/gp_x?nombre=%3Cimg%20src%3Dx%3E&lat=-12.05&lng=-77.04").text
    assert "<img src=x>" not in x


def test_mapa_sin_coordenadas_no_se_pinta():
    assert mapa_ficha.caja(None, None, "x", "", "") == "" and mapa_ficha.caja(0, 0, "x", "", "") == ""


ACADEMIA = {"id": "ac_v4", "nombre": "Baseline", "dueno": "dueno@x.com", "deporte": "tenis", "zona": "Surco", "sedeClub": "Club X",
            "lat": -12.1, "lng": -77.0, "moneda": "S/", "whatsapp": "999888777", "logoUrl": "https://x.test/logo.png", "planes": []}


def test_academia_sin_matricula_web_en_dos_columnas(db, monkeypatch):
    monkeypatch.setattr(datos, "academia", lambda i: dict(ACADEMIA) if i == "ac_v4" else None)
    h = client.get("/academia/ac_v4").text
    assert "class='dos fx-dos'" in h and "<aside class='resumen'>" in h and "fx-solo" not in h
    assert "rel='canonical'" in h and "/academia/ac_v4'>" in h
    assert "id='btnLlegar'" in h and mapa_ficha.JS in h
    assert "galeria una con-logo" in h
    assert "https://wa.me/51999888777?text=" in h


def test_tenis_claro_sin_emojis_y_precio_por_turno(monkeypatch):
    base = {"id": "a", "nombre": "C1", "club": "Club T", "deporte": "tenis", "deportes": ["tenis"], "lat": -12.1, "lng": -77.0,
            "verificada": True, "registrada": True, "dueno": "d@x.com", "fotos": [], "foto_url": "", "barrio": "Surco", "direccion": ""}
    por_turno = dict(base, precio_hora=0, precio_turno=60, duracion_slot_min=90)      # 40 por hora
    por_hora = dict(base, id="b", nombre="C2", precio_hora=50, precio_turno=0, duracion_slot_min=60)
    t = portal_tenis._tarjeta_local([por_hora, por_turno], ["tenis"])
    assert "60.00" in t and "por turno de 1 h 30" in t
    monkeypatch.setattr(datos, "canchas_publicas", lambda: [por_hora, por_turno])
    monkeypatch.setattr(datos, "campeonatos_publicos", lambda deps, limite=12: [])
    main = client.get("/tenis").text.split("<main", 1)[1].split("</main>", 1)[0]
    assert "linear-gradient" not in main and "#EEF4EF" not in main and not EMOJI.search(main)
    assert "href='/canchas?deporte=tenis'" in main and "white-space:nowrap" in main


def test_entrar_acceso_de_revision_colapsado(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_WEB_CLIENT_ID", "cid.apps.googleusercontent.com")
    monkeypatch.setattr(config, "WEB_USUARIOS_PRUEBA", "rev@x.com:Clave-1234")
    client.cookies.clear()
    h = client.get("/entrar?volver=/canchas").text
    assert "<details id='revision'" in h and "location.hash==='#revision'" in h and "hashchange" in h
    assert "loading='lazy'" not in h.split("ent-form", 1)[0].split("<main", 1)[1]
    assert "pcgCargando('Entrando…')" in h and "href='/canchas'>‹ Explorar canchas" in h and "/entrar'>" in h


def test_ayuda_con_buscador_indice_y_textos_neutros():
    main = client.get("/ayuda").text.split("<main", 1)[1].split("</main>", 1)[0]
    assert "id='faqBusca'" in main and "href='#tema-1'" in main and "id='tema-1'" in main
    assert "anf-hola" not in main and not EMOJI.search(main) and "Yape" not in main and "cada sol" not in main


@pytest.mark.parametrize("ruta", ["/legal/terminos", "/legal/privacidad", "/legal/devoluciones", "/legal/eliminar-cuenta",
                                  "/legal/eliminacion-datos", "/legal/eliminacion-datos/estado?code=del_1"])
def test_legales_con_cabecera_pie_y_navegacion(ruta):
    r = client.get(ruta)
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    h = r.text
    assert h.count("<h1") == 1 and "footer class='pie'" in h.replace('"', "'") and "class='doc-nav'" in h and "id='btnMenu'" in h
    assert ("aria-current='page'>" in h.split("doc-nav'", 1)[1].split("</nav>", 1)[0]) == ("estado" not in ruta)


def test_estado_de_eliminacion_escapa_el_codigo():
    h = client.get("/legal/eliminacion-datos/estado", params={"code": "<script>x</script>"}).text
    assert "<script>x</script>" not in h and "&lt;script&gt;x" in h


def test_libro_con_topes_del_servidor_e_impresion_limpia():
    h = client.get("/libro-de-reclamaciones").text
    for campo, n in (("c_nombre", 120), ("c_doc", 20), ("c_tel", 30), ("c_email", 120), ("c_dir", 200), ("c_apoderado", 120),
                     ("b_monto", 20), ("b_desc", 300), ("d_detalle", 2000), ("d_pedido", 1000)):
        assert f"name='{campo}' maxlength='{n}'" in h, campo
    impresion = h.split("@media print{", 1)[1].split("}", 1)[0]
    assert ".tabbar" in impresion and ".cl-fila-tabs" in impresion


def test_barra_del_anfitrion_con_el_wordmark(monkeypatch):
    from web import nav_anfitrion
    monkeypatch.setattr(ui, "_logo_propio_cl", lambda: True)
    h = nav_anfitrion._logo(ui)
    assert "cl_wordmark_azul.png" in h and "apilado" not in h and "href='/anfitrion'" in h
    assert ".anf-logo" not in nav_anfitrion.CSS
