# Auditoría Integral y Plan de Mejoras Web v4 — `pg.ebim.pe` (CanchaLibre)

**Fecha:** 21 de diciembre de 2026  
**Rama base auditada:** `claude/apk-google-maps-setup-fvpl9w` (`bd84fe3`, `origin = dcalagua/canchas-app-lima`)  
**Entorno auditado en vivo:** `https://pg.ebim.pe` (Desktop `1440×900` + Mobile `390×844`, con y sin GPS, Lima y fuera de radio) + auditoría estática completa de `backend/growth/web/`, `backend/growth/propiedad/panel.py`, `backend/growth/db/pg.py`, `backend/growth/correos.py` y `backend/growth/legal/`.

> **Regla obligatoria de repositorio y ramas:**
> - El **ÚNICO** repositorio oficial es **`dcalagua/canchas-app-lima`** (`origin`). Nunca trabajar ni hacer push/PR contra `edumorenoebim/canchas-app-lima`.
> - Base y destino de PR/merge: **`claude/apk-google-maps-setup-fvpl9w`** (QAS/dev → `pg.ebim.pe`). **NO tocar `prd` ni producción** sin autorización expresa del director.
> - Paleta oficial estricta: azul `#3056ED`, `#2442C4`, `#E3E8FF`, `#F3F5FF`, tintas `#1B2140`/`#5A6278`, bordes `#E5E9F5`, fondo `#F6F8FC`/`#FFFFFF`, verde `#16804A` solo para estados positivos/verificación. Cero estilos oscuros heredados de v1/v2 y cero menciones a competidores en la UI.

---

## 0. Hallazgo Crítico de Infraestructura en Vivo (`pg.ebim.pe`) — ¡Acción Inmediata de Ops + Código!

Durante el barrido en vivo sobre `https://pg.ebim.pe` se detectó un fallo activo en QAS que explica tanto la lentitud severa como la ausencia total de locales registrados:

| Endpoint en vivo (`pg.ebim.pe`) | HTTP | TTFB real medido | Cuerpo / Efecto |
| --- | --- | --- | --- |
| `GET /health` | `200` | `3.83 s` | `{"ok": true, "db": "error"}` |
| `GET /` | `200` | `7.54 – 13.48 s` | `0` locales registrados, `0` academias (solo OSM local) |
| `GET /tenis` | `200` | `11.36 – 15.36 s` | `0` locales de tenis, `0` torneos |
| `GET /marketplace` | `200` | `5.81 s` | `0` productos |
| `GET /web/descubrir?lat=-12.119&lng=-77.030` | `200` | `5.82 s` | Devuelve solo OSM local tras timeout DB |
| `GET /ayuda` (sin DB) | `200` | `0.27 s` | Rápido (confirma que el cuello de botella es Postgres) |

**Causas raíz:**
1. **Infraestructura QAS (revisión en Railway/Supabase por el equipo):** `DATABASE_URL` en Railway QAS está fallando al conectar con Supabase QAS (proyecto pausado por inactividad, credenciales rotadas o pooler inaccesible). Restaurar esa conexión devolverá de inmediato las canchas, academias y productos reales a `pg.ebim.pe`.
2. **Código — ausencia de circuit breaker en `backend/growth/db/pg.py` y caché negativa corta en `datos.py`:** `pg.py:92` usa `connect_timeout=8` y `datos.py:304-309` explícitamente no cachea fallos (`Lo fallido no se guarda`). Si Postgres cae o demora, **cada petición** dispara múltiples reintentos bloqueantes en serie (`13.5 s` en `/`, `15.4 s` en `/tenis`). Además `HEAD /` devuelve `405 Method Not Allowed`.

---

## 1. Resumen Ejecutivo por Severidad

- **P0 — Críticos (9 bloques):** Resiliencia DB (`pg.py`), gran espacio en blanco y presupuesto vertical de `/` (`~510–530 px` antes de la 1.ª tarjeta + hueco blanco de `84–120 px` con 0 registradas en radio + doble empty state en `/canchas?deporte=academias`), basura OSM (`"Salder de Receptiones"` y +65 POIs no deportivos), `.tabbar-esp` oculto globalmente en móvil `≤899px` (`estilos_v3.py:202`), barras sticky tapadas en móvil, `/mensajes` recortado y con footer redundante, `<button>` dentro de `<a>` (HTML inválido), `paisDe()` roto para Ecuador/Bolivia en 3 formularios anfitrión, y seguridad/multi-moneda en Torre de Control (`/admin`) y `correos.py`.
- **P1 — Altos (12 bloques):** Rediseño de tarjetas OSM (quitar SVGs rotados cabeza abajo, ordenar acciones, arreglar clic en `Cómo llegar` y colisión con `#btnMapa`), compactar móvil `390px` (buscador sin textos truncados, acceso a Mensajes/Notificaciones), `/entrar` con formulario de revisor Culqi/INDECOPI colapsado por defecto, `referrerpolicy='no-referrer'` y fallback `.ini` en avatar, fichas `/reservar/{id}` y `/academia/{id}` (`#btnLlegar`, layout 2 col, scroll móvil a turnos), densidad 1440px en 14+ vistas del jugador (layouts de 2 columnas en vez de columnas angostas de 560–760px + ocultar mapa vacío en `/mis-reservas`), modernizar `/tenis` y secciones `.marca` de `/` al estilo claro v3 (manteniendo 100% cumplimiento Culqi/INDECOPI), corregir pérdida de centavos/extras y calendario sticky en modo anfitrión, y enriquecer Torre de Control (Resumen, Reclamos `grid-column:1/-1`, Cobros agrupado, búsqueda/filtros/paginación).
- **P2 — Medios / Pulido:** Unificar `/legal/*` en `ui.shell()`, limpiar tokens/emojis heredados, corregir wordmark apilado en barra anfitrión y espacio del ícono `Libro de Reclamaciones` en el pie, eliminar código/CSS muerto y dialogs nativos `alert`/`confirm`/`prompt` en `/admin`.

