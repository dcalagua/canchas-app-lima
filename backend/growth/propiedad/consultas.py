"""Consultas de SOLO LECTURA de la torre (`/admin#consultas`): canchas y reservas
de la base compartida con el app, para ubicar un caso al atender a un dueño o a
un jugador. Búsqueda parametrizada y páginas de tamaño fijo.
"""

from __future__ import annotations

from db import pg
from paises import pais_de_coordenadas, moneda_de_pais

POR_PAGINA = 25
_MAX_PAGINA = 400  # tope del desplazamiento: nadie pagina 10 000 filas a mano

_ESTADO_CANCHA = {
    "verificada": " AND verificada AND coalesce(dueno,'') <> ''",
    "por_verificar": " AND NOT coalesce(verificada,false)",
    "sin_dueno": " AND coalesce(dueno,'') = ''",
}
_HOY = "to_char(now() AT TIME ZONE 'America/Lima', 'YYYY-MM-DD')"
_ESTADO_RESERVA = {
    "proximas": f" AND r.fecha >= {_HOY}",
    "pasadas": f" AND r.fecha < {_HOY}",
    "por_cobrar": " AND NOT coalesce(r.pagado,false)",
}


def _busca(cols: str) -> str:
    """Contiene el texto, sin distinguir mayúsculas ni tildes. `position` en vez
    de LIKE: un % o _ escrito por el operador es texto, no comodín."""
    def plano(x: str) -> str:
        return f"translate(lower({x}), 'áéíóúüñ', 'aeiouun')"
    return f" AND position({plano('%s')} in {plano(f'concat_ws(chr(32), {cols})')}) > 0"


def _filas(sql: str, orden: str, args: list, pagina: int) -> tuple[list[dict], int]:
    pagina = min(max(1, pagina), _MAX_PAGINA)
    with pg.conexion() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT t.*, count(*) OVER () AS total FROM ({sql}) t {orden} LIMIT %s OFFSET %s",
                    (*args, POR_PAGINA, (pagina - 1) * POR_PAGINA))
        cols = [d[0] for d in cur.description]
        filas = [dict(zip(cols, f)) for f in cur.fetchall()]
    total = int(filas[0]["total"]) if filas else 0
    for f in filas:
        f.pop("total")
        f["pais"] = pais_de_coordenadas(f.pop("lat"), f.pop("lng"))
        f["moneda"] = f["moneda"] or moneda_de_pais(f["pais"])
    return filas, total


def _respuesta(sql: str, orden: str, args: list, pagina: int) -> dict:
    filas, total = _filas(sql, orden, args, pagina)
    return {"filas": filas, "total": total, "por_pagina": POR_PAGINA}


def canchas(q: str = "", estado: str = "", pagina: int = 1) -> dict:
    sql = ("SELECT id, nombre, club, distrito, dueno, deporte, precio_hora::float8 AS precio_hora, moneda, lat, lng, "
           "coalesce(verificada,false) AS verificada FROM pichangol_canchas "
           "WHERE registrada AND NOT coalesce(eliminada,false)" + _ESTADO_CANCHA.get(estado, ""))
    args: list = []
    if q.strip():
        sql += _busca("nombre, club, dueno, distrito, barrio, direccion, id")
        args.append(q.strip())
    return _respuesta(sql, "ORDER BY lower(coalesce(nullif(club,''), nombre)), nombre, id", args, pagina)


def reservas(q: str = "", estado: str = "", pagina: int = 1) -> dict:
    # Sin los apartados web a medio pagar: no son reservas todavía.
    sql = ("SELECT r.id, r.fecha, r.hora_inicio, r.hora_fin, r.jugador, r.usuario, r.precio::float8 AS precio, "
           "r.estado, coalesce(r.pagado,false) AS pagado, r.medio_pago, c.nombre AS cancha, c.club, c.moneda, c.lat, c.lng "
           "FROM pichangol_reservas r LEFT JOIN pichangol_canchas c ON c.id = r.cancha_id "
           "WHERE NOT (coalesce(r.estado,'') = 'nueva' AND NOT coalesce(r.pagado,false) AND left(r.id, 4) = 'web_')"
           + _ESTADO_RESERVA.get(estado, ""))
    args: list = []
    if q.strip():
        sql += _busca("r.id, r.jugador, r.usuario, r.telefono, c.nombre, c.club, c.dueno")
        args.append(q.strip())
    sentido = "ASC" if estado == "proximas" else "DESC"
    return _respuesta(sql, f"ORDER BY fecha {sentido}, hora_inicio {sentido}, id", args, pagina)
