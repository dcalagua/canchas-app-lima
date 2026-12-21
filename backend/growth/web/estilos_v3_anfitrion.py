"""Rediseño web v3 (dic-2026, aprobado por gerencia): modo anfitrión (ola 5).

Va al FINAL de `ui.CSS` (después de `estilos_v2`): gana en la cascada.
Referencia: docs/plan/PLAN_EJECUCION_REDISENO_V3.md.

Un solo lenguaje para TODAS las vistas del anfitrión: superficie #F6F8FC,
tarjetas blancas con borde #E5E9F5 y radio 18, selección en #3056ED, íconos
sobre tinte (nunca cuadrados de color sólido), barras neutras con el día pico
en azul, mapa de calor en escala azul (`estilos_anfitrion.RAMPA`) y pastillas
de estado semánticas. Sin degradados oscuros ni bloques azules grandes.
"""

CSS = r"""
/* ═════════ V3 · MODO ANFITRIÓN ═════════ */
body.pcg-anf{--anf-fondo:#F6F8FC;--anf-texto:#1B2140;--anf-tenue:#5A6278;--anf-borde:#E5E9F5;--anf-linea:#E5E9F5;
  --anf-verde:#16804A;--anf-naranja:#9A4F08;--anf-rojo:#C13515;--anf-morado:#3056ED;
  --ok-bg:#EAF7EF;--ok-fg:#16804A;--warn-bg:#FFF4E5;--warn-fg:#9A4F08;--bad-bg:#FEF0ED;--bad-fg:#C13515;
  background:#F6F8FC;color:#1B2140}
/* tarjetas: blancas, borde suave, radio 18, sin sombra pesada */
body.pcg-anf .panel,body.pcg-anf .va-kpi,body.pcg-anf .va-panel,body.pcg-anf .va-lat,body.pcg-anf .va-paso,
body.pcg-anf .ng-hero,body.pcg-anf .ng-card,body.pcg-anf .ng-cli,body.pcg-anf .ng-bono,body.pcg-anf .vn-mas{
  border:1px solid #E5E9F5;border-radius:18px;box-shadow:none}

.va{max-width:1280px}
.va-cab h1{font-size:30px;font-weight:800;letter-spacing:-.025em}
.va-kpi-v b{font-size:28px;font-weight:800;letter-spacing:-.025em}
.va-kpi-c{font-weight:600;font-size:13.5px}
/* botones del anfitrión: primario azul, secundario blanco, nada oscuro */
.va .btn{border-radius:12px;font-weight:700}
.va .btn.sec{border-color:#CFD7EC;color:#1B2140}
.va .btn.sec:hover{background:#F3F5FF;border-color:#3056ED;color:#2442C4}
.va .btn.oscuro{background:#F3F5FF;color:#2442C4;border:1px solid #E3E8FF}
.va .btn.oscuro:hover{background:#E3E8FF}
.va .btn.peligro{color:#C13515;border-color:#FEF0ED}
/* íconos: tinte + trazo del tono (nunca cuadrados sólidos) */
.va-ic{border-radius:10px}
.va-ic.c-azul,.va-ic.c-morado,.va-ic.c-tinta,.va-ic.c-claro,.va-ic.suave,
.vn-c-azul,.vn-c-morado,.vn-c-tinta,.vn-c-claro{background:#E3E8FF;color:#2442C4!important}
.va-ic.c-verde,.vn-c-verde{background:#EAF7EF;color:#16804A!important}
.va-ic.c-naranja,.vn-c-naranja{background:#FFF4E5;color:#9A4F08!important}
.va-ic.c-rojo,.vn-c-rojo{background:#FEF0ED;color:#C13515!important}
.va-lat-it.sel .va-ic{background:#3056ED;color:#fff!important}
.vac-tile.lock .va-ic{background:#F6F8FC!important;color:#5A6278!important}
.va-aviso{border-radius:14px}
.va-aviso.info{background:#F3F5FF;border:1px solid #E3E8FF}
/* selección */
.va-seg{background:#fff;border:1px solid #E5E9F5;border-radius:999px}
.va-seg a{border-radius:999px;color:#5A6278}
.va-seg a.sel{background:#3056ED;color:#fff;box-shadow:none}
.va-seg a.sel i{background:rgba(255,255,255,.22);color:#fff}
.va-lat-it.sel{background:#F3F5FF}
.vn-tabs a.sel{color:#3056ED;border-bottom-color:#3056ED}
.va-pill.gris{background:#F6F8FC;color:#5A6278}
.va-vacio-ic{background:#E3E8FF;color:#2442C4}
/* gráfico de barras: neutro, el día pico en azul */
.vn-bar i{background:#CFD7EC;border-radius:8px 8px 0 0}
.vn-bar.hoy i{background:#CFD7EC}
.vn-bar.pico i{background:#3056ED}
.vn-bar.hoy span{color:#2442C4}
.vn-ing-v{color:#1B2140;font-weight:800;letter-spacing:-.025em}
.aco-bar i{background:#CFD7EC;border-radius:8px 8px 0 0}
.aco-bar div:last-child i{background:#3056ED}
/* mapa de calor (la rampa azul vive en estilos_anfitrion.RAMPA) */
.hm-c{border-radius:6px}
.hm-c:hover,.hm-c:focus{box-shadow:0 0 0 2px #2442C4}
/* planes (Academia / Pro): cabecera clara en vez del bloque degradado */
.vac-plan-top,.vc-plan-cab{background:#F3F5FF;color:#1B2140;border-bottom:1px solid #E3E8FF}
.vac-plan-top h2,.vc-plan-t h2{color:#1B2140!important}
.vac-plan-pill{background:#E3E8FF;color:#2442C4}
.vac-plan-pill.bad{background:#FEF0ED;color:#C13515}
.vac-plan-card{box-shadow:none;border-color:#E5E9F5}
.ng-tip{background:#1B2140}
/* íconos de línea dentro de botones y avisos (reemplazan emojis) */
.anf-ib{flex:none;vertical-align:-3px;margin-right:6px}
.cc-actual.sin .ico{color:#9A4F08;display:inline-flex}
/* tablero: accesos rápidos (anula la capa v2) */
.ai-acc-g a{background:#F6F8FC;color:#1B2140;font-size:13.5px;gap:8px}
@media(max-width:600px){.va-cab h1{font-size:25px}.va-kpi-v b{font-size:22px}.ai-acc-g a{font-size:13px;gap:8px}}
/* v3.5 · aviso de que hay más pestañas a los lados (lo activa `bordesTabs()` de JS_NAV) */
@media(max-width:900px){
  .anf-nav.mas-der::after,.anf-nav.mas-izq::before{content:"";position:sticky;flex:0 0 32px;align-self:stretch;pointer-events:none;z-index:1}
  .anf-nav.mas-der::after{right:0;margin-left:-32px;background:linear-gradient(90deg,rgba(255,255,255,0),#fff 85%)}
  .anf-nav.mas-izq::before{left:0;margin-right:-32px;background:linear-gradient(270deg,rgba(255,255,255,0),#fff 85%)}
}
/* v4 · calendario: los días quedan fijos bajo la barra al bajar (necesita que ningún ancestro
   sea contenedor de scroll: `clip` recorta igual que `hidden` sin serlo) */
.mc-calp{overflow:visible;overflow:clip}
.mc-scroll{overflow:visible}
.mc-cal-cab{top:var(--cab-h,73px);z-index:5}
/* vista Día con muchas canchas: se desplaza a los lados, con su propio alto para conservar los encabezados */
@media(min-width:701px){
  .mc-scroll.ancho{overflow:auto;max-height:calc(100vh - var(--cab-h,73px) - 24px)}
  .mc-scroll.ancho .mc-cal-cab{top:0}
}
/* v4 · Ingresos y Clientes */
@media(min-width:601px){.va .acciones .cc-rec{flex:none;width:auto}}
.cc-app{margin:10px 0 0;font-size:13.5px}.cc-app a{color:#2442C4;font-weight:700}
.vn-buscar{margin:0}
#cliRes[aria-busy=true]{opacity:.55}
.vn-pag{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 4px 2px;color:#5A6278;font-size:14px}
.vn-pag .btn[aria-disabled=true]{opacity:.45;pointer-events:none}
"""
