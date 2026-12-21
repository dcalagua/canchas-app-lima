"""Rediseño web v3 (dic-2026, aprobado por gerencia): base, cabecera pública,
pie, explorador y ficha.

Va al FINAL de `ui.CSS` (después de `estilos_v2`): gana en la cascada sin
reescribir las reglas de antes. Referencia: docs/plan/PLAN_EJECUCION_REDISENO_V3.md
y el prototipo aprobado.

Qué cambia frente al rediseño azul y a la capa v2:
1. cabecera BLANCA fija con línea de acento azul (antes barra azul sólida);
2. sin banner oscuro: buscador flotante blanco + categorías con subrayado azul
   y el catálogo en el primer pantallazo;
3. barra inferior fija en el celular (`ui.barra_movil`);
4. pie claro en 4 columnas + fila legal;
5. tarjetas del explorador sin caja (foto 4:3, precio protagonista) y mapa
   dividido;
6. ficha: galería de mosaico, dos columnas y tarjeta de reserva fija.

Paleta (tokens de `ui.TOKENS`): azul #3056ED · hover #2442C4 · tinte #E3E8FF ·
suave #F3F5FF · tinta #1B2140 · secundario #5A6278 (5,9:1 sobre blanco) ·
bordes #E5E9F5 / #CFD7EC · superficie #F6F8FC · verde #16804A solo estados.
Las ilustraciones por deporte (`.sinfoto[data-dep]`) siguen en `estilos_v2`.
"""

