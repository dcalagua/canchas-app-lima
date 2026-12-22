"""EXPLORADOR (portada tipo Airbnb): `GET /`, `GET /canchas`, las páginas SEO
por deporte y zona `GET /canchas/{deporte}/{zona}` y `GET /web/descubrir`
(canchas de Google cerca, como el APK). Aquí viven el JS del explorador, la
cabecera con buscador, la barra y el modal de filtros, la tarjeta de un LOCAL
y la de una academia.

Movido tal cual desde `web/router.py`, que lo re-exporta.
"""

from __future__ import annotations

import re

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

import config
from paises import pais_de_coordenadas, moneda_de_pais, simbolo_de_moneda
from web import catalogos, datos, descubrir, horarios, iconos, marca, miniaturas, sesion, ui
from web.ui import e
import academia_plan as _ap
from config import MARCA  # noqa: E402 — nombre y dominio de marca (un solo lugar)
from web.comun import (ETIQUETA_REF, dep_attr, es_referencial, ref_attr, sin_referenciales, solo_referenciales,
                       AMENIDAD_NOMBRE, CIUDAD_DEFECTO, DEPORTES, DIAS_ADELANTE, NOMBRE_PAIS, PLAY_URL, _deporte,
                       _deportes_de, _fotos, _moneda_de, _no_encontrada, _pais_de, _sin_google, _zona)
from web.disponibilidad import _es_iso
from web.ficha import _titulo_local

router = APIRouter()


# ── catálogo ──────────────────────────────────────────────────────────────────

# Leaflet del mapa del explorador (se carga bajo demanda; SRI = el archivo de
# unpkg no puede cambiar, mismas huellas que la ficha).
LEAFLET = {"css": "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css",
           "cssSri": "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=",
           "js": "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js",
           "jsSri": "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo="}

