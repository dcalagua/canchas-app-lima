"""Sistema de diseño de la WEB de CanchaLibre (REDISEÑO AZUL, nov-2026: los
PDF "Soluciones EBIM" del diseñador; ver `docs/plan/REDISENO_AZUL.md`):

- Tipografía **DM Sans** única, pesos 500/600/700/800.
- Paleta del diseñador: azul `#3056ED` (marca, CTA, cabecera y pie), azul
  claro `#7E98FF` (SOLO decoración: con texto blanco no llega a AA), tinte
  `#E3E8FF` (franjas y fondos suaves), carbón `#333333` (texto y oscuros).
  Los tokens conservan sus nombres históricos (`--esmeralda` = CTA,
  `--teal` = CTA oscuro, `--noche` = texto, `--tinte` = fondo suave) para no
  tocar los ~200 lugares que ya los usan; el verde queda SOLO para estados
  (pagado, correcto: `--ok-*`).
- Cabecera (`cabecera()`, rediseño v3 dic-2026): barra BLANCA fija con línea de
  acento azul (logo azul · secciones al centro · Modo anfitrión · mensajes y
  avisos · pastilla ☰ + avatar), buscador flotante sobre blanco y categorías
  por deporte con subrayado azul; al hacer scroll queda la pastilla chica. En
  el celular, barra inferior fija (`barra_movil()`). Estilos en
  `web/estilos_v3.py`.
- Logo CanchaLibre (`static/brand/cl_*`) cuando la marca es CanchaLibre; con
  otra marca (`MARCA_NOMBRE`) vuelve al isotipo de la torre + el nombre.

Todo lo público del dominio (home, catálogo, reserva, comprobante, 404) pasa
por `shell()` para que se vea como UNA sola marca.
"""

from __future__ import annotations

import html as _html

import re

from fastapi.responses import HTMLResponse
from config import MARCA  # noqa: E402 — nombre y dominio de marca (un solo lugar)

TOKENS = ("""
:root{
  /* Paleta ⟦MARCA⟧ (rediseño v3, dic-2026): azul #3056ED · hover #2442C4 · tinte #E3E8FF · suave #F3F5FF ·
     tinta #1B2140 · texto secundario #5A6278 · bordes #E5E9F5 / #CFD7EC · superficie #F6F8FC.
     Los nombres históricos (--esmeralda, --noche, --tinte, --trazo…) siguen: ~200 selectores los usan. */
  --azul:#3056ED;--azul-osc:#2442C4;--azul-claro:#7E98FF;--azul-tinte:#E3E8FF;--carbon:#1B2140;--azul-suave:#F3F5FF;
  --blanco:#FFFFFF;--noche:#1B2140;--esmeralda:#3056ED;--teal:#2442C4;--lima:#7E98FF;--naranja:#F28C28;--dorado:#D9B45A;
  --papel:#FFFFFF;--trazo:#E5E9F5;--borde-fuerte:#CFD7EC;--tenue:#5A6278;--tinte:#E3E8FF;--gris:#F6F8FC;--gris-txt:#5A6278;
  --corazon:#E5484D;--sombra-sm:0 1px 3px rgba(27,33,64,.06),0 4px 12px rgba(48,86,237,.05);--sombra-md:0 8px 24px rgba(27,33,64,.10);
  --sombra-lg:0 16px 40px rgba(27,33,64,.18);--sombra-pill:0 4px 18px rgba(48,86,237,.11),0 1px 3px rgba(27,33,64,.06);
  /* = tokens del APK (lib/theme.dart · lib/ui/ds.dart): CTA AA, texto dorado legible, foco visible */
  --verde:var(--esmeralda);--borde:var(--trazo);--dorado-txt:#8A6A12;--info-bg:#E7F0FB;--info-fg:#1E5FB0;--foco:0 0 0 3px rgba(48,86,237,.35);
  --esp-1:4px;--esp-2:8px;--esp-3:12px;--esp-4:16px;--esp-5:24px;--esp-6:32px;--r-sm:10px;--r-pill:999px;--dur:.18s;
  --ok-bg:#EAF7EF;--ok-fg:#16804A;--warn-bg:#FFF4E5;--warn-fg:#9A4F08;--bad-bg:#FEF0ED;--bad-fg:#C13515;
  --rojo:#C13515;--sombra:0 2px 14px rgba(15,27,45,.06);--sombra2:0 10px 30px rgba(15,27,45,.10);
  --r:16px;--r-lg:20px;--r-btn:12px;
  /* Modo anfitrión (diseñador, 16-nov-2026): fondo celeste, texto tinta, bordes suaves y colores de estado */
  --anf-fondo:#F6F8FC;--anf-texto:#1B2140;--anf-tenue:#5A6278;--anf-borde:#E5E9F5;--anf-linea:#EEF1FA;
  --anf-verde:#16A15A;--anf-naranja:#EE8A12;--anf-rojo:#D92D20;--anf-morado:#7B61FF;
}
""").replace('⟦MARCA⟧', MARCA)

