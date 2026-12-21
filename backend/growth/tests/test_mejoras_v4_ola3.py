"""MEJORAS WEB v4 · OLA 3 (dic-2026): páginas del jugador.

Fija lo que se decidió para que no se deshaga sin querer:
  1. HTML válido: nada de `<button>` dentro de `<a>` en Mensajes, Mis reservas y Canales;
  2. Mensajes usa el ancho completo, sin pie, y en escritorio abre el chat más reciente;
  3. Mis reservas sin próximas no dibuja un mapa vacío;
  4. Billetera, Liga, Configuración y Juega ya van en dos columnas en escritorio;
  5. /pichangas lee las convocatorias UNA vez y con mi estado incluido;
  6. las etiquetas de los partidos llevan íconos de línea, no emojis.
"""
import os
import re
import sys
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

import juego  # noqa: E402
import main  # noqa: E402
from convocatorias import service as conv  # noqa: E402
from db.store import stores  # noqa: E402
from web import (datos, estilos_v3_jugador, horarios, jugador_cuenta, jugador_liga, jugador_market,  # noqa: E402
                 jugador_mensajes, jugador_novedades, jugador_partidos, sesion, ui)

from test_web_mensajes import YO, _cli as _cli_chat, fk  # noqa: E402,F401  (base de chat simulada)

_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u26FF]")


class _Anidados(HTMLParser):
    """Junta los controles interactivos que quedan dentro de un `<a>`."""

    def __init__(self):
        super().__init__()
        self.en_a, self.malos = 0, []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if self.en_a and (tag in ("a", "button") or d.get("role") == "button"):
            self.malos.append((tag, d))
        if tag == "a":
            self.en_a += 1

    def handle_endtag(self, tag):
        if tag == "a" and self.en_a:
            self.en_a -= 1


def _anidados(html: str) -> list:
    p = _Anidados()
    p.feed(html)
    return p.malos


def _principal(html: str) -> str:
    return html.split("<main", 1)[1].split("</main>", 1)[0]


def _visible(html: str) -> str:
    """Sin scripts: ahí `icono: '📶'` se traduce a un ícono de línea (`pcgIconoDe`)."""
    return re.sub(r"<script.*?</script>", "", html, flags=re.S)


def _cli(email: str = "ana@x.com") -> TestClient:
    c = TestClient(main.app, base_url="https://testserver")
    c.cookies.set(sesion.COOKIE, sesion.emitir({"email": email, "nombre": "Ana"}))
    return c


# ── 1 y 2. Mensajes ───────────────────────────────────────────────────────────

def test_mensajes_sin_botones_dentro_de_enlaces_y_abre_el_reciente(monkeypatch, fk):  # noqa: F811
    M = jugador_mensajes
    fk.add(M.hilo_cancha("dueno@x.com", YO), YO, "¿Tienen turno?", 0)
    c = _cli_chat(monkeypatch)
    h = c.get("/mensajes").text
    assert "class='mj-lk'" in h and "class='mj-mas'" in h and not _anidados(h)
    assert "id='mjVerArch'" in h                                   # siempre presente: se muestra al archivar
    clave = M.fila_json(M.bandeja(YO)["filas"][0])["k"]
    chat = c.get(f"/mensajes/{clave}").text
    assert not _anidados(chat) and chat.count("<h1") == 1
    assert "wrap-xl" in h and "<footer class='pie'>" not in h
    js = M._JS_BANDEJA
    # solo en escritorio y sin tocar el historial: en el celular nunca navega solo
    assert "abrirReciente" in js and "matchMedia('(min-width:900px)')" in js
    assert "correo" not in h.split("window.MJB", 1)[-1][:200].lower() and "dueno@x.com" not in h


def test_canales_enlace_y_boton_son_hermanos():
    js = jugador_novedades._JS_CANALES
    fila = js.split("nv-fila lk", 1)[1].split("}", 1)[0]
    assert fila.index("</a>") < fila.index("<button")


# ── 3. Mis reservas ───────────────────────────────────────────────────────────

def _fila(fecha: str, rid: str = "web_1_0") -> dict:
    return {"id": rid, "cancha_id": "c1", "fecha": fecha, "hora_inicio": "19:00", "hora_fin": "20:00", "precio": 60,
            "moneda": "S/", "estado": "confirmada", "pagado": True, "medio_pago": "yape", "usuario": "ana@x.com",
            "jugador": "Ana", "grupo_reserva_id": rid, "extras": []}


@pytest.fixture
def reservas(monkeypatch):
    filas: list[dict] = []
    monkeypatch.setattr(datos, "reservas_de_usuario", lambda *a, **k: list(filas))
    monkeypatch.setattr(datos, "cancha", lambda i: {"id": "c1", "nombre": "Fútbol 1", "club": "Sabor Golazo", "deporte": "futbol",
                                                    "lat": -12.1, "lng": -77.0, "dueno": "d@x.com", "verificada": True})
    monkeypatch.setattr(datos, "canchas_por_ids", lambda ids: {"c1": datos.cancha("c1")}, raising=False)
    return filas


def test_mis_reservas_sin_proximas_no_dibuja_mapa(reservas):
    c = _cli()
    h = _principal(c.get("/mis-reservas").text)
    assert "id='mapa" not in h and "jg-burb" in h
    assert "href='/canchas'" in h and "href='/mis-favoritos'" in h
    reservas.append(_fila("2025-01-10"))
    h = _principal(c.get("/mis-reservas").text)
    assert re.search(r"<details[^>]*\bopen\b", h) and "Dónde has jugado" in h and "id='mapa" not in h