---

## 2. Plan de Ejecución por Olas (para `claude-2`)

### Ola 0 — Resiliencia de DB, Higiene del Repo y Fixes Relámpago P0

1. **Circuit breaker de conexión Postgres (`backend/growth/db/pg.py`):**
   - Añadir un enfriamiento breve (p. ej. `15 s` configurables por env, desactivado en tests) cuando `_nueva_pool()` falle por timeout/red, evitando que una misma request intente 3–4 conexiones de 8 s en serie.
   - Bajar `connect_timeout` de `8` a `4` segundos (o configurable vía `PG_CONNECT_TIMEOUT`).
   - En `GET /health` mantener compatibilidad (`200`), pero exponer un campo útil `db_error_hace_seg` (sin filtrar credenciales) y registrar un `HEAD /` rápido (`200`) para monitores y crawlers.
2. **Incluir en el primer commit la regla anti-fork de `CLAUDE.md`** (ya modificada en el árbol local: prohíbe cualquier operación contra `edumorenoebim/canchas-app-lima`).
3. **Bug P0 móvil `.tabbar-esp` (`backend/growth/web/estilos_v3.py:202`):**
   - Corregir `@media(max-width:899px){body.pcg-chat .tabbar,.tabbar-esp{display:none}}` a:
     ```css
     @media(max-width:899px){body.pcg-chat .tabbar,body.pcg-chat .tabbar-esp{display:none}}
     ```
   - Añadir `.cf-barra` (`jugador_cuenta.py:252`) y `.pr-pie` (`jugador_pro.py:758`) al bloque `@media(max-width:900px)` de `estilos_v3_jugador.py:92-95` con `bottom:calc(62px + env(safe-area-inset-bottom,0px))` para que no queden tapadas por `.tabbar`.
4. **Seguridad y escapes P0 (`backend/growth/correos.py`, `backend/growth/propiedad/panel.py`):**
   - `correos.py:303-305`: escapar con `escape(...)` las variables `logo`, `contacto`, `pie_emp` y `base`; validar esquema `http(s)://` en `boton[1]` (`:293`).
   - `correos.py:244-248`: corregir `_pastilla()` para que `"Pago rechazado"`, `"Pago vencido"`, `"Pago fallido"`, `"Pago cancelado"` nunca reciban pastilla verde (`_OK_BG`/`_OK_FG`).
   - `correos.py:609`: priorizar `p.moneda` histórica de la transacción en `_armar_simple` antes de consultar `moneda_billetera(email)`.
   - `propiedad/panel.py:3375, 3399-3440, 5181, 5224`: unificar una única función global `esc()` que escape `& < > " '` (eliminar las redeclaraciones locales en `:5181` y `:5224`), escapar todos los campos interpolados en `pintarStorage()` y `modalConfirmar()`, y reemplazar el literal roto `\U0001F50D` (`:3362`) por el ícono de línea `⟦i:lupa⟧`.
5. **Multi-país P0 (`anfitrion.py:2684`, `anfitrion_campeonatos.py:382`, `anfitrion_academia.py:488`, `propiedad/panel.py`):**
   - Eliminar las 3 copias locales de `paisDe(la, ln)` en JS (donde `PE` captura Quito/Guayaquil/Cuenca y frontera boliviana) e inyectar `paises._CAJAS` desde Python en un helper único `pcgPaisDe(la, ln)` con el criterio de centro más cercano (igual que `paises.py:16-41`).
   - En `propiedad/panel.py:5066, 5192, 6133, 6220, 6280, 6291, 6783`: agrupar totales de KPIs/liquidaciones por moneda (`PEN`/`USD`/`BOB`) sin sumar monedas distintas, formatear cada fila según `moneda`, y calcular el prefijo telefónico en `waLink()` según país (`+51`, `+593`, `+591`).

---

### Ola 1 — Portada (`/`), Eliminación del Espacio en Blanco, Densidad Above-the-Fold y Calidad OSM

**Objetivo medible:** Bajar el inicio de la 1.ª tarjeta de **`~510–530 px` a `≤ 320 px` en Desktop (`1440×900`)** y de **`~507–560 px` a `≤ 280 px` en Mobile (`390×844`)**, eliminar por completo el vacío de `84–120 px` cuando hay 0 registradas en el radio, y depurar la basura de OSM.

