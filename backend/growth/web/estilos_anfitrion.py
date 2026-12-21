"""Estilos del MODO ANFITRIÓN en la web (`web/anfitrion.py` y
`web/anfitrion_negocio.py`).

Antes cada tarjeta de reserva, celda del mapa de calor o fila de cancha llevaba
sus estilos en línea (`style='…'`): Reservas pesaba ~480 KB con más de 3 000
atributos `style` y el navegador recalculaba miles de reglas sueltas. Ahora
esas reglas viven aquí, UNA vez, y viajan dentro del CSS versionado del sitio
(`ui.CSS` → `/web/a/estilo.<huella>.css`, caché inmutable). También se
mudaron aquí las hojas que esas páginas metían en línea en cada respuesta
(calendario, menú, cuenta de cobro y la de "Tu negocio").

Reglas:
- Prefijo `anf-` para las clases nuevas; las del negocio conservan `ng-`/`hm-`.
- Solo tokens de color (`var(--…)`). Los pocos hex que quedan ya existían en
  línea (escala del mapa de calor y dos colores de segmento sin token) y se
  mudaron tal cual, sin colores nuevos.
- Lo que en la hoja del negocio pisa clases GENÉRICAS (`.kpis`, `.kpi`,
  `.pill.*`) va bajo `:where(.anf-ng)` (especificidad 0: se comporta igual que
  cuando la hoja iba en línea) para no tocar el resto del sitio; el envoltorio
  `.anf-ng` lo pone `anfitrion_negocio._pagina`.
- Texto mínimo 12 px y, en pantallas táctiles (`pointer:coarse`), todo lo
  tocable de estas páginas mide al menos 44 px de alto (envoltorio `.anf-pag`).
"""

from __future__ import annotations

# Mapa de calor (Ocupación): un solo tono AZUL, claro → marca (rediseño v3). Nivel 0 = sin
# reservas (gris del sistema). `anfitrion_negocio` usa la misma escala.
RAMPA = ["#F6F8FC", "#DDE6FF", "#B7C7FF", "#8DA5FA", "#5E7DF4", "#3056ED"]

# Color de la insignia de segmento en Clientes (los que tienen token lo usan).
SEG_FONDO = {"vip": "#B25E09", "recurrente": "var(--esmeralda)", "nuevo": "#3056ED",
             "riesgo": "var(--bad-fg)", "moroso": "var(--warn-fg)"}

# ── Calendario semanal (antes `anfitrion._CSS_CAL`, en línea en cada página) ──
_CAL = (
    ""
    ""
    ""
    ""
    ""
    ""
    ""
    ""
    ""
    ""
    # Texto mínimo 12 px: "pagada", "cobrar en cancha" y el precio del turno libre.
    ""
    "@media(max-width:600px){"
    ""
    + ",".join(f".cal-sem[data-dia='{i}'] [data-col='{i}']" for i in range(7)) + "{display:table-cell}}"
)

# ── Menú del modo anfitrión y tarjeta "Cuenta de cobro" (Ingresos) ──
_MENU = (
    ".anf-grupo{display:flex;flex-direction:column;gap:14px}.anf-grupo h2{margin:12px 0 0;font-size:15px;"
    "text-transform:uppercase;letter-spacing:.06em;color:var(--tenue)}.anf-insignia{display:inline-flex!important;min-width:28px;"
    "justify-content:center;font-weight:800}.anf-item:focus-visible{outline:3px solid var(--esmeralda);outline-offset:2px}"
    ".cc-actual{display:flex;gap:12px;align-items:center;flex-wrap:wrap;background:var(--gris);border-radius:14px;padding:12px 14px}"
    ".cc-actual .ico{font-size:22px}.cc-actual>div{flex:1;min-width:200px}.cc-actual small{display:block;color:var(--tenue);font-weight:600;margin-top:2px}"
    ".cc-actual.sin{background:#FFF4E5}#ccForm label{margin-top:12px}"
)

# ── Clases que reemplazan los `style=` repetidos de anfitrion.py ──
_ANF = """
.anf-res-cab{display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.anf-res .anf-res-dia{margin:0;font-weight:700}
.anf-res .anf-res-cancha{margin:2px 0 0;font-weight:700;color:var(--noche)}
.anf-res .anf-res-det{margin:0;font-size:12.5px}
.anf-precio{margin-left:auto;white-space:nowrap}
.anf-flex1{flex:1;min-width:0}

.anf-pag .sub.anf-l2{margin:2px 0 0}
.anf-pag .acciones.anf-acc8{margin-top:8px}.anf-pag .acciones.anf-acc10{margin-top:10px}


.anf-h2-26{margin-top:26px}.anf-h2-28{margin-top:28px}
.anf-h2-26 small{color:var(--tenue);font-size:14px;font-weight:600}
.anf-dia-h{margin:16px 0 8px}

.anf-mt14{margin-top:14px}




.anf-gap8{display:flex;gap:8px;align-items:center;flex-wrap:wrap}


"""

