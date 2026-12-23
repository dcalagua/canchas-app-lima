"""Piezas de presentación comunes de las páginas del jugador (rediseño v3, ola 4).

`ic("billetera")` = ícono de línea de `web/iconos.py` alineado con el texto
(clase `jg-ic`, estilos en `web/estilos_v3_jugador.py`). Reemplaza a los emoji
del sistema en títulos, menús, tarjetas, vacíos y botones. Los emoji que viajan
en textos de WhatsApp, push o correo NO pasan por aquí.
"""

from __future__ import annotations

from web import iconos

# Deporte (clave en minúsculas) → ícono de línea.
_DEPORTE = {"tenis": "tenis", "padel": "padel", "pádel": "padel", "futbol": "futbol", "fútbol": "futbol",
            "futsal": "futsal", "pickleball": "pickleball", "voley": "voley", "vóley": "voley",
            "basquet": "basquet", "básquet": "basquet", "natacion": "natacion", "natación": "natacion",
            "fronton": "tenis", "frontón": "tenis"}


def ic(nombre: str, tam: int = 18, clase: str = "") -> str:
    """Ícono de línea en línea con el texto (vacío si la clave no existe)."""
    return iconos.svg(nombre, tam, clase=("ic-l jg-ic " + clase).strip())


def ic_deporte(deporte: str, tam: int = 18, respaldo: str = "medalla") -> str:
    """Ícono del deporte (o `respaldo` si no lo conocemos)."""
    return ic(_DEPORTE.get((deporte or "").strip().lower(), respaldo), tam)


def burbuja(nombre: str, tam: int = 30, clase: str = "") -> str:
    """Ícono dentro de un círculo suave: cabeza de los estados vacíos."""
    return f"<span class='{('jg-burb ' + clase).strip()}' aria-hidden='true'>{iconos.svg(nombre, tam)}</span>"