1. **Compactación del presupuesto vertical en `/` (`explorador.py`, `estilos_v3.py`, `ui.py`):**
   - Reducir el padding vertical de `.cl-banda.grande` (`estilos_v3.py:72`) de `100 px` totales a `~68–74 px` (o integrar un compacto margen `10px 0 12px`) y `.cl-fila-tabs` (`:89`) de `75 px` a `~60 px`.
   - Compactar `.expl-cab` (`estilos_v3.py:127-129, 182`): en escritorio `h1` conciso en una línea (`margin: 10px 0 2px`, `font-size: clamp(20px, 2vw, 24px)`) con subtítulo breve; en móvil `≤640px` `h1` de `18px` en máx. 2 líneas (y ocultar `.sub` redundante en `≤480px` para que el catálogo abra inmediatamente).
   - **Buscador móvil 390px:** En `≤640px`, en vez de 3 columnas comprimidas donde todo se corta (`"Explora zonas,..." | "Agrega f..." | "¿A qué..."`), mostrar una **pastilla unificada estilo Airbnb** (`"¿Dónde y cuándo quieres jugar?"` + lupa azul) que al tocar despliega limpiamente los 3 campos (o mantiene inputs completos en sheet/expandible).
   - **Fusionar `.ubic-mini` y `.expl-barra` en UNA sola franja horizontal compacta** (`display:flex; justify-content:space-between; align-items:center; gap:12px; padding:8px 0; min-height:0`): a la izquierda ubicación + selector de radio (`10 km ▾`); a la derecha conteo (`N locales`) + `Ordenar por`. Ahorro directo: **`~54 px`**.
   - Reducir `.tit` del primer bloque visible (`margin: 10px 0 12px` en vez de `26px 0 16px`).
2. **Arreglar el vacío blanco con 0 locales registrados en el radio + estados vacíos (`explorador.py:45, 146, 159, 183-189, 1138-1195`, `estilos_v3.py:356-357`):**
   - Eliminar la regla rota `.expl-barra:empty{display:none}` y alternar explícitamente `.vacia` en JS cuando `nr === 0` (y ocultar `.expl-orden` cuando `nr <= 1`).
   - Separar en `aplicar()` el conteo de tarjetas **registradas** (`nr`) vs **descubiertas OSM/Google** (`nd`).
   - Si `nr === 0` y existen locales registrados fuera del radio actual, mostrar un **banner compacto de 1 línea** (fondo `#F3F5FF`, borde `#E3E8FF`, padding `12px 16px`, `border-radius: 14px`) sin desperdiciar espacio vertical:
     - Texto: *"Aún no hay canchas con reserva instantánea a {radio} km de ti."*
     - Botones inline compactos: **"Ampliar a 30 km"** (si hay locales a ≤30 km) + **"Ver todas las canchas verificadas"** (desactiva filtro de radio y muestra el catálogo verificado).
   - Si `todas` está completamente vacío (caso sin locales en BD o sin conexión), **NO renderizar** el botón gigante de `1,280 px` `"Abrir CanchaLibre en Google Play"` ni dejar un bloque vacío gigante: mostrar una tarjeta limpia centrada (`max-width: 560px`, padding `20px 24px`, `width: auto` en botones) con dos acciones: **"Publicar mi cancha"** (`/anfitrion/nueva`) y **"Abrir app"** (`PLAY_URL`), e inmediatamente debajo `"Más canchas cerca de ti"` si hay OSM.
   - **Corregir doble empty state en `/canchas?deporte=academias` (`explorador.py:1164-1188`):** cuando `acads` está vacío, NO mostrar también `#vacio` (`"No hay academias con esa búsqueda"`) cuando el usuario no ha buscado nada; dejar un único empty state centrado (`max-width: 560px`) con botones `width: auto`.
3. **Arreglar skeletons rotos en `#descubiertas` (`explorador.py:582`, `estilos_v3.py`):**
   - Reemplazar `<span class="skel"></span>` (que hoy pintan 3 pastillitas grises flotantes) por 4 tarjetas skeleton con `aspect-ratio: 4/3` + 2 barras de texto shimmer, respetando `.lst-grid`.
4. **Calidad de datos OSM (`backend/growth/web/osm.py:45-92, 122-184`, `descubrir.py:21, 458`):**
   - Limpiar duplicados en `EXCLUIDAS_EXTRA` (`"loza multideportiva"` x2 → añadir variantes `"losa"` y `"loza"`).
   - Añadir exclusiones explícitas para locales no deportivos / institucionales / escolares detectados en el dataset real: `"salon"`, `"salón"`, `"salder"`, `"recepcion"`, `"recepción"`, `"reception"`, `"evento"`, `"feria"`, `"escuela"`, `"unidad educativa"`, `"colegio"`, `"hospital"`, `"subalcaldia"`, `"subalcaldía"`, `"alcaldia"`, `"alcaldía"`, `"capilla"`, `"iglesia"`, `"parroquia"`, `"mercado"`, `"biblioteca"`, `"cochera"`, `"propietarios"`, `"saco oliveros"`, `"ministerio"`, `"mincetur"`, `"mtc"`, `"suboficiales"`, `"militar"`.
   - Añadir denylist por `osm_id` (incluyendo `w437677690` — *"Salder de Receptiones"*).
   - Regenerar/filtrar en tiempo de carga o regenerar `osm_canchas.json.gz` y agregar test unitario en `tests/` asegurando que `"Salder de Receptiones"` y POIs escolares/hospitalarios quedan excluidos.
   - Sincronizar `#selRadio` con `/web/descubrir`: enviar `radio_m` (tope razonable, p. ej. `5000`–`30000` para OSM) para que ampliar a `20 km` o `30 km` sí devuelva resultados OSM en ese radio.