CSS = TOKENS + """
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;overflow-x:hidden}body{overflow-x:clip;max-width:100%}
body{margin:0;background:var(--papel);color:var(--noche);font-family:"DM Sans","Circular",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-weight:500;line-height:1.45}
a{color:var(--esmeralda)}img{max-width:100%}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
h1,h2,h3{font-weight:800;letter-spacing:-.3px;color:var(--noche);margin:0}
h1{font-size:28px;line-height:1.15}h2{font-size:20px}h3{font-size:16px}
.sub{color:var(--tenue);font-size:15px;margin:6px 0 0}
/* barra */
.nav{background:var(--blanco);border-bottom:1px solid var(--trazo);position:sticky;top:0;z-index:20}
.nav-in{height:64px;display:flex;align-items:center;justify-content:space-between;gap:12px}
.wm{display:inline-flex;align-items:center;gap:6px;font-weight:800;font-style:normal;font-size:22px;letter-spacing:-.4px;color:var(--noche);text-decoration:none;line-height:1}
.wm img{width:1.7em;height:1.7em;object-fit:contain;display:block}
.wm svg{width:.92em;height:.92em;margin:0 .03em;vertical-align:middle}
.links{display:flex;gap:6px;align-items:center}
.links a{color:var(--noche);text-decoration:none;font-weight:700;font-size:14px;padding:9px 12px;border-radius:999px;white-space:nowrap}
.links a:hover{background:var(--gris)}.links a.cta{background:var(--esmeralda);color:#fff;padding:10px 16px}
@media(max-width:640px){.links a:not(.cta){display:none}}
/* botones */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;background:var(--esmeralda);color:#fff;font-weight:700;font-size:15px;padding:13px 20px;border-radius:var(--r-btn);border:0;cursor:pointer;text-decoration:none;font-family:inherit;transition:filter .15s}
.btn:hover{filter:brightness(1.05)}.btn:disabled{opacity:.5;cursor:default;filter:none}
.btn.sec{background:var(--blanco);color:var(--noche);border:1px solid var(--trazo)}
.btn.sec:hover{background:var(--gris)}.btn.lg{padding:15px 24px;font-size:16px;width:100%}
.btn.dark{background:var(--noche)}
/* chips */
.chip{display:inline-flex;align-items:center;gap:6px;background:var(--blanco);border:1px solid var(--trazo);border-radius:999px;padding:9px 14px;font-weight:700;font-size:14px;color:var(--noche);cursor:pointer;user-select:none;text-decoration:none;box-shadow:0 1px 3px rgba(15,27,45,.04);white-space:nowrap}
.chip:hover{border-color:#C9D3E0}.chip.sel{background:var(--tinte);border-color:var(--esmeralda);color:var(--teal)}
.chip.off{opacity:.38;cursor:not-allowed;text-decoration:line-through}.chip small{font-weight:600;color:var(--tenue)}
.chip.sel small{color:var(--teal)}.chips{display:flex;flex-wrap:wrap;gap:10px}
/* Mis reservas = "Viajes": lista a la izquierda, mapa a la derecha */
.viajes{display:grid;grid-template-columns:minmax(0,520px) minmax(0,1fr);gap:40px;align-items:start;padding-top:8px}
.viajes h1{font-size:26px;margin-top:6px}
.viajes-lista{min-width:0}
.viajes-mapa{position:sticky;top:98px}
.viajes-mapa .mapa{height:calc(100vh - 122px);min-height:420px;border-radius:24px;border:1px solid var(--trazo);box-shadow:none}
@media(max-width:900px){.viajes{grid-template-columns:minmax(0,1fr)}.viajes-mapa{display:none}}
.viajes-cards{display:flex;flex-direction:column;gap:14px;margin-top:16px}
.viaje{display:flex;gap:14px;align-items:stretch;background:var(--blanco);border:1px solid var(--trazo);border-radius:16px;padding:12px;text-decoration:none;color:inherit;box-shadow:0 2px 10px rgba(15,27,45,.06);transition:box-shadow .15s,transform .15s;min-width:0}
.viaje:hover{box-shadow:0 8px 24px rgba(15,27,45,.12);transform:translateY(-1px)}
.viaje.pasada{opacity:.85}
.viaje .vfoto{flex:none;width:96px;height:96px;border-radius:12px;overflow:hidden;background:var(--gris)}
.viaje .vfoto img{width:100%;height:100%;object-fit:cover;display:block}
.viaje .vfoto .sinfoto{width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:36px;background:var(--tinte)}
.viaje .vtxt{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center}
.viaje .vtxt b{font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.viaje .vcuando{font-size:13.5px;color:var(--tenue);font-weight:600;margin-top:4px}
.viaje .vpie{display:flex;align-items:center;gap:8px;margin-top:8px;flex-wrap:wrap}
.viaje .av{width:26px;height:26px;border-radius:50%;object-fit:cover;border:2px solid #fff;box-shadow:0 0 0 1px var(--trazo);display:inline-flex;align-items:center;justify-content:center;background:var(--tinte);color:var(--teal);font-weight:800;font-size:12px}
.viaje .vprecio{font-weight:800;font-size:13.5px;margin-left:auto}
.viaje .vacc .lnk{border:0;background:transparent;color:var(--noche);font-family:inherit;font-weight:700;font-size:13px;text-decoration:underline;cursor:pointer;padding:0}
.viaje-vacio{background:var(--gris);border-radius:16px;padding:22px;margin-top:16px}
.viaje-vacio .btn{margin-top:10px;padding:10px 16px;font-size:14px}
.viajes-det{margin-top:18px;border:1px solid var(--trazo);border-radius:14px;padding:4px 16px}
.viajes-det summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:10px;padding:12px 0;font-weight:700;font-size:15px}
.viajes-det summary::-webkit-details-marker{display:none}
.viajes-det summary:after{content:"›";margin-left:auto;font-size:22px;color:var(--tenue);transition:transform .15s}
.viajes-det[open] summary:after{transform:rotate(90deg)}
.viajes-det summary small{color:var(--tenue);font-weight:600}
.viajes-det .viajes-cards{margin:4px 0 12px}
.cancelada{display:flex;justify-content:space-between;gap:12px;align-items:center;padding:12px 0;border-top:1px solid var(--trazo)}
.aviso.ok{background:var(--ok-bg);color:var(--ok-fg);border-radius:14px;padding:12px 16px;font-weight:600;margin-top:8px}
/* Mis reservas (tarjetas simples, se conservan para otras páginas) */
.res{background:var(--blanco);border:1px solid var(--trazo);border-radius:var(--r);padding:16px 18px;margin-top:12px;box-shadow:var(--sombra)}
.res.pasada{opacity:.85}


.res .acciones{margin-top:10px}.res .acciones .btn{flex:0 0 auto;min-width:0;padding:9px 14px;font-size:13.5px}
.pill.warn{background:var(--warn-bg);color:var(--warn-fg)}.pill.bad{background:var(--bad-bg);color:var(--bad-fg)}.pill.ok{background:var(--ok-bg);color:var(--ok-fg)}
/* mapa de "Cómo llegar" dentro de la ficha */
.mapa-ficha{display:none;margin:10px 0 4px}
.mapa-ficha.open{display:block}
.mapa-ficha .mapa{height:300px;border-radius:14px;border:1px solid var(--trazo);box-shadow:none}
.mapa-ficha .pie-mapa{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:8px;font-size:13px;color:var(--tenue);font-weight:600}
.mapa-ficha .pie-mapa a{font-weight:700}
/* Mapa de FORMULARIO (sede de academia, Pon tu cancha): siempre visible, a
   diferencia de .mapa-ficha que arranca oculto hasta "Cómo llegar". */
.mapa-sede{display:block;height:300px;border-radius:14px;border:1px solid var(--trazo);overflow:hidden;background:#EEF2F5}
/* turnos por franja (Mañana / Tarde / Noche) con precio visible */
.slots-grupo{margin:14px 0 4px}
.slots-grupo h5{margin:0 0 8px;font-size:13px;font-weight:700;color:var(--noche);display:flex;align-items:center;gap:8px}
.slots-grupo h5 small{font-weight:600;color:var(--tenue)}
.slots-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:8px}
.slot{display:flex;flex-direction:column;align-items:flex-start;gap:2px;padding:10px 12px;border:1px solid var(--trazo);border-radius:14px;background:var(--blanco);cursor:pointer;user-select:none;box-shadow:0 1px 3px rgba(15,27,45,.04);transition:border-color .12s,box-shadow .12s;min-width:0;position:relative}
.slot:hover{border-color:var(--noche)}
.slot b{font-size:15px;font-weight:800;color:var(--noche);line-height:1.1}
.slot b small{font-weight:600;color:var(--tenue);font-size:12px}
.slot .pr{font-size:13.5px;font-weight:700;color:var(--teal);margin-top:2px}
.slot .tag{font-size:12px;font-weight:700;color:#946200;background:var(--warn-bg);border-radius:999px;padding:2px 7px;margin-top:3px}
.slot .dia{font-size:12px;font-weight:700;color:var(--tenue)}
.slot.sel{background:var(--noche);border-color:var(--noche)}.slot.sel b,.slot.sel b small,.slot.sel .pr,.slot.sel .dia{color:#fff}
.slot.sel .tag{background:rgba(255,255,255,.18);color:#fff}
.slot.off{background:var(--gris);cursor:pointer}.slot.off b,.slot.off .pr{opacity:.6}.slot.off b{text-decoration:line-through}.slot .tag.esp{background:#fff;border:1px dashed var(--trazo);color:var(--tenue)}.slot .tag.esp.on{border-style:solid;border-color:var(--esmeralda);color:var(--esmeralda)}
button.slot{font:inherit;color:inherit;text-align:left;width:100%;min-height:44px}
.cl-aviso{display:flex;flex-direction:column;gap:4px;padding:14px 16px;border-radius:var(--r);background:var(--tinte);color:var(--ok-fg);font-size:14px}.cl-aviso b{font-size:15px}.cl-aviso.warn{background:var(--warn-bg);color:var(--warn-fg)}.cl-aviso.bad{background:var(--bad-bg);color:var(--bad-fg)}
.politica{margin:18px 0 6px;border:1px solid var(--trazo);border-radius:var(--r);padding:0 16px}.politica summary{cursor:pointer;font-weight:800;padding:14px 0;min-height:44px;list-style-position:inside}.politica ul{list-style:none;margin:0;padding:0 0 8px}.politica li{display:flex;gap:10px;padding:7px 0;border-top:1px solid var(--gris);font-size:14px}.politica li span:first-child{flex:none;width:22px;text-align:center}.politica a{display:inline-block;margin:4px 0 14px;font-size:13px}
.slots-nota{font-size:12.5px;color:var(--tenue);font-weight:600;margin:8px 0 0}

.strip{display:flex;gap:10px;overflow-x:auto;padding:4px 2px 8px;min-width:0;max-width:100%;scrollbar-width:none;-webkit-overflow-scrolling:touch}.strip::-webkit-scrollbar{display:none}
.strip .chip{flex-direction:column;gap:2px;padding:10px 14px;min-width:74px;align-items:center}
.strip .chip b{font-size:15px}.strip .chip small{font-size:12px}
/* Flechas de la tira de días (solo escritorio: en el celular se desliza con el dedo). */
.strip-wrap{position:relative;min-width:0}
.strip-fl{display:none}
@media (min-width:900px){
  .strip-fl{display:flex;position:absolute;top:50%;transform:translateY(-60%);z-index:2;width:34px;height:34px;border-radius:50%;border:1px solid var(--trazo);background:#fff;box-shadow:0 2px 8px rgba(0,0,0,.12);align-items:center;justify-content:center;font-size:20px;line-height:1;color:var(--noche);cursor:pointer}
  .strip-fl.izq{left:-10px}.strip-fl.der{right:-10px}
  .strip-fl[hidden]{display:none}
}
/* tarjetas */
.card{background:var(--blanco);border-radius:var(--r-lg);box-shadow:var(--sombra);overflow:hidden;display:flex;flex-direction:column}
.card:hover{box-shadow:var(--sombra2)}
.card img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:var(--gris)}
.sinfoto{width:100%;aspect-ratio:4/3;display:flex;align-items:center;justify-content:center;font-size:54px;background:linear-gradient(135deg,#E3E8FF,#C9D3FF)}
.cb{padding:14px 16px 16px;display:flex;flex-direction:column;gap:5px;flex:1}
.cb .m{font-size:13px;color:var(--tenue);font-weight:600}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
@media(max-width:900px){.grid{grid-template-columns:repeat(2,1fr)}}@media(max-width:560px){.grid{grid-template-columns:1fr}}
.panel{background:var(--blanco);border-radius:var(--r-lg);box-shadow:var(--sombra);padding:20px 22px;min-width:0}
.pill{display:inline-flex;align-items:center;gap:5px;background:var(--tinte);color:var(--teal);font-weight:800;font-size:12px;padding:5px 10px;border-radius:999px;line-height:1}
.pill.dorado{background:#FBF3DC;color:#8A6400}.pill.gris{background:var(--gris);color:var(--tenue)}
.precio{font-weight:800;font-size:18px}.precio small{font-weight:600;color:var(--tenue);font-size:12.5px}
/* formulario */
label{display:block;font-size:13px;font-weight:700;color:var(--noche);margin:14px 0 6px}
input,select,textarea{width:100%;padding:13px 14px;border:1px solid var(--trazo);border-radius:var(--r-btn);font-size:15px;font-family:inherit;font-weight:500;background:var(--blanco);color:var(--noche)}
input:focus,select:focus{outline:2px solid var(--esmeralda);outline-offset:0;border-color:transparent}
[hidden]{display:none!important}
.res-busca{border:1px solid var(--borde,#E4E4E4);border-radius:14px;margin-top:6px;overflow:hidden;box-shadow:0 8px 24px rgba(0,0,0,.08);background:#fff}
.res-it{display:block;width:100%;text-align:left;border:0;background:#fff;padding:10px 12px;cursor:pointer;font:inherit;border-top:1px solid #f0f0f0}
.res-it:first-child{border-top:0}.res-it:hover{background:#f6f7f8}.res-it b{display:block}.res-it small{color:#717171}
.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:560px){.row{grid-template-columns:1fr}}
.paso{display:flex;align-items:center;gap:10px;font-weight:800;font-size:16px;margin:22px 0 10px}
.paso span{background:var(--noche);color:#fff;border-radius:50%;width:26px;height:26px;display:inline-flex;align-items:center;justify-content:center;font-size:13px}
.estado{border-radius:var(--r-btn);padding:12px 14px;font-size:14px;font-weight:600;margin-top:12px}
.estado.ok{background:var(--ok-bg);color:var(--ok-fg)}.estado.warn{background:var(--warn-bg);color:var(--warn-fg)}
.estado.bad{background:var(--bad-bg);color:var(--bad-fg);display:none}
/* layout reserva */
.dos{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:22px;align-items:start}.dos>*{min-width:0}
@media(max-width:900px){.dos{grid-template-columns:1fr}}
.resumen{position:sticky;top:80px}
@media(max-width:900px){.resumen{position:static}}
.linea{display:flex;justify-content:space-between;gap:10px;font-size:14px;padding:7px 0;border-bottom:1px solid var(--trazo)}
.linea:last-child{border-bottom:0}.linea b{font-weight:700}
/* Boleadores (sparring por turno) en la ficha de reserva y en Modo anfitrión */
.fid-box{border:1px dashed var(--verde);background:#F3F5FF;border-radius:14px;padding:12px 14px;margin:0 0 14px}.fid-box .sellos{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 2px}.fid-box .sello{width:26px;height:26px;border-radius:50%;border:2px solid #C9D3FF;display:inline-flex;align-items:center;justify-content:center;font-size:13px;font-weight:800;color:#fff;background:#fff}.fid-box .sello.on{background:var(--verde);border-color:var(--verde)}.fid-usar{display:flex;align-items:center;gap:8px;margin-top:8px;font-weight:700;cursor:pointer}.fid-usar input{width:auto;flex:none}.ben-box .ben-it+.ben-it{margin-top:10px;padding-top:10px;border-top:1px solid #DCE3FF}.ben-box .sub{margin:2px 0 0;font-size:13px}.bol-box{display:grid;gap:10px;margin:4px 0 12px}
.bol-card{display:flex;align-items:center;gap:12px;padding:12px 14px;border:1px solid var(--trazo);border-radius:16px;background:var(--blanco);cursor:pointer;box-shadow:0 1px 3px rgba(10,27,61,.06);transition:box-shadow .15s,border-color .15s}
.bol-card:hover{box-shadow:0 4px 14px rgba(10,27,61,.10)}.bol-card.sel{border-color:var(--noche);box-shadow:0 0 0 2px var(--noche) inset}
.bol-card img,.bol-card .ini{width:48px;height:48px;border-radius:50%;object-fit:cover;flex:none;background:var(--tinte);display:inline-flex;align-items:center;justify-content:center;font-weight:800;color:var(--esmeralda);font-size:18px}
.bol-card .nom{font-weight:800;color:var(--noche)}.bol-card .cat{display:inline-block;background:var(--tinte);color:var(--esmeralda);font-weight:800;font-size:12px;padding:2px 8px;border-radius:999px;margin-left:6px}
.bol-card .det{color:var(--tenue);font-size:12.5px;margin-top:2px}.bol-card .pre{margin-left:auto;text-align:right;white-space:nowrap;font-weight:800;color:var(--noche)}.bol-card .pre small{display:block;color:var(--tenue);font-weight:600;font-size:12px}
.bol-card .chk{width:22px;height:22px;border-radius:50%;border:2px solid var(--trazo);flex:none;display:inline-flex;align-items:center;justify-content:center;font-size:13px;color:#fff}.bol-card.sel .chk{background:var(--esmeralda);border-color:var(--esmeralda)}
.bol-sol{border:1px solid var(--trazo);border-radius:16px;padding:14px 16px;background:var(--blanco);display:grid;gap:6px}.bol-sol.pend{border-color:#F2C94C;background:#FFFBEA}
.bol-sol .acc{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
.total{display:flex;justify-content:space-between;align-items:center;font-weight:800;font-size:20px;padding-top:12px}
.barra-fija{display:none}
@media(max-width:900px){
  .barra-fija{display:flex;position:fixed;left:0;right:0;bottom:0;background:var(--blanco);border-top:1px solid var(--trazo);padding:12px 16px calc(12px + env(safe-area-inset-bottom));gap:12px;align-items:center;justify-content:space-between;z-index:30;box-shadow:0 -6px 20px rgba(15,27,45,.08)}
  .barra-fija .t{font-weight:800;font-size:18px;white-space:nowrap}.barra-fija>div:first-child{flex:none}
  .barra-fija .btn{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-left:12px;padding-right:12px}
  body.con-barra{padding-bottom:88px}
}
/* marcas de pago */
.marcas{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.yape{background:#742284;color:#fff;font-weight:800;border-radius:7px;padding:4px 9px;font-size:13px;letter-spacing:-.3px;line-height:1.2}
.visa{color:#1A1F71;font-weight:800;font-style:italic;font-size:17px;letter-spacing:-.5px;line-height:1}
.mc{display:inline-block;width:34px;height:21px;position:relative}.mc i{position:absolute;top:0;width:21px;height:21px;border-radius:50%}
.mc i:first-child{left:0;background:#EB001B}.mc i:last-child{left:13px;background:#F79E1B;opacity:.92}
.candado{display:inline-flex;align-items:center;gap:6px;background:var(--noche);color:#fff;font-size:12px;font-weight:700;padding:6px 10px;border-radius:10px}
.medio-pago .mp-t{font-weight:800;font-size:14px;margin-bottom:8px}.medio-pago .chip{padding:9px 12px}.medio-pago .chip small{font-size:12px;font-weight:800;color:var(--esmeralda)}
.mp-mini{display:inline-flex;align-items:center;gap:6px;background:var(--blanco);border:1px solid var(--trazo);border-radius:999px;padding:6px 10px;cursor:pointer;font:inherit;flex:none}.mp-mini b{color:var(--tenue);font-weight:700}
.pcg-rp{text-align:left;display:grid;gap:7px;margin:2px 0 6px}.pcg-rp .rp-l{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:baseline;gap:12px;font-size:14px;color:var(--noche)}.pcg-rp .rp-l span{min-width:0;overflow-wrap:anywhere;line-height:1.3}.pcg-rp .rp-l b{white-space:nowrap}
.pcg-rp .rp-t{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:baseline;gap:12px;border-top:1px solid var(--trazo);padding-top:10px;margin-top:4px;font-size:17px;font-weight:800;color:var(--noche)}
.pcg-rp .rp-d{font-size:12.5px;color:#717171;margin-top:-2px}.pcg-rp .rp-d summary{cursor:pointer;color:var(--esmeralda);font-weight:700;list-style:none}.pcg-rp .rp-d summary::-webkit-details-marker{display:none}.pcg-rp .rp-d summary::before{content:'ⓘ ';}.pcg-rp .rp-d[open] summary{margin-bottom:6px}
.pcg-rp .rp-d .cg-fila{padding:6px 0;font-size:13px;line-height:1.35}.pcg-rp .rp-d .cg-fila .sub{font-size:12px!important;line-height:1.35}
.pcg-rp .rp-ok{color:var(--esmeralda);font-size:12.5px;font-weight:700}.pcg-rp .rp-n{font-size:12px;color:#717171;line-height:1.4}
@media (max-width:600px){.pcg-rp .rp-l{font-size:13.5px;gap:10px}.pcg-rp .rp-t{font-size:16px}.pcg-rp .rp-d .cg-fila{font-size:12.5px}}
/* hero ficha */
.galeria{display:grid;grid-template-columns:2fr 1fr;grid-template-rows:170px 170px;gap:8px;border-radius:var(--r-lg);overflow:hidden}
.galeria img,.galeria .sinfoto{width:100%;height:100%;object-fit:cover;aspect-ratio:auto}
.galeria.una{grid-template-columns:1fr;grid-template-rows:300px}.galeria.una .principal{grid-row:auto}
@media(max-width:640px){.galeria.una{grid-template-rows:220px}}
.galeria .principal{grid-row:1/3}
/* Celular: carrusel deslizable; la siguiente foto asoma para que se note que hay más. */
@media(max-width:640px){.galeria:not(.una){display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;border-radius:var(--r-lg);gap:8px}.galeria:not(.una)::-webkit-scrollbar{display:none}.galeria:not(.una)>*{flex:0 0 86%;height:230px;scroll-snap-align:start;border-radius:var(--r-lg)}.galeria .principal{grid-row:auto}}
ul.datos{list-style:none;padding:0;margin:10px 0 0;font-size:14px;color:var(--tenue);font-weight:600}
ul.datos li{margin:6px 0;display:flex;gap:8px;align-items:flex-start}
.amen{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.amen span{background:var(--gris);border-radius:999px;padding:5px 10px;font-size:12.5px;font-weight:700;color:var(--tenue)}
/* banderas (SVG: en Windows los emoji de bandera salen como texto) */
.flag{display:inline-block;width:18px;height:13px;border-radius:2px;vertical-align:-1px;box-shadow:0 0 0 1px rgba(15,27,45,.12)}
/* explorar: mapa + ubicación */
.mapa{height:360px;border-radius:var(--r-lg);overflow:hidden;box-shadow:var(--sombra);background:var(--gris);position:relative;z-index:0}
@media(max-width:640px){.mapa{height:240px}}
.pin-precio{background:var(--blanco);color:var(--noche);font-weight:800;font-size:12.5px;padding:5px 9px;border-radius:999px;box-shadow:0 2px 8px rgba(15,27,45,.25);border:1px solid var(--trazo);white-space:nowrap;font-family:"DM Sans",system-ui,sans-serif}
.pin-precio.yo{background:var(--esmeralda);color:#fff;border-color:var(--esmeralda)}
.pin-precio.pend{background:var(--gris);color:var(--tenue)}
.pin-desc{display:inline-flex;align-items:center;gap:4px;max-width:160px}.pin-desc i{font-style:normal}.pin-desc .nom{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.mapa-lejos .pin-desc{padding:4px 6px}.mapa-lejos .pin-desc .nom{display:none}
.btn-zona{position:absolute;top:12px;left:50%;transform:translateX(-50%);z-index:500;background:var(--blanco);color:var(--noche);font-weight:700;font-size:13.5px;padding:9px 16px;border-radius:999px;border:1px solid var(--trazo);box-shadow:0 2px 10px rgba(15,27,45,.22);cursor:pointer;font-family:"DM Sans",system-ui,sans-serif;white-space:nowrap}
.card.pend img,.card.pend .sinfoto{filter:saturate(.6)}
.leaflet-popup-content-wrapper{border-radius:14px;font-family:"DM Sans",system-ui,sans-serif}
.leaflet-popup-content{margin:12px 14px;font-size:13.5px}.leaflet-popup-content b{font-size:14px}
.leaflet-popup-content .btn{padding:8px 12px;font-size:13px;margin-top:8px}
/* Leaflet pinta TODOS los <a> del mapa de azul/verde (`.leaflet-container a`) y pisaba el blanco del botón: "Ver horarios" salía verde sobre verde (queja del director, sep-2026). */
.leaflet-container a.btn,.leaflet-container a.btn:hover{color:#fff}.leaflet-container a.btn.sec,.leaflet-container a.btn.sec:hover{color:var(--noche)}
.ubic{display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:var(--tinte);border-radius:var(--r);padding:12px 14px;margin-bottom:14px}
.ubic .btn{padding:10px 14px;font-size:14px}.ubic .t{flex:1;min-width:200px;font-size:14px;font-weight:600;color:var(--teal)}
.dist{color:var(--teal);font-weight:800}
.vista{display:none;gap:8px}@media(max-width:640px){.vista{display:flex;margin:10px 0}}
/* skeleton / loading */
.skel{background:linear-gradient(90deg,var(--gris) 25%,#F6F8FB 37%,var(--gris) 63%);background-size:400% 100%;animation:sk 1.2s infinite;border-radius:999px;height:38px;width:110px;display:inline-block}
@keyframes sk{0%{background-position:100% 0}100%{background-position:0 0}}
/* comprobante */
.check{width:76px;height:76px;border-radius:50%;background:var(--tinte);display:flex;align-items:center;justify-content:center;margin:0 auto 14px;animation:pop .5s cubic-bezier(.2,.9,.3,1.4)}
.check svg{width:40px;height:40px}
@keyframes pop{0%{transform:scale(.4);opacity:0}100%{transform:scale(1);opacity:1}}
.acciones{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}
.acciones .btn{flex:1;min-width:160px}
/* ── footer ── */
footer.pie{margin-top:56px;background:var(--blanco);border-top:1px solid var(--trazo);color:var(--tenue);font-size:13.5px;font-weight:600}
.pie-cols{display:grid;grid-template-columns:repeat(4,1fr);gap:24px;padding:36px 0 24px}
@media(max-width:900px){.pie-cols{grid-template-columns:1fr 1fr}}@media(max-width:560px){.pie-cols{grid-template-columns:1fr}}
.pie-cols h4{margin:0 0 10px;font-size:14px;color:var(--noche);font-weight:800}
.pie-cols a{display:block;color:var(--tenue);text-decoration:none;margin:7px 0}.pie-cols a:hover{color:var(--noche);text-decoration:underline}
.pie-cols .wm{font-size:20px;margin-bottom:8px}.pie-redes{display:flex;align-items:center;gap:8px;margin-top:14px;font-size:12.5px}.pie-redes a{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:50%;border:1px solid var(--trazo);background:var(--blanco);color:var(--noche);margin:0}.pie-redes a:hover{background:var(--noche);color:#fff;border-color:var(--noche)}.pie-redes svg{width:16px;height:16px}.pie-cols a.libro{display:inline-flex;align-items:center;gap:8px;padding:6px 12px 6px 8px;border:1.5px solid #C8102E;border-radius:10px;color:#C8102E;font-weight:800;margin-top:10px}.pie-cols a.libro:hover{background:#C8102E;color:#fff;text-decoration:none}
.pie-bajo{border-top:1px solid var(--trazo);padding:16px 0 22px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;font-size:12.5px}
.pie-bajo a{color:var(--tenue);text-decoration:none;margin-right:12px}.pie-bajo a:hover{text-decoration:underline}
/* ── explorador (raíz del dominio) ── */
.wrap-xl{max-width:none;margin:0 auto;padding:0 80px}
@media(max-width:1128px){.wrap-xl{padding:0 40px}}@media(max-width:744px){.wrap-xl{padding:0 24px}}@media(max-width:560px){.wrap-xl{padding:0 16px}}
/* ── cabecera: logo · pestañas con ícono · Modo dueño + avatar + ☰ · buscador grande centrado ── */
.nav.abnb{border-bottom:0;box-shadow:0 1px 0 var(--trazo);background:var(--blanco)}
.cab{display:grid;grid-template-columns:minmax(max-content,1fr) minmax(0,auto) minmax(max-content,1fr);grid-template-areas:"logo tabs der" "busq busq busq";align-items:center;column-gap:16px;padding-top:8px;padding-bottom:14px}
.cab-logo{grid-area:logo;display:flex;align-items:center;height:64px}
.cab-tabs{grid-area:tabs;display:flex;justify-content:center;justify-content:safe center;align-items:flex-end;gap:4px;min-width:0;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}
.cab-tabs::-webkit-scrollbar{display:none}
/* Pestañas que no caben: un degradado en el borde avisa que hay más (antes "Pickleball" salía cortado sin pista) */
.cab-tabs.mas-der{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 48px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 48px),transparent)}
.cab-tabs.mas-izq{-webkit-mask-image:linear-gradient(90deg,transparent,#000 48px);mask-image:linear-gradient(90deg,transparent,#000 48px)}
.cab-tabs.mas-izq.mas-der{-webkit-mask-image:linear-gradient(90deg,transparent,#000 48px,#000 calc(100% - 48px),transparent);mask-image:linear-gradient(90deg,transparent,#000 48px,#000 calc(100% - 48px),transparent)}
.cab-der{grid-area:der;display:flex;justify-content:flex-end;align-items:center;gap:6px;height:64px}
.cab-busq{grid-area:busq;display:flex;justify-content:center;margin-top:2px}
.cat{display:flex;align-items:center;gap:7px;padding:14px 10px 12px;border-bottom:2px solid transparent;color:var(--tenue);font-size:13.5px;font-weight:600;white-space:nowrap;cursor:pointer;text-decoration:none;user-select:none;transition:color .15s;position:relative}
.cat .ico{font-size:24px;line-height:1;filter:grayscale(.15);transition:transform .15s}
.cat:hover{color:var(--noche)}.cat:hover .ico{transform:scale(1.08)}
.cat:hover:after{content:"";position:absolute;left:10px;right:10px;bottom:-2px;height:2px;background:var(--trazo)}
.cat.sel{color:var(--noche);font-weight:700}.cat.sel:after{content:"";position:absolute;left:10px;right:10px;bottom:-2px;height:2px;background:var(--noche)}
.cab-der a.host{color:var(--noche);text-decoration:none;font-weight:600;font-size:14px;padding:10px 14px;border-radius:999px;white-space:nowrap}
.cab-der a.host:hover{background:var(--gris)}



.menu{position:relative}
.menu-panel{display:none;position:absolute;right:0;top:48px;width:264px;max-height:calc(100vh - 110px);max-height:calc(100dvh - 110px);overflow-y:auto;overscroll-behavior:contain;background:var(--blanco);border-radius:16px;box-shadow:0 8px 28px rgba(15,27,45,.18);border:1px solid var(--trazo);padding:8px 0;z-index:40;text-align:left}
.menu-panel.open{display:block}
.menu-panel a,.menu-panel button{display:flex;align-items:center;gap:10px;width:100%;padding:11px 16px;border:0;background:transparent;color:var(--noche);text-decoration:none;font-size:14px;font-weight:500;cursor:pointer;font-family:inherit;text-align:left}
.menu-panel a:hover,.menu-panel button:hover{background:var(--gris)}
.menu-panel a.b,.menu-panel button.b{font-weight:700}
.menu-panel hr{border:0;border-top:1px solid var(--trazo);margin:6px 0}
.menu-panel .yo{display:flex;align-items:center;gap:10px;padding:10px 16px 6px;min-width:0}
.menu-panel .yo img,.menu-panel .yo .ini{width:36px;height:36px;border-radius:50%;object-fit:cover;flex:none;display:inline-flex;align-items:center;justify-content:center;background:var(--tinte);color:var(--teal);font-weight:800}
.menu-panel .yo div{min-width:0}.menu-panel .yo b{display:block;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.menu-panel .yo small{display:block;color:var(--tenue);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* buscador grande (pastilla) */
.busq{display:flex;align-items:center;background:var(--blanco);border:1px solid var(--trazo);border-radius:999px;box-shadow:0 3px 12px rgba(15,27,45,.08);height:66px;padding-left:8px;width:100%;max-width:850px;min-width:0;position:relative;transition:box-shadow .15s}
.busq:hover{box-shadow:0 6px 20px rgba(15,27,45,.14)}
.busq .seg{display:flex;flex-direction:column;justify-content:center;padding:0 24px;min-width:0;height:100%;cursor:pointer;border-radius:999px;position:relative}
.busq .seg+.seg:before{content:"";position:absolute;left:0;top:18px;bottom:18px;width:1px;background:var(--trazo)}
.busq .seg:hover{background:var(--gris)}
.busq:focus-within{background:var(--gris)}
.busq .seg:focus-within{background:var(--blanco);box-shadow:0 6px 20px rgba(10,27,61,.16);z-index:1}
.busq .seg:focus-within+.seg:before,.busq .seg:hover+.seg:before{display:none}
.busq .seg input{caret-color:var(--noche)}
.busq .seg select{padding-right:18px;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='none' stroke='%23333333' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round' d='M6 9l6 6 6-6'/%3E%3C/svg%3E") no-repeat right center/14px;cursor:pointer}
.busq .seg small{font-size:12px;font-weight:700;color:var(--noche);line-height:1.1;margin-bottom:2px}
.busq .seg input,.busq .seg select{border:0;padding:0;margin:0;background:transparent;font-size:14px;font-weight:500;color:var(--noche);height:auto;width:100%;min-width:0;outline:none;box-shadow:none;font-family:inherit;line-height:1.2;-webkit-appearance:none;appearance:none}
.busq .seg input::placeholder{color:var(--tenue);font-weight:500}
.busq .seg.donde{flex:1.4;min-width:0}
.busq .lupa{height:50px;border-radius:999px;background:var(--esmeralda);color:#fff;border:0;display:inline-flex;align-items:center;justify-content:center;gap:8px;margin:0 8px 0 4px;padding:0 18px 0 14px;cursor:pointer;flex:none;font-weight:700;font-size:15px;font-family:inherit;transition:transform .12s,background .15s}
.busq .lupa:hover{background:var(--teal)}.busq .lupa svg{width:18px;height:18px;flex:none}
/* desplegable bajo "Dónde": búsquedas recientes + zonas sugeridas */
.sug{display:none;position:absolute;left:0;top:74px;width:min(460px,100%);background:var(--blanco);border-radius:24px;box-shadow:0 8px 32px rgba(15,27,45,.2);border:1px solid var(--trazo);padding:14px 8px 10px;z-index:41;cursor:default}
.sug.open{display:block}
.sug h5{margin:4px 16px 6px;font-size:12.5px;font-weight:700;color:var(--noche)}
.sug .it{display:flex;align-items:center;gap:14px;width:100%;padding:8px 12px;border:0;background:transparent;border-radius:12px;cursor:pointer;font-family:inherit;text-align:left;color:var(--noche);min-width:0}
.sug .it:hover{background:var(--gris)}
.sug .it .ic{width:44px;height:44px;border-radius:12px;background:var(--gris);display:inline-flex;align-items:center;justify-content:center;font-size:22px;flex:none}
.sug .it.cerca .ic{background:var(--tinte)}
.sug .it b{display:block;font-size:14px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sug .it small{display:block;font-size:12.5px;color:var(--tenue)}
.sug .it div{min-width:0}
.sug.centro{left:0;right:0;width:auto}
.sug.der{left:auto;right:0;width:min(560px,100%)}
.busq .seg.cuando,.busq .seg.hora{flex:1;min-width:0}.busq .seg input[readonly]{cursor:pointer}
/* calendario (dos meses) */
.cal-panel{padding:18px 24px 20px}
.cal-modo{display:flex;justify-content:center;margin-bottom:8px}
.cal-modo button{border:0;background:var(--gris);color:var(--noche);font-family:inherit;font-weight:600;font-size:14px;padding:10px 26px;cursor:pointer}
.cal-modo button:first-child{border-radius:999px 0 0 999px;padding-left:30px}.cal-modo button:last-child{border-radius:0 999px 999px 0;padding-right:30px}
.cal-modo button.on{background:var(--blanco);border-radius:999px;box-shadow:0 2px 8px rgba(15,27,45,.16);border:1px solid var(--trazo)}
.cal-nav{position:relative;height:0}
.cal-nav button{position:absolute;top:8px;width:32px;height:32px;border-radius:50%;border:0;background:transparent;font-size:22px;line-height:1;cursor:pointer;color:var(--noche);font-family:inherit}
.cal-nav button:hover{background:var(--gris)}.cal-nav button:disabled{opacity:.25;cursor:default;background:transparent}
.cal-nav .cal-ant{left:0}.cal-nav .cal-sig{right:0}
.cal-meses{display:grid;grid-template-columns:1fr 1fr;gap:0 40px;padding:0 24px}
.cal-mes{min-width:0}
.cal-tit{text-align:center;font-weight:700;font-size:15px;padding:12px 0 14px}
.cal-grid{display:grid;grid-template-columns:repeat(7,1fr);gap:2px 0;justify-items:center}
.cal-dn{font-size:12px;color:var(--tenue);font-weight:600;padding:4px 0 8px}
.cal-d{width:40px;height:40px;border-radius:50%;border:0;background:transparent;font-family:inherit;font-weight:600;font-size:13.5px;color:var(--noche);cursor:pointer}
.cal-d:hover{box-shadow:inset 0 0 0 1.5px var(--noche)}
.cal-d.off{color:#C4CBC7;text-decoration:line-through;cursor:default;box-shadow:none}
.cal-d.hoy{font-weight:800}.cal-d.sel{background:var(--noche);color:#fff}
.cal-atajos{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px;padding:0 24px}
.cal-atajos .chip{font-size:13px;padding:8px 14px}.cal-atajos .chip.sel{box-shadow:inset 0 0 0 1.5px var(--noche);background:var(--blanco);border-color:var(--noche);color:var(--noche)}
/* panel de horas */
.hora-panel{padding:14px 8px 12px}
.hgrupo{padding:4px 12px 8px}.hgrupo h5{margin:6px 0 8px 4px}
.hchips{display:flex;flex-wrap:wrap;gap:8px}
.hchip{font-size:13px;padding:8px 12px}.hchip.sel{background:var(--noche);color:#fff;border-color:var(--noche)}
.hchip.off{color:#C4CBC7;text-decoration:line-through;cursor:default;box-shadow:none;border-color:var(--gris)}
.hgrupo.off h5{color:#C4CBC7}
.hora-aviso{margin:4px 12px 8px;padding:10px 12px;border-radius:12px;background:var(--warn-bg);color:var(--warn-fg);font-size:13px;font-weight:600}
.ubic-mini #resBusq b{color:var(--noche)}.ubic-mini #resBusq button{margin-left:6px}
@media(max-width:900px){
  .cal-meses{grid-template-columns:1fr;padding:0 16px}.cal-panel{padding:14px 12px 16px}.cal-atajos{padding:0 12px}
  .cal-d{width:36px;height:36px}
  .sug.der{width:100%}
}
/* pastilla compacta */
.busq-mini{display:inline-flex;align-items:center;height:48px;border:1px solid var(--trazo);border-radius:999px;box-shadow:0 1px 2px rgba(15,27,45,.08),0 4px 12px rgba(15,27,45,.05);padding:0 8px 0 20px;color:var(--noche);text-decoration:none;font-size:14px;font-weight:600;white-space:nowrap;min-width:0;transition:box-shadow .15s}
.busq-mini:hover{box-shadow:0 2px 4px rgba(15,27,45,.12),0 6px 16px rgba(15,27,45,.1)}
.busq-mini span{padding:0 16px 0 0;min-width:0;overflow:hidden;text-overflow:ellipsis}
.busq-mini span+span{border-left:1px solid var(--trazo);padding-left:16px}
.busq-mini span.tenue{color:var(--tenue);font-weight:500}
.busq-mini i{width:32px;height:32px;border-radius:50%;background:var(--esmeralda);color:#fff;display:inline-flex;align-items:center;justify-content:center;flex:none;margin-left:4px}
.busq-mini i svg{width:14px;height:14px}.busq-mini .mov,.busq-mini .lupa-mov{display:none}
.cab-mini{grid-area:mini;display:none;justify-content:center;min-width:0}
/* compacta (al hacer scroll) y simple (páginas interiores): logo · pastilla chica · derecha */
.cab.chica,.cab.simple{grid-template-columns:1fr auto 1fr;grid-template-areas:"logo mini der";padding-bottom:8px}
.cab.chica .cab-tabs,.cab.chica .cab-busq{display:none}.cab.chica .cab-mini,.cab.simple .cab-mini{display:flex}
/* modo anfitrión: logo · Hoy/Calendario/Reservas/Ingresos/Canchas · derecha */
.cab.anfitrion{grid-template-columns:1fr auto 1fr;grid-template-areas:"logo tabs der";padding-bottom:0}
.cab.anfitrion .cat{padding:22px 12px 20px;font-size:14px}
@media(max-width:900px){.cab.anfitrion{grid-template-columns:1fr auto;grid-template-areas:"logo der" "tabs tabs"}.cab.anfitrion .cab-tabs{justify-content:flex-start;margin:0 -20px;padding:0 20px}.cab.anfitrion .cat{padding:12px 10px 10px}}
@media(max-width:744px){.cab.anfitrion .cab-tabs{margin:0 -24px;padding:0 24px}}
@media(max-width:560px){.cab.anfitrion .cab-tabs{margin:0 -16px;padding:0 16px}}
/* RESPONSIVO (queja del director, 29-sep-2026: el botón "Editar" de Mis
   canchas se salía de la pantalla del celular). Un chip de grupo con texto
   largo puede partirse en dos líneas en vez de empujar la página. */
.chips .chip{max-width:100%;white-space:normal;text-align:left}
/* menú del modo anfitrión = el del app (cabecera verde + tarjetas con ícono de color) */
.anf-hero{background:linear-gradient(135deg,var(--esmeralda),var(--teal));color:#fff;border-radius:0 0 28px 28px;margin:0 -80px;padding:22px 80px 30px;position:relative}
@media(max-width:1128px){.anf-hero{margin:0 -40px;padding:20px 40px 26px}}@media(max-width:744px){.anf-hero{margin:0 -24px;padding:16px 24px 22px}}@media(max-width:560px){.anf-hero{margin:0 -16px;padding:14px 16px 20px}}
.anf-hero h1{color:#fff;font-size:30px;display:inline-block;vertical-align:middle;margin:0}
.anf-hero .volver{color:#fff;text-decoration:none;font-size:34px;line-height:1;margin-right:14px;vertical-align:middle;display:inline-block}
.anf-hero p{margin:8px 0 0;font-size:17px;opacity:.92;max-width:640px}

.anf-item{display:flex;align-items:center;gap:16px;background:var(--blanco);border-radius:18px;padding:16px 18px;text-decoration:none;color:inherit;box-shadow:0 2px 12px rgba(15,27,45,.08);border:1px solid var(--trazo);transition:box-shadow .15s,transform .15s}
.anf-item:hover{box-shadow:0 8px 24px rgba(15,27,45,.14);transform:translateY(-1px)}
.anf-item .ico,.anf-item-ico{flex:none;width:56px;height:56px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:26px;color:#fff}
.anf-item .txt{flex:1;min-width:0}.anf-item .txt b{display:block;font-size:19px}.anf-item .txt small{display:block;color:var(--tenue);font-size:14px;font-weight:600;margin-top:2px}
.anf-item .chev{font-size:30px;color:var(--tenue);line-height:1}
@media(max-width:560px){.anf-item .pill{display:none}.anf-item .txt b{font-size:17px}.anf-item .ico{width:48px;height:48px;font-size:22px}}
.anf-back{display:inline-block;margin-top:18px;color:var(--tenue);font-weight:700;text-decoration:none;font-size:14px}.anf-back:hover{color:var(--noche)}
/* panel del anfitrión */
.anf-hola{font-size:28px;margin:26px 0 4px}




.anf-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:14px}
.anf-res{background:var(--blanco);border:1px solid var(--trazo);border-radius:16px;padding:14px 16px;box-shadow:var(--sombra);min-width:0}
.anf-res .hora{font-size:20px;font-weight:800}
.anf-res .quien{display:flex;align-items:center;gap:10px;margin-top:8px}
.anf-res .quien>div{flex:1;min-width:0}
.anf-res .quien .sub{overflow-wrap:anywhere}
.anf-res .quien>b{flex:none}
.anf-res .quien .av{width:36px;height:36px;border-radius:50%;background:var(--tinte);color:var(--teal);display:inline-flex;align-items:center;justify-content:center;font-weight:800}
.anf-res .acc{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.anf-res .acc .btn{padding:8px 12px;font-size:13px;flex:0 0 auto;min-width:0}
.anf-vacio{background:var(--gris);border-radius:16px;padding:26px;text-align:center;color:var(--tenue);font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(200px,100%),1fr));gap:14px;margin-top:16px}
.kpi{background:var(--blanco);border:1px solid var(--trazo);border-radius:16px;padding:16px 18px;box-shadow:var(--sombra)}
.kpi small{display:block;color:var(--tenue);font-weight:600;font-size:12.5px}.kpi b{font-size:24px;display:block;margin-top:4px}











.cal-nav2{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:14px}
.cal-nav2 .btn{padding:8px 12px;font-size:13.5px}




/* calendario interactivo del anfitrión */


.modal .quien .av{width:36px;height:36px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;background:var(--tinte);color:var(--teal);font-weight:800;flex:none}
.chk{display:flex;align-items:center;gap:10px;font-weight:700;font-size:14px;cursor:pointer}.chk input{width:18px;height:18px;padding:0;margin:0;accent-color:var(--esmeralda)}.chk small{font-weight:500;color:var(--tenue)}
.aviso.warn{background:var(--warn-bg);color:var(--warn-fg);border-radius:14px;padding:12px 16px;font-weight:600}
.aviso.err,.aviso.bad{background:var(--bad-bg);color:var(--bad-fg);border-radius:14px;padding:12px 16px;font-weight:600}
.toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%) translateY(20px);background:var(--noche);color:#fff;padding:12px 20px;border-radius:12px;font-weight:700;font-size:14.5px;z-index:90;box-shadow:0 8px 24px rgba(10,27,61,.3);opacity:0;transition:opacity .25s,transform .25s;max-width:calc(100vw - 32px)}
.toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
/* tienda y academia (modo anfitrión) */
.prods{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:14px;margin-top:18px}
.prod{display:flex;gap:12px;background:var(--blanco);border:1px solid var(--trazo);border-radius:16px;padding:12px;box-shadow:var(--sombra);min-width:0}
.prod .pf{flex:none;width:96px;height:96px;border-radius:12px;overflow:hidden;background:var(--tinte);display:flex;align-items:center;justify-content:center;font-size:36px}
.prod .pf img{width:100%;height:100%;object-fit:cover}.prod .pb{flex:1;min-width:0}.prod .acciones .btn{flex:0 0 auto;min-width:0;padding:8px 12px;font-size:13px}
.foto-una{width:220px;height:220px;border-radius:16px;overflow:hidden;background:var(--tinte);display:flex;align-items:center;justify-content:center;margin-top:12px;border:1px solid var(--trazo)}
.foto-una img{width:100%;height:100%;object-fit:cover}.foto-una .ph{font-size:48px}
.logo-pick{width:96px;height:96px;border-radius:50%;overflow:hidden;background:var(--tinte);display:flex;align-items:center;justify-content:center;font-size:40px;border:1px solid var(--trazo);flex:none}
.logo-pick img{width:100%;height:100%;object-fit:cover}
.tabla{overflow-x:auto;border:1px solid var(--trazo);border-radius:14px}.tabla table{width:100%;border-collapse:collapse;font-size:14px}
.tabla th{text-align:left;font-size:12.5px;color:var(--tenue);padding:10px 12px;border-bottom:1px solid var(--trazo);white-space:nowrap}.tabla td{padding:10px 12px;border-bottom:1px solid var(--trazo);vertical-align:top}
.tabla tr:last-child td{border-bottom:0}
.planes{display:flex;flex-direction:column;gap:12px;margin-top:12px}

/* Programas y tarifario (Mi academia): programa = tarjeta, tarifas = filas adentro */
.prog-card{border:1px solid var(--trazo);border-radius:14px;padding:14px 16px}.prog-card label{margin-top:10px}
.prog-head{display:flex;justify-content:space-between;align-items:center;gap:8px}.prog-head b{font-size:16px}
.prog-card .mini{width:30px;height:30px;border-radius:50%;border:1px solid var(--trazo);background:#fff;cursor:pointer;font-family:inherit;font-weight:800;flex:none}
.tarifas{display:flex;flex-direction:column;gap:10px;margin-top:6px}.tarifa{background:#F5F7FA;border:1px solid var(--trazo);border-radius:12px;padding:10px 12px 12px}
.tarifa label{margin-top:8px}
.btn.chico{padding:9px 14px;font-size:13.5px}
.lst .badge.aca{background:var(--tinte);color:var(--teal)}
/* Ficha de academia: tarifario por programa + comprobante de matrícula */
.prog{border:1px solid var(--trazo);border-radius:14px;padding:12px 14px;margin-top:12px}.prog-h{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:baseline;margin-bottom:6px}.prog-h b{font-size:16px}.prog-h .sub{margin:0;font-size:13px}
.tarifa-fila{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid #f0f0f0}.tarifa-fila:first-of-type{border-top:0}.tarifa-fila>div:first-child{flex:1;min-width:0}.tarifa-fila .tp{text-align:right;white-space:nowrap}.tarifa-fila .tp b{font-size:16px}.tarifa-fila .tp small{display:block;color:var(--tenue);font-weight:600;font-size:12px}
.tarifa-fila.sel{background:var(--tinte);border-radius:12px;padding:10px 12px;margin:0 -12px}.tarifa-fila .btn.chico{padding:9px 14px;font-size:13.5px;white-space:nowrap}
@media(max-width:640px){.tarifa-fila{flex-wrap:wrap}.tarifa-fila .btn.chico{width:100%}}
.check-ok{width:64px;height:64px;border-radius:50%;background:var(--tinte);color:var(--teal);font-size:34px;font-weight:800;display:flex;align-items:center;justify-content:center;margin:0 auto 10px}
.btn.red-instagram{color:#C13584}.btn.red-facebook{color:#1877F2}.btn.red-youtube{color:#E62117}.btn svg{vertical-align:-3px}.lst .app svg{vertical-align:-3px}.lst .red-instagram{color:#C13584}.lst .red-facebook{color:#1877F2}.lst .red-tiktok{color:#111}.lst .red-youtube{color:#E62117}.pin-precio.aca{background:var(--tinte);color:var(--teal);border-color:var(--esmeralda)}.grupo-aca{margin-top:28px}
.frecs{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(180px,100%),1fr));gap:10px;margin-top:6px}.frec{display:flex;align-items:center;gap:10px}.frec b{min-width:58px}.frec .inp-moneda{flex:1}
.sueltos{margin-top:14px}.suelto{display:flex;justify-content:space-between;align-items:center;gap:8px;border:1px dashed var(--trazo);border-radius:12px;padding:8px 12px;margin-top:6px}
.suelto .mini{width:30px;height:30px;border-radius:50%;border:1px solid var(--trazo);background:#fff;cursor:pointer;font-family:inherit;font-weight:800;flex:none}
/* editor de cancha */

.edit-grid{display:grid;grid-template-columns:240px minmax(0,1fr);gap:28px;align-items:start;margin-top:18px}
.edit-nav{position:sticky;top:96px;display:flex;flex-direction:column;gap:2px}
.edit-nav-it{display:block;padding:10px 14px;border-radius:12px;color:var(--noche);text-decoration:none;font-weight:600;font-size:14.5px}
.edit-nav-it:hover{background:var(--gris)}
.edit-form{display:flex;flex-direction:column;gap:18px;max-width:760px;min-width:0}
.edit-sec h2{font-size:20px;margin:0}.edit-sec .sub{margin-top:4px}.edit-sec .chips{margin-top:12px}
.edit-sec label{margin-top:16px}.req{font-weight:600;color:var(--tenue);font-size:12px;margin-left:6px}
.edit-fotos{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px;margin-top:14px}
.edit-fotos .foto{position:relative;aspect-ratio:1;border-radius:14px;overflow:hidden;background:var(--tinte);border:1px solid var(--trazo)}
.edit-fotos .foto img{width:100%;height:100%;object-fit:cover;display:block}
.edit-fotos .portada{position:absolute;left:8px;top:8px;background:#fff;color:var(--noche);font-weight:800;font-size:12px;padding:4px 8px;border-radius:999px;box-shadow:0 1px 4px rgba(0,0,0,.2)}
.edit-fotos .acc{position:absolute;right:8px;top:8px;display:flex;gap:6px}
.edit-fotos .mini{width:30px;height:30px;border-radius:50%;border:0;background:rgba(255,255,255,.95);color:var(--noche);font-weight:800;cursor:pointer;box-shadow:0 1px 4px rgba(0,0,0,.25);font-family:inherit}
.edit-fotos .mini:hover{background:#fff}
.inp-moneda{display:flex;align-items:center;border:1px solid var(--trazo);border-radius:var(--r-btn);overflow:hidden;max-width:260px}
.inp-moneda span{padding:0 14px;font-weight:800;color:var(--tenue);background:var(--gris);align-self:stretch;display:flex;align-items:center}
.inp-moneda input{border:0;border-radius:0}.inp-moneda:focus-within{outline:2px solid var(--esmeralda)}.inp-moneda input:focus{outline:none}
.servs{display:flex;flex-direction:column;gap:10px;margin-top:12px}
.serv{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.serv .precio-serv{display:flex;align-items:center;gap:8px;margin:0;font-weight:800;color:var(--tenue)}
.serv .precio-serv input{width:120px;padding:9px 12px}
.barra-guardar{position:sticky;bottom:0;background:var(--blanco);border-top:1px solid var(--trazo);padding:12px 0;margin-top:26px;z-index:15}
.barra-guardar .wrap-xl{display:flex;align-items:center;justify-content:space-between;gap:16px}
.barra-guardar .btn{flex:none;padding:13px 26px}#msgGuardar.err{color:var(--bad-fg);font-weight:700}
@media(max-width:560px){#msgGuardar:not(.err){display:none}.barra-guardar .btn{flex:1 1 0;min-width:0;width:auto;padding-left:12px;padding-right:12px}}
@media(max-width:900px){.edit-grid{grid-template-columns:1fr;gap:8px}.edit-nav{position:static;flex-direction:row;overflow-x:auto;gap:6px;padding-bottom:6px}.edit-nav-it{white-space:nowrap;border:1px solid var(--trazo);padding:8px 12px;border-radius:999px;font-size:13.5px}}
.mov{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-top:1px solid var(--trazo);font-size:14px}
.mov small{display:block;color:var(--tenue);font-weight:600}
@media(max-width:1400px){
  /* las 8 pestañas ya no caben junto al logo: pasan a su propia fila, centradas bajo el buscador */
  .cab{grid-template-columns:1fr auto;grid-template-areas:"logo der" "busq busq" "tabs tabs";column-gap:8px;padding-top:4px;padding-bottom:0}
  .cab-tabs{border-top:1px solid var(--trazo);margin-top:8px}
  .cat{padding:12px 10px 10px}
}
@media(max-width:1060px){
  .cab-logo,.cab-der{height:56px}
  .cab-tabs{justify-content:flex-start;margin:8px -20px 0;padding:0 20px}
  .cab-busq{margin:2px 0 6px}
}
@media(max-width:900px){
  .cab-der a.host{display:none}
  .busq{height:56px}.busq .seg{padding:0 12px}.busq .seg input{text-overflow:ellipsis}
  .busq .lupa{width:44px;height:44px;padding:0;margin-right:6px}.busq .lupa span{display:none}
  .sug{top:64px;width:100%;border-radius:18px}
  .busq-mini span.tenue{display:none}
  /* páginas interiores en móvil: logo + avatar arriba y la pastilla a TODO el ancho debajo;
     al hacer scroll en la portada queda solo la pastilla. Antes las tres cosas iban en una fila y el logo se montaba sobre la pastilla. */
  .cab.simple{grid-template-columns:1fr auto;grid-template-areas:"logo der" "mini mini";padding-bottom:10px}
  .cab.chica{grid-template-columns:1fr;grid-template-areas:"mini";padding-top:8px;padding-bottom:8px}
  .cab.chica .cab-logo,.cab.chica .cab-der{display:none}
  .cab-mini{width:100%}.cab-mini .busq-mini{width:100%;height:54px;padding:0 16px;gap:12px}
  .cab-mini .busq-mini span,.cab-mini .busq-mini>i:last-child{display:none}
  .cab-mini .busq-mini .lupa-mov{display:inline-flex;width:auto;height:auto;background:transparent;color:var(--noche);margin:0}.cab-mini .busq-mini .lupa-mov svg{width:18px;height:18px}
  .cab-mini .busq-mini .mov{display:flex;flex-direction:column;min-width:0;line-height:1.2}
  .cab-mini .busq-mini .mov b{font-size:14px;font-weight:700}.cab-mini .busq-mini .mov small{font-size:12px;color:var(--tenue);font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .cab-logo .wm{white-space:nowrap}
}
@media(max-width:560px){.cab-logo .wm{font-size:20px!important}.cab-der .av{width:34px;height:34px}}
/* pantallas de app (shell(pantalla=…)): en móvil la mensajería no lleva la pastilla de búsqueda y el chat
   ocupa toda la pantalla con su propia cabecera */
@media(max-width:899px){
  body.pcg-msj .cab.simple{grid-template-columns:1fr auto;grid-template-areas:"logo der";padding-bottom:8px}
  body.pcg-msj .cab.simple .cab-mini{display:none}
  body.pcg-chat header.nav,body.pcg-chat #abrirApp{display:none}
  body.pcg-chat{overflow:hidden;overscroll-behavior:none}
}
@media(max-width:560px){.busq .seg{padding:0 9px}.busq .seg small{font-size:12px}.busq .seg input{font-size:13px}.busq .seg.donde{flex:1.5}.busq .seg.hora{flex:.8}.cab-tabs{margin:0 -16px;padding:0 16px}.cat{padding:12px 8px 10px}}
/* filtros del explorador (botón + chips) */
.filtros{flex:none;display:inline-flex;align-items:center;gap:8px;border:1px solid var(--trazo);border-radius:14px;padding:10px 14px;font-weight:700;font-size:13.5px;background:var(--blanco);cursor:pointer;color:var(--noche);font-family:inherit}
.filtros:hover{border-color:var(--noche)}.filtros.on{border-color:var(--noche);box-shadow:inset 0 0 0 1px var(--noche)}
.barra-filtros{display:flex;align-items:center;gap:10px;padding:12px 0 4px;min-width:0}
.barra-filtros .chip{font-size:13.5px;padding:10px 14px;border-radius:14px}
.filtros .n{display:inline-flex;align-items:center;justify-content:center;min-width:18px;height:18px;border-radius:999px;background:var(--noche);color:#fff;font-size:12px;margin-left:6px;padding:0 5px}
body.sin-scroll{overflow:hidden}
.modal{display:none;position:fixed;inset:0;background:rgba(10,27,61,.5);z-index:60;align-items:center;justify-content:center;padding:24px 16px}
.modal.open{display:flex}
.modal-caja{background:var(--blanco);border-radius:24px;width:100%;max-width:568px;max-height:calc(100vh - 48px);display:flex;flex-direction:column;box-shadow:0 12px 40px rgba(10,27,61,.3);overflow:hidden}
.modal-cab{position:relative;display:flex;align-items:center;justify-content:center;height:64px;border-bottom:1px solid var(--trazo);flex:none}
.modal-cab h3{font-size:16px}
.modal-cab .cerrar{position:absolute;left:16px;top:16px;width:32px;height:32px;border-radius:50%;border:0;background:transparent;font-size:15px;cursor:pointer;color:var(--noche);font-family:inherit}
.modal-cab .cerrar:hover{background:var(--gris)}
.modal-cuerpo{overflow-y:auto;padding:8px 24px 16px;flex:1;min-height:0}
.modal-cuerpo section{padding:22px 0;border-bottom:1px solid var(--trazo)}.modal-cuerpo section:last-child{border-bottom:0}
.modal-cuerpo h4{margin:0 0 14px;font-size:18px;font-weight:600}
/* Accesibilidad (W2.7): foco visible en TODO lo interactivo, no solo en inputs */
a:focus-visible,button:focus-visible,summary:focus-visible,[role=button]:focus-visible,.chip:focus-visible,[tabindex]:focus-visible{outline:3px solid var(--esmeralda);outline-offset:2px}
button.btn,a.btn,button.chip,a.chip,.redondo{min-height:44px}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
/* Pago con comprobante (cobro directo al club) */
.vch-ov{position:fixed;inset:0;background:rgba(10,27,61,.5);z-index:78;display:flex;align-items:center;justify-content:center;padding:24px 16px}
.vch{background:var(--blanco);border-radius:var(--r-lg);max-width:520px;width:100%;max-height:calc(100dvh - 48px);overflow-y:auto;padding:20px 22px;box-shadow:var(--sombra2)}
.vch-cab{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}.vch-cab h3{margin:2px 0 0;font-size:22px}
.vch-k{font-size:12px;font-weight:700;color:var(--ok-fg);text-transform:uppercase;letter-spacing:.04em}
.vch-x{width:44px;height:44px;border-radius:50%;border:1px solid var(--trazo);background:var(--blanco);font-size:16px;cursor:pointer;flex:none}
.vch-reloj{margin:12px 0 4px;padding:10px 12px;border-radius:var(--r-btn);background:var(--warn-bg);color:var(--warn-fg);font-size:14px}
.vch-pasos{padding-left:20px;margin:10px 0 0}.vch-pasos>li{margin:0 0 16px;font-size:15px}.vch-pasos input[type=text],.vch-pasos input:not([type]){margin-top:6px}
.vch-medio{border:1px solid var(--trazo);border-radius:var(--r);padding:12px 14px;margin:10px 0}
.vch-mt{font-weight:800}.vch-tit{font-size:14px;color:var(--tenue);margin:2px 0 6px}
.vch-dato{display:flex;align-items:center;gap:10px;padding:6px 0;border-top:1px dashed var(--trazo)}.vch-dato span{font-size:13px;color:var(--tenue);min-width:58px}
.vch-dato b{flex:1;min-width:0;overflow-wrap:anywhere;font-size:16px}
.vch-copiar{min-height:44px;padding:0 14px;border-radius:999px;border:1px solid var(--trazo);background:var(--blanco);font-weight:700;cursor:pointer}
.vch-qr{display:block;max-width:200px;width:100%;margin:8px auto 0;border-radius:var(--r-btn)}
.vch-nota{font-size:13px;color:var(--tenue);margin-top:6px}
.vch-foto{display:flex;align-items:center;justify-content:center;min-height:52px;margin-top:6px;border:2px dashed var(--trazo);border-radius:var(--r);cursor:pointer;font-weight:700}
.vch-foto input{position:absolute;opacity:0;width:1px;height:1px}.vch-foto:focus-within{outline:3px solid var(--esmeralda);outline-offset:2px}
.vch-prev{display:block;max-height:220px;max-width:100%;margin:10px auto 0;border-radius:var(--r-btn)}
.vch-pie{font-size:12.5px;margin-top:10px}
@media (max-width:600px){.vch-ov{align-items:flex-end;padding:0}.vch{border-radius:22px 22px 0 0;max-height:92dvh;padding:16px 18px calc(16px + env(safe-area-inset-bottom,0px))}}
.pcg-dlg{display:none;position:fixed;inset:0;background:rgba(10,27,61,.5);z-index:80;align-items:center;justify-content:center;padding:24px 16px}.pcg-dlg.open{display:flex}
.pcg-dlg .caja{background:var(--blanco);border-radius:24px;width:100%;max-width:420px;padding:28px 24px 20px;text-align:center;box-shadow:0 12px 40px rgba(10,27,61,.3);animation:pop .18s ease-out;display:flex;flex-direction:column;align-items:center;max-height:calc(100vh - 48px);max-height:calc(100dvh - 48px)}
.pcg-dlg .ico{width:56px;height:56px;border-radius:50%;background:var(--tinte);display:inline-flex;align-items:center;justify-content:center;font-size:26px;margin-bottom:12px;flex:none}.pcg-dlg .ico.mal{background:#FDECE8}.pcg-dlg .ico svg{color:var(--azul)}.pcg-dlg .ico.mal svg{color:#C13515}.pcg-ic{vertical-align:-.2em;flex:none}
.pcg-dlg .ico.marca{background:var(--blanco);box-shadow:0 2px 10px rgba(10,27,61,.12)}.pcg-dlg .ico img{width:38px;height:38px;object-fit:contain;display:block}
.pcg-dlg h3{margin:0 0 8px;font-size:19px;color:var(--noche);flex:none}.pcg-dlg p,.pcg-dlg .msg{margin:0 0 20px;color:var(--tenue);font-size:15px;line-height:1.45}
.pcg-dlg .msg{width:100%;min-height:0;flex:0 1 auto;overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain;padding:0 2px}
.pcg-dlg .btn{width:100%;padding:14px 18px;font-size:15.5px;flex:none}.pcg-dlg .btn.mal{background:var(--rojo)}.pcg-dlg .txt{display:block;width:100%;margin-top:6px;padding:12px;border:0;background:transparent;color:var(--noche);font-weight:700;font-size:15px;cursor:pointer;font-family:inherit;border-radius:12px;flex:none}.pcg-dlg .txt:hover{background:var(--gris)}
/* Móvil: el diálogo es una HOJA INFERIOR. El contenido largo (p. ej. el
   resumen de pago con el desglose abierto) se desplaza DENTRO de la hoja y los botones quedan
   siempre a la vista (queja del director, 28-sep-2026: "la web debe de ser responsiva"). */
@media (max-width:600px){.pcg-dlg{align-items:flex-end;padding:0}.pcg-dlg .caja{max-width:none;border-radius:22px 22px 0 0;padding:12px 18px calc(14px + env(safe-area-inset-bottom,0px));max-height:92vh;max-height:92dvh;animation:subir .22s ease-out;box-shadow:0 -8px 30px rgba(10,27,61,.25)}
.pcg-dlg .caja::before{content:'';display:block;width:40px;height:4px;border-radius:2px;background:#DDDDDD;margin:0 auto 12px;flex:none}
.pcg-dlg .ico{width:44px;height:44px;font-size:21px;margin-bottom:8px}.pcg-dlg h3{font-size:17px}.pcg-dlg p,.pcg-dlg .msg{font-size:14px;margin-bottom:14px}.pcg-dlg .btn{padding:13px 16px;font-size:15px}.pcg-dlg .txt{padding:10px;font-size:14.5px}}
@keyframes subir{0%{transform:translateY(40px);opacity:0}100%{transform:none;opacity:1}}
.pcg-barra{position:fixed;top:0;left:0;right:0;height:3px;z-index:120;pointer-events:none;opacity:0;transition:opacity .25s}.pcg-barra.on{opacity:1}.pcg-barra i{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--esmeralda),#7E98FF);box-shadow:0 0 8px rgba(48,86,237,.5)}.pcg-barra.on i{animation:pcgBarra 8s cubic-bezier(.1,.7,.2,1) forwards}.pcg-barra.fin i{animation:none;width:100%;transition:width .2s}@keyframes pcgBarra{0%{width:0}20%{width:45%}60%{width:75%}100%{width:92%}}
.pcg-velo{display:none;position:fixed;inset:0;background:rgba(10,27,61,.35);backdrop-filter:blur(2px);z-index:90;align-items:center;justify-content:center;padding:16px}.pcg-velo.open{display:flex}
.pcg-velo .tarjeta{background:var(--blanco);border-radius:20px;padding:24px 28px;display:flex;flex-direction:column;align-items:center;gap:14px;color:var(--noche);font-weight:700;font-size:15px;box-shadow:0 12px 40px rgba(10,27,61,.3);min-width:220px;text-align:center}
.pcg-velo .aro{width:46px;height:46px;border-radius:50%;border:4px solid var(--gris);border-top-color:var(--esmeralda);animation:pcgGiro .8s linear infinite}@keyframes pcgGiro{to{transform:rotate(360deg)}}
.modal-cuerpo .sub{margin:-8px 0 14px;font-size:14px}
.modal-cuerpo .chips{display:flex;flex-wrap:wrap;gap:8px}.modal-cuerpo .chip small{color:var(--tenue);font-weight:600}
.modal-cuerpo .chip.sel{background:var(--noche);color:#fff;border-color:var(--noche)}.modal-cuerpo .chip.sel small{color:#cfd6d2}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
@media(max-width:560px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
.tile{display:flex;flex-direction:column;align-items:center;gap:10px;padding:16px 8px 14px;border:1px solid var(--trazo);border-radius:14px;background:var(--blanco);cursor:pointer;font-family:inherit;font-size:13.5px;font-weight:500;color:var(--noche);text-align:center;transition:border-color .12s,box-shadow .12s}
.tile .ico{font-size:40px;line-height:1}
.tile:hover{border-color:var(--noche)}.tile.sel{border-color:var(--noche);box-shadow:inset 0 0 0 1px var(--noche);background:var(--gris)}




.histo{display:flex;align-items:flex-end;gap:2px;height:64px;padding:0 8px;margin-bottom:-6px}
.histo i{flex:1;background:#D9DFDC;border-radius:3px 3px 0 0;min-width:0}.histo i.on{background:var(--esmeralda)}
.rango{position:relative;height:28px;margin:0 8px}
.rango:before{content:"";position:absolute;left:0;right:0;top:13px;height:2px;background:var(--trazo)}
.rango input[type=range]{position:absolute;left:0;right:0;top:0;width:100%;margin:0;height:28px;background:transparent;-webkit-appearance:none;appearance:none;pointer-events:none;outline:none}
.rango input[type=range]::-webkit-slider-runnable-track{height:2px;background:transparent}
.rango input[type=range]::-moz-range-track{height:2px;background:transparent}
.rango input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;pointer-events:auto;width:30px;height:30px;border-radius:50%;background:#fff;border:1px solid var(--trazo);box-shadow:0 2px 6px rgba(10,27,61,.2);cursor:grab;margin-top:-14px}
.rango input[type=range]::-moz-range-thumb{pointer-events:auto;width:30px;height:30px;border-radius:50%;background:#fff;border:1px solid var(--trazo);box-shadow:0 2px 6px rgba(10,27,61,.2);cursor:grab}
.topes{display:flex;gap:12px;margin-top:18px}
.topes label{flex:1;font-size:12.5px;color:var(--tenue);font-weight:600}
.tope{display:flex;align-items:center;gap:6px;border:1px solid var(--trazo);border-radius:999px;padding:10px 16px;margin-top:6px;color:var(--noche);font-weight:600;font-size:14px}
.tope input{border:0;padding:0;width:100%;min-width:0;font-family:inherit;font-weight:600;font-size:14px;color:var(--noche);outline:none;background:transparent;box-shadow:none;height:auto;-moz-appearance:textfield}
.tope input::-webkit-outer-spin-button,.tope input::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}
.modal-pie{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 24px;border-top:1px solid var(--trazo);flex:none}
.modal-pie .limpiar{border:0;background:transparent;font-family:inherit;font-weight:600;font-size:15px;color:var(--noche);text-decoration:underline;cursor:pointer;padding:8px 0}
.modal-pie .btn{padding:14px 22px;font-size:15px}
@media(max-width:560px){.modal{padding:0}.modal-caja{max-width:none;max-height:100vh;border-radius:0;height:100%}}
.expl{display:grid;grid-template-columns:minmax(0,1fr);gap:0;align-items:start;padding-top:8px}
.expl>*{min-width:0}
.expl.con-mapa{grid-template-columns:minmax(0,1fr) minmax(0,42%);gap:24px}
.expl .mapa-lado{display:none}
.expl.con-mapa .mapa-lado{display:block;position:sticky;top:98px}
.expl.con-mapa .mapa-lado .mapa{height:calc(100vh - 122px);min-height:420px;border-radius:14px;box-shadow:none;border:1px solid var(--trazo)}
@media(max-width:900px){
  .expl.con-mapa{grid-template-columns:minmax(0,1fr)}
  .expl.con-mapa .lista{display:none}
  .expl.con-mapa .mapa-lado{position:static}
  .expl.con-mapa .mapa-lado .mapa{height:calc(100vh - 200px);min-height:360px;border-radius:14px}
}
.tit{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:22px 0 10px}
.tit h2{font-size:22px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}.tit .cerca{color:var(--tenue);font-weight:600;font-size:14px}
@media(max-width:560px){.tit h2{font-size:19px}.tit .cerca{display:none}}
.lst-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(250px,100%),1fr));gap:28px 20px}
@media(max-width:760px){.lst-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 14px}}
@media(max-width:440px){.lst-grid{grid-template-columns:1fr}}
.expl.con-mapa .lst-grid{grid-template-columns:repeat(auto-fill,minmax(min(230px,100%),1fr))}
.lst{display:block;color:inherit;text-decoration:none;min-width:0}
.lst .foto{position:relative;border-radius:14px;overflow:hidden;aspect-ratio:1/0.95;background:var(--gris)}
.lst .fotos{display:flex;height:100%;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none}
.lst .fotos::-webkit-scrollbar{display:none}
/* Canchas de Google aún sin registrar: sin foto, tarjeta baja; se muestran 8 y "Ver más". */
#gridDesc .lst .foto:has(.sinfoto){aspect-ratio:16/9}
#gridDesc .lst .sinfoto{font-size:40px}
#gridDesc .lst.desc-extra{display:none!important}
.desc-mas{display:flex;justify-content:center;margin:18px 0 6px}
.lst .fotos img,.lst .fotos .sinfoto{flex:0 0 100%;width:100%;height:100%;object-fit:cover;scroll-snap-align:start;aspect-ratio:auto;display:block}
.lst .fotos .sinfoto{font-size:56px;display:flex}
.lst .fotos img{color:transparent}
.lst .foto img{transition:transform .35s}.lst:hover .foto img{transform:scale(1.03)}
.lst .badge{position:absolute;top:12px;left:12px;background:var(--blanco);color:var(--noche);font-size:12px;font-weight:800;padding:6px 10px;border-radius:999px;box-shadow:0 1px 4px rgba(15,27,45,.2)}
.lst .badge.pend{background:rgba(255,255,255,.92);color:var(--tenue)}
.lst .corazon{position:absolute;top:10px;right:10px;width:32px;height:32px;border:0;background:transparent;cursor:pointer;padding:0;display:inline-flex;align-items:center;justify-content:center}
.lst .corazon svg{width:24px;height:24px;fill:rgba(15,27,45,.5);stroke:#fff;stroke-width:2;transition:transform .15s}
.lst .corazon:hover svg{transform:scale(1.1)}.lst .corazon.on svg{fill:var(--naranja);stroke:var(--naranja)}
.lst .dots{position:absolute;left:0;right:0;bottom:10px;display:flex;justify-content:center;gap:4px;pointer-events:none}
.lst .dots i{width:6px;height:6px;border-radius:50%;background:rgba(255,255,255,.6)}.lst .dots i:first-child{background:#fff}
.lst .flecha{position:absolute;top:50%;transform:translateY(-50%);width:28px;height:28px;border-radius:50%;background:rgba(255,255,255,.92);border:0;display:none;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 1px 4px rgba(15,27,45,.25);font-size:14px;font-weight:800;color:var(--noche);padding:0}
.lst .flecha.izq{left:10px}.lst .flecha.der{right:10px}
@media(hover:hover){.lst:hover .flecha{display:inline-flex}}
.lst .lb{padding:10px 2px 0;display:flex;flex-direction:column;gap:2px;font-size:14px}
.lst .l1{display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.lst .l1 b{font-weight:800;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.lst .rate{white-space:nowrap;font-weight:700;font-size:13.5px;color:var(--noche)}
.lst .l2{color:var(--tenue);font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lst .l3{margin-top:4px}.lst .l3 b{font-weight:800;font-size:15px}
.lst .l3 .app{display:inline-block;margin-top:6px;border:1px solid var(--trazo);border-radius:8px;padding:5px 9px;font-size:12px;font-weight:700;color:var(--noche)}
.lst.pend .foto img,.lst.pend .foto .sinfoto{filter:saturate(.55)}
.btn-mapa{position:fixed;left:50%;transform:translateX(-50%);bottom:24px;z-index:25;background:var(--noche);color:#fff;border:0;border-radius:999px;padding:13px 20px;font-weight:800;font-size:14px;cursor:pointer;box-shadow:0 8px 24px rgba(15,27,45,.28);display:inline-flex;align-items:center;gap:8px;font-family:inherit}
.btn-mapa:hover{transform:translateX(-50%) scale(1.03)}
.ubic-mini{display:flex;align-items:flex-start;gap:8px;flex-wrap:nowrap;font-size:13.5px;font-weight:600;color:var(--tenue);padding:14px 0 0}.ubic-mini>span:first-child{flex:none}.ubic-mini #ubicTxt{flex:1;min-width:0}.ubic-mini select{width:auto;display:inline-block;padding:4px 8px;border:1px solid var(--trazo);border-radius:999px;font:inherit;font-weight:700;background:var(--blanco);min-height:32px}
.ubic-mini button{border:0;background:transparent;color:var(--esmeralda);font-weight:800;cursor:pointer;font-family:inherit;font-size:13.5px;padding:0;text-decoration:underline}
.vacio{padding:40px 0;text-align:center;color:var(--tenue);font-weight:600}
/* sesión con Google */
.links a.yo{display:inline-flex;align-items:center;gap:8px;padding:5px 10px 5px 5px;border:1px solid var(--trazo);border-radius:999px;background:var(--blanco)}
.links a.yo:hover{background:var(--blanco);box-shadow:var(--sombra)}
.avatar{width:28px;height:28px;border-radius:50%;object-fit:cover;display:inline-flex;align-items:center;justify-content:center;background:var(--tinte);color:var(--teal);font-weight:800;font-size:13px}
@media(max-width:640px){.links a.yo,.links a.entrar{display:inline-flex}.links a.yo .nom{display:none}}
/* Servicios extra de la ficha: fila tocable de 48 px; la cantidad sale solo al marcarlo. */
/* Acciones del local en la ficha: en el celular el texto no se parte en dos líneas. */
.acc-local{margin:6px 0 14px}
.acc-local .btn{white-space:nowrap}
@media (max-width:600px){.acc-local .btn{font-size:14px;padding-left:10px;padding-right:10px}}
label.extra{display:flex;gap:10px;align-items:center;flex-wrap:wrap;min-height:48px;margin:8px 0;padding:8px 12px;border:1px solid var(--trazo);border-radius:var(--r-sm);font-weight:600;cursor:pointer}
label.extra:has(input:checked){border-color:var(--esmeralda);background:var(--tinte)}
label.extra input[type=checkbox]{width:20px;height:20px;flex:none;margin:0;accent-color:var(--esmeralda)}
label.extra small{color:var(--tenue)}
label.extra select.cant{display:none;width:auto;margin-left:auto;padding:6px 10px}
label.extra:has(input:checked) select.cant{display:block}
.login-box{background:var(--tinte);border-radius:var(--r);padding:16px 18px;margin-top:8px}
.login-box b{font-size:15px}
.quien{display:flex;align-items:center;gap:12px;margin:10px 0 4px;padding:12px 14px;border:1px solid var(--trazo);border-radius:var(--r);background:var(--blanco)}
.quien img,.quien .ini{width:40px;height:40px;border-radius:50%;object-fit:cover;flex:none}
.quien .m{font-size:13px;color:var(--tenue);font-weight:600}
.quien>div{flex:1;min-width:0}.quien .btn{padding:8px 12px;font-size:13px}
.marca{margin-top:56px;border-top:0}
.marca section{padding:44px 0}
.marca section:first-child{border-top:0}
/* Accesibilidad (ronda 3, al FINAL de la hoja para ganar a las reglas de arriba): ningún texto visible bajo 12px (el <small> del navegador
   baja a ~10.8px dentro de un texto de 13px) */
small{font-size:max(12px,.83em)}
/* …y en pantallas TÁCTILES todo lo que se toca mide al menos 44px de alto (en
   escritorio, con mouse, el diseño queda igual). Solo cambia el alto del área
   táctil: los textos y colores no se mueven. */
@media (pointer:coarse){
  .chip,.btn,.mp-mini,.mj-chip,select,.bil-nav a,.jp-link,.anf-back,.pr-back,.pr-limpiar,.tn-sec a,.busq-mini,.ubic-mini select{min-height:44px}
  .anf-back,.pr-back,.pr-limpiar,.tn-sec a,.viaje .vacc .lnk{display:inline-flex;align-items:center}
  .viaje .vacc .lnk{min-height:44px}
  .wm{min-height:44px}
  .lst .corazon{min-width:44px;min-height:44px;top:4px;right:4px}
  .mj-cab .vol{min-width:44px;min-height:44px;display:inline-flex;align-items:center;justify-content:center}
  .anf-hero .volver{min-width:44px;min-height:44px;display:inline-flex;align-items:center}
  .modal-cab .cerrar{min-width:44px;min-height:44px;top:10px;left:10px}
  /* Pie: cada enlace es una fila de 44px (antes ~20px con 7px de margen). */
  .pie-cols a{display:flex;align-items:center;min-height:44px;margin:0}
  .pie-cols a.libro{display:inline-flex;margin-top:8px}
  .pie-redes a{width:44px;height:44px}
  .pie-bajo a{display:inline-flex;align-items:center;min-height:44px}
}
"""
from web.estilos_anfitrion import CSS as _CSS_ANFITRION  # noqa: E402 — modo anfitrión (va al final)
CSS += _CSS_ANFITRION
from web.estilos_rediseno import CSS as _CSS_REDISENO  # noqa: E402 — rediseño azul (nov-2026): lo último, gana
CSS += _CSS_REDISENO
from web.nav_anfitrion import CSS as _CSS_NAV_ANF  # noqa: E402 — barra del modo anfitrión (16-nov-2026)
CSS += _CSS_NAV_ANF
from web.anfitrion_inicio import CSS as _CSS_INICIO_ANF  # noqa: E402 — tablero de /anfitrion (16-nov-2026)
CSS += _CSS_INICIO_ANF
from web.vista_anfitrion import CSS_TODO as _CSS_VISTAS_ANF  # noqa: E402 — kit + vistas del modo anfitrión (16-nov-2026)
CSS += _CSS_VISTAS_ANF
from web.estilos_v2 import CSS as _CSS_V2  # noqa: E402 — capa visual v2 (21-dic-2026): lo último, gana
CSS += _CSS_V2
from web.estilos_v3 import CSS as _CSS_V3  # noqa: E402 — rediseño v3 (dic-2026): lo último, gana
CSS += _CSS_V3
from web.estilos_v3_jugador import CSS as _CSS_V3_JUG  # noqa: E402 — v3: páginas del jugador
CSS += _CSS_V3_JUG
from web.estilos_v3_anfitrion import CSS as _CSS_V3_ANF  # noqa: E402 — v3: modo anfitrión
CSS += _CSS_V3_ANF