_JS_EXPLORAR = (r"""
(function(){
  var C = window.__explorar, $ = function(id){ return document.getElementById(id); };
  var cards = function(){ return Array.prototype.slice.call(document.querySelectorAll('.lst[data-lat]')); };
  var yo = null, mapa = null, marcadores = [], miPin = null, pinesDesc = [], descubiertas = {}, fotosConocidas = {}, minisConocidas = {};
  // Foto de tarjeta = MINIATURA (`web/miniaturas.py`): el servidor manda
  // {s: src, ss: srcset} alineado con cada foto; sin eso, la URL de siempre.
  function fotoImg(u, m){
    m = m || {};
    return '<img src="' + esc(m.s || u) + '"' + (m.ss ? ' srcset="' + esc(m.ss) + '" sizes="' + C.sizesTarjeta + '"' : '') + ' alt="" loading="lazy" decoding="async">';
  }
  var filtro = {q: '', dep: C.dep || '', fecha: '', hora: '', cerca: false};
  // Radio de cercanía (como el APK: 5/10/20/30 km, 10 por defecto). Con tu
  // ubicación SOLO salen canchas/academias dentro del radio (nunca las de otro
  // país); al buscar por zona/nombre el radio no aplica.
  var RADIOS = [5, 10, 20, 30], radio = 10;
  // "Ver todas": apaga el radio en esta visita (y siempre en las páginas por zona, que ya son un lugar).
  var verTodo = !!C.zona;
  try { var rg = parseInt(localStorage.getItem('pcg_radio') || '', 10); if(RADIOS.indexOf(rg) >= 0) radio = rg; } catch(e){}
  var pend = {q: '', fecha: '', hora: '', cerca: false}; // lo elegido en el buscador; se aplica al pulsar Buscar
  var favs = {};
  try { favs = JSON.parse(localStorage.getItem('pcg_fav') || '{}') || {}; } catch(e){}
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function km(a, b, c, d){ var R = 6371, dLat = (c-a)*Math.PI/180, dLng = (d-b)*Math.PI/180;
    var x = Math.sin(dLat/2)*Math.sin(dLat/2) + Math.cos(a*Math.PI/180)*Math.cos(c*Math.PI/180)*Math.sin(dLng/2)*Math.sin(dLng/2);
    return 2*R*Math.asin(Math.sqrt(x)); }
  function fmtKm(d){ return d < 1 ? (Math.round(d*1000) + ' m') : (d < 10 ? d.toFixed(1) + ' km' : Math.round(d) + ' km'); }
  // ── corazones (favoritos en este navegador) ──
  // Un local puede tener varias canchas (data-ids); sin él, la tarjeta es una sola cancha.
  function idsDe(c){ return (c.dataset.ids || c.dataset.id || '').split(' ').filter(Boolean); }
  function pintarFavs(){ cards().forEach(function(c){ var b = c.querySelector('.corazon'); if(b) b.classList.toggle('on', !!favs[c.dataset.id]); }); }
  document.addEventListener('click', function(ev){
    var b = ev.target.closest('.corazon'); if(!b) return;
    ev.preventDefault(); ev.stopPropagation();
    var id = b.closest('.lst').dataset.id, on = !favs[id]; if(on) favs[id] = 1; else delete favs[id];
    try { localStorage.setItem('pcg_fav', JSON.stringify(favs)); } catch(e){}
    pintarFavs();
    // Con sesión, el ♥ queda en la CUENTA (se ve en cualquier equipo y en /mis-favoritos).
    if(conCuenta) fetch('/web/favoritos', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: id, on: on})}).catch(function(){});
    if(on && window.pcgToast) pcgToast(conCuenta ? 'Guardado en tus favoritos ♥' : 'Guardado en este navegador. Inicia sesión para tenerlo en tu cuenta.');
  });
  // Al cargar: trae los de la cuenta y le suma los que este navegador guardó antes de iniciar sesión.
  var conCuenta = false;
  fetch('/web/favoritos').then(function(r){ return r.ok ? r.json() : null; }).then(function(j){
    if(!j || !j.ok) return;
    conCuenta = true;
    var locales = Object.keys(favs), nube = {};
    (j.ids || []).forEach(function(i){ nube[i] = 1; });
    var faltan = locales.filter(function(i){ return !nube[i]; });
    if(faltan.length) fetch('/web/favoritos/unir', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ids: faltan})}).catch(function(){});
    Object.keys(nube).forEach(function(i){ favs[i] = 1; });
    try { localStorage.setItem('pcg_fav', JSON.stringify(favs)); } catch(e){}
    pintarFavs();
  }).catch(function(){});
  // ── carrusel de fotos de cada tarjeta ──
  document.addEventListener('click', function(ev){
    var f = ev.target.closest('.flecha'); if(!f) return;
    ev.preventDefault(); ev.stopPropagation();
    var box = f.closest('.foto').querySelector('.fotos'); var w = box.clientWidth;
    box.scrollBy({left: f.classList.contains('der') ? w : -w, behavior: 'smooth'});
  });
  document.addEventListener('scroll', function(ev){
    var box = ev.target; if(!box.classList || !box.classList.contains('fotos')) return;
    var i = Math.round(box.scrollLeft / Math.max(1, box.clientWidth));
    var dots = box.parentNode.querySelectorAll('.dots i'); dots.forEach(function(d, j){ d.style.background = j === i ? '#fff' : 'rgba(255,255,255,.6)'; });
  }, true);
  var PAG = 12, orden = 'cerca';
  // ── orden de la lista (v3.5): más cercanas · menor precio · mejor calificadas ──
  function reordenar(){
    document.querySelectorAll('.grupo-pais, .grupo-aca').forEach(function(g){
      var grid = g.querySelector('.lst-grid'); if(!grid) return;
      var hijos = Array.prototype.slice.call(grid.children);
      hijos.forEach(function(h, i){ if(h.dataset.i0 === undefined) h.dataset.i0 = i; });
      var num = function(x, k, def){ var v = parseFloat(x.dataset[k]); return isNaN(v) ? def : v; };
      var base = function(a, b){ return yo ? num(a, 'd', 1e9) - num(b, 'd', 1e9) : num(a, 'i0', 0) - num(b, 'i0', 0); };
      var modo = g.classList.contains('grupo-aca') ? 'cerca' : orden;
      hijos.sort(function(a, b){
        if(modo === 'precio') return (num(a, 'pnum', 1e9) - num(b, 'pnum', 1e9)) || base(a, b);
        if(modo === 'rate') return (num(b, 'rate', 0) - num(a, 'rate', 0)) || (num(b, 'nres', 0) - num(a, 'nres', 0)) || base(a, b);
        return base(a, b); });
      hijos.forEach(function(h){ grid.appendChild(h); });
    });
  }
  var selO = $('selOrden');
  if(selO) selO.addEventListener('change', function(){
    orden = selO.value;
    if(orden === 'cerca' && !yo){ ubicar(true); }   // sin ubicación aún: se pide y ordena al llegar
    reordenar(); aplicar();
  });
  // ── filtros (buscador, deporte, fecha, solo verificadas, precio máx) ──
  // Locales (o academias) PUBLICADOS en la plataforma; lo demás son canchas descubiertas.
  function publicados(){ return Array.prototype.slice.call(document.querySelectorAll(C.dep === 'academias' ? '.grupo-aca .lst' : '#grupos .lst')); }
  function visible(c){ return c.style.display !== 'none'; }
  function conRadio(){ return !!yo && !filtro.q && !verTodo; }
  function pasaBase(c){
    if(filtro.q && c.dataset.q !== filtro.q && c.dataset.t.indexOf(filtro.q) < 0) return false;
    if(conRadio() && c.dataset.d && parseFloat(c.dataset.d) > radio) return false;
    if(c.classList.contains('aca')) return true; // academias: solo zona/texto y cercanía
    if(filtro.hora && !abiertaA(c, filtro.hora)) return false;
    if(filtro.hora && filtro.fecha && c.dataset.ok === '1'){ var lk = libres[filtro.fecha + '|' + filtro.hora]; if(lk && idsDe(c).every(function(i){ return lk[i] === false; })) return false; }
    return true;
  }
  function aplicar(){
    cards().forEach(function(c){
      var ok = pasaBase(c) && (c.classList.contains('aca') || pasaFil(c, fil));
      c.style.display = ok ? '' : 'none';
      if(c.dataset.base){ var qs = []; if(filtro.fecha) qs.push('fecha=' + filtro.fecha); if(filtro.hora) qs.push('hora=' + filtro.hora);
        var base = c.dataset.base; if(filtro.hora && filtro.fecha && c.dataset.ids){ var lk2 = libres[filtro.fecha + '|' + filtro.hora] || {}; var libre = idsDe(c).filter(function(i){ return lk2[i] !== false; })[0]; if(libre) base = '/reservar/' + libre; }
        c.setAttribute('href', base + (qs.length ? '?' + qs.join('&') : '')); }
    });
    // Los pines del mapa siguen a la lista: lo que no se muestra (fuera del
    // radio o filtrado) tampoco se pinta.
    if(mapa) marcadores.concat(pinesDesc).forEach(function(m){ if(!m._card) return; var on = visible(m._card);
      if(on && !mapa.hasLayer(m)) m.addTo(mapa); else if(!on && mapa.hasLayer(m)) m.remove(); });
    var grupos = Array.prototype.filter.call(document.querySelectorAll('.grupo-pais, .grupo-aca'), function(g){
      var vis = Array.prototype.some.call(g.querySelectorAll('.lst'), visible);
      g.style.display = vis ? '' : 'none'; return vis;
    });
    // Con un solo país a la vista el título del grupo sobra (lo dice la franja de ubicación).
    var paises = grupos.filter(function(g){ return g.classList.contains('grupo-pais'); });
    document.querySelectorAll('.grupo-pais').forEach(function(g){ g.classList.toggle('unico', paises.length === 1); });
    var sd = $('descubiertas'), nd = 0; if(sd){ var ls = sd.querySelectorAll('.lst:not(.esq)');   // los esqueletos de carga no son resultados
      // Solo las más cercanas (`descMax`); el resto con "Ver más" (con búsqueda por nombre, todas).
      var visD = Array.prototype.filter.call(ls, visible); nd = visD.length;
      if(ls.length) sd.style.display = nd ? '' : 'none';
      var abiertoD = descAbierto || !!filtro.q, topeD = descMax();
      visD.forEach(function(c, i){ c.classList.toggle('desc-extra', !abiertoD && i >= topeD); });
      var bm = $('descMas'), restoD = visD.length - topeD;
      if(bm){ bm.style.display = (!abiertoD && restoD > 0) ? '' : 'none';
        if(restoD > 0) $('btnDescMas').textContent = 'Ver ' + restoD + ' cancha' + (restoD === 1 ? '' : 's') + ' más'; } }
    // Paginación progresiva: PAG tarjetas por bloque y "Mostrar más canchas"; con una búsqueda o un
    // filtro activo se muestran todas las coincidencias.
    var todo = !!(filtro.q || filtro.hora || filtro.cerca || nFiltros(fil));
    document.querySelectorAll('.grupo-pais, .grupo-aca').forEach(function(g){
      var grid = g.querySelector('.lst-grid'); if(!grid) return;
      var vis = Array.prototype.filter.call(grid.children, function(c){ return c.style.display !== 'none'; });
      var lim = todo ? vis.length : (g._lim || PAG), resto = vis.length - lim;
      Array.prototype.forEach.call(grid.children, function(c){ c.classList.remove('pag-extra'); });
      vis.forEach(function(c, i){ c.classList.toggle('pag-extra', i >= lim); });
      var pm = g.querySelector('.pag-mas');
      if(resto > 0){
        if(!pm){ pm = document.createElement('div'); pm.className = 'pag-mas'; pm.innerHTML = '<button type="button" class="btn sec"></button>'; g.appendChild(pm);
          pm.firstChild.addEventListener('click', function(){ g._lim = (g._lim || PAG) + PAG; aplicar(); }); }
        pm.style.display = ''; pm.firstChild.textContent = 'Mostrar más ' + (g.classList.contains('grupo-aca') ? 'academias' : 'canchas') + ' (' + resto + ' restante' + (resto === 1 ? '' : 's') + ')';
      } else if(pm){ pm.style.display = 'none'; }
    });
    var nr = publicados().filter(visible).length, esAca = C.dep === 'academias';
    var rc = $('resCuenta'); if(rc){
      rc.textContent = nr ? (nr + ' ' + (esAca ? 'academia' : 'local') + (nr === 1 ? '' : (esAca ? 's' : 'es'))) : '';
      rc.parentNode.classList.toggle('vacia', nr === 0); }
    var so = document.querySelector('.expl-orden'); if(so) so.classList.toggle('vacia', nr <= 1);
    $('expl').classList.toggle('sin-nada', !nr && !nd);   // nada que ubicar: sin botón de mapa
    pintarAviso(nr, nd);
  }
  // Sin locales publicados con lo elegido: explica el motivo y ofrece la salida. Con canchas
  // descubiertas debajo es UNA línea; sin ningún resultado, una tarjeta centrada (`vacio-total`).
  function pintarAviso(nr, nd){
    var v = $('vacio'); if(!v) return;
    var sd = $('descubiertas'), cargando = !nd && !!sd && !!sd.querySelector('.esq');   // aún no se sabe si hay algo
    if(nr || cargando || (filtro.q && nd)){ v.style.display = 'none'; return; }
    var esAca = C.dep === 'academias', acciones = [], txt, tit, sub;
    var cosas = esAca ? 'academias' : 'canchas' + (C.depNombre ? ' de ' + C.depNombre : ''), aKm = conRadio() ? ' a ' + radio + ' km de ti' : '';
    var pubs = publicados(), sinPub = !pubs.length;   // sinPub: nadie publicó este deporte, a ninguna distancia
    if(sinPub && !filtro.q){
      tit = aKm ? 'No encontramos ' + cosas + aKm : 'Todavía no hay ' + cosas + ' con reserva en línea';
      sub = (aKm ? 'Todavía no hay locales' + (C.depNombre ? ' de ' + C.depNombre : '') + ' con reserva en línea. ' : '') + '¿Tienes una cancha? Publícala gratis.';
      txt = 'Todavía no hay ' + cosas + ' con reserva en línea.';
    } else if(filtro.hora){
      tit = 'Ninguna cancha' + (C.depNombre ? ' de ' + C.depNombre : '') + (filtro.cerca ? ' cerca de ti' : '') + ' tiene turno libre ' + (filtro.fecha ? etiquetaFecha(filtro.fecha).toLowerCase() + ' ' : '') + 'a las ' + filtro.hora;
      sub = 'Prueba con otra hora u otro día.'; txt = tit + '. ' + sub;
    } else if(filtro.q){
      if(!esAca && C.lugares && busqGoogle[filtro.q] === 'pendiente'){ tit = 'Buscando “' + filtro.q + '” también en Google Maps…'; sub = 'Un momento, por favor.'; txt = tit; }
      else { tit = esAca ? 'No encontramos academias con “' + filtro.q + '”' : 'No encontramos “' + filtro.q + '” en ⟦MARCA⟧' + (C.lugares ? ' ni en Google Maps' : '');
        sub = 'Prueba con otro nombre o zona.'; txt = tit + '. ' + sub; }
    } else if(nFiltros(fil)){
      tit = 'Ningún local cumple los filtros que elegiste' + aKm; txt = tit + '.';
      sub = aKm ? 'Quita algún filtro o busca a más distancia.' : 'Quita algún filtro para ver más canchas.';
    } else if(conRadio()){
      txt = (esAca ? 'Aún no hay academias a ' : 'Aún no hay canchas con reserva instantánea a ') + radio + ' km de ti.';
      tit = 'No encontramos ' + cosas + aKm; sub = 'Explora otras ' + (esAca ? 'academias' : 'canchas') + ' disponibles en ⟦MARCA⟧.';
      if(pubs.some(function(c){ return c.dataset.d && parseFloat(c.dataset.d) <= 30; })){ acciones.push(['ampliar', 'Ampliar a 30 km']);
        sub = 'Prueba ampliando la distancia o explora otras ' + (esAca ? 'academias' : 'canchas') + ' disponibles.'; }
    } else { tit = 'No hay ' + (esAca ? 'academias' : 'canchas libres') + ' con esa búsqueda'; sub = 'Prueba con otra zona' + (esAca ? '.' : ', día u hora.'); txt = tit + '. ' + sub; }
    if(nFiltros(fil)) acciones.push(['filtros', 'Quitar filtros']);
    if(conRadio() && !sinPub) acciones.push(['todas', esAca ? 'Ver todas las academias' : 'Ver todas las canchas verificadas']);
    if(!nd && (filtro.q || filtro.hora)) acciones.push(['limpiar', 'Limpiar búsqueda']);
    v.classList.toggle('vacio-total', !nd);
    var h;
    if(nd) h = '<span class="tx">' + esc(txt) + '</span>' + acciones.map(function(a){ return '<button type="button" data-av="' + a[0] + '">' + a[1] + '</button>'; }).join('');
    else {
      var bs = acciones.map(function(a, i){ return '<button type="button" class="btn' + (i ? ' sec' : '') + '" data-av="' + a[0] + '">' + a[1] + '</button>'; });
      if(sinPub && !esAca) bs.push('<a class="btn' + (bs.length ? ' sec' : '') + '" href="/anfitrion/nueva">Publicar mi cancha</a>');
      if(C.depNombre) bs.push('<a class="btn sec" href="/canchas">Ver todos los deportes</a>');
      h = '<div class="vacio-radar" aria-hidden="true">' + ((!filtro.q && pcgIcono(C.dep, 28)) || pcgIcono('lupa', 28)) + '</div><h3>' + esc(tit) + '</h3><p>' + esc(sub) + '</p>' + (bs.length ? '<div class="vacio-acc">' + bs.join('') + '</div>' : '');
    }
    if(v._h !== h){ v._h = h; v.innerHTML = h; }   // sin repintar lo mismo: no reinicia la animación ni el lector de pantalla
    v.style.display = '';
  }
  if($('vacio')) $('vacio').addEventListener('click', function(ev){
    var b = ev.target.closest('[data-av]'); if(!b) return;
    if(b.dataset.av === 'ampliar') cambiarRadio(30);
    else if(b.dataset.av === 'todas') cambiarRadio(0);
    else if(b.dataset.av === 'limpiar') limpiarBusqueda();
    else { fil = filVacio(); pintarBadge(); aplicar(); }
  });
  // Deporte: lo filtra el SERVIDOR (?deporte=), las pestañas son enlaces normales (SEO, sin JS).
  var sQ = $('sQ'), sF = $('sF'), sH = $('sH');
  if(sQ) sQ.addEventListener('input', function(){ pend.cerca = false; pend.q = sQ.value.trim().toLowerCase(); });
  // ── fecha + hora: calendario y panel de horas ──
  var DIAS = ['Dom','Lun','Mar','Mié','Jue','Vie','Sáb'], MESES = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
  var MESES_L = ['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre'];
  function iso(d){ return d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0'); }
  function deIso(s){ var p = s.split('-'); return new Date(parseInt(p[0]), parseInt(p[1])-1, parseInt(p[2])); }
  var hoy = new Date(); hoy.setHours(0,0,0,0); var hoyIso = iso(hoy);
  var maxD = new Date(hoy); maxD.setDate(maxD.getDate() + (C.diasAdelante || 30)); var maxIso = iso(maxD);
  var calBase = new Date(hoy.getFullYear(), hoy.getMonth(), 1), libres = {}, modoLibre = false;
  function etiquetaFecha(s){ if(!s) return ''; if(s === hoyIso) return 'Hoy'; var d = deIso(s); var m = new Date(hoy); m.setDate(m.getDate()+1); if(s === iso(m)) return 'Mañana'; return DIAS[d.getDay()] + ' ' + d.getDate() + ' ' + MESES[d.getMonth()]; }
  function hm(t){ if(!t) return null; var p = t.split(':'); return parseInt(p[0]) * 60 + parseInt(p[1]); }
  function abiertaA(c, hora){
    var ap = hm(c.dataset.ap || '07:00'), ci = hm(c.dataset.ci || '23:00'), h = hm(hora); if(h == null) return true;
    if(ci <= ap) ci += 1440; if(h < ap && ci >= 1440) h += 1440;
    return ap <= h && h <= ci; // el último turno EMPIEZA a la hora de cierre (cierra 23:00 → 23:00–00:00)
  }
  function mesHtml(y, m){
    var primero = new Date(y, m, 1), n = new Date(y, m+1, 0).getDate(), off = (primero.getDay() + 6) % 7;
    var h = '<div class="cal-mes"><div class="cal-tit">' + MESES_L[m] + ' ' + y + '</div><div class="cal-grid">';
    ['L','Ma','Mi','J','V','S','D'].forEach(function(d){ h += '<span class="cal-dn">' + d + '</span>'; });
    for(var i = 0; i < off; i++) h += '<span></span>';
    for(var d = 1; d <= n; d++){ var s = iso(new Date(y, m, d)); var off2 = s < hoyIso || s > maxIso;
      h += '<button type="button" class="cal-d' + (off2 ? ' off' : '') + (s === pend.fecha ? ' sel' : '') + (s === hoyIso ? ' hoy' : '') + '" data-f="' + s + '"' + (off2 ? ' disabled' : '') + '>' + d + '</button>'; }
    return h + '</div></div>';
  }
  function pintarCal(){
    var box = $('calMeses'); if(!box) return;
    var y = calBase.getFullYear(), m = calBase.getMonth();
    var dos = window.innerWidth > 900;
    box.innerHTML = mesHtml(y, m) + (dos ? mesHtml(y + (m === 11 ? 1 : 0), (m + 1) % 12) : '');
    var ant = document.querySelector('#panCuando .cal-ant'), sig = document.querySelector('#panCuando .cal-sig');
    if(ant) ant.disabled = calBase <= new Date(hoy.getFullYear(), hoy.getMonth(), 1);
    if(sig) sig.disabled = new Date(y, m + (dos ? 2 : 1), 1) > maxD;
    var at = $('calAtajos'); if(at && !at.children.length){
      var man = new Date(hoy); man.setDate(man.getDate()+1);
      var sab = new Date(hoy); sab.setDate(sab.getDate() + ((6 - sab.getDay() + 7) % 7 || 7));
      var dom = new Date(hoy); dom.setDate(dom.getDate() + ((7 - dom.getDay()) % 7 || 7));
      at.innerHTML = [['Hoy', hoyIso], ['Mañana', iso(man)], ['Sábado ' + sab.getDate(), iso(sab)], ['Domingo ' + dom.getDate(), iso(dom)]]
        .map(function(x){ return '<button type="button" class="chip" data-f="' + x[1] + '">' + x[0] + '</button>'; }).join('');
    }
    document.querySelectorAll('#calAtajos .chip').forEach(function(b){ b.classList.toggle('sel', b.dataset.f === pend.fecha); });
    document.querySelectorAll('#panCuando .cal-modo button').forEach(function(b){ b.classList.toggle('on', (b.dataset.modo === 'libre') === modoLibre); });
  }
  function ponerFecha(f, abrirHora){
    pend.fecha = f || ''; modoLibre = !pend.fecha; if(sF){ sF.value = etiquetaFecha(pend.fecha); sF.dataset.iso = pend.fecha; }
    pintarCal();
    // Si la hora elegida ya pasó para HOY, se descarta (no se alquila en el pasado).
    if(pend.hora && horaPasada(pend.hora)) ponerHora('', true);
    if(abrirHora){ abrirPanel('panHora'); } else { abrirPanel(null); }
  }
  function horaPasada(h){
    // Con "Hoy" solo valen los turnos que EMPIEZAN después de este momento (misma regla que la ficha).
    if(pend.fecha !== hoyIso) return false;
    var n = new Date(); return hm(h) <= n.getHours() * 60 + n.getMinutes();
  }
  function pintarHoras(){
    var grupos = document.querySelectorAll('#panHora .hgrupo'), todas = true;
    grupos.forEach(function(g){
      var alguna = false;
      g.querySelectorAll('.hchip').forEach(function(b){
        var pasada = horaPasada(b.dataset.hora);
        // Solo se ofrecen horas en las que ALGUNA cancha de la lista tiene turno (una que cierra 23:00 termina su último turno a las 23:00).
        var sinTurno = !pasada && !cards().some(function(c){ return abiertaA(c, b.dataset.hora); });
        var off = pasada || sinTurno;
        b.classList.toggle('off', off); b.disabled = off; b.title = pasada ? 'Esta hora ya pasó' : (sinTurno ? 'Ninguna cancha tiene turno a esta hora' : '');
        b.classList.toggle('sel', !off && b.dataset.hora === pend.hora); if(!off) alguna = true; });
      g.classList.toggle('off', !alguna); if(alguna) todas = false;
    });
    var av = $('horaAviso'); if(av){
      av.style.display = todas ? '' : 'none';
      if(todas){
        // Explica el motivo real: ¿ya pasaron todas las horas, o las canchas cierran antes de las horas que quedan?
        var cierres = cards().map(function(c){ var ci = hm(c.dataset.ci || '23:00'), ap = hm(c.dataset.ap || '07:00'); return ci <= ap ? ci + 1440 : ci; });
        var cierreMax = cierres.length ? Math.max.apply(null, cierres) : 0;
        var txtCierre = function(m){ m = m % 1440; return (m < 600 ? '0' : '') + Math.floor(m / 60) + ':' + (m % 60 < 10 ? '0' : '') + (m % 60); };
        av.textContent = pend.fecha === hoyIso && cierreMax
          ? 'El último turno de hoy en estas canchas empieza a las ' + txtCierre(cierreMax) + ' y ya pasó. Elige otro día en “Cuándo”.'
          : (pend.fecha === hoyIso ? 'Hoy ya no quedan turnos por delante. Elige otro día en “Cuándo”.' : 'Ninguna cancha de la lista tiene turnos a estas horas.');
      } }
  }
  function ponerHora(h, sinCerrar){
    pend.hora = h || ''; if(sH){ sH.value = pend.hora; sH.dataset.hora = pend.hora; }
    pintarHoras();
    if(!sinCerrar) abrirPanel(null);
  }
  function consultarLibres(){
    // Con fecha + hora, el servidor dice qué canchas tienen un turno LIBRE que cubra esa hora.
    if(!filtro.fecha || !filtro.hora) return;
    var k = filtro.fecha + '|' + filtro.hora; if(libres[k]) return;
    var gr = $('grupos'), fin = function(){ if(gr){ gr.classList.remove('cargando'); gr.removeAttribute('aria-busy'); } };
    if(gr){ gr.classList.add('cargando'); gr.setAttribute('aria-busy', 'true'); }   // pulso suave mientras responde
    fetch('/web/libres?fecha=' + filtro.fecha + '&hora=' + filtro.hora).then(function(r){ return r.json(); })
      .then(function(j){ fin(); if(j && j.ok){ libres[k] = j.libres || {}; aplicar(); } }).catch(fin);
  }
  var paneles = ['sugDonde', 'panCuando', 'panHora'];
  function abrirPanel(id){ paneles.forEach(function(p){ var el = $(p); if(el) el.classList.toggle('open', p === id); }); if(id === 'panCuando') pintarCal(); if(id === 'panHora') pintarHoras(); }
  document.addEventListener('click', function(ev){
    // Un clic fuera del buscador cierra los desplegables (si el nodo clicado ya
    // se repintó —día del calendario— no cuenta como "fuera").
    if(!ev.target.isConnected) return;
    if(!ev.target.closest('.busq')) abrirPanel(null);
  });
  if(sF){ sF.addEventListener('click', function(){ abrirPanel('panCuando'); }); sF.addEventListener('focus', function(){ abrirPanel('panCuando'); }); }
  if(sH){ sH.addEventListener('click', function(){ abrirPanel('panHora'); }); sH.addEventListener('focus', function(){ abrirPanel('panHora'); }); }
  var pc = $('panCuando');
  if(pc){
    pc.addEventListener('click', function(ev){
      var d = ev.target.closest('.cal-d'); if(d && !d.disabled){ ponerFecha(d.dataset.f, true); return; }
      var a = ev.target.closest('#calAtajos .chip'); if(a){ ponerFecha(a.dataset.f, true); return; }
      if(ev.target.closest('.cal-ant')){ calBase = new Date(calBase.getFullYear(), calBase.getMonth() - 1, 1); pintarCal(); return; }
      if(ev.target.closest('.cal-sig')){ calBase = new Date(calBase.getFullYear(), calBase.getMonth() + 1, 1); pintarCal(); return; }
      var mo = ev.target.closest('.cal-modo button'); if(mo){ if(mo.dataset.modo === 'libre') ponerFecha('', false); else { modoLibre = false; pintarCal(); } }
    });
    window.addEventListener('resize', function(){ if(pc.classList.contains('open')) pintarCal(); });
  }
  var ph = $('panHora');
  if(ph) ph.addEventListener('click', function(ev){ var b = ev.target.closest('[data-hora]'); if(b && !b.disabled) ponerHora(b.dataset.hora); });
  // Fecha/hora que vienen en la URL (?fecha=&hora=) arrancan seleccionadas.
  if(C.fecha && C.fecha >= hoyIso && C.fecha <= maxIso){ filtro.fecha = pend.fecha = C.fecha; if(sF){ sF.value = etiquetaFecha(C.fecha); sF.dataset.iso = C.fecha; } }
  if(C.hora && !horaPasada(C.hora)){ filtro.hora = pend.hora = C.hora; if(sH){ sH.value = C.hora; sH.dataset.hora = C.hora; } consultarLibres(); }
  // Celular: el buscador es UNA pastilla que despliega los tres campos.
  var exp = $('busqExp'), bMov = $('busqMov');
  function abrirBuscador(on){ if(!exp || !bMov) return; exp.classList.toggle('abierto', on); bMov.setAttribute('aria-expanded', on ? 'true' : 'false'); if(!on) abrirPanel(null); }
  if(bMov) bMov.addEventListener('click', function(){ abrirBuscador(!exp.classList.contains('abierto')); });
  function pintarResumenBusq(){
    var r = $('resBusq'); if(!r) return;
    var partes = []; if(filtro.cerca) partes.push('Cerca de ti'); if(filtro.q) partes.push('“' + filtro.q + '”'); if(filtro.fecha) partes.push(etiquetaFecha(filtro.fecha)); if(filtro.hora) partes.push(filtro.hora);
    if(bMov) bMov.querySelector('span').textContent = partes.length ? partes.join(' · ') : bMov.dataset.vacio;
    r.innerHTML = partes.length ? 'Buscando: <b>' + esc(partes.join(' · ')) + '</b> <button type="button" id="btnLimpiar">Limpiar</button>' : '';
    var bl = $('btnLimpiar'); if(bl) bl.addEventListener('click', limpiarBusqueda);
  }
  function limpiarBusqueda(){ pend = {q: '', fecha: '', hora: '', cerca: false}; if(sQ) sQ.value = ''; ponerFecha('', false); ponerHora('', true); buscar(); }
  // ── desplegable bajo "Dónde": búsquedas recientes (este navegador) + zonas sugeridas ──
  var sug = $('sugDonde'), recientes = [];
  try { recientes = JSON.parse(localStorage.getItem('pcg_busq') || '[]') || []; } catch(e){}
  function pintarRecientes(){
    var box = $('sugRecientes'), lst = $('sugRecientesLista'); if(!box || !lst) return;
    lst.innerHTML = recientes.map(function(q){ return '<button type="button" class="it" data-zona="' + esc(q) + '"><span class="ic">' + pcgIcono('reloj', 20) + '</span><div><b>' + esc(q) + '</b><small>Búsqueda reciente</small></div></button>'; }).join('');
    box.style.display = recientes.length ? '' : 'none';
  }
  function recordar(q){
    q = (q || '').trim(); if(!q) return;
    recientes = [q].concat(recientes.filter(function(x){ return x.toLowerCase() !== q.toLowerCase(); })).slice(0, 5);
    try { localStorage.setItem('pcg_busq', JSON.stringify(recientes)); } catch(e){}
    pintarRecientes();
  }
  function abrirSug(on){ abrirPanel(on ? 'sugDonde' : null); }
  if(sQ && sug){
    sQ.addEventListener('focus', function(){ pintarRecientes(); abrirSug(true); });
    sQ.addEventListener('click', function(){ pintarRecientes(); abrirSug(true); });
    sQ.addEventListener('keydown', function(ev){ if(ev.key === 'Enter'){ ev.preventDefault(); buscar(); } });
    sug.addEventListener('click', function(ev){
      var it = ev.target.closest('.it'); if(!it) return;
      if(it.dataset.cerca){ pend.cerca = true; pend.q = ''; sQ.value = 'Cerca de ti'; abrirPanel('panCuando'); return; }
      sQ.value = it.dataset.zona || ''; pend.q = sQ.value.trim().toLowerCase(); abrirPanel('panCuando');
    });
  }
  function buscar(){
    // Aquí recién se APLICA lo elegido (zona, fecha, hora).
    abrirPanel(null);
    if(sQ && !pend.cerca){ pend.q = sQ.value.trim().toLowerCase(); recordar(sQ.value); }
    if(pend.hora && horaPasada(pend.hora)) ponerHora('', true);
    filtro.q = pend.cerca ? '' : pend.q; filtro.cerca = pend.cerca; filtro.fecha = pend.fecha; filtro.hora = pend.hora;
    if(filtro.cerca){ if(yo) ordenar(); else ubicar(true); }
    if(filtro.q) buscarEnGoogle(filtro.q);
    consultarLibres(); aplicar(); pintarResumenBusq(); abrirBuscador(false);
    var g = $('grupos'); if(g) g.scrollIntoView({behavior: 'smooth', block: 'start'});
  }
  var bF = $('btnBuscar'); if(bF) bF.addEventListener('click', buscar);
  // ── buscar por NOMBRE también en Google Maps (caso "Campo deportivo Edu Jr.") ──
  // Lo escrito en "Dónde" no solo filtra las tarjetas cargadas: se busca en
  // Google (`/web/lugares`, la misma búsqueda de "Pon tu cancha") y los locales
  // que la heurística reconoce como cancha entran a "Más canchas cerca de ti"
  // como descubiertas (ficha /lugar, Cómo llegar, ¿Es tuya? Reclámala).
  var busqGoogle = {};
  function buscarEnGoogle(q){
    if(!C.lugares || C.dep === 'academias' || !q || q.length < 3 || busqGoogle[q]) return;
    busqGoogle[q] = 'pendiente';
    var ref = yo || (mapa ? mapa.getCenter() : {lat: C.centro[0], lng: C.centro[1]});
    fetch('/web/lugares?q=' + encodeURIComponent(q) + '&lat=' + ref.lat + '&lng=' + ref.lng).then(function(r){ return r.json(); })
      .then(function(j){
        busqGoogle[q] = 'listo';
        var lst = (j.lugares || []).filter(function(l){ return l.deporte && (!C.dep || l.deporte === C.dep); });
        lst.forEach(function(l){ l.q = q; if(!l.fotos) l.fotos = []; });
        if(lst.length) pintarDescubiertas(lst); else aplicar();
      })
      .catch(function(){ busqGoogle[q] = 'listo'; aplicar(); });
  }
  // ── Filtros (modal): amenidades, tipo, precio, superficie, duración ──
  function filVacio(){ return {am: {}, sup: '', dur: 0, min: 0, max: 0}; }
  var fil = filVacio(), filTmp = null, precioMon = '', pRango = [0, 0];
  var modal = $('modalFiltros'), bFil = $('btnFiltros');
  function copiaFil(f){ return {am: Object.assign({}, f.am), sup: f.sup, dur: f.dur, min: f.min, max: f.max}; }
  function pasaFil(c, f){
    for(var a in f.am){ if(f.am[a] && (' ' + (c.dataset.am || '') + ' ').indexOf(' ' + a + ' ') < 0) return false; }
    if(f.sup && (' ' + (c.dataset.sup || '') + ' ').indexOf(' ' + f.sup + ' ') < 0) return false;
    if(f.dur && (' ' + (c.dataset.pasos || c.dataset.paso || '60') + ' ').indexOf(' ' + f.dur + ' ') < 0) return false;
    if((f.min || f.max) && c.dataset.mon === precioMon){ var p = parseFloat(c.dataset.pnum || '0'); if(f.min && p < f.min) return false; if(f.max && p > f.max) return false; }
    return true;
  }
  function nFiltros(f){ var n = 0; for(var a in f.am){ if(f.am[a]) n++; } if(f.sup) n++; if(f.dur) n++; if(f.min || f.max) n++; return n; }
  function pintarBadge(){ var b = $('nFiltros'); if(!b) return; var n = nFiltros(fil); b.textContent = n; b.style.display = n ? '' : 'none'; if(bFil) bFil.classList.toggle('on', n > 0); }
  function cuentaModal(){
    // Mismo conteo que la franja de resultados: locales publicados (las descubiertas no tienen filtros).
    var n = publicados().filter(function(c){ return pasaBase(c) && pasaFil(c, filTmp); }).length;
    var m = $('mostrarFiltros'); if(m) m.textContent = n ? 'Mostrar ' + n + (n === 1 ? ' local' : ' locales') : (nFiltros(filTmp) ? 'Sin locales con estos filtros' : 'Mostrar resultados');
  }
  function pintarModal(){
    document.querySelectorAll('#modalFiltros .tile, #modalFiltros .fam').forEach(function(b){ b.classList.toggle('sel', !!filTmp.am[b.dataset.am]); });
    document.querySelectorAll('#modalFiltros .fsup').forEach(function(b){ b.classList.toggle('sel', b.dataset.sup === filTmp.sup); });
    document.querySelectorAll('#modalFiltros .fdur').forEach(function(b){ b.classList.toggle('sel', parseInt(b.dataset.dur) === filTmp.dur); });
    var rMin = $('rMin'), rMax = $('rMax'), pMin = $('pMin'), pMax = $('pMax');
    if(rMin){ rMin.value = filTmp.min || pRango[0]; rMax.value = filTmp.max || pRango[1]; pMin.value = filTmp.min || pRango[0]; pMax.value = filTmp.max || pRango[1]; pintarHisto(); }
    cuentaModal();
  }
  function pintarHisto(){
    var h = $('histo'); if(!h) return;
    var vals = cards().filter(function(c){ return c.dataset.mon === precioMon && c.dataset.pnum; }).map(function(c){ return parseFloat(c.dataset.pnum); });
    var lo = pRango[0], hi = pRango[1], nb = 24, bins = []; for(var i = 0; i < nb; i++) bins.push(0);
    vals.forEach(function(v){ var i = hi > lo ? Math.min(nb - 1, Math.floor((v - lo) / (hi - lo) * nb)) : 0; bins[i]++; });
    var mx = Math.max.apply(null, bins.concat([1])), a = parseFloat($('rMin').value), b = parseFloat($('rMax').value);
    h.innerHTML = bins.map(function(n, i){ var v = lo + (i + .5) / nb * (hi - lo); return '<i style="height:' + Math.max(5, Math.round(n / mx * 100)) + '%" class="' + (v >= a && v <= b ? 'on' : '') + '"></i>'; }).join('');
    var mm = $('monMin'), mM = $('monMax'); if(mm) mm.textContent = precioMon; if(mM) mM.textContent = precioMon;
    var ps = $('precioSub'); if(ps) ps.textContent = 'Precio por hora en ' + precioMon + (vals.length ? ' · ' + vals.length + (vals.length === 1 ? ' local' : ' locales') : '');
  }
  function abrirModal(on){
    if(!modal) return;
    if(on){
      var cs = cards().filter(function(c){ return c.dataset.pnum; });
      var pais = yo ? pcgPaisDe(yo.lat, yo.lng) : null;
      var grupo = pais ? document.querySelector('.grupo-pais[data-pais="' + pais + '"] .lst[data-mon]') : null;
      precioMon = (grupo || cs[0] || {dataset: {}}).dataset.mon || 'S/';
      var vals = cs.filter(function(c){ return c.dataset.mon === precioMon; }).map(function(c){ return parseFloat(c.dataset.pnum); });
      pRango = vals.length ? [Math.floor(Math.min.apply(null, vals)), Math.ceil(Math.max.apply(null, vals))] : [0, 0];
      if($('secPrecio')) $('secPrecio').style.display = pRango[1] > pRango[0] ? '' : 'none';   // sin rango no hay nada que elegir
      ['rMin', 'rMax'].forEach(function(id){ var r = $(id); if(r){ r.min = pRango[0]; r.max = pRango[1]; } });
      filTmp = copiaFil(fil); pintarModal();
    }
    modal.classList.toggle('open', on); document.body.classList.toggle('sin-scroll', on);
  }
  if(bFil) bFil.addEventListener('click', function(){ abrirModal(true); });
  if(modal){
    $('cerrarFiltros').addEventListener('click', function(){ abrirModal(false); });
    modal.addEventListener('click', function(ev){ if(ev.target === modal) abrirModal(false); });
    document.addEventListener('keydown', function(ev){ if(ev.key === 'Escape' && modal.classList.contains('open')) abrirModal(false); });
    modal.addEventListener('click', function(ev){
      var t = ev.target.closest('.tile, .fam'); if(t){ filTmp.am[t.dataset.am] = !filTmp.am[t.dataset.am]; pintarModal(); return; }
      var su = ev.target.closest('.fsup'); if(su){ filTmp.sup = filTmp.sup === su.dataset.sup ? '' : su.dataset.sup; pintarModal(); return; }
      var du = ev.target.closest('.fdur'); if(du){ var d = parseInt(du.dataset.dur); filTmp.dur = filTmp.dur === d ? 0 : d; pintarModal(); return; }
    });
    function leerRango(desdeCaja){
      var rMin = $('rMin'), rMax = $('rMax'), pMin = $('pMin'), pMax = $('pMax');
      var a = parseFloat(desdeCaja ? pMin.value : rMin.value), b = parseFloat(desdeCaja ? pMax.value : rMax.value);
      if(isNaN(a)) a = pRango[0]; if(isNaN(b)) b = pRango[1];
      a = Math.max(pRango[0], Math.min(a, pRango[1])); b = Math.max(pRango[0], Math.min(b, pRango[1]));
      if(a > b){ if(desdeCaja) b = a; else a = b; }
      rMin.value = a; rMax.value = b; pMin.value = a; pMax.value = b;
      filTmp.min = a > pRango[0] ? a : 0; filTmp.max = b < pRango[1] ? b : 0;
      pintarHisto(); cuentaModal();
    }
    ['rMin', 'rMax'].forEach(function(id){ var r = $(id); if(r) r.addEventListener('input', function(){ leerRango(false); }); });
    ['pMin', 'pMax'].forEach(function(id){ var r = $(id); if(r) r.addEventListener('change', function(){ leerRango(true); }); });
    $('limpiarFiltros').addEventListener('click', function(){ filTmp = filVacio(); pintarModal(); });
    $('mostrarFiltros').addEventListener('click', function(){ fil = copiaFil(filTmp); pintarBadge(); aplicar(); abrirModal(false); var g = $('grupos'); if(g) g.scrollIntoView({behavior: 'smooth', block: 'start'}); });
  }
  // ── cercanía ──
  function ordenar(){
    if(!yo) return;
    var pais = pcgPaisDe(yo.lat, yo.lng);
    // Academias ocultas en los países que la torre no habilitó (BO/EC hoy).
    if(C.acadPaises && C.acadPaises.indexOf(pais) < 0){
      document.querySelectorAll('.cat[data-dep="academias"]').forEach(function(x){ x.style.display = 'none'; });
      var ga = $('academias'); if(ga) ga.remove();
    }
    cards().forEach(function(c){ var d = km(yo.lat, yo.lng, parseFloat(c.dataset.lat), parseFloat(c.dataset.lng)); c.dataset.d = d;
      var el = c.querySelector('.dist'); if(el) el.textContent = 'a ' + fmtKm(d); });
    reordenar();
    var ta = document.querySelector('.grupo-aca .cerca'); if(ta) ta.textContent = '· las más cercanas a ti primero';
    var propio = document.querySelector('.grupo-pais[data-pais="' + pais + '"]');
    if(propio && propio.parentNode){ propio.parentNode.insertBefore(propio, $('grupos').firstChild); var t = propio.querySelector('.cerca'); if(t) t.textContent = '· las más cercanas a ti primero'; }
    pintarRadio();
    aplicar();
    var bu = $('btnUbic'); if(bu) bu.style.display = 'none';
    descubrir(yo.lat, yo.lng);
    if(mapa){ if(miPin) miPin.remove(); miPin = pinYo();
      ajustarMapa(); }
  }
  function pintarRadio(){
    var u = $('ubicTxt'); if(!u || !yo) return;
    u.innerHTML = '<span class="pal">' + (C.dep === 'academias' ? 'Academias' : 'Canchas') + ' a</span> <select id="selRadio" aria-label="Distancia máxima">' +
      RADIOS.concat(0).map(function(r){ return '<option value="' + r + '"' + (r === (verTodo ? 0 : radio) ? ' selected' : '') + '>' + (r ? r + ' km' : 'cualquier distancia') + '</option>'; }).join('') + '</select> <span class="pal">de ti</span>';
    $('selRadio').addEventListener('change', function(){ cambiarRadio(parseInt(this.value, 10) || 0); });
  }
  // km = 5…30 (se recuerda) · 0 = cualquier distancia (solo esta visita).
  function cambiarRadio(km){
    verTodo = !km;
    if(km){ radio = km; try { localStorage.setItem('pcg_radio', String(km)); } catch(e){} }
    pintarRadio(); aplicar(); ajustarMapa();
    if(yo && km) descubrir(yo.lat, yo.lng);
  }
  function ajustarMapa(){
    if(!mapa || !yo) return;
    var ver = publicados().filter(visible);
    if(!ver.length) ver = Array.prototype.filter.call(document.querySelectorAll('#gridDesc .lst'), visible);
    var pts = ver.map(function(c){ return [parseFloat(c.dataset.lat), parseFloat(c.dataset.lng)]; }).filter(function(p){ return !isNaN(p[0]) && !isNaN(p[1]); });
    pts.push([yo.lat, yo.lng]); mapa.fitBounds(L.latLngBounds(pts).pad(0.2), {maxZoom: 14});
  }
  function ubicar(interactivo){
    var u = $('ubicTxt'), bu = $('btnUbic');
    if(!navigator.geolocation){ if(u) u.textContent = 'Tu navegador no permite ubicación. Busca por zona.'; return; }
    if(u) u.textContent = 'Buscando tu ubicación…';
    navigator.geolocation.getCurrentPosition(function(pos){
      yo = {lat: pos.coords.latitude, lng: pos.coords.longitude};
      try { localStorage.setItem('pcg_ubic', JSON.stringify(yo)); } catch(e){}
      ordenar();
    }, function(){
      if(u) u.textContent = interactivo ? 'No pudimos leer tu ubicación. Revisa el permiso del navegador o busca por zona.' : 'Permite tu ubicación para ver primero las canchas más cercanas.';
      if(bu) bu.style.display = '';
    }, {enableHighAccuracy: false, timeout: 8000, maximumAge: 300000});
  }
  // ── descubiertas (Google Places, como el APK) ──
  function tarjetaDesc(c){
    // Fotos: las que trae la Edge, o las que ya resolvió /web/foto antes de
    // este re-pintado (nunca se "esconde" una foto ya mostrada).
    var propias = c.fotos && c.fotos.length;
    var fs = propias ? c.fotos : (fotosConocidas[c.id] || []);
    var ms = propias ? (c.minis || []) : (minisConocidas[c.id] || []);
    if(fs.length){ fotosConocidas[c.id] = fs; minisConocidas[c.id] = ms; }
    // OpenStreetMap: nunca se pide foto a Google (placeholder del deporte) y
    // va la atribución de la licencia ODbL.
    var esOsm = c.fuente === 'osm';
    var foto = fs.length ? fs.slice(0, 3).map(function(u, i){ return fotoImg(u, ms[i]); }).join('') : '<div class="sinfoto"' + (esOsm ? '' : ' data-buscar="1"') + '>' + (pcgIcono(c.deporte, 44) || pcgIcono('todas', 44)) + '</div>';
    var extra = fs.length > 1 ? '<button class="flecha izq" aria-label="Anterior">‹</button><button class="flecha der" aria-label="Siguiente">›</button><div class="dots">' + fs.slice(0, 3).map(function(){ return '<i></i>'; }).join('') + '</div>' : '';
    var hrefLugar = '/lugar/' + encodeURIComponent(c.id) + '?nombre=' + encodeURIComponent(c.nombre) + '&direccion=' + encodeURIComponent(c.direccion) + '&lat=' + c.lat + '&lng=' + c.lng + '&deporte=' + encodeURIComponent(c.deporte);
    return '<a class="lst pend" href="' + hrefLugar + '" data-id="' + esc(c.id) + '" data-lat="' + c.lat + '" data-lng="' + c.lng + '" data-ok="0" data-deps="' + esc(c.deporte) + '" data-nombre="' + esc(c.nombre) + '" data-sub="' + esc(c.direccion) + '" data-precio="' + esc(c.deporte_nombre) + '" data-dep="' + esc(c.deporte) + '" data-t="' + esc((c.nombre + ' ' + c.direccion).toLowerCase()) + '" data-q="' + esc(c.q || '') + '"' + (yo && c.km != null ? ' data-d="' + c.km + '"' : '') + '>' +
      '<div class="foto"><div class="fotos">' + foto + '</div><span class="badge pend">Sin registrar</span>' + extra + '</div>' +
      '<div class="lb"><div class="l1"><b>' + esc(c.nombre) + '</b></div>' +
      (c.direccion ? '<div class="l2">' + esc(c.direccion) + '</div>' : '') +
      '<div class="l2">' + esc(c.deporte_nombre) + ' <span class="dist">' + (c.km != null ? 'a ' + fmtKm(c.km) : '') + '</span>' +
      (esOsm ? ' <span class="wa osm-atrib" data-wa="https://www.openstreetmap.org/copyright">© OpenStreetMap</span>' : '') + '</div>' +
      '<div class="l3 pills"><span class="app reclamar" data-id="' + esc(c.id) + '" data-nombre="' + esc(c.nombre) + '" data-dir="' + esc(c.direccion) + '" data-lat="' + c.lat + '" data-lng="' + c.lng + '" data-dep="' + esc(c.deporte) + '">⟪etiqueta⟫ ¿Es tuya? Reclámala</span>' +
      '<span class="app ir" data-lat="' + c.lat + '" data-lng="' + c.lng + '">⟪pin⟫ Cómo llegar</span></div></div></a>';
  }
  document.addEventListener('click', function(ev){ var g = ev.target.closest('.ir'); if(!g) return; ev.preventDefault(); ev.stopPropagation();
    window.open('https://www.google.com/maps/search/?api=1&query=' + g.dataset.lat + ',' + g.dataset.lng, '_blank'); });
  document.addEventListener('click', function(ev){ var g = ev.target.closest('.wa'); if(!g) return; ev.preventDefault(); ev.stopPropagation(); window.open(g.dataset.wa, '_blank', 'noopener'); });
  // "¿Es tuya? Reclámala": registro desde la web prellenado con el lugar de Google (mismo flujo que el app).
  document.addEventListener('click', function(ev){ var g = ev.target.closest('.reclamar'); if(!g) return; ev.preventDefault(); ev.stopPropagation();
    location.href = '/anfitrion/nueva?place=' + encodeURIComponent(g.dataset.id) + '&nombre=' + encodeURIComponent(g.dataset.nombre) + '&direccion=' + encodeURIComponent(g.dataset.dir) + '&lat=' + g.dataset.lat + '&lng=' + g.dataset.lng + '&deporte=' + encodeURIComponent(g.dataset.dep || ''); });
  // Las descubiertas se ACUMULAN por id entre búsquedas (cada celda que se
  // explora suma; la distancia se recalcula desde el usuario o el centro del mapa).
  var descAcum = {};
  var descAbierto = false;
  // Dos filas COMPLETAS según las columnas de la grilla (4 → 8, 3 → 6); en una o dos columnas, 6.
  function descMax(){ var g = $('gridDesc'), n = g ? getComputedStyle(g).gridTemplateColumns.split(' ').length : 3; return n > 3 ? n * 2 : 6; }
  document.addEventListener('click', function(ev){ if(!ev.target.closest('#btnDescMas')) return; descAbierto = true; aplicar(); });
  // Pin de una cancha descubierta: ícono del deporte + NOMBRE del local
  // (recortado por CSS; con el mapa alejado queda solo el ícono, así no se
  // enciman). El nombre completo va en el title y en el popup.
  function pinDesc(nombre, dep, deporte){
    var n = (nombre || '').trim() || deporte || 'Cancha';
    return '<span class="pin-precio pend pin-desc" title="' + esc(n) + '"><i>' + (pcgIcono(dep, 15) || pcgIcono('todas', 15)) + '</i><span class="nom">' + esc(n) + '</span></span>';
  }
  function zoomPines(){ var el = $('mapa'); if(el && mapa) el.classList.toggle('mapa-lejos', mapa.getZoom() < 14); }
  function pintarDescubiertas(lista){
    var sec = $('descubiertas'), grid = $('gridDesc');
    if(!sec || !grid) return;
    (lista || []).forEach(function(c){ var prev = descAcum[c.id]; if(prev && !(c.fotos && c.fotos.length) && prev.fotos && prev.fotos.length){ c.fotos = prev.fotos; c.minis = prev.minis; } descAcum[c.id] = c; });
    var ref = yo ? yo : (mapa ? {lat: mapa.getCenter().lat, lng: mapa.getCenter().lng} : null);
    lista = Object.keys(descAcum).map(function(k){ var c = descAcum[k]; if(ref) c.km = Math.round(km(ref.lat, ref.lng, c.lat, c.lng) * 100) / 100; return c; })
      .sort(function(a, b){ return (a.km == null ? 1e9 : a.km) - (b.km == null ? 1e9 : b.km); });
    if(!lista.length){ grid.innerHTML = ''; sec.style.display = 'none'; aplicar(); return; }   // fuera esqueletos: ya se sabe que no hay
    sec.style.display = '';
    grid.innerHTML = lista.map(tarjetaDesc).join('');
    resolverFotos();
    if(mapa && window.L){
      pinesDesc.forEach(function(m){ m.remove(); }); pinesDesc = [];
      var hijosDesc = grid.children;
      lista.forEach(function(c, i){
        var m = L.marker([c.lat, c.lng], {icon: L.divIcon({className: '', html: pinDesc(c.nombre, c.deporte, c.deporte_nombre), iconSize: null})}).addTo(mapa);
        m.bindPopup('<b>' + esc(c.nombre) + '</b><br>' + esc(c.direccion) + '<br><a class="btn sec" href="/lugar/' + encodeURIComponent(c.id) + '?nombre=' + encodeURIComponent(c.nombre) + '&direccion=' + encodeURIComponent(c.direccion) + '&lat=' + c.lat + '&lng=' + c.lng + '&deporte=' + encodeURIComponent(c.deporte) + '">Ver lugar</a>');
        m._card = hijosDesc[i]; pinesDesc.push(m);
      });
    }
    aplicar();
  }
  function zonaDe(lat, lng){ return lat.toFixed(2) + ',' + lng.toFixed(2); }
  var ESQUELETO = '<div class="lst esq" aria-hidden="true"><div class="foto"></div><div class="lb"><i></i><i></i></div></div>';
  function descubrir(lat, lng){
    if(C.dep === 'academias' || !$('descubiertas')) return;  // pestaña Academias: sin canchas de Google
    // Una consulta por zona; se repite solo si se AMPLÍA la distancia (suma OpenStreetMap: a Google se le pide lo mismo).
    var k = zonaDe(lat, lng); if((descubiertas[k] || 0) >= radio) return; descubiertas[k] = radio;
    var sec = $('descubiertas'); if(sec){ sec.style.display = ''; if(!Object.keys(descAcum).length) $('gridDesc').innerHTML = ESQUELETO + ESQUELETO + ESQUELETO + ESQUELETO; }
    var qd = '&deporte=' + encodeURIComponent(C.dep || '');
    // UNA sola llamada (antes había una 2.ª con fotos=1: el doble de Google).
    // Las fotos de cada tarjeta visible las trae /web/foto (guardadas 30 días).
    fetch('/web/descubrir?lat=' + lat + '&lng=' + lng + '&radio_m=' + radio * 1000 + qd).then(function(r){ return r.json(); })
      .then(function(j){ pintarDescubiertas(j.canchas || []); if(yo && lat === yo.lat && lng === yo.lng && !publicados().some(visible)) ajustarMapa(); })
      .catch(function(){ pintarDescubiertas([]); });   // sin red: quita los esqueletos y vuelve a contar
  }
  // ── mapa (se dibuja al mostrarlo; split view en escritorio, pantalla completa en móvil) ──
  // Leaflet (≈150 KB de unpkg) se pide RECIÉN al abrir el mapa: antes iba en
  // <head> y frenaba la portada aunque casi nadie abre el mapa.
  var leafletP = null;
  function cargarLeaflet(){
    if(window.L) return Promise.resolve();
    if(leafletP) return leafletP;
    leafletP = new Promise(function(res, rej){
      var n = 0, fin = function(){ if(++n === 2) res(); };
      var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = C.leaflet.css; l.integrity = C.leaflet.cssSri;
      l.crossOrigin = ''; l.onload = fin; l.onerror = fin; document.head.appendChild(l);
      var s = document.createElement('script'); s.src = C.leaflet.js; s.integrity = C.leaflet.jsSri; s.crossOrigin = '';
      s.onload = fin; s.onerror = function(){ leafletP = null; rej(); }; document.head.appendChild(s);
    });
    return leafletP;
  }
  // "Tu ubicación": punto compacto y SIEMPRE por debajo de los pines de precio (la pastilla "Tú" los tapaba).
  function pinYo(){
    return L.marker([yo.lat, yo.lng], {keyboard: false, zIndexOffset: -10000, icon: L.divIcon({className: '', iconSize: [22, 22], iconAnchor: [11, 11],
      html: '<span class="pin-precio yo" role="img" title="Tu ubicación" aria-label="Tu ubicación"></span>'})}).addTo(mapa);
  }
  function pintarMapa(){
    if(mapa || !$('mapa')) return;
    if(!window.L){
      cargarLeaflet().then(function(){ pintarMapa(); setTimeout(function(){ if(mapa) mapa.invalidateSize(); }, 60); })
        .catch(function(){ if(window.pcgToast) pcgToast('No se pudo cargar el mapa. Revisa tu conexión.'); });
      return;
    }
    mapa = L.map('mapa', {scrollWheelZoom: true}).setView(C.centro, 12);
    // Mover el mapa NO busca solo (cada búsqueda nueva en Google cuesta): sale
    // el botón "Buscar en esta zona"  (oct-2026, factura Places).
    var btnZona = document.createElement('button');
    btnZona.type = 'button'; btnZona.className = 'btn-zona'; btnZona.textContent = 'Buscar canchas en esta zona';
    btnZona.style.display = 'none';
    $('mapa').appendChild(btnZona);
    L.DomEvent.disableClickPropagation(btnZona);
    btnZona.addEventListener('click', function(){ var c = mapa.getCenter(); btnZona.style.display = 'none'; descubrir(c.lat, c.lng); });
    mapa.on('zoomend', zoomPines); zoomPines();
    mapa.on('moveend', function(){ if(mapa.getZoom() < 12) { btnZona.style.display = 'none'; return; } var c = mapa.getCenter(); btnZona.style.display = descubiertas[zonaDe(c.lat, c.lng)] ? 'none' : ''; });
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; OpenStreetMap'}).addTo(mapa);
    var pts = [];
    cards().forEach(function(c){
      var lat = parseFloat(c.dataset.lat), lng = parseFloat(c.dataset.lng); if(!lat && !lng) return;
      if(c.classList.contains('pend') && (c.dataset.id.indexOf('gp_') === 0 || c.dataset.id.indexOf('osm_') === 0)) return;
      pts.push([lat, lng]);
      var ok = c.dataset.ok === '1', esAca = c.classList.contains('aca');
      var m = L.marker([lat, lng], {icon: L.divIcon({className: '', html: '<span class="pin-precio' + (ok ? '' : ' pend') + (esAca ? ' aca' : '') + '">' + c.dataset.precio + '</span>', iconSize: null})});
      m._card = c;
      m.bindPopup('<b>' + esc(c.dataset.nombre) + '</b><br>' + esc(c.dataset.sub) + '<br>' + (esAca ? '' : '<span style="font-weight:800">' + esc(c.dataset.precio) + ' ' + esc(c.dataset.unidad || '') + '</span><br>') + '<a class="btn' + (ok ? '' : ' sec') + '" href="' + c.getAttribute('href') + '">' + (esAca ? 'Ver academia' : 'Ver horarios') + '</a>');
      m.on('mouseover', function(){ c.style.outline = '2px solid #3056ED'; c.style.outlineOffset = '4px'; c.style.borderRadius = '14px'; });
      m.on('mouseout', function(){ c.style.outline = ''; });
      marcadores.push(m); m.addTo(mapa);
    });
    if(yo){ miPin = pinYo(); pts.push([yo.lat, yo.lng]); }
    if(yo) ajustarMapa(); else if(pts.length) mapa.fitBounds(L.latLngBounds(pts).pad(0.25), {maxZoom: 13});
    // Las descubiertas ya pintadas también van al mapa.
    var desc = Array.prototype.slice.call(document.querySelectorAll('#gridDesc .lst'));
    desc.forEach(function(c){ var m; m = L.marker([parseFloat(c.dataset.lat), parseFloat(c.dataset.lng)], {icon: L.divIcon({className: '', html: pinDesc(c.dataset.nombre, c.dataset.dep, c.dataset.precio), iconSize: null})}).addTo(mapa);
      m.bindPopup('<b>' + esc(c.dataset.nombre) + '</b><br>' + esc(c.dataset.sub) + '<br><a class="btn sec" href="' + c.getAttribute('href') + '">Ver lugar</a>'); m._card = c; pinesDesc.push(m); });
    aplicar();
  }
  // ── PRIMERA FOTO siempre (como el app): las tarjetas sin foto propia piden
  // la de Google en su ubicación (/web/foto, cacheado en el servidor). ──
  var colaFotos = [], enVuelo = 0, pedidas = {};
  function pintarFotos(card, fotos, minis){
    var box = card.querySelector('.fotos'); if(!box || !fotos || !fotos.length) return;
    minis = minis || [];
    fotosConocidas[card.dataset.id] = fotos; minisConocidas[card.dataset.id] = minis;
    box.innerHTML = fotos.slice(0, 3).map(function(u, i){ return fotoImg(u, minis[i]); }).join('');
    if(fotos.length > 1){
      var f = card.querySelector('.foto');
      f.insertAdjacentHTML('beforeend', '<button class="flecha izq" aria-label="Anterior">‹</button><button class="flecha der" aria-label="Siguiente">›</button><div class="dots">' + fotos.slice(0, 3).map(function(){ return '<i></i>'; }).join('') + '</div>');
    }
  }
  function pedirFoto(card){
    var q = 'id=' + encodeURIComponent(card.dataset.id || '') + '&nombre=' + encodeURIComponent(card.dataset.nombre || '') +
            '&club=' + encodeURIComponent(card.dataset.club || '') + '&lat=' + card.dataset.lat + '&lng=' + card.dataset.lng;
    fetch('/web/foto?' + q).then(function(r){ return r.json(); }).then(function(j){ pintarFotos(card, (j && j.fotos) || [], (j && j.minis) || []); })
      .catch(function(){}).then(function(){ enVuelo--; siguienteFoto(); });
  }
  function siguienteFoto(){
    while(enVuelo < 2 && colaFotos.length){ enVuelo++; pedirFoto(colaFotos.shift()); }
  }
  function encolar(c){
    if(pedidas[c.dataset.id]) return;
    if(!parseFloat(c.dataset.lat) && !parseFloat(c.dataset.lng)) return;
    pedidas[c.dataset.id] = 1; colaFotos.push(c); siguienteFoto();
  }
  // Solo se piden las fotos de las tarjetas que ENTRAN en pantalla (cuota de
  // Google): una página con 60 descubiertas no dispara 60 consultas de golpe.
  var obs = ('IntersectionObserver' in window) ? new IntersectionObserver(function(entries){
    entries.forEach(function(en){ if(en.isIntersecting){ obs.unobserve(en.target); encolar(en.target); } });
  }, {rootMargin: '200px 0px'}) : null;
  function resolverFotos(){
    cards().forEach(function(c){
      if(pedidas[c.dataset.id] || c.dataset.obs || !c.querySelector('.sinfoto[data-buscar]')) return;
      c.dataset.obs = '1';
      if(obs) obs.observe(c); else encolar(c);
    });
  }
  var expl = $('expl'), btnMapa = $('btnMapa');
  function verMapa(on){
    expl.classList.toggle('con-mapa', on);
    btnMapa.innerHTML = on ? '<span>Mostrar lista</span>⟪todas⟫' : '<span>Mostrar mapa</span>⟪mapa⟫';
    try { localStorage.setItem('pcg_mapa', on ? '1' : '0'); } catch(e){}
    if(on){ pintarMapa(); setTimeout(function(){ if(mapa) mapa.invalidateSize(); }, 60); }
  }
  // El botón flotante es del explorador: se esconde al llegar a las secciones de abajo y al pie.
  if(btnMapa && 'IntersectionObserver' in window) new IntersectionObserver(function(en){ btnMapa.classList.toggle('fuera', !en[0].isIntersecting); }, {rootMargin: '0px 0px -120px 0px'}).observe(expl);
  if(btnMapa) btnMapa.addEventListener('click', function(){ verMapa(!expl.classList.contains('con-mapa')); });
  var bu = $('btnUbic'); if(bu) bu.addEventListener('click', function(){ ubicar(true); });
  pintarFavs();
  resolverFotos();
  try { var g = JSON.parse(localStorage.getItem('pcg_ubic') || 'null'); if(g && g.lat){ yo = g; ordenar(); } } catch(e){}
  ubicar(false);
  if(!yo) descubrir(C.centro[0], C.centro[1]);
  aplicar();
  try { if(localStorage.getItem('pcg_mapa') === '1' && window.innerWidth > 900) verMapa(true); } catch(e){}
})();
""").replace('⟦MARCA⟧', MARCA)
for _k in ("pin", "etiqueta", "mapa", "todas"):   # íconos de línea dentro del JS (comillas dobles: el JS usa simples)
    _JS_EXPLORAR = _JS_EXPLORAR.replace(f"⟪{_k}⟫", iconos.svg(_k, 15).replace("'", '"'))