def test_mis_reservas_tarjeta_con_enlace_estirado_y_accion_visible(reservas):
    from datetime import timedelta
    reservas.append(_fila((horarios.ahora_local("PE").date() + timedelta(days=3)).isoformat()))
    h = _principal(_cli().get("/mis-reservas").text)
    assert "<article class='viaje'" in h and "Ver comprobante" in h and "vlk" in h
    assert not _anidados(h)
    assert ".vlk::after" in estilos_v3_jugador.CSS


# ── 4. Dos columnas y color ───────────────────────────────────────────────────

def test_paginas_del_jugador_en_dos_columnas():
    c = _cli()
    for ruta in ("/mi-billetera", "/liga", "/partidos", "/cuenta/configuracion"):
        h = _principal(c.get(ruta).text)
        assert "jg-dos" in h, ruta
        assert not _anidados(h), ruta


def test_liga_boton_de_unirse_visible_y_verde_solo_para_estados(monkeypatch):
    monkeypatch.setattr(stores, "jugadores_circuito", {})
    h = _principal(_cli().get("/liga?tab=retar").text)
    boton = h.split("class='lg-invita'", 1)[1].split("<button", 1)[1].split(">", 1)[0]
    assert "class='btn'" in boton and "style=" not in boton        # antes: blanco sobre blanco
    assert "EAF7EF" not in jugador_liga._CSS_BASE + jugador_liga._CSS_LIGA
    assert all(fondo != "#EAF7EF" for _, _, fondo, _ in jugador_liga._ESTADOS.values())


def test_configuracion_cerrar_sesion_con_icono():
    h = _principal(_cli().get("/cuenta/configuracion").text)
    antes = h.split("Cierra la sesión", 1)[0].rsplit("<button", 1)[1]
    assert "<svg" in antes and "{_ic(" not in h
    assert "data-em='candado'" in h                                # nombre del ícono, no un SVG dentro del atributo
    assert not _EMOJI.search(_visible(h))
    assert jugador_cuenta._IC_BIO


def test_marketplace_y_bonos_vacios_dicen_que_hacer(monkeypatch):
    monkeypatch.setattr(jugador_market, "productos_activos", lambda *a, **k: [])
    monkeypatch.setattr(jugador_market, "bonos_de", lambda *a, **k: [])
    c = _cli()
    assert "Publicar producto" in _principal(c.get("/marketplace").text)
    assert "Explorar canchas" in _principal(c.get("/mis-bonos").text)


# ── 5 y 6. Juega ya y pichangas ───────────────────────────────────────────────

def test_etiquetas_de_partido_con_icono_de_linea():
    for k in juego.ETIQUETAS:
        assert k in jugador_partidos._ICONO_ETIQUETA and jugador_partidos._ic_etiqueta(k).startswith("<svg")
    h = _principal(_cli().get("/partidos").text)
    assert not _EMOJI.search(_visible(h))
    assert "jpCrear('partido')" in h.split("id='jpVacio'", 1)[1].split("</div></div>", 1)[0]
    assert jugador_partidos._sin_emoji("🌅 Mañana") == "Mañana" and jugador_partidos._sin_emoji("Todos los niveles") == "Todos los niveles"


def test_pichangas_una_sola_lectura_con_mi_estado(monkeypatch):
    monkeypatch.setattr(stores, "convocatorias", [])
    monkeypatch.setattr(stores, "inscripciones", [])
    ids = [conv.crear("club_a" if i % 2 else "club_b", f"Fulbito {i}", "futbol", 1)["convocatoria"]["id"] for i in range(4)]
    conv.inscribir(ids[0], "otro@x.com", "Otro")
    conv.inscribir(ids[0], "ana@x.com", "Ana")
    conv.inscribir(ids[1], "ana@x.com", "Ana")
    filas = {f["id"]: f for f in conv.listar(socio_id="ana@x.com")}
    for i in ids:                                                  # mismo resultado que la consulta de una en una
        assert filas[i]["mi_estado"] == conv.estado_socio(i, "ana@x.com")["estado_efectivo"]
    assert filas[ids[0]]["mi_estado"] == "lista_espera" and filas[ids[1]]["mi_estado"] == "confirmado"
    assert "mi_estado" not in conv.listar()[0]                     # el listado del APK no cambia

    lecturas = []
    real = conv.listar
    monkeypatch.setattr(jugador_partidos.conv, "listar", lambda *a, **k: lecturas.append(1) or real(*a, **k))
    h = _principal(_cli().get("/pichangas").text)
    assert len(lecturas) == 1 and h.count("class='jp-card'") == 4 and "Estás dentro" in h and "En espera" in h
    solo = _principal(_cli().get("/pichangas?club=club_a").text)
    assert solo.count("class='jp-card'") == 2 and "club=club_b" in solo   # filtra, pero los chips siguen


def test_pichangas_vacio_con_accion(monkeypatch):
    monkeypatch.setattr(stores, "convocatorias", [])
    h = _principal(_cli().get("/pichangas").text)
    assert "Aún no hay pichangas" in h and "Buscar un partido" in h


def test_sin_pie_solo_en_mensajeria():
    assert "<footer class='pie'>" not in ui.shell("x", "y", pantalla="mensajes").body.decode()
    assert "<footer class='pie'>" in ui.shell("x", "y").body.decode()