def e(s) -> str:
    return _html.escape(str(s if s is not None else ""), quote=True)


# ── WhatsApp desde la web ────────────────────────────────────────────────────
# WhatsApp para WINDOWS rompe los caracteres fuera del plano básico (emojis de
# 4 bytes: 🏆 📊 👉 📍 🎁 💰 📲 📅 🏁 🔗 💪…) cuando el texto llega por un
# enlace `wa.me/?text=`: los muestra como "��" (queja del director,
# 26-sep-2026, captura de un resumen compartido desde Mis campeonatos). Los
# emojis de 2 bytes (⚽ ⭐ ✅ ➡ ⚑ ✨ ⚔ ⚡ ☎ ✔ ▶) sí llegan bien en todos lados.
# Regla: todo enlace de WhatsApp que arme la WEB pasa por `enlace_whatsapp`,
# que traduce los emojis astrales a un equivalente básico y quita los que no
# tienen traducción (nunca "�"). El APK comparte desde el teléfono y no tiene
# este problema, así que su texto queda como está.
_WA_EMOJI_SEGURO = {
    "🏆": "⭐", "🥇": "⭐", "🥈": "✨", "🥉": "✨", "🎁": "✨", "🎉": "✨",
    "👉": "➡", "📲": "➡", "🔗": "➡", "📊": "▶", "📋": "▶", "🏊": "▶",
    "📍": "⚑", "🏁": "⚑", "📅": "⌚", "🗓": "⌚", "⏱": "⏱", "💰": "$",
    "💪": "✊", "🙌": "✊", "🔥": "⚡", "💬": "✉", "📞": "☎", "📱": "☎",
    "🎾": "⭐", "🏀": "⭐", "🏐": "⭐", "🏓": "⭐", "🥅": "⭐", "🎯": "⭐",
    "⚔️": "⚔", "⚽️": "⚽",
}


