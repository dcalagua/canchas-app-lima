"""Capa visual v2 de la web (21-dic-2026): lo ÚLTIMO de `ui.CSS`, gana.

Pedido del usuario: "se ve simple y feo". Mantiene la paleta azul del
diseñador y no cambia ningún flujo; ataca lo que hacía ver pobre la web:

1. ilustración de cancha POR DEPORTE donde no hay foto (antes un emoji sobre
   celeste): `comun.sinfoto(dep)` → `.sinfoto[data-dep]`;
2. tarjetas con la foto a sangre y el precio como dato principal;
3. páginas de cuenta (`body.pcg-cta`, y `.pcg-msj` en mensajes) y modo anfitrión: fondo suave, sin la
   franja del buscador y con el pie compacto (los enlaces legales y el Libro
   siguen en `.pie-bajo`);
4. ficha con galería alta y "Escribir al local" como acción secundaria: la
   principal es reservar.

Las ilustraciones son propias (SVG en `static/brand/cancha_*.svg`).
"""

DEPORTES_ILUSTRADOS = ("futbol", "futsal", "tenis", "padel", "pickleball", "voley", "basquet", "natacion")

_CANCHAS = "".join(
    f".sinfoto[data-dep={d}],.tn-sinfoto[data-dep={d}]{{background-image:url(/static/brand/cancha_{d}.svg)}}"
    for d in DEPORTES_ILUSTRADOS)

# FOTO REFERENCIAL (v4.3): un local REGISTRADO sin fotos propias muestra una foto de
# ejemplo de su deporte, siempre con la etiqueta "Foto referencial" (`comun.ref_attr`).
# Los lugares sin registrar no llevan `data-ref`: conservan su placeholder.
FOTOS_REF = {"futbol": "futbol", "futsal": "futbol_2", "tenis": "tenis", "padel": "padel",
             "pickleball": "pickleball", "voley": "voley", "basquet": "basquet"}


def _ref(sel: str, dep: str, foto: str) -> str:
    return f"{sel}[data-ref][data-dep={dep}]{{background-image:url(/static/brand/fotos/{foto}.webp)}}"


_FOTOS = "".join(_ref(f"{pre}:is(.sinfoto,.tn-sinfoto)", dep, foto) for pre, dep, foto in (
    [("", d, f) for d, f in FOTOS_REF.items()]
    # Tarjetas vecinas del mismo deporte no repiten foto.
    + [(":is(.lst,.tn-local):nth-child(2n) ", "tenis", "tenis_2"), (":is(.lst,.tn-local):nth-child(2n) ", "padel", "padel_2"),
       (".lst:nth-child(3n+2) ", "futbol", "futbol_2"), (".lst:nth-child(3n) ", "futbol", "futbol_noche"),
       (".aca ", "tenis", "academia_tenis")]))

