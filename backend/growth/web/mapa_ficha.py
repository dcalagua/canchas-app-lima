"""MAPA de "Cómo llegar" (Leaflet + OpenStreetMap) compartido por la ficha de
la cancha, la de un lugar descubierto y la de la academia. Leaflet se pide solo
cuando el mapa se va a ver, así no pesa en la primera pintura ni importa si la
página lleva o no el JS de reserva.

- `caja(...)`: el mapa con sus enlaces; `abierto=True` lo dibuja al acercarse a
  la pantalla, si no queda plegado hasta tocar "Cómo llegar" (`#btnLlegar`).
- `JS`: va una vez por página, con `<script>`."""

from __future__ import annotations

from web import iconos
from web.ui import e


def con_punto(lat, lng) -> bool:
    """¿Hay coordenadas utilizables? (0,0 = sin punto)."""
    try:
        return bool(float(lat or 0) or float(lng or 0))
    except (TypeError, ValueError):
        return False


def caja(lat, lng, nombre: str, lugar: str, url_maps: str, *, abierto: bool = False,
         etiqueta: str = "Mapa de la cancha") -> str:
    if not con_punto(lat, lng):
        return ""
    return (f"<div class='mapa-ficha{' open' if abierto else ''}' id='mapaFicha'>"
            f"<div class='mapa' id='mapaFichaMapa' role='region' aria-label='{e(etiqueta)}' data-lat='{float(lat)}' data-lng='{float(lng)}' data-nombre='{e(nombre)}'></div>"
            f"<div class='pie-mapa'><span>{iconos.svg('pin', 16)} {e(lugar or nombre)}</span>"
            f"<a href='{url_maps}' target='_blank' rel='noopener'>Abrir en Google Maps</a>"
            f"<a href='https://www.google.com/maps/dir/?api=1&destination={float(lat)},{float(lng)}' target='_blank' rel='noopener'>Indicaciones paso a paso</a></div></div>")


JS = r"""
(function(){
  var caja = document.getElementById('mapaFicha'), div = document.getElementById('mapaFichaMapa'), bt = document.getElementById('btnLlegar');
  if(!caja || !div) return;
  var mapa = null, pidiendo = false;
  function leaflet(){
    return new Promise(function(ok, mal){
      if(window.L){ ok(); return; }
      var c = document.createElement('link'); c.rel = 'stylesheet'; c.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
      c.integrity = 'sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY='; c.crossOrigin = ''; document.head.appendChild(c);
      var s = document.createElement('script'); s.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
      s.integrity = 'sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo='; s.crossOrigin = ''; s.onload = ok; s.onerror = mal; document.head.appendChild(s);
    });
  }
  function dibujar(){
    if(mapa){ setTimeout(function(){ mapa.invalidateSize(); }, 80); return; }
    if(pidiendo) return; pidiendo = true;
    leaflet().then(function(){
      var p = [parseFloat(div.dataset.lat), parseFloat(div.dataset.lng)], nom = document.createElement('b');
      nom.textContent = div.dataset.nombre || ''; div.textContent = '';
      mapa = L.map(div, {scrollWheelZoom: false}).setView(p, 16);
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; OpenStreetMap'}).addTo(mapa);
      L.marker(p).addTo(mapa).bindPopup(nom);
      setTimeout(function(){ mapa.invalidateSize(); }, 80);
    }).catch(function(){ pidiendo = false; div.innerHTML = '<p class="sub mapa-err">No pudimos cargar el mapa. Usa los enlaces de abajo para llegar.</p>'; });
  }
  if(bt) bt.addEventListener('click', function(ev){
    ev.preventDefault();
    var on = !caja.classList.contains('open');
    caja.classList.toggle('open', on); bt.textContent = on ? 'Ocultar mapa' : 'Cómo llegar'; bt.setAttribute('aria-expanded', on);
    if(on){ dibujar(); caja.scrollIntoView({behavior: 'smooth', block: 'center'}); }
  });
  if(caja.classList.contains('open')){
    if(window.IntersectionObserver){
      var io = new IntersectionObserver(function(v){ if(v[0].isIntersecting){ io.disconnect(); dibujar(); } }, {rootMargin: '300px'});
      io.observe(div);
    } else dibujar();
  }
})();
"""
