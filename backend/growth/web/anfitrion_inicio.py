"""INICIO del modo anfitrión = tablero (rediseño v3, dic-2026).

Lo primero que se ve al tocar "Modo anfitrión" (`GET /anfitrion`). Arranca
sobre fondo claro (sin franja oscura). Piezas, todas con datos reales:
1. saludo "¡Hola, {nombre}!" + "Abrir calendario" y "+ Publicar cancha"
   (este último solo para el dueño);
2. comprobantes por confirmar, si hay: franja compacta con Ver comprobante /
   Rechazar / Aprobar (los MISMOS endpoints y JS de Pagos por confirmar);
3. 4 cifras con ícono de color semántico: Reservas hoy (azul) · Por confirmar
   (ámbar) · Cobrado hoy (verde) · Ocupación hoy (índigo, con micro-barra);
   misma regla que Caja del día (`anfitrion_negocio.caja_dia`); el cobrado va
   POR MONEDA, nunca se suman soles con dólares;
4. en el primer pantallazo (v4.1): calendario semanal compacto de UNA cancha a
   la izquierda; Pendientes de hoy, Ingresos de los últimos 7 días y Accesos
   rápidos a la derecha;
5. bajo el calendario, las reservas del día en tarjetas (`.anf-res-card`) con
   Registrar cobro / Ver en agenda / Chat.

Recepción (solo encargado) ve agenda y comprobantes, nunca plata. Sin canchas
(una academia, un organizador nuevo) el tablero muestra la bienvenida en dos
columnas: los 3 pasos para publicar y lo que se desbloquea (`_bienvenida`).
"""

from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import quote

from config import MARCA

# (ícono, color) de cada fila de Pendientes y de cada cifra. Colores = clases `.ai-c-*`.
_ICO = {"pagos": ("recibo", "ambar"), "proximas": ("reloj", "azul"), "solicitudes": ("campana", "indigo")}
_ICO_KPI = {"Reservas hoy": ("calendario", "azul"), "Por confirmar": ("recibo", "ambar"), "Cobrado hoy": ("billete", "verde"),
            "Ocupación hoy": ("barras", "indigo")}
# Accesos rápidos: (clave, texto, enlace, ícono). Primero lo de todos los días; la
# segunda línea de cada uno sale del estado real del local (`_estado_accesos`).
ACCESOS = (("caja", "Caja del día", "/anfitrion/caja", "caja"), ("pagos-por-confirmar", "Pagos por confirmar", "/anfitrion/pagos-por-confirmar", "recibo"),
           ("llenar", "Llenar cancha", "/anfitrion/llenar", "etiqueta"), ("bodega", "Mi bodega", "/anfitrion/bodega", "archivo"),
           ("mensajes", "Mensajes", "/mensajes", "chat"), ("mis-canchas", "Mis canchas", "/anfitrion/mis-canchas", "cancha"),
           ("clientes", "Clientes", "/anfitrion/clientes", "comparar"), ("disponibilidad", "Disponibilidad", "/anfitrion/disponibilidad", "calendario"),
           ("academia", "Academia", "/anfitrion/academia", "academias"))
MAX_VOUCHERS = 3    # comprobantes con botones directos en el tablero (el resto, en Pagos por confirmar)
MAX_RESERVAS = 9    # tarjetas de reservas del día (el resto, en la agenda)


def _e(s) -> str:
    from web.ui import e
    return e(s)


def _ic(clave: str, tam: int = 18) -> str:
    from web import iconos
    ico, color = _ICO[clave]
    return f"<span class='ai-ico ai-c-{color}'>{iconos.svg(ico, tam, grueso=2.2)}</span>"


def _monto(v: float, sim: str) -> str:
    return f"{sim} {v:,.0f}".replace(",", " ")


def _kpi(titulo: str, valor: str, enlace: str, href: str, extra: str = "", aria: str = "", atento: bool = False) -> str:
    """Una cifra: ícono en cuadrado de color semántico (decorativo), título,
    valor y enlace (toda la tarjeta lo abre). [atento] = el número pide acción."""
    from web import iconos
    ico, color = _ICO_KPI[titulo]
    return (f"<div class='ai-cifra'><span>{_e(titulo)}</span>"
            f"<b{' class=' + chr(39) + 'atento' + chr(39) if atento else ''}{(' aria-label=' + chr(39) + _e(aria) + chr(39)) if aria else ''}>{valor}</b>{extra}"
            f"<a href='{href}'>{_e(enlace)} ›</a>"
            f"<i class='ai-cifra-ic ai-c-{color}' aria-hidden='true'>{iconos.svg(ico, 20, grueso=2.1)}</i></div>")


def _barra_ocupacion(pct: int) -> str:
    """Micro-barra bajo el porcentaje de ocupación (decorativa: el número ya está escrito)."""
    pct = max(0, min(100, int(pct or 0)))
    return f"<div class='ai-ocu' aria-hidden='true'><i style='width:{max(pct, 2) if pct else 0}%'></i></div>"


def _fila_pend(clave: str, titulo: str, sub: str, href: str) -> str:
    return (f"<a class='ai-pend' href='{href}'>{_ic(clave, 16)}<span class='tx'><b>{_e(titulo)}</b><small>{_e(sub)}</small></span>"
            "<span class='ir' aria-hidden='true'>›</span></a>")


# ── comprobantes por confirmar (mismos endpoints y JS de Pagos por confirmar) ──

def _vouchers(email: str, n: int, canchas: list[dict]) -> str:
    if not n:
        return ""
    from web import iconos
    pagos: list[dict] = []
    try:
        from pagos import cobro_directo as cd
        from web import cobro_directo_web as cdw
        if cd.disponible():
            pagos = cdw.bandeja_operable(email, "en_revision")
    except Exception:  # noqa: BLE001 — el tablero nunca se cae por la bandeja
        pagos = []
    ico = f"<span class='ai-vv-ic'>{iconos.svg('recibo', 22, grueso=2.1)}</span>"
    if not pagos:
        return ("<section class='ai-vvs' aria-label='Pagos por confirmar'><div class='ai-vv'>" + ico
                + f"<div class='ai-vv-tx'><span class='ai-pill warn'>Por confirmar</span><b>Tienes {n} "
                f"{'comprobante' if n == 1 else 'comprobantes'} de pago por revisar</b>"
                "<small>Si no los revisas a tiempo, la reserva se libera sola.</small></div>"
                "<div class='ai-vv-acc'><a class='btn' href='/anfitrion/pagos-por-confirmar'>Revisar comprobantes</a></div></div></section>")
    from web import anfitrion_cobros_club as acc
    por_id = {c["id"]: c for c in canchas}
    turnos = acc._turnos_de(pagos[:MAX_VOUCHERS])
    out = ""
    for p in pagos[:MAX_VOUCHERS]:
        pid = str(p["id"])
        c = por_id.get(p.get("cancha_id")) or {}
        monto = acc._plata(int(p.get("monto_centimos") or 0), str(p.get("moneda") or "PEN"))
        medio_k = str(p.get("medio") or "")
        medio = acc.cd.ETIQUETA_MEDIO.get(medio_k, medio_k).replace(" bancaria", "")
        jugador = (p.get("jugador_nombre") or "").strip() or p.get("jugador_email") or "Jugador"
        dia, rango = turnos.get(pid, ("", ""))
        det = [x for x in (c.get("nombre") or "Cancha", (c.get("club") or "").strip(),
                           f"{dia} {rango}".strip(), f"Operación N.º {p.get('operacion')}" if p.get("operacion") else "") if x]
        out += (f"<div class='ai-vv vv' data-pid='{_e(pid)}'>{ico}"
                f"<div class='ai-vv-tx'><span class='ai-pill warn'>Por confirmar · <span data-vence='{_e(p.get('vence_en'))}'>vence pronto</span></span>"
                f"<b>{_e(jugador)} envió un comprobante{(' de ' + _e(medio)) if medio else ''} por {_e(monto)}</b>"
                f"<small>{_e(' · '.join(det))}</small></div>"
                f"<div class='ai-vv-acc'><button type='button' class='ai-lnk' data-zoom='{_e(pid)}'>Ver comprobante</button>"
                f"<button type='button' class='btn sec' data-rechazar='{_e(pid)}'>Rechazar</button>"
                f"<button type='button' class='btn' data-aprobar='{_e(pid)}' data-monto='{_e(monto)}'>Aprobar pago</button></div></div>")
    resto = len(pagos) - MAX_VOUCHERS
    if resto > 0:
        out += (f"<a class='ai-link ai-vv-mas' href='/anfitrion/pagos-por-confirmar'>Ver {resto} "
                f"{'comprobante' if resto == 1 else 'comprobantes'} más ›</a>")
    cfg = {"motivos": [{"k": k, "n": nom} for k, nom in acc.MOTIVOS_RECHAZO]}
    return (f"<section class='ai-vvs' aria-label='Pagos por confirmar'>{out}</section>"
            f"<script>window.__vv={acc._js(cfg)};</script><script>{acc.JS_VOUCHERS}</script>")


