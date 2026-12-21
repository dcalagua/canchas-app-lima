"""Capa visual v2 de la web (21-dic-2026): lo ÚLTIMO de `ui.CSS`, gana.

Pedido del usuario: "se ve simple y feo". Mantiene la paleta azul del
diseñador y no cambia ningún flujo; ataca lo que hacía ver pobre la web:

1. portada con imagen (cancha de noche) y mensaje, el buscador encima;
2. ilustración de cancha POR DEPORTE donde no hay foto (antes un emoji sobre
   celeste): `comun.sinfoto(dep)` → `.sinfoto[data-dep]`;
3. tarjetas con la foto a sangre y el precio como dato principal;
4. páginas de cuenta (`body.pcg-cta`, y `.pcg-msj` en mensajes) y modo anfitrión: fondo suave, sin la
   franja del buscador y con el pie compacto (los enlaces legales y el Libro
   siguen en `.pie-bajo`);
5. ficha con galería alta y "Escribir al local" como acción secundaria: la
   principal es reservar.

Las ilustraciones son propias (SVG en `static/brand/cancha_*.svg`).
"""

DEPORTES_ILUSTRADOS = ("futbol", "futsal", "tenis", "padel", "pickleball", "voley", "basquet", "natacion")

_CANCHAS = "".join(
    f".sinfoto[data-dep={d}],.tn-sinfoto[data-dep={d}]{{background-image:url(/static/brand/cancha_{d}.svg)}}"
    for d in DEPORTES_ILUSTRADOS)

