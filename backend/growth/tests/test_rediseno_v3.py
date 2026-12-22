"""REDISEÑO WEB v3 (dic-2026, aprobado por gerencia).

Fija lo que decidió el rediseño para que un cambio futuro no lo deshaga sin
querer: paleta azul y contraste AA, cabecera blanca con el logo azul, portada
sin banner con un solo <h1> visible, barra inferior del celular, pie claro con
lo legal, ficha con mosaico y tarjeta de reserva, modo anfitrión y torre.
Plan: docs/plan/PLAN_EJECUCION_REDISENO_V3.md.
"""

import os
import re
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import main  # noqa: E402
from web import comun, estilos_v3, estilos_v3_anfitrion, estilos_v3_jugador, ui  # noqa: E402

cli = TestClient(main.app)


def _lum(hexa: str) -> float:
    c = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _contraste(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _tokens() -> dict:
    return {k: v.upper() for k, v in re.findall(r"--([a-z-]+):#([0-9A-Fa-f]{6})", ui.TOKENS)}


def test_paleta_oficial_y_contraste_aa():
    tok = _tokens()
    esperado = {"azul": "3056ED", "azul-osc": "2442C4", "azul-tinte": "E3E8FF", "azul-suave": "F3F5FF",
                "noche": "1B2140", "carbon": "1B2140", "tenue": "5A6278", "trazo": "E5E9F5",
                "borde-fuerte": "CFD7EC", "papel": "FFFFFF", "gris": "F6F8FC", "ok-fg": "16804A"}
    for k, v in esperado.items():
        assert tok.get(k) == v, (k, tok.get(k))
    # los nombres históricos siguen apuntando a la paleta (≈200 selectores los usan)
    assert tok["esmeralda"] == "3056ED" and tok["teal"] == "2442C4" and tok["tinte"] == "E3E8FF"
    # texto: tinta y secundario sobre blanco y sobre la superficie; blanco sobre el azul del CTA
    for fondo in ("FFFFFF", tok["gris"]):
        assert _contraste(tok["noche"], fondo) >= 7
        assert _contraste(tok["tenue"], fondo) >= 4.5
    assert _contraste("FFFFFF", tok["azul"]) >= 4.5 and _contraste("FFFFFF", tok["azul-osc"]) >= 4.5
    assert _contraste(tok["azul-osc"], tok["azul-suave"]) >= 4.5      # pastilla "Modo anfitrión"
    assert _contraste(tok["azul"], "FFFFFF") >= 4.5                    # enlaces y categoría activa
    assert _contraste(tok["ok-fg"], tok["ok-bg"]) >= 4.5               # el verde es SOLO para estados


def test_hojas_v3_cierran_la_cascada_y_no_traen_colores_ajenos():
    assert ui.CSS.endswith(estilos_v3.CSS + estilos_v3_jugador.CSS + estilos_v3_anfitrion.CSS)
    for hoja in (estilos_v3.CSS, estilos_v3_jugador.CSS, estilos_v3_anfitrion.CSS):
        bajo = hoja.lower()
        # ni coral/rosa de otras marcas ni su nombre
        for ajeno in ("#ff385c", "#ff5a5f", "#e61e4d", "#d70466", "airbnb"):
            assert ajeno not in bajo, ajeno
        # nada por debajo de 12 px
        assert not re.findall(r"font-size:\s?(?:[0-9]|1[01])(?:\.\d+)?px", hoja)


def test_cabecera_blanca_con_logo_azul_y_acento():
    css = estilos_v3.CSS
    assert ".cl-barra{background:rgba(255,255,255,.97)" in css and "border-top:3px solid var(--azul)" in css
    html = cli.get("/").text
    barra = html.split("class='cl-barra'", 1)[1].split("class='cl-banda", 1)[0]
    assert "class='cab-links'" in barra and "class='host'" in barra
    assert "id='btnMenu'" in barra and "class='usr-pill'" in barra
    # sin sesión no hay campanas; con sesión, mensajes y avisos con su globo
    assert "class='cab-ic'" not in barra and "class='entrar-pill'" in barra
    con = ui.cabecera(ses={"email": "a@b.pe", "nombre": "Ana"})
    assert con.count("class='cab-ic'") == 2 and "data-badge-mensajes" in con and "data-badge-avisos" in con
    # el menú ya no usa emojis: cada ítem lleva su ícono de línea
    panel = con.split("id='menuPanel'", 1)[1].split("</header>", 1)[0]
    assert "<svg" in panel and not re.search("[\U0001F300-\U0001FAFF\u2600-\u27BF]", panel)


def test_logo_azul_oficial_con_respaldo_de_otra_marca(monkeypatch):
    import marca_logo
    monkeypatch.setattr(ui, "MARCA", "CanchaLibre")
    monkeypatch.setattr(marca_logo, "personalizado", lambda: False)
    cab = ui.cabecera()
    assert "/static/brand/cl_icono_azul.png" in cab and "/static/brand/cl_wordmark_azul.png" in cab
    assert "cl_icono_blanco" not in cab
    assert "/static/brand/cl_apilado_azul.png" in ui.footer()
    # un logo subido en la torre SIEMPRE manda (multi-marca)
    monkeypatch.setattr(marca_logo, "personalizado", lambda: True)
    assert "cl_icono_azul" not in ui.cabecera() and "/marca/logo" in ui.cabecera()
    base = os.path.join(os.path.dirname(__file__), "..", "static", "brand")
    for f in ("cl_icono_azul", "cl_wordmark_azul", "cl_apilado_azul"):
        assert os.path.getsize(os.path.join(base, f + ".png")) > 1000, f


def test_portada_sin_banner_con_un_h1_visible_y_categorias():
    html = cli.get("/").text
    assert html.count("<h1") == 1 and "class='expl-cab'><h1>" in html and "class='sr-only'><h1" not in html
    assert "class='hero-tx'" not in html and "portada_noche" not in html
    assert "cab-tabs cl-cats" in html and "id='btnFiltros'" in html and "id='btnMapa'" in html
    css = estilos_v3.CSS
    assert ".cl-cats .cat.sel:after" in css and "background:var(--azul)" in css
    # tarjetas: 4 → 3 → 2 → 1 columnas y foto 4:3
    assert ".lst-grid{grid-template-columns:repeat(4,minmax(0,1fr))" in css
    assert "@media(max-width:1180px){.lst-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}" in css
    assert ".lst .foto{border-radius:14px;aspect-ratio:4/3" in css
    assert ".lst .corazon.on svg{fill:var(--corazon)" in css and "--corazon:#E5484D" in ui.TOKENS


def test_barra_inferior_del_celular_segun_la_pantalla():
    def cuerpo(**kw):
        return ui.shell("x", "<h1>x</h1>", **kw).body.decode()
    pub = cuerpo()
    assert "<nav class='tabbar'" in pub and pub.count("<nav class='tabbar'") == 1
    for ruta in ("href='/'", "href='/mis-favoritos'", "href='/mis-reservas'", "href='/anfitrion'", "href='/perfil'"):
        assert ruta in pub.split("<nav class='tabbar'", 1)[1], ruta
    # en la ficha la reemplaza la barra de reserva; en el chat y en el modo anfitrión no va
    assert "<nav class='tabbar'" not in cuerpo(con_barra=True)
    assert "<nav class='tabbar'" not in cuerpo(sesion={"email": "a@b.pe"}, pantalla="chat")
    tok = ui.RUTA_REQUEST.set("/anfitrion")
    try:
        assert "<nav class='tabbar'" not in cuerpo(sesion={"email": "a@b.pe"})
    finally:
        ui.RUTA_REQUEST.reset(tok)
    # solo se ve en el celular
    assert ".tabbar,.tabbar-esp{display:none}" in estilos_v3.CSS


def test_pie_claro_con_todo_lo_legal():
    import empresa
    em = empresa.datos()
    pie = ui.footer()
    assert "footer.pie{background:var(--gris)" in estilos_v3.CSS
    assert pie.count("<h4>") == 3 and "class='pie-bajo'" in pie
    bajo = pie.split("class='pie-bajo'", 1)[1]
    assert em["razon_social"] in bajo and em["ruc"] in bajo and em["doc_etiqueta"] in bajo
    for ruta in ("/legal/terminos", "/legal/privacidad", "/legal/devoluciones", "/libro-de-reclamaciones"):
        assert f"href='{ruta}'" in bajo, ruta
    # y en todas las páginas, también las de cuenta (pie compacto)
    for ruta in ("/", "/ayuda", "/libro-de-reclamaciones", "/tenis"):
        h = cli.get(ruta).text
        assert "class='pie-bajo'" in h and "/libro-de-reclamaciones" in h.split("class='pie-bajo'", 1)[1], ruta


def test_galeria_de_mosaico_con_respaldo_por_cantidad_de_fotos(monkeypatch):
    def gal(n):
        monkeypatch.setattr(comun, "_fotos", lambda c: [f"https://x.test/f{i}.jpg" for i in range(n)])
        return comun._galeria({"id": "c1", "nombre": "Cancha", "deporte": "futbol"})
    assert "class='galeria una'" in gal(1)
    assert "class='galeria par'" in gal(2) and gal(2).count("<img") == 2
    assert "class='galeria'" in gal(3) and gal(4).count("<img") == 3
    assert "class='galeria bento'" in gal(5) and gal(9).count("<img") == 5
    # sin fotos propias sigue la ilustración del deporte
    monkeypatch.setattr(comun, "_fotos", lambda c: [])
    monkeypatch.setattr(comun, "_sin_google", lambda c: True)
    assert "class='sinfoto principal' data-dep='futbol'" in comun._galeria({"id": "c1", "nombre": "x", "deporte": "futbol"})
    css = estilos_v3.CSS
    assert ".galeria.bento{grid-template-columns:2fr 1fr 1fr}" in css
    assert ".fx-dos{grid-template-columns:minmax(0,1.55fr) minmax(330px,385px)" in css


# ── Torre de control (/admin) ────────────────────────────────────────────────

_PALETA_TORRE_FUERA = ("#0F1F6B", "#0B1A63", "#132A8F", "linear-gradient", "#128C7E", "#14463A", "#AEEA94")


def test_torre_con_barra_lateral_blanca_paleta_e_iconos_de_linea():
    from propiedad import panel
    h = panel.panel().body.decode()
    assert ".side{width:248px;background:#FFFFFF;border-right:1px solid #E5E9F5" in h
    assert ".topnav-tab.on{background:#3056ED;color:#FFFFFF" in h
    assert "--bg:#F6F8FC" in h and "tabular-nums" in h
    assert "Torre Control" in h and 'id="side_amb"' in h and ".side-amb.prd{background:#C13515" in h
    # (la máscara que desvanece el borde de una tira deslizable no pinta ningún degradado)
    sin_mascaras = re.sub(r"mask-image:linear-gradient", "", h)
    for fuera in _PALETA_TORRE_FUERA + ("⟦i:", "__LOGO__"):
        assert fuera not in sin_mascaras, fuera
    # íconos de línea: cada uso tiene su símbolo en la hoja
    usados = set(re.findall(r"href=#i-([a-z0-9_-]+)", h))
    definidos = set(re.findall(r"<symbol id=\"i-([a-z0-9_-]+)\"", h))
    assert usados and not (usados - definidos), usados - definidos
    # sin emojis en la interfaz (quedan dos datos: el placeholder del emoji de un
    # servicio extra y el aviso de IA, que debe ser idéntico al de los guardrails)
    limpio = "\n".join(ln for ln in h.splitlines() if 'placeholder="🏊"' not in ln and "MK_AVISO_IA" not in ln)
    assert not re.findall("[\U0001F000-\U0001FAFF\u2600-\u26FF\u2B00-\u2BFF\u2300-\u23FF\uFE0F]", limpio)


def test_torre_usa_el_logo_azul_y_respeta_otra_marca():
    from propiedad import panel
    h = panel.panel().body.decode()
    # la suite corre con la marca vieja (conftest): logo configurado en la torre
    assert "/marca/logo.png" in h or "/static/brand/cl_icono_azul.png" in h
    assert "cl_icono_blanco" not in h


# ── Modo anfitrión ───────────────────────────────────────────────────────────

def test_anfitrion_barra_blanca_con_accesos_y_modulos():
    from web import nav_anfitrion as nav
    cab = ui.cabecera(ses={"email": "dueno@x.com", "nombre": "Don"}, modo="anfitrion")
    assert "class='nav anf-cab'" in cab and "cl-barra" not in cab
    assert "border-top:3px solid #3056ED" in nav.CSS and "position:sticky" in nav.CSS
    assert "linear-gradient" not in nav.CSS
    tabs = re.findall(r"data-tab='([a-z]+)'", cab)
    assert tabs == ["hoy", "calendario", "ingresos", "reportes", "publicar"], tabs
    assert cab.count("id='anfMod'") == 1 and "<span>Módulos</span>" in cab and "anfNavBtn" not in cab
    assert "class='anf-modo' href='/'" in cab


def test_anfitrion_recepcion_no_ve_ingresos_ni_publicar(monkeypatch):
    from web import permisos
    monkeypatch.setattr(permisos, "es_solo_encargado", lambda email: True)
    cab = ui.cabecera(ses={"email": "rec@x.com", "nombre": "Rec"}, modo="anfitrion")
    assert re.findall(r"data-tab='([a-z]+)'", cab) == ["hoy", "calendario"]


def test_anfitrion_tablero_sin_franja_oscura():
    from web import anfitrion_inicio
    assert "ai-hero" not in anfitrion_inicio.CSS and "ai-hero" not in estilos_v3_anfitrion.CSS
    assert "--anf-fondo:#F6F8FC" in ui.TOKENS


def test_avisos_ambar_con_contraste_aa():
    tok = _tokens()
    assert _contraste(tok["warn-fg"], tok["warn-bg"]) >= 4.5 and _contraste(tok["bad-fg"], tok["bad-bg"]) >= 4.5