# ── reservas del día ─────────────────────────────────────────────────────────

def _reservas_dia(lista: list[dict], canchas: list[dict], cobrables: set | None = None) -> str:
    """`cobrables` = canchas donde ESTA cuenta puede registrar cobros (`permisos.MARCAR_PAGO`);
    sin permiso la tarjeta no ofrece "Registrar cobro" (el servidor igual lo rechazaría)."""
    from web import anfitrion as a
    from web.anfitrion_negocio import es_bono, total_con_extras
    por_id = {c["id"]: c for c in canchas}
    if not lista:
        cuerpo = ("<div class='ai-res-vacio'><b>Hoy no tienes reservas todavía</b>"
                  "<span>Cuando alguien reserve o registres una reserva manual, aparece aquí.</span></div>")
        chips = ""
    else:
        tarjetas = ""
        for r in lista[:MAX_RESERVAS]:
            c = por_id.get(r.get("cancha_id")) or {}
            sim = r.get("moneda") or (a._moneda_de(c)[0] if c else "S/")
            pagado = bool(r.get("pagado"))
            medio = str(r.get("medio_pago") or "")
            if es_bono(r):
                pill = "<span class='ai-pill ok'>Pagada con bono</span>"
            elif pagado and medio in ("yape", "tarjeta"):
                pill = "<span class='ai-pill ok'>Pagada en línea</span>"
            elif pagado:
                pill = "<span class='ai-pill ok'>Cobrada</span>"
            else:
                pill = "<span class='ai-pill warn'>Cobrar en cancha</span>"
            jugador = (r.get("jugador") or r.get("usuario") or "Jugador").strip()
            lugar = " · ".join(x for x in (c.get("nombre") or "Cancha", (c.get("club") or "").strip()) if x)
            agenda = f"/anfitrion/calendario?cancha={quote(str(r.get('cancha_id') or ''))}"
            wa = a._wa_de(str(r.get("telefono") or ""), a._pais_de(c))
            monto_txt = f"{sim} {round(total_con_extras(r)):,}".replace(",", " ")
            if pagado or (cobrables is not None and r.get("cancha_id") not in cobrables):
                acc1 = f"<a class='btn sec' href='{agenda}'>Ver en agenda</a>"
            else:   # cobro en 1 clic: confirma con pcgConfirmar y actualiza la tarjeta y las cifras sin salir
                acc1 = (f"<button type='button' class='btn' data-cobrar='{_e(r.get('id'))}' data-quien='{_e(jugador)}' "
                        f"data-monto='{_e(monto_txt)}' data-agenda='{_e(agenda)}'>Registrar cobro</button>")
            acc2 = (f"<a class='ai-lnk' href='https://wa.me/{wa}' target='_blank' rel='noopener' aria-label='Chat por WhatsApp con {_e(jugador)}'>Chat</a>"
                    if wa else (f"<a class='ai-lnk' href='{agenda}'>Agenda</a>" if not pagado else ""))
            tarjetas += (f"<article class='anf-res-card' data-pagado='{1 if pagado else 0}'>"
                         f"<div class='anf-res-top'>{pill}<b class='anf-res-precio'>{_e(sim)} {round(total_con_extras(r)):,}</b></div>".replace(",", " ")
                         + f"<b class='anf-res-quien'>{_e(jugador)}</b><small>{_e(lugar)}</small>"
                         f"<small>Hoy · {_e(r.get('hora_inicio'))}–{_e(r.get('hora_fin'))}</small>"
                         f"<div class='anf-res-acc'>{acc1}{acc2}</div></article>")
        resto = len(lista) - MAX_RESERVAS
        cuerpo = (f"<div class='anf-res-grid{' una' if len(lista) == 1 else ''}' id='aiRes'>{tarjetas}</div>"
                  "<p class='ai-res-nada' id='aiResNada' hidden>No hay reservas con ese filtro.</p>"
                  + (f"<a class='ai-link ai-res-mas' id='aiResMas' href='/anfitrion/reservas'>Ver {resto} más en la agenda ›</a>" if resto > 0 else ""))
        # Contadores del día COMPLETO: la grilla solo pinta las primeras MAX_RESERVAS.
        n_pag = sum(1 for r in lista if r.get("pagado"))
        n_todas, n_cob = len(lista), len(lista) - n_pag
        chips = ("<div class='ai-chips' role='group' aria-label='Filtrar reservas de hoy'>"
                 "<button type='button' class='ai-chip sel' data-ai-f='' aria-pressed='true'>Todas <small data-ai-n=''>" + str(n_todas) + "</small></button>"
                 "<button type='button' class='ai-chip' data-ai-f='1' aria-pressed='false'>Pagadas <small data-ai-n='1'>" + str(n_pag) + "</small></button>"
                 "<button type='button' class='ai-chip' data-ai-f='0' aria-pressed='false'>Por cobrar <small data-ai-n='0'>" + str(n_cob) + "</small></button>"
                 "<a class='ai-chip' href='#aiCalT'>Grilla semanal ↑</a></div>")
    return (f"<section class='ai-res' aria-labelledby='aiResT'><h2 id='aiResT'>Tus reservas del día</h2>{chips}{cuerpo}</section>"
            + f"<script>{JS_FILTRO}</script>")


# ── calendario semanal compacto ─────────────────────────────────────────────

