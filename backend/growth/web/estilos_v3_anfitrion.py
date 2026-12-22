"""Rediseño web v3 (dic-2026, aprobado por gerencia): modo anfitrión (ola 5).

Va al FINAL de `ui.CSS` (después de `estilos_v2`): gana en la cascada.
Referencia: docs/plan/PLAN_EJECUCION_REDISENO_V3.md.

Un solo lenguaje para TODAS las vistas del anfitrión: superficie #F6F8FC,
tarjetas blancas con borde #E5E9F5 y radio 18, selección en #3056ED, íconos
en cuadrado de color SEMÁNTICO sólido (v4.1: azul agenda, verde cobros, ámbar
pendientes, índigo métricas, rojo deuda; tinte azul solo en lo secundario),
barras azul suave con el día pico y hoy en azul de marca, mapa de calor en escala azul (`estilos_anfitrion.RAMPA`) y pastillas
de estado semánticas. Sin degradados oscuros ni bloques azules grandes.
"""

CSS = r"""
/* ═════════ V3 · MODO ANFITRIÓN ═════════ */
body.pcg-anf{--anf-fondo:#F6F8FC;--anf-texto:#1B2140;--anf-tenue:#5A6278;--anf-borde:#E5E9F5;--anf-linea:#E5E9F5;
  --anf-verde:#16804A;--anf-naranja:#9A4F08;--anf-rojo:#C13515;--anf-morado:#4F46E5;
  --ok-bg:#EAF7EF;--ok-fg:#16804A;--warn-bg:#FFF4E5;--warn-fg:#9A4F08;--bad-bg:#FEF0ED;--bad-fg:#C13515;
  background:#F6F8FC;color:#1B2140}
/* tarjetas: blancas, borde suave, radio 18 y sombra corta (v4.1) */
body.pcg-anf .panel,body.pcg-anf .va-kpi,body.pcg-anf .va-panel,body.pcg-anf .va-lat,body.pcg-anf .va-paso,
body.pcg-anf .ng-hero,body.pcg-anf .ng-card,body.pcg-anf .ng-cli,body.pcg-anf .ng-bono,body.pcg-anf .vn-mas,
body.pcg-anf .ai-panel,body.pcg-anf .vac-plan-card,body.pcg-anf .vn-sug{
  border:1px solid #E5E9F5;border-radius:18px;box-shadow:0 1px 2px rgba(27,33,64,.04),0 4px 14px rgba(27,33,64,.04)}
body.pcg-anf :is(.va-kpi,.vn-mas,.vac-tile,.ai-acc-g a,.anf-res-card,.ng-card){transition:box-shadow .16s,border-color .16s}
body.pcg-anf :is(.va-kpi,.vn-mas,.vac-tile,.ai-acc-g a,.anf-res-card):hover{border-color:#93AEFF;box-shadow:0 2px 4px rgba(27,33,64,.05),0 8px 22px rgba(48,86,237,.10)}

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
/* "+ Agregar cancha a un local" (Mis canchas): secundario destacado */
.va .btn.mc-agr{background:#F3F5FF;color:#2442C4;border:1px solid #93AEFF}
.va .btn.mc-agr{text-align:center;padding-left:10px;padding-right:10px}
.va .btn.mc-agr:hover,.va .mc-agr-m[open]>.btn.mc-agr{background:#3056ED;border-color:#3056ED;color:#fff}
.va .btn.peligro{color:#C13515;border-color:#FEF0ED}
/* íconos: cuadrado sólido del color semántico + trazo blanco; tinte azul en lo secundario */
.va-ic{border-radius:10px}
.va-ic.c-azul,.va-ic.vn-c-azul{background:#3056ED;color:#fff!important}
.va-ic.c-verde,.va-ic.vn-c-verde{background:#16804A;color:#fff!important}
.va-ic.c-naranja,.va-ic.vn-c-naranja{background:#D97706;color:#fff!important}
.va-ic.c-morado,.va-ic.vn-c-morado{background:#4F46E5;color:#fff!important}
.va-ic.c-rojo,.va-ic.vn-c-rojo{background:#C13515;color:#fff!important}
.va-ic.vcl-ic.naranja{background:#D97706}
.va-ic.c-tinta,.va-ic.c-claro,.va-ic.suave,.va-ic.vn-c-tinta,.va-ic.vn-c-claro{background:#E3E8FF;color:#2442C4!important}
.va-lat-it.sel .va-ic{background:#3056ED;color:#fff!important}
.vac-tile.lock .va-ic{background:#F6F8FC!important;color:#5A6278!important}
.va-aviso{border-radius:14px}
.va-aviso.info{background:#F3F5FF;border:1px solid #E3E8FF}
/* selección */
.va-seg{background:#fff;border:1px solid #E5E9F5;border-radius:999px}
.va-seg a{border-radius:999px;color:#5A6278}
.va-seg a.sel{background:#3056ED;color:#fff;box-shadow:none}
.va-seg a.sel i{background:#fff;color:#2442C4}
.va .va-seg button{border-radius:999px;color:#5A6278}
.va .va-seg button.sel{background:#3056ED;color:#fff;box-shadow:none}
.va .va-seg button.sel i{background:#fff;color:#2442C4}
/* v4.2 · una sola flecha para TODOS los desplegables, siempre a 12 px del borde */
body.pcg-anf select:not([multiple]):not([size]){-webkit-appearance:none;appearance:none;padding-right:34px;text-overflow:ellipsis;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='none' stroke='%235A6278' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round' d='M6 9l6 6 6-6'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 12px center;background-size:14px}
.vn-sel>svg{flex:none}.va-panel-acc,.vn-sel,.vn-sel select{min-width:0}
.va-lat-it.sel{background:#F3F5FF}
.vn-tabs a.sel{color:#3056ED;border-bottom-color:#3056ED}
.va-pill.gris{background:#F6F8FC;color:#5A6278}
.va-vacio-ic{background:#E3E8FF;color:#2442C4}
/* gráfico de barras: azul suave; el día pico y hoy en azul de marca; monto sobre cada barra */
.vn-bar i{background:#A5BBFF;border-radius:8px 8px 0 0}
.vn-bar.hoy i,.vn-bar.pico i{background:#3056ED}
.vn-bar-c .s{font-style:normal}.vn-graf.muchas .vn-bar-c .s{display:none}
@media(max-width:600px){.vn-bar-c .s{display:none}.vn-graf.muchas .vn-bar:not(.pico):not(.hoy) small{display:none}}
.vn-bar.hoy span{color:#2442C4}
.vn-ing-v{color:#3056ED;font-weight:800;letter-spacing:-.025em}
.aco-bar i{background:#A5BBFF;border-radius:8px 8px 0 0}
.aco-bar .pico i,.aco-bar div:last-child i{background:#3056ED}
/* mapa de calor (la rampa azul vive en estilos_anfitrion.RAMPA) */
.hm-c{border-radius:6px}
.hm-c:hover,.hm-c:focus{box-shadow:0 0 0 2px #2442C4}
/* planes (Academia / Pro): cabecera clara en vez del bloque degradado */
.vac-plan-top,.vc-plan-cab{background:#F3F5FF;color:#1B2140;border-bottom:1px solid #E3E8FF}
.vac-plan-top h2,.vc-plan-t h2{color:#1B2140!important}
.vac-plan-pill{background:#E3E8FF;color:#2442C4}
.vac-plan-pill.bad{background:#FEF0ED;color:#C13515}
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