CSS = _CANCHAS + _FOTOS + r"""
/* ═════════ V2 · 1. imagen por deporte (el emoji queda solo para lectores) ═════════ */
.sinfoto[data-dep],.lst .fotos .sinfoto[data-dep],#gridDesc .lst .sinfoto[data-dep],.viaje .vfoto .sinfoto[data-dep],.tn-sinfoto[data-dep]{font-size:0;background-size:cover;background-position:center;background-color:#2442C4}
.lst.pend .foto .sinfoto[data-dep]{filter:none}
:is(.sinfoto,.tn-sinfoto)[data-ref]{position:relative}:is(.sinfoto,.tn-sinfoto)[data-ref]>svg{display:none}
.ref{position:absolute;left:12px;bottom:12px;z-index:2;background:rgba(27,33,64,.72);color:#fff;font-size:12px;font-weight:600;line-height:1.3;padding:4px 10px;border-radius:999px;pointer-events:none}
.lst .foto:has(.dots)>.ref{bottom:28px}
.galeria{position:relative}.galeria>.ref{height:auto!important;width:auto}
.tn-local{position:relative}.tn-local>.ref{top:12px;bottom:auto}
#gridDesc .lst .foto:has(.sinfoto){aspect-ratio:16/10}
/* ═════════ 3. tarjetas ═════════ */
.tit h2{color:#1B2140;font-size:28px;letter-spacing:-.02em}
.grupo-aca .tit h2,#descubiertas .tit h2{color:#1B2140}
.grupo-pais,.grupo-aca,#descubiertas{margin-bottom:44px}
.lst{padding:0 0 18px;border-radius:18px;border:1px solid #E8ECF8;box-shadow:0 1px 2px rgba(20,33,90,.05);overflow:hidden}
.lst:hover{box-shadow:0 18px 40px rgba(20,33,90,.16);transform:translateY(-3px)}
.lst .foto{border-radius:0;aspect-ratio:4/3}
.lst .lb{padding:16px 18px 0;gap:4px}
.lst .l1 b{font-size:18px;letter-spacing:-.01em;color:#1B2140}
.lst .l2{font-size:14px;color:var(--anf-tenue)}
.lst .l3{margin-top:10px}.lst .l3 b{font-size:20px;color:#1B2140}
.lst .l3 .app{border:0;background:var(--azul-suave);color:var(--azul-osc);border-radius:999px;padding:7px 12px;font-size:13px}
.lst .l3 .app:hover{background:var(--azul-tinte)}
.lst .badge{top:14px;left:14px;font-size:12.5px}.lst .corazon{top:12px;right:12px;width:38px;height:38px}
.btn-mapa{box-shadow:0 12px 30px rgba(7,18,63,.35)}
.lst .l2:has(.dist){white-space:normal}.lst .dist{white-space:nowrap}
.lst .app svg,.lst .badge.aca svg{vertical-align:-3px}.lst .badge.aca{display:inline-flex;align-items:center;gap:5px}
/* Una sola academia: tarjeta horizontal a todo el ancho (antes dejaba dos tercios de la fila vacíos) */
@media(min-width:901px){#gridAca:has(>.lst:only-child){grid-template-columns:minmax(0,1fr)}
  #gridAca>.lst:only-child{display:grid;grid-template-columns:minmax(0,380px) minmax(0,1fr);padding:0;align-items:center}
  #gridAca>.lst:only-child .lb{padding:26px 34px}#gridAca>.lst:only-child .l1 b{font-size:24px}}
.lst.aca .foto img{object-fit:contain;background:var(--azul-suave)}
/* ═════════ 4. ficha ═════════ */
.galeria{border-radius:22px;grid-template-rows:215px 215px}
.galeria.una{grid-template-rows:380px}
/* con solo dos fotos, la segunda llena la columna (dejaba medio cuadro vacío) */
@media(min-width:641px){.galeria:not(.una)>:nth-child(2):last-child{grid-row:1/3}}
.wrap h1{letter-spacing:-.02em}
.datos li svg{color:var(--azul);flex:none;margin-top:1px}
.politica{margin-top:26px}
.acc-local .btn:not(.dark){background:#fff;color:var(--azul-osc);border:1.5px solid var(--azul);width:auto;flex:0 1 auto;padding-left:22px;padding-right:22px}
.acc-local .btn:not(.dark):hover{background:var(--azul-suave)}
.wrap>.panel,.panel{border:1px solid #E8ECF8;border-radius:20px;box-shadow:0 1px 2px rgba(20,33,90,.05)}
.panel.resumen{box-shadow:0 14px 40px rgba(20,33,90,.12)}
@media(max-width:640px){.galeria.una{grid-template-rows:240px}}
/* ═════════ 5. páginas de cuenta y modo anfitrión ═════════ */
body:is(.pcg-cta,.pcg-msj){background:var(--anf-fondo)}
body:is(.pcg-cta,.pcg-msj) .cl-banda{display:none}
/* el pie queda abajo aunque la página sea corta */
body:is(.pcg-cta,.pcg-msj),body.pcg-anf:not(.pcg-chat){min-height:100vh;display:flex;flex-direction:column}
body:is(.pcg-cta,.pcg-msj)>main,body.pcg-anf:not(.pcg-chat)>main{flex:1 0 auto;width:100%}
body:is(.pcg-cta,.pcg-msj)>main{padding-top:28px;padding-bottom:24px}
body:is(.pcg-cta,.pcg-msj) footer.pie,body.pcg-anf footer.pie{background:#fff;color:var(--anf-tenue);border-top:1px solid var(--anf-borde);margin-top:40px}
body:is(.pcg-cta,.pcg-msj) footer.pie::before,body.pcg-anf footer.pie::before,body:is(.pcg-cta,.pcg-msj) .pie-cols,body.pcg-anf .pie-cols{display:none}
body:is(.pcg-cta,.pcg-msj) .pie-bajo,body.pcg-anf .pie-bajo{border-top:0;color:var(--anf-tenue)}
body:is(.pcg-cta,.pcg-msj) .pie-bajo a,body.pcg-anf .pie-bajo a{color:var(--anf-tenue)}
body:is(.pcg-cta,.pcg-msj) .pie-bajo a:hover,body.pcg-anf .pie-bajo a:hover{color:var(--azul-osc)}
/* en escritorio "Modo anfitrión" ya está en la barra; el botón flotante tapaba el menú del perfil */

.va{max-width:1280px}
.va-kpi,.va-panel{border-radius:18px;box-shadow:0 1px 2px rgba(20,33,90,.05)}
.va-kpi-v b{font-size:30px;letter-spacing:-.02em}
.va-cab h1{font-size:32px;letter-spacing:-.02em}








.ai-acc-g{grid-template-columns:repeat(2,minmax(0,1fr))}
.ai-acc-g a{flex-direction:row;text-align:left;background:var(--azul-suave);border-radius:12px;padding:8px;font-weight:700;color:var(--anf-texto);min-height:44px}
.ai-acc-g a span{width:36px;height:36px;flex:none}
@media(max-width:900px){.lst-grid{gap:18px}.lst .l1 b{font-size:16.5px}}
@media(max-width:600px){.va-cab h1{font-size:26px}.va-kpi-v b{font-size:24px}
  .ai-acc-g a{font-size:12.5px;gap:6px}}
"""