CSS = _CANCHAS + r"""
/* ═════════ V2 · 1. imagen por deporte (el emoji queda solo para lectores) ═════════ */
.sinfoto[data-dep],.lst .fotos .sinfoto[data-dep],#gridDesc .lst .sinfoto[data-dep],.viaje .vfoto .sinfoto[data-dep],.tn-sinfoto[data-dep]{font-size:0;background-size:cover;background-position:center;background-color:#2442C4}
.lst.pend .foto .sinfoto[data-dep]{filter:none}
#gridDesc .lst .foto:has(.sinfoto){aspect-ratio:16/10}
/* ═════════ 2. portada ═════════ */
.cl-banda.grande{background:#0B1A63 url(/static/brand/portada_noche.svg) center 30%/cover no-repeat;padding:64px 0 40px}
.cl-banda.grande::before,.cl-banda.grande::after{display:none}
.hero-tx{text-align:center;color:#fff;max-width:820px;margin-bottom:10px}
.hero-tx b{display:block;font-size:clamp(32px,4.6vw,56px);line-height:1.04;font-weight:800;letter-spacing:-.018em;text-wrap:balance;text-shadow:0 2px 24px rgba(7,18,63,.55)}
.hero-tx span{display:block;text-wrap:balance;margin-top:12px;font-size:clamp(15px,1.4vw,18px);font-weight:600;text-shadow:0 1px 12px rgba(7,18,63,.8)}
.cl-banda.grande .busq{max-width:860px;box-shadow:0 18px 50px rgba(7,18,63,.38)}
.cl-banda.grande .barra-filtros{max-width:860px}
.cl-banda.grande .barra-filtros .chip{box-shadow:0 2px 10px rgba(7,18,63,.25)}
.cl-banda.grande .filtros{background:#fff;color:var(--azul-osc)}.cl-banda.grande .filtros:hover{background:var(--azul-tinte)}
.cl-banda.grande .filtros .n{background:var(--azul);color:#fff}
@media(min-width:901px){.cl-banda.grande .barra-filtros{flex-wrap:nowrap}.cl-banda.grande .barra-filtros .qchips{flex-wrap:nowrap}.cl-banda.grande .barra-filtros .chip{white-space:nowrap}
  .cl-banda.grande .barra-filtros .qchips .chip:nth-child(n+6){display:none}}
.cl-fila-tabs .cab-tabs{padding-top:16px;padding-bottom:16px}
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
/* La misma ilustración no se repite idéntica: se alterna el encuadre */
.lst .foto .fotos:has(>.sinfoto[data-dep]){overflow:hidden}
.lst:nth-child(4n+2) .sinfoto[data-dep]{transform:scaleX(-1) scale(1.12)}
.lst:nth-child(4n+3) .sinfoto[data-dep]{transform:rotate(180deg) scale(1.3)}
.lst:nth-child(4n+4) .sinfoto[data-dep]{transform:scaleY(-1) scale(1.5)}
.lst .l2:has(.dist){white-space:normal}.lst .dist{white-space:nowrap}
.lst .app svg,.lst .badge.aca svg{vertical-align:-3px}.lst .badge.aca{display:inline-flex;align-items:center;gap:5px}
.ubic-mini{align-items:center;padding-top:20px}.ubic-mini>span:first-child{display:inline-flex;color:var(--azul)}
/* Una sola academia: tarjeta horizontal a todo el ancho (antes dejaba dos tercios de la fila vacíos) */
@media(min-width:901px){#gridAca:has(>.lst:only-child){grid-template-columns:minmax(0,1fr)}
  #gridAca>.lst:only-child{display:grid;grid-template-columns:minmax(0,380px) minmax(0,1fr);padding:0;align-items:center}
  #gridAca>.lst:only-child .lb{padding:26px 34px}#gridAca>.lst:only-child .l1 b{font-size:24px}}
.lst.aca .foto img{object-fit:contain;background:var(--azul-suave)}
/* ═════════ secciones comerciales de la portada (`main .marca`: le gana al <style> de legal/home.html) ═════════ */
main .marca .card,main .marca .prod,main .marca .lg-card{border-radius:18px}
main .marca .prod{border:1px solid #E8ECF8;box-shadow:0 1px 2px rgba(20,33,90,.05);padding:26px 26px 24px;transition:box-shadow var(--dur),transform var(--dur)}
main .marca .prod:hover{box-shadow:0 18px 40px rgba(20,33,90,.16);transform:translateY(-3px)}
main .marca .prod .pic{width:52px;height:52px;border-radius:14px;background:var(--azul-tinte);display:flex;align-items:center;justify-content:center}
main .marca .prod .pic svg{width:28px;height:28px}
main .marca .prod[data-tipo=pro]{background:linear-gradient(150deg,#0B1A63,#3056ED);border:0}
main .marca .prod .cta,main .marca .cta.chico{border-radius:999px;padding:11px 20px}
main .marca .banda-azul{background:linear-gradient(135deg,#0B1A63,#2442C4 60%,#3056ED)}
main .marca .banda-azul .card{border-radius:18px;padding:28px 30px;background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.22)}
main .marca .oscura{background:#0B1440}
main .marca section h2{letter-spacing:-.02em;font-size:clamp(26px,3.2vw,36px)}
main .marca .tienes-cancha{background:linear-gradient(90deg,rgba(11,26,99,.94),rgba(11,26,99,.45)),url(/static/brand/portada_noche.svg) center/cover!important;border-radius:28px!important}
main .marca .tienes-cancha .cta{background:#fff;color:var(--azul-osc)}main .marca .tienes-cancha .cta:hover{background:var(--azul-tinte)}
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
@media(min-width:901px){.perf-host{display:none}}
.va{max-width:1280px}
.va-kpi,.va-panel{border-radius:18px;box-shadow:0 1px 2px rgba(20,33,90,.05)}
.va-kpi-v b{font-size:30px;letter-spacing:-.02em}
.va-cab h1{font-size:32px;letter-spacing:-.02em}
.ai-hero{background:linear-gradient(90deg,rgba(11,26,99,.92),rgba(11,26,99,.35) 60%,rgba(11,26,99,.05)),#0B1A63 url(/static/brand/portada_noche.svg) center 42%/cover no-repeat;border-radius:0;padding:52px 0 112px}
.ai-hero:after,.ai-cuerpo:before{display:none}
.ai-hero h1{font-size:40px;letter-spacing:-.018em;text-shadow:0 2px 20px rgba(7,18,63,.6)}
.ai-hero p{font-weight:600;text-shadow:0 1px 10px rgba(7,18,63,.8)}
.ai-kpis{margin-top:-72px}
.ai-kpi{border-radius:18px;padding:22px;box-shadow:0 14px 36px rgba(20,33,90,.14)}
.ai-kpi .ai-kpi-t b{font-size:34px;letter-spacing:-.02em}
.ai-ic{width:42px;height:42px;border-radius:12px}
.ai-acc-g{grid-template-columns:repeat(2,minmax(0,1fr))}
.ai-acc-g a{flex-direction:row;text-align:left;background:var(--azul-suave);border-radius:12px;padding:8px;font-weight:700;color:var(--anf-texto);min-height:44px}
.ai-acc-g a span{width:36px;height:36px;flex:none}
@media(max-width:900px){.cl-banda.grande{padding:36px 0 18px}.hero-tx{margin-bottom:6px}.lst-grid{gap:18px}.lst .l1 b{font-size:16.5px}}
@media(max-width:600px){.ai-hero{padding:30px 0 96px}.ai-hero h1{font-size:30px}.ai-kpi{padding:14px}.ai-kpi .ai-kpi-t b{font-size:24px}.ai-ic{width:34px;height:34px}.va-cab h1{font-size:26px}.va-kpi-v b{font-size:24px}
  .ai-acc-g a{font-size:12.5px;gap:6px}}
"""