def _calendario(c: dict, canchas: list[dict], hoy: date, ahora_min: int, moneda: str = "") -> str:
    """Semana de la cancha `c` (4 días antes de hoy → 2 después, como el
    diseño), con la MISMA regla de turnos que el calendario operativo:
    horario del día por las reglas del club, madrugada = fecha real."""
    from reservas import reglas as _reglas
    from web import datos, horarios
    dias = [hoy + timedelta(days=i) for i in range(-4, 3)]
    isos = [d.isoformat() for d in dias]
    sig = (dias[-1] + timedelta(days=1)).isoformat()
    filas = datos.reservas_de_canchas([c["id"]], isos[0], sig)
    bloq = datos.bloqueos_de([c["id"]], isos + [sig])
    paso = int(c.get("duracion_slot_min") or 60)
    cdias = {d: _reglas.cancha_del_dia(c, d.isoformat()) for d in dias}
    # (fecha real, hora) → (columna, minuto en la línea de tiempo del día base).
    pos: dict[tuple[str, str], tuple[int, int]] = {}
    ini_min, fin_min = 24 * 60, 0
    for i, d in enumerate(dias):
        cd = cdias[d]
        for h in horarios.slots_de(cd):
            fr = horarios.fecha_real(d.isoformat(), cd["hora_apertura"], cd["hora_cierre"], h)
            m = (horarios.hora_en_minutos(h) or 0) + (1440 if fr != d.isoformat() else 0)
            pos[(fr, h)] = (i, m)
            ini_min, fin_min = min(ini_min, m), max(fin_min, m + paso)
    if fin_min <= ini_min:
        ini_min, fin_min = 8 * 60, 22 * 60
    ini_min = (ini_min // 60) * 60
    fin_min = -(-fin_min // 60) * 60
    rango = fin_min - ini_min

    def _pct(m: int) -> float:
        return round((m - ini_min) * 100 / rango, 3)

    bloques: list[list[str]] = [[] for _ in dias]
    hoy_txt: list[tuple[str, str]] = []
    for r in filas:
        h = str(r.get("hora_inicio") or "")
        p = pos.get((str(r.get("fecha") or "")[:10], h))
        if p is None:
            continue
        i, m = p
        fin = horarios.hora_en_minutos(str(r.get("hora_fin") or "")) or 0
        dur = (fin - (horarios.hora_en_minutos(h) or 0)) % 1440 or paso
        pag = bool(r.get("pagado"))
        nombre = (str(r.get("jugador") or r.get("usuario") or "").strip().split(" ") or [""])[0] or "Reserva"
        bloques[i].append(f"<a class='ai-ev{'' if pag else ' ef'}' href='/anfitrion/calendario?cancha={quote(c['id'])}' "
                          f"style='top:{_pct(m)}%;height:calc({max(dur * 100 / rango, 3.2):.3f}% - 2px)' "
                          f"title='{_e(h)} · {_e(nombre)} · {'pagada' if pag else 'cobrar en cancha'}'>{_e(nombre)}</a>")
        if dias[i] == hoy:
            hoy_txt.append((h, nombre))
    for (cid, f, h) in bloq:
        p = pos.get((f, h))
        if cid != c["id"] or p is None:
            continue
        i, m = p
        bloques[i].append(f"<span class='ai-ev bl' style='top:{_pct(m)}%;height:calc({max(paso * 100 / rango, 3.2):.3f}% - 2px)'>Bloqueado</span>")
    cab = ""
    cols = ""
    for i, d in enumerate(dias):
        es_hoy = d == hoy
        txt = f"{horarios.DIAS[d.weekday()]} {d.day}"
        lejos = " ai-lejos" if i < 3 else ""
        cab += f"<div class='ai-cd{' hoy' if es_hoy else ''}{lejos}'>{('<b>' + _e(txt) + '</b>') if es_hoy else _e(txt)}</div>"
        cerr = cdias[d].get("_cerrado")
        linea = ""
        if es_hoy and ini_min <= ahora_min <= fin_min:
            linea = f"<i class='ai-ahora' style='top:{_pct(ahora_min)}%' aria-hidden='true'></i>"
        cols += (f"<div class='ai-col{' hoy' if es_hoy else ''}{lejos}'>"
                 + ("<span class='ai-cerr'>Cerrado</span>" if cerr else "") + "".join(bloques[i]) + linea + "</div>")
    horas = "".join(f"<span style='top:{_pct(m)}%'>{m // 60 % 24:02d}</span>" for m in range(ini_min, fin_min, 120))
    filas_h = rango // 60
    hoy_txt.sort()
    resumen = (f"Hoy en esta cancha: {len(hoy_txt)} {'reserva' if len(hoy_txt) == 1 else 'reservas'}"
               + (" · " + ", ".join(f"{h} {n}" for h, n in hoy_txt[:3]) if hoy_txt else ""))
    opciones = "".join(f"<option value='{_e(x['id'])}'{' selected' if x['id'] == c['id'] else ''}>{_e(x.get('nombre') or 'Cancha')}"
                       + (f" · {_e(x.get('club'))}" if x.get("club") and len({y.get('club') for y in canchas}) > 1 else "")
                       + "</option>" for x in canchas)
    def _rango_de(a: date, b: date) -> str:
        if a.month == b.month:
            return f"{a.day} – {b.day} {horarios.MESES[b.month - 1]}"
        return f"{a.day} {horarios.MESES[a.month - 1]} – {b.day} {horarios.MESES[b.month - 1]}"
    oculto = f"<input type='hidden' name='m' value='{_e(moneda)}'>" if moneda else ""   # conserva la moneda del gráfico
    rango_txt = _rango_de(dias[0], dias[-1])
    rango_mov = _rango_de(dias[3], dias[-1])   # en el celular se ven 4 días
    return (
        "<section class='ai-panel ai-cal' aria-labelledby='aiCalT'>"
        "<div class='ai-cal-cab'><h2 id='aiCalT'>Calendario</h2>"
        f"<form method='get' action='/anfitrion' class='ai-sel'><label class='vh' for='aiCancha'>Cancha</label>"
        f"<select id='aiCancha' name='cancha'>{opciones}</select>{oculto}"
        "<noscript><button type='submit' class='btn sec'>Ver</button></noscript></form>"
        f"<span class='ai-rango'><span class='ai-r-esc'>{_e(rango_txt)}</span><span class='ai-r-mov'>{_e(rango_mov)}</span></span>"
        f"<a class='ai-link' href='/anfitrion/calendario?cancha={quote(c['id'])}'>Abrir calendario ›</a></div>"
        f"<div class='ai-grid-cal'><div></div>{cab}"
        f"<div class='ai-horas' style='height:{filas_h * 30}px'>{horas}</div>"
        f"<div class='ai-cols' style='height:{filas_h * 30}px'>{cols}</div></div>"
        "<div class='ai-cal-pie'><span class='ai-ley'><i class='ok'></i>Pagada</span><span class='ai-ley'><i class='ef'></i>Cobrar en cancha</span>"
        f"<span class='ai-ley'><i class='bl'></i>Bloqueado</span><b>{_e(resumen)}</b></div></section>")


# ── ingresos 7 días ─────────────────────────────────────────────────────────

def _ingresos(filas: list[dict], canchas: list[dict], hoy: date, sim: str, selector: str = "") -> str:
    """Cobrado por día en UNA moneda; [selector] = cambio de moneda (dueño con locales en dos países)."""
    from web import horarios
    from web.anfitrion_negocio import caja_dia
    dias = [hoy - timedelta(days=i) for i in range(6, -1, -1)]
    vals = [caja_dia(filas, d.isoformat(), canchas)["cobrado"] for d in dias]
    tope = max(vals) or 0
    # escala "redonda" para las líneas guía (0 · mitad · tope)
    paso = 1
    for p in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000):
        paso = p
        if p * 4 >= tope:
            break
    techo = max(paso * 4, 1)
    guias = "".join(f"<span style='bottom:{v * 100 / techo:.2f}%'>{v:,}</span>".replace(",", " ") for v in (0, techo // 2, techo))
    barras = ""
    pico = max(vals)
    for d, v in zip(dias, vals):
        etq = "Hoy" if d == hoy else horarios.DIAS[d.weekday()]
        barras += (f"<div class='ai-bar{' hoy' if d == hoy else ''}{' pico' if v and v == pico else ''}' title='{_e(etq)}: {_e(_monto(v, sim))}'>"
                   f"<i style='height:{max(v * 100 / techo, 1.5 if v else 0):.2f}%'></i><small>{_e(etq)}</small></div>")
    total = sum(vals)
    leyenda = "; ".join(f"{'hoy' if d == hoy else horarios.DIAS[d.weekday()]} {_monto(v, sim)}" for d, v in zip(dias, vals))
    return ("<section class='ai-panel ai-ing' aria-labelledby='aiIngT'>"
            f"<div class='ai-ing-cab'><h2 id='aiIngT'>Ingresos <small>(últimos 7 días)</small></h2><b>{_e(_monto(total, sim))}</b></div>{selector}"
            f"<div class='ai-chart' role='img' aria-label='Cobrado por día: {_e(leyenda)}'><div class='ai-guias'>{guias}</div>"
            f"<div class='ai-barras'>{barras}</div></div>"
            "<a class='ai-link' href='/anfitrion/reportes'>Ver reportes ›</a></section>")


# ── página ──────────────────────────────────────────────────────────────────

def _selector_moneda(monedas: list[tuple[str, str]], iso: str, cancha_id: str) -> str:
    if len(monedas) < 2:
        return ""
    from web import vista_anfitrion as va
    cola = f"&cancha={quote(cancha_id)}" if cancha_id else ""
    return ("<div class='ai-mon'>" + va.segmentado([(f"/anfitrion?m={i}{cola}#aiIngT", f"{s} · {i}", i == iso) for i, s in monedas],
                                                   etiqueta="Moneda de los ingresos") + "</div>")


def _estado_accesos(email: str, por_mon: list[tuple], n_vouchers: int, ocupacion: int) -> dict[str, tuple[str, bool]]:
    """{clave: (segunda línea, ¿pide atención?)} con datos ya leídos por el
    tablero; la bodega solo se consulta si el dueño la tiene (Pro)."""
    from web import anfitrion_bodega, bodega_datos
    por_cobrar = [_monto(d["por_cobrar"], sim) for _i, sim, _c, _f, d in por_mon if d["por_cobrar"]]
    out = {"caja": (f"{' + '.join(por_cobrar)} por cobrar", True) if por_cobrar else ("Todo cobrado hoy", False),
           "pagos-por-confirmar": (f"{n_vouchers} por revisar", True) if n_vouchers else ("Nada por revisar", False),
           "llenar": (f"{ocupacion} % ocupada hoy", False)}
    if anfitrion_bodega.pro(email):
        n = sum(1 for p in bodega_datos.pedidos_de_dueno(email) if p["estado"] == "pendiente" and not bodega_datos.expirado(p))
        out["bodega"] = (_plural(n, "pedido por responder", "pedidos por responder"), True) if n else ("Sin pedidos pendientes", False)
    return out


def _bienvenida(email: str) -> str:
    """Anfitrión SIN canchas: a la izquierda los 3 pasos para publicar; a la
    derecha, lo que se desbloquea. "Yape" solo se nombra en Perú."""
    from web import iconos
    from web.jugador_billetera import pais_billetera
    medios = "Yape, tarjeta y efectivo" if pais_billetera(email, [])[0] == "PE" else "QR, tarjeta y efectivo"
    pasos = "".join(f"<li><span><b>{_e(t)}</b><small>{_e(s)}</small></span></li>" for t, s in (
        ("Regístrala", "Con fotos tuyas y la ubicación del local."),
        ("Verifícala", "Confirmamos que eres el dueño."),
        ("Recibe reservas", "Agenda, cobros y reportes desde aquí y desde la app.")))
    caps = "".join(f"<li class='ai-cap'><span class='ai-ico ai-c-{c}'>{iconos.svg(i, 20, grueso=2.1)}</span>"
                   f"<span class='tx'><b>{_e(t)}</b><small>{_e(s)}</small></span></li>" for i, c, t, s in (
        ("calendario", "azul", "Agenda semanal y bloqueos", "Reservas en línea y manuales, sin cruces de horario."),
        ("billete", "verde", "Cobros y caja del día", f"{medios}: lo cobrado y lo pendiente, claro."),
        ("barras", "indigo", "Reportes de ingresos y ocupación", "Tus mejores días, tus horas pico y las que faltan llenar."),
        ("usuarios", "ambar", "Clientes, bonos y academia", "Clientes frecuentes, packs de horas y alumnos con sus cuotas.")))
    return ("<div class='ai-bienv-grid'><section class='ai-panel ai-bienv' aria-labelledby='aiBienvT'>"
            "<h2 id='aiBienvT'>Publica tu primera cancha o academia</h2>"
            f"<p>Con esta cuenta todavía no tienes canchas. En {_e(MARCA)} tu local recibe reservas y pagos en línea.</p>"
            f"<ol class='ai-pasos'>{pasos}</ol>"
            "<div class='ai-bienv-acc'><a class='btn' href='/anfitrion/nueva'>+ Registrar mi cancha</a>"
            "<a class='btn sec' href='/anfitrion/academia'>Tengo una academia</a></div>"
            "<p class='sub'>¿Registraste tu cancha con otro correo? Entra con ese mismo correo de Google.</p></section>"
            "<section class='ai-panel ai-desb' aria-labelledby='aiDesbT'><h2 id='aiDesbT'>Todo lo que desbloqueas al publicar</h2>"
            f"<ul class='ai-caps'>{caps}</ul></section></div>")


def _accesos(solo_encargado: bool, estado: dict[str, tuple[str, bool]] | None = None, con_canchas: bool = True) -> str:
    """Recepción no ve plata ni módulos del dueño; sin canchas se omite lo que
    solo sirve con una agenda andando."""
    from web import iconos, permisos
    fuera = set(permisos.MENU_SOLO_DUENO) | {"bodega"} if solo_encargado else set()
    if not con_canchas:
        fuera |= {"caja", "pagos-por-confirmar", "llenar", "clientes", "disponibilidad"}
    estado = estado or {}

    def uno(k: str, txt: str, href: str, ico: str) -> str:
        sub, atento = estado.get(k, ("", False))
        extra = (f"<small{' class=' + chr(39) + 'ya' + chr(39) if atento else ''}>{_e(sub)}</small>" if sub else "")
        badge = "<i class='ai-acc-n' data-badge-mensajes hidden></i>" if k == "mensajes" else ""
        return (f"<a href='{href}'><span class='ic'>{iconos.svg(ico, 20, grueso=2.1)}</span>"
                f"<span class='tx'>{_e(txt)}{extra}</span>{badge}</a>")
    return (f"<section class='ai-panel ai-acc{'' if con_canchas else ' ancho'}' aria-labelledby='aiAccT'><h2 id='aiAccT'>Accesos rápidos</h2><div class='ai-acc-g'>"
            + "".join(uno(*a) for a in ACCESOS if a[0] not in fuera) + "</div></section>")


def _saludo(nombre: str, sub: str, solo: bool, con_canchas: bool = True) -> str:
    """Arranque del tablero sobre fondo claro: saludo + acciones."""
    acc = ""
    if con_canchas:
        acc = "<a class='btn sec' href='/anfitrion/calendario'>Abrir calendario</a>"
        if not solo:
            acc += "<a class='btn' href='/anfitrion/nueva'>+ Publicar cancha</a>"
    return (f"<header class='ai-saludo'><div><h1>{'¡Hola, ' + _e(nombre) + '!' if nombre else '¡Hola!'}</h1><p>{_e(sub)}</p></div>"
            + (f"<div class='ai-saludo-acc'>{acc}</div>" if acc else "") + "</header>")


def _plural(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def render(ses: dict, enc_html: str, n_vouchers: int, cancha_id: str = "", moneda: str = ""):
    """HTML del tablero (lo llama `anfitrion.pagina_menu`)."""
    from db import pg
    from web import anfitrion as a
    from web import datos, encargados, horarios, permisos, ui
    from web.anfitrion_negocio import _monedas, caja_dia, reservas_dueno
    email = ses["email"]
    nombre = (ses.get("nombre") or "").split(" ")[0]
    solo = permisos.es_solo_encargado(email)
    canchas = permisos.canchas_para(email, permisos.VER_AGENDA) if solo else datos.canchas_de_dueno(email)
    invit = encargados.invitaciones_de(email) if encargados.disponible() else []
    enc = f"<div class='ai-enc' id='invitaciones'>{enc_html}</div>" if enc_html else ""
    try:
        pg.memo_guardar(("anf_pend", email), int(n_vouchers or 0))   # la barra reusa el contador (sin otra consulta)
    except Exception:  # noqa: BLE001
        pass
    if not canchas:
        cuerpo = (_saludo(nombre, "Publica tu cancha o academia y recibe reservas y alumnos.", solo, con_canchas=False) + enc
                  + _bienvenida(email) + _accesos(solo, con_canchas=False))
        return ui.shell("Modo anfitrión", f"<div class='ai'>{cuerpo}</div>", sesion=ses, ancho=True,
                        titulo_tab=f"Modo anfitrión · {MARCA}")
    ahora = horarios.ahora_local(a._pais_de(canchas[0]))
    hoy = ahora.date()
    ids = [c["id"] for c in canchas]
    filas = reservas_dueno(ids, (hoy - timedelta(days=6)).isoformat(), hoy.isoformat())
    total_hoy = caja_dia(filas, hoy.isoformat(), canchas)
    # Cobrado POR MONEDA (un dueño con locales en dos países ve cada una por separado).
    monedas = _monedas(canchas)
    por_mon = []
    for iso, sim in monedas:
        sub = [c for c in canchas if a._moneda_de(c)[1] == iso]
        sub_ids = {c["id"] for c in sub}
        f_sub = [r for r in filas if r.get("cancha_id") in sub_ids]
        por_mon.append((iso, sim, sub, f_sub, caja_dia(f_sub, hoy.isoformat(), sub)))
    _iso0, sim0, _can0, _fil0, dia0 = por_mon[0]
    extra_mon = "".join(f"<small>+ {_e(_monto(d['cobrado'], s))}</small>" for _i, s, _c, _f, d in por_mon[1:] if d["cobrado"])
    kpis = (_kpi("Reservas hoy", str(total_hoy["reservas"]), "Ver calendario", "/anfitrion/calendario")
            + _kpi("Por confirmar", str(n_vouchers), "Revisar", "/anfitrion/pagos-por-confirmar",
                   aria=f"{n_vouchers} por revisar", atento=bool(n_vouchers)))
    if not solo:
        kpis += (_kpi("Cobrado hoy", _e(_monto(dia0["cobrado"], sim0)), "Caja del día", "/anfitrion/caja", extra_mon)
                 + _kpi("Ocupación hoy", f"{total_hoy['ocupacion']} %", "Ver reportes", "/anfitrion/ocupacion",
                        _barra_ocupacion(total_hoy["ocupacion"])))
    # Pendientes de hoy
    ahora_hhmm = f"{ahora.hour:02d}:{ahora.minute:02d}"
    nombres = {c["id"]: c.get("nombre") or "Cancha" for c in canchas}
    prox = sorted((r for r in total_hoy["lista"] if r["hora_inicio"] >= ahora_hhmm), key=lambda r: r["hora_inicio"])
    prox_txt = (", ".join(f"{r['hora_inicio']} {(r['jugador'] or 'Reserva').split(' ')[0]} · {nombres.get(r['cancha_id'], '')}" for r in prox[:2])
                if prox else "No hay más reservas hoy")
    en_verif = [c for c in canchas if not c.get("verificada") and permisos.es_dueno_de(email, c)]
    sol = []
    if invit:
        sol.append(f"{len(invit)} {'invitación' if len(invit) == 1 else 'invitaciones'} de encargado")
    if en_verif:
        sol.append(f"{len(en_verif)} {'cancha' if len(en_verif) == 1 else 'canchas'} en verificación")
    sol_href = "#invitaciones" if invit else (f"/anfitrion/verificacion/{quote(en_verif[0]['id'])}" if en_verif else "/anfitrion/mis-canchas")
    pend = ("<section class='ai-panel ai-pends' aria-labelledby='aiPendT'><div class='ai-p-cab'><h2 id='aiPendT'>Pendientes de hoy</h2>"
            "<a class='ai-link' href='/anfitrion/mis-canchas'>Ver todos ›</a></div>"
            + _fila_pend("pagos", "Pagos por confirmar",
                         f"{n_vouchers} {'comprobante' if n_vouchers == 1 else 'comprobantes'} por revisar" if n_vouchers else "Nada por revisar",
                         "/anfitrion/pagos-por-confirmar")
            + _fila_pend("proximas", "Próximas reservas", prox_txt, "/anfitrion/mis-canchas")
            + _fila_pend("solicitudes", "Solicitudes nuevas", " · ".join(sol) if sol else "Sin solicitudes nuevas", sol_href)
            + "</section>")
    c_sel = next((c for c in canchas if c["id"] == cancha_id), canchas[0])
    cal = _calendario(c_sel, canchas, hoy, ahora.hour * 60 + ahora.minute, moneda)
    if solo:
        ingresos, estado = "", {"pagos-por-confirmar": (f"{n_vouchers} por revisar", True)} if n_vouchers else {}
    else:
        iso_g, sim_g, can_g, fil_g, _d = next((x for x in por_mon if x[0] == (moneda or "").upper()), por_mon[0])
        ingresos = _ingresos(fil_g, can_g, hoy, sim_g, _selector_moneda(monedas, iso_g, cancha_id))
        estado = _estado_accesos(email, por_mon, int(n_vouchers or 0), total_hoy["ocupacion"])
    lateral = pend + ingresos + _accesos(solo, estado)
    n_loc = len({(c.get("club") or c.get("nombre") or "").strip().lower() for c in canchas})
    sub_txt = f"Resumen de hoy en {_plural(n_loc, 'local', 'locales')} y {_plural(len(canchas), 'cancha', 'canchas')}."
    reservas = _reservas_dia(total_hoy["lista"], canchas, {c["id"] for c in permisos.canchas_para(email, permisos.MARCAR_PAGO)})
    # El calendario y los pendientes van ANTES que las tarjetas del día: son el primer pantallazo.
    cuerpo = (_saludo(nombre, sub_txt, solo) + enc + _vouchers(email, int(n_vouchers or 0), canchas)
              + f"<div class='ai-cifras'>{kpis}</div>"
              + f"<div class='ai-grid'><div class='ai-izq'>{cal}{reservas}</div><div class='ai-der'>{lateral}</div></div>")
    return ui.shell("Modo anfitrión", f"<div class='ai'>{cuerpo}</div>", sesion=ses, ancho=True,
                    titulo_tab=f"Modo anfitrión · {MARCA}")


JS_FILTRO = r"""
(function(){
  var selC = document.getElementById('aiCancha'); if(selC) selC.addEventListener('change', function(){ selC.form.submit(); });
})();
(function(){
  var g = document.getElementById('aiRes'); if(!g) return;
  var nada = document.getElementById('aiResNada'), filtro = '';
  function tarjetas(){ return Array.prototype.slice.call(g.querySelectorAll('.anf-res-card')); }
  // Totales del día (los pinta el servidor): al cobrar, una reserva pasa de "Por cobrar" a "Pagadas".
  var total = {}, mas = document.getElementById('aiResMas');
  document.querySelectorAll('[data-ai-n]').forEach(function(x){ total[x.getAttribute('data-ai-n')] = parseInt(x.textContent, 10) || 0; });
  function cobrada(){ total['0']--; total['1']++;
    document.querySelectorAll('[data-ai-n]').forEach(function(x){ x.textContent = total[x.getAttribute('data-ai-n')]; }); }
  function aplicar(){ var n = 0;
    tarjetas().forEach(function(c){ var ver = filtro === '' || c.getAttribute('data-pagado') === filtro; c.hidden = !ver; if(ver) n++; });
    var resto = total[filtro] - n;   // las que no entraron en la grilla
    if(mas){ mas.hidden = resto <= 0; mas.textContent = 'Ver ' + resto + ' más en la agenda ›'; }
    if(nada) nada.hidden = n > 0 || resto > 0; }
  document.addEventListener('click', function(ev){
    var b = ev.target.closest('button[data-ai-f]'); if(!b) return;
    filtro = b.getAttribute('data-ai-f');
    document.querySelectorAll('button[data-ai-f]').forEach(function(x){ var on = x === b; x.classList.toggle('sel', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    aplicar();
  });
  // Las cifras de arriba se vuelven a pedir al servidor: él decide qué puede ver esta cuenta.
  function refrescarCifras(){
    fetch(location.pathname + location.search, {headers: {'Accept': 'text/html'}}).then(function(r){ return r.ok ? r.text() : ''; }).then(function(t){
      if(!t) return; var nl = document.querySelector('.ai-der [data-badge-mensajes]'), d = new DOMParser().parseFromString(t, 'text/html');
      ['.ai-cifras', '.ai-der'].forEach(function(sel){ var n = d.querySelector(sel), v = document.querySelector(sel); if(n && v) v.innerHTML = n.innerHTML; });
      var b = document.querySelector('.ai-der [data-badge-mensajes]'); if(b && nl){ b.textContent = nl.textContent; b.hidden = nl.hidden; }
    }).catch(function(){});
  }
  // Registrar cobro en 1 clic, sin salir del tablero.
  document.addEventListener('click', function(ev){
    var b = ev.target.closest('button[data-cobrar]'); if(!b || b.disabled) return;
    var d = b.dataset;
    pcgConfirmar({titulo: '¿Registrar el cobro?', icono: 'billete', confirmar: 'Registrar cobro', cancelar: 'Todavía no',
                  mensaje: 'Marcas como cobrada la reserva de ' + d.quien + ' por ' + d.monto + '.'}).then(function(ok){
      if(!ok || !pcgOcupado(b, true)) return;
      var txt = b.textContent; b.textContent = 'Guardando…';
      fetch('/anfitrion/reserva/' + encodeURIComponent(d.cobrar) + '/pagado', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({pagado: true})})
        .then(function(r){ return r.json().catch(function(){ return {}; }); }).then(function(j){
          if(!j.ok){ pcgOcupado(b, false); b.textContent = txt;
            pcgAvisar({titulo: 'No se pudo registrar', icono: 'alerta', mensaje: j.error === 'sin_permiso' ? 'Tu cuenta no puede registrar cobros de esta cancha.' : (j.error === 'sesion_requerida' ? 'Tu sesión venció. Vuelve a entrar.' : (j.error || 'Inténtalo de nuevo.'))}); return; }
          var c = b.closest('.anf-res-card'); c.setAttribute('data-pagado', '1');
          var p = c.querySelector('.ai-pill'); if(p){ p.className = 'ai-pill ok'; p.textContent = 'Cobrada'; }
          var a = document.createElement('a'); a.className = 'btn sec'; a.href = d.agenda; a.textContent = 'Ver en agenda'; b.replaceWith(a);
          cobrada(); aplicar(); refrescarCifras(); a.focus({preventScroll: true});
          if(window.pcgToast) pcgToast('Cobro registrado');
        }).catch(function(){ pcgOcupado(b, false); b.textContent = txt; pcgAvisar({titulo: 'Sin conexión', icono: 'alerta', mensaje: 'No se pudo registrar. Revisa tu conexión.'}); });
    });
  });
})();
"""


CSS = r"""
/* ═════════ MODO ANFITRIÓN · inicio = tablero v3 (fondo claro, sin franja oscura) ═════════ */
.ai{position:relative;padding:22px 0 48px;color:#1B2140}
.ai h2{font-size:20px;margin:0;color:#1B2140;font-weight:800;letter-spacing:-.015em}
.ai-saludo{display:flex;justify-content:space-between;align-items:flex-end;gap:12px 16px;flex-wrap:wrap;margin-bottom:18px}
.ai-saludo h1{font-size:30px;line-height:1.15;font-weight:800;letter-spacing:-.025em;margin:0;color:#1B2140}
.ai-saludo p{margin:4px 0 0;color:#5A6278;font-size:15px}
.ai-saludo-acc{display:flex;gap:10px;flex-wrap:wrap}
.ai-saludo-acc .btn{width:auto;min-height:44px;padding-top:10px;padding-bottom:10px}
.ai-enc{margin-bottom:20px}
.ai-pill{display:inline-flex;align-items:center;gap:4px;align-self:flex-start;border-radius:999px;padding:4px 10px;font-size:12.5px;font-weight:700;line-height:1.3;background:#F6F8FC;color:#5A6278}
.ai-chip small{font-weight:700;color:#5A6278;margin-left:2px;font-variant-numeric:tabular-nums}.ai-chip small:empty{display:none}
.ai-pill.ok{background:#EAF7EF;color:#16804A}.ai-pill.warn{background:#FFF4E5;color:#9A4F08}
.ai-pill .tarde{color:#C13515}
.ai-lnk{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 12px;border:0;background:transparent;font:inherit;font-size:14.5px;font-weight:700;color:#1B2140;text-decoration:none;cursor:pointer;border-radius:10px;white-space:nowrap}
.ai-lnk:hover{background:#F6F8FC;color:#2442C4}
.ai-link{color:#2442C4;font-weight:700;font-size:14px;text-decoration:none;white-space:nowrap}
.ai-link:hover{text-decoration:underline}
/* comprobantes por confirmar */
.ai-vvs{display:flex;flex-direction:column;gap:10px;margin-bottom:16px}
.ai-vv{display:flex;align-items:center;gap:8px 16px;flex-wrap:wrap;background:#fff;border:1px solid #CFD7EC;border-left:4px solid #D97706;border-radius:16px;padding:10px 18px;box-shadow:0 1px 3px rgba(27,33,64,.05),0 6px 16px rgba(27,33,64,.04)}
.ai-vv-ic{width:40px;height:40px;border-radius:12px;background:#D97706;color:#fff;display:inline-flex;align-items:center;justify-content:center;flex:none}
.ai-vv-tx{flex:1 1 280px;min-width:0;display:flex;flex-wrap:wrap;align-items:center;gap:3px 10px}
.ai-vv-tx .ai-pill{order:1;align-self:center}.ai-vv-tx small{order:2;flex:1 0 100%}
.ai-vv-tx b{font-size:16px;font-weight:700;line-height:1.3;overflow-wrap:anywhere}
.ai-vv-tx small{font-size:13.5px;color:#5A6278;overflow-wrap:anywhere}
.ai-vv-acc{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.ai-vv-acc .btn{width:auto;min-height:44px;padding-left:20px;padding-right:20px}
.ai-vv-mas{align-self:flex-start}
/* cifras */
.ai-cifras{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:16px;margin-bottom:20px}
.ai-cifra{position:relative;background:#fff;border:1px solid #E5E9F5;border-radius:18px;padding:14px 18px;display:grid;grid-template-columns:44px minmax(0,1fr) auto;grid-template-rows:auto auto;grid-auto-rows:auto;align-items:center;column-gap:14px;row-gap:2px;min-width:0;box-shadow:0 1px 3px rgba(27,33,64,.05),0 6px 16px rgba(27,33,64,.04);transition:box-shadow .16s,border-color .16s}
.ai-cifra:hover{border-color:#93AEFF;box-shadow:0 2px 4px rgba(27,33,64,.06),0 10px 24px rgba(48,86,237,.10)}
.ai-cifra-ic{grid-column:1;grid-row:1 / span 2;width:44px;height:44px;border-radius:12px;display:inline-flex;align-items:center;justify-content:center;font-style:normal}
.ai-c-azul{background:#3056ED;color:#fff}.ai-c-ambar{background:#D97706;color:#fff}.ai-c-verde{background:#16804A;color:#fff}.ai-c-indigo{background:#4F46E5;color:#fff}
.ai-cifra>b.atento{color:#B45309}
.ai-ocu{grid-column:2 / -1;height:4px;border-radius:999px;background:#E5E9F5;overflow:hidden;margin-top:4px}
.ai-ocu i{display:block;height:100%;border-radius:999px;background:#4F46E5}
.ai-cifra>span{grid-column:2 / -1;grid-row:1;font-size:13.5px;font-weight:700;color:#5A6278}
.ai-cifra>b{grid-column:2;grid-row:2;font-size:28px;font-weight:800;letter-spacing:-.025em;line-height:1.15;color:#1B2140;overflow-wrap:anywhere}
.ai-cifra>small{grid-column:2 / -1;font-size:13px;color:#5A6278;font-weight:600}
.ai-cifra>a{grid-column:3;grid-row:2;font-weight:700;font-size:13.5px;color:#2442C4;text-decoration:none;min-height:32px;display:inline-flex;align-items:center;white-space:nowrap}
.ai-cifra>a::after{content:"";position:absolute;inset:0;border-radius:18px}
.ai-cifra>a:focus-visible{outline:0}.ai-cifra>a:focus-visible::after{outline:2px solid #3056ED;outline-offset:2px}
.ai-cifra>a:hover{text-decoration:underline}
/* reservas del día */
.ai-res{min-width:0}
.ai-chips{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 16px}
.ai-chip{display:inline-flex;align-items:center;min-height:40px;padding:0 16px;border-radius:999px;border:1px solid #CFD7EC;background:#fff;color:#1B2140;font:inherit;font-size:14px;font-weight:600;text-decoration:none;cursor:pointer;white-space:nowrap}
.ai-chip:hover{border-color:#3056ED;color:#2442C4}
.ai-chip.sel{background:#3056ED;border-color:#3056ED;color:#fff}.ai-chip.sel small{color:#fff}
.anf-res-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(270px,100%),1fr));gap:16px}
.anf-res-grid.una{grid-template-columns:minmax(0,420px)}
.anf-res-card{background:#fff;border:1px solid #E5E9F5;border-radius:18px;padding:18px 20px;display:flex;flex-direction:column;gap:4px;min-width:0;font-size:14px;box-shadow:0 1px 2px rgba(27,33,64,.04),0 4px 14px rgba(27,33,64,.04)}
.anf-res-card[hidden]{display:none}
.anf-res-top{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;margin-bottom:6px}
.anf-res-precio{font-size:16px;font-weight:800;color:#1B2140;white-space:nowrap}
.anf-res-quien{font-size:16px;font-weight:700;color:#1B2140;overflow-wrap:anywhere}
.anf-res-card small{font-size:14px;color:#5A6278;overflow-wrap:anywhere}
.anf-res-acc{display:flex;align-items:center;gap:8px;margin-top:auto;padding-top:12px}
.anf-res-acc::before{content:"";display:none}
.anf-res-card .anf-res-acc{border-top:1px solid #E5E9F5;margin-top:12px}
.anf-res-acc .btn{flex:1;width:auto;min-height:44px;padding:0 14px;font-size:14.5px}
.ai-res-vacio{background:#fff;border:1px dashed #CFD7EC;border-radius:18px;padding:26px 20px;margin-top:14px;display:flex;flex-direction:column;gap:4px;text-align:center}
.ai-res-vacio b{font-size:16px}.ai-res-vacio span,.ai-res-nada{color:#5A6278;font-size:14px}
.ai-res-mas{display:inline-block;margin-top:14px}
/* calendario + lateral */
.ai-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,370px);gap:20px;align-items:start}
.ai-izq{display:flex;flex-direction:column;gap:24px;min-width:0}
.ai-der{display:flex;flex-direction:column;gap:16px;min-width:0}
.ai-panel{background:#fff;border-radius:18px;border:1px solid #E5E9F5;padding:18px 22px;min-width:0}
.ai-panel h2{font-size:18px}
.ai-ico{width:36px;height:36px;border-radius:10px;display:inline-flex;align-items:center;justify-content:center;flex:none}
.ai-cal-cab{display:flex;align-items:center;gap:10px 14px;flex-wrap:wrap;margin-bottom:8px}
.ai-cal-cab h2{scroll-margin-top:140px}
.ai-cal-cab .ai-link{margin-left:auto}
.ai-sel select{background:#F3F5FF;border:1px solid #E3E8FF;border-radius:10px;font:inherit;font-weight:700;font-size:15px;color:#1B2140;padding:9px 36px 9px 14px;min-height:42px;max-width:300px;width:auto}
.ai-sel{margin:0}.ai-sel label.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.ai-rango{color:#5A6278;font-weight:600;font-size:15px}
.ai-r-mov{display:none}
.ai-grid-cal{display:grid;grid-template-columns:34px repeat(7,minmax(0,1fr));column-gap:0}
.ai-cd{text-align:center;font-size:14px;color:#5A6278;padding:6px 2px 10px;border-bottom:1px solid #E5E9F5;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ai-cd.hoy b{display:inline-block;background:#3056ED;color:#fff;border-radius:999px;padding:3px 12px;font-weight:700}
.ai-horas{position:relative}
.ai-horas span{position:absolute;left:0;font-size:12px;color:#5A6278;transform:translateY(-1px)}
.ai-cols{grid-column:2 / -1;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));background:repeating-linear-gradient(to bottom,#E5E9F5 0 1px,transparent 1px 30px)}
.ai-col{position:relative;border-left:1px solid #E5E9F5;min-width:0}
.ai-col.hoy{background:rgba(48,86,237,.05)}
.ai-ev{position:absolute;left:3px;right:3px;background:#EAF7EF;color:#16804A;border-left:3px solid #16804A;border-radius:4px;font-size:12px;font-weight:700;padding:2px 6px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;text-decoration:none;line-height:1.3;min-height:18px}
.ai-ev.ef{background:#FFF4E5;color:#9A4F08;border-left-color:#9A4F08}
.ai-ev.bl{background:#F6F8FC;color:#5A6278;font-weight:600;border:1px solid #E5E9F5;border-left:3px solid #CFD7EC}
.ai-ev:hover{filter:brightness(.97)}
.ai-cerr{position:absolute;inset:6px 3px;display:flex;align-items:center;justify-content:center;background:#F6F8FC;border:1px dashed #CFD7EC;border-radius:8px;font-size:13px;font-weight:700;color:#5A6278}
.ai-ahora{position:absolute;left:0;right:0;height:2px;background:#C13515;z-index:2}
.ai-ahora:before{content:"";position:absolute;left:-4px;top:-3px;width:8px;height:8px;border-radius:50%;background:#C13515}
.ai-cal-pie{display:flex;align-items:center;gap:18px;flex-wrap:wrap;margin-top:14px;font-size:14px;color:#5A6278}
.ai-cal-pie b{margin-left:auto;color:#1B2140;font-size:14px}
.ai-ley{display:inline-flex;align-items:center;gap:6px}
.ai-ley i{width:10px;height:10px;border-radius:50%;background:#16804A;display:inline-block}
.ai-ley i.ef{background:#9A4F08}.ai-ley i.bl{background:#CFD7EC}
/* pendientes */
.ai-p-cab{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.ai-pend{display:flex;align-items:center;gap:12px;padding:10px 0;text-decoration:none;color:#1B2140;border-bottom:1px solid #E5E9F5;min-height:44px}
.ai-pend:last-child{border-bottom:0}
.ai-pend .tx{flex:1;min-width:0;display:flex;flex-direction:column}
.ai-pend .tx b{font-size:15px}.ai-pend .tx small{font-size:13px;color:#5A6278;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ai-pend .ir{color:#5A6278;font-size:20px}
.ai-pend:hover .tx b{color:#2442C4}
/* ingresos: barras azul suave; el día pico y HOY en azul de marca */
.ai-ing-cab{display:flex;justify-content:space-between;align-items:baseline;gap:10px;margin-bottom:12px}
.ai-ing-cab small{font-weight:500;font-size:13px;color:#5A6278}
.ai-ing-cab b{font-size:20px;font-weight:800;letter-spacing:-.02em;color:#3056ED;white-space:nowrap}
.ai-chart{position:relative;height:140px;padding-left:40px;margin-bottom:10px}
.ai-guias{position:absolute;left:0;right:0;top:0;bottom:22px}
.ai-guias span{position:absolute;left:0;right:0;border-top:1px solid #E5E9F5;font-size:12px;color:#5A6278;line-height:0;padding-top:0;text-indent:0}
.ai-barras{position:absolute;left:40px;right:0;top:0;bottom:0;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px}
.ai-bar{display:flex;flex-direction:column;justify-content:flex-end;align-items:center;min-width:0}
.ai-bar i{display:block;width:100%;max-width:30px;background:#93AEFF;border-radius:8px 8px 0 0;margin-bottom:6px}
.ai-bar.hoy i,.ai-bar.pico i{background:#3056ED}
.ai-bar small{font-size:12px;color:#5A6278;height:16px;line-height:16px}
.ai-bar.hoy small{color:#2442C4;font-weight:700}
.ai-ing .ai-link{display:inline-block;margin-top:4px}
/* accesos */
.ai-acc-g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:14px}
.ai-acc-g a{display:flex;align-items:center;gap:10px;font-size:14px;font-weight:700;color:#1B2140;text-decoration:none;background:#F6F8FC;border:1px solid #E5E9F5;border-radius:12px;padding:8px;min-height:52px;min-width:0}
.ai-acc-g .tx{flex:1;width:auto;height:auto;min-width:0;display:flex;flex-direction:column;line-height:1.25}
.ai-acc-g .tx small{font-size:12.5px;font-weight:600;color:#5A6278}.ai-acc-g .tx small.ya{color:#9A4F08;font-weight:700}
.ai-acc-g a:last-child:nth-child(odd){grid-column:1/-1}
.ai-acc-n{font-style:normal;background:#3056ED;color:#fff;border-radius:999px;min-width:22px;height:22px;padding:0 6px;display:inline-flex;align-items:center;justify-content:center;font-size:12px;font-weight:700}.ai-acc-n[hidden]{display:none}
.ai-mon{margin:0 0 12px}
.ai-acc-g .ic{width:36px;height:36px;border-radius:10px;background:#E3E8FF;color:#2442C4;display:flex;align-items:center;justify-content:center;flex:none}
.ai-acc-g a:hover{border-color:#CFD7EC;background:#F3F5FF;color:#2442C4}
/* sin canchas */
.ai-bienv-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin-bottom:20px}
.ai-bienv,.ai-desb{padding:26px 28px}.ai-bienv{border-top:4px solid #3056ED!important;display:flex;flex-direction:column}
.ai-bienv h2,.ai-desb h2{font-size:21px;line-height:1.25}
.ai-bienv p{color:#5A6278;margin:8px 0 0;font-size:15px}.ai-bienv p.sub{font-size:13.5px}
.ai-pasos{list-style:none;counter-reset:paso;margin:20px 0 22px;padding:0;display:flex;flex-direction:column;gap:16px}
.ai-pasos li{counter-increment:paso;display:flex;align-items:center;gap:14px}
.ai-pasos li::before{content:counter(paso);flex:none;width:36px;height:36px;border-radius:50%;background:#3056ED;color:#fff;font-weight:800;font-size:16px;display:inline-flex;align-items:center;justify-content:center}
.ai-pasos b,.ai-cap b{display:block;font-size:15.5px;line-height:1.3}.ai-pasos small,.ai-cap small{display:block;font-size:13.5px;color:#5A6278;line-height:1.4;margin-top:1px}
.ai-bienv-acc{display:flex;gap:10px;flex-wrap:wrap;margin:auto 0 6px}.ai-bienv-acc .btn{width:auto;min-height:46px}
.ai-caps{list-style:none;margin:18px 0 0;padding:0;display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
.ai-cap{display:flex;align-items:center;gap:14px;background:#F6F8FC;border:1px solid #E5E9F5;border-radius:14px;padding:14px 16px;min-width:0}
.ai-cap .ai-ico{width:42px;height:42px;border-radius:12px}.ai-cap .tx{min-width:0}
.ai-acc.ancho .ai-acc-g{grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr))}.ai-acc.ancho .ai-acc-g a:last-child{grid-column:auto}
@media(min-width:1001px) and (max-width:1280px){.ai-cifra{grid-template-columns:44px minmax(0,1fr)}.ai-cifra>a{grid-column:2;grid-row:auto}}
@media(max-width:1000px){.ai-cifras{grid-template-columns:repeat(2,minmax(0,1fr))}.ai-grid{grid-template-columns:minmax(0,1fr)}}
@media(max-width:860px){.ai-bienv-grid{grid-template-columns:minmax(0,1fr)}}
@media(max-width:600px){
  .ai{padding-top:18px}
  .ai-saludo h1{font-size:26px}
  .ai-saludo-acc{width:100%}
  .ai-vv{padding:14px;gap:10px 12px;align-items:flex-start}.ai-vv-tx{flex-basis:calc(100% - 64px)}.ai-vv-tx b{font-size:16px}
  .ai-vv-acc{width:100%}.ai-vv-acc .btn{flex:1}.ai-vv-acc .ai-lnk{flex:1 0 100%;order:1}
  .ai-cifras{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
  .ai-cifra{padding:12px;grid-template-columns:34px minmax(0,1fr);column-gap:10px;grid-template-rows:auto auto}
  .ai-cifra-ic{grid-row:1;width:34px;height:34px;border-radius:10px}.ai-cifra-ic svg{width:17px;height:17px}
  .ai-cifra>span{line-height:1.2}.ai-cifra>b{font-size:23px}.ai-cifra>b,.ai-cifra>a,.ai-cifra>small,.ai-ocu{grid-column:1 / -1}.ai-cifra>a{grid-row:auto}
  .ai-bienv,.ai-desb{padding:20px 16px}.ai-bienv-acc .btn{flex:1 1 100%}
  .ai-panel{padding:16px}
  /* celular: 4 días (ayer, hoy y los 2 siguientes); la semana entera está en "Abrir calendario" */
  .ai-grid-cal{grid-template-columns:28px repeat(4,minmax(0,1fr))}
  .ai-cols{grid-template-columns:repeat(4,minmax(0,1fr))}
  .ai-lejos,.ai-r-esc{display:none}.ai-r-mov{display:inline}
  .ai-cd{font-size:13px}.ai-cd.hoy b{padding:2px 10px}
  /* turnos seguidos: filo de color + 2 px entre bloques, para que no se lean como uno solo */
  .ai-ev{padding:3px 2px 1px 4px;left:1px;right:1px;letter-spacing:-.01em}
  .ai-cal-cab .ai-link{margin-left:0}
}
"""