5. **Rediseño limpio de tarjetas OSM y colisión con `#btnMapa` (`estilos_v2.py:60-63`, `explorador.py:523-532`, `ui.py:706`, `estilos_v3.py:155, 192`):**
   - **Quitar rotaciones/volteos absurdos** (`scaleX(-1)`, `rotate(180deg)`, `scaleY(-1)` en `estilos_v2.py:60-63`). Cuando una tarjeta OSM no tiene foto real, renderizar una **cabecera visual limpia por deporte** (fondo degradado suave de la familia del deporte/marca o ilustración sin girar/invertir, con ícono de deporte centrado, etiqueta de distrito/distancia y badge discreto `"Sin registrar"`).
   - **Limpiar `.l3` de tarjetas OSM:** convertir `.l3` a `display:flex; flex-wrap:wrap; gap:6px; align-items:center`, mostrar máximo **2 pastillas limpias en una sola línea** (`¿Es tuya? Reclámala` con estilo principal suave + `Cómo llegar` con el atributo `.ir` en **toda** la pastilla, no solo en el `<span>` interno) y dejar el clic de la tarjeta abriendo `/lugar/...` (eliminar el 3.er botón redundante `"Reservar en la app"` que forzaba el wrap a 2 líneas).
   - Omitir `<div class="l2"></div>` vacío cuando `c.direccion` esté vacío; pasar estilos inline de `.osm-atrib` a CSS.
   - **Eliminar solapamiento de `#btnMapa` (`Mostrar mapa` / `Mostrar lista`):** añadir `padding-bottom: 84px` al contenedor `.lista` / `#descubiertas`, y en modo split-map anclar `Mostrar lista` con margen limpio sobre el mapa (o en la esquina inferior izquierda del panel mapa) para que nunca tape precios ni botones de tarjetas.
   - **Corregir bugs del explorador/mapa:**
     - `explorador.py:631`: usar unidad real (`por hora` vs `por turno`) en el popup del mapa en vez de hardcodear `" por hora"`.
     - `explorador.py:483`: incluir pines de `#descubiertas` en `ajustarMapa()` cuando `nr === 0`.
     - `explorador.py:402`: que `cuentaModal()` cuente locales filtrados con coherencia.
     - `explorador.py:865-871`: eliminar amenidades duplicadas en el modal de Filtros, migrar sus emojis a `iconos.svg()` y ocultar el bloque de precio si `pRango = [0, 0]`.
     - Eliminar llamada duplicada en `aplicar()` (`:156` y `:197`) y código muerto (`#fTipo`, `hoy`, `ops`).
6. **Armonizar secciones comerciales/legales `.marca` en la parte inferior de `/` (`estilos_v2.py:72-86`, `estilos_v3.py`, `legal/home.html`):**
   - **Conservar 100% del contenido exigido por Culqi/INDECOPI** (razón social, RUC, servicios y precios, cómo funciona, términos, cancelaciones, privacidad, contacto y Libro de Reclamaciones integrado).
   - Reemplazar los bloques oscuros `#0B1440` (`main .marca .oscura`, `.banda-azul`) por superficies claras del sistema v3 (`#F6F8FC` / `#F3F5FF` con tarjetas blancas `#FFFFFF`, borde `#E5E9F5` e íconos `#3056ED`), dejando el azul institucional `#3056ED` solo para el banner compacto `"¿Tienes una cancha?"` y los botones CTA.
   - Eliminar el breakout `calc(50% - 50vw)` (`legal/home.html:60`) que provoca scrollbar horizontal en Windows.
   - Sincronizar `#lr-form` inline con `/libro-de-reclamaciones` (`c_apoderado`, `checkValidity()`, `maxlength` alineados con el backend, hoja imprimible) y actualizar la fecha `"julio 2026"` a la fecha vigente de `legal/router.py`.

---

### Ola 2 — Vistas Públicas Secundarias (`/reservar`, `/academia`, `/tenis`, `/entrar`, `/ayuda`, `/legal/*`) y Cabecera/Pie

