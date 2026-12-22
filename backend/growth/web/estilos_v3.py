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
.menu-panel .yo .ini,.quien .ini,.avatar.ini{background:var(--azul);color:#fff}
.quien .ini{display:inline-flex;align-items:center;justify-content:center;font-size:16px;font-weight:700}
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
.cl-banda.grande{padding:7px 0}
.cl-banda.grande::before,.cl-banda.grande::after{display:none}
.cl .busq,.cl-banda.grande .busq{border:1px solid var(--borde-fuerte);border-radius:999px;height:56px;max-width:860px;box-shadow:var(--sombra-pill);padding:0 8px}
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
.sug{top:66px;border-radius:24px;border:1px solid var(--trazo);box-shadow:var(--sombra-lg)}
.sug .it .ic{background:var(--azul-suave);color:var(--azul)}
.sug .it:hover{background:var(--gris)}
/* celular: UNA pastilla que despliega los tres campos en vertical (cada panel se abre bajo su campo) */
.busq-exp{width:100%;display:flex;justify-content:center}
.busq-mov{display:none}
@media(max-width:640px){
  .busq-exp{flex-direction:column}
  .busq-mov{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;height:48px;padding:0 6px 0 20px;border:1px solid var(--borde-fuerte);border-radius:999px;background:#fff;box-shadow:var(--sombra-pill);font:inherit;font-size:14.5px;font-weight:700;color:var(--noche);text-align:left;cursor:pointer}
  .busq-mov span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .busq-mov i{width:36px;height:36px;border-radius:50%;background:var(--azul);color:#fff;display:inline-flex;align-items:center;justify-content:center;flex:none}
  .busq-mov i svg{width:16px;height:16px}
  .cl .busq-exp .busq{display:none}
  .cl .busq-exp.abierto .busq{display:flex;flex-direction:column;align-items:stretch;height:auto;margin-top:8px;padding:6px;border-radius:20px;max-height:calc(100dvh - 210px);overflow-y:auto;overscroll-behavior:contain}
  .busq-exp .busq .seg,.busq-exp .busq .seg.donde,.busq-exp .busq .seg.cuando,.busq-exp .busq .seg.hora{flex:none;margin:0;height:56px;border-radius:14px;padding:0 14px}
  .busq-exp .busq .seg+.seg:before{left:14px;right:14px;top:0;bottom:auto;width:auto;height:1px}
  .busq-exp .busq .seg input{font-size:16px}
  .busq-exp .sug{position:static;width:100%;border:0;box-shadow:none;padding:4px 0 10px;border-radius:14px}
  .busq-exp .donde{order:1}.busq-exp #sugDonde{order:2}.busq-exp .cuando{order:3}.busq-exp #panCuando{order:4}.busq-exp .hora{order:5}.busq-exp #panHora{order:6}
  .cl .busq-exp .busq .lupa{order:7;width:100%;height:48px;margin:6px 0 0}
  .busq-exp .busq .lupa span{display:inline}
}
/* ═════════ 3. categorías por deporte + Filtros ═════════ */
.cl-fila-tabs{background:#fff;border-bottom:1px solid var(--trazo)}
.cl-fila-in{display:flex;align-items:center;gap:18px;height:58px;min-width:0}
.cl-fila-tabs .cab-tabs{flex:1;min-width:0;justify-content:flex-start;align-items:stretch;gap:30px;height:100%;padding:0;margin:0;border-top:0}
.cl-cats .cat{flex-direction:column;justify-content:center;gap:4px;height:100%;padding:0 2px;border:0;border-radius:0;background:transparent;box-shadow:none;color:var(--tenue);font-size:12px;font-weight:600;flex:none}
.cl-cats .cat .ico{color:inherit;font-size:22px;display:inline-flex;filter:none;transition:none}
.cl-cats .cat .ico svg{width:21px;height:21px;stroke-width:1.75}
.cl-cats .cat:hover{color:var(--noche)}.cl-cats .cat:hover .ico{transform:none}
.cl-cats .cat:hover:after{content:"";position:absolute;left:0;right:0;bottom:0;height:2px;background:var(--borde-fuerte)}
.cl-cats .cat.sel{color:var(--azul);font-weight:700}
.cl-cats .cat.sel:after{content:"";position:absolute;left:0;right:0;bottom:0;height:2.5px;background:var(--azul);border-radius:2px 2px 0 0}
.cl-fila-in .barra-filtros{flex:none;padding:0;width:auto;max-width:none;gap:0}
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
.pie-bajo a.libro-b{display:inline-flex;align-items:center;vertical-align:bottom;color:#B3261E;font-weight:700;gap:5px;margin-right:0}
/* ═════════ 6. explorador: título, tarjetas sin caja y mapa dividido ═════════ */
.expl{padding-top:0}
.expl-cab{display:flex;align-items:baseline;flex-wrap:wrap;gap:0 14px;padding:10px 0 0}
.expl-cab h1{font-size:clamp(20px,2vw,23px);letter-spacing:-.02em;line-height:1.2;margin:0}
.expl-cab .sub{margin:0;color:var(--tenue);font-size:14px}
/* una franja: ubicación y distancia · conteo y orden */
.expl-barra{display:flex;align-items:center;justify-content:space-between;gap:4px 16px;min-height:36px;margin:2px 0 0}
.ubic-mini{align-items:center;padding:0;min-width:0;color:var(--tenue);font-weight:600;font-size:13.5px}
.ubic-mini>span:first-child{display:inline-flex;color:var(--azul)}
.ubic-mini #ubicTxt{flex:0 1 auto}
.ubic-mini button{color:var(--azul);flex:none}
.ubic-mini select,.expl-orden select{width:auto;height:32px;min-height:32px;padding:0 28px 0 12px;border:1px solid var(--borde-fuerte);border-radius:999px;font-size:13.5px;font-weight:700;color:var(--noche);background-color:#fff}
.ubic-mini select{width:112px;margin:0 4px}
@supports(field-sizing:content){.ubic-mini select{width:auto;field-sizing:content}}
.expl-der{display:flex;align-items:center;gap:14px;flex:none}
.expl-der.vacia,.expl-orden.vacia{display:none}
.res-cuenta{font-size:13.5px;font-weight:700;color:var(--noche);white-space:nowrap}
.expl-orden{display:inline-flex;align-items:center;gap:8px;margin:0;font-size:13.5px;color:var(--tenue)}
/* sin locales con lo elegido: una línea con su salida */
.expl-aviso{display:flex;flex-wrap:wrap;align-items:center;gap:4px 14px;margin:8px 0 14px;padding:12px 16px;background:var(--azul-suave);border:1px solid var(--azul-tinte);border-radius:14px;font-size:14px;color:var(--noche)}
.expl-aviso .tx{flex:0 1 auto;min-width:0;font-weight:600}
.expl-aviso:not(.vacio-total) button{border:0;background:transparent;padding:4px 0;min-height:32px;font:inherit;font-weight:700;color:var(--azul-osc);text-decoration:underline;text-underline-offset:3px;cursor:pointer}
/* ningún resultado (ni publicados ni descubiertos): tarjeta centrada con radar */
.expl-aviso.vacio-total{display:block;max-width:560px;margin:12px auto 20px;padding:28px 24px;background:#FFFFFF;border:1px solid var(--trazo);border-radius:20px;text-align:center}
.vacio-radar{position:relative;display:flex;align-items:center;justify-content:center;width:64px;height:64px;margin:10px auto 22px;border-radius:50%;background:var(--azul-suave);color:var(--azul)}
.vacio-radar svg{position:relative}
.vacio-radar::before,.vacio-radar::after{content:'';position:absolute;inset:0;border-radius:50%;border:2px solid rgba(48,86,237,.24);animation:vacioPulso 2.8s ease-out infinite}
.vacio-radar::after{animation-delay:1.4s}
@keyframes vacioPulso{from{transform:scale(1);opacity:1}to{transform:scale(1.6);opacity:0}}
@media(prefers-reduced-motion:reduce){.vacio-radar::before,.vacio-radar::after{animation:none}.vacio-radar::after{display:none}}
.vacio-total h3{margin:0 0 6px;font-size:19px;font-weight:800;letter-spacing:-.02em;line-height:1.25;color:var(--noche);overflow-wrap:anywhere}
.vacio-total p{margin:0;font-size:14.5px;color:var(--tenue)}
.vacio-acc{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:18px}
.vacio-acc .btn{width:auto;padding:11px 20px;font-size:14.5px;border-radius:999px}
/* nada publicado: una sola tarjeta compacta */
.expl-nada{max-width:560px;margin:14px auto 28px;padding:20px 24px;border:1px solid var(--trazo);border-radius:18px;background:#fff;text-align:center}
.expl-nada h2{font-size:18px;margin:0 0 4px;color:var(--noche)}
.expl-nada p{margin:0 0 14px;font-size:14.5px;color:var(--tenue)}
.expl-nada .acciones{justify-content:center;margin:0}
.expl-nada .btn{width:auto;flex:none;padding:11px 20px;font-size:14.5px}
.tit{margin:8px 0 10px}
.tit h2,.grupo-aca .tit h2,#descubiertas .tit h2{color:var(--noche);font-size:20px;font-weight:800;letter-spacing:-.02em;line-height:1.2}
/* un solo país a la vista: su título lo dice la franja (queda para lectores de pantalla) */
:is(.grupo-pais,.grupo-aca).unico .tit{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);margin:0}
:is(.grupo-pais,.grupo-aca).unico .lst-grid{margin-top:8px}
#grupos~.grupo-aca .tit,#descubiertas .tit{margin-top:14px}
.grupo-aca>.sub,#descubiertas>.sub{margin:-6px 0 12px;font-size:14px;color:var(--tenue)}
.expl .lista{padding-bottom:84px}
.expl .lista>:last-child{margin-bottom:0}.marca{margin-top:0}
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
.lst .l3 .app:hover{background:var(--azul-tinte)}
/* canchas descubiertas: cabecera limpia con el ícono del deporte (sin foto real) y dos acciones en una línea */
.lst.pend .foto .sinfoto{filter:none;font-size:0;background:linear-gradient(160deg,var(--azul-suave),var(--azul-tinte));color:var(--azul);align-items:center;justify-content:center}
#gridDesc .lst .foto{aspect-ratio:16/10}
.lst .l3.pills{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:8px}
.lst .l3.pills .app{margin:0;display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.lst .l3.pills .ir{background:#fff;color:var(--noche);box-shadow:inset 0 0 0 1px var(--borde-fuerte)}
.osm-atrib{font-size:12px;color:var(--tenue)}
.lst.esq{pointer-events:none}
.esq .foto,.esq .lb i{background:linear-gradient(90deg,var(--gris) 25%,var(--azul-tinte) 37%,var(--gris) 63%);background-size:400% 100%;animation:sk 1.2s infinite}
.esq .lb{gap:8px}.esq .lb i{display:block;height:14px;border-radius:7px;width:75%}.esq .lb i+i{width:45%}
@media(prefers-reduced-motion:reduce){.esq .foto,.esq .lb i{animation:none}}
.pin-desc i svg{vertical-align:-3px;color:var(--azul)}
.tile .ico{color:var(--azul)}.fam svg{color:var(--azul);vertical-align:-4px}
.lst .l3 .app{border:0;background:var(--azul-suave);color:var(--azul-osc);border-radius:999px;padding:6px 11px;font-size:12.5px}
@media(min-width:901px){#gridAca>.lst:only-child{border:1px solid var(--trazo);border-radius:18px;overflow:hidden;gap:0}
  #gridAca>.lst:only-child .foto{border-radius:0}}
.btn-mapa{background:var(--noche);padding:13px 22px;font-size:14px;font-weight:700;gap:8px;box-shadow:0 8px 24px rgba(27,33,64,.28);transition:transform var(--dur),background var(--dur)}
.btn-mapa:hover{background:var(--azul)}
.btn-mapa.fuera,.expl.sin-nada:not(.con-mapa)~.btn-mapa{opacity:0;visibility:hidden}
.expl.sin-nada .lista{padding-bottom:0}
.expl.sin-nada~.marca>.franja:first-child{margin-top:0}   /* el aire lo da la tarjeta vacía */
/* con el mapa abierto, "Mostrar lista" va DENTRO del mapa (abajo a la derecha, sobre la atribución) */
@media(min-width:901px){.expl.con-mapa~.btn-mapa{left:auto;right:clamp(36px,calc(4vw + 36px),100px);bottom:52px;transform:none}}
@media(min-width:901px){
  .expl.con-mapa{grid-template-columns:minmax(0,1.15fr) minmax(380px,.85fr);gap:28px}
  .expl.con-mapa .mapa-lado{top:92px}
  .expl.con-mapa .mapa-lado .mapa{height:calc(100vh - 108px);min-height:420px;border-radius:18px;border:1px solid var(--trazo)}
}
.pin-precio{font-size:13.5px;padding:6px 12px;border:1px solid rgba(27,33,64,.12);box-shadow:0 3px 10px rgba(27,33,64,.2);transition:background var(--dur),color var(--dur)}
.pin-precio:hover,.leaflet-marker-icon:focus .pin-precio,.leaflet-marker-icon.sel .pin-precio{background:var(--azul);color:#fff;border-color:var(--azul)}
.pin-precio.yo,.pin-precio.yo:hover{display:block;box-sizing:content-box;width:16px;height:16px;padding:0;border:3px solid #fff;border-radius:50%;background:var(--azul);box-shadow:0 0 0 6px rgba(48,86,237,.22)}
/* el pin enfocado siempre encima (Leaflet escribe el z-index en línea) */
.leaflet-marker-icon:hover,.leaflet-marker-icon:focus,.leaflet-marker-icon.sel{z-index:10000!important}
.leaflet-popup-content-wrapper{border-radius:18px;box-shadow:var(--sombra-lg)}
/* ═════════ móvil ═════════ */
@media(max-width:900px){
  .cl-barra .cab{height:60px;gap:8px;grid-template-columns:minmax(0,1fr) auto}
  .cl-barra .cab-der{grid-column:2}
  .cl-barra .cab-links,.cl-barra .cab.simple .cab-mini,.cl-barra .cab .cab-mini{display:none}
  .wm-cl .wm-ico{height:30px}.wm-cl .wm-txt{height:13px}
  .cl-banda.grande{padding:6px 0}
  .cl .busq,.cl-banda.grande .busq{height:56px;padding:0 6px}
  .cl .busq .seg{padding:0 12px}.cl .busq .seg small{font-size:12px}
  .cl .busq .lupa{width:42px;height:42px;padding:0;margin:0}
  .cl-fila-in{height:54px;gap:10px}
  .cl-fila-tabs .cab-tabs{gap:22px;margin:0;padding:0}
  .tit h2,.grupo-aca .tit h2,#descubiertas .tit h2{font-size:18px}
  .expl-orden span{display:none}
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
  .ubic-mini .pal{display:none}.expl-barra{gap:4px 10px}.expl-der{gap:10px}
  .expl-orden select{max-width:142px;padding-right:22px;text-overflow:ellipsis}
  .expl-cab{padding-top:8px}.expl-cab h1{font-size:18px}
  .lst-grid,.expl.con-mapa .lst-grid{grid-template-columns:minmax(0,1fr);gap:26px}
  .cl-fila-in .filtros{width:44px;padding:0;justify-content:center;border-radius:50%}
  .cl-fila-in .filtros .tx{display:none}
  .cl-fila-in .filtros .n{position:absolute;margin:-26px 0 0 26px}
}
@media(max-width:480px){.expl-cab .sub{display:none}}
@media(max-width:560px){.pie-cols{grid-template-columns:1fr}
  /* en el celular queda la campana con su contador (Mensajes está en el menú de la cuenta) */
  .cab-ic:not([href='/notificaciones']){display:none}
  .cl-barra .cab-der{gap:4px}.usr-pill{padding:5px 5px 5px 9px;gap:6px}}
@media(max-width:899px){body.pcg-chat .tabbar,body.pcg-chat .tabbar-esp{display:none}}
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
/* sin fotos: la ilustración ocupa menos y los horarios quedan más arriba */
.galeria.una:has(>.sinfoto){grid-template-rows:240px}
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
.medio-guia{display:flex;gap:8px;align-items:flex-start;margin:0 0 10px;padding:10px 12px;border-radius:12px;background:var(--azul-suave);color:var(--azul-osc);font-size:13px;font-weight:600;line-height:1.4}
.medio-guia[hidden]{display:none}.medio-guia svg{flex:none;margin-top:1px}
.en-espera .medio-pago{opacity:.5}.en-espera .medio-pago .chip{cursor:not-allowed}
.mp-mini[hidden]{display:none}
.fx-dos .resumen .panel>h2{font-size:19px;margin:0 0 6px}
.fx-dos .resumen .acciones .btn{flex:1 1 100%}
.mapa-ficha .pie-mapa>span{display:inline-flex;align-items:center;gap:5px}button.chip{font-family:inherit}
.mapa-ficha.open .mapa{background:var(--gris)}.mapa-err{padding:20px;margin:0}
.osm-atrib{font-size:12px;color:var(--tenue);margin:10px 0 0}
#reservar{scroll-margin-top:84px}
.rev-link{margin-top:10px;font-size:12px}.rev-link a{color:var(--tenue);font-weight:500;text-decoration:underline;text-underline-offset:3px}.rev-link a:hover{color:var(--azul)}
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
  .galeria:not(.una)>*{height:250px;border-radius:14px}.galeria:not(.una)>.gal-todas{height:auto;border-radius:10px}.galeria.una{grid-template-rows:250px}.galeria.una:has(>.sinfoto){grid-template-rows:180px}}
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
.tarifa-fila.sel{background:var(--azul-suave);border-radius:12px;border-top-color:transparent;margin:0 -12px;padding:12px}
.galeria.con-logo .principal{object-fit:contain;background:var(--gris);padding:20px}
#dtoFamBox{margin-top:8px;color:var(--azul)}
.ac-nota{margin-top:12px;padding:12px 14px;border-radius:14px;background:var(--azul-suave);color:var(--noche);font-size:13px;line-height:1.45}
.tarifa-fila .tp b{font-size:16px;font-weight:800}
.tarifa-fila .btn.chico{background:#fff;color:var(--azul);border:1px solid var(--azul);border-radius:999px}
.tarifa-fila .btn.chico:hover{background:var(--azul-suave);filter:none}
.tarifa-fila.sel .btn.chico{background:var(--azul);color:#fff}
.pill svg{flex:none}
.pin-desc i{display:none}
.btn-zona{border-color:var(--borde-fuerte);box-shadow:var(--sombra-md);color:var(--noche)}
.btn-zona:hover{border-color:var(--azul);color:var(--azul)}
/* ═════════ v3.5 · pulido fino ═════════ */
.fx-tit{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}
.fx-tit h1{min-width:0}
.fx-acc{display:flex;gap:4px;flex:none}
.fx-btn{display:inline-flex;align-items:center;gap:7px;min-height:44px;padding:0 12px;border:0;border-radius:10px;background:transparent;color:var(--noche);font:inherit;font-size:14px;font-weight:600;text-decoration:underline;text-underline-offset:3px;cursor:pointer;transition:background var(--dur)}
.fx-btn:hover{background:var(--gris)}
.fx-btn svg{flex:none}
.fx-btn.fav.on svg{fill:var(--corazon);stroke:var(--corazon)}
.fx-redes{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.red-pill{display:inline-flex;align-items:center;gap:7px;width:auto;min-height:40px;padding:0 15px;border:1px solid var(--borde-fuerte);border-radius:999px;background:#fff;color:var(--noche);font-size:13.5px;font-weight:700;text-decoration:none;transition:border-color var(--dur)}
.red-pill:hover{border-color:var(--azul)}
.red-pill svg{width:17px;height:17px;flex:none}
.red-pill.red-instagram svg{color:#C13584}.red-pill.red-facebook svg{color:#1877F2}.red-pill.red-youtube svg{color:#E62117}
.lst .l3.fila{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.lst .l3.fila .pr{min-width:0}
.lst .l3.fila .app{flex:0 0 auto;margin-top:0}
@media(max-width:900px){
  .ubic-mini{gap:6px;font-size:13px;white-space:nowrap}
  .ubic-mini #ubicTxt{min-width:0;overflow:hidden;text-overflow:ellipsis}
  .fx-btn span{display:none}.fx-btn{padding:0 10px;width:44px;justify-content:center}
}
.cp-burb{width:64px;height:64px;border-radius:50%;background:var(--tinte);color:var(--azul);display:inline-flex;align-items:center;justify-content:center;margin-bottom:10px}
.aviso svg,.cl-aviso b svg,.btn svg{vertical-align:-.2em;flex:none}
.cuota-est{display:inline-flex;color:var(--warn-fg);vertical-align:-.2em}.cuota-est.ok{color:var(--ok-fg,#16804A)}
/* v3.5 · visor de fotos */
.galeria[data-fotos]{position:relative}
.galeria[data-fotos] img{cursor:zoom-in}
.galeria[data-fotos] img:focus-visible{outline:3px solid var(--azul);outline-offset:-3px}
.gal-todas{position:absolute;right:16px;bottom:16px;z-index:2;display:inline-flex;align-items:center;gap:7px;min-height:40px;padding:0 14px;border:1px solid var(--noche);border-radius:10px;background:#fff;color:var(--noche);font:inherit;font-size:13.5px;font-weight:700;cursor:pointer;box-shadow:var(--sombra)}
.gal-todas:hover{background:var(--gris)}
.pcg-lb{position:fixed;inset:0;z-index:1200;display:none;align-items:center;justify-content:center;background:rgba(27,33,64,.94);padding:64px 72px 28px}
.pcg-lb.open{display:flex}
html.pcg-lb-on{overflow:hidden}
.pcg-lb .lb-img{max-width:100%;max-height:100%;object-fit:contain;border-radius:10px;background:#1B2140}
.pcg-lb .lb-top{position:absolute;top:0;left:0;right:0;display:flex;align-items:center;justify-content:space-between;padding:12px 16px;color:#fff}
.pcg-lb .lb-n{font-size:15px;font-weight:700;font-variant-numeric:tabular-nums}
.pcg-lb .lb-b{width:44px;height:44px;border-radius:50%;border:1px solid rgba(255,255,255,.35);background:rgba(255,255,255,.12);color:#fff;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;flex:none}
.pcg-lb .lb-b:hover{background:rgba(255,255,255,.24)}
.pcg-lb .lb-b:focus-visible{outline:3px solid #fff;outline-offset:2px}
.pcg-lb .lb-ant,.pcg-lb .lb-sig{position:absolute;top:50%;transform:translateY(-50%)}
.pcg-lb .lb-ant{left:14px}.pcg-lb .lb-sig{right:14px}
.pcg-lb .lb-ant svg{transform:rotate(180deg)}
@media(max-width:700px){.pcg-lb{padding:64px 8px 76px}.pcg-lb .lb-ant,.pcg-lb .lb-sig{top:auto;bottom:16px;transform:none}.pcg-lb .lb-ant{left:calc(50% - 54px)}.pcg-lb .lb-sig{right:calc(50% - 54px)}
  .gal-todas{right:10px;bottom:10px;font-size:12.5px;min-height:36px;padding:0 11px}}
/* v3.5 · explorador: conteo + orden, paginación y pulso de carga */
.lst.pag-extra{display:none!important}
.pag-mas{display:flex;justify-content:center;margin:22px 0 6px}
#grupos.cargando .lst{animation:v35pulso 1.1s ease-in-out infinite}
@keyframes v35pulso{0%,100%{opacity:1}50%{opacity:.45}}
@media(prefers-reduced-motion:reduce){#grupos.cargando .lst{animation:none;opacity:.6}}
.fx-atajo{margin:0 0 12px}.fx-atajo .chip{display:inline-flex;align-items:center;gap:6px;border-color:var(--azul);color:var(--azul);font-weight:700}
"""