def texto_whatsapp(texto: str) -> str:
    """El mismo texto sin caracteres fuera del plano básico (ver arriba)."""
    t = str(texto or "")
    for k, v in _WA_EMOJI_SEGURO.items():
        t = t.replace(k, v)
    # Selector de variante (FE0F) suelto y cualquier astral sin traducción.
    t = "".join(ch for ch in t if ord(ch) <= 0xFFFF and ch != "\ufe0f")
    # Espacios dobles que dejan los emojis quitados, sin tocar los saltos.
    return "\n".join(" ".join(l.split(" ")).replace("  ", " ").rstrip() for l in t.split("\n"))


# En ESCRITORIO (la captura del director del 26-sep-2026 mostraba "�" incluso
# en ⚽, que es de 2 bytes) WhatsApp para Windows solo respeta el rango
# Latin-1: el texto para PC va SIN emojis y con la tipografía simple.
_WA_PC_TEXTO = {"–": "-", "—": "-", "…": "...", "’": "'", "‘": "'", "“": '"',
                "”": '"', "✅": "-", "✔": "-", "➡": ">", "👉": ">", "🥇": "1.",
                "🥈": "2.", "🥉": "3."}


def texto_whatsapp_pc(texto: str) -> str:
    """Solo caracteres Latin-1 (≤ U+00FF): lo único que WhatsApp Windows pinta
    bien cuando el texto llega por `wa.me`. Conserva *negritas* y saltos."""
    t = str(texto or "")
    for k, v in _WA_PC_TEXTO.items():
        t = t.replace(k, v)
    t = "".join(ch for ch in t if ord(ch) <= 0xFF)
    return "\n".join(" ".join(l.split(" ")).replace("  ", " ").strip() for l in t.split("\n"))