1. **Avatar y Cabecera/Pie transversales (`ui.py`, `estilos_v3.py`, `ficha.py`, `academia.py`):**
   - Añadir `referrerpolicy="no-referrer"` en `_avatar()` (`ui.py:1202`), `chip_sesion()` (`ui.py:1212`), `ficha.py:409, 1098` y `academia.py:345, 610`.
   - En `fotoRota()` (`ui.py:1472-1476`), excluir avatares (`.usr-pill .av img, .yo img`) del reemplazo por `FOTO_RESPALDO` (cancha celeste) y sustituir por `<span class="ini">` con la inicial del usuario sobre `#3056ED`.
   - En móvil `≤560px` (`estilos_v3.py:201`), NO desaparecer por completo el acceso a Mensajes y Notificaciones: mantener visible el ícono de campana (con badge de no leídas) compactando `.usr-pill` y el wordmark, o dar acceso directo visible en cabecera/tabbar.
   - En el pie de página (`ui.py`), añadir `gap: 5px` (o `margin-right: 4px`) al ícono del enlace `Libro de Reclamaciones` en `.pie-bajo` (hoy sale pegado `[icon]Libro de Reclamaciones`).
   - En el shell de anfitrión (`nav_anfitrion.py`), usar el mismo wordmark horizontal de una línea (`CANCHALIBRE`) que en el shell de jugador (hoy sale apilado en 2 líneas `CANCHA / LIBRE`).
2. **Ficha de cancha (`/reservar/{id}`, `ficha.py`) y `/lugar/{id}`:**
   - Corregir `#btnLlegar` (`"Cómo llegar"`) en fichas no reservables (`ficha.py:1012-1020`) y resolver la race condition con `defer` de Leaflet (`ficha.py:390-398`): si `window.L` aún no cargó, esperar al evento `load` del script o cargarlo bajo demanda.
   - Reemplazar la variable indefinida `var(--tinta)` (`ficha.py:194`) por `var(--ink)`.
   - Mejorar conversión en **móvil (390px)**: cuando el usuario aún no eligió horario, convertir `#btnPagarBarra` en un botón activo **"Ver horarios libres"** que hace `scrollIntoView` suave hacia `#reservar` (en vez de quedar deshabilitado mientras el usuario scrollea 1,000 px).
   - En escritorio, cuando la cancha tiene solo 1 SVG fallback (sin foto real), evitar un bloque gigante estirado de `380 px` (usar altura moderada `240–260 px` con badge informativo o tarjeta de detalles más arriba) para que el selector de fecha y horarios aparezca **above the fold** sin tener que scrollear.
   - En el sidebar derecho de checkout, deshabilitar/atenuar los botones de pago hasta que haya al menos 1 turno seleccionado (mostrando un CTA guía `"Elige tu horario a la izquierda"`), avisar si `?hora=` ya pasó o está ocupada (`ficha.py:385`), unificar el separador decimal del rating (`explorador.py:976` vs `ficha.py:880`) y actualizar `.op-sena` (`ficha.py:318`) del verde viejo `#EEF8F1` a `#F3F5FF`.
   - Mejorar `/lugar/{id}` (`ficha.py:941-978`): aplicar layout `.fx`, mapa Leaflet embebido y reducir el bloque SVG de `350 px`.
3. **Ficha de academia (`/academia/{id}`, `academia.py`):**
   - Pasar a layout de **2 columnas en escritorio** (igual que `ficha.py`: "Sobre la academia" + "Programas y tarifario" a la izquierda; tarjeta sticky `"¿Quieres matricularte?"` a la derecha para que el CTA esté siempre visible).
   - Corregir `#btnLlegar` cuando no hay matrícula web (`academia.py:331, 341`), cargar Leaflet con `defer` + SRI (`:61`), reemplazar `var(--tinta)` (`:514`), usar `object-fit: contain` cuando la imagen principal sea el logo (`:173`), usar `ui.enlace_whatsapp()` (`:293, 338`), limpiar colores inline (`:356, 376`), añadir `<link rel="canonical">` y corregir el desalineado de `.tarifa-fila.sel`.
4. **Portal `/tenis` (`portal_tenis.py`):**
   - Migrar `.tn-hero` del degradado oscuro `linear-gradient(135deg,#3056ED,#333333)` y los emojis crudos (`🎾 🥇 🥎 🏆`) al estilo claro/limpio v3 (`#F3F5FF` con acento `#3056ED` e `iconos.svg()`), reemplazar `#EEF4EF` por `#F3F5FF`.
   - Añadir `white-space: nowrap` en `"Ver todas ›"` para evitar el salto huérfano `"Ver todas / ›"` visto en móvil `390px`.
   - Soportar `precio_turno` en `_tarjeta_local()` (`:42-46`), enlazar botones a `/canchas?deporte=...` y respetar `deportes_activos()`.
5. **`/entrar`, `/ayuda` y `/legal/*`:**
   - **`entrar.py:139` (P1 clave visto en vivo):** ocultar `#revision` (**Acceso de revisión Culqi/INDECOPI**) por defecto dentro de un bloque colapsado `<details>` (o `hidden` activado al hacer clic en `"Acceso de revisión con usuario y contraseña"`), de modo que el jugador normal solo vea el login limpio con Google. Quitar `loading='lazy'` en la ilustración above-the-fold (`:130`), activar `pcgCargando()` en `alIniciarSesion`, limpiar `er.style.display='none'` al reintentar, añadir enlace `"‹ Explorar canchas"` y `<link rel="canonical">`.
   - **`ayuda.py`:** añadir índice rápido/búsqueda de preguntas, limpiar `.anf-hola`, emojis (`⭐`) y textos fijos de soles/Yape.
   - **`legal/router.py`:** envolver `/legal/privacidad`, `/legal/terminos`, `/legal/devoluciones`, `/legal/eliminar-cuenta` y `/legal/eliminacion-datos` en `ui.shell()` con barra de enlaces entre documentos legales; alinear `maxlength` de `/libro-de-reclamaciones` con `_lim(...)` del backend, compactar `textarea` (`min-height: 120px`), ocultar `.cl-fila-tabs/.tabbar/.tabbar-esp` en `@media print` (`:648`).

