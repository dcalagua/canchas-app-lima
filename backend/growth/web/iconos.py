"""Íconos de línea del rediseño azul (nov-2026, PDF del diseñador).

SVG en línea, 24×24, trazo 2 y `currentColor`: toman el color del texto que los
rodea (azul en las pastillas de deporte y el buscador, blanco en las franjas
azules). Reemplazan a los emoji en la cabecera y en las secciones de la
portada; los emoji siguen donde el diseño no dice nada (menús, avisos).

Uso: `iconos.svg("futbol")` o `iconos.svg("tenis", 20, clase="ico")`. Una
clave desconocida devuelve "" (quien llama decide el respaldo).
"""

from __future__ import annotations

# Solo el contenido del <svg> (paths); `svg()` pone el envoltorio.
_I: dict[str, str] = {
    # ── deportes (pastillas de la cabecera) ──
    "todas": "<rect x='3.5' y='3.5' width='7' height='7' rx='1.6'/><rect x='13.5' y='3.5' width='7' height='7' rx='1.6'/>"
             "<rect x='3.5' y='13.5' width='7' height='7' rx='1.6'/><rect x='13.5' y='13.5' width='7' height='7' rx='1.6'/>",
    "futbol": "<circle cx='12' cy='12' r='9'/><path d='M12 7.6l3.6 2.6-1.4 4.2H9.8L8.4 10.2z'/>"
              "<path d='M12 7.6V3M15.6 10.2l4.3-1.4M14.2 14.4l2.7 3.7M9.8 14.4l-2.7 3.7M8.4 10.2L4.1 8.8'/>",
    "tenis": "<circle cx='12' cy='12' r='9'/><path d='M5.7 5.6c3.4 3.6 3.4 9.2 0 12.8M18.3 5.6c-3.4 3.6-3.4 9.2 0 12.8'/>",
    "padel": "<rect x='6' y='2.5' width='12' height='13.5' rx='6'/><path d='M10.6 16v5.5h2.8V16'/><path d='M10 7h.01M14 7h.01M12 9.5h.01M10 12h.01M14 12h.01' stroke-width='2.4'/>",
    "futsal": "<circle cx='14' cy='12' r='6.5'/><path d='M14 8.6l2.4 1.8-.9 2.8h-3l-.9-2.8z'/><path d='M2.5 9h4M2 12.5h4.5M3 16h4'/>",
    "pickleball": "<rect x='4' y='2.5' width='11' height='12.5' rx='4.2'/><path d='M8.2 15v5.5h2.6V15'/><circle cx='18.5' cy='17.5' r='3'/><path d='M17.6 16.6h.01M19.4 18.4h.01' stroke-width='2.2'/>",
    "voley": "<circle cx='12' cy='12' r='9'/><path d='M12 3c-1 4.5.2 8 4.2 10.6M20.6 9.5c-4.4-.6-8 1-10.4 4.8M7.4 19.8c.9-4.4 3.4-7.6 7.6-8.6'/>",
    "basquet": "<circle cx='12' cy='12' r='9'/><path d='M12 3v18M3 12h18M5.6 5.6c2.7 2.8 2.7 10 0 12.8M18.4 5.6c-2.7 2.8-2.7 10 0 12.8'/>",
    "natacion": "<path d='M3 16c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0M3 20c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0'/>"
                "<circle cx='16' cy='6' r='2'/><path d='M6 13l4-5 3 3 3-1'/>",
    "academias": "<path d='M2.5 9.2L12 4.5l9.5 4.7L12 14z'/><path d='M6.5 11.4v4.4c0 1.4 2.5 3.2 5.5 3.2s5.5-1.8 5.5-3.2v-4.4M21.5 9.2v5.3'/>",
    # ── buscador ──
    "pin": "<path d='M12 21s-6.5-6-6.5-11.2A6.5 6.5 0 0 1 12 3.3a6.5 6.5 0 0 1 6.5 6.5C18.5 15 12 21 12 21z'/><circle cx='12' cy='9.8' r='2.4'/>",
    "calendario": "<rect x='3.5' y='5' width='17' height='15.5' rx='2.2'/><path d='M3.5 9.8h17M8 3v4M16 3v4'/>"
                  "<path d='M8 13.5h.01M12 13.5h.01M16 13.5h.01M8 17h.01M12 17h.01' stroke-width='2.6'/>",
    "reloj": "<circle cx='12' cy='12' r='9'/><path d='M12 7v5.2l3.4 2'/>",
    "lupa": "<circle cx='11' cy='11' r='6.5'/><path d='M20 20l-4.2-4.2'/>",
    "filtros": "<path d='M4 6.5h9M17 6.5h3M4 17.5h3M11 17.5h9'/><circle cx='15' cy='6.5' r='2.2'/><circle cx='9' cy='17.5' r='2.2'/>",
    "mapa": "<path d='M9 4.5l-5.5 2v13l5.5-2 6 2 5.5-2v-13l-5.5 2z'/><path d='M9 4.5v13M15 6.5v13'/>",
    "chat": "<path d='M20.5 12a8 8 0 0 1-11.7 7.1L3.5 20.5l1.4-4.9A8 8 0 1 1 20.5 12z'/>",
    "bodega": "<path d='M4 8.5h16l-1.3 11a1.6 1.6 0 0 1-1.6 1.4H6.9a1.6 1.6 0 0 1-1.6-1.4z'/><path d='M8.5 8.5V7a3.5 3.5 0 0 1 7 0v1.5'/>",
    "flecha": "<path d='M5 12h14M13 6l6 6-6 6'/>",
    # ── secciones de la portada ──
    "cerca": "<rect x='6.5' y='2.5' width='11' height='19' rx='2.4'/><path d='M12 15.4s-3-2.7-3-5a3 3 0 0 1 6 0c0 2.3-3 5-3 5z'/><path d='M10.5 18.6h3'/>",
    "horario": "<rect x='3' y='4.5' width='13.5' height='13' rx='2'/><path d='M3 8.8h13.5M7 2.8v3.4M12.5 2.8v3.4'/>"
               "<circle cx='17' cy='16.5' r='4.5'/><path d='M17 14.6v2.1l1.4.9'/>",
    "silbato": "<path d='M9 9.5h11.5v3.2l-6 1.8a5 5 0 1 1-5.5-5z'/><circle cx='9' cy='14.5' r='1.6'/><path d='M14 4.5l.8 2.4M18.5 4.8l-1.4 2.2M10.4 5.2l1.6 1.9'/>",
    "comparar": "<circle cx='8.5' cy='8' r='3.2'/><path d='M3 19.5c.6-3.3 2.8-5 5.5-5s4.9 1.7 5.5 5'/><circle cx='16.5' cy='9' r='2.6'/><path d='M15 14.4c2.6-.4 4.9 1.2 5.6 4.6'/>",
    "tarjeta": "<rect x='2.5' y='5' width='19' height='14' rx='2.2'/><path d='M2.5 9.5h19M6 15h4'/>",
    "escudo": "<path d='M12 3l7.5 3v5.5c0 4.6-3.2 8.3-7.5 9.5-4.3-1.2-7.5-4.9-7.5-9.5V6z'/><path d='M8.6 12.2l2.4 2.4 4.6-4.8'/>",
    "recibo": "<path d='M6 2.8h12v18.4l-2-1.4-2 1.4-2-1.4-2 1.4-2-1.4-2 1.4z'/><path d='M9 8h6M9 11.5h6M9 15h3.5'/>",
    "estrella": "<path d='M12 3.5l2.6 5.3 5.9.8-4.3 4.2 1 5.8L12 16.8l-5.2 2.8 1-5.8-4.3-4.2 5.9-.8z'/>",
    "bono": "<rect x='3' y='6.5' width='18' height='11' rx='2'/><path d='M9 6.5v11' stroke-dasharray='2 2'/><path d='M13 12h4.5'/>",
    "whatsapp": "<path d='M20.5 11.7a8.4 8.4 0 0 1-12.4 7.4L3.5 20.4l1.3-4.4a8.4 8.4 0 1 1 15.7-4.3z'/>"
                "<path d='M9 8.6c.2 2.8 2.4 5.6 5.6 6.4l1.3-1.4-1.9-1.2-.9.8c-1-.4-2-1.4-2.4-2.4l.8-.9-1.1-1.9z'/>",
    "libro": "<path d='M12 6.5c-2-1.6-5-2-8.5-1.5v13c3.5-.5 6.5 0 8.5 1.5 2-1.5 5-2 8.5-1.5v-13C17 4.5 14 4.9 12 6.5z'/><path d='M12 6.5v13'/>",
    # ── amenidades (chips rápidos) ──
    "cafeteria": "<path d='M4 9h12v4.5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z'/><path d='M16 10.5h1.5a2.3 2.3 0 0 1 0 4.6H16M8 3.5c-.8 1 .8 1.8 0 3M12 3.5c-.8 1 .8 1.8 0 3'/>",
    "duchas": "<path d='M4 20V8a4 4 0 0 1 8 0'/><path d='M9 8.5h6M9.5 12v.01M12 13v.01M14.5 12v.01M10.5 15.5v.01M13.5 15.5v.01' stroke-width='2.4'/>",
    "parking": "<rect x='3.5' y='3.5' width='17' height='17' rx='3'/><path d='M9.5 17V7.5h3.4a2.9 2.9 0 0 1 0 5.8H9.5'/>",
    "vestuario": "<path d='M8.5 3.5L4 6.5l2 3.5 2-1.2V20.5h8V8.8l2 1.2 2-3.5-4.5-3c-.6 1.4-2 2.3-3.5 2.3s-2.9-.9-3.5-2.3z'/>",
    "luces": "<path d='M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2V16h5v-.1c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z'/>",
    "techado": "<path d='M2.5 11L12 4l9.5 7'/><path d='M5 9.5V20h14V9.5'/>",
    "wifi": "<path d='M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.6 16a5 5 0 0 1 6.8 0'/><path d='M12 19.5h.01' stroke-width='3'/>",
    "alquiler": "<circle cx='9' cy='9' r='5.5'/><path d='M12.9 12.9L19 19M16.5 6.5l2 2'/>",
    # ── módulos del modo anfitrión (barra con desplegables, nov-2026) ──
    "cancha": "<rect x='2.5' y='5.5' width='19' height='13' rx='1.8'/><path d='M12 5.5v13'/><circle cx='12' cy='12' r='2.6'/>"
              "<path d='M2.5 9.5h3v5h-3M21.5 9.5h-3v5h3'/>",
    "billete": "<rect x='2.5' y='6' width='19' height='12' rx='2'/><circle cx='12' cy='12' r='2.6'/><path d='M6 9.5v.01M18 14.5v.01' stroke-width='2.6'/>",
    "auricular": "<path d='M4.5 14v-2a7.5 7.5 0 0 1 15 0v2'/><rect x='3' y='13' width='4' height='6' rx='1.6'/><rect x='17' y='13' width='4' height='6' rx='1.6'/>"
                 "<path d='M19 19c0 1.4-1.6 2.2-4 2.2h-1.5'/>",
    "portapapeles": "<rect x='5' y='4.5' width='14' height='17' rx='2'/><rect x='9' y='2.5' width='6' height='4' rx='1.2'/><path d='M8.5 11h7M8.5 14.5h7M8.5 18h4'/>",
    "interruptor": "<rect x='2.5' y='7' width='19' height='10' rx='5'/><circle cx='16.5' cy='12' r='3'/>",
    "barras": "<path d='M4 20.5h16'/><rect x='5' y='11' width='3.4' height='7.5' rx='.8'/><rect x='10.3' y='5.5' width='3.4' height='13' rx='.8'/>"
              "<rect x='15.6' y='8.5' width='3.4' height='10' rx='.8'/>",
    "caja": "<rect x='3' y='10' width='18' height='10.5' rx='2'/><path d='M6 10V5.5h8V10M14 7.5h3.5V10'/><path d='M7 14h.01M10.5 14h.01M14 14h.01M7 17h.01M10.5 17h.01M14 17h.01' stroke-width='2.4'/>",
    "etiqueta": "<path d='M3.5 12.4V4.5a1 1 0 0 1 1-1h7.9l8.6 8.6a1.5 1.5 0 0 1 0 2.1l-6.8 6.8a1.5 1.5 0 0 1-2.1 0z'/><circle cx='8' cy='8' r='1.6'/>",
    "campana": "<path d='M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z'/><path d='M10 20.5a2.2 2.2 0 0 0 4 0'/>",
    "trofeo": "<path d='M7.5 3.5h9v6a4.5 4.5 0 0 1-9 0z'/><path d='M7.5 5.5H4.5v1.5a3 3 0 0 0 3 3M16.5 5.5h3v1.5a3 3 0 0 1-3 3M12 14v3.5M8 20.5h8M9.5 17.5h5v3h-5z'/>",
    "edificio": "<path d='M3 20.5h18M4.5 20.5V9.5L12 4l7.5 5.5v11'/><path d='M9 20.5v-5h6v5M8 11h.01M12 11h.01M16 11h.01' stroke-width='2.2'/>",
    "tienda": "<path d='M3.5 9.5L5 4.5h14l1.5 5c0 1.5-1.3 2.5-2.8 2.5S15 11 15 9.5c0 1.5-1.3 2.5-3 2.5s-3-1-3-2.5C9 11 7.8 12 6.3 12S3.5 11 3.5 9.5z'/>"
              "<path d='M5 12v8.5h14V12M10 20.5v-5h4v5'/>",
    "archivo": "<rect x='3' y='4' width='18' height='5' rx='1.4'/><path d='M4.5 9v10.5a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1V9M10 13h4'/>",
    "boleador": "<circle cx='14.5' cy='4.5' r='2'/><path d='M8 21l3-6 3 2.5V21M6 11l3.5-3.5 4 1.5 2.5 3.5M11 15l2.5-6'/><circle cx='19.5' cy='15.5' r='1.6'/>",
    "intercambio": "<path d='M4 8h14l-3-3M20 16H6l3 3'/>",
    # ── páginas del jugador (rediseño v3, ola 4) ──
    "usuario": "<circle cx='12' cy='8' r='4'/><path d='M4 20.5c.8-4 4-6 8-6s7.2 2 8 6'/>",
    "usuarios": "<circle cx='9' cy='8' r='3.6'/><path d='M2.5 20c.6-3.6 3.2-5.5 6.5-5.5s5.900 1.900 6.500 5.500'/><path d='M16 4.800a3.400 3.400 0 0 1 0 6.400M18 14.800c2 .700 3.200 2.500 3.600 5.200'/>",
    "corazon": "<path d='M12 20.500s-8-4.800-8-10.700a4.500 4.500 0 0 1 8-2.800 4.500 4.500 0 0 1 8 2.800c0 5.900-8 10.700-8 10.700z'/>",
    "billetera": "<path d='M3.500 7.500a2 2 0 0 1 2-2h12v3'/><rect x='3.500' y='8.500' width='17' height='11.500' rx='2'/><path d='M16.500 14.300h.010' stroke-width='3'/>",
    "corona": "<path d='M3.500 8l4 4.500L12 5.500l4.500 7 4-4.500-1.500 10.500h-14z'/><path d='M5.500 21h13'/>",
    "regalo": "<rect x='3.500' y='9' width='17' height='4' rx='1'/><path d='M5 13v7.500h14V13M12 9v11.500'/><path d='M12 9c-1.500-3.500-5.500-4.500-5.500-2s3 2 5.500 2zm0 0c1.500-3.500 5.500-4.500 5.500-2s-3 2-5.500 2z'/>",
    "ajustes": "<circle cx='12' cy='12' r='3'/><path d='M12 2.800v2.400M12 18.800v2.400M2.800 12h2.400M18.800 12h2.400M5.500 5.500l1.700 1.700M16.800 16.800l1.700 1.700M5.500 18.500l1.700-1.700M16.800 7.200l1.700-1.700'/>",
    "salir": "<path d='M10 4H5.500a1.500 1.500 0 0 0-1.500 1.500v13A1.500 1.500 0 0 0 5.500 20H10M15 16.500l4.500-4.500L15 7.500M19.500 12H9.500'/>",
    "basura": "<path d='M4 6.500h16M9.500 6.500V4h5v2.500M6 6.500l.9 13a1.500 1.500 0 0 0 1.500 1.400h7.200a1.500 1.500 0 0 0 1.500-1.400l.9-13M10 10.500v6.500M14 10.500v6.500'/>",
    "globo": "<circle cx='12' cy='12' r='9'/><path d='M3 12h18M12 3c2.800 3 2.800 15 0 18M12 3c-2.800 3-2.800 15 0 18'/>",
    "megafono": "<path d='M4 10v4h3l8 4.500v-13L7 10zM18 9.500a4 4 0 0 1 0 5M8 14v4.500a1.500 1.500 0 0 0 3 0V15.700'/>",
    "novedades": "<rect x='3' y='4.500' width='14.500' height='15' rx='1.800'/><path d='M17.500 9h3.500v8.500a2 2 0 0 1-2 2H6M6.500 8.500h7.500M6.500 12h7.500M6.500 15.500h4'/>",
    "tendencia": "<path d='M3.500 17l5.500-5.500 4 4 7.500-8'/><path d='M15.500 7.500h5v5'/>",
    "medalla": "<circle cx='12' cy='14.500' r='5.500'/><path d='M8.500 10L6 3.500h4l2 4 2-4h4L15.500 10M12 12.500v4'/>",
    "camara": "<path d='M3.500 8.500a2 2 0 0 1 2-2h2.200l1.500-2.200h5.600l1.500 2.200h2.200a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z'/><circle cx='12' cy='13' r='3.400'/>",
    "video": "<rect x='3' y='6' width='12.500' height='12' rx='2'/><path d='M15.500 10.500l5.500-3v9l-5.500-3z'/>",
    "check": "<circle cx='12' cy='12' r='9'/><path d='M8 12.300l2.700 2.700 5.300-5.600'/>",
    "alerta": "<path d='M12 3.500l9.500 16.500h-19z'/><path d='M12 9.500v5M12 17.300h.010' stroke-width='2.200'/>",
    "info": "<circle cx='12' cy='12' r='9'/><path d='M12 11v5.500M12 7.700h.010' stroke-width='2.200'/>",
    "candado": "<rect x='5' y='10.500' width='14' height='10' rx='2'/><path d='M8 10.500V8a4 4 0 0 1 8 0v2.500'/>",
    "imprimir": "<path d='M7 8.500V3.500h10v5M7 17.500H5a1.500 1.500 0 0 1-1.500-1.500v-6A1.500 1.500 0 0 1 5 8.500h14a1.500 1.500 0 0 1 1.500 1.500v6a1.500 1.500 0 0 1-1.500 1.500h-2'/><rect x='7' y='14' width='10' height='6.500' rx='1'/>",
    "descargar": "<path d='M12 3.500v12M7 11l5 5 5-5M4.500 20.500h15'/>",
    "subir": "<path d='M12 16.500v-12M7 9l5-5 5 5M4.500 20.500h15'/>",
    "banco": "<path d='M3 9.500L12 4l9 5.500zM5.500 10v7.500M10 10v7.500M14 10v7.500M18.500 10v7.500M3 20.500h18'/>",
    "mas": "<path d='M12 5v14M5 12h14'/>",
    "telefono": "<path d='M5 4h3.500l1.500 4.500-2 1.500a11 11 0 0 0 6 6l1.500-2 4.500 1.500V19a1.500 1.500 0 0 1-1.500 1.500C10.500 20.500 3.500 13.500 3.500 5.500A1.500 1.500 0 0 1 5 4z'/>",
    "movil": "<rect x='7' y='2.500' width='10' height='19' rx='2.200'/><path d='M10.500 18.500h3'/>",
    "enlace": "<path d='M10 14a4 4 0 0 0 5.700 0l3-3a4 4 0 0 0-5.700-5.700l-1 1M14 10a4 4 0 0 0-5.700 0l-3 3a4 4 0 0 0 5.700 5.700l1-1'/>",
    "lapiz": "<path d='M4 20l1-4.500L16 4.500l3.500 3.500L8.500 19z'/><path d='M13.500 7l3.500 3.500'/>",
    "fijar": "<path d='M9 3.500h6l-1 6 3 3.500H7l3-3.500zM12 13v7.500'/>",
    "silencio": "<path d='M6 16.500V11a6 6 0 0 1 9.500-4.900M18 11v5.500l1.500 1.500H8M10 20.500a2.200 2.200 0 0 0 4 0M3.500 3.500l17 17'/>",
    "microfono": "<rect x='9' y='3' width='6' height='11' rx='3'/><path d='M5.500 11.500a6.500 6.500 0 0 0 13 0M12 18v3'/>",
    "documento": "<path d='M6 2.800h8l4.500 4.500v13.900h-12.500z'/><path d='M14 2.800v4.500h4.500M9 12h6M9 15.500h6'/>",
    "ojo": "<path d='M2.500 12s3.500-6.500 9.500-6.500 9.500 6.500 9.500 6.500-3.500 6.500-9.500 6.500S2.500 12 2.500 12z'/><circle cx='12' cy='12' r='2.800'/>",
    "musica": "<path d='M9 17.500V5.500l10-2v12'/><circle cx='6.500' cy='17.500' r='2.500'/><circle cx='16.500' cy='15.500' r='2.500'/>",
    "bandera": "<path d='M5 21V4M5 4.500h12l-2.500 4 2.500 4H5'/>",
    "dado": "<rect x='4' y='4' width='16' height='16' rx='3'/><path d='M8.500 8.500h.010M15.500 8.500h.010M12 12h.010M8.500 15.500h.010M15.500 15.500h.010' stroke-width='2.600'/>",
    "reto": "<path d='M13 2.800L5 13.500h6l-1 7.700 8-10.700h-6z'/>",
    "racha": "<path d='M12 3c.500 3.500 5 5.500 5 10.500a5 5 0 0 1-10 0c0-2 1-3.500 2-4.500.300 1.500 1 2.300 2 2.500C10.500 8.500 11 5.500 12 3z'/>",
    "carrito": "<path d='M3 4h2.500l2.200 10.500h10l2-7.500H6.500'/><circle cx='9' cy='18.500' r='1.500'/><circle cx='16.500' cy='18.500' r='1.500'/>",
    "paquete": "<path d='M12 3l8.500 4.500v9L12 21l-8.500-4.500v-9z'/><path d='M3.500 7.500L12 12l8.500-4.500M12 12v9M7.700 5.300l8.500 4.500'/>",
    "identidad": "<rect x='2.500' y='5' width='19' height='14' rx='2.200'/><circle cx='8.500' cy='11' r='2.200'/><path d='M5.500 16c.500-1.600 1.600-2.300 3-2.300s2.500.700 3 2.300M14.500 10h4M14.500 13.500h4'/>",
    "cerrar": "<path d='M6 6l12 12M18 6L6 18'/>",
    "chispa": "<path d='M12 3l1.800 5.200L19 10l-5.200 1.800L12 17l-1.800-5.200L5 10l5.200-1.800zM18.500 15.500l.800 2.200 2.200.800-2.200.800-.800 2.200-.800-2.200-2.200-.800 2.200-.800z'/>",
    "pausa": "<circle cx='12' cy='12' r='9'/><path d='M10 9v6M14 9v6'/>",
    "espera": "<path d='M7 3.500h10M7 20.500h10M8 3.500c0 4.500 4 5 4 8.500s-4 4-4 8.500M16 3.500c0 4.500-4 5-4 8.500s4 4 4 8.500'/>",
    "deshacer": "<path d='M8.500 5L4 9.500 8.500 14'/><path d='M4 9.500h10a5.500 5.500 0 0 1 0 11h-3'/>",
    "pastel": "<path d='M4 20.500h16V13a1.500 1.500 0 0 0-1.500-1.500h-13A1.500 1.500 0 0 0 4 13zM4 16c2 1.500 4 1.500 5.300 0 1.400 1.500 4 1.500 5.400 0 1.300 1.500 3.300 1.500 5.300 0M12 11.500V8M12 5.500v-.5' /><path d='M12 4.500h.010' stroke-width='2.600'/>",
    "escribir": "<path d='M4 20h16M6 16l1-4L16.500 2.500l3 3L10 15z'/>",
    "senal": "<path d='M5 19.500v-3M10 19.500v-7M15 19.500v-11M20 19.500v-15'/>",
    "mano": "<path d='M8 12V5.500a1.500 1.500 0 0 1 3 0V11M11 10.500V4a1.500 1.500 0 0 1 3 0v6.500M14 11V5.500a1.500 1.500 0 0 1 3 0V14c0 4-2.500 7-6.500 7-3 0-4.500-1.500-6-4.500L3 13.500c-.500-1.200 1-2.200 2-1.200L8 15'/>",
    "lista": "<path d='M8.500 6.500h11.500M8.500 12h11.500M8.500 17.500h11.500M4.500 6.500h.010M4.500 12h.010M4.500 17.500h.010' stroke-width='2.400'/>",
    "saludo": "<circle cx='12' cy='12' r='9'/><path d='M8.500 14.500c1 1.300 2.200 2 3.500 2s2.500-.700 3.500-2M9 9.500h.010M15 9.500h.010' stroke-width='2.200'/>",
    # ── rediseño v3: cabecera, barra inferior del celular y ficha ──
    "v3_usuario": "<circle cx='12' cy='8' r='4'/><path d='M4 20.5c0-3.6 3.6-6 8-6s8 2.4 8 6'/>",
    "v3_corazon": "<path d='M12 20.5s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.6a4.3 4.3 0 0 1 7.5 2.7c0 5.6-7.5 10.2-7.5 10.2z'/>",
    "v3_megafono": "<path d='M4 10v4h3l6 4V6l-6 4z'/><path d='M16.5 9a4 4 0 0 1 0 6M19 6.5a7.5 7.5 0 0 1 0 11'/>",
    "v3_noticias": "<rect x='3.5' y='4.5' width='17' height='15' rx='2'/><path d='M7.5 9h5M7.5 12.5h9M7.5 16h9'/>",
    "v3_salir": "<path d='M10 4.5H6a1.5 1.5 0 0 0-1.5 1.5v12A1.5 1.5 0 0 0 6 19.5h4M15 8l4 4-4 4M19 12H9.5'/>",
    "v3_compartir": "<path d='M12 15V3.5M8 7l4-3.5L16 7M5 12v6.5A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5V12'/>",
    "v3_check": "<path d='M5 12.5l4.5 4.5L19 7.5'/>",
    "v3_rayo": "<path d='M13 2.5L5 13.5h6l-1 8 8-11h-6z'/>",
    "v3_deshacer": "<path d='M4 9h10a5.5 5.5 0 0 1 0 11H9M4 9l4-4M4 9l4 4'/>",
    "v3_amigos": "<circle cx='9' cy='8.5' r='3.5'/><path d='M2.5 20c0-3.2 2.9-5.2 6.5-5.2s6.5 2 6.5 5.2M16 5.3a3.5 3.5 0 0 1 0 6.4M18 15.2c2.1.7 3.5 2.4 3.5 4.8'/>",
    "v3_fotos": "<rect x='3.5' y='5' width='17' height='14' rx='2'/><circle cx='9' cy='10' r='1.6'/><path d='M4 17l5-4.5 4 3.5 3-2.5 4.5 3.5'/>",
    "v3_casa": "<path d='M4 11l8-6.5 8 6.5M6 9.8V19.5h12V9.8M10 19.5v-5h4v5'/>",
}

# Amenidades del catálogo (claves del APP y de la web) → ícono.
AMENIDAD = {"cafeteria": "cafeteria", "duchas": "duchas", "parking": "parking", "estacionamiento": "parking",
            "vestuario": "vestuario", "vestuarios": "vestuario", "luces": "luces", "iluminacion": "luces",
            "techado": "techado", "techada": "techado", "wifi": "wifi", "alquiler": "alquiler"}


def svg(nombre: str, tam: int = 22, clase: str = "ic-l", grueso: float = 2.0) -> str:
    """El ícono `nombre` como <svg> en línea (vacío si no existe)."""
    cuerpo = _I.get(nombre)
    if not cuerpo:
        return ""
    return (f"<svg class='{clase}' viewBox='0 0 24 24' width='{tam}' height='{tam}' fill='none' stroke='currentColor' "
            f"stroke-width='{grueso}' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>{cuerpo}</svg>")


def existe(nombre: str) -> bool:
    return nombre in _I