_LUPA = ("<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='3' stroke-linecap='round'>"
         "<circle cx='11' cy='11' r='7'/><path d='M20 20l-3.5-3.5'/></svg>")
_CORAZON = "<svg viewBox='0 0 24 24'><path d='M12 21s-7.5-4.6-9.5-9.2C1.2 8.6 3.2 5 6.8 5c2 0 3.4 1.1 5.2 3 1.8-1.9 3.2-3 5.2-3 3.6 0 5.6 3.6 4.3 6.8C19.5 16.4 12 21 12 21z'/></svg>"
CATEGORIAS = [("", "Todas"), ("futbol", "Fútbol"), ("tenis", "Tenis"), ("padel", "Pádel"), ("futsal", "Futsal"),
              ("pickleball", "Pickleball"), ("voley", "Vóley"), ("basquet", "Básquet"), ("academias", "Academias")]


def _zonas_sugeridas(lista: list[dict], n: int = 6) -> list[tuple[str, int]]:
    """Zonas (barrio, distrito) con más canchas, para el desplegable del
    buscador (como "Destinos sugeridos" de Airbnb)."""
    cuenta: dict[str, int] = {}
    for c in lista:
        z = _zona(c)
        if z:
            cuenta[z] = cuenta.get(z, 0) + 1
    return sorted(cuenta.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def _nav_explorar(dep: str, ses: dict | None = None, zonas: list[tuple[str, int]] | None = None, barra: str = "") -> str:
    """Cabecera tal cual airbnb.com: logo · pestañas por deporte con ícono
    (centradas) · "Modo dueño" + avatar + ☰ · buscador grande centrado
    (Dónde · Deporte · Cuándo · Buscar) con desplegable de búsquedas
    recientes y zonas sugeridas bajo "Dónde"."""
    # Pestañas: solo los deportes prendidos en la torre (y la que llegó por URL).
    activos = set(catalogos.deportes_activos())
    cats = [c for c in CATEGORIAS if (c[0] in ("", "academias") or c[0] in activos or c[0] == dep)
            and (c[0] != "academias" or _ap.paises_habilitados())]
    tabs = "".join(f"<a class='cat{' sel' if k == dep else ''}' href='/canchas{('?deporte=' + k) if k else ''}' data-dep='{k}'>"
                   f"<span class='ico'>{iconos.svg(k or 'todas', 20)}</span>{n}</a>" for k, n in cats)
    sug_zonas = "".join(
        f"<button type='button' class='it' data-zona='{e(z)}'><span class='ic'>{iconos.svg('pin', 20)}</span>"
        f"<div><b>{e(z)}</b><small>{n} cancha{'s' if n != 1 else ''}</small></div></button>"
        for z, n in (zonas or []))
    horas = "".join(
        f"<div class='hgrupo'><h5>{t}</h5><div class='hchips'>"
        + "".join(f"<button type='button' class='chip hchip' data-hora='{h:02d}:00'>{h:02d}:00</button>" for h in rango)
        + "</div></div>"
        for t, rango in (("Mañana", range(6, 12)), ("Tarde", range(12, 18)), ("Noche", range(18, 24))))
    invita = "¿Qué academia o zona buscas?" if dep == "academias" else "¿Dónde y cuándo quieres jugar?"
    busq = (
        # Celular: una sola pastilla que despliega los tres campos (`abrirBuscador`).
        "<div class='busq-exp' id='busqExp'>"
        f"<button type='button' class='busq-mov' id='busqMov' aria-expanded='false' aria-controls='busqCaja' data-vacio='{invita}'>"
        f"<span>{invita}</span><i>{_LUPA}</i></button>"
        "<div class='busq' id='busqCaja' role='search'>"
        f"<label class='seg donde'><small>{iconos.svg('pin', 18)}Dónde</small><input id='sQ' placeholder='{'Busca academias por nombre o zona' if dep == 'academias' else 'Explora zonas, clubes o canchas'}' autocomplete='off'></label>"
        f"<label class='seg cuando'><small>{iconos.svg('calendario', 18)}Cuándo</small><input id='sF' placeholder='Agrega fecha' readonly data-iso=''></label>"
        f"<label class='seg hora'><small>{iconos.svg('reloj', 18)}Hora</small><input id='sH' placeholder='¿A qué hora?' readonly data-hora=''></label>"
        f"<button class='lupa' id='btnBuscar' aria-label='Buscar'>{_LUPA}<span>Buscar</span></button>"
        # Desplegable bajo "Dónde": recientes + zonas sugeridas
        "<div class='sug' id='sugDonde'>"
        "<div id='sugRecientes' style='display:none'><h5>Búsquedas recientes</h5><div id='sugRecientesLista'></div></div>"
        "<h5>Zonas sugeridas</h5>"
        f"<button type='button' class='it cerca' data-cerca='1'><span class='ic'>{iconos.svg('cerca', 20) or iconos.svg('pin', 20)}</span>"
        "<div><b>Cerca de ti</b><small>Descubre canchas a tu alrededor</small></div></button>"
        f"{sug_zonas}</div>"
        # Calendario bajo "Cuándo" (dos meses, como Airbnb)
        "<div class='sug centro cal-panel' id='panCuando'>"
        "<div class='cal-modo'><button type='button' class='on' data-modo='fecha'>Fecha</button>"
        "<button type='button' data-modo='libre'>Cualquier día</button></div>"
        "<div class='cal-nav'><button type='button' class='cal-ant' aria-label='Mes anterior'>‹</button>"
        "<button type='button' class='cal-sig' aria-label='Mes siguiente'>›</button></div>"
        "<div class='cal-meses' id='calMeses'></div>"
        "<div class='cal-atajos' id='calAtajos'></div></div>"
        # Horas bajo "Hora"
        "<div class='sug der hora-panel' id='panHora'>"
        f"<button type='button' class='it' data-hora=''><span class='ic'>{iconos.svg('reloj', 20)}</span>"
        "<div><b>Cualquier hora</b><small>Muestra todas las canchas abiertas</small></div></button>"
        "<div class='hora-aviso' id='horaAviso' style='display:none'>Hoy ya no quedan horas por delante. Elige otro día en “Cuándo”.</div>"
        f"{horas}</div>"
        "</div></div>")
    # Rediseño v3: sin banner; el título visible (<h1>) va sobre el catálogo (`_explorar`).
    return ui.cabecera(tabs=tabs, busq=busq, ses=ses, volver="/", extra_banda=barra,
                       seccion="academias" if dep == "academias" else "canchas")


def _ico_amenidad(a: str, tam: int = 18) -> str:
    return iconos.svg(iconos.AMENIDAD.get(a) or "check", tam)


_RECOMENDADAS = ("parking", "luces", "vestuario", "techado", "estacionamiento", "iluminacion", "vestuarios", "techada")


def _amenidades_de(lista: list[dict]) -> list[tuple[str, int]]:
    """Amenidades presentes en las canchas listadas, de más a menos común."""
    cuenta: dict[str, int] = {}
    for c in lista:
        for a in c.get("amenidades") or []:
            a = str(a).strip().lower()
            if a:
                cuenta[a] = cuenta.get(a, 0) + 1
    return sorted(cuenta.items(), key=lambda kv: (-kv[1], kv[0]))


def _barra_filtros() -> str:
    """Botón "Filtros" (con el número de filtros activos) al final de la fila de deportes."""
    return ("<div class='barra-filtros'>"
            f"<button type='button' class='filtros' id='btnFiltros'>{iconos.svg('filtros', 18)}<span class='tx'>Filtros</span>"
            "<span class='n' id='nFiltros' style='display:none'></span></button></div>")


def _modal_filtros(lista: list[dict]) -> str:
    """Modal "Filtros" tal cual Airbnb: recomendados (tarjetas con ícono),
    tipo de local, rango de precios con histograma y dos topes, servicios del
    local, superficie y duración del turno; pie con "Limpiar filtros" y
    "Mostrar N canchas". Todo se cuenta en vivo y se aplica al pulsar Mostrar."""
    ams = _amenidades_de(lista)
    presentes = {a for a, _ in ams}
    recomendadas = [a for a in _RECOMENDADAS if a in presentes] or [a for a, _ in ams[:4]]
    tiles = "".join(
        f"<button type='button' class='tile' data-am='{e(a)}'><span class='ico'>{_ico_amenidad(a, 30)}</span>"
        f"<span>{e(AMENIDAD_NOMBRE.get(a, a.capitalize()))}</span></button>" for a in recomendadas)
    servicios = "".join(
        f"<button type='button' class='chip fam' data-am='{e(a)}'>{_ico_amenidad(a)} {e(AMENIDAD_NOMBRE.get(a, a.capitalize()))}"
        f" <small>({n})</small></button>" for a, n in ams if a not in recomendadas)
    sups = sorted({(c.get("superficie") or "").strip().lower() for c in lista} - {""})
    superficies = "".join(f"<button type='button' class='chip fsup' data-sup='{e(x)}'>{e(x.capitalize())}</button>" for x in sups)
    durs = sorted({int(c.get("duracion_slot_min") or 60) for c in lista})
    duraciones = "".join(f"<button type='button' class='chip fdur' data-dur='{d}'>{d} min</button>" for d in durs)
    return (
        "<div class='modal' id='modalFiltros' role='dialog' aria-modal='true' aria-labelledby='modalTit'>"
        "<div class='modal-caja'>"
        "<div class='modal-cab'><button type='button' class='cerrar' id='cerrarFiltros' aria-label='Cerrar'>✕</button><h3 id='modalTit'>Filtros</h3></div>"
        "<div class='modal-cuerpo'>"
        + (f"<section><h4>Recomendado para ti</h4><div class='tiles'>{tiles}</div></section>" if tiles else "")
        + "<section id='secPrecio'><h4>Rango de precios</h4><p class='sub' id='precioSub'>Precio por hora</p>"
        "<div class='histo' id='histo'></div>"
        "<div class='rango'><input type='range' id='rMin' aria-label='Precio mínimo' min='0' max='100' value='0'><input type='range' id='rMax' aria-label='Precio máximo' min='0' max='100' value='100'></div>"
        "<div class='topes'><label>Mínimo<div class='tope'><span id='monMin'></span><input type='number' id='pMin' min='0'></div></label>"
        "<label>Máximo<div class='tope'><span id='monMax'></span><input type='number' id='pMax' min='0'></div></label></div></section>"
        + (f"<section><h4>Servicios del local</h4><div class='chips'>{servicios}</div></section>" if servicios else "")
        + (f"<section><h4>Superficie</h4><div class='chips'>{superficies}</div></section>" if superficies else "")
        + (f"<section><h4>Duración del turno</h4><div class='chips'>{duraciones}</div></section>" if len(durs) > 1 else "")
        + "</div>"
        "<div class='modal-pie'><button type='button' class='limpiar' id='limpiarFiltros'>Limpiar filtros</button>"
        "<button type='button' class='btn' id='mostrarFiltros'>Mostrar canchas</button></div>"
        "</div></div>")


def _hm_min(h: str, default: str) -> int:
    """'HH:MM' → minutos del día (tolerante)."""
    try:
        hh, mm = (h or default).split(":")[:2]
        return int(hh) * 60 + int(mm)
    except Exception:  # noqa: BLE001
        hh, mm = default.split(":")
        return int(hh) * 60 + int(mm)


def _agrupar_locales(lista: list[dict]) -> list[list[dict]]:
    """Agrupa las canchas por LOCAL (`club`, sin distinguir mayúsculas), como
    `Club.agrupar` del app: una tarjeta por local en el explorador. Una cancha
    sin `club` es su propio local. Conserva el orden de llegada."""
    orden: list[str] = []
    mapa: dict[str, list[dict]] = {}
    for c in lista:
        club = (c.get("club") or "").strip().lower()
        k = f"club:{club}" if club else f"id:{c['id']}"
        if k not in mapa:
            orden.append(k)
            mapa[k] = []
        mapa[k].append(c)
    return [mapa[k] for k in orden]


def _tarjeta(canchas: list[dict] | dict, ratings: dict | tuple | None = None, fecha: str = "",
             prioridad: bool = False) -> str:
    """Tarjeta del explorador = UN LOCAL con sus canchas (queja del director,
    sep-2026: "sigue saliendo el nombre de la cancha como nombre del local").
    Igual que `ClubCard` del app: título = local, debajo zona, "N canchas ·
    deportes · horario", precio "desde" el más barato y ★ promedio de todas
    sus canchas. Enlaza a la ficha de la primera cancha (la ficha ya tiene
    chips para cambiar de cancha dentro del local). Los `data-*` que usa el
    JS (hora libre, precio, duración, superficie, amenidades, mapa, fotos)
    reúnen los valores de TODAS las canchas del local (`data-ids`,
    `data-pasos`, `data-sup` con varias superficies). Fotos = miniaturas
    (`web/miniaturas.py`); `prioridad` = tarjeta visible al abrir (su primera
    foto no espera al scroll)."""
    cs = [canchas] if isinstance(canchas, dict) else list(canchas)
    if isinstance(ratings, tuple) or ratings is None:
        ratings = {cs[0]["id"]: ratings} if ratings else {}
    c = cs[0]
    sim, _iso = _moneda_de(c)
    local = _titulo_local(c)
    deps: list[str] = []
    for x in cs:
        for d in _deportes_de(x):
            if d not in deps:
                deps.append(d)
    deps_txt = " · ".join(_deporte(d)[0] for d in deps[:3])
    nombres = " ".join(x["nombre"] for x in cs)
    texto = f"{local} {nombres} {_zona(c)} {deps_txt} {c.get('direccion', '')}".lower()
    sub = _zona(c) or ui.direccion_legible(c.get("direccion") or "")
    ok = all(datos.reservable(x) for x in cs)
    fs: list[str] = []
    for x in cs:
        for u in _fotos(x):
            if u not in fs:
                fs.append(u)
    fs = sin_referenciales(fs)
    # Un local verificado sin fotos lleva la foto de ejemplo de su deporte, con etiqueta.
    attr, etiqueta = ref_attr(c.get("deporte")) if ok else (dep_attr(c.get("deporte")), "")
    if fs:
        fotos = "".join(miniaturas.img(u, prioridad=prioridad and i == 0) for i, u in enumerate(fs[:5]))
    elif _sin_google(c):  # plazo de fotos propias vencido: sin Google
        fotos = f"<div class='sinfoto'{attr}>{_deporte(c.get('deporte'))[1]}{etiqueta}</div>"
    else:
        fotos = f"<div class='sinfoto' data-buscar='1'{attr}>{_deporte(c.get('deporte'))[1]}{etiqueta}</div>"
    extra = ""
    if len(fs) > 1:
        extra = ("<button class='flecha izq' aria-label='Anterior'>‹</button><button class='flecha der' aria-label='Siguiente'>›</button>"
                 f"<div class='dots'>{''.join('<i></i>' for _ in fs[:5])}</div>")
    if solo_referenciales(fs):
        extra += ETIQUETA_REF
    badge = "<span class='badge'>✓ Verificada</span>" if ok else "<span class='badge pend'>Aún sin verificar</span>"
    # ★ del local = promedio ponderado de las reseñas de todas sus canchas.
    suma = 0.0
    n_res = 0
    for x in cs:
        r = ratings.get(x["id"]) if isinstance(ratings, dict) else None
        if r and r[1] > 0:
            suma += float(r[0]) * int(r[1])
            n_res += int(r[1])
    if n_res:
        rate = f"<span class='rate'>★ {suma / n_res:.1f}".replace(".", ",") + f" <span style='color:var(--tenue);font-weight:600'>({n_res})</span></span>"
    else:
        rate = "<span class='rate' style='color:var(--tenue);font-weight:600'>Nuevo</span>"
    # Horario del local: el más temprano en abrir y el último en cerrar (el
    # cierre que cruza medianoche cuenta como día siguiente).
    aps = [(_hm_min(x.get("hora_apertura"), "07:00"), x.get("hora_apertura") or "07:00") for x in cs]
    ap_txt = min(aps)[1]
    cis = []
    for x in cs:
        a = _hm_min(x.get("hora_apertura"), "07:00")
        ci = _hm_min(x.get("hora_cierre"), "23:00")
        cis.append((ci + 1440 if ci <= a else ci, x.get("hora_cierre") or "23:00"))
    ci_txt = max(cis)[1]
    pasos: list[int] = []
    for x in cs:
        pv = int(x.get("duracion_slot_min") or 60)
        if pv not in pasos:
            pasos.append(pv)
    paso_txt = "/".join(str(pv) for pv in sorted(pasos))
    ams: list[str] = []
    sups: list[str] = []
    for x in cs:
        for a in (x.get("amenidades") or []):
            if str(a) not in ams:
                ams.append(str(a))
        sp = (x.get("superficie") or "").strip().lower()
        if sp and sp not in sups:
            sups.append(sp)
    precios = [float(x.get("precio_hora") or 0) for x in cs if float(x.get("precio_hora") or 0) > 0]
    pmin = min(precios) if precios else float(c.get("precio_hora") or 0)
    # Todas las canchas del local cobran POR TURNO → se muestra el turno más
    # barato ("S/ 15 por turno de 1 h 30"); si no, el precio por hora. El filtro
    # de precios (`data-pnum`) siempre compara por hora.
    todos_turno = all(float(x.get("precio_turno") or 0) > 0 for x in cs)
    if todos_turno:
        barato = min(cs, key=lambda x: float(x.get("precio_turno") or 0))
        pvis, unidad = horarios.precio_publico(barato)
        vistos = {float(x.get("precio_turno") or 0) for x in cs}
    else:
        pvis, unidad, vistos = pmin, "por hora", set(precios)
    desde = "desde " if len(cs) > 1 and len(vistos) > 1 else ""
    n = len(cs)
    n_txt = f"{n} cancha{'s' if n != 1 else ''}"
    base = f"/reservar/{c['id']}"
    href = base + (f"?fecha={fecha}" if fecha else "")
    ptxt = f"{pvis:.0f}" if abs(pvis - round(pvis)) < 0.005 else f"{pvis:.2f}"
    precio_html = f"<b>{e(sim)} {ptxt}</b> <span style='color:var(--tenue)'>{e(unidad)}</span>"
    if desde:
        precio_html = f"<span style='color:var(--tenue)'>desde</span> " + precio_html
    fila = f"<span class='pr'>{precio_html}</span><span class='dist'></span>"
    l3 = (f"<div class='l3 fila'>{fila}</div>" if ok else
          f"<div class='l3 fila'>{fila}<span class='app'>Reservar en la app</span></div>")
    # Debajo del local, la(s) cancha(s): una sola → su nombre; varias → "N canchas".
    canchas_txt = cs[0]["nombre"] if n == 1 and cs[0]["nombre"].strip().lower() != local.strip().lower() else n_txt
    return (f"<a class='lst{'' if ok else ' pend'}' href='{e(href)}' data-base='{e(base)}' data-id='{e(c['id'])}' data-ids='{e(' '.join(x['id'] for x in cs))}' data-t='{e(texto)}' "
            f"data-ap='{e(ap_txt)}' data-ci='{e(ci_txt)}' data-paso='{int(c.get('duracion_slot_min') or 60)}' data-pasos='{e(' '.join(str(pv) for pv in pasos))}' "
            f"data-am='{e(' '.join(ams))}' data-sup='{e(' '.join(sups))}' data-mon='{e(sim)}' "
            f"data-deps='{e(' '.join(deps))}' data-lat='{c.get('lat')}' data-lng='{c.get('lng')}' data-nombre='{e(local)}' data-club='{e(c.get('club', ''))}' "
            f"data-sub='{e(sub)}' data-precio='{e(desde)}{e(sim)} {ptxt}' data-unidad='{e(unidad)}' data-pnum='{pmin:.2f}' data-rate='{(suma / n_res) if n_res else 0:.2f}' data-nres='{n_res}' data-ok='{1 if ok else 0}'>"
            f"<div class='foto'><div class='fotos'>{fotos}</div>{badge}"
            f"<button class='corazon' aria-label='Guardar'>{_CORAZON}</button>{extra}</div>"
            f"<div class='lb'><div class='l1'><b>{e(local)}</b>{rate}</div>"
            f"<div class='l2'>{e(sub)}</div>"
            f"<div class='l2'>{e(canchas_txt)} · {e(deps_txt)} · {e(ap_txt)}–{e(ci_txt)} · {e(paso_txt)} min</div>"
            f"{l3}</div></a>")


# Redes de la academia (`Academia.redes`: red → @usuario o enlace). Íconos SVG
# inline (currentColor) para no depender de fuentes ni emojis.
_RED_SVG = ui.RED_SVG  # logos compartidos con el pie (redes oficiales) y la ficha de academia


def _url_red(red: str, valor: str) -> str:
    """Enlace directo a la red: acepta URL completa o @usuario (como lo guarda
    el app). Vacío si no se puede armar."""
    v = (valor or "").strip()
    if not v:
        return ""
    if v.startswith("http://") or v.startswith("https://"):
        return v
    h = v.lstrip("@").strip("/ ")
    if not h:
        return ""
    base = {"instagram": "https://instagram.com/{h}", "facebook": "https://facebook.com/{h}", "tiktok": "https://www.tiktok.com/@{h}",
            "youtube": "https://youtube.com/@{h}", "web": "https://{h}"}.get(red)
    return base.format(h=h) if base else ""


def _botones_redes(a: dict) -> str:
    """Un botón por red registrada, con su logo y enlace directo (pedido del
    director, sep-2026). Sin redes → nada."""
    redes = a.get("redes") if isinstance(a.get("redes"), dict) else {}
    out = []
    for red, nombre in catalogos.REDES.items():
        url = _url_red(red, str(redes.get(red) or ""))
        if url:
            out.append(f" <span class='app wa red-{red}' data-wa='{e(url)}'>{_RED_SVG.get(red, '')} {e(nombre)}</span>")
    return "".join(out)


def _landing_lista(academia_id: str) -> bool:
    """La página pública `/l/{id}` solo existe si el dueño la GENERÓ desde el
    app (`stores.landings`); si no, `/l/{id}` responde "Landing no disponible"."""
    try:
        from db.store import stores as _st
        return academia_id in (_st.landings or {})
    except Exception:  # noqa: BLE001
        return False


def _tarjeta_academia(a: dict) -> str:
    """Tarjeta de ACADEMIA en el explorador (pedido del director, sep-2026:
    las academias también se ven por deporte y por cercanía). Enlaza a su
    página pública `/l/{id}`; WhatsApp y Cómo llegar como las descubiertas.
    Comparte la grilla y el orden por distancia de las canchas (`.lst.aca`,
    `data-lat/lng`) pero NO entra en los filtros de hora, precio ni amenidades."""
    dep = (a.get("deporte") or "").lower()
    dep_nombre, emoji = _deporte(dep) if dep else ("Academia", "🎓")
    iso = _pais_de(a) if (a.get("lat") or a.get("lng")) else ""
    sim = (a.get("moneda") or "").strip() or (simbolo_de_moneda(moneda_de_pais(iso)) if iso else "S/")
    precios = [float(p.get("precioMes") or 0) for p in (a.get("planes") or []) if isinstance(p, dict) and float(p.get("precioMes") or 0) > 0]
    programas = {str(p.get("programa") or p.get("nombre") or "") for p in (a.get("planes") or []) if isinstance(p, dict)}
    desde = f"<b>{e(sim)} {min(precios):.0f}</b> <span style='color:var(--tenue)'>al mes desde</span>" if precios else "<span style='color:var(--tenue)'>Consulta precios</span>"
    fs = [u for u in ([a.get("logoUrl")] + list(a.get("fotos") or [])) if isinstance(u, str) and u.startswith("http")]
    foto = "".join(miniaturas.img(u) for u in fs[:3]) if fs else "<div class='sinfoto'{}>{}{}</div>".format(ref_attr(dep)[0], emoji, ref_attr(dep)[1])
    extra = ""
    if len(fs) > 1:
        extra = ("<button class='flecha izq' aria-label='Anterior'>‹</button><button class='flecha der' aria-label='Siguiente'>›</button>"
                 f"<div class='dots'>{''.join('<i></i>' for _ in fs[:3])}</div>")
    if any(es_referencial(u) for u in fs):
        extra += ETIQUETA_REF
    tel = re.sub(r"\D", "", str(a.get("whatsapp") or ""))
    pref = catalogos.TEL_PREFIJO.get(iso or "PE", "51")
    if tel and not tel.startswith(pref) and len(tel) <= 10:
        tel = pref + tel
    # OJO: la tarjeta ya es un <a>; un <a> anidado rompe el HTML (el navegador parte la tarjeta). Va como <span> con manejador, igual que "Cómo llegar".
    wa = (f" <span class='app wa' data-wa='{e(ui.enlace_whatsapp(f'Hola, vi tu academia en {MARCA}', tel))}'>{iconos.svg('whatsapp', 15)} WhatsApp</span>" if tel else "")
    ir = (f" <span class='app ir' data-lat='{a.get('lat')}' data-lng='{a.get('lng')}'>{iconos.svg('pin', 15)} Cómo llegar</span>" if a.get("lat") or a.get("lng") else "")
    sub = ui.unir_lugar(a.get("sedeClub"), a.get("zona"), sep=" · ")
    n_prog = len([x for x in programas if x])
    texto = f"{a.get('nombre', '')} {a.get('sedeClub', '')} {a.get('zona', '')} {dep_nombre} academia clases".lower()
    # La tarjeta abre la FICHA WEB /academia/{id} (programas, tarifario y
    # matrícula), que existe siempre; la landing /l/{id} (marketing, la genera
    # el dueño desde el app) se enlaza desde la ficha si existe.
    redes_html = _botones_redes(a)
    ver = "<span class='app'>Ver academia</span>"
    return (f"<a class='lst aca' href='/academia/{e(a['id'])}' data-id='ac:{e(a['id'])}' data-t='{e(texto)}' data-deps='{e(dep)}' "
            f"data-lat='{a.get('lat') or ''}' data-lng='{a.get('lng') or ''}' data-nombre='{e(a.get('nombre', ''))}' data-sub='{e(sub)}' "
            f"data-precio='Academia · {e(dep_nombre)}' data-ok='1'>"
            f"<div class='foto'><div class='fotos'>{foto}</div><span class='badge aca'>{iconos.svg('academias', 15)} Academia</span>{extra}</div>"
            f"<div class='lb'><div class='l1'><b>{e(a.get('nombre', ''))}</b><span class='rate'>{iconos.svg(dep, 15)} {e(dep_nombre)}</span></div>"
            f"<div class='l2'>{e(sub) or e(a.get('descripcion', '')[:60])}</div>"
            f"<div class='l2'>{(str(n_prog) + ' programa' + ('s' if n_prog != 1 else '') + ' · ') if n_prog else ''}<span class='dist'></span></div>"
            f"<div class='l3'>{desde}<br>{ver}{redes_html}{wa}{ir}</div></div></a>")


def _sin_publicados(solo_aca: bool, dep_txt: str, hay_otras: bool) -> str:
    """Un ÚNICO estado vacío, compacto, cuando no hay nada publicado que mostrar."""
    if solo_aca:
        tit, txt = "Todavía no hay academias publicadas", "¿Tienes una academia? Publícala gratis y recibe matrículas en línea."
        acc = "<a class='btn' href='/anfitrion/academia'>Publicar mi academia</a><a class='btn sec' href='/canchas'>Ver canchas</a>"
    else:
        tit = f"Todavía no hay canchas de {dep_txt} con reserva en línea" if dep_txt else "Todavía no hay canchas con reserva en línea"
        txt = "¿Tienes una? Publícala gratis y empieza a recibir reservas."
        acc = ("<a class='btn' href='/anfitrion/nueva'>Publicar mi cancha</a>"
               + ("<a class='btn sec' href='/canchas'>Ver todas las canchas</a>" if hay_otras and dep_txt
                  else f"<a class='btn sec' href='{PLAY_URL}'>Abrir app</a>"))
    return f"<div class='expl-nada'><h2>{e(tit)}</h2><p>{e(txt)}</p><div class='acciones'>{acc}</div></div>"


def _n_locales(n: int) -> str:
    return "1 local verificado" if n == 1 else f"{n} locales verificados"


def slug(texto: str) -> str:
    """"Santiago de Surco" → "santiago-de-surco" (URLs de las páginas por zona)."""
    import unicodedata
    t = "".join(ch for ch in unicodedata.normalize("NFD", str(texto or "").lower()) if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def _explorar(deporte: str = "", fecha: str = "", request: Request | None = None, hora: str = "",
              zona: str = "") -> HTMLResponse:
    """RAÍZ del dominio, tipo Airbnb: buscador en pastilla, categorías por
    deporte, grilla de tarjetas con foto/corazón/★, "Mostrar mapa" (split
    view en escritorio), cercanía por ubicación y canchas descubiertas en
    Google; debajo, las secciones de marca/comercio (servicios y precios,
    términos, cancelaciones, Libro de Reclamaciones) que revisan Culqi e
    INDECOPI."""
    # Solo canchas APROBADAS (verificada + dueño), como el explorador del app:
    # una cancha en verificación no sale al público hasta que la torre la
    # apruebe (regla del director, sep-2026; antes salían con "Aún sin verificar").
    todas = [c for c in datos.canchas_publicas() if datos.reservable(c)]
    dep = (deporte or "").strip().lower()
    # Pestaña "🎓 Academias" (pedido del director, sep-2026): solo academias,
    # de todos los deportes; sin canchas registradas ni descubiertas.
    solo_aca = dep == "academias"
    lista = [] if solo_aca else [c for c in todas if not dep or dep in _deportes_de(c)]
    # Página por ZONA (SEO: /canchas/futbol/miraflores): solo los locales de esa zona.
    zona_nombre = ""
    if zona:
        lista = [c for c in lista if slug(_zona(c)) == zona]
        zona_nombre = _zona(lista[0]) if lista else ""
    fecha = fecha if _es_iso(fecha) else ""
    ratings = datos.ratings([c["id"] for c in lista])
    print(f"[explorar] dep={dep or '*'} {len(lista)} canchas: " + " | ".join(
        f"{c['nombre']} {c['hora_apertura']}-{c['hora_cierre']}/{c['duracion_slot_min']}m{'' if datos.reservable(c) else ' (pend)'}"
        for c in lista[:20]), flush=True)
    por_pais: dict[str, list[dict]] = {}
    for c in lista:
        por_pais.setdefault(_pais_de(c), []).append(c)
    dep_txt = catalogos.NOMBRE_DEPORTE.get(dep, "") if dep and not solo_aca else ""
    if zona_nombre:
        h1 = f"Canchas de {dep_txt} en {zona_nombre}" if dep_txt else f"Canchas en {zona_nombre}"
        encabezado = (f"<div class='expl-cab'><h1>{e(h1)}</h1>"
                      f"<p class='sub'>{_n_locales(len(_agrupar_locales(lista)))} con turnos y precios "
                      f"a la vista. Reserva y paga en línea en {e(MARCA)}.</p></div>")
    else:
        # Título para buscadores y lectores de pantalla (la portada no tenía h1).
        h1 = ("Academias deportivas cerca de ti" if solo_aca else
              f"Reserva canchas de {dep_txt or catalogos.frase_deportes(catalogos.deportes_activos())} cerca de ti")
        # Rediseño v3: el <h1> es VISIBLE y va pegado al catálogo (antes lo tapaba el banner).
        bajada = ("Programas por nivel, precios a la vista y matrícula en línea." if solo_aca else
                  "Turnos libres y precios reales de los clubes · reserva al instante.")
        encabezado = f"<div class='expl-cab'><h1>{e(h1)}</h1><p class='sub'>{bajada}</p></div>"
    # UNA franja: ubicación y distancia a la izquierda; conteo (lo anuncia el
    # lector de pantalla) y orden de la lista a la derecha.
    cuerpo = (encabezado + "<div class='expl-barra'><div class='ubic-mini'><span>" + iconos.svg("pin", 18) + "</span>"
              "<span id='ubicTxt'>Permite tu ubicación para ver primero las canchas más cercanas.</span>"
              "<button id='btnUbic'>Usar mi ubicación</button><span id='resBusq'></span></div>"
              "<div class='expl-der vacia'><span id='resCuenta' class='res-cuenta' role='status' aria-live='polite'></span>"
              + ("" if (solo_aca or not lista) else
                 "<label class='expl-orden' for='selOrden'><span>Ordenar por</span><select id='selOrden'>"
                 "<option value='cerca'>Cercanía</option><option value='precio'>Menor precio</option>"
                 "<option value='rate'>Calificación</option></select></label>")
              + "</div></div>")
    barra = ""
    if not solo_aca:  # amenidades / precio por hora no aplican a academias
        barra = _barra_filtros()
        cuerpo += _modal_filtros(lista)
    # Academias solo de los países habilitados en la torre (decisión del
    # director, 10-oct-2026: ocultas en Bolivia y Ecuador).
    dep_aca = "" if solo_aca else dep
    acads = [a for a in datos.academias_publicas() if isinstance(a, dict) and a.get("nombre")
             and (not dep_aca or (a.get("deporte") or "").lower() == dep_aca) and _ap.habilitada(a)]
    cuerpo += "<div class='expl' id='expl'><div class='lista'>"
    if (acads if solo_aca else (lista or (dep_txt and todas))):
        # Hay algo publicado (aunque sea de otro deporte), pero lo elegido puede dejarlo fuera: lo explica el JS.
        cuerpo += "<div class='expl-aviso' id='vacio' role='status' style='display:none'></div>"
        if not solo_aca and not lista:   # sin JavaScript el aviso no se pinta: lo dice el servidor
            cuerpo += (f"<noscript><p class='sub'>Todavía no hay canchas de {e(dep_txt)} con reserva en línea. "
                       "<a href='/canchas'>Ver todas las canchas</a></p></noscript>")
    else:
        cuerpo += _sin_publicados(solo_aca, dep_txt, bool(todas))
    cuerpo += "<div id='grupos'>"
    primeras = 4  # tarjetas cuya foto se pide con prioridad (las que se ven al abrir)
    for pais in ("PE", "EC", "BO"):
        lst = por_pais.get(pais) or []
        if not lst:
            continue
        # Una tarjeta por LOCAL, como el app. Sin ubicación todavía (el JS
        # reordena por cercanía al tenerla), los locales con foto van primero:
        # la portada no abre con un cuadro vacío.
        grupos = sorted(_agrupar_locales(lst), key=lambda g: 0 if any(_fotos(x) for x in g) else 1)
        cards = "".join(_tarjeta(grupo, ratings, fecha, prioridad=(primeras > 0 and i < primeras))
                        for i, grupo in enumerate(grupos))
        primeras = 0  # solo las primeras tarjetas del PRIMER país pintado
        cuerpo += (f"<section class='grupo-pais' data-pais='{pais}'><div class='tit'><h2>{ui.bandera(pais)} Canchas en {NOMBRE_PAIS[pais]}"
                   f"<span class='cerca'></span></h2></div><div class='lst-grid'>{cards}</div></section>")
    cuerpo += "</div>"
    if acads:
        titulo_aca = "Academias" + (f" de {_deporte(dep_aca)[0].lower()}" if dep_aca else "")
        cuerpo += (f"<section id='academias' class='grupo-aca{' unico' if solo_aca else ''}'><div class='tit'><h2>{e(titulo_aca)}<span class='cerca'></span></h2></div>"
                   + ("" if solo_aca else "<p class='sub'>Clases y programas por nivel, con matrícula en línea.</p>") +
                   f"<div class='lst-grid' id='gridAca'>{''.join(_tarjeta_academia(a) for a in acads)}</div></section>")
    if not solo_aca:
        cuerpo += ("<section id='descubiertas' style='display:none'><div class='tit'><h2>Más canchas cerca de ti</h2></div>"
                   f"<p class='sub'>Locales que aún no reciben reservas en {MARCA}. ¿Uno es tuyo? Reclámalo gratis.</p><div class='lst-grid' id='gridDesc'></div>"
                   "<div class='desc-mas' id='descMas' style='display:none'><button type='button' class='btn sec' id='btnDescMas'>"
                   "Ver más</button></div></section>")
    cuerpo += "</div><aside class='mapa-lado'><div class='mapa' id='mapa' aria-label='Mapa de canchas'></div></aside></div>"
    cuerpo += "<button class='btn-mapa' id='btnMapa'><span>Mostrar mapa</span>" + iconos.svg("mapa", 18) + "</button>"
    css_m, html_m = marca.secciones()
    if html_m:
        cuerpo += f"<div class='marca'>{html_m}</div>"
    centro = list(CIUDAD_DEFECTO["PE"])
    c0 = lista[0] if lista else next((a for a in acads if a.get("lat") and a.get("lng")), None)
    if c0:
        centro = [c0.get("lat") or centro[0], c0.get("lng") or centro[1]]
    hora = hora if horarios.hora_en_minutos(hora) is not None else ""
    cfg = ui.json_js({"centro": centro, "play": PLAY_URL, "dep": dep, "depNombre": dep_txt, "sizesTarjeta": miniaturas.SIZES_TARJETA,
                      "fecha": fecha, "hora": hora, "diasAdelante": DIAS_ADELANTE, "lugares": bool(config.PLACES_API_KEY),
                      "acadPaises": _ap.paises_habilitados(), "leaflet": LEAFLET, "zona": zona})
    # Leaflet ya no va aquí: el JS lo carga al abrir el mapa (`cargarLeaflet`).
    head = (f"<style>{css_m}</style>" if css_m else "")
    cuerpo += f"<script>window.__explorar={cfg};</script><script>{_JS_EXPLORAR}</script>"
    base_pub = config.PUBLIC_BASE_URL.rstrip('/') if getattr(config, "PUBLIC_BASE_URL", "") else ""
    canonical = (f"{base_pub}/canchas/{dep or 'todas'}/{zona}" if zona else f"{base_pub}/") if base_pub else ""
    ses = sesion.de_request(request)
    deps = catalogos.frase_deportes(catalogos.deportes_activos())
    titulo_tab = (f"{MARCA} · Academias deportivas cerca de ti" if solo_aca
                  else f"{MARCA} · Reserva canchas de {deps}")
    desc = (f"Academias de {catalogos.frase_deportes(catalogos.deportes_activos()[:3])} y más cerca de ti: programas, "
            "tarifario y matrícula en línea." if solo_aca
            else f"Reserva canchas de {deps} cerca de ti y paga con Yape o tarjeta. Perú, Ecuador y Bolivia.")
    if zona_nombre:
        titulo_tab = f"{h1} · {MARCA}"
        desc = f"{h1}: turnos libres, precios y fotos. Reserva y paga en línea con Yape o tarjeta en {MARCA}."
    return ui.shell(MARCA, cuerpo, extra_head=head, nav=_nav_explorar(dep, ses, _zonas_sugeridas(lista), barra), ancho=True, sesion=ses,
                    titulo_tab=titulo_tab, canonical=canonical, desc=desc)


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def pagina_inicio(request: Request, deporte: str = "", fecha: str = "", hora: str = "") -> HTMLResponse:
    return _explorar(deporte, fecha, request, hora)


@router.get("/canchas", response_class=HTMLResponse)
def pagina_canchas(request: Request, deporte: str = "", fecha: str = "", hora: str = "") -> HTMLResponse:
    """Alias histórico del explorador (enlaces de la app, la home y el pie)."""
    return _explorar(deporte, fecha, request, hora)


@router.get("/canchas/{deporte}/{zona}", response_class=HTMLResponse)
def pagina_zona(request: Request, deporte: str, zona: str) -> HTMLResponse:
    """Página por deporte y zona para buscadores ("canchas de fútbol en
    Miraflores"). `todas` = cualquier deporte. Sin locales → 404."""
    dep = "" if deporte == "todas" else deporte.strip().lower()
    if dep and dep not in DEPORTES:
        return _no_encontrada("Página no encontrada")
    zona = slug(zona)
    if not any(datos.reservable(c) and slug(_zona(c)) == zona and (not dep or dep in _deportes_de(c))
               for c in datos.canchas_publicas()):
        r = _no_encontrada("Aún no hay canchas en esta zona")
        r.status_code = 404
        return r
    return _explorar(dep, "", request, "", zona=zona)


def paginas_zona() -> list[str]:
    """Rutas /canchas/{deporte}/{zona} con al menos un local (para el sitemap)."""
    rutas = set()
    for c in datos.canchas_publicas():
        if not datos.reservable(c) or not _zona(c):
            continue
        z = slug(_zona(c))
        rutas.add(f"/canchas/todas/{z}")
        for d in _deportes_de(c):
            rutas.add(f"/canchas/{d}/{z}")
    return sorted(rutas)


# ── descubrir (Google Places, como el APK) ────────────────────────────────────

@router.get("/web/descubrir")
def descubrir_web(lat: float, lng: float, fotos: int = 0, deporte: str = "", radio_m: float = 0) -> dict:
    """Canchas que Google conoce cerca del usuario y aún no están en Pichangol:
    salen en el explorador como "Sin registrar". Misma Edge Function y
    heurística que el APK; caché por zona. `deporte` = la pestaña activa (en
    Tenis no salen canchas de fútbol; queja del director, sep-2026). `radio_m` =
    la distancia elegida (acotada a 5-30 km; solo amplía OpenStreetMap)."""
    region = pais_de_coordenadas(lat, lng)
    reg = [{"nombre": c.get("nombre"), "club": c.get("club"), "lat": c.get("lat"), "lng": c.get("lng")}
           for c in datos.canchas_publicas() if datos.reservable(c) or (c.get("dueno") or "").strip()]
    lista = descubrir.descubrir_cerca(lat, lng, region=region, fotos=bool(fotos), registradas=reg, radio_m=radio_m)
    dep = (deporte or "").strip().lower()
    if dep:
        lista = [c for c in lista if (c.get("deporte") or "").lower() == dep]
    for c in lista:
        c["deporte_nombre"] = _deporte(c["deporte"])[0]
        if c.get("fotos"):
            descubrir.recordar_fotos_edge(c)  # cosecha gratis: ya las pagó la Edge
            c["minis"] = miniaturas.para_js(c["fotos"][:3])
    return {"ok": True, "region": region, "canchas": lista}
