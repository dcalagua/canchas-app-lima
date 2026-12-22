"""Pestaña "Marketing IA" de la torre de control (`/admin`).

Se inyecta en el HTML de `propiedad/panel.py` (estilos + script) para no
engordar más ese archivo. Usa los helpers de la torre: `headers()`, `salir()`,
`toast()`, `esc()`,
`modalConfirmar()`, `IDIOMA`. Todo pasa por `/admin/api/mkt/*` (sesión admin).
"""
from config import MARCA  # noqa: E402 — nombre y dominio de marca (un solo lugar)

BLOQUE = (r"""
<style>
  #page-marketing .mk-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 14px}
  #page-marketing .mk-pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:5px 11px;font-size:12px;
    font-weight:700;border:1px solid var(--border);background:#fff;color:var(--muted)}
  #page-marketing .mk-pill.ok{background:#EAF7EF;border-color:#EAF7EF;color:#16804A}
  #page-marketing .mk-pill.no{background:#FEF0ED;border-color:rgba(193,53,21,.3);color:#C13515}
  #page-marketing .mk-pill.warn{background:#FFF4E5;border-color:#9A4F08;color:#9A4F08}
  #page-marketing .mk-tabs{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0 16px}
  #page-marketing .mk-tab{border:1px solid var(--border);background:#fff;border-radius:999px;padding:7px 14px;font:inherit;
    font-weight:700;font-size:13px;cursor:pointer;color:var(--text)}
  #page-marketing .mk-tab.on{background:var(--verde);border-color:var(--verde);color:#fff}
  #page-marketing .mk-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px}
  #page-marketing .mk-card{background:#fff;border:1px solid var(--border);border-radius:16px;padding:14px;display:flex;
    flex-direction:column;gap:8px;min-width:0}
  #page-marketing .mk-img{width:100%;aspect-ratio:1/1;object-fit:cover;border-radius:12px;background:#F6F8FC}
  #page-marketing .mk-meta{display:flex;flex-wrap:wrap;gap:5px}
  #page-marketing .mk-tag{font-size:11px;font-weight:700;border-radius:8px;padding:3px 8px;background:#F6F8FC;color:var(--green-deep)}
  #page-marketing .st{font-size:11px;font-weight:800;border-radius:999px;padding:3px 9px}
  #page-marketing .st-PENDING_APPROVAL{background:#FFF4E5;color:#9A4F08}
  #page-marketing .st-APPROVED,#page-marketing .st-PUBLISHING{background:#E3E8FF;color:#2442C4}
  #page-marketing .st-PUBLISHED{background:#EAF7EF;color:#16804A}
  #page-marketing .st-REJECTED,#page-marketing .st-FAILED{background:#FEF0ED;color:#C13515}
  #page-marketing .st-CANCELLED,#page-marketing .st-DRAFT{background:#E5E9F5;color:#5A6278}
  #page-marketing .mk-why{font-size:12.5px;color:var(--muted);background:#F6F8FC;border-radius:10px;padding:8px 10px}
  #page-marketing .mk-err{font-size:12.5px;color:#C13515;background:#FEF0ED;border-radius:10px;padding:8px 10px}
  #page-marketing textarea,#page-marketing input,#page-marketing select{width:100%;font:inherit;font-size:13px;border:1px solid var(--border);
    border-radius:10px;padding:8px 10px;background:#fff;color:var(--text)}
  #page-marketing textarea{min-height:130px;resize:vertical}
  #page-marketing .mk-acts{display:flex;flex-wrap:wrap;gap:6px}
  #page-marketing .mk-acts button{flex:1 1 auto;border-radius:12px;padding:8px 10px;font:inherit;font-weight:800;font-size:12.5px;
    cursor:pointer;border:1px solid var(--border);background:#fff;color:var(--bosque)}
  #page-marketing .mk-acts button.pri{background:var(--verde);border-color:var(--verde);color:#fff}
  #page-marketing .mk-acts button.dan{color:var(--rojo);border-color:rgba(193,53,21,.3)}
  #page-marketing .mk-cal{display:grid;grid-template-columns:repeat(7,minmax(120px,1fr));gap:8px;overflow-x:auto}
  #page-marketing .mk-dia{background:#fff;border:1px solid var(--border);border-radius:12px;padding:8px;min-height:140px}
  #page-marketing .mk-dia h4{margin:0 0 6px;font-size:12px;color:var(--muted);text-transform:capitalize}
  #page-marketing .mk-ev{font-size:12px;border-radius:8px;padding:6px;margin-bottom:6px;cursor:pointer;background:#F6F8FC}
  #page-marketing .mk-kv{display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:6px}
  #page-marketing .mk-kv div{background:#F6F8FC;border-radius:10px;padding:6px 8px;font-size:11.5px;color:var(--muted)}
  #page-marketing .mk-kv b{display:block;font-size:15px;color:var(--text)}
  #page-marketing .mk-form{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}
  #page-marketing .mk-form label{font-size:12px;font-weight:700;color:var(--muted);display:flex;flex-direction:column;gap:4px}
  #page-marketing details summary{cursor:pointer;font-size:12px;color:var(--muted)}
  #page-marketing pre{white-space:pre-wrap;font-size:11.5px;background:#F6F8FC;border-radius:10px;padding:8px;margin:6px 0 0;max-height:220px;overflow:auto}
  #page-marketing table{width:100%;border-collapse:collapse;font-size:12.5px}
  #page-marketing td,#page-marketing th{border-bottom:1px solid var(--border);padding:6px;text-align:left;vertical-align:top}
  #page-marketing{min-width:0;max-width:100%}
  #page-marketing .card{overflow-x:auto;max-width:100%}
  #page-marketing td small{word-break:break-word}
  #page-marketing .mk-cal{max-width:100%}
  @media (max-width:640px){#page-marketing .mk-grid{grid-template-columns:1fr}
    #page-marketing .mk-cal{grid-template-columns:repeat(7,minmax(150px,1fr))}}
</style>
<script>
const MK = {tab:'bandeja', resumen:null, piezas:[], semana:0};
const MK_ESTADO = {DRAFT:'Borrador', PENDING_APPROVAL:'Por aprobar', APPROVED:'Aprobada', PUBLISHED:'Publicada',
  REJECTED:'Rechazada', FAILED:'Falló', CANCELLED:'Cancelada', PUBLISHING:'Publicando…'};
const MK_ORIGEN = {foto_real:'⟦i:camara⟧ Foto real', foto_dueno:'⟦i:cancha⟧ Foto del dueño', diseno:'⟦i:imagen⟧ Diseño de marca', ia_conceptual:'⟦i:destello⟧ IA conceptual', ia_ambientada:'⟦i:destello⟧ Foto del local ambientada con IA', video_ia:'⟦i:video⟧ Video IA del local'};
const MK_AVISO_IA = '✨ Contenido creado con IA a partir de fotos reales del local.';
function mkVideo(p){
  const v = ((p.oportunidad||{}).media||{}).video_ia; if(!v) return '';
  if(v.estado==='generando' && v.proveedor==='escenas'){
    const es = v.escenas||[], n = es.filter(e=>e.estado==='listo').length, esp = es.some(e=>e.estado==='esperando');
    return `<div class="row">⟦i:video⟧ Veo 3 está grabando 3 escenas (presentador IA, acción y tu local): ${n} de ${es.length} listas${esp?' · Veo saturado, reintentando':''}. Tarda unos minutos; se podrá aprobar cuando termine.</div>`
      + (v.linea ? `<div class="row">⟦i:megafono⟧ Dirá: “${esc(v.linea)}”</div>` : '');
  }
  if(v.estado==='generando') return v.proveedor==='veo'
    ? (v.veo_intentos && !v.operacion
        ? `<div class="row">⟦i:video⟧ Veo de Google está saturado; reintento ${v.veo_intentos} de 4 en unos minutos (si no responde, se arma en casa).</div>`
        : `<div class="row">⟦i:video⟧ Veo de Google está generando el video del local… suele tardar de 1 a 6 minutos; se podrá aprobar cuando termine.</div>`)
    : `<div class="row">⟦i:video⟧ Armando el video (fotos con movimiento y música)… tarda alrededor de un minuto; se podrá aprobar cuando termine.</div>`;
  if(v.estado==='listo'){
    const mus = v.musica==='drive' ? `⟦i:musica⟧ ${esc(v.musica_nombre||'Mi música')}` : '⟦i:musica⟧ Música original';
    const tipo = v.proveedor==='escenas' ? `⟦i:destello⟧ Video IA por escenas (${(v.escenas_hechas||[]).join(' + ')}) · Veo de Google`
      : v.proveedor==='veo' ? '⟦i:destello⟧ Video generado por Veo de Google' : '⟦i:video⟧ Video armado con las fotos (no generado por IA)';
    const aviso = v.nota_veo ? `<div class="row">⟦i:alerta⟧ Veo no pudo generarlo (${esc(v.nota_veo)}); se armó en casa con las fotos.</div>` : '';
    return aviso+`<div class="row">${tipo} · ${mus}</div>`+mkVideoTag(v);
  }
  if(v.estado==='fallo') return `<div class="row">⟦i:video⟧ No se pudo generar el video (${esc(v.motivo||'')}); se publicará con la foto.</div>`;
  return '';
}
function mkVideoTag(v){
  return /^https:\/\/[^"'<>\s]+$/.test(v.url||'') ? `<video class="mk-img" src="${v.url}" controls playsinline preload="metadata"></video>` : '';
}
function mkFecha(s){ if(!s) return '—'; const d=new Date(s); return d.toLocaleString(IDIOMA,{weekday:'short',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'}); }
function mkLocalInput(s){ const d=s?new Date(s):new Date(Date.now()+3600e3); const p=n=>String(n).padStart(2,'0');
  return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`; }
async function mkApi(ruta, cuerpo){
  const r = await fetch('/admin/api/mkt'+ruta, cuerpo===undefined ? {headers:headers()} : {method:'POST',headers:headers(),body:JSON.stringify(cuerpo)});
  if(r.status===401){ salir(); throw new Error('sesión'); }
  const j = await r.json().catch(()=>({}));
  if(!r.ok){ const m = typeof j.detail==='string' ? j.detail : (j.detail&&j.detail[0]&&j.detail[0].msg) || 'Error'; toast(m); throw new Error(m); }
  return j;
}
async function mkCargar(){
  const box = document.getElementById('mkBox'); if(!box) return;
  try{
    MK.resumen = await mkApi('');
    const desde = new Date(Date.now()-30*864e5).toISOString();
    MK.piezas = (await mkApi('/piezas?desde='+encodeURIComponent(desde))).piezas;
  }catch(e){ return; }
  mkRender();
}
function mkBar(){
  const R = MK.resumen, c = R.config;
  const pill = (ok, txt, warn) => `<span class="mk-pill ${ok?'ok':(warn?'warn':'no')}">${txt}</span>`;
  return `<div class="mk-bar">
    ${pill(c.activo, c.activo?'● Agente activo':'○ Agente apagado')}
    ${pill(c.modo==='aprobar', c.modo==='aprobar'?'Modo: aprobación humana':'Modo: automático validado', true)}
    ${c.pausa?pill(false,'⟦i:pausa⟧ Publicación en pausa'):''}
    ${pill(R.facebook_listo, R.facebook_listo?'Facebook conectado':'Facebook sin token')}
    ${pill(R.instagram_listo, R.instagram_listo?'Instagram conectado':'Instagram apagado', true)}
    ${pill(R.ia, R.ia?'IA disponible':'Sin IA: reglas + plantillas', true)}
    ${pill(R.atribucion.length===3, R.atribucion.length===3?'Atribución de reservas lista':'Falta SQL de atribución', true)}
    ${R.agente_viejo_activo?pill(false,'⟦i:alerta⟧ El agente de calendario fijo sigue activo'):''}
    <span style="flex:1"></span>
    <select id="mkPais" style="width:auto">${['PE','BO','EC'].map(p=>`<option ${c.paises.includes(p)?'':'disabled'}>${p}</option>`).join('')}</select>
    <button class="mk-tab" onclick="mkCorrer()">⟦i:play⟧ Correr ahora</button>
  </div>`;
}
function mkRender(){
  const box = document.getElementById('mkBox'); if(!box) return;
  const n = MK.resumen.conteo;
  const tabs = [['bandeja',`Por aprobar (${n.PENDING_APPROVAL||0})`],['calendario','Calendario'],['publicadas',`Publicadas (${n.PUBLISHED||0})`],
    ['rechazadas',`Rechazadas / fallidas (${(n.REJECTED||0)+(n.FAILED||0)})`],['estrategia','Estrategia y aprendizajes'],['config','Configuración'],['bitacora','Bitácora']];
  let cuerpo = '';
  if(MK.tab==='bandeja') cuerpo = mkGrid(MK.piezas.filter(p=>p.status==='PENDING_APPROVAL'||p.status==='APPROVED'), 'No hay piezas pendientes. El agente crea las del día a la hora de planificación.');
  if(MK.tab==='publicadas') cuerpo = mkGrid(MK.piezas.filter(p=>p.status==='PUBLISHED'), 'Aún no hay publicaciones.');
  if(MK.tab==='rechazadas') cuerpo = mkGrid(MK.piezas.filter(p=>['REJECTED','FAILED'].includes(p.status)), 'Nada rechazado ni fallido.');
  if(MK.tab==='calendario') cuerpo = mkCalendario();
  if(MK.tab==='estrategia') cuerpo = mkEstrategia();
  if(MK.tab==='config') cuerpo = mkConfig();
  if(MK.tab==='bitacora'){ cuerpo = '<div id="mkLogs" class="card">Cargando…</div>'; setTimeout(mkLogs,0); }
  box.innerHTML = mkBar() + `<div class="mk-tabs">${tabs.map(([k,l])=>`<button class="mk-tab ${MK.tab===k?'on':''}" onclick="MK.tab='${k}';mkRender()">${l}</button>`).join('')}</div>` + cuerpo;
  box.querySelectorAll('img[data-mk]').forEach(mkImagen);
  if(MK.tab==='config') mkEnlazarVideo();
  // Un video en curso se arma en el servidor (~1 min): la bandeja se refresca sola hasta que esté.
  clearTimeout(MK._tVideo);
  if(MK.tab==='bandeja' && MK.piezas.some(p=>(((p.oportunidad||{}).media||{}).video_ia||{}).estado==='generando'))
    MK._tVideo = setTimeout(()=>{ if(MK.tab==='bandeja' && document.getElementById('mkBox')) mkCargar(); }, 20000);
}
function mkGrid(lista, vacio){
  if(!lista.length) return `<div class="card">${vacio}</div>`;
  return `<div class="mk-grid">${lista.map(mkCard).join('')}</div>`;
}
async function mkImagen(img){
  try{ const j = await mkApi('/pieza/'+img.dataset.mk+'/imagen'); img.src = j.imagen; }catch(e){}
}
function mkMetricas(m){
  if(!m) return '';
  const k = (lbl,v)=> v==null?'':`<div>${lbl}<b>${v}</b></div>`;
  return `<div class="mk-kv">${k('Alcance',m.alcance)}${k('Interacciones',m.interacciones)}${k('Engagement',m.engagement_rate!=null?(m.engagement_rate*100).toFixed(1)+'%':null)}
    ${k('Clics enlace',m.clics_link)}${k('Reservas',m.reservas_atribuidas)}${k('Comentarios',m.comentarios)}${k('Compartidos',m.compartidos)}</div>`;
}
function mkCard(p){
  const op = p.oportunidad||{}, v = p.validacion||{};
  const editable = ['PENDING_APPROVAL','REJECTED','FAILED','APPROVED'].includes(p.status);
  const texto = (p.body||'').split('\n\n').filter(x=>!x.includes(p.link_url||'\u0000') && !x.trim().startsWith('#') && x.trim()!==MK_AVISO_IA).join('\n\n');
  const acts = [];
  const generando = (((p.oportunidad||{}).media||{}).video_ia||{}).estado==='generando';
  if(p.status==='PENDING_APPROVAL' && !generando) acts.push(`<button class="pri" onclick="mkAccion('${p.id}','aprobar')">✓ Aprobar</button>`);
  if(['PENDING_APPROVAL','APPROVED'].includes(p.status)) acts.push(`<button onclick="mkAccion('${p.id}','publicar')">⟦i:enviar⟧ Publicar ya</button>`);
  const vid = (((p.oportunidad||{}).media||{}).video_ia||{}).estado;
  const vidIa = (((p.oportunidad||{}).media||{}).video_ia||{}), mi = (MK.resumen||{}).media_ia||{};
  const rehacerVeo = vid==='listo' && ['veo','escenas'].includes(mi.motor_efectivo) && vidIa.proveedor!==mi.motor_efectivo;
  if(['ia_ambientada','video_ia'].includes(p.media_origen) && (!['generando','listo'].includes(vid) || rehacerVeo) && ['PENDING_APPROVAL','APPROVED','FAILED','REJECTED'].includes(p.status))
    acts.push(`<button onclick="mkAccion('${p.id}','video')">${rehacerVeo?(mi.motor_efectivo==='escenas'?'⟦i:video⟧ Rehacer con presentador IA':'⟦i:video⟧ Rehacer con Veo'):'⟦i:video⟧ Hacer video'}</button>`);
  if(['PENDING_APPROVAL','APPROVED','FAILED'].includes(p.status)) acts.push(`<button onclick="mkReprogramar('${p.id}')">⟦i:calendario⟧ Reprogramar</button>`);
  if(editable) acts.push(`<button onclick="mkGuardar('${p.id}')">⟦i:guardar⟧ Guardar edición</button>`);
  if(p.status!=='PUBLISHED') acts.push(`<button onclick="mkAccion('${p.id}','regenerar')">⟦i:refrescar⟧ Otra versión</button>`);
  if(['PENDING_APPROVAL','APPROVED','FAILED'].includes(p.status)) acts.push(`<button class="dan" onclick="mkRechazar('${p.id}')">✕ Rechazar</button>`);
  if(['PENDING_APPROVAL','APPROVED','FAILED','REJECTED'].includes(p.status)) acts.push(`<button class="dan" onclick="mkAccion('${p.id}','cancelar')">Cancelar</button>`);
  const f = (id,val,tope)=>`<input id="mk_${id}_${p.id}" value="${esc(val||'').replace(/"/g,'&quot;')}" maxlength="${tope}" ${editable?'':'disabled'}>`;
  return `<div class="mk-card">
    <div class="mk-meta"><span class="st st-${p.status}">${MK_ESTADO[p.status]||p.status}</span>
      <span class="mk-tag">${p.platform}</span><span class="mk-tag">${p.audiencia==='duenos'?'Dueños':'Jugadores'}</span>
      <span class="mk-tag">⟦i:etiqueta⟧ ${esc(p.objetivo)} · KPI ${esc(p.kpi)}</span>${p.zona?`<span class="mk-tag">⟦i:pin⟧ ${esc(p.zona)}</span>`:''}
      <span class="mk-tag">${MK_ORIGEN[p.media_origen]||''}</span><span class="mk-tag">${{ia:'⟦i:lapiz⟧ Copy IA', banco:'⟦i:lapiz⟧ Plantilla'}[(p.fuente||'').split('+')[0]]||esc(p.fuente)}${(p.fuente||'').includes('editado')?' · editado':''}</span></div>
    <img class="mk-img" data-mk="${p.id}" alt="">${mkVideo(p)}
    <div class="row">⟦i:reloj⟧ ${p.status==='PUBLISHED'?'Publicada '+mkFecha(p.published_at):'Programada '+mkFecha(p.scheduled_at)}
      ${/^https:\/\/[^"'<>\s]+$/.test(p.permalink||'')?` · <a href="${p.permalink}" target="_blank" rel="noopener">ver post</a>`:''}</div>
    <div class="mk-why"><b>¿Por qué?</b> ${esc(op.por_que||op.razon||'')}</div>
    ${(v.errores||[]).length?`<div class="mk-err"><b>No pasa la validación:</b><br>${v.errores.map(esc).join('<br>')}</div>`:''}
    ${p.error?`<div class="mk-err">${esc(p.error)}</div>`:''}
    ${p.motivo_rechazo && p.status==='REJECTED' && !(v.errores||[]).length?`<div class="mk-err">${esc(p.motivo_rechazo)}</div>`:''}
    ${f('title',p.title,36)}${f('subtitle',p.subtitle,80)}${f('etiqueta',p.etiqueta,14)}
    <textarea id="mk_texto_${p.id}" ${editable?'':'disabled'}>${esc(texto)}</textarea>
    ${f('call_to_action',p.call_to_action,90)}
    <div class="row">⟦i:enlace⟧ ${esc(p.link_url||'')} · ${(p.hashtags||[]).map(esc).join(' ')}</div>
    ${mkMetricas(p.metricas)}
    <details><summary>Datos reales que respaldan la pieza</summary><pre>${esc(JSON.stringify(p.hechos,null,2))}</pre>
      ${(p.targets||[]).length?`<div class="row">Canchas asociadas: ${p.targets.map(t=>esc(t.cancha_id)+(t.rol==='destacada'?' ⟦i:estrella⟧':'')).join(', ')}</div>`:''}</details>
    <div class="mk-acts">${acts.join('')}</div>
  </div>`;
}
async function mkAccion(id, accion, extra){
  try{ await mkApi('/pieza/'+id+'/'+accion, extra||{}); toast('Listo'); }catch(e){ return; }
  mkCargar();
}
async function mkGuardar(id){
  const g = k => document.getElementById(`mk_${k}_${id}`).value;
  try{ const j = await mkApi('/pieza/'+id+'/editar', {title:g('title'), subtitle:g('subtitle'), etiqueta:g('etiqueta'), texto:g('texto'), call_to_action:g('call_to_action')});
    toast(j.pieza.status==='PENDING_APPROVAL'?'Guardado y validado ✓':'Guardado, pero no pasa la validación'); }catch(e){ return; }
  mkCargar();
}
async function mkRechazar(id){
  const m = await modalConfirmar('¿Rechazar esta pieza?', 'No se publicará.', 'Rechazar', {peligro:true,
    campo:{etiqueta:'Motivo (ayuda al agente a aprender)', tipo:'textarea', opcional:true}});
  if(m!==null) mkAccion(id,'rechazar',{motivo:m});
}
async function mkReprogramar(id){
  const p = MK.piezas.find(x=>x.id===id);
  const v = await modalConfirmar('Reprogramar la pieza', '', 'Reprogramar', {campo:{etiqueta:'Nueva fecha y hora (la de tu navegador)', tipo:'datetime-local', valor:mkLocalInput(p&&p.scheduled_at)}});
  if(!v) return;
  const d = new Date(v); if(isNaN(d)) { toast('Fecha inválida'); return; }
  mkAccion(id,'reprogramar',{cuando:d.toISOString()});
}
async function mkCorrer(){
  const pais = document.getElementById('mkPais').value;
  toast('Analizando datos y creando piezas…');
  try{ const j = await mkApi('/correr',{pais}); toast(`${j.piezas.length} pieza(s) creada(s) (${j.fuente==='ia'?'IA':'reglas'})`); }catch(e){ return; }
  MK.tab='bandeja'; mkCargar();
}
function mkCalendario(){
  const ini = new Date(); ini.setHours(0,0,0,0); ini.setDate(ini.getDate()-((ini.getDay()+6)%7)+7*MK.semana);
  const dias = [...Array(7)].map((_,i)=>{ const d=new Date(ini); d.setDate(d.getDate()+i); return d; });
  const visibles = MK.piezas.filter(p=>!['CANCELLED'].includes(p.status));
  const col = d => { const fin = new Date(d); fin.setDate(fin.getDate()+1);
    const ev = visibles.filter(p=>{ const t=new Date(p.published_at||p.scheduled_at||p.created_at); return t>=d && t<fin; })
      .sort((a,b)=>new Date(a.published_at||a.scheduled_at)-new Date(b.published_at||b.scheduled_at));
    return `<div class="mk-dia"><h4>${d.toLocaleDateString(IDIOMA,{weekday:'long',day:'2-digit',month:'short'})}</h4>
      ${ev.map(p=>`<div class="mk-ev" onclick="MK.tab='${p.status==='PUBLISHED'?'publicadas':(['REJECTED','FAILED'].includes(p.status)?'rechazadas':'bandeja')}';mkRender()">
        <span class="st st-${p.status}">${MK_ESTADO[p.status]}</span><br>${new Date(p.published_at||p.scheduled_at).toLocaleTimeString(IDIOMA,{hour:'2-digit',minute:'2-digit'})} · ${esc(p.title||'')}<br>
        <small>${p.platform} · ${p.audiencia==='duenos'?'dueños':'jugadores'}</small></div>`).join('')||'<small style="color:var(--muted)">—</small>'}</div>`; };
  return `<div class="mk-bar"><button class="mk-tab" onclick="MK.semana--;mkRender()">← Semana anterior</button>
    <button class="mk-tab" onclick="MK.semana=0;mkRender()">Esta semana</button><button class="mk-tab" onclick="MK.semana++;mkRender()">Semana siguiente →</button></div>
    <div class="mk-cal">${dias.map(col).join('')}</div>`;
}
function mkEstrategia(){
  const R = MK.resumen;
  const ins = R.insights.length ? `<table><tr><th>Aprendizaje</th><th>Confianza</th><th>Muestras</th></tr>${R.insights.map(i=>`<tr><td>${esc(i.enunciado)}</td><td>${(i.confianza*100).toFixed(0)}%</td><td>${i.muestras}</td></tr>`).join('')}</table>`
    : '<p class="row">Aún no hay aprendizajes: se calculan cada lunes cuando hay al menos 8 publicaciones medidas.</p>';
  const est = R.estrategias.map(e=>`<tr><td>${esc(e.fecha)} · ${esc(e.pais)}</td><td>${e.fuente==='ia'?'IA':'reglas'}</td>
    <td>${(e.oportunidades||[]).map(o=>`<b>${esc(o.tipo)}</b> (${esc(o.audiencia)}, ${esc(o.objetivo)}): ${esc(o.por_que||o.razon)}`).join('<br>')}</td></tr>`).join('');
  return `<div class="card"><h3>Aprendizajes vigentes</h3>${ins}</div><br>
    <div class="card"><h3>Estrategia de los últimos días</h3><table><tr><th>Día</th><th>Fuente</th><th>Oportunidades elegidas</th></tr>${est||'<tr><td colspan=3>Sin corridas aún.</td></tr>'}</table></div>`;
}
function mkConfig(){
  const c = MK.resumen.config, mi = MK.resumen.media_ia||{};
  const chk = (k,l)=>`<label><span><input type="checkbox" id="mkc_${k}" style="width:auto" ${c[k]?'checked':''}> ${l}</span></label>`;
  const num = (k,l,min,max,step)=>`<label>${l}<input type="number" id="mkc_${k}" value="${c[k]}" min="${min}" max="${max}" step="${step||1}"></label>`;
  return `<div class="card"><div class="mk-form">
    ${chk('activo','Agente activo (reemplaza al calendario fijo)')}
    <label>Modo<select id="mkc_modo"><option value="aprobar" ${c.modo==='aprobar'?'selected':''}>Aprobación humana</option>
      <option value="auto_validado" ${c.modo==='auto_validado'?'selected':''}>Automático validado (fase 6)</option></select></label>
    ${chk('pausa','⟦i:pausa⟧ Pausar toda publicación (freno de emergencia)')}
    <label>Hora de planificación (hora local)<input id="mkc_hora_plan" value="${c.hora_plan}"></label>
    <label>Países (coma)<input id="mkc_paises" value="${c.paises.join(',')}"></label>
    <label>Redes (coma)<input id="mkc_plataformas" value="${c.plataformas.join(',')}"></label>
    ${num('posts_dia','Piezas por día',1,3)}
    ${num('auto_max_dia','Tope diario en modo automático',0,5)}
    ${num('umbral','Canchas reservables por zona para vender disponibilidad',1,200)}
    ${num('mix_baja','% dueños con poca oferta (0-1)',0,1,0.05)}
    ${num('mix_alta','% dueños con oferta suficiente (0-1)',0,1,0.05)}
    <label>Tono<select id="mkc_tono">${['cercano','divertido','informativo','motivador'].map(t=>`<option ${c.tono===t?'selected':''}>${t}</option>`).join('')}</select></label>
    ${chk('destacar_pro','Destacar locales Pro por nombre')}
    ${chk('arte_ia','Permitir arte IA conceptual (si no hay fotos reales)')}
  </div>
  <h3 style="margin-top:18px">Locales Pro con IA</h3>
  <p class="row">Solo locales cuyo dueño tiene ⟦MARCA⟧ Pro y con “Destacar locales Pro” encendido. La IA ambienta las fotos REALES del dueño
    (jugadores, luz; el lugar no cambia) y cada pieza dice que se creó con IA. Uso del mes: <b>${mkUsoPro()}</b></p>
  <div class="mk-form">
    ${num('pro_cupo_mes','Publicaciones por local Pro al mes (0 = ninguna)',0,30)}
    ${num('pro_max_dia','Máximo de piezas Pro extra por día',0,3)}
    ${chk('ia_ambientar','Ambientar con IA las fotos reales del local (OpenAI)')}
    ${chk('video_ia','Además, hacer un video del local')}
    <label>Motor del video<select id="mkc_video_motor">
      <option value="movimiento" ${c.video_motor!=='veo'?'selected':''}>En casa · fotos con movimiento y música (gratis)</option>
      <option value="veo" ${c.video_motor==='veo'?'selected':''} ${mi.veo_disponible?'':'disabled'}>Veo de Google · una toma del local (≈ $ ${(mi.costo_veo||0).toFixed(2)} c/u)${mi.veo_disponible?'':' — falta GEMINI_API_KEY'}</option>
      <option value="escenas" ${c.video_motor==='escenas'?'selected':''} ${mi.veo_disponible?'':'disabled'}>Veo 3 por escenas · presentador IA + acción + tu local (≈ $ ${((mi.costo_veo||0)*3).toFixed(2)} c/u)</option></select></label>
    <label>Duración del video<select id="mkc_video_seg">${[8,12,16].map(n=>`<option value="${n}" ${c.video_seg===n?'selected':''}>${n} s</option>`).join('')}</select></label>
    ${num('media_tope_usd','Tope de gasto IA al mes (USD)',0,1000,1)}
    ${num('costo_imagen','Costo por imagen (USD)',0,5,0.01)}
    ${num('costo_video_seg','Costo de Veo por segundo (USD)',0,5,0.01)}
  </div>
  <p class="row">Gastado este mes: <b>$ ${(MK.resumen.media_ia||{}).usd||0}</b> de $ ${(MK.resumen.media_ia||{}).tope_usd||0}
    · ${(MK.resumen.media_ia||{}).imagenes||0} imágenes · ${(MK.resumen.media_ia||{}).videos||0} videos
    ${(MK.resumen.media_ia||{}).disponible?'':' · ⟦i:alerta⟧ falta OPENAI_API_KEY en este ambiente'}.
    El costo por imagen es estimado: confírmalo con el precio vigente de OpenAI.
    Video: “En casa” lo arma el servidor con las fotos (gratis; la duración aplica a este motor). “Veo de Google” anima la foto ambientada
    (clip de 8 s, modelo <code>${esc(mi.veo_modelo||'')}</code>) y le pone logo, intro, cierre y música; “Veo 3 por escenas” hace 3 tomas
    con sonido —un presentador ficticio que habla como vocero de la marca y solo dice el título y subtítulo ya validados, gente jugando y tu local real— con subtítulos (el texto avisa que el presentador es IA); se cobra por segundo
    (confirma el precio vigente en Google AI Studio). Si Veo falla, no alcanza el tope o tarda más de 20 min, el video se arma en casa.
    ${['veo','escenas'].includes(c.video_motor) && mi.motor_efectivo==='movimiento' ? '<br>⟦i:alerta⟧ Elegiste Veo pero falta GEMINI_API_KEY en este ambiente: se usa “En casa”.' : ''}</p><div class="mk-acts" style="margin-top:14px"><button class="pri" onclick="mkGuardarConfig()">Guardar configuración</button></div></div>`;
}
function mkEnlazarVideo(){
  const v = document.getElementById('mkc_video_ia'), a = document.getElementById('mkc_ia_ambientar');
  if(!v || !a) return;
  v.onchange = ()=>{ if(v.checked) a.checked = true; };          // el video parte de la foto ambientada
  a.onchange = ()=>{ if(!a.checked) v.checked = false; };
}
function mkUsoPro(){
  const u = MK.resumen.pro_uso||{}, cupo = MK.resumen.config.pro_cupo_mes;
  const filas = Object.entries(u).flatMap(([pais,m])=>Object.entries(m).map(([k,n])=>`${esc(k)} ${n}/${cupo}`));
  return filas.length ? filas.join(' · ') : 'aún sin piezas Pro este mes';
}
async function mkGuardarConfig(){
  const g = k => document.getElementById('mkc_'+k);
  const cuerpo = {activo:g('activo').checked, modo:g('modo').value, pausa:g('pausa').checked, hora_plan:g('hora_plan').value,
    paises:g('paises').value.split(',').map(s=>s.trim().toUpperCase()).filter(Boolean), plataformas:g('plataformas').value.split(',').map(s=>s.trim().toLowerCase()).filter(Boolean),
    posts_dia:+g('posts_dia').value, auto_max_dia:+g('auto_max_dia').value, umbral:+g('umbral').value, mix_baja:+g('mix_baja').value, mix_alta:+g('mix_alta').value,
    tono:g('tono').value, destacar_pro:g('destacar_pro').checked, arte_ia:g('arte_ia').checked,
    ia_ambientar:g('ia_ambientar').checked, video_ia:g('video_ia').checked, video_seg:+g('video_seg').value, video_motor:g('video_motor').value,
    pro_cupo_mes:+g('pro_cupo_mes').value, pro_max_dia:+g('pro_max_dia').value, media_tope_usd:+g('media_tope_usd').value,
    costo_imagen:+g('costo_imagen').value, costo_video_seg:+g('costo_video_seg').value};
  if(cuerpo.modo==='auto_validado' && !await modalConfirmar('¿Activar el modo automático?', 'El agente publica sin revisión humana las piezas que pasan todos los controles.', 'Activar')) return;
  try{ await mkApi('/config', cuerpo); toast('Configuración guardada'); }catch(e){ return; }
  mkCargar();
}
async function mkLogs(){
  const box = document.getElementById('mkLogs'); if(!box) return;
  try{ const j = await mkApi('/logs');
    box.innerHTML = `<table><tr><th>Cuándo</th><th>Agente</th><th>Acción</th><th>Detalle</th></tr>${j.logs.map(l=>`<tr><td>${mkFecha(l.created_at)}</td><td>${esc(l.agente)}</td>
      <td>${l.nivel!=='info'?'⟦i:alerta⟧ ':''}${esc(l.accion)}</td><td><small>${esc(JSON.stringify(l.detalle)).slice(0,300)}</small></td></tr>`).join('')}</table>`;
  }catch(e){}
}
</script>
""").replace('⟦MARCA⟧', MARCA)