CSS = r"""
/* ═════════ V3 · 1. cabecera pública ═════════ */
.cl-barra{background:rgba(255,255,255,.97);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);color:var(--noche);border-top:3px solid var(--azul);border-bottom:1px solid var(--trazo);box-shadow:none;z-index:40}
.cl-barra .cab{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);grid-template-areas:none;align-items:center;gap:16px;height:73px;padding-top:0;padding-bottom:0}
.cl-barra .cab>*{grid-row:1}
.cl-barra .cab-logo{grid-column:1;grid-area:auto;height:auto;min-width:0}
.cl-barra .cab-links,.cl-barra .cab-mini{grid-column:2;grid-area:auto}
.cl-barra .cab-der{grid-column:3;grid-area:auto;justify-self:end;gap:8px;margin-left:0}
.wm-cl{gap:10px}.wm-cl .wm-ico{height:34px}.wm-cl .wm-txt{height:15px}
.cl-barra .wm,.cl-barra .wm span{color:var(--noche)}
.cab-links{flex:none;gap:4px}
.cab-links a{color:var(--tenue);font-weight:600;font-size:14.5px;padding:9px 15px;border-radius:999px;transition:background var(--dur),color var(--dur)}
.cab-links a:hover{background:var(--gris);color:var(--noche)}
.cab-links a.sel{color:var(--azul);background:var(--azul-suave);font-weight:700}
.cl-barra .cab-mini{display:none;justify-content:center;min-width:0}
.cl-barra .cab.chica .cab-links{display:none}
.cl-barra .cab.chica .cab-mini,.cl-barra .cab.simple .cab-mini{display:flex}
.cl-barra .cab-der a.host{color:var(--azul-osc);border:1px solid var(--azul-tinte);background:var(--azul-suave);font-weight:700;padding:8px 15px;font-size:13.5px;min-height:40px;transition:background var(--dur)}
.cl-barra .cab-der a.host:hover{background:var(--azul-tinte)}
.cab-ic{width:40px;height:40px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:var(--noche);position:relative;flex:none;text-decoration:none;transition:background var(--dur)}
.cab-ic:hover{background:var(--gris)}
.cab-ic svg{width:20px;height:20px}
.cab-ic .pt{position:absolute;top:3px;right:1px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;background:var(--azul);color:#fff;font-size:12px;font-weight:800;display:inline-flex;align-items:center;justify-content:center}
.cab-ic .pt[hidden],.bdg[hidden]{display:none}
.bdg{background:var(--azul);color:#fff;border-radius:999px;font-size:12px;font-weight:800;padding:1px 7px;margin-left:auto}
.usr-pill{display:inline-flex;align-items:center;gap:10px;padding:5px 6px 5px 13px;border:1px solid var(--borde-fuerte);border-radius:999px;background:#fff;cursor:pointer;color:var(--noche);min-height:44px;font-family:inherit;transition:box-shadow var(--dur)}
.usr-pill:hover,.usr-pill[aria-expanded=true]{box-shadow:var(--sombra-md)}
.usr-pill>svg{width:16px;height:16px;flex:none}
.usr-pill .av{width:32px;height:32px;border-radius:50%;overflow:hidden;background:var(--azul);color:#fff;display:inline-flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;flex:none}
.usr-pill .av img{width:100%;height:100%;object-fit:cover;display:block}
.usr-pill .av .ini{display:inline-flex;align-items:center;justify-content:center;width:100%;height:100%}
.usr-pill .av svg{width:18px!important;height:18px!important}
.entrar-pill{background:var(--azul);border:0;min-height:40px;font-size:13.5px;padding:0 18px}
.entrar-pill:hover{background:var(--azul-osc)}
.cl-barra a:focus-visible,.cl-barra button:focus-visible{outline:3px solid rgba(48,86,237,.45);outline-offset:2px}
.menu-panel{top:54px;border:1px solid var(--trazo);border-radius:14px;box-shadow:var(--sombra-lg)}
.menu-panel a svg,.menu-panel button svg{color:var(--tenue);flex:none}
.menu-panel a:hover,.menu-panel button:hover{background:var(--gris)}
/* pastilla chica del buscador (páginas interiores y barra compacta) */
.cl .busq-mini,.cl-barra .busq-mini{background:#fff;border:1px solid var(--borde-fuerte);height:46px;padding:0 7px 0 18px;box-shadow:var(--sombra-sm);gap:0;transition:box-shadow var(--dur)}
.cl .busq-mini:hover{box-shadow:var(--sombra-md)}
.cl .busq-mini span{font-weight:600;font-size:13.5px;color:var(--noche);padding:0 13px 0 0;gap:0}
.cl .busq-mini span+span{border-left:1px solid var(--borde-fuerte);padding-left:13px}
.cl .busq-mini span svg{display:none}
.cl .busq-mini>i:last-child{width:32px;height:32px;padding:0;border-radius:50%;background:var(--azul);margin-left:2px}
.cl .busq-mini>i:last-child b{display:none}
/* ═════════ 2. buscador flotante (sin banner) ═════════ */
.cl-banda,.cl-banda.grande{background:#fff none}
.cl-banda.grande{padding:18px 0}
.cl-banda.grande::before,.cl-banda.grande::after{display:none}
.cl .busq,.cl-banda.grande .busq{border:1px solid var(--borde-fuerte);border-radius:999px;height:64px;max-width:860px;box-shadow:var(--sombra-pill);padding:0 8px}
.cl .busq:hover{box-shadow:var(--sombra-pill)}
.cl .busq:focus-within{background:#fff}
.cl .busq .seg{border-radius:999px;padding:0 22px}
.cl .busq .seg:hover{background:#EDF1FC}
.cl .busq .seg small{font-size:12px;font-weight:700;color:var(--noche);margin-bottom:2px;gap:0}
.cl .busq .seg small svg{display:none}
.cl .busq .seg input{font-size:14px;color:var(--noche)}
.cl .busq .seg+.seg:before{background:var(--borde-fuerte)}
.cl .busq .lupa{background:linear-gradient(135deg,#3056ED 0%,#2442C4 100%);height:46px;border-radius:999px;padding:0 20px;margin:0 0 0 4px;font-size:14.5px;transition:filter var(--dur)}
.cl .busq .lupa:hover{background:linear-gradient(135deg,#3056ED 0%,#2442C4 100%);filter:brightness(.95)}
.sug{top:72px;border-radius:24px;border:1px solid var(--trazo);box-shadow:var(--sombra-lg)}
.sug .it .ic{background:var(--azul-suave);color:var(--azul)}
.sug .it:hover{background:var(--gris)}
/* ═════════ 3. categorías por deporte + Filtros ═════════ */
.cl-fila-tabs{background:#fff;border-bottom:1px solid var(--trazo)}
.cl-fila-in{display:flex;align-items:center;gap:18px;height:74px;min-width:0}
.cl-fila-tabs .cab-tabs{flex:1;min-width:0;justify-content:flex-start;align-items:stretch;gap:30px;height:100%;padding:0;margin:0;border-top:0}
.cl-cats .cat{flex-direction:column;justify-content:center;gap:6px;height:100%;padding:0 2px;border:0;border-radius:0;background:transparent;box-shadow:none;color:var(--tenue);font-size:12px;font-weight:600;flex:none}
.cl-cats .cat .ico{color:inherit;font-size:22px;display:inline-flex;filter:none;transition:none}
.cl-cats .cat .ico svg{width:23px;height:23px;stroke-width:1.75}
.cl-cats .cat:hover{color:var(--noche)}.cl-cats .cat:hover .ico{transform:none}
.cl-cats .cat:hover:after{content:"";position:absolute;left:0;right:0;bottom:0;height:2px;background:var(--borde-fuerte)}
.cl-cats .cat.sel{color:var(--azul);font-weight:700}
.cl-cats .cat.sel:after{content:"";position:absolute;left:0;right:0;bottom:0;height:2.5px;background:var(--azul);border-radius:2px 2px 0 0}
.cl-fila-in .barra-filtros{flex:none;padding:0;width:auto;max-width:none;gap:0}
.cl-fila-in .barra-filtros .qchips{display:none}
.cl-fila-in .filtros{height:44px;min-height:44px;border:1px solid var(--borde-fuerte);border-radius:14px;background:#fff;color:var(--noche);font-size:13px;font-weight:600;padding:0 16px;gap:8px;transition:border-color var(--dur),color var(--dur)}
.cl-fila-in .filtros:hover{border-color:var(--azul);color:var(--azul);background:#fff}
.cl-fila-in .filtros.on{border-color:var(--azul);box-shadow:inset 0 0 0 1px var(--azul);color:var(--azul-osc)}
.cl-fila-in .filtros .n{background:var(--azul);color:#fff;margin-left:0}
/* ═════════ 4. barra inferior del celular ═════════ */
.tabbar,.tabbar-esp{display:none}
/* ═════════ 5. pie claro ═════════ */
footer.pie{background:var(--gris);color:var(--tenue);border-top:1px solid var(--trazo);margin-top:56px;font-size:13.5px;overflow:visible}
footer.pie::before{display:none}
.pie-cols{grid-template-columns:1.3fr 1fr 1fr 1fr;padding:40px 0 28px;gap:28px}
.pie-cols h4{color:var(--noche);font-size:13.5px;font-weight:800;margin:0 0 12px}
.pie-cols a{color:var(--tenue);font-weight:500;font-size:13.5px;margin:9px 0}
.pie-cols a:hover{color:var(--azul);text-decoration:underline}
.wm-apilado{margin-bottom:12px}.wm-apilado img{width:132px;height:auto}
.pie-lema{font-size:14px;color:var(--noche);font-weight:700;margin-bottom:6px}
.pie-deps{font-size:13.5px;line-height:1.6;color:var(--tenue)}
.pie-redes{font-size:13px;color:var(--tenue);margin-top:16px}
.pie-redes a{background:#fff;color:var(--azul);border:1px solid var(--trazo)}
.pie-redes a:hover{background:var(--azul-suave);color:var(--azul-osc)}
.pie-cols a.libro{display:inline-flex;align-items:center;gap:6px;background:#fff;color:#B3261E;border:1px solid #F1C8C3;border-radius:10px;font-size:12.5px;font-weight:700;padding:6px 12px 6px 8px;margin-top:6px}
.pie-cols a.libro:hover{background:#FEF0ED;color:#B3261E;text-decoration:none}
.pie-cols a.libro svg path:first-child{fill:none}
.pie-bajo{border-top:1px solid var(--borde-fuerte);color:var(--tenue);font-size:13px;padding:18px 0 22px}
.pie-bajo a{color:var(--tenue)}.pie-bajo a:hover{color:var(--azul)}
.pie-bajo a.libro-b{color:#B3261E;font-weight:700;gap:5px;margin-right:0}
/* ═════════ 6. explorador: título, tarjetas sin caja y mapa dividido ═════════ */
.expl-cab{padding:24px 0 0}
.expl-cab h1{font-size:26px;letter-spacing:-.02em;line-height:1.2}
.expl-cab .sub{margin:4px 0 0;color:var(--tenue);font-size:14.5px}
.ubic-mini{padding-top:12px;color:var(--tenue);font-weight:600;font-size:13.5px}
.ubic-mini button{color:var(--azul)}
.tit{margin:26px 0 16px}
.tit h2,.grupo-aca .tit h2,#descubiertas .tit h2{color:var(--noche);font-size:22px;font-weight:800;letter-spacing:-.02em}
.grupo-pais,.grupo-aca,#descubiertas{margin-bottom:40px}
.lst-grid{grid-template-columns:repeat(4,minmax(0,1fr));gap:30px 22px}
@media(max-width:1180px){.lst-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
.expl.con-mapa .lst-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
.lst{display:flex;flex-direction:column;gap:10px;background:transparent;border:0;border-radius:0;box-shadow:none;padding:0;overflow:visible;transition:none}
.lst:hover{box-shadow:none;transform:none}
.lst .foto{border-radius:14px;aspect-ratio:4/3;background:var(--gris)}
.lst .foto img{transition:transform .4s cubic-bezier(.2,.8,.2,1)}.lst:hover .foto img{transform:scale(1.04)}
.lst .lb{padding:0;gap:2px}
.lst .l1 b{font-size:15px;font-weight:700;letter-spacing:0;color:var(--noche)}
.lst .rate{font-size:13.5px;font-weight:600;color:var(--noche)}
.lst .l2{font-size:13.5px;color:var(--tenue);font-weight:500}
.lst .l3{margin-top:4px}.lst .l3 b{font-size:15px;font-weight:800;color:var(--noche)}
.lst .badge{top:12px;left:12px;background:rgba(255,255,255,.94);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);color:var(--ok-fg);font-size:12px;font-weight:700;padding:5px 10px;box-shadow:0 2px 8px rgba(27,33,64,.14)}
.lst .badge.pend{background:rgba(255,255,255,.94);color:var(--noche)}
.lst .badge.aca{background:rgba(255,255,255,.94);color:var(--azul-osc)}
.lst .corazon{top:10px;right:10px;width:34px;height:34px;border-radius:50%;background:transparent;box-shadow:none}
.lst .corazon svg{width:23px;height:23px;fill:rgba(27,33,64,.45);stroke:#fff;stroke-width:2}
.lst .corazon.on{background:transparent}.lst .corazon.on svg{fill:var(--corazon);stroke:#fff}
.lst .dist:not(:empty){display:inline-block;font-size:12px;font-weight:700;color:var(--azul-osc);background:var(--azul-suave);padding:3px 8px;border-radius:999px}
.lst .flecha{width:30px;height:30px;box-shadow:0 2px 8px rgba(27,33,64,.18);color:var(--noche)}
.lst .dots{bottom:10px;gap:5px}
.lst .l3 .app{border:0;background:var(--azul-suave);color:var(--azul-osc);border-radius:999px;padding:6px 11px;font-size:12.5px}
@media(min-width:901px){#gridAca>.lst:only-child{border:1px solid var(--trazo);border-radius:18px;overflow:hidden;gap:0}
  #gridAca>.lst:only-child .foto{border-radius:0}}
.btn-mapa{background:var(--noche);padding:13px 22px;font-size:14px;font-weight:700;gap:8px;box-shadow:0 8px 24px rgba(27,33,64,.28);transition:transform var(--dur),background var(--dur)}
.btn-mapa:hover{background:var(--azul)}
@media(min-width:901px){
  .expl.con-mapa{grid-template-columns:minmax(0,1.15fr) minmax(380px,.85fr);gap:28px}
  .expl.con-mapa .mapa-lado{top:92px}
  .expl.con-mapa .mapa-lado .mapa{height:calc(100vh - 108px);min-height:420px;border-radius:18px;border:1px solid var(--trazo)}
}
.pin-precio{font-size:13.5px;padding:6px 12px;border:1px solid rgba(27,33,64,.12);box-shadow:0 3px 10px rgba(27,33,64,.2);transition:background var(--dur),color var(--dur)}
.pin-precio:hover,.leaflet-marker-icon:focus .pin-precio,.leaflet-marker-icon.sel .pin-precio{background:var(--azul);color:#fff;border-color:var(--azul)}
.pin-precio.yo{background:var(--noche);border-color:var(--noche);color:#fff}
.leaflet-popup-content-wrapper{border-radius:18px;box-shadow:var(--sombra-lg)}
/* ═════════ móvil ═════════ */
@media(max-width:900px){
  .cl-barra .cab{height:60px;gap:8px;grid-template-columns:minmax(0,1fr) auto}
  .cl-barra .cab-der{grid-column:2}
  .cl-barra .cab-links,.cl-barra .cab.simple .cab-mini,.cl-barra .cab .cab-mini{display:none}
  .wm-cl .wm-ico{height:30px}.wm-cl .wm-txt{height:13px}
  .cl-banda.grande{padding:12px 0}
  .cl .busq,.cl-banda.grande .busq{height:56px;padding:0 6px}
  .cl .busq .seg{padding:0 12px}.cl .busq .seg small{font-size:12px}
  .cl .busq .lupa{width:42px;height:42px;padding:0;margin:0}
  .cl-fila-in{height:66px;gap:10px}
  .cl-fila-tabs .cab-tabs{gap:22px;margin:0;padding:0}
  .expl-cab{padding-top:18px}.expl-cab h1{font-size:21px}
  .tit h2,.grupo-aca .tit h2,#descubiertas .tit h2{font-size:19px}
  .lst-grid,.expl.con-mapa .lst-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 14px}
  .pie-cols{grid-template-columns:1fr 1fr;padding-top:32px}
  /* barra inferior fija */
  .tabbar{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));position:fixed;left:0;right:0;bottom:0;height:calc(62px + env(safe-area-inset-bottom,0px));padding-bottom:env(safe-area-inset-bottom,0px);background:#fff;border-top:1px solid var(--trazo);z-index:35}
  .tabbar a{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;color:var(--tenue);text-decoration:none;font-size:12px;font-weight:600;min-width:0}
  .tabbar a svg{width:21px;height:21px}
  .tabbar a.sel{color:var(--azul);font-weight:700}
  .tabbar-esp{display:block;height:calc(62px + env(safe-area-inset-bottom,0px))}
  .btn-mapa{bottom:calc(76px + env(safe-area-inset-bottom,0px));padding:11px 18px;font-size:13px}
  body:not(.con-barra):not(.pcg-chat):not(.pcg-anf) .toast{bottom:calc(80px + env(safe-area-inset-bottom,0px))}
}
@media(max-width:640px){
  .lst-grid,.expl.con-mapa .lst-grid{grid-template-columns:minmax(0,1fr);gap:26px}
  .cl-fila-in .filtros{width:44px;padding:0;justify-content:center;border-radius:50%}
  .cl-fila-in .filtros .tx{display:none}
  .cl-fila-in .filtros .n{position:absolute;margin:-26px 0 0 26px}
}
@media(max-width:560px){.pie-cols{grid-template-columns:1fr}.cab-ic{display:none}.usr-pill{padding-left:10px;gap:8px}}
@media(max-width:899px){body.pcg-chat .tabbar,.tabbar-esp{display:none}}
/* ═════════ 7. ficha del local ═════════ */
.fx{padding-top:26px}
.fx-cab h1{font-size:30px;letter-spacing:-.02em;line-height:1.15}
.fx-meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:10px 0 18px;font-size:14px;color:var(--tenue)}
.fx-meta a{font-weight:700;color:var(--azul);text-decoration:underline;text-underline-offset:3px}
.fx-lugar{display:inline-flex;align-items:center;gap:5px;min-width:0}.fx-lugar svg{color:var(--azul);flex:none}
.galeria{grid-template-columns:2fr 1fr;grid-template-rows:175px 175px;gap:8px;border-radius:18px;overflow:hidden}
.galeria.bento{grid-template-columns:2fr 1fr 1fr}
.galeria.par{grid-template-columns:1fr 1fr;grid-template-rows:350px}.galeria.par>*{grid-row:auto!important}
.galeria.una{grid-template-columns:1fr;grid-template-rows:350px}
.galeria img{transition:filter var(--dur)}.galeria img:hover{filter:brightness(.92)}
.fx-dos{grid-template-columns:minmax(0,1.55fr) minmax(330px,385px);gap:56px;margin-top:8px;align-items:start}
.fx-col{min-width:0}.fx-solo{max-width:760px}
.fx-host{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:24px 0;border-bottom:1px solid var(--trazo)}
.fx-av{width:48px;height:48px;border-radius:50%;background:var(--azul);color:#fff;display:inline-flex;align-items:center;justify-content:center;font-weight:800;font-size:19px;flex:none}
.fx-host-tx{flex:1;min-width:160px;display:flex;flex-direction:column;gap:2px}
.fx-host-tx b{font-size:17px;font-weight:800;color:var(--noche)}.fx-host-tx span{font-size:13.5px;color:var(--tenue)}
.fx-host .acciones{margin:0;flex:none;gap:8px}
.fx-host .acciones .btn{flex:none;min-width:0;padding:10px 16px;font-size:13.5px;border-color:var(--borde-fuerte);color:var(--noche);background:#fff;box-shadow:none}
.fx-host .acciones .btn:hover{border-color:var(--azul);color:var(--azul);background:#fff}
.fx-hl{display:grid;gap:18px;padding:24px 0;border-bottom:1px solid var(--trazo)}
.fx-hl-it{display:flex;gap:16px;align-items:flex-start}
.fx-hl-it .ic{color:var(--noche);flex:none;margin-top:2px;display:inline-flex}
.fx-hl-it b{display:block;font-size:15px;font-weight:700;color:var(--noche)}
.fx-hl-it span{font-size:13.5px;color:var(--tenue)}
.fx-sec{padding:26px 0;border-bottom:1px solid var(--trazo)}
.fx-col>.fx-sec:last-child{border-bottom:0}
.fx-sec>h2{font-size:21px;font-weight:800;letter-spacing:-.02em;margin:0 0 12px;color:var(--noche)}
.fx-sec .datos{margin:0}
.fx-amen{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px 24px}
.fx-amen span{display:flex;align-items:center;gap:12px;font-size:15px;color:var(--noche)}
.fx-amen svg{color:var(--noche);flex:none}
.fx-pasos .paso:first-of-type{margin-top:6px}
.paso{font-size:16px}.paso span{background:var(--azul-suave);color:var(--azul-osc);font-weight:800}
.strip .chip{border-radius:14px;border-color:var(--borde-fuerte);box-shadow:none}
.strip .chip.sel,.chip.sel{background:var(--azul-suave);border-color:var(--azul);color:var(--azul-osc);box-shadow:inset 0 0 0 1px var(--azul)}
.chip.sel small{color:var(--azul-osc)}
.slot{border-color:var(--borde-fuerte);box-shadow:none;border-radius:14px}
.slot.sel{background:var(--azul);border-color:var(--azul)}
.slot.off{background:var(--gris);border-color:var(--trazo)}
.fx-col .politica{margin:0;border:0;border-bottom:1px solid var(--trazo);border-radius:0;padding:10px 0}
.fx-col .politica summary{font-size:21px;font-weight:800;letter-spacing:-.02em;padding:16px 0}
.politica li .ic{color:var(--azul);flex:none;display:inline-flex;margin-top:1px}
.fx-rs-top{display:flex;gap:32px;align-items:center;flex-wrap:wrap;margin:4px 0 20px}
.fx-rs-num{display:flex;flex-direction:column;gap:2px;min-width:150px}
.fx-rs-num b{font-size:34px;font-weight:800;letter-spacing:-.02em;color:var(--noche);line-height:1.1}
.fx-rs-num span{font-size:13.5px;color:var(--tenue);max-width:200px}
.fx-bars{flex:1;min-width:200px;max-width:340px;display:grid;gap:6px}
.fx-bar{display:flex;align-items:center;gap:10px;font-size:12.5px;font-weight:600;color:var(--tenue)}
.fx-bar i{flex:1;height:5px;border-radius:999px;background:var(--trazo);overflow:hidden;display:block}
.fx-bar b{display:block;height:100%;background:var(--azul);border-radius:999px}
.rs-lista li{border-color:var(--trazo);border-radius:14px}.rs-av{background:var(--azul-suave);color:var(--azul-osc)}
.fx-dos .resumen{position:sticky;top:100px}
.fx-dos .resumen .panel{border:1px solid var(--trazo);border-radius:18px;box-shadow:var(--sombra-lg);padding:24px}
.fx-precio{margin-bottom:14px}.fx-precio b{font-size:24px;font-weight:800;letter-spacing:-.02em;color:var(--noche)}
.fx-precio span{font-size:14px;color:var(--tenue)}
.fx-dos .resumen h3{font-size:15px;margin:0 0 2px}
.fx-dos .resumen .btn.lg{background:var(--azul);border-radius:12px;padding:15px 20px}
.fx-dos .resumen .btn.lg:hover{background:var(--azul-osc);filter:none}
.fx-reclamo{border:1px solid var(--azul-tinte);background:var(--azul-suave);box-shadow:none}
.fid-box{border:1px solid var(--azul-tinte);background:var(--azul-suave)}
.bol-card{border-color:var(--borde-fuerte);box-shadow:none}.bol-card.sel{border-color:var(--azul);box-shadow:0 0 0 1px var(--azul) inset}
.barra-fija{box-shadow:0 -6px 20px rgba(27,33,64,.08)}
@media(max-width:900px){
  .fx{padding-top:16px}.fx-cab h1{font-size:23px}
  .fx-dos{grid-template-columns:minmax(0,1fr);gap:0}
  .fx-dos .resumen{position:static;margin-top:8px}
  .fx-dos .resumen .panel{box-shadow:none}
  .fx-host .acciones{width:100%}.fx-host .acciones .btn{flex:1}
  .fx-sec>h2,.fx-col .politica summary{font-size:19px}
}
@media(max-width:640px){.fx-amen{grid-template-columns:minmax(0,1fr)}
  .galeria:not(.una)>*{height:250px;border-radius:14px}.galeria.una{grid-template-rows:250px}}
.fx-dos .resumen{margin-top:24px}
/* ═════════ 8. comprobante y pago dividido ═════════ */
.cp>.panel,.dv-wrap .panel{border:1px solid var(--trazo);border-radius:18px;box-shadow:var(--sombra-sm)}
.cp .check{background:var(--azul-suave)}
.cp-ticket{display:flex;align-items:center;justify-content:center;gap:18px;flex-wrap:wrap;margin:18px 0 4px;padding:16px 18px;border:1px dashed var(--borde-fuerte);border-radius:16px;background:var(--gris);text-align:left}
.cp-ticket img{border-radius:10px;border:1px solid var(--trazo);background:#fff;display:block}
.cp-ticket span{display:block;font-size:12.5px;font-weight:700;color:var(--tenue);text-transform:uppercase;letter-spacing:.04em}
.cp-ticket b{display:block;font-size:26px;font-weight:800;letter-spacing:.06em;color:var(--noche);font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.cp-ticket small{font-size:13px;color:var(--tenue)}
.cp .acciones .btn svg{flex:none}
.dv-k{color:var(--azul)}
.dv-barra{height:8px;background:var(--trazo)}.dv-barra i{background:var(--azul)}
.dv-p{border-color:var(--trazo)}.dv-p .av{background:var(--azul-suave);color:var(--azul-osc)}
.dv-p.yo{border-color:var(--azul);box-shadow:inset 0 0 0 1px var(--azul)}
.div-box{border-radius:14px}
/* ═════════ 9. academia: programas seleccionables + matrícula fija ═════════ */
.fx-col>.panel{box-shadow:none;border:0;border-bottom:1px solid var(--trazo);border-radius:0;padding:26px 0;margin-top:0!important;background:transparent}
.fx-col>.panel:last-child{border-bottom:0}
.fx-col>.panel>h2{font-size:21px;font-weight:800;letter-spacing:-.02em;margin:0 0 8px}
.prog{border:1px solid var(--trazo);border-radius:16px;padding:16px 18px;margin-top:14px;background:#fff;transition:border-color var(--dur),box-shadow var(--dur)}
.prog:hover{border-color:var(--borde-fuerte);box-shadow:var(--sombra-sm)}
.prog:has(.tarifa-fila.sel){border-color:var(--azul);box-shadow:inset 0 0 0 1px var(--azul)}
.prog-h b{font-size:17px;font-weight:800}
.tarifa-fila{border-top:1px solid var(--trazo);padding:12px 0}
.tarifa-fila.sel{background:var(--azul-suave);border-radius:12px;border-top-color:transparent}
.tarifa-fila .tp b{font-size:16px;font-weight:800}
.tarifa-fila .btn.chico{background:#fff;color:var(--azul);border:1px solid var(--azul);border-radius:999px}
.tarifa-fila .btn.chico:hover{background:var(--azul-suave);filter:none}
.tarifa-fila.sel .btn.chico{background:var(--azul);color:#fff}
.pill svg{flex:none}
.pin-desc i{display:none}
.btn-zona{border-color:var(--borde-fuerte);box-shadow:var(--sombra-md);color:var(--noche)}
.btn-zona:hover{border-color:var(--azul);color:var(--azul)}
"""
