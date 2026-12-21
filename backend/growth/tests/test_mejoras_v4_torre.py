"""WEB v4 · OLA 5: torre de control (/admin) y su parte de la ola 0.

  1. lo que escribe un usuario se pinta como texto (HTML, atributos y manejadores);
  2. cero diálogos del navegador, también en Marketing IA;
  3. cada monto en su moneda: PEN, USD y BOB nunca se suman;
  4. WhatsApp con el prefijo del país del reclamo;
  5. cada sección y rubro tiene su enlace (#seccion/rubro) y su panel;
  6. las consultas de canchas y reservas piden token, parametrizan y limitan.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import config  # noqa: E402
import main  # noqa: E402
from db.store import PagoRegistro, Venta, stores  # noqa: E402
from propiedad import consultas, panel  # noqa: E402

cli = TestClient(main.app)
H = {"X-Admin-Token": "tok-ola5"}


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_PANEL_TOKEN", "tok-ola5")
    antes = (stores.pagos, stores.ventas)
    stores.pagos, stores.ventas = [], []
    yield
    stores.pagos, stores.ventas = antes


def _html() -> str:
    return panel.panel().body.decode()


def _js() -> str:
    return "\n".join(re.findall(r"<script(?![^>]*src)[^>]*>(.*?)</script>", _html(), re.S))


def _node(programa: str):
    """Corre las utilidades REALES de la página en node y devuelve su JSON."""
    if not shutil.which("node"):
        pytest.skip("sin node")
    js = _js()
    ini, fin = js.index("const ESC_HTML"), js.index("function fmtFecha")
    tel = re.search(r"const PREFIJOS = .*?\n", js).group(0) + js[js.index("function telInternacional"):js.index("function mapaUbic")]
    fuente = ("globalThis.location={origin:'https://x.test'};\n" + js[ini:fin] + tel + programa)
    r = subprocess.run(["node", "-e", fuente], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


# ── 1. Texto de usuarios ─────────────────────────────────────────────────────

def test_el_javascript_de_la_torre_parsea():
    if not shutil.which("node"):
        pytest.skip("sin node")
    r = subprocess.run(["node", "--check", "-"], input=_js(), capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-600:]


def test_un_solo_escape_y_cubre_html_atributos_y_manejadores():
    js = _js()
    assert len(re.findall(r"function esc\(", js)) == 1
    out = _node("""
      const malo = `<img src=x onerror="a('b')">&`;
      console.log(JSON.stringify([esc(malo), esc(null), esc(0), jsa("o'brien\\"</b>"),
        urlSegura('javascript:alert(1)'), urlSegura('https://a.test/f.jpg')]));""")
    assert out[0] == "&lt;img src=x onerror=&quot;a(&#39;b&#39;)&quot;&gt;&amp;"
    assert out[1:3] == ["", "0"]
    assert not re.search("[<>\"']", out[3])
    assert out[4:] == ["", "https://a.test/f.jpg"]


def test_ningun_dato_escapado_va_entre_comillas_de_un_manejador():
    # esc() dentro de onclick="f('…')" no protege: el navegador decodifica antes de interpretar.
    assert not re.findall(r"on[a-z]+=\"[^\"]*'\$\{esc\([^\"]*\"", _html())


# ── 2. Sin diálogos del navegador ────────────────────────────────────────────

def test_sin_dialogos_nativos_ni_literales_rotos():
    js = _js()
    assert not re.findall(r"(?<![\w.])(?:window\.)?(?:alert|confirm|prompt)\(", js)
    assert "\\U0001F50D" not in _html() and "'es-PE'" not in js
    assert "campo:{" in js and "function modalConfirmar(titulo, mensaje, textoOk, op)" in js


# ── 3. Dinero por moneda ─────────────────────────────────────────────────────

def test_la_pagina_no_suma_monedas_distintas():
    out = _node("""
      const xs=[{n:10,m:'PEN'},{n:5,m:'$'},{n:7,m:'Bs'},{n:1,m:'S/'},{n:2,m:'usd'}];
      const t=sumaPorMoneda(xs,x=>x.n,x=>x.m);
      console.log(JSON.stringify([t, dineros(t), dineros({}), dinero(3.456,'BOB')]));""")
    assert out[0] == {"PEN": 11, "USD": 7, "BOB": 7}
    assert out[1:] == ["S/ 11.00 · $ 7.00 · Bs 7.00", "S/ 0.00", "Bs 3.46"]


def _pago(i, tipo, centimos, moneda, **kw):
    return PagoRegistro(id=90000 + i, tipo=tipo, monto_centimos=centimos, moneda=moneda, estado="aprobado",
                        creado_en=datetime.now(timezone.utc), **kw)


def test_margenes_por_moneda_sin_mezclar():
    stores.pagos = [_pago(1, "matricula_online", 10000, "PEN", comision_centimos=500),
                    _pago(2, "matricula_online", 4000, "USD", comision_centimos=200),
                    _pago(3, "matricula_online", 9000, "BOB", comision_centimos=450)]
    j = cli.get("/admin/api/margenes", headers=H).json()
    assert {k: v["comision_matricula_soles"] for k, v in j["por_moneda"].items()} == {"PEN": 5.0, "USD": 2.0, "BOB": 4.5}
    assert "ingresos_pcg_soles" in j  # las claves de siempre siguen


def test_disputa_en_la_moneda_de_su_venta():
    ahora = datetime.now(timezone.utc)
    base = dict(producto_id="p", producto_nombre="Raqueta", comprador_email="c@x.test", comprador_nombre="C",
                vendedor_email="v@x.test", vendedor_nombre="V", creado_en=ahora, estado="disputado")
    stores.ventas = [Venta(id=1, monto_soles=5, moneda="USD", **base), Venta(id=2, monto_soles=80, **base)]
    d = {x["id"]: x for x in cli.get("/admin/api/ventas/disputas", headers=H).json()["disputas"]}
    assert d[1]["moneda"] == "USD" and d[1]["neto_soles"] == 4.5  # mínimo de comisión en dólares: 0.50
    assert d[2]["moneda"] == "PEN" and d[2]["neto_soles"] == 76.0


# ── 4. WhatsApp por país ─────────────────────────────────────────────────────

def test_whatsapp_con_prefijo_del_pais():
    out = _node("""console.log(JSON.stringify([
      ['987654321','PE'],['0991234567','EC'],['71234567','BO'],['+593 99 123 4567','PE'],['51987654321','EC'],['','PE']
      ].map(([t,p])=>telInternacional(t,p))));""")
    assert out == ["51987654321", "593991234567", "59171234567", "593991234567", "51987654321", ""]


# ── 5. Rutas por hash ────────────────────────────────────────────────────────

def test_cada_rubro_tiene_ruta_unica_y_panel():
    h = _html()
    for sec in re.findall(r'<section id="page-([a-z]+)" class="page"', h):
        assert f'data-sec="{sec}"' in h, sec
        cuerpo = h.split(f'<section id="page-{sec}"')[1].split("</section>")[0]
        subs = re.findall(r'data-sub="([^"]+)" data-pane="([^"]+)"', cuerpo)
        assert len({s for s, _ in subs}) == len(subs), sec
        for _, pane in subs:
            assert f'id="{pane}"' in cuerpo, pane
    assert "addEventListener('hashchange', aplicarRuta)" in h


# ── 6. Consultas de solo lectura ─────────────────────────────────────────────

class _Cur:
    description = [(c,) for c in ("id", "nombre", "moneda", "lat", "lng", "total")]

    def __init__(self, reg):
        self.reg = reg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, args=()):
        self.reg.append((sql, tuple(args)))

    def fetchall(self):
        return [("c1", "Quito", "", -0.18, -78.48, 1)]


class _Conn:
    def __init__(self, reg):
        self.reg = reg

    def cursor(self):
        return _Cur(self.reg)


def test_consultas_con_token_parametros_y_limite(monkeypatch):
    assert cli.get("/admin/api/consulta/canchas").status_code == 401
    assert cli.get("/admin/api/consulta/usuarios", headers=H).status_code == 404
    reg = []

    @contextlib.contextmanager
    def conexion(*a, **k):
        yield _Conn(reg)

    monkeypatch.setattr(consultas.pg, "conexion", conexion)
    malo = "x'; DROP TABLE pichangol_canchas; --%"
    out = consultas.canchas(malo, "no-existe", 10 ** 9)
    sql, args = reg[0]
    assert "DROP" not in sql and malo in args and sql.count("%s") == len(args)
    assert args[-2:] == (consultas.POR_PAGINA, (consultas._MAX_PAGINA - 1) * consultas.POR_PAGINA)
    assert out["filas"][0]["pais"] == "EC" and out["filas"][0]["moneda"] == "USD"  # moneda del lugar si no la trae
    consultas.reservas(malo, "pasadas", 1)
    sql, args = reg[1]
    assert "DROP" not in sql and malo in args and sql.count("%s") == len(args)
    assert not re.search(r"\b(insert|update|delete)\b", reg[0][0] + sql, re.I)
