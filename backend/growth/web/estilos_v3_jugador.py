"""Rediseño web v3 (dic-2026, aprobado por gerencia): páginas del jugador (ola 4).

Va al FINAL de `ui.CSS` (después de `estilos_v2`): gana en la cascada.
Referencia: docs/plan/PLAN_EJECUCION_REDISENO_V3.md.

Lenguaje común: tarjetas blancas con borde `#E5E9F5` y radio 18, títulos en
tinta `#1B2140`, texto secundario `#5A6278`, acento azul `#3056ED`, pastillas
de estado semánticas (verde pagado · ámbar por pagar · gris cancelado) y nada
de bloques azules sólidos ni degradados oscuros.

Íconos: `jugador_ui.ic()` pone el SVG en línea (`.jg-ic`, escala con el texto).
Dentro del JavaScript que arma HTML no se puede incrustar un SVG con comillas,
así que ahí va `<i class=jgi-NOMBRE></i>`: el mismo trazo de `web/iconos.py`
como máscara, pintado con el color del texto.
"""

from urllib.parse import quote

from web import iconos

# Íconos que se usan desde JavaScript (`<i class=jgi-…>`).
_JGI = ("megafono", "musica", "silencio", "ojo", "fijar", "basura", "archivo", "saludo", "reloj", "pin", "campana",
        "video", "usuarios", "lapiz", "escribir", "documento", "deshacer", "chat", "camara", "bandera")


def _mascara(nombre: str) -> str:
    cuerpo = iconos._I.get(nombre, "")
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#000' stroke-width='2' "
           "stroke-linecap='round' stroke-linejoin='round'>" + cuerpo + "</svg>")
    url = f"url(\"data:image/svg+xml,{quote(svg, safe=chr(39) + ' =/:.,-')}\")"
    return f".jgi-{nombre}{{-webkit-mask-image:{url};mask-image:{url}}}"


# La regla general va ANTES: su atajo `mask` reinicia `mask-image`.
_CSS_JGI = ("[class^=jgi-]{display:inline-block;width:1.15em;height:1.15em;vertical-align:-.2em;flex:none;background:currentColor;-webkit-mask:center/contain no-repeat;mask:center/contain no-repeat}"
            + "".join(_mascara(n) for n in _JGI if iconos.existe(n)))