# ── "Tu negocio" (antes `anfitrion_negocio.CSS`, en línea en cada página) ──
_NG = r"""
:where(.anf-ng) .kpis{grid-template-columns:repeat(auto-fill,minmax(min(150px,100%),1fr))}:where(.anf-ng) .kpi{min-width:0}:where(.anf-ng) .kpi b{overflow-wrap:anywhere}
.ng-nav{display:flex;gap:8px;overflow-x:auto;padding:4px 0 10px;margin:8px 0 6px;scrollbar-width:none}.ng-nav::-webkit-scrollbar{display:none}
.ng-nav .chip{flex:none;font-size:13.5px;padding:8px 13px}.ng-nav .chip span{font-size:15px}
.ng-tabs{display:flex;gap:22px;border-bottom:1px solid var(--trazo);margin:6px 0 16px;overflow-x:auto;scrollbar-width:none}
.ng-tabs a{padding:10px 0;font-weight:700;color:var(--tenue);text-decoration:none;border-bottom:3px solid transparent;white-space:nowrap}
.ng-tabs a.sel{color:var(--noche);border-bottom-color:var(--esmeralda)}

.ng-h2{margin-top:28px;font-size:19px}.ng-h2 small{color:var(--tenue);font-size:14px;font-weight:600}




























.mini-b{padding:8px 12px!important;font-size:13px!important}
:where(.anf-ng) .pill.gris{background:var(--gris);color:var(--tenue)}:where(.anf-ng) .pill.bad{background:var(--bad-bg);color:var(--bad-fg)}:where(.anf-ng) .pill.warn{background:var(--warn-bg);color:var(--warn-fg)}:where(.anf-ng) .pill.ok{background:var(--ok-bg);color:var(--ok-fg)}
:where(.anf-ng) .kpi.bad b{color:var(--bad-fg)}:where(.anf-ng) .kpi.ok b{color:var(--esmeralda)}





.ng-av{width:42px;height:42px;border-radius:50%;object-fit:cover;flex:none;display:inline-flex;align-items:center;justify-content:center;background:var(--esmeralda);color:#fff;font-weight:800;font-size:17px}









.ng-debe{margin-top:8px;font-size:12.5px;font-weight:800;color:var(--warn-fg);background:var(--warn-bg);border-radius:999px;padding:4px 10px;display:inline-block}

.ng-ficha{text-align:left}.ng-ficha .fh{display:flex;gap:12px;align-items:center;margin-bottom:12px}.ng-ficha .fh small{display:block;color:var(--tenue)}
.ng-ficha .dts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.ng-ficha .dts div{background:var(--gris);border-radius:12px;padding:8px 10px}
.ng-ficha .dts small{display:block;color:var(--tenue);font-size:12px}.ng-ficha .acc{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
.ng-ficha textarea{width:100%;min-height:70px;border:1px solid var(--trazo);border-radius:12px;padding:10px;font:inherit;box-sizing:border-box}
.ng-ficha .hist{font-size:13px;margin-top:10px}.ng-ficha .hist div{display:flex;justify-content:space-between;gap:8px;padding:6px 0;border-top:1px solid var(--trazo)}
.ng-ficha .nota-l{display:block;font-weight:800;margin:14px 0 6px;text-align:left}















.ng-form label{display:block;font-weight:700;font-size:13px;margin:12px 0 6px;text-align:left}.ng-form select,.ng-form input{width:100%;box-sizing:border-box}
.ng-form .chips{gap:6px}.ng-form .chip{padding:7px 11px;font-size:13px}.ng-form .err{color:var(--bad-fg);font-size:13px;margin-top:8px;text-align:left;min-height:1em}
.ng-cuota{display:flex;gap:8px;align-items:center;justify-content:space-between;padding:8px 0;border-top:1px solid var(--trazo);text-align:left}
.ng-cuota small{display:block;color:var(--tenue)}
.hm{display:grid;grid-template-columns:48px repeat(7,minmax(0,1fr));gap:3px;min-width:0}

.hm-c{height:20px;border-radius:4px;outline:none}.hm-c:hover,.hm-c:focus{box-shadow:0 0 0 2px var(--noche)}



.ng-tip{position:fixed;z-index:9999;pointer-events:none;background:var(--noche);color:#fff;font-size:12.5px;font-weight:700;padding:6px 10px;border-radius:8px;box-shadow:0 4px 14px rgba(0,0,0,.2);max-width:240px;display:none}
"""

# Escalas del mapa de calor y de las insignias de segmento (antes un
# `style='background:…'` por celda).
_ESCALAS = (
    ".hm-c.n0,.hm-ley i.n0{background:var(--gris)}"
    + "".join(f".hm-c.n{i},.hm-ley i.n{i}{{background:{c}}}" for i, c in enumerate(RAMPA) if i)
    + "".join(f".ng-badge.s-{k}{{background:{c}}}" for k, c in SEG_FONDO.items())
)

# ── Pantallas táctiles: todo lo tocable de estas páginas mide ≥ 44 px ──
# (Las celdas del mapa de calor de Ocupación quedan en 20 px: solo muestran un
# tooltip y "Ver como tabla" da la misma información; a 44 px el mapa se
# triplicaría de alto.)
_TACTIL = """
@media (pointer:coarse){
.anf-pag .anf-back,.anf-pag .volver-lnk{display:inline-flex;align-items:center;min-height:44px}
.anf-pag .edit-nav-it,.anf-pag .ng-tabs a,.anf-pag summary{display:flex;align-items:center;min-height:44px}
.anf-pag .ng-tabs a{padding-top:0;padding-bottom:0}

.anf-pag .anf-hero .volver{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px}
.anf-pag button,.anf-pag label.btn,.anf-pag .chk,.anf-pag select,
.anf-pag input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file]):not([type=hidden]){min-height:44px}
.anf-pag .modal-cab .cerrar{width:44px;height:44px;left:10px;top:10px}
.anf-pag .modal-pie .limpiar{min-height:44px}

}
"""

CSS = _CAL + _MENU + _ANF + _NG + _ESCALAS + _TACTIL
