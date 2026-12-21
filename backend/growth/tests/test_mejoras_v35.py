"""MEJORAS WEB v3.5 (dic-2026): pulido visual, interactividad de conversión,
mensajes en dos columnas, operación ágil del anfitrión y correos con la paleta
de la web. Plan: docs/plan/PLAN_MEJORAS_FASE2_V35.md.

Fija lo que se decidió para que no se deshaga sin querer:
  1. el selector de pago ya no trae el emoji del recibo (ícono de línea);
  2. las redes de una academia son pastillas compactas, no botones al 100 %;
  3. en escritorio "Vender" va en la cabecera del Marketplace (sin botón flotante);
  4. las galerías abren un visor de fotos accesible;
  5. el explorador ordena, pagina de 12 en 12 y anuncia cuántos resultados hay;
  6. /mensajes es de dos columnas y abre el chat sin recargar;
  7. el comprobante enlaza al pago dividido cuando la reserva nació dividida;
  8. los correos usan el azul de la web (ya no el verde anterior);
  9. en "Hoy" del anfitrión hay filtros con contador y el cobro respeta permisos.
"""
import json
import os
import re
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

import config  # noqa: E402
import correos  # noqa: E402
import main  # noqa: E402
from web import (academia, anfitrion, anfitrion_inicio, comun, dividir_pago, estilos_v3, estilos_v3_anfitrion,  # noqa: E402
                 estilos_v3_jugador, explorador, iconos, jugador_mensajes, nav_anfitrion, ui)

from test_inicio_anfitrion import LIMA, _main, cli as cli_dueno  # noqa: E402,F401  (fixture del tablero)
from test_web_mensajes import YO, _cli as _cli_chat, fk  # noqa: E402,F401  (base de chat simulada)

anon = TestClient(main.app)

_PALETA = {"3056ED", "2442C4", "E3E8FF", "F3F5FF", "1B2140", "5A6278", "E5E9F5", "CFD7EC", "FFFFFF", "F6F8FC",
           "16804A", "EAF7EF"}


# ── 1. Pago ───────────────────────────────────────────────────────────────────

def test_selector_de_pago_sin_emoji_de_recibo():
    h = ui.selector_medio_directo({"culqi_public_key": "pk_test_x", "medios": [{"tipo": "yape", "etiqueta": "Yape"}]})
    assert "🧾" not in h and "data-medio='voucher'" in h
    boton = h.split("data-medio='voucher'", 1)[1].split("</button>", 1)[0]
    assert "<svg" in boton and "Pagar con comprobante" in boton
    # la etiqueta corta de la barra del celular lleva el mismo ícono, escapado dentro del atributo
    assert "data-corto='&lt;svg" in boton and "Comprobante'" in boton
    # sin Culqi del club, el comprobante queda preseleccionado
    solo = ui.selector_medio_directo({"medios": [{"tipo": "plin"}]})
    assert "class='chip sel' data-medio='voucher'" in solo and "🧾" not in solo


def test_dialogos_e_iconos_de_linea_en_el_js_comun():
    js = ui.JS_NAV
    assert "⟦ICONOS⟧" not in js and "⟦ICONOS_EMOJI⟧" not in js          # los marcadores se sustituyeron
    assert "window.pcgIcono" in js and "window.pcgIconoDe" in js
    # todo emoji que algún diálogo pide tiene su ícono de línea, y ese ícono existe
    for emoji, nombre in ui._ICONO_DE_EMOJI.items():
        assert iconos.svg(nombre, 20).startswith("<svg"), (emoji, nombre)
    # nada de diálogos nativos del navegador (los comentarios los nombran como "confirm()", sin argumentos)
    assert not re.search(r"(?<![\w.])(?:alert|confirm|prompt)\([^)]", js)


# ── 2. Academia ───────────────────────────────────────────────────────────────

def test_redes_de_la_academia_en_pastillas_compactas():
    h = academia._redes_html({"redes": {"instagram": "@raqueta.si", "facebook": "https://facebook.com/raquetasi"}})
    assert h.count("class='red-pill red-") == 2 and "red-instagram" in h and "Instagram" in h
    assert "class='btn" not in h and "width:100%" not in h
    css = estilos_v3.CSS
    assert ".fx-redes{display:flex;flex-wrap:wrap" in css
    regla = css.split(".red-pill{", 1)[1].split("}", 1)[0]
    assert "display:inline-flex" in regla and "border-radius:999px" in regla and "width:100%" not in regla
    assert academia._redes_html({"redes": {}}) == ""                    # sin redes, ningún botón vacío