---

### Ola 3 — Vistas del Jugador (Densidad 1440px, `/mensajes`, `/mis-reservas`, `/marketplace`, `/partidos`, `/liga`)

1. **`/mensajes` y `/mensajes/{clave}` (`jugador_mensajes.py`, `ui.py:1921`):**
   - Pasar `ancho=True` en `ui.shell()` (`:1466, 1905`) y usar `.mj{max-width:1360px}` para eliminar los ~230 px de márgenes vacíos por lado en 1440px.
   - Ocultar `footer()` en escritorio cuando `pantalla in ("chat", "mensajes")` (`ui.py:1921`) para que la bandeja split ocupe limpiamente `100dvh - cabecera` sin doble scroll.
   - Pasar `titulo=True` en `_lista_lateral(...)` dentro de `pagina_chat` (`:1898`) para no perder `"Mensajes"`, `"Nuevo grupo"` y `"Nuevo chat"` al entrar por URL directa.
   - **Arreglar los chips cortados en la barra lateral (`Todos | No leídos | Academias | C...`):** permitir scroll horizontal suave con indicador/fade o ampliar el panel izquierdo a `360–380 px` unificando el `@media(min-width:900px)` duplicado (`:1162` y `:1174`).
   - En escritorio (`≥900px`), si el usuario entra a `/mensajes` y tiene conversaciones, **abrir automáticamente la conversación más reciente** (o mostrar la primera activa) en vez de un panel derecho gigante vacío `"Elige una conversación"`.
   - Emitir siempre `#mjVerArch` (`hidden` si vacío) para que aparezca al archivar en vivo sin recargar, limpiar `window.MJ_MENU_K = null` al pulsar `Escape`, y desanidar `<button class='mj-mas'>` de `<a class='mj-fila'>` (`:1301-1308, 1386-1390`).
2. **`/mis-reservas` (`mis_reservas.py`):**
   - Cuando `proximas` está vacío, **ocultar el mapa gigante vacío** (`<aside class='viajes-mapa'>`) y mostrar un estado vacío limpio con ícono `.jg-burb` + CTAs (`Explorar canchas`, `Mis favoritos`), expandiendo `<details>` de `"Dónde has jugado"` automáticamente si existen reservas pasadas.
   - Desanidar `<button>` / `<span role='button'>` de `<a class='viaje'>` (`:109-121`) usando `<article>` + enlace estirado (`::after`) y añadir acción visible `"Ver comprobante"`.
3. **Layouts de 2 columnas / ancho real en 1440px (eliminar columnas estrechas de 560–760 px):**
   - **`/perfil` (`perfil.py:242`):** pasar `ancho=True` para respetar sus `1180 px` reales.
   - **`/mi-billetera` (`jugador_billetera.py:369`):** pasar `ancho=True` y usar grid de 2 columnas en `≥960px` (izq.: saldo + accesos rápidos + recargar + cupón; der.: avisos + historial de movimientos). Unificar colores semánticos de egresos (`#C13515`) en `/mis-pagos`, limpiar estilos inline muertos (`:748-751`) y cambiar `＋` de ancho completo (`:381`) por `_ic('mas')`.
   - **`/liga` (`jugador_liga.py:212`):** subir a `max-width: 1120px` con layout de 2 columnas en escritorio (ranking + filtros a la izq.; resumen de tu posición / retos / acciones a la der.). Arreglar botón invisible en `.lg-invita` (`:1085` → botón primario `.btn`), cambiar `#EAF7EF` no semánticos (`:781, 809, 982`) a `#F3F5FF`, y en `≤560px` acomodar `.lg-fila` en 2 líneas para no truncar nombres.
   - **`/partidos` y `/pichangas` (`jugador_partidos.py:124, 665-692, 1192-1218`):** pasar `ancho=True`, compactar la cabecera de `/partidos` (hoy apila hero + 3 tiles + aviso + ubicación + 2 filas de chips antes del primer partido), mostrar tarjetas en grid de **2 columnas** en escritorio, añadir CTA directa en `#jpVacio` y en `/pichangas`, reemplazar emojis de `.jp-et` (`:546`) por íconos de línea, y eliminar la doble llamada `conv.listar()` + query N+1 en `/pichangas`.
   - **`/marketplace` (`jugador_market.py:321, 460-476, 879-880`):** cambiar `.mk-grid` de `minmax(170px,1fr)` a `minmax(220px,1fr)` (4–5 columnas proporcionadas), alinear el ancho de la barra de búsqueda con el grid, añadir CTA `"Publicar producto"` en empty state de `/marketplace` y `"Explorar canchas"` en `/mis-bonos`, y añadir `onerror` fallback en `_foto_producto`.
   - **`/notificaciones` (`jugador_avisos.py:104, 113`), `/cuenta/configuracion` (`jugador_cuenta.py:296, 303, 309`), `jugador_bodega.py:420`, `jugador_novedades.py:760`, `comprobante.py:242-249`:** subir anchos a `920–1040 px` (2 col en configuración), usar `.jg-burb` en empty states, restaurar ícono `{_ic('salir')}` faltante en `"Cierra la sesión"` (`jugador_cuenta.py:303`), quitar SVG crudo de `data-em` (`:296`), simplificar `conic-gradient` redundante (`jugador_novedades.py:760`) y usar `var(--ok-fg)` en descuentos de `comprobante.py`.