SECCION = f"""    <section id="page-marketing" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Crecimiento</div>
        <h1 class="page-h">Marketing IA</h1>
        <p class="page-sub">El agente analiza los datos reales de {MARCA}, decide qué comunicar y a quién,
          crea las piezas y las deja aquí para aprobar. Nada se publica sin pasar los controles: sin precios,
          zonas, locales ni promociones que no estén en la base.</p>
      </div>
      <div id="mkBox"><div class="card">Cargando…</div></div>
    </section>
"""

BOTON = """      <button class="topnav-tab" data-sec="marketing" onclick="mostrarSeccion('marketing')" title="Marketing IA"><span class="ico">⟦i:megafono⟧</span> <span class="tx">Marketing IA</span></button>
"""


def inyectar(html: str) -> str:
    """Agrega botón, sección, estilos y script a la torre (idempotente)."""
    if 'id="page-marketing"' in html:
        return html
    html = html.replace("""      <button class="topnav-tab" data-sec="pruebas" """, BOTON + """      <button class="topnav-tab" data-sec="pruebas" """, 1)
    html = html.replace("""    <section id="page-pruebas" class="page" """, SECCION + """    <section id="page-pruebas" class="page" """, 1)
    html = html.replace("comunicacion:'Comunicación', pruebas:'Pruebas'};", "comunicacion:'Comunicación', marketing:'Marketing IA', pruebas:'Pruebas'};", 1)
    html = html.replace("  if(sec==='pruebas') cargarSeguridad();", "  if(sec==='pruebas') cargarSeguridad();\n  if(sec==='marketing') mkCargar();", 1)
    return html.replace("</body>\n</html>", BLOQUE + "</body>\n</html>", 1)