# ── 3. Marketplace ────────────────────────────────────────────────────────────

def test_vender_en_la_cabecera_del_marketplace_en_escritorio():
    from web import jugador_market
    fuente = open(jugador_market.__file__, encoding="utf-8").read()
    assert "class='btn mk-vender' href='/anfitrion/tienda'" in fuente and "mk-fab" in fuente
    css = estilos_v3_jugador.CSS
    assert ".mk-vender{display:none}" in css                             # celular: solo el flotante
    pc = css.split("@media(min-width:901px){body .mk-fab{display:none}", 1)
    assert len(pc) == 2 and ".mk-h .acc .mk-vender{display:inline-flex}" in pc[1].split("}}", 1)[0] + "}"


# ── 4. Visor de fotos ─────────────────────────────────────────────────────────

def test_galeria_con_visor_de_fotos_accesible():
    fotos = ["https://x.test/a.jpg", "https://x.test/b.jpg", "https://x.test/c.jpg"]
    h = comun.galeria_visor("galeria", "<img class='principal' src='https://x.test/a.jpg' alt=''>", fotos)
    dato = re.search(r"data-fotos='([^']*)'", h).group(1)
    import html as _html
    assert json.loads(_html.unescape(dato)) == fotos
    assert "class='gal-todas'" in h and "Mostrar todas las fotos (3)" in h
    assert "gal-todas" not in comun.galeria_visor("galeria una", "", fotos[:1])   # una sola foto: sin botón
    js = ui.JS_NAV
    assert "window.pcgGaleria" in js and "role','dialog'" in js.replace(" ", "") or 'role="dialog"' in js or "role='dialog'" in js
    for pieza in ("aria-modal", "ArrowRight", "ArrowLeft", "Escape", "pcg-lb"):
        assert pieza in js, pieza
    css = estilos_v3.CSS
    assert ".pcg-lb" in css and ".galeria[data-fotos]" in css and ".gal-todas" in css


# ── 5. Explorador ─────────────────────────────────────────────────────────────

def test_explorador_ordena_pagina_y_anuncia_resultados():
    html = anon.get("/").text
    assert html.count("<h1") == 1
    assert "var PAG = 12" in html and "pag-extra" in html and "Mostrar más canchas" in html
    assert "selOrden" in html and "resCuenta" in html
    # la barra (conteo anunciado + orden) se pinta con la lista de canchas
    fuente = open(explorador.__file__, encoding="utf-8").read()
    assert "id='resCuenta' class='res-cuenta' role='status' aria-live='polite'" in fuente
    sel = fuente.split("<select id='selOrden'>", 1)[1].split("</select>", 1)[0]
    for valor in ("cerca", "precio", "rate"):
        assert f"value='{valor}'" in sel, valor
    assert "data-rate=" in fuente and "class='l3 fila'" in fuente     # precio y distancia en la misma fila
    css = estilos_v3.CSS
    assert ".lst.pag-extra{display:none" in css and "#grupos.cargando" in css and ".lst .l3.fila" in css


def test_ficha_con_compartir_guardar_y_siguiente_turno_libre():
    from web import ficha
    fuente = open(ficha.__file__, encoding="utf-8").read()
    assert "data-compartir" in fuente and "data-fav=" in fuente and "id='btnSiguiente'" in fuente
    assert "Siguiente turno libre hoy" in fuente
    js = ui.JS_NAV
    assert "[data-compartir]" in js and "data-fav" in js and "navigator.clipboard" in js
    assert ".fx-acc" in estilos_v3.CSS and ".fx-atajo" in estilos_v3.CSS


# ── 6. Mensajes ───────────────────────────────────────────────────────────────