---

### Ola 4 — Modo Anfitrión (Operación, Calendario, Precisión Financiera y Navegación)

1. **Integridad financiera y zona horaria (`anfitrion.py`, `anfitrion_negocio.py`):**
   - Reemplazar `int(r.get("precio") or 0)` / `r["precio"]` por `total_con_extras(r)` en `anfitrion.py:274, 318-323` (`_tarjeta_res`, `pagina_reservas`) y `anfitrion_negocio.py:786-795, 1149-1151` (`pagina_resumen`, `pagina_ocupacion`).
   - Corregir `pagina_ocupacion` (`:1143`) para considerar horarios por día y días cerrados de las reglas del club.
   - Reemplazar `timedelta(hours=-5)` en `pagina_cancelaciones` (`:1264`) y `datetime.now()` en `agregar_cuota` (`:2656`) por `horarios.ahora_local(pais)`.
   - En `_JS_CUENTA_COBRO` (`anfitrion.py:1487`), leer el nombre de la billetera desde `cat.tipos` en vez de asumir `"Yape"` por defecto.
   - Unificar `_bloquear_lote` duplicada (`anfitrion.py` vs `anfitrion_negocio.py`).
2. **Calendario (`/anfitrion/mis-canchas`) y Dashboard `Hoy` (`/anfitrion`):**
   - **Calendario:** hacer `position: sticky; top: var(--cab-h, 73px); z-index: 5` en la fila de encabezados de días (`Lun 21`, `Mar 22`, …) para que nunca se pierdan al hacer scroll vertical (visto en `anf_cal_pc.png`). Alinear etiqueta del tab (`Calendario`) con el título y quitar la flecha `‹` en pestañas de primer nivel.
   - **Dashboard `Hoy` (`anfitrion_inicio.py:27, 31, 130, 194-215, 249-260, 369-372`):**
     - Corregir los contadores de chips (`Todas / Pagadas / Por cobrar`) para reflejar el total real de `total_hoy["lista"]` (no el recorte `MAX_RESERVAS = 9` en el DOM).
     - Ampliar `ACCESOS` rápidos con accesos operativos diarios sensibles al estado (**Caja del día**, **Pagos por confirmar**, **Llenar cancha**, **Mi bodega**, **Mensajes**).
     - Añadir selector de moneda en el gráfico de ingresos de 7 días si el dueño opera en >1 moneda.
     - Mejorar legibilidad de reservas consecutivas en la vista compacta de 7 días en móvil y evitar vacíos de 50% en `"Tus reservas del día"` (usar grilla adaptativa `auto-fit, minmax(280px, 1fr)` cuando hay 1–2 reservas).
3. **Navegación, Ingresos, Bodega y Clientes (`nav_anfitrion.py`, `anfitrion_bodega.py`, `anfitrion_negocio.py`, `anfitrion_encargados.py`):**
   - Implementar la función faltante `bordesTabs()` en `nav_anfitrion.py` (para activar `.anf-nav.mas-der/.mas-izq` de `estilos_v3_anfitrion.py:85`), corregir el alias de `/anfitrion/ingresos` (`nav_anfitrion.py:61`) y corregir el botón `"Ir a Hoy"` en `anfitrion_encargados.py:139` (apunta a `/anfitrion/mis-canchas` en vez de `/anfitrion`).
   - En `/anfitrion/ingresos`, eliminar el botón duplicado `"Recargar saldo"` y convertir el botón gigante `"O desde la app"` en texto auxiliar discreto.
   - En `anfitrion_bodega.py`: ampliar `.bod` de `980px` a `1120px` (como el resto del shell anfitrión), migrar sus variables pre-v3 (`--esmeralda`, `--rojo`, `--noche`) a tokens v3 (`#3056ED`, `--anf-*`), y añadir pestañas/filtro de estado en `_vista_pedidos`.
   - En `/anfitrion/clientes` (`anfitrion_negocio.py:1577-1656, 2777`): paginar / limitar el dataset inicial (evitar incrustar todo el historial desde 2020 en `window.__cli`), añadir código de país al link `wa.me/` y espacio tras símbolo de moneda.
   - En `/anfitrion/bonos` (`:1716-1725`), añadir `va.vacio(...)` claro cuando haya 0 bonos.
   - En `anfitrion_cobros_club.py:382-415`, reforzar validación explícita de rol dueño (no encargado) en `conectar_culqi`/`desconectar_culqi`/`guardar_medios`.
   - Limpiar jerga fija peruana (`"Culqi"`, `"Yape, Plin"`) en `anfitrion.py:80-81` y `anfitrion_encargados.py:45`, y limpiar cadenas vacías de `estilos_anfitrion.py:34-49`.