def enlace_whatsapp(texto: str, tel: str = "", pc: bool = False) -> str:
    """`https://wa.me/[tel]?text=…`. Móvil: emojis de 2 bytes (`texto_whatsapp`);
    `pc=True`: solo Latin-1 (`texto_whatsapp_pc`)."""
    import urllib.parse as _up
    digitos = "".join(ch for ch in str(tel or "") if ch.isdigit())
    t = texto_whatsapp_pc(texto) if pc else texto_whatsapp(texto)
    return f"https://wa.me/{digitos}?text={_up.quote(t)}"


def boton_whatsapp(texto: str, etiqueta: str = "", clase: str = "btn",
                   tel: str = "", extra: str = "") -> str:
    """Botón de WhatsApp de la web: el `href` es la versión de ESCRITORIO (sin
    emojis) y `data-wa-movil` la completa; `JS_NAV` cambia al móvil por UA al
    hacer clic. Así el mensaje nunca llega con "�" en ninguna plataforma."""
    if not etiqueta:
        from web import iconos as _ic
        etiqueta = _ic.svg("whatsapp", 18) + " WhatsApp"
    return (f"<a class='{e(clase)}' href='{e(enlace_whatsapp(texto, tel, pc=True))}' "
            f"data-wa-movil='{e(enlace_whatsapp(texto, tel))}' target='_blank' "
            f"rel='noopener'{(' ' + extra) if extra else ''}>{etiqueta}</a>")


PELOTA_SVG = (
    "<svg viewBox='0 0 24 24' aria-hidden='true'><circle cx='12' cy='12' r='10' fill='#3056ED'/>"
    "<path fill='#fff' d='M12 6.2l3.3 2.4-1.3 3.9H10l-1.3-3.9L12 6.2z'/>"
    "<path fill='none' stroke='#fff' stroke-width='1.4' d='M12 6.2V3.5M15.3 8.6l2.6-.9M14 12.5l1.9 2.3M10 12.5l-1.9 2.3M8.7 8.6l-2.6-.9'/>"
    "<path fill='#fff' opacity='.9' d='M6.2 8.5l2.5-.8.9 2.6-2.3 1.8-1.7-1.3zM17.8 8.5l-2.5-.8-.9 2.6 2.3 1.8 1.7-1.3zM9.1 15.6h5.8l.8 2.6-3.7 1.9-3.7-1.9z'/></svg>"
)


def _logo_propio_cl() -> bool:
    """¿Se usa el logo dibujado de CanchaLibre? Sí si la marca es CanchaLibre y
    el operador NO subió un logo propio en la torre (ese siempre manda)."""
    import marca_logo
    return MARCA.replace(" ", "").lower() == "canchalibre" and not marca_logo.personalizado()


def wordmark(tam: int = 22, href: str = "/", color: str = "blanco") -> str:
    """Logo de la marca. Con CanchaLibre: isotipo + wordmark del diseñador
    (`static/brand/cl_icono_<color>.png` + `cl_wordmark_<color>.png`; `color`
    = "blanco" sobre las franjas azules, "azul" sobre fondo claro). Con otra
    marca o con un logo subido en la torre: ese logo (`/marca/logo.png`) + el
    nombre en texto, como antes."""
    if _logo_propio_cl():
        c = "azul" if color == "azul" else "blanco"
        return (f"<a class='wm wm-cl {c}' href='{href}' style='font-size:{tam}px' aria-label='{MARCA}'>"
                f"<img class='wm-ico' src='/static/brand/cl_icono_{c}.png' alt='' width='34' height='36'>"
                f"<img class='wm-txt' src='/static/brand/cl_wordmark_{c}.png' alt='{MARCA}' width='163' height='16'></a>")
    return (f"<a class='wm {'' if color == 'azul' else 'sobre-azul'}' href='{href}' style='font-size:{tam}px' aria-label='{MARCA}'>"
            f"<img src='{_logo_url()}' alt=''><span>{MARCA}</span></a>")


def logo_apilado(href: str = "/") -> str:
    """Logo de dos líneas del pie ("CANCHA / LIBRE", azul sobre el pie claro
    del rediseño v3); con otra marca, el wordmark normal."""
    if _logo_propio_cl():
        return (f"<a class='wm-apilado' href='{href}' aria-label='{MARCA}'>"
                f"<img src='/static/brand/cl_apilado_azul.png' alt='{MARCA}' width='236' height='101'></a>")
    return wordmark(24, href, color="azul")


def _logo_url() -> str:
    """Logo de la marca configurable en la torre (`marca_logo`), con versión
    para que el navegador lo refresque apenas el operador lo cambie."""
    import marca_logo
    return marca_logo.url_publica()


def tarjeta_comision(linea: str, simbolo: str = "S/", iso: str = "PEN") -> str:
    """Tarjeta para el ANFITRIÓN (Ingresos, Mi academia): qué incluye la
    comisión de Pichangol, con los textos configurables de la torre
    (`cargo_servicio.textos()["comision"]`). Es informativa: no cambia
    montos. Ligada al cargo por servicio del cliente solo en el texto."""
    from pagos import cargo_servicio as _cs
    import config as _cfg
    comps = (_cs.textos().get("comision") or {}).get(linea) or []
    if not comps:
        return ""
    if linea == "academias":
        try:
            from pagos.router import _comision_matricula_pct, _pais_de_moneda
            pct = _comision_matricula_pct(_pais_de_moneda(iso))
        except Exception:  # noqa: BLE001
            pct = _cfg.COMISION_PORC
        regla = f"{pct:g} % de cada matrícula pagada en línea"
    else:
        regla = f"{_cfg.COMISION_PORC:g} % de cada reserva pagada en línea, mínimo {simbolo} {_cfg.comision_min(iso):.2f}"
    from pagos import modelo_negocio as _mn
    if linea == "reservas" and _mn.es_modelo_2():
        # Modelo 2 (torre → Modelo de negocio): el costo del pago en línea se
        # comparte con el jugador y la comisión es la que puso el operador.
        p = _mn.params(iso)
        pas = (p["banco_pct"] + p["pasarela_pct"]) * (1 + p["igv_pct"] / 100.0) * (100 - p["reparto_cliente_pct"]) / 100.0
        regla = (f"En cada reserva pagada en línea se descuenta tu parte del costo del pago en línea (≈ {pas:.2f} % "
                 f"del precio; el jugador paga la otra parte)"
                 + (f" y {p['dueno_pct']:g} % de comisión {MARCA}" if p["dueno_pct"] > 0 else
                    (f" y una comisión {MARCA} de {p['simbolo']} {p['dueno_min']:.2f}" if p.get("dueno_min", 0) > 0
                     else f", sin comisión {MARCA}"))
                 + (f" (mínimo {p['simbolo']} {p['dueno_min']:.2f})" if p["dueno_pct"] > 0 and p.get("dueno_min", 0) > 0 else "")
                 + (f". En efectivo se cobra la misma comisión {MARCA}" if p["dueno_pct"] > 0 or p.get("dueno_min", 0) > 0
                    else ". En efectivo no se cobra comisión"))
    filas = "".join(
        f"<div class='com-fila'><b>{e(c.get('nombre'))}</b><span>{e(c.get('detalle'))}</span></div>" for c in comps)
    return (f"<div class='panel com-card' style='margin-top:18px'><h3 style='margin:0 0 4px'>Tu comisión {MARCA} incluye</h3>"
            f"<div class='sub' style='font-size:13px'>{e(regla)}. El jugador o alumno paga aparte el cargo por servicio de la "
            f"plataforma; a ti te llega el precio completo menos esta comisión.</div>"
            f"<div class='com-lista'>{filas}</div></div>"
            "<style>.com-lista{display:grid;gap:10px;margin-top:12px}.com-fila{display:grid;gap:2px;padding:10px 12px;border:1px solid var(--trazo);border-radius:12px}"
            ".com-fila span{color:var(--tenue);font-size:13px}@media(min-width:760px){.com-lista{grid-template-columns:repeat(3,minmax(0,1fr))}}</style>")


def desglose_cargo_html(desglose: list, simbolo: str, regla: str = "") -> str:
    """Detalle del cargo por servicio (comprobantes y ⓘ): una fila por
    componente con su parte del monto."""
    filas = "".join(
        f"<div class='cg-fila'><div><b>{e(x.get('nombre'))}</b><div class='sub' style='font-size:12.5px'>{e(x.get('detalle'))}</div></div>"
        f"<span>{e(simbolo)} {int(x.get('monto_centimos') or 0) / 100.0:.2f}</span></div>" for x in (desglose or []) if isinstance(x, dict))
    if not filas:
        return ""
    return (f"<div class='cg-desglose'>{filas}"
            + (f"<div class='sub' style='font-size:12px;margin-top:6px'>Regla: {e(regla)}.</div>" if regla else "") + "</div>"
            "<style>.cg-desglose{display:grid;gap:8px;text-align:left}.cg-fila{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid var(--trazo)}"
            ".cg-fila>span{white-space:nowrap;font-weight:700}</style>")


def marcas_pago() -> str:
    return ("<div class='marcas'><span class='yape'>Yape</span><span class='visa'>VISA</span>"
            "<span class='mc'><i></i><i></i></span>"
            "<span class='candado'>Pago seguro · Culqi</span></div>")


def selector_medio_pago(pasarela: str = "culqi", nombre: str = "", etiqueta: str = "") -> str:
    """Selector del MEDIO DE PAGO antes de abrir el Checkout de Culqi (pedido
    del director, 27-sep-2026: "que Yape salga como pantalla principal y no la
    de pagar con tarjeta"). El Checkout v4 abre SIEMPRE en Tarjeta aunque
    `paymentMethods` liste Yape primero (probado en QAS), así que el medio se
    elige AQUÍ — Yape preseleccionado, como en el APK — y el checkout se abre
    SOLO con ese método (así Yape ES la pantalla principal). `pcgMedioPago()`
    (JS_NAV) devuelve 'yape' | 'tarjeta'; `medio_pago_mini()` es el atajo de
    la barra fija en móvil, sincronizado con este selector.

    COBRO EN USD / BOB (oct-2026, `web/pago_hospedado.py`): con otra
    [pasarela] (la de Ecuador según `pagos.pasarela_ec`, 'libelula' o la
    simulada 'sim' de QAS) hay UN solo medio —la página hospedada de esa
    pasarela— y `pcgMedioPago()` devuelve su clave."""
    if pasarela and pasarela != "culqi":
        if pasarela == "sim":
            chip = "🧪 Pago de prueba · QAS"
            pie = "🧪 Pasarela SIMULADA de pruebas: no se cobra dinero real."
            corto = "🧪 Prueba"
            nom = "el pago de prueba"
        elif pasarela == "libelula":
            chip = f"📱 {e(etiqueta or 'Libélula · QR o tarjeta')}"
            pie = f"Pago seguro · {e(nombre or 'Libélula')} (QR interoperable, tarjeta o Tigo Money)"
            corto = "📱 " + e(nombre or "Libélula")
            nom = nombre or "Libélula"
        else:
            chip = f"💳 {e(etiqueta or nombre or pasarela)}"
            pie = f"Pago seguro · {e(nombre or pasarela)} (tarjeta Visa, Mastercard o Diners)"
            corto = "💳 " + e(nombre or pasarela)
            nom = nombre or pasarela
        return (f"<div class='medio-pago' id='medioPago'><div class='mp-t'>¿Cómo quieres pagar?</div><div class='chips'>"
                f"<button type='button' class='chip sel' data-medio='{e(pasarela)}' data-nombre='{e(nom)}' data-corto='{corto}'>{chip}</button>"
                f"</div><div class='sub' style='font-size:12px;margin-top:8px'>{pie}</div></div>")
    return ("<div class='medio-pago' id='medioPago'><div class='mp-t'>¿Cómo quieres pagar?</div><div class='chips'>"
            "<button type='button' class='chip sel' data-medio='yape'><span class='yape'>Yape</span> Yape <small>Recomendado</small></button>"
            "<button type='button' class='chip' data-medio='tarjeta'><span class='visa'>VISA</span><span class='mc'><i></i><i></i></span> Tarjeta</button>"
            "</div><div class='sub' style='font-size:12px;margin-top:8px'>Pago seguro · Culqi</div></div>")


def medio_pago_mini(pasarela: str = "culqi") -> str:
    """Chip chico para la barra fija de móvil: muestra el medio elegido (Yape
    por defecto) y al tocarlo alterna Yape ↔ tarjeta (sincronizado con
    `selector_medio_pago`). Con una pasarela hospedada solo la muestra."""
    m = "yape" if not pasarela or pasarela == "culqi" else pasarela
    return f"<button type='button' class='mp-mini' id='medioPagoMini' data-medio='{e(m)}' aria-label='Medio de pago'></button>"


_PLUS_CODE = re.compile(r"^\s*[23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,3}\b[,\s]*", re.I)


def codigo_corto(ref: str) -> str:
    """Código legible y estable de una reserva ("CL-7K2P9Q", siglas de la marca) para el
    comprobante, en vez del id interno (`web_1787…_0`, `grp_…`). El id real
    sigue en la URL y en el title, para soporte."""
    import zlib
    n = zlib.crc32(str(ref or "").encode()) or 1
    alfabeto = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"   # sin 0/O ni 1/I
    out = ""
    while n and len(out) < 6:
        n, r = divmod(n, len(alfabeto))
        out += alfabeto[r]
    pref = "".join(ch for ch in MARCA if ch.isupper())[:3] or "R"   # CanchaLibre → "CL"
    return f"{pref}-" + out.ljust(6, "2")


def monto(v: float, sim: str = "S/", dec: int = 2) -> str:
    """"S/ 56 070.00": separador de miles con espacio (igual en toda la web)."""
    return f"{sim} {float(v or 0):,.{dec}f}".replace(",", " ")


def unir_lugar(*partes: str, sep: str = ", ") -> str:
    """Une partes de una ubicación sin repetir: si una ya está contenida en lo
    anterior (sin tildes ni mayúsculas) se omite. "Calle Los Laureles 365, San
    Isidro" + "San Isidro" → sin el segundo "San Isidro"."""
    import unicodedata

    def norm(t: str) -> str:
        return "".join(ch for ch in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(ch) != "Mn")
    out: list[str] = []
    for p in partes:
        p = str(p or "").strip()
        if p and norm(p) not in norm(sep.join(out)):
            out.append(p)
    return sep.join(out)


def direccion_legible(texto: str) -> str:
    """Dirección para personas: Google a veces la da como Plus Code
    ("373R+J63, Lurigancho-Chosica 15468, …"), que nadie entiende; se quita."""
    t = _PLUS_CODE.sub("", str(texto or "")).strip(" ,")
    return t or str(texto or "").strip()