def test_mensajes_en_dos_columnas_y_chat_sin_recargar(monkeypatch, fk):  # noqa: F811
    M = jugador_mensajes
    hilo = M.hilo_cancha("dueno@x.com", YO)
    fk.add(hilo, YO, "¿Tienen turno el sábado?", 0)
    fk.add(hilo, "dueno@x.com", "Sí, a las 7", 5)
    c = _cli_chat(monkeypatch)
    h = c.get("/mensajes").text
    assert "class='mj dos inbox'" in h and "id='mjPanel'" in h and "id='mjBienv'" in h
    assert h.count("<h1") == 1
    assert not re.search(r"\son(?:click|change|submit)=", h.split("<main", 1)[1])   # CSP: sin manejadores en línea
    css = M._CSS
    assert "grid-template-columns:340px minmax(0,1fr)" in css and "align-items:stretch" in css
    assert "@media(max-width:899px)" in css
    # el panel de un chat se pide por JSON y no trae otro <h1>
    clave = M.fila_json(M.bandeja(YO)["filas"][0])["k"]
    r = c.get("/web/mensajes/panel", params={"k": clave})
    assert r.status_code == 200
    j = r.json()
    assert j["ok"] and "mj-chat" in j["html"] and "<h1" not in j["html"] and "<h2" in j["html"]
    assert any("Sí, a las 7" in str(m) for m in j["cfg"]["mensajes"])           # los mensajes viajan en la configuración
    assert c.get("/web/mensajes/panel", params={"k": "no-existe"}).json().get("ok") is not True
    # sin sesión no se entrega nada
    monkeypatch.setattr(config, "GOOGLE_WEB_CLIENT_ID", "cid-web")
    assert TestClient(main.app, base_url="https://testserver").get("/web/mensajes/panel", params={"k": clave}).status_code in (401, 403)
    # el JS abre en el panel y cuida el botón atrás; el envío no se duplica
    assert "abrirEnPanel" in M._JS_BANDEJA and "pushState" in M._JS_BANDEJA and "popstate" in M._JS_BANDEJA
    assert "window.mjChat" in M._JS_CHAT


def test_doble_envio_y_estado_ocupado_en_el_js_comun():
    js = ui.JS_NAV
    assert "data-enviando" in js and "aria-busy" in js and "data-reenviable" in js and "window.pcgOcupado" in js


# ── 7. Comprobante ────────────────────────────────────────────────────────────

def test_comprobante_enlaza_al_pago_dividido(monkeypatch):
    filas = [{"id": "web_1_0"}, {"id": "web_1_1"}]
    div = {"estado": "confirmada", "token": "tok/abc", "reserva_ids": ["web_1_0", "web_1_1"]}
    monkeypatch.setattr(dividir_pago.dv, "disponible", lambda: True)
    monkeypatch.setattr(dividir_pago.dv, "de_email", lambda email: [div])
    h = dividir_pago.enlace_comprobante(filas, "Ana@X.com")
    assert "href='/dividir/tok%2Fabc'" in h and "Dividir pago con amigos" in h and "<svg" in h
    # otra reserva, una división vencida o sin sesión → no hay enlace
    assert dividir_pago.enlace_comprobante([{"id": "otra"}], "ana@x.com") == ""
    div["estado"] = "vencida"
    assert dividir_pago.enlace_comprobante(filas, "ana@x.com") == ""
    div["estado"] = "abierta"
    assert dividir_pago.enlace_comprobante(filas, "") == ""
    # sin la migración del pago dividido, o si la lectura falla, el comprobante no se cae
    monkeypatch.setattr(dividir_pago.dv, "disponible", lambda: False)
    assert dividir_pago.enlace_comprobante(filas, "ana@x.com") == ""
    monkeypatch.setattr(dividir_pago.dv, "disponible", lambda: 1 / 0)
    assert dividir_pago.enlace_comprobante(filas, "ana@x.com") == ""
    from web import comprobante
    assert "enlace_comprobante(" in open(comprobante.__file__, encoding="utf-8").read()


# ── 8. Correos ────────────────────────────────────────────────────────────────

def test_correos_con_la_paleta_azul_de_la_web():
    html, texto = correos.plantilla(titulo="Reserva pagada", saludo="Hola, Ana:", intro="Tu reserva quedó confirmada.",
                                    datos=[("Cancha", "Fútbol 7")], lineas=[("Turno 19:00", "S/ 90.00")],
                                    total=("Pagaste hoy", "S/ 90.00"), boton=("Ver comprobante", "https://x.test/reserva/1"),
                                    notas=["Llega 10 minutos antes."])
    fuente = open(correos.__file__, encoding="utf-8").read().upper()
    for viejo in ("#0B7A57", "#0A1B3D", "#F4F6F8", "#E8F5EC", "#6A7282"):
        assert viejo not in html.upper() and viejo not in fuente, viejo
    assert "#3056ED" in html and "border-top:3px solid #3056ED" in html
    assert "background:#3056ED;color:#ffffff" in html                      # botón principal
    assert "#1B2140" in html and "#5A6278" in html and "background:#F6F8FC" in html and "#E5E9F5" in html
    assert "font-variant-numeric:tabular-nums" in html                     # montos alineados
    # solo la paleta oficial
    usados = {c.upper() for c in re.findall(r"#([0-9A-Fa-f]{6})\b", html)}
    assert usados <= _PALETA, usados - _PALETA
    # constancia de pago = pastilla verde de estado; un aviso = pastilla azul
    assert "background:#EAF7EF;color:#16804A" in html
    aviso, _ = correos.plantilla(titulo="Recordatorio", saludo="Hola:", intro="Tu cuota vence mañana.",
                                 etiqueta=f"Aviso de {config.MARCA}")
    assert "background:#E3E8FF;color:#2442C4" in aviso and "#16804A" not in aviso
    # Gmail y Outlook ignoran <style>: todo en línea, con tablas y el logo configurable de la marca
    assert "<style" not in html and "<table role=\"presentation\"" in html
    assert re.search(r"<img src=\"[^\"]*marca/logo[^\"]*\"", html) and config.MARCA in html
    assert "Reserva pagada" in texto and "S/ 90.00" in texto