---

### Ola 5 — Torre de Control (`/admin`, `backend/growth/propiedad/panel.py`)

1. **Corregir layout roto y densidad visual:**
   - **Reclamos (`02_reclamos.png`):** aplicar `grid-column: 1 / -1` al estado vacío `"No hay reclamos en este estado."` para que no quede empujado en la 2.ª columna derecha con un hueco vacío a la izquierda.
   - **Resumen (`panel.py:2898, 5054`):** eliminar el 65% de vacío en `1440px` sumando una segunda fila de KPIs operativos con datos ya disponibles (**Recargas QR pendientes**, **Libro de Reclamaciones por atender**, **Cancelaciones web pendientes**, **Correos fallidos**) + un bloque de **Actividad / Pendientes inmediatos** con enlaces directos a cada cola.
   - **Móvil (`95_mov_resumen.png`):** evitar recorte de `"Operaciór"` en la tira de tabs móvil (añadir padding derecho + indicador de scroll) y mostrar los KPIs en **grilla `2×2`** en móvil para que los 4 indicadores entren above-the-fold.
   - **Zona muerta responsive `821px–900px` (`panel.py:2450, 2598, 2777`):** alinear el breakpoint de ocultamiento de `#btnSide` con el colapso del sidebar (`820px`).
   - **CSS legado:** corregir `.nav-group` (`color: rgba(255,255,255,.42)` casi invisible sobre sidebar blanco → `var(--muted)`) y eliminar regla pisada `.shell{background:#fff}` (`:2421`).
2. **Usabilidad, organización y diálogos modernos:**
   - **Agrupar los 14 ítems de `Cobros` (`panel.py:2934-3043`)** en 3 bloques claros con subtítulos (`Comisiones y márgenes`, `Planes y suscripciones`, `Promociones y recargas`) y persistir la sección/subsección activa en `location.hash` (para que F5 no regrese siempre a `Resumen`).
   - **Reemplazar todos los `confirm()` / `alert()` / `prompt()` nativos** (`:5150, 5157, 5205, 5250, 6105, 6158, 6940`) por `modalConfirmar()`.
   - **Búsqueda y filtros rápidos client-side + paginación** en Liquidaciones (país/moneda/estado/texto), Reclamos (texto/país), Disputas, Identidad/DNI, Libro de Reclamaciones y Cancelaciones web.
   - **Correos vencidos (`panel.py:4107`):** quitar `'vencido'` de los estados con botón `Reintentar` (ya que `correos.py:886` borra `html`/`texto` y siempre fallaba).
   - **Internacionalización:** quitar `'es-PE'` fijo en `fmtFecha` (`:6780`).
   - *(Opcional si entra en alcance sin riesgo de regresión)*: añadir pestañas/vistas rápidas de solo lectura en el sidebar para **Locales/Canchas** y **Reservas** (búsqueda por código o correo) para soporte operativo.

---

## 3. Verificación Obligatoria antes de Commit / Push

1. **Suite completa de backend:** `backend/growth/.venv/bin/pytest backend/growth/tests/` → **0 fallos** (añadir `backend/growth/tests/test_mejoras_v4.py` cubriendo: exclusión de `"Salder de Receptiones"` y colegios/hospitales en `osm.py`, circuit breaker en `pg.py`, `paisDe` multi-país, `_pastilla()` de `correos.py` en estados rechazados, `.tabbar-esp` en `estilos_v3.py`, formulario de revisión colapsado en `/entrar`, sin doble empty state en `/canchas?deporte=academias`, escape en `correos.py` y `panel.py`).
2. **Barrido Playwright (`barrido.mjs`) a `390px` y `1440px` con CSP en modo bloqueo:** 0 errores de consola, 0 violaciones CSP, 0 imágenes rotas, 0 desbordes horizontales.
3. **Verificación visual explícita (capturas nuevas en `docs/rediseno-v4/capturas/`, ignoradas por git):**
   - Portada `/` en `1440×900` y `390×844` con 0 locales en radio, con locales en Lima, y en `/canchas?deporte=academias` (confirmar que la 1.ª tarjeta arranca `≤ 320px` PC / `≤ 280px` móvil y **0 px** de hueco vacío).
   - `/mensajes`, `/mis-reservas` (con y sin próximas), `/mi-billetera`, `/liga`, `/partidos`, `/marketplace`, `/tenis`, `/entrar`, `/reservar/{id}`, `/academia/{id}`.
   - Anfitrión (`Hoy`, `Calendario` scrolleado con días sticky, `Ingresos`, `Bodega`) y Torre de Control (`Resumen`, `Reclamos` vacío, `Cobros`, móvil `390px`).
4. **Git hygiene:** verificar `git remote -v` (SOLO `origin = https://github.com/dcalagua/canchas-app-lima.git`), rama de trabajo creada desde `claude/apk-google-maps-setup-fvpl9w` (p. ej. `feat/web-auditoria-v4`), sin commitear PNGs ni directorios temporales, y abrir PR (o mergear según indique Edu) hacia `claude/apk-google-maps-setup-fvpl9w` en `dcalagua/canchas-app-lima`.