def js_seguro(texto: str) -> str:
    """Texto JSON listo para ir DENTRO de un <script>: `</script>` (o `<!--`)
    en un dato de usuario —nombre de club, de jugador, nota de un medio de
    pago— no puede cerrar el script e inyectar HTML (XSS persistente)."""
    return (str(texto).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def json_js(obj, **kw) -> str:
    """`json.dumps` seguro para incrustar en HTML/JS (ver `js_seguro`)."""
    import json as _json
    return js_seguro(_json.dumps(obj, **kw))


def selector_medio_directo(directo: dict) -> str:
    """Selector del checkout cuando el club cobra DIRECTO (el dinero va a su
    cuenta): Yape / Tarjeta con el Culqi DEL CLUB si lo conectó y, si publicó
    medios manuales, "Pagar con comprobante" (Yape, Plin, transferencia… y se
    sube el voucher). `pcgMedioPago()` devuelve 'yape' | 'tarjeta' | 'voucher'."""
    culqi = bool(directo.get("culqi_public_key"))
    medios = directo.get("medios") or []
    nombres = " · ".join(dict.fromkeys(e(m.get("etiqueta") or m.get("tipo") or "") for m in medios if m))
    chips = ""
    if culqi:
        chips += ("<button type='button' class='chip sel' data-medio='yape'><span class='yape'>Yape</span> Yape <small>Recomendado</small></button>"
                  "<button type='button' class='chip' data-medio='tarjeta'><span class='visa'>VISA</span><span class='mc'><i></i><i></i></span> Tarjeta</button>")
    if medios:
        from web import iconos as _ic
        recibo = _ic.svg("recibo", 16)
        chips += (f"<button type='button' class='chip{'' if culqi else ' sel'}' data-medio='voucher' data-nombre='comprobante' "
                  f"data-corto='{e(recibo)} Comprobante'>{recibo} Pagar con comprobante</button>")
    pie = ("Pagas directo al club" + (" · Culqi" if culqi else "")
           + (f". Con comprobante: {nombres}; el club lo confirma." if medios else "."))
    return ("<div class='medio-pago' id='medioPago'><div class='mp-t'>¿Cómo quieres pagar?</div>"
            f"<div class='chips'>{chips}</div><div class='sub' style='font-size:12px;margin-top:8px'>{pie}</div></div>")


_FLAGS = {
    "PE": "<svg class='flag' viewBox='0 0 3 2'><rect width='3' height='2' fill='#D91023'/><rect x='1' width='1' height='2' fill='#fff'/></svg>",
    "EC": "<svg class='flag' viewBox='0 0 4 2'><rect width='4' height='2' fill='#FFD100'/><rect y='1' width='4' height='.5' fill='#0057B8'/><rect y='1.5' width='4' height='.5' fill='#D91023'/></svg>",
    "BO": "<svg class='flag' viewBox='0 0 3 2'><rect width='3' height='2' fill='#007934'/><rect width='3' height='1.34' fill='#F4E400'/><rect width='3' height='.67' fill='#D52B1E'/></svg>",
}


def bandera(iso: str) -> str:
    """Bandera como SVG inline (los emoji 🇵🇪 no se renderizan en Windows)."""
    return _FLAGS.get((iso or "").upper(), "")


def sello_verificada() -> str:
    return "<span class='pill sello-ok'>✓ Verificada</span>"


def check_svg() -> str:
    return ("<div class='check'><svg viewBox='0 0 24 24'><path fill='none' stroke='#3056ED' stroke-width='3' "
            "stroke-linecap='round' stroke-linejoin='round' d='M5 12.5l4.5 4.5L19 7'/></svg></div>")


# Logos de redes sociales (inline, sin dependencias). Los usan las tarjetas y
# fichas de academia (`web/router.py`, `web/academia.py`) y el pie (redes
# OFICIALES de Pichangol configuradas en la torre → `empresa.redes()`).
RED_SVG = {
    "instagram": "<svg viewBox='0 0 24 24' width='15' height='15' fill='none' stroke='currentColor' stroke-width='2'><rect x='3' y='3' width='18' height='18' rx='5'/><circle cx='12' cy='12' r='4'/><circle cx='17.5' cy='6.5' r='1' fill='currentColor'/></svg>",
    "facebook": "<svg viewBox='0 0 24 24' width='15' height='15' fill='currentColor'><path d='M13.5 22v-8h2.7l.4-3.2h-3.1V8.8c0-.9.3-1.6 1.6-1.6h1.7V4.4c-.3 0-1.3-.1-2.5-.1-2.5 0-4.1 1.5-4.1 4.2v2.3H7.4V14h2.8v8h3.3z'/></svg>",
    "tiktok": "<svg viewBox='0 0 24 24' width='15' height='15' fill='currentColor'><path d='M16.5 2h-3v13.2a2.8 2.8 0 1 1-2.8-2.8c.3 0 .6 0 .8.1V9.4a5.9 5.9 0 1 0 5 5.8V8.6a7 7 0 0 0 4 1.3V6.8a4 4 0 0 1-4-4.8z'/></svg>",
    "youtube": "<svg viewBox='0 0 24 24' width='15' height='15' fill='currentColor'><path d='M22.5 7.2a2.8 2.8 0 0 0-2-2C18.8 4.8 12 4.8 12 4.8s-6.8 0-8.5.4a2.8 2.8 0 0 0-2 2C1 8.9 1 12 1 12s0 3.1.5 4.8a2.8 2.8 0 0 0 2 2c1.7.4 8.5.4 8.5.4s6.8 0 8.5-.4a2.8 2.8 0 0 0 2-2c.5-1.7.5-4.8.5-4.8s0-3.1-.5-4.8zM9.8 15.1V8.9l5.7 3.1-5.7 3.1z'/></svg>",
    "web": "<svg viewBox='0 0 24 24' width='15' height='15' fill='none' stroke='currentColor' stroke-width='2'><circle cx='12' cy='12' r='9'/><path d='M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18'/></svg>",
}

# Distintivo "Libro de Reclamaciones" (libro rojo, como el que INDECOPI pide
# exhibir de forma visible): enlaza a la hoja de reclamación en página propia.
# Ícono "local / tienda" del app (Icons.storefront) para la tarjeta de local de Mis canchas.
LOCAL_SVG = ("<svg viewBox='0 0 24 24' width='20' height='20' fill='currentColor' aria-hidden='true'>"
             "<path d='M20 4H4v2h16V4zm1 10v-2l-1-5H4l-1 5v2h1v6h10v-6h4v6h2v-6h1zm-9 4H6v-4h6v4z'/></svg>")

LIBRO_SVG = ("<svg viewBox='0 0 24 24' width='22' height='22' aria-hidden='true'><path fill='#C8102E' d='M4 3h13a2 2 0 0 1 2 2v14.5a1.5 1.5 0 0 1-1.5 1.5H6a2 2 0 0 1-2-2V3z'/>"
             "<path fill='#fff' d='M6 5h11v12H6z' opacity='.15'/><path fill='#fff' d='M8 7h7v1.4H8zM8 10h7v1.4H8zM8 13h5v1.4H8z'/></svg>")


def redes_pie(em: dict) -> str:
    """Íconos de las redes OFICIALES (solo las configuradas en la torre)."""
    rs = em.get("redes") or []
    if not rs:
        return ""
    return ("<div class='pie-redes'><span>Síguenos</span>"
            + "".join(f"<a class='red-{r['red']}' href='{r['url']}' target='_blank' rel='noopener' aria-label='{r['nombre']} de {MARCA}' title='{r['nombre']}'>{RED_SVG[r['red']]}</a>"
                      for r in rs) + "</div>")


def _titulo_raquetas() -> str:
    from web import catalogos
    return catalogos.titulo_raquetas()


def footer() -> str:
    """Pie de página con columnas (estilo Airbnb) + datos del comercio que
    exigen Culqi/INDECOPI (razón social, RUC, contacto, Libro de Reclamaciones,
    políticas de devolución y términos, redes oficiales) en TODAS las páginas."""
    import empresa
    from web import catalogos
    from web import iconos as _iconos
    em = empresa.datos()
    activos = catalogos.deportes_activos()
    deps_pie = " · ".join(catalogos.NOMBRE_DEPORTE.get(d, d).capitalize() for d in activos)
    return (
        "<footer class='pie'><div class='wrap-xl'><div class='pie-cols'>"
        f"<div>{logo_apilado()}<div class='pie-lema'>Reserva, juega, repite.</div>"
        f"<div class='pie-deps'>{e(deps_pie)}<br>Perú · Ecuador · Bolivia</div>"
        f"{redes_pie(em)}</div>"
        "<div><h4>Reservar</h4><a href=\"/canchas\">Todas las canchas</a>"
        + "".join(f"<a href='/canchas?deporte={d}'>Canchas de {catalogos.NOMBRE_DEPORTE.get(d, d)}</a>" for d in activos[:3])
        + f"<a href='/tenis'>{e(catalogos.titulo_raquetas())}: torneos y partner</a>"
        "<a href='/canchas?deporte=academias'>Academias</a><a href='/#servicios'>Servicios y precios</a></div>"
        "<div><h4>Soporte</h4><a href='/ayuda'>Centro de ayuda</a><a href='/#contacto'>Contacto</a><a href='/#como'>Cómo funciona</a>"
        "<a href='/#pagos'>Pagos y seguridad</a><a href='/legal/devoluciones'>Cambios, cancelaciones y devoluciones</a>"
        f"<a class='libro' href='/libro-de-reclamaciones'>{_iconos.svg('libro', 16)}<span>Libro de Reclamaciones</span></a></div>"
        f"<div><h4>{MARCA}</h4><a href='https://play.google.com/store/apps/details?id=pe.ebim.pichangol' rel='noopener'>Descarga la app</a>"
        f"<a href='/anfitrion/nueva'>Pon tu cancha en {MARCA}</a>"
        "<a href=\"/legal/terminos\">Términos y condiciones</a><a href=\"/legal/privacidad\">Política de privacidad</a>"
        "<a href=\"/legal/eliminar-cuenta\">Eliminar mi cuenta</a></div>"
        f"</div><div class='pie-bajo'><div>© {em['anio']} {MARCA} · {em['razon_social']} · {em['doc_etiqueta']} {em['ruc']} · {em['ciudad']} · "
        f"<a href='mailto:{em['correo']}'>{em['correo']}</a></div>"
        "<div><a href='/legal/terminos'>Términos</a><a href='/legal/privacidad'>Privacidad</a><a href='/legal/devoluciones'>Devoluciones</a>"
        f"<a class='libro-b' href='/libro-de-reclamaciones'>{_iconos.svg('libro', 15)}Libro de Reclamaciones</a></div>"
        "</div></div></footer>")


LUPA_SVG = ("<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='3' stroke-linecap='round'>"
            "<circle cx='11' cy='11' r='7'/><path d='M20 20l-3.5-3.5'/></svg>")
_HAMB_SVG = ("<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2.4' stroke-linecap='round'>"
             "<path d='M4 7h16M4 12h16M4 17h16'/></svg>")
_USER_SVG = ("<svg viewBox='0 0 24 24' fill='currentColor' style='width:22px;height:22px'>"
             "<path d='M12 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10zm0 2c-4.4 0-8 2.2-8 5v1h16v-1c0-2.8-3.6-5-8-5z'/></svg>")


def inicial(ses: dict | None) -> str:
    return ((ses or {}).get("nombre") or (ses or {}).get("email") or "?")[:1].upper()


def _avatar(ses: dict | None, clase: str = "") -> str:
    """Foto de Google (sin referer: `lh3.googleusercontent.com` responde 403 a
    algunos orígenes) o la inicial. `data-ini` = con qué la cambia `fotoRota()`
    de JS_NAV si la foto no carga. En JS: `pcgAvatar(u)`."""
    if ses and ses.get("foto"):
        cls = f" class='{clase}'" if clase else ""
        return f"<img{cls} src='{e(ses.get('foto'))}' alt='' referrerpolicy='no-referrer' data-ini='{e(inicial(ses))}'>"
    if ses:
        return f"<span class='{(clase + ' ini').strip()}'>{e(inicial(ses))}</span>"
    return _USER_SVG


def chip_sesion(ses: dict | None, volver: str = "/") -> str:
    """Avatar + nombre si hay sesión de Google; si no, "Iniciar sesión" (solo
    cuando el login web está configurado). Se usa en las páginas que no
    llevan la cabecera Airbnb (p. ej. /entrar)."""
    from web import sesion as _s
    if ses:
        return (f"<a class='yo' href='/perfil' title='{e(ses.get('email'))}'>{_avatar(ses, 'avatar')}"
                f"<span class='nom'>{e((ses.get('nombre') or ses.get('email') or '').split(' ')[0])}</span></a>")
    if not _s.activo():
        return ""
    from urllib.parse import quote as _q
    return f"<a class='entrar' href='/entrar?volver={_q(volver, safe='')}'>Iniciar sesión</a>"


PLAY_URL = "https://play.google.com/store/apps/details?id=pe.ebim.pichangol"


def _mi(nombre: str) -> str:
    """Ícono de línea de un ítem del menú ☰ (rediseño v3: sin emoji)."""
    from web import iconos
    return iconos.svg(nombre, 18)


def menu_cuenta(ses: dict | None, volver: str = "/", modo: str = "") -> str:
    """Lado derecho de la cabecera (rediseño v3): pastilla suave "Modo
    anfitrión" · mensajes y avisos con contador (con sesión) o "Iniciar sesión"
    (sin ella) · pastilla [☰ + avatar] que abre el menú desplegable."""
    from web import sesion as _s
    from urllib.parse import quote as _q
    entrar = f"/entrar?volver={_q(volver, safe='')}"
    if ses:
        nombre = ses.get("nombre") or ses.get("email") or ""
        cuenta = (f"<div class='yo'>{_avatar(ses)}<div><b>{e(nombre)}</b><small>{e(ses.get('email'))}</small></div></div>"
                  f"<hr><a class='b' href='/perfil'>{_mi('v3_usuario')}Perfil</a>"
                  f"<a class='b' href='/mensajes'>{_mi('chat')}Mensajes <span class='bdg' data-badge-mensajes hidden></span></a>"
                  f"<a class='b' href='/mis-reservas'>{_mi('calendario')}Mis reservas</a>"
                  f"<a class='b' href='/mis-favoritos'>{_mi('v3_corazon')}Mis favoritos</a>"
                  f"<a class='b' href='/notificaciones'>{_mi('campana')}Notificaciones <span class='bdg' data-badge-avisos hidden></span></a>"
                  f"<a href='/buscar'>{_mi('lupa')}Busca tu cancha</a><a href='/partidos'>{_mi('futbol')}Juega ya</a>"
                  f"<a href='/novedades'>{_mi('v3_noticias')}Novedades</a><a href='/canales'>{_mi('v3_megafono')}Canales</a>"
                  f"<button type='button' onclick='window.pcgSalir&&pcgSalir()'>{_mi('v3_salir')}Cerrar sesión</button>")
        medio = (f"<a class='cab-ic' href='/mensajes' aria-label='Mensajes' title='Mensajes'>{_mi('chat')}"
                 "<span class='pt' data-badge-mensajes hidden></span></a>"
                 f"<a class='cab-ic' href='/notificaciones' aria-label='Notificaciones' title='Notificaciones'>{_mi('campana')}"
                 "<span class='pt' data-badge-avisos hidden></span></a>")
    else:
        if _s.activo():
            cuenta = f"<a class='b' href='{entrar}'>Iniciar sesión o registrarse</a>"
        else:
            cuenta = f"<a class='b' href='{PLAY_URL}' rel='noopener'>Iniciar sesión en la app</a>"
        # Sin sesión: botón azul "Iniciar sesión" (en el celular, "Entrar").
        medio = (f"<a class='entrar-pill' href='{entrar if _s.activo() else PLAY_URL}'>"
                 "<span class='l'>Iniciar sesión</span><span class='c'>Entrar</span></a>")
    # "Modo anfitrión" abre el panel del dueño EN LA WEB; dentro del panel el
    # enlace se vuelve "Cambiar a modo jugador".
    host = ("<a class='host' href='/'>Cambiar a modo jugador</a>" if modo == "anfitrion"
            else f"<a class='host' href='{'/anfitrion' if (ses or _s.activo()) else PLAY_URL}'>Modo anfitrión</a>")
    import academia_plan as _ap
    return (
        "<div class='cab-der'>"
        f"{host}"
        f"{medio}"
        "<div class='menu'><button type='button' class='usr-pill' id='btnMenu' aria-label='Menú de la cuenta' aria-expanded='false'>"
        f"{_HAMB_SVG}<span class='av'>{_avatar(ses)}</span></button>"
        f"<div class='menu-panel' id='menuPanel' role='menu'>{cuenta}<hr>"
        f"<a href='/canchas'>{_mi('cancha')}Canchas</a>"
        + (f"<a href='/canchas?deporte=academias'>{_mi('academias')}Academias</a>" if _ap.paises_habilitados() else "")
        + f"<a href='/tenis'>{_mi('tenis')}{e(_titulo_raquetas())}</a><a href='/marketplace'>{_mi('tienda')}Tienda</a>"
        "<a href='/#como'>Cómo funciona</a><a href='/ayuda'>Centro de ayuda</a><hr>"
        + ("<a class='b' href='/'>Cambiar a modo jugador</a>" if modo == "anfitrion" else "<a class='b' href='/anfitrion'>Modo anfitrión</a>")
        + f"<a href='/anfitrion/nueva'>Pon tu cancha en {MARCA}</a>"
        f"<a href='{PLAY_URL}' rel='noopener'>Descarga la app</a><hr>"
        "<a href='/legal/terminos'>Términos y condiciones</a><a href='/legal/devoluciones'>Cambios y devoluciones</a>"
        f"<a href='/libro-de-reclamaciones'>{_mi('libro')}Libro de Reclamaciones</a>"
        "</div></div></div>")


def busq_mini(href: str = "/canchas", id_: str = "") -> str:
    """Pastilla compacta de las páginas interiores (Airbnb al hacer scroll)."""
    # En móvil (≤900 px) se muestra como la de airbnb.com en el celular: lupa a
    # la izquierda + dos líneas ("¿Dónde juegas?" / "Cualquier zona · …").
    from web import iconos
    return (f"<a class='busq-mini' href='{href}'{(' id=' + chr(39) + id_ + chr(39)) if id_ else ''}><i class='lupa-mov'>{LUPA_SVG}</i>"
            "<div class='mov'><b>¿Dónde juegas hoy?</b><small>Cualquier zona · Cualquier deporte · Cuándo quieras</small></div>"
            f"<span>{iconos.svg('pin', 18)}Dónde</span><span>{iconos.svg('calendario', 18)}Cuándo</span>"
            f"<span>{iconos.svg('reloj', 18)}Hora</span><i>{LUPA_SVG}<b>Buscar</b></i></a>")


def _cab_links(seccion: str = "") -> str:
    """Enlaces del centro de la barra (portada y explorador): las secciones del
    sitio. `seccion` marca la activa ("canchas" | "academias" | "raquetas" |
    "liga" | "tienda")."""
    import academia_plan as _ap
    items = [("canchas", "/canchas", "Canchas")]
    if _ap.paises_habilitados():
        items.append(("academias", "/canchas?deporte=academias", "Academias"))
    items += [("raquetas", "/tenis", _titulo_raquetas()), ("liga", "/liga", "Liga y retos"), ("tienda", "/marketplace", "Tienda")]
    return ("<nav class='cab-links' aria-label='Secciones'>"
            + "".join(f"<a href='{h}'{' class=' + chr(39) + 'sel' + chr(39) + ' aria-current=' + chr(39) + 'page' + chr(39) if k == seccion else ''}>{e(t)}</a>"
                      for k, h, t in items) + "</nav>")


def cabecera(*, tabs: str = "", busq: str = "", ses: dict | None = None, volver: str = "/", modo: str = "",
             extra_banda: str = "", hero: str = "", seccion: str = "") -> str:
    """Cabecera pública del rediseño v3 (dic-2026): BLANCA y fija, con una
    línea de acento azul arriba.
    1. barra: logo azul · secciones del sitio (portada / explorador) o la
       pastilla chica del buscador (páginas interiores) · "Modo anfitrión" +
       mensajes / avisos (o "Iniciar sesión") + pastilla [☰ + avatar];
    2. franja blanca con el buscador flotante (`busq`, solo explorador);
    3. fila de categorías por deporte (`tabs`) con "Filtros" a la derecha
       (`extra_banda`).
    Ya no hay banner oscuro: el catálogo entra en el primer pantallazo (`hero`
    se conserva en la firma por compatibilidad y no se pinta). En modo
    anfitrión delega en `nav_anfitrion.barra`. Al hacer scroll en el
    explorador la barra se compacta (`.cab.chica` + `header.compacta`)."""
    if modo == "anfitrion":
        from web import nav_anfitrion
        return nav_anfitrion.barra(ses, tabs, volver)
    clase = "" if busq else " simple"
    barra = (f"<div class='cl-barra'><div class='wrap-xl cab{clase}'>"
             f"<div class='cab-logo'>{wordmark(24, '/', color='azul')}</div>"
             + (_cab_links(seccion or "canchas") if busq else "")
             + f"<div class='cab-mini'>{busq_mini('#', 'busqMini') if busq else busq_mini('/canchas')}</div>"
             + f"{menu_cuenta(ses, volver, modo)}</div></div>")
    banda = (f"<div class='cl-banda grande'><div class='wrap-xl cl-banda-in'><div class='cab-busq'>{busq}</div></div></div>"
             if busq else "")
    fila_tabs = (f"<div class='cl-fila-tabs'><div class='wrap-xl cl-fila-in'><nav class='cab-tabs cl-cats' aria-label='Deportes'>{tabs}</nav>"
                 f"{extra_banda}</div></div>" if tabs else "")
    return (f"<header class='nav abnb cl'>{barra}{banda}{fila_tabs}"
            f"</header><script src='{_seg().url_nav()}'></script>")


def barra_movil(ses: dict | None = None) -> str:
    """Barra inferior fija del celular (≤900 px): Explorar · Favoritos ·
    Reservas · Anfitrión · Perfil. La pone `shell()` en las páginas públicas y
    de la cuenta; no va en el chat a pantalla completa, en el modo anfitrión ni
    donde hay barra fija de reserva (`con_barra`)."""
    from web import iconos
    ruta = RUTA_REQUEST.get() or "/"
    items = (("/", "Explorar", "lupa", ruta in ("/", "/canchas") or ruta.startswith("/canchas/") or ruta.startswith("/reservar")),
             ("/mis-favoritos", "Favoritos", "v3_corazon", ruta.startswith("/mis-favoritos")),
             ("/mis-reservas", "Reservas", "calendario", ruta.startswith("/mis-reservas") or ruta.startswith("/reserva/")),
             ("/anfitrion", "Anfitrión", "v3_casa", False),
             ("/perfil", "Perfil", "v3_usuario", ruta.startswith("/perfil") or ruta.startswith("/cuenta")))
    return ("<nav class='tabbar' aria-label='Navegación principal'>"
            + "".join(f"<a href='{h}'{' class=' + chr(39) + 'sel' + chr(39) + ' aria-current=' + chr(39) + 'page' + chr(39) if on else ''}>"
                      f"{iconos.svg(ic, 22)}<span>{t}</span></a>" for h, t, ic, on in items)
            + "</nav>")


# JS de la cabecera: menú ☰ (abre/cierra, se cierra al hacer clic fuera o con
# Esc), desplegable del buscador y cerrar sesión.
# Emoji que aún mandan los diálogos (`pcgConfirmar({icono: '…'})`) → ícono de línea de web/iconos.py.
_ICONO_DE_EMOJI = {
    "⚠": "alerta",
    "✅": "check",
    "👛": "billetera",
    "🏆": "trofeo",
    "🔔": "campana",
    "📍": "pin",
    "✍": "escribir",
    "⚔": "reto",
    "🧾": "recibo",
    "📷": "camara",
    "💳": "tarjeta",
    "🔁": "intercambio",
    "🛡": "escudo",
    "🚪": "salir",
    "📶": "senal",
    "📣": "megafono",
    "💜": "corazon",
    "👥": "usuarios",
    "👑": "corona",
    "⏳": "espera",
    "🚫": "alerta",
    "🔒": "candado",
    "📋": "portapapeles",
    "💬": "chat",
    "🔎": "lupa",
    "🎾": "tenis",
    "🎟": "bono",
    "🎁": "regalo",
    "🌎": "globo",
    "⭐": "estrella",
    "☝": "mano",
    "⏱": "reloj",
    "ℹ": "info",
    "🪪": "identidad",
    "🧹": "basura",
    "🗄": "archivo",
    "🔐": "candado",
    "🔌": "interruptor",
    "📝": "lapiz",
    "📆": "calendario",
    "📅": "calendario",
    "📄": "documento",
    "💰": "billete",
    "👤": "usuario",
    "🏷": "etiqueta",
    "🏃": "racha",
    "✉": "chat",
    "☀": "luces",
    "↩": "deshacer",
    "🚩": "bandera",
    "🙈": "ojo",
    "🙂": "saludo",
    "🗑": "basura",
    "🔢": "lista",
    "🔄": "intercambio",
    "📲": "movil",
    "📨": "chat",
    "❓": "info",
    "📦": "paquete",
    "💸": "billete",
    "💵": "billete",
    "🏟": "cancha",
    "📊": "barras",
    "🎓": "academias",
    "🔗": "enlace",
    "⚙": "ajustes",
    "🎉": "chispa",
    "📱": "movil",
    "🖨": "imprimir",
    "🛒": "carrito",
    "👋": "saludo",
    "🕒": "reloj",
    "📞": "telefono",
}


def _iconos_js() -> str:
    import json
    from web import iconos as _ic
    return json.dumps(_ic._I, ensure_ascii=True, separators=(",", ":"))


def _cajas_js() -> str:
    import json
    from paises import _CAJAS
    return json.dumps(_CAJAS, separators=(",", ":"))


def _emoji_js() -> str:
    import json
    return json.dumps(_ICONO_DE_EMOJI, ensure_ascii=True, separators=(",", ":"))


JS_NAV = (r"""
// Íconos de línea para el JavaScript (los mismos trazos de web/iconos.py): pcgIcono('regalo', 18) → <svg>.
// `pcgIconoDe(x)` acepta el nombre del ícono o el emoji que aún mandan los diálogos viejos (`icono: '…'`).
(function(){
  var I = ⟦ICONOS⟧, E = ⟦ICONOS_EMOJI⟧;
  window.pcgIcono = function(n, tam){ var c = I[n]; if(!c) return ''; tam = tam || 18;
    return '<svg class="ic-l pcg-ic" viewBox="0 0 24 24" width="' + tam + '" height="' + tam + '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + c + '</svg>'; };
  // País (PE|BO|EC) de un punto: mismas cajas y misma regla que `paises.pais_de_coordenadas`
  // (dentro de varias cajas gana el centro más cercano: Quito también cae en la caja de Perú).
  var CAJAS = ⟦CAJAS⟧;
  window.pcgPaisDe = function(la, ln){
    var ks = Object.keys(CAJAS), dentro = ks.filter(function(k){ var c = CAJAS[k]; return la >= c[0] && la <= c[1] && ln >= c[2] && ln <= c[3]; }), mejor = 'PE', dm = Infinity;
    (dentro.length ? dentro : ks).forEach(function(k){ var c = CAJAS[k], d = Math.hypot(la - c[4], ln - c[5]); if(d < dm){ dm = d; mejor = k; } });
    return mejor; };
  window.pcgIconoDe = function(em, tam){ var k = String(em || '').replace(/\uFE0F/g, ''); return I[k] ? pcgIcono(k, tam) : pcgIcono(E[k] || 'info', tam); };
})();
(function(){
  // Medio de pago del checkout web (Yape por defecto, pedido del director 27-sep-2026):
  // `pcgMedioPago()` → 'yape' | 'tarjeta'. El selector (#medioPago) y el chip de la barra
  // fija (#medioPagoMini) se sincronizan; Culqi se abre SOLO con el método elegido.
  function mpSet(m){
    document.querySelectorAll('#medioPago [data-medio]').forEach(function(x){ x.classList.toggle('sel', x.dataset.medio === m); });
    var mini = document.getElementById('medioPagoMini');
    if(mini && m !== 'yape' && m !== 'tarjeta'){
      // Pasarela hospedada (USD / BOB): un solo medio; el chip solo lo muestra.
      var ch = document.querySelector('#medioPago [data-medio="' + m + '"]');
      mini.dataset.medio = m; mini.innerHTML = ch ? (ch.dataset.corto || ch.dataset.nombre || '') : ''; mini.title = 'Pagas con ' + (ch ? ch.dataset.nombre : 'la pasarela de tu país');
    } else if(mini){ mini.dataset.medio = m; mini.innerHTML = (m === 'yape' ? "<span class='yape'>Yape</span>" : "<span class='visa'>VISA</span><span class='mc'><i></i><i></i></span>") + ' <b>&#8250;</b>'; mini.title = 'Pagas con ' + (m === 'yape' ? 'Yape' : 'tarjeta') + ' · toca para cambiar'; }
    // Aviso a la página (p. ej. la ficha vuelve a cotizar: en el modelo 2 el total depende del medio).
    try { document.dispatchEvent(new CustomEvent('pcg-medio', {detail: m})); } catch(e){}
  }
  document.addEventListener('click', function(ev){
    var b = ev.target.closest && ev.target.closest('#medioPago [data-medio]'); if(b){ mpSet(b.dataset.medio); return; }
    var mini = ev.target.closest && ev.target.closest('#medioPagoMini'); if(mini && (mini.dataset.medio === 'yape' || mini.dataset.medio === 'tarjeta')){ mpSet(mini.dataset.medio === 'yape' ? 'tarjeta' : 'yape'); }
  });
  // FOTOS QUE NUNCA SE VEN ROTAS (W2.2): una URL de Google caducada (o cualquier imagen que falle)
  // se reemplaza por un fondo neutro con el ícono del deporte, en vez del ícono de imagen rota.
  var FOTO_RESPALDO = "data:image/svg+xml;charset=utf-8," + encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 300'><rect width='400' height='300' fill='#E3E8FF'/><rect x='110' y='85' width='180' height='130' rx='10' fill='none' stroke='#9DB0F5' stroke-width='6'/><line x1='200' y1='85' x2='200' y2='215' stroke='#9DB0F5' stroke-width='6'/><circle cx='200' cy='150' r='26' fill='none' stroke='#9DB0F5' stroke-width='6'/></svg>");
  function fotoRota(img){
    if(!img || img.tagName !== 'IMG' || img.dataset.fallo || img.src.indexOf('data:') === 0) return;
    if(img.closest && img.closest('.vch, .pcg-dlg, #pcgDlg')) return;   // vistas previas propias
    if(img.dataset.ini !== undefined){   // foto de una persona: su inicial, nunca una cancha
      var i = document.createElement('span'); i.className = (img.className + ' ini').trim(); i.textContent = img.dataset.ini || '?';
      img.replaceWith(i); return;
    }
    img.dataset.fallo = '1'; img.removeAttribute('srcset'); img.src = FOTO_RESPALDO; img.classList.add('foto-respaldo');
    if(!img.getAttribute('alt')) img.setAttribute('alt', '');
  }
  // Avatar de la sesión {nombre, email, foto} (espejo de `ui._avatar`).
  window.pcgAvatar = function(u){
    var h = function(s){ return String(s).replace(/[&<>"']/g, function(c){ return '&#' + c.charCodeAt(0) + ';'; }); };
    var ini = h(((u && (u.nombre || u.email)) || '?').charAt(0).toUpperCase());
    return u && u.foto ? '<img src="' + h(u.foto) + '" alt="" referrerpolicy="no-referrer" data-ini="' + ini + '">' : '<span class="ini">' + ini + '</span>';
  };
  document.addEventListener('error', function(ev){ fotoRota(ev.target); }, true);
  document.addEventListener('DOMContentLoaded', function(){
    Array.prototype.forEach.call(document.images, function(i){ if(i.complete && i.naturalWidth === 0 && i.getAttribute('src')) fotoRota(i); });
  });
  // Errores de JavaScript del usuario → logs del servidor ([js]), máx. 5 por página.
  (function(){ var n = 0;
    function enviar(msg, src, linea){ if(n++ >= 5 || !navigator.sendBeacon) return;
      try { navigator.sendBeacon('/web/js-error', JSON.stringify({m: String(msg).slice(0, 300), s: String(src || '').slice(0, 200), l: linea || 0, u: location.pathname, ua: navigator.userAgent.slice(0, 120)})); } catch(e){} }
    window.addEventListener('error', function(ev){ if(ev && ev.message) enviar(ev.message, ev.filename, ev.lineno); });
    window.addEventListener('unhandledrejection', function(ev){ enviar('promesa: ' + ((ev && ev.reason && (ev.reason.message || ev.reason)) || '')); });
  })();
  function bordesTabs(){
    document.querySelectorAll('.cab-tabs,.anf-nav,.bil-nav,.lg-tabs,.lg-fil,.jp-chips,.mk-cats,.doc-nav').forEach(function(t){
      var mas = t.scrollWidth > t.clientWidth + 2;
      t.classList.toggle('mas-izq', mas && t.scrollLeft > 4);
      t.classList.toggle('mas-der', mas && t.scrollLeft + t.clientWidth < t.scrollWidth - 4);
      if(!t.dataset.bordes){ t.dataset.bordes = '1'; t.addEventListener('scroll', bordesTabs, {passive: true});
        var act = t.querySelector('.sel,.on,[aria-current=page]');   // la pestaña activa siempre a la vista (celular)
        if(act && mas && act.offsetLeft - t.offsetLeft + act.offsetWidth > t.clientWidth - 24) t.scrollLeft = act.offsetLeft - t.offsetLeft - (t.clientWidth - act.offsetWidth) / 2; }
    });
  }
  document.addEventListener('DOMContentLoaded', bordesTabs); window.addEventListener('resize', bordesTabs);
  // Tiras desplazables con flechas (.strip-wrap): se muestran solo si hay más hacia ese lado.
  function flechasStrip(){
    document.querySelectorAll('.strip-wrap').forEach(function(w){
      var s = w.querySelector('.strip'), iz = w.querySelector('.strip-fl.izq'), de = w.querySelector('.strip-fl.der');
      if(!s || !iz || !de) return;
      iz.hidden = s.scrollLeft <= 4; de.hidden = s.scrollLeft + s.clientWidth >= s.scrollWidth - 4;
      if(!w.dataset.fl){ w.dataset.fl = '1'; s.addEventListener('scroll', flechasStrip, {passive: true});
        if(window.MutationObserver) new MutationObserver(flechasStrip).observe(s, {childList: true}); }
    });
  }
  document.addEventListener('click', function(ev){ var f = ev.target.closest && ev.target.closest('.strip-fl'); if(!f) return;
    var s = f.parentNode.querySelector('.strip'); if(s) s.scrollBy({left: (f.classList.contains('izq') ? -1 : 1) * s.clientWidth * 0.8, behavior: 'smooth'}); });
  document.addEventListener('DOMContentLoaded', flechasStrip); window.addEventListener('resize', flechasStrip);
  window.pcgMedioPago = function(){ var s = document.querySelector('#medioPago [data-medio].sel'); return s ? s.dataset.medio : 'yape'; };
  document.addEventListener('DOMContentLoaded', function(){ if(document.getElementById('medioPagoMini')) mpSet(window.pcgMedioPago()); });
  // WhatsApp: en móvil se usa el texto con emojis (data-wa-movil); en escritorio queda el href sin emojis (WhatsApp Windows los rompe).
  var esMovil = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent || '');
  if(esMovil){ document.addEventListener('click', function(ev){ var a = ev.target.closest && ev.target.closest('a[data-wa-movil]'); if(a) a.setAttribute('href', a.getAttribute('data-wa-movil')); }, true); }
  var b = document.getElementById('btnMenu'), p = document.getElementById('menuPanel');
  if(b && p){
    b.addEventListener('click', function(ev){ ev.stopPropagation(); var on = !p.classList.contains('open'); p.classList.toggle('open', on); b.setAttribute('aria-expanded', on ? 'true' : 'false'); });
    document.addEventListener('click', function(ev){ if(!p.contains(ev.target)){ p.classList.remove('open'); b.setAttribute('aria-expanded', 'false'); } });
    document.addEventListener('keydown', function(ev){ if(ev.key === 'Escape'){ var abierto = p.classList.contains('open'); p.classList.remove('open'); b.setAttribute('aria-expanded', 'false'); if(abierto) b.focus(); document.querySelectorAll('.sug.open').forEach(function(s){ s.classList.remove('open'); }); } });
  }
  // Al hacer scroll la cabecera se compacta (pastilla chica al centro); al tocarla vuelve el buscador grande.
  var cab = document.querySelector('.cab:not(.simple)'), mini = document.getElementById('busqMini');
  if(cab && mini){
    var hdr = cab.closest('header');
    var compactar = function(){ var on = window.innerWidth > 1060 && window.scrollY > 90; cab.classList.toggle('chica', on); if(hdr) hdr.classList.toggle('compacta', on); };
    window.addEventListener('scroll', compactar, {passive: true}); window.addEventListener('resize', compactar); compactar();
    mini.addEventListener('click', function(ev){ ev.preventDefault(); window.scrollTo({top: 0, behavior: 'smooth'});
      setTimeout(function(){ cab.classList.remove('chica'); if(hdr) hdr.classList.remove('compacta'); var q = document.getElementById('sQ'); if(q) q.focus(); }, 350); });
  }
  window.pcgSalir = function(){ pcgCargando('Cerrando sesión…'); fetch('/web/salir', {method: 'POST'}).then(function(){ location.reload(); }); };
  // ── Diálogos y preloader de TODA la web (regla del director, sep-2026: nada de confirm()/alert() del navegador) ──
  // pcgConfirmar({titulo, mensaje, confirmar, cancelar, destructivo, icono}) → Promise<bool>; pcgAvisar({...}) → Promise; mismo formato que dialogo_pichangol.dart.
  function dlg(){ var d = document.getElementById('pcgDlg'); if(d) return d; d = document.createElement('div'); d.id = 'pcgDlg'; d.className = 'pcg-dlg'; d.setAttribute('role', 'dialog'); d.setAttribute('aria-modal', 'true'); d.setAttribute('aria-labelledby', 'pcgDlgTit'); d.setAttribute('aria-describedby', 'pcgDlgMsg');
    d.innerHTML = "<div class='caja'><div class='ico' id='pcgDlgIco'></div><h3 id='pcgDlgTit'></h3><div class='msg' id='pcgDlgMsg'></div><button type='button' class='btn' id='pcgDlgOk'></button><button type='button' class='txt' id='pcgDlgNo'></button></div>";
    document.body.appendChild(d); return d; }
  function abrirDlg(o, conCancelar){ return new Promise(function(res){ var d = dlg(), ok = d.querySelector('#pcgDlgOk'), no = d.querySelector('#pcgDlgNo'), ico = d.querySelector('#pcgDlgIco');
    d.querySelector('#pcgDlgTit').textContent = o.titulo || (conCancelar ? '¿Seguro?' : 'Aviso'); var msgEl = d.querySelector('#pcgDlgMsg'); if(o.html){ msgEl.innerHTML = o.html; } else { msgEl.textContent = o.mensaje || ''; }
    if(o.logo){ ico.innerHTML = "<img src='/marca/logo.png' alt='⟦MARCA⟧'>"; } else { ico.innerHTML = pcgIconoDe(o.icono || (o.destructivo ? 'basura' : 'info'), 26); }
    ico.classList.toggle('mal', !!o.destructivo); ico.classList.toggle('marca', !!o.logo);
    ok.textContent = o.confirmar || (conCancelar ? 'Sí, continuar' : 'Entendido'); ok.classList.toggle('mal', !!o.destructivo); no.textContent = o.cancelar || 'Cancelar'; no.style.display = conCancelar ? '' : 'none';
    // Accesible: el foco queda DENTRO del diálogo (Tab da la vuelta) y vuelve al botón que lo abrió.
    var antes = document.activeElement;
    function fin(v){ d.classList.remove('open'); ok.onclick = no.onclick = d.onclick = null; document.removeEventListener('keydown', esc); try { if(antes && antes.focus) antes.focus(); } catch(e){} res(v); }
    function esc(ev){
      if(ev.key === 'Escape'){ fin(false); return; }
      if(ev.key === 'Tab'){
        var f = Array.prototype.filter.call(d.querySelectorAll('button,a[href],summary,input,select,textarea,[tabindex]:not([tabindex="-1"])'), function(x){ return x.offsetParent !== null && !x.disabled; });
        if(!f.length) return; var pri = f[0], ult = f[f.length - 1];
        if(ev.shiftKey && document.activeElement === pri){ ev.preventDefault(); ult.focus(); }
        else if(!ev.shiftKey && document.activeElement === ult){ ev.preventDefault(); pri.focus(); }
      }
    }
    ok.onclick = function(){ fin(true); }; no.onclick = function(){ fin(false); }; d.onclick = function(ev){ if(ev.target === d) fin(false); };
    document.addEventListener('keydown', esc); d.classList.add('open'); setTimeout(function(){ (conCancelar && o.destructivo ? no : ok).focus(); }, 40); }); }
  window.pcgConfirmar = function(o){ return abrirDlg(o || {}, true); };
  // RESUMEN DE TU PAGO antes de abrir Culqi (pedido del director, 28-sep-2026: "a la hora de pagar
  // no veo el detalle del servicio"): el iframe de Culqi solo muestra el total, así que el detalle
  // (líneas + cargo por servicio con su desglose + total) se confirma AQUÍ, en nuestro modal, y recién
  // entonces se abre Culqi con el medio elegido. Las líneas llegan ya escapadas. → Promise<bool>.
  window.pcgResumenPago = function(o){
    o = o || {};
    var mon = o.moneda || 'S/', fmt = function(n){ n = Number(n || 0); return (n < 0 ? '−' : '') + mon + ' ' + Math.abs(n).toFixed(2); };
    var h = '<div class="pcg-rp">';
    (o.lineas || []).forEach(function(l){ h += '<div class="rp-l"><span>' + l.t + '</span><b>' + fmt(l.m) + '</b></div>'; });
    var c = o.cargo;
    if(c && c.monto > 0){
      h += '<div class="rp-l"><span>' + (c.titulo || 'Cargo por servicio ⟦MARCA⟧') + '</span><b>' + fmt(c.monto) + '</b></div>';
      if(c.html) h += '<details class="rp-d"><summary>Qué incluye el cargo</summary>' + c.html + '</details>';
      if(c.ahorro > 0) h += '<div class="rp-ok">🎉 Ahorras ' + fmt(c.ahorro) + ' en el cargo por pagar todo en un solo cobro</div>';
    }
    h += '<div class="rp-t"><span>Total a pagar hoy</span><b>' + fmt(o.total) + '</b></div>';
    if(o.nota) h += '<div class="rp-n">' + o.nota + '</div>';
    h += '</div>';
    var chm = document.querySelector('#medioPago [data-medio="' + (o.medio || '') + '"]');
    var nomMedio = o.medio === 'tarjeta' ? 'tarjeta' : ((o.medio === 'yape' || !o.medio) ? 'Yape' : (o.medioNombre || (chm && chm.dataset.nombre) || 'la pasarela de pago'));
    return pcgConfirmar({titulo: o.titulo || 'Resumen de tu pago', html: h, logo: true,
                         confirmar: o.confirmar || ('Continuar con ' + nomMedio + ' · ' + fmt(o.total)), cancelar: 'Volver'});
  };
  window.pcgAvisar = function(o){ return abrirDlg(typeof o === 'string' ? {mensaje: o} : (o || {}), false); };
  // pcgCargando('Guardando…') muestra el velo con spinner; pcgCargando(false) lo quita. Con {demora:ms} aparece solo si la espera supera ese tiempo.
  var veloT = null;
  window.pcgCargando = function(msg, op){ var v = document.getElementById('pcgVelo'); if(!v){ v = document.createElement('div'); v.id = 'pcgVelo'; v.className = 'pcg-velo'; v.setAttribute('aria-live', 'polite'); v.innerHTML = "<div class='tarjeta'><div class='aro'></div><div id='pcgVeloTxt'></div></div>"; document.body.appendChild(v); }
    if(veloT){ clearTimeout(veloT); veloT = null; }
    if(msg === false || msg === null){ v.classList.remove('open'); return; }
    var demora = (op && op.demora) || 0, txt = typeof msg === 'string' ? msg : 'Un momento…';
    var abrir = function(){ v.querySelector('#pcgVeloTxt').textContent = txt; v.classList.add('open'); };
    if(demora) veloT = setTimeout(abrir, demora); else abrir(); };
  window.pcgRecargar = function(msg){ pcgCargando(msg || 'Actualizando…'); location.reload(); };
  window.pcgIr = function(url, msg){ pcgCargando(msg || 'Un momento…'); location.href = url; };
  window.addEventListener('pageshow', function(ev){ if(ev.persisted){ pcgCargando(false); barra(false); } });
  // PRELOAD EN TODO (pedido del director, 1-oct-2026: "en cada clic se demora;
  // en todo debe considerar el preload"): (1) barra fina arriba al instante en
  // cada navegación y en cada fetch que tarde > 250 ms; (2) si la página
  // siguiente tarda > 450 ms, el velo con spinner "Cargando…". Los sondeos de
  // fondo (badge, chat, fotos) no muestran nada.
  var nBar = 0, barT = null;
  function barra(on){ var b = document.getElementById('pcgBarra'); if(!b){ b = document.createElement('div'); b.id = 'pcgBarra'; b.className = 'pcg-barra'; b.innerHTML = '<i></i>'; document.body.appendChild(b); }
    if(on){ b.classList.remove('fin'); b.classList.add('on'); } else { b.classList.add('fin'); setTimeout(function(){ b.classList.remove('on', 'fin'); }, 260); } }
  window.pcgBarra = barra;
  var navT = null;
  function navegando(){ barra(true); pcgCargando('Cargando…', {demora: 450}); clearTimeout(navT); navT = setTimeout(function(){ pcgCargando(false); barra(false); }, 15000); }
  document.addEventListener('click', function(e){
    if(e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest('a[href]'); if(!a) return;
    if((a.target && a.target !== '_self') || a.hasAttribute('download') || a.dataset.sinCarga !== undefined) return;
    var h = a.getAttribute('href') || ''; if(!h || h.charAt(0) === '#' || /^(javascript|mailto|tel|intent|whatsapp|sms):/i.test(h)) return;
    var u; try { u = new URL(a.href, location.href); } catch(_){ return; }
    if(u.origin !== location.origin) return;
    if(u.pathname === location.pathname && u.search === location.search && u.hash) return;
    if(/\.(csv|ics|txt|pdf|png|jpe?g|zip)$/i.test(u.pathname) || /[?&](descargar|csv)=/.test(u.search)) return;
    setTimeout(function(){ if(!e.defaultPrevented) navegando(); }, 0);
  });
  document.addEventListener('submit', function(e){ if(!e.defaultPrevented && !(e.target.target && e.target.target !== '_self')) navegando(); });
  var FONDO = /\/web\/(mensajes\/(no-leidos|hilo|bandeja)|foto|descubrir|favoritos$|avisos\/nuevos|sesion$|pago\/[^\/]+\/estado|dividir\/[^\/]+\/estado)|\/static\//;
  if(window.fetch && !window.fetch.__pcg){ var f0 = window.fetch; var fw = function(rec, op){ var url = typeof rec === 'string' ? rec : ((rec && rec.url) || '');
      if(FONDO.test(url)) return f0.apply(this, arguments);
      nBar++; var t = setTimeout(function(){ if(nBar > 0) barra(true); }, 250);
      var fin = function(){ clearTimeout(t); nBar = Math.max(0, nBar - 1); if(!nBar) barra(false); };
      return f0.apply(this, arguments).then(function(r){ fin(); return r; }, function(err){ fin(); throw err; }); };
    fw.__pcg = true; window.fetch = fw; }
  // ── Compartir (copia el enlace) y Guardar ♥ (favoritos) en fichas: [data-compartir] / [data-fav='<id>'] ──
  (function(){
    function favs(){ try { return JSON.parse(localStorage.getItem('pcg_fav') || '{}') || {}; } catch(e){ return {}; } }
    function pintar(b, on){ b.classList.toggle('on', !!on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
      var t = b.querySelector('.tx'); if(t) t.textContent = on ? 'Guardado' : 'Guardar'; }
    var bf = document.querySelectorAll('[data-fav]'), conCuenta = false;
    if(bf.length){
      var f0 = favs(); bf.forEach(function(b){ pintar(b, f0[b.dataset.fav]); });
      fetch('/web/favoritos').then(function(r){ return r.ok ? r.json() : null; }).then(function(j){
        if(!j || !j.ok) return; conCuenta = true;
        bf.forEach(function(b){ if((j.ids || []).indexOf(b.dataset.fav) >= 0) pintar(b, true); });
      }).catch(function(){});
    }
    document.addEventListener('click', function(ev){
      var c = ev.target.closest && ev.target.closest('[data-compartir]');
      if(c){ ev.preventDefault();
        var url = c.dataset.compartir || location.href, ok = function(){ window.pcgToast && pcgToast('Enlace copiado'); };
        if(navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(ok, function(){ window.pcgToast && pcgToast(url); });
        else { var ta = document.createElement('textarea'); ta.value = url; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select();
          try { document.execCommand('copy'); ok(); } catch(e){ window.pcgToast && pcgToast(url); } ta.remove(); }
        return; }
      var b = ev.target.closest && ev.target.closest('[data-fav]'); if(!b) return;
      ev.preventDefault();
      var id = b.dataset.fav, f = favs(), on = !b.classList.contains('on');
      if(on) f[id] = 1; else delete f[id];
      try { localStorage.setItem('pcg_fav', JSON.stringify(f)); } catch(e){}
      pintar(b, on);   // optimista: se pinta ya y, si la cuenta no lo guarda, se revierte
      if(conCuenta) fetch('/web/favoritos', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: id, on: on})})
        .then(function(r){ if(!r.ok) throw 0; }).catch(function(){ pintar(b, !on); window.pcgToast && pcgToast('No se pudo guardar. Inténtalo de nuevo.'); });
      if(on && window.pcgToast) pcgToast(conCuenta ? 'Guardado en tus favoritos' : 'Guardado en este navegador. Inicia sesión para tenerlo en tu cuenta.');
    });
  })();
  // ── Doble envío (v3.5): un formulario se manda UNA vez. Mientras viaja queda `aria-busy` y sus
  // botones de enviar se apagan; si el navegador vuelve con "atrás", se rehabilita. ──
  (function(){
    function soltar(f){ f.removeAttribute('aria-busy'); delete f.dataset.enviando;
      f.querySelectorAll('[data-apagado]').forEach(function(b){ b.disabled = false; b.removeAttribute('data-apagado'); }); }
    document.addEventListener('submit', function(ev){
      var f = ev.target; if(!f || f.tagName !== 'FORM' || f.hasAttribute('data-reenviable')) return;
      if(f.dataset.enviando){ ev.preventDefault(); return; }
      // Se marca en el siguiente tic: si otro manejador canceló el envío (validación), no se bloquea.
      setTimeout(function(){ if(ev.defaultPrevented) return;
        f.dataset.enviando = '1'; f.setAttribute('aria-busy', 'true');
        f.querySelectorAll('button[type=submit],button:not([type]),input[type=submit]').forEach(function(b){ if(!b.disabled){ b.disabled = true; b.setAttribute('data-apagado', '1'); } });
        setTimeout(function(){ soltar(f); }, 12000); }, 0);
    }, true);
    window.addEventListener('pageshow', function(){ document.querySelectorAll('form[data-enviando]').forEach(soltar); });
    // Botones que disparan un fetch: `pcgOcupado(boton, true)` evita el doble toque mientras responde.
    window.pcgOcupado = function(b, on){ if(!b) return false;
      if(on){ if(b.getAttribute('aria-busy') === 'true') return false; b.setAttribute('aria-busy', 'true'); b.disabled = true; return true; }
      b.removeAttribute('aria-busy'); b.disabled = false; return true; };
    // Notificaciones: al tocar la campana el contador se apaga al instante (la página lo confirma al abrir).
    document.addEventListener('click', function(ev){
      var a = ev.target.closest && ev.target.closest('a[href="/notificaciones"]'); if(!a) return;
      document.querySelectorAll('[data-badge-avisos]').forEach(function(b){ b.hidden = true; });
    });
  })();
  // ── Visor de fotos (galerías `.galeria[data-fotos]` de la ficha y la academia) ──
  // Diálogo accesible: foco atrapado, ← → Esc, contador "1 / N" y el foco vuelve a la foto.
  (function(){
    var lb = null, fotos = [], idx = 0, antes = null;
    function marcar(){ document.querySelectorAll('.galeria[data-fotos] img').forEach(function(im){
      if(im.dataset.lb) return; im.dataset.lb = '1'; im.tabIndex = 0; im.setAttribute('role', 'button'); im.setAttribute('aria-label', 'Ampliar foto'); }); }
    window.pcgGaleria = marcar;
    function crear(){
      lb = document.createElement('div'); lb.className = 'pcg-lb'; lb.setAttribute('role', 'dialog'); lb.setAttribute('aria-modal', 'true'); lb.setAttribute('aria-label', 'Fotos');
      lb.innerHTML = '<div class="lb-top"><span class="lb-n" id="pcgLbN" aria-live="polite"></span><button type="button" class="lb-b lb-x" aria-label="Cerrar fotos">' + pcgIcono('cerrar', 22) + '</button></div>'
        + '<button type="button" class="lb-b lb-ant" aria-label="Foto anterior">' + pcgIcono('flecha', 24) + '</button>'
        + '<img class="lb-img" id="pcgLbImg" alt="">'
        + '<button type="button" class="lb-b lb-sig" aria-label="Foto siguiente">' + pcgIcono('flecha', 24) + '</button>';
      document.body.appendChild(lb);
      lb.addEventListener('click', function(ev){
        if(ev.target.closest('.lb-x') || ev.target === lb){ cerrar(); return; }
        if(ev.target.closest('.lb-ant')) ir(-1); else if(ev.target.closest('.lb-sig')) ir(1);
      });
      var x0 = null;
      lb.addEventListener('touchstart', function(ev){ x0 = ev.touches[0].clientX; }, {passive: true});
      lb.addEventListener('touchend', function(ev){ if(x0 === null) return; var d = ev.changedTouches[0].clientX - x0; x0 = null; if(Math.abs(d) > 45) ir(d < 0 ? 1 : -1); }, {passive: true});
    }
    function pintar(){
      var im = lb.querySelector('#pcgLbImg'); im.src = fotos[idx]; im.alt = 'Foto ' + (idx + 1) + ' de ' + fotos.length;
      lb.querySelector('#pcgLbN').textContent = (idx + 1) + ' / ' + fotos.length;
      var una = fotos.length < 2; lb.querySelector('.lb-ant').hidden = una; lb.querySelector('.lb-sig').hidden = una;
    }
    function ir(d){ if(fotos.length < 2) return; idx = (idx + d + fotos.length) % fotos.length; pintar(); }
    function tecla(ev){
      if(ev.key === 'Escape'){ ev.preventDefault(); cerrar(); return; }
      if(ev.key === 'ArrowLeft'){ ir(-1); return; }
      if(ev.key === 'ArrowRight'){ ir(1); return; }
      if(ev.key === 'Tab'){
        var f = Array.prototype.filter.call(lb.querySelectorAll('button'), function(b){ return !b.hidden; });
        var pri = f[0], ult = f[f.length - 1];
        if(ev.shiftKey && document.activeElement === pri){ ev.preventDefault(); ult.focus(); }
        else if(!ev.shiftKey && document.activeElement === ult){ ev.preventDefault(); pri.focus(); }
        else if(!lb.contains(document.activeElement)){ ev.preventDefault(); pri.focus(); }
      }
    }
    function abrir(g, i){
      try { fotos = JSON.parse(g.dataset.fotos || '[]'); } catch(e){ fotos = []; }
      if(!fotos.length) return;
      if(!lb) crear();
      antes = document.activeElement; idx = Math.max(0, Math.min(i || 0, fotos.length - 1)); pintar();
      lb.classList.add('open'); document.documentElement.classList.add('pcg-lb-on');
      document.addEventListener('keydown', tecla); lb.querySelector('.lb-x').focus();
    }
    function cerrar(){
      lb.classList.remove('open'); document.documentElement.classList.remove('pcg-lb-on');
      document.removeEventListener('keydown', tecla);
      try { if(antes && antes.focus) antes.focus(); } catch(e){}
    }
    function desde(ev){
      var g = ev.target.closest && ev.target.closest('.galeria[data-fotos]'); if(!g) return null;
      if(ev.target.closest('.gal-todas')) return [g, 0];
      var im = ev.target.closest('img'); if(!im) return null;
      return [g, Array.prototype.indexOf.call(g.querySelectorAll('img'), im)];
    }
    document.addEventListener('click', function(ev){ var d = desde(ev); if(d){ ev.preventDefault(); abrir(d[0], d[1]); } });
    document.addEventListener('keydown', function(ev){
      if((ev.key !== 'Enter' && ev.key !== ' ') || !ev.target.matches || !ev.target.matches('.galeria[data-fotos] img')) return;
      var d = desde(ev); if(d){ ev.preventDefault(); abrir(d[0], d[1]); } });
    if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', marcar); else marcar();
  })();
  if(!window.pcgToast){ window.pcgToast = function(t){ var el = document.createElement('div'); el.className = 'toast'; el.textContent = t; document.body.appendChild(el); setTimeout(function(){ el.classList.add('on'); }, 10); setTimeout(function(){ el.classList.remove('on'); setTimeout(function(){ el.remove(); }, 300); }, 2600); }; }
})();
""").replace('⟦MARCA⟧', MARCA)


# ── ABRIR EN LA APP desde el navegador del CELULAR (pedido del director,
# 28-sep-2026: "si estoy en la web de un celular y el usuario tiene instalado
# el PCG, que lo lleve inmediatamente al app; si no lo tiene, que siga en el
# browser; que se detecte si está en un celular o no") ──────────────────────
# Cómo funciona (Android; en iPhone no hay app → la web sigue igual):
#  1. Solo en un TELÉFONO Android con navegador real (no el WebView del propio
#     APK) y solo en páginas que la app sabe abrir (RUTAS_APP).
#  2. Al cargar, intenta UNA vez `intent://<host><ruta>#Intent;scheme=pichangol;
#     package=pe.ebim.pichangol;S.browser_fallback_url=<misma URL>?web=1;end`:
#     con la app instalada Android la abre en esa misma pantalla (EnlacesService
#     enruta /reservar/{id}, /academia/{id}, /mis-reservas, /anfitrion, /c/{id}…);
#     sin la app, Chrome vuelve a la MISMA página con `?web=1` y la web recuerda
#     7 días que no la tiene (localStorage `pcg_sin_app`) para no insistir.
#     Chrome bloquea un intent:// lanzado sin gesto del usuario en algunos
#     casos; por eso (3).
#  3. Banner "Abrir en la app Pichangol" arriba de la página (un toque = gesto
#     → intent://), con ✕ que lo esconde 7 días. Con `pcg_sin_app` vigente no
#     se muestra: el que no la tiene sigue en la web sin ruido.
#  4. Los App Links verificados (assetlinks.json + pathPrefix del manifest)
#     abren la app SIN pasar por el navegador cuando el enlace se toca en
#     WhatsApp u otra app; esto cubre el caso en que el usuario ya está en Chrome.
APP_PAQUETE = "pe.ebim.pichangol"
JS_ABRIR_APP = (r"""
(function(){
  var ua = navigator.userAgent || '';
  var android = /Android/i.test(ua), webview = /; wv\)/.test(ua) || /\bwv\b/.test(ua);
  window.pcgEsMovil = /Android|iPhone|iPad|iPod/i.test(ua);
  if(!android || webview) return;
  var RUTAS = /^\/($|canchas$|reservar\/|reserva\/|academia\/|l\/|mis-reservas|c\/|anfitrion)/;
  var u; try{ u = new URL(location.href); }catch(e){ return; }
  if(!RUTAS.test(u.pathname)) return;
  var DIAS7 = 7*24*3600*1000, ahora = Date.now();
  function ls(k, v){ try{ if(v === undefined) return localStorage.getItem(k); if(v === null) localStorage.removeItem(k); else localStorage.setItem(k, String(v)); }catch(e){ return null; } }
  function ss(k, v){ try{ if(v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, String(v)); }catch(e){ return null; } }
  function vigente(k){ var t = Number(ls(k) || 0); return t && (ahora - t) < DIAS7; }
  // Volvió del intent sin app (fallback ?web=1): recordar y limpiar la URL.
  if(u.searchParams.get('web') === '1'){
    ls('pcg_sin_app', ahora); u.searchParams.delete('web');
    try{ history.replaceState(null, '', u.pathname + (u.search || '') + u.hash); }catch(e){}
    return;
  }
  var sinApp = vigente('pcg_sin_app');
  function intentUrl(){
    var f = new URL(location.href); f.searchParams.set('web', '1');
    var ruta = (u.pathname + u.search).replace(/[;#]/g, function(c){ return encodeURIComponent(c); });
    return 'intent://' + u.host + ruta + '#Intent;scheme=pichangol;package=pe.ebim.pichangol;S.browser_fallback_url=' + encodeURIComponent(f.href) + ';end';
  }
  window.pcgAbrirApp = function(){ ss('pcg_app_try', 1); location.href = intentUrl(); };
  // Intento automático: una vez por pestaña, no si sabemos que no tiene la app.
  // Intento automático: una vez por pestaña, no si sabemos que no tiene la app. SOLO cuando la página
  // terminó de cargar: una navegación (aunque sea a intent://) mientras el documento aún se descarga
  // CORTA esa carga y la página quedaría a medias si el intent no abre nada.
  if(!sinApp && !ss('pcg_app_try')){
    ss('pcg_app_try', 1);
    var ir = function(){ setTimeout(function(){ try{ location.href = intentUrl(); }catch(e){} }, 120); };
    if(document.readyState === 'complete') ir(); else window.addEventListener('load', ir, {once: true});
  }
  if(sinApp || vigente('pcg_app_banner_off')) return;
  function banner(){
    if(document.getElementById('abrirApp')) return;
    var st = document.createElement('style');
    st.textContent = ".abrir-app{display:flex;align-items:center;gap:10px;padding:10px 12px 10px 14px;background:#333333;color:#fff;font:600 14px/1.25 'DM Sans',system-ui,sans-serif}.abrir-app img{width:36px;height:36px;border-radius:10px;background:#fff;padding:3px;flex:none}.abrir-app .t{flex:1;min-width:0}.abrir-app .t small{display:block;font-weight:500;opacity:.8;font-size:12px}.abrir-app .ir{flex:none;background:#3056ED;color:#fff;border:0;border-radius:999px;padding:9px 16px;font:700 14px 'DM Sans',system-ui,sans-serif;width:auto}.abrir-app .x{flex:none;background:transparent;border:0;color:#fff;opacity:.7;font-size:20px;line-height:1;padding:6px;width:auto}@media(min-width:901px){.abrir-app{display:none}}";
    var d = document.createElement('div'); d.id = 'abrirApp'; d.className = 'abrir-app'; d.setAttribute('role', 'region'); d.setAttribute('aria-label', 'Abrir en la app');
    d.innerHTML = "<img src='/marca/logo.png' alt=''><div class='t'>Abrir en la app ⟦MARCA⟧<small>Reserva más rápido y recibe avisos de tus partidos</small></div><button type='button' class='ir' id='abrirAppIr'>Abrir</button><button type='button' class='x' id='abrirAppX' aria-label='Seguir en la web'>&times;</button>";
    document.head.appendChild(st); document.body.insertBefore(d, document.body.firstChild);
    d.querySelector('#abrirAppIr').addEventListener('click', function(){ window.pcgAbrirApp(); });
    d.querySelector('#abrirAppX').addEventListener('click', function(){ ls('pcg_app_banner_off', Date.now()); d.remove(); });
  }
  if(document.body) banner(); else document.addEventListener('DOMContentLoaded', banner);
})();
""").replace('⟦MARCA⟧', MARCA)
JS_ABRIR_APP = JS_ABRIR_APP.replace("pe.ebim.pichangol", APP_PAQUETE)
JS_NAV = JS_NAV + JS_ABRIR_APP
from web.nav_anfitrion import JS as _JS_NAV_ANF  # noqa: E402
JS_NAV = JS_NAV + _JS_NAV_ANF
from web.vista_anfitrion import JS as _JS_VISTAS_ANF  # noqa: E402
JS_NAV = JS_NAV + _JS_VISTAS_ANF
JS_NAV = JS_NAV.replace('⟦ICONOS⟧', _iconos_js()).replace('⟦ICONOS_EMOJI⟧', _emoji_js()).replace('⟦CAJAS⟧', _cajas_js())


def nav_simple(ses: dict | None = None, volver: str = "/canchas") -> str:
    return cabecera(ses=ses, volver=volver)


# Base del sitio de la request en curso (la pone `main._a11y_seo`): respaldo
# para armar URLs ABSOLUTAS cuando el ambiente no tiene PUBLIC_BASE_URL.
import contextvars as _cv
BASE_REQUEST: _cv.ContextVar[str] = _cv.ContextVar("pcg_base_request", default="")
# Ruta de la request en curso (la pone el mismo middleware): `shell()` la usa para
# poner la barra del modo anfitrión en TODO `/anfitrion/*` y marcar el módulo actual.
RUTA_REQUEST: _cv.ContextVar[str] = _cv.ContextVar("pcg_ruta_request", default="")

RUTAS_CUENTA = ("/perfil", "/mis-reservas", "/mi-billetera", "/mis-pagos", "/mis-puntos", "/mis-bonos", "/mis-ordenes",
                "/mi-nivel", "/mi-pais", "/mis-clases", "/mis-pedidos-bodega", "/mis-favoritos", "/notificaciones",
                "/referidos", "/novedades", "/canales", "/mensajes", "/cuenta", "/pro", "/liga", "/partidos", "/pichangas", "/reserva")
META_NOINDEX = "<meta name='robots' content='noindex,nofollow'>"


def base_publica() -> str:
    """Base ABSOLUTA del sitio para og:image / og:url / canonical: la del
    ambiente (`PUBLIC_BASE_URL`), si no la de la request y, en último caso, el
    dominio de la marca (`MARCA_URL`). Sin barra final."""
    import config as _cfg
    return (_cfg.url_limpia(getattr(_cfg, "PUBLIC_BASE_URL", "")) or _cfg.url_limpia(BASE_REQUEST.get())
            or _cfg.url_limpia(getattr(_cfg, "MARCA_URL", "")))


def url_absoluta(u: str) -> str:
    """'/marca/logo-og.png' → 'https://<base>/marca/logo-og.png'. Lo que ya es
    absoluto (https://…, //…, data:) queda igual."""
    u = (u or "").strip()
    if not u or re.match(r"^(?:[a-z][a-z0-9+.-]*:|//)", u, re.I):
        return u
    return base_publica() + (u if u.startswith("/") else "/" + u)


def shell(titulo: str, cuerpo: str, *, desc: str = "", extra_head: str = "",
          canonical: str = "", og_image: str = "/marca/logo-og.png",
          con_barra: bool = False, jsonld: str = "", nav: str = "",
          ancho: bool = False, titulo_tab: str = "", sesion: dict | None = None,
          pantalla: str = "") -> HTMLResponse:
    """Envuelve una página pública. [nav] = cabecera propia (la raíz lleva el
    buscador tipo Airbnb); [ancho] = contenedor 1440 px (grilla de canchas).
    [pantalla] = modo "pantalla de app" (opcional, por defecto nada cambia):
      - "chat": conversación tipo WhatsApp. SIN pie del sitio; en móvil
        (≤899 px) tampoco cabecera del sitio: la conversación ocupa 100dvh con
        su propia cabecera (‹ + contacto) y el teclado redimensiona la página
        (`interactive-widget=resizes-content`).
      - "mensajes": bandeja / nuevo chat / grupos: tampoco lleva pie (la bandeja
        ocupa el alto de la pantalla) y en móvil la cabecera queda en UNA fila
        (logo + avatar + ☰), sin la pastilla de búsqueda."""
    # Modo anfitrión: TODA página /anfitrion/* con sesión lleva la barra con los
    # desplegables (antes academia, tienda, bodega… salían con la del jugador).
    anf = bool(sesion) and (RUTA_REQUEST.get() or "").startswith("/anfitrion")
    if anf and not nav:
        nav = cabecera(ses=sesion, volver="/anfitrion", modo="anfitrion")
    anf = anf or "class='nav anf-cab'" in (nav or "")
    # Páginas de la CUENTA del jugador: fondo suave, sin buscador y pie compacto (estilos_v2).
    ruta = RUTA_REQUEST.get() or ""
    cuenta = bool(sesion) and not anf and not pantalla and any(ruta == p or ruta.startswith(p + "/") for p in RUTAS_CUENTA)
    # Barra inferior del celular (v3): públicas y de cuenta; nunca con la barra fija de reserva, el chat ni el anfitrión.
    con_tabbar = not anf and not con_barra and pantalla != "chat"
    clases = " ".join(c for c in ("pcg-cta" if cuenta else "", "con-barra" if con_barra else "", "pcg-anf" if anf else "",
                                  {"chat": "pcg-chat", "mensajes": "pcg-msj"}.get(pantalla, "")) if c)
    vp_extra = ",interactive-widget=resizes-content" if pantalla == "chat" else ""
    import config as _cfg
    og_image = url_absoluta(og_image)
    canonical = url_absoluta(canonical)
    page = (
        "<!doctype html><html lang='es'><head><meta charset='utf-8'>"
        f"<meta name='viewport' content='width=device-width,initial-scale=1,viewport-fit=cover{vp_extra}'>"
        + ("" if _cfg.sitio_indexable() else META_NOINDEX) +
        f"<title>{e(titulo_tab or (titulo + f' · {MARCA}'))}</title>"
        f"<meta name='description' content='{e(desc or titulo)}'>"
        f"<meta property='og:title' content='{e(titulo)} · {MARCA}'>"
        f"<meta property='og:description' content='{e(desc or 'Reserva, juega, repite.')}'>"
        f"<meta property='og:image' content='{e(og_image)}'><meta property='og:type' content='website'>"
        + (f"<link rel='canonical' href='{e(canonical)}'><meta property='og:url' content='{e(canonical)}'>" if canonical else "")
        + "<meta name='theme-color' content='#3056ED'>"
        f"<link rel='icon' type='image/png' href='{_logo_url()}'>"
        f"<link rel='apple-touch-icon' href='{_logo_url()}'>"
        # Instalable ("Agregar a inicio"): en iPhone no hay app, la web hace de app.
        "<link rel='manifest' href='/manifest.webmanifest'>"
        "<meta name='apple-mobile-web-app-capable' content='yes'><meta name='mobile-web-app-capable' content='yes'>"
        f"<meta name='apple-mobile-web-app-title' content='{e(MARCA)}'>"
        "<link rel='preconnect' href='https://fonts.googleapis.com'><link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
        "<link href='https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,500;9..40,600;9..40,700;9..40,800&display=swap' rel='stylesheet'>"
        f"<link rel='stylesheet' href='{_seg().url_css()}'>{extra_head}"
        + (f"<script type='application/ld+json'>{js_seguro(jsonld)}</script>" if jsonld else "")
        + "</head><body" + (f" class='{clases}'" if clases else "") + ">"
        f"{nav or nav_simple(sesion)}"
        f"<main class='{'wrap-xl' if ancho else 'wrap'}'>{cuerpo}</main>"
        + ("" if pantalla in ("chat", "mensajes") else footer())
        + ("<div class='tabbar-esp' aria-hidden='true'></div>" + barra_movil(sesion) if con_tabbar else "") +
        "</body></html>")
    if "data-badge-avisos" in page:
        # Avisos nuevos desde el último que se vio en /notificaciones (localStorage).
        page = page.replace("</body></html>", "<script>(function(){var v=0;try{v=parseInt(localStorage.getItem('pcg_avisos_visto')||'0',10)||0;}catch(e){}"
                            "fetch('/web/avisos/nuevos?desde='+v).then(function(r){return r.json();}).then(function(j){if(!j||!j.n)return;"
                            "document.querySelectorAll('[data-badge-avisos]').forEach(function(b){b.textContent=j.n>9?'9+':j.n;b.hidden=false;});"
                            "}).catch(function(){});})();</script></body></html>")
    if "data-badge-mensajes" in page:
        # Badge de no leídos (mensajería web): pinta el último valor y lo refresca.
        from web.jugador_mensajes import JS_BADGE_MENSAJES
        page = page.replace("</body></html>", JS_BADGE_MENSAJES + "</body></html>")
    # private + no-cache: nada se guarda en cachés compartidas y el navegador
    # revalida siempre, pero el botón "atrás" puede usar su copia en memoria
    # (con no-store, cada "atrás" recargaba la página entera).
    return HTMLResponse(page, headers={"Cache-Control": "private, no-cache"})


def _seg():
    from web import seguridad_web
    return seguridad_web