CSS = _CSS_JGI + r"""
/* ═════════ V3 · JUGADOR · 0. íconos de línea ═════════ */
.jg-ic{width:1.15em;height:1.15em;vertical-align:-.2em;flex:none}
.jg-burb{display:inline-flex;align-items:center;justify-content:center;width:64px;height:64px;border-radius:50%;background:#F3F5FF;color:#3056ED;margin:0 auto 12px}
.jg-burb .jg-ic{width:30px;height:30px}

/* ═════════ V3 · JUGADOR · 1. piezas comunes ═════════ */
/* Vacíos: el ícono grande va en azul suave, nunca en negro. */
body .bil-vacio .em,body .mc-vacio .em,body .mk-vacio .em,body .mj-vacio .em,body .pr-vacio>span,body .lg-vacio .em,body .jp-vacio .em,body .nv-vacio .em,body .nv-res .em,body .id-ok .em{display:flex;align-items:center;justify-content:center;width:72px;height:72px;border-radius:50%;background:#F3F5FF;color:#3056ED;margin:0 auto 12px;font-size:32px}
body .id-ok .em{background:#EAF7EF;color:#16804A}
/* Íconos de fila: azul de marca sobre blanco. */
body .cf-it .em,body .pts-it .em,body .nv-opc .em,body .jp-modo .em,body .lg-info .em,body .jp-banner .em{display:inline-flex;align-items:center;justify-content:center;color:#3056ED}
/* Podio del ranking: insignia con el puesto (sin medallas del sistema). */
.lg-med{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:50%;font-style:normal;font-size:12px;font-weight:800;background:#E3E8FF;color:#2442C4}
.lg-med.p1{background:#3056ED;color:#fff}
.lg-med.p2{background:#CFD7EC;color:#1B2140}
.lg-fila .n.med{font-size:inherit}
/* Logo de academia: si la imagen carga, el ícono de respaldo no se ve. */
.mc-logo img~svg{display:none}
/* Títulos de las páginas de cuenta en tinta. */
body.pcg-cta main h1,body.pcg-cta main h2,body.pcg-cta main h3{color:#1B2140}
/* Pastillas de estado semánticas. */






/* Plan Pro: la cabecera del plan es clara (la pinta la ola del anfitrión); su texto va en tinta. */
body .vc-plan-cab .pr-precio b{color:#1B2140}
body .vc-plan-cab .pr-precio span,body .vc-plan-cab p{color:#5A6278}
/* Favoritos y avisos: vacío con botón de ancho natural. */
body.pcg-cta .vacio .btn{width:auto;display:inline-flex}

/* Dos columnas en escritorio (`.jg-col` = cada columna); en el celular se apilan. */
.jg-col{min-width:0}
@media(min-width:960px){.jg-dos{display:grid;grid-template-columns:minmax(0,400px) minmax(0,1fr);gap:32px;align-items:start}
  .jg-dos.der{grid-template-columns:minmax(0,1fr) 340px}
  .jg-col>:first-child{margin-top:0}.jg-col .bil-avisos>:first-child,.jg-col .bil-movs:first-child>h2{margin-top:0}}

/* ═════════ V3 · JUGADOR · 2. /entrar: pantalla dividida ═════════ */
.ent{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);max-width:920px;margin:40px auto 60px;background:#fff;border:1px solid #E5E9F5;border-radius:24px;overflow:hidden;box-shadow:0 8px 24px rgba(27,33,64,.10)}
.ent-lado{background:#F3F5FF;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;padding:36px 28px;text-align:center}
.ent-lado img{width:min(240px,70%);height:auto;margin-bottom:14px}
.ent-lado b{font-size:20px;color:#1B2140}
.ent-lado span{font-size:14px;color:#5A6278;max-width:280px;line-height:1.45}
.ent-form{padding:40px 36px 32px;text-align:center;min-width:0}
.ent-logo{display:flex;justify-content:center;margin-bottom:22px}
.ent-form h1{font-size:24px;margin:0 0 8px;color:#1B2140;letter-spacing:-.2px}
.ent-form .sub{color:#5A6278}
.ent-google{display:flex;justify-content:center;margin:22px 0 12px;flex-wrap:wrap;gap:8px}
.ent-volver{display:flex;align-items:center;min-height:44px;margin:-22px 0 6px;font-size:14px;font-weight:700;color:#3056ED;text-decoration:none}
.ent-volver:hover{text-decoration:underline}
.ent-rev summary{cursor:pointer;min-height:44px;display:flex;align-items:center;font-size:14px;font-weight:700;color:#5A6278}
.ent-rev summary::after{content:'+';margin-left:auto;font-size:20px;font-weight:500}.ent-rev[open] summary::after{content:'−'}
.ent-rev summary::-webkit-details-marker{display:none}
.ent-rev{margin-top:20px;padding-top:18px;border-top:1px solid #E5E9F5;text-align:left}
@media(max-width:820px){.ent{grid-template-columns:minmax(0,1fr);margin:20px auto 40px;border-radius:18px}.ent-lado{display:none}.ent-form{padding:28px 20px 24px}}

/* ═════════ V3 · JUGADOR · 3. Mis reservas ═════════ */
body .viaje{border:1px solid #E5E9F5;border-radius:18px;box-shadow:0 1px 3px rgba(27,33,64,.06),0 4px 12px rgba(48,86,237,.05)}
body .viaje .vfoto{width:104px;height:96px;border-radius:14px}
body .viaje .pill.ok{background:#EAF7EF;color:#16804A}
body .viaje .pill.warn{background:#FFF4E5;color:#9A4F08}
body .viaje .pill.bad,body .viaje .pill.gris{background:#F6F8FC;color:#5A6278}
body .viaje{position:relative}
body .viaje .vfoto{align-self:flex-start}
body .viaje .vacc{display:flex;flex-wrap:wrap;align-items:center;gap:4px 18px;margin-top:8px}
body .viaje .vacc .lnk{color:#1B2140}
body .viaje .vacc .vlk{color:#2442C4}
.vlk::after{content:"";position:absolute;inset:0;border-radius:18px}
.vlk:focus-visible{outline:none}
.vlk:focus-visible::after{box-shadow:0 0 0 3px rgba(48,86,237,.35)}
body .viaje .vacc button{position:relative;z-index:1}
@media(max-width:420px){body .viaje .vfoto{width:84px;height:84px}body .viaje .vacc{gap:0 10px;margin-top:2px}body .viaje .vacc .lnk{font-size:13px}}
/* Sin próximas (o sin ubicación) no hay mapa: una sola columna cómoda. */
.viajes.sola{grid-template-columns:minmax(0,1fr);max-width:960px;margin:0 auto}
body .viaje-vacio{background:#fff;border:1px solid #E5E9F5;border-radius:18px;padding:32px 22px;text-align:center}
.viaje-vacio b{display:block;font-size:18px;color:#1B2140}
.viaje-vacio .sub{margin:6px 0 0}
.viaje-vacio .acciones{justify-content:center;margin-top:12px}
body .viaje-vacio .btn{margin-top:0;width:auto}

/* ═════════ V3 · JUGADOR · 4. botones flotantes sobre la barra inferior del celular ═════════ */
@media(max-width:900px){
  body .nv-fab,body .jp-fab,body .mk-fab{bottom:calc(76px + env(safe-area-inset-bottom,0px))}
  body .cf-barra,body .pr-pie{bottom:calc(62px + env(safe-area-inset-bottom,0px));padding-bottom:12px}
  body:not(.pcg-anf) .bbarra{bottom:calc(62px + env(safe-area-inset-bottom,0px));padding-bottom:12px}
}
/* v4.2 · tiras que se deslizan: el borde se desvanece solo hacia donde hay más (`bordesTabs()` de JS_NAV) */
@media(max-width:900px){
  :is(.bil-nav,.lg-tabs,.lg-fil,.jp-chips,.mk-cats,.doc-nav).mas-der{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 40px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 40px),transparent)}
  :is(.bil-nav,.lg-tabs,.lg-fil,.jp-chips,.mk-cats,.doc-nav).mas-izq{-webkit-mask-image:linear-gradient(90deg,transparent,#000 40px);mask-image:linear-gradient(90deg,transparent,#000 40px)}
  :is(.bil-nav,.lg-tabs,.lg-fil,.jp-chips,.mk-cats,.doc-nav).mas-izq.mas-der{-webkit-mask-image:linear-gradient(90deg,transparent,#000 40px,#000 calc(100% - 40px),transparent);mask-image:linear-gradient(90deg,transparent,#000 40px,#000 calc(100% - 40px),transparent)}
}
/* Avatar editable de Configuración en azul suave. */
body .cf-av .ini{background:#F3F5FF;color:#3056ED}
body .cf-it .app{background:#E3E8FF;color:#2442C4}
/* v3.5 · Marketplace: "Vender" en la cabecera en escritorio; el botón flotante queda solo en el celular */
.mk-vender{display:none}
@media(min-width:901px){body .mk-fab{display:none}.mk-h .acc .mk-vender{display:inline-flex}}
"""