# ── 9. Anfitrión ──────────────────────────────────────────────────────────────

def test_hoy_con_filtros_contadores_y_cobro_segun_permisos(cli_dueno):  # noqa: F811
    h = _main(cli_dueno.get("/anfitrion").text)
    chips = h.split("class='ai-chips", 1)[1].split("</div>", 1)[0]
    for etiqueta in ("Todas", "Pagadas", "Por cobrar"):
        assert etiqueta in chips, etiqueta
    assert chips.count("data-ai-n") == 3 and chips.count("data-ai-f=") == 3
    # la reserva por cobrar trae el botón de cobro en un clic, con a quién y cuánto
    assert h.count("data-cobrar=") == 1 and "data-quien='Lucía Ramírez'" in h and "data-monto='S/ 90'" in h
    assert not re.search(r"\son(?:click|change)=", h)
    # contraste AA: el contador del chip activo va en blanco sobre el azul (no en el gris del chip normal)
    assert ".ai-chip.sel{background:#3056ED;border-color:#3056ED;color:#fff}.ai-chip.sel small{color:#fff}" in ui.CSS
    js = anfitrion_inicio.JS_FILTRO
    assert "pcgConfirmar" in js and "/pagado" in js and "refrescarCifras" in js
    assert not re.search(r"(?<![\w.])(?:alert|confirm|prompt)\([^)]", js)
    # Recepción sin permiso de cobro sobre esa cancha: ve la reserva, pero no el botón ni la plata
    from web import permisos
    cli_dueno.estado["canchas"] = [LIMA]
    cli_dueno.estado["solo"] = True
    orig = permisos.canchas_para
    permisos.canchas_para = lambda email, accion: [] if accion == permisos.MARCAR_PAGO else orig(email, accion)
    try:
        r = _main(cli_dueno.get("/anfitrion").text)
    finally:
        permisos.canchas_para = orig
    assert "Lucía Ramírez" in r and "data-cobrar=" not in r and "Cobrado hoy" not in r


def test_calendario_del_anfitrion_se_refresca_en_sitio():
    js = anfitrion._JS_MC
    assert "function refrescar(" in js and "DOMParser" in js and "mcResJ" in js
    assert "ev.key==='Tab'" in js and "ev.key==='Escape'" in js          # foco atrapado y cierre con Esc
    for accion in ("Reserva registrada", "Turno bloqueado", "Reserva quitada"):
        assert f"refrescar('{accion}')" in js or f"refrescar(acc==='bloq'?'{accion}'" in js, accion


def test_barra_del_anfitrion_en_el_celular():
    assert "<span class='c' aria-hidden='true'>Publicar</span>" in open(nav_anfitrion.__file__, encoding="utf-8").read()
    assert "@media(max-width:430px)" in nav_anfitrion.CSS and ".anf-tab .c{display:none}" in nav_anfitrion.CSS
    assert ".anf-nav.mas-der::after" in estilos_v3_anfitrion.CSS


# ── Reglas de toda la fase ────────────────────────────────────────────────────

def test_hojas_v3_sin_colores_ajenos_tras_el_pulido():
    for hoja in (estilos_v3.CSS, estilos_v3_jugador.CSS, estilos_v3_anfitrion.CSS):
        for ajeno in ("#0b7a57", "#0e8f67", "#ff385c", "#ff5a5f", "#e61e4d"):
            assert ajeno not in hoja.lower(), ajeno
