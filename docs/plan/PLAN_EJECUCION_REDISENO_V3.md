# Plan Maestro de Ejecución — Rediseño Web CanchaLibre v3 (Aprobado por Gerencia)

> **Referencia visual aprobada (Fuente de verdad):**
> - Prototipo interactivo (28 vistas): [`docs/rediseno-airbnb/index.html`](../rediseno-airbnb/index.html) · [`styles.css`](../rediseno-airbnb/styles.css) · [`app.js`](../rediseno-airbnb/app.js)
> - PDF Comparativo Antes vs. Después (21 láminas): [`docs/rediseno-airbnb/CanchaLibre_Rediseno_Antes_y_Despues.pdf`](../rediseno-airbnb/CanchaLibre_Rediseno_Antes_y_Despues.pdf)
> - Capturas de referencia (`1440×900` y `390×844`): [`docs/rediseno-airbnb/capturas/airbnb/`](../rediseno-airbnb/capturas/airbnb/)
>
> **Alcance:** Solo **WEB** (`backend/growth/web/` y `backend/growth/propiedad/panel.py`). El APK Flutter (`lib/`) queda fuera de esta entrega.

---

## 0. Reglas Innegociables (Guardrails de Producto y Repo)

1. **Respetar al 100% la identidad azul oficial de CanchaLibre:**
   - Azul Marca: `#3056ED` · Hover/Profundo: `#2442C4` · Tinte: `#E3E8FF` · Suave: `#F3F5FF` · Lienzo: `#FFFFFF` · Superficie secundaria: `#F6F8FC` · Tinta principal: `#1B2140` · Texto secundario: `#5A6278` (AA ≥ 5.8:1) · Bordes: `#E5E9F5` / `#CFD7EC`.
   - Verde (`#16804A` / bg `#EAF7EF`) **solo** para estados (`Verificada`, `Pagada`, confirmación).
   - **Prohibido** usar coral/rosa de Airbnb (`#FF385C`) ni textos/referencias a "Airbnb".
   - Usar el **logo oficial azul** de `backend/growth/static/brand/` (`cl_icono_azul.png`, `cl_wordmark_azul.png`, `cl_apilado_azul.png`), manteniendo intacto el respaldo multi-marca (`ui._logo_propio_cl()`, logo personalizado de la torre en `marca_logo.py`).
2. **Cero regresiones funcionales ni de seguridad:**
   - No romper ninguna ruta existente, pasarela de pago (Culqi/Yape PE, PayPhone EC, Libélula BO, comprobante manual, cobro directo), permisos de encargados/recepción (`permisos.py`), multi-país (`paises.py`), SEO (`seo.py`, `<h1>` único por vista), ni CSP (`seguridad_web.py`, cero `onclick` nuevos inseguros si chocan con CSP; cero `alert`/`confirm`/`prompt`).
   - Preservar todos los elementos legales obligatorios en el pie (razón social, RUC, Términos, Privacidad, Devoluciones y **Libro de Reclamaciones** visible).
3. **Higiene Git:**
   - Antes de editar, verificar `git status` (hay cambios locales de `feat/web-visual-v2`). Crear una rama limpia `feat/web-rediseno-v3` (o commitear primero si el usuario lo indica) para poder comparar o revertir limpiamente.
   - No borrar ni alterar `docs/rediseno-airbnb/`.

---

## 1. Arquitectura CSS y Tokens (Ola 1 — Base Compartida)

### 1.1 Tokens en `backend/growth/web/ui.py`
Mantener los nombres históricos (`--esmeralda`, `--teal`, `--noche`, `--tinte`, `--trazo`, `--tenue`) para no romper los ~200 selectores existentes, pero afinar los valores de neutrales al sistema aprobado:
- `--azul: #3056ED` · `--azul-osc: #2442C4` · `--azul-tinte: #E3E8FF` · `--azul-suave: #F3F5FF`
- `--noche: #1B2140` · `--carbon: #1B2140` · `--tenue: #5A6278`
- `--papel: #FFFFFF` · `--gris: #F6F8FC` · `--trazo: #E5E9F5` · `--borde-fuerte: #CFD7EC`
- `--ok-fg: #16804A` · `--ok-bg: #EAF7EF`

### 1.2 Nueva capa final `backend/growth/web/estilos_v3.py`
- Importar `from web.estilos_v3 import CSS as _CSS_V3` al final de `ui.CSS` (justo después de `estilos_v2.py` o reemplazando las reglas de banner oscuro/barra azul de `estilos_rediseno.py` + `estilos_v2.py` sin romper las clases base).
- **Conservar** las ilustraciones SVG por deporte (`.sinfoto[data-dep=...]`) de `estilos_v2.py` como fallback elegante cuando un club aún no sube fotos reales.
- Tipografía: mantener **DM Sans** (o cargar `Plus Jakarta Sans` + fallback `DM Sans`, siempre respetando las directivas `font-src` / `style-src` de `seguridad_web.py` CSP).

---

## 2. Plan de Ejecución por Olas (Orden Estricto)

### Ola 1 — Cabecera Pública, Navegación Móvil y Pie de Página (`ui.py`, `estilos_v3.py`)
- **Cabecera pública (`ui.cabecera()`):**
  - Reemplazar la barra azul sólida `.cl-barra` por **barra blanca sticky** con línea superior de acento `3px solid #3056ED` y borde inferior `1px solid #E5E9F5`.
  - Izquierda: **logo oficial azul** (`ui.wordmark(color="azul")`).
  - Centro: pestañas limpias (`Canchas`, `Academias`, `Torneos`/raquetas, `Liga`, `Tienda` o enlaces existentes adaptados sin romper rutas) en portada; pastilla compacta `.busq-mini` en páginas interiores.
  - Derecha: pastilla **`Modo anfitrión`** en tinte azul suave (`#F3F5FF` / texto `#2442C4` / borde `#E3E8FF`), íconos de notificaciones/mensajes con badge cuando hay sesión, y pastilla de usuario `[☰ + avatar azul]` (o botón `#3056ED` `"Iniciar sesión"` para anónimos).
- **Eliminar el hero nocturno oscuro (`.cl-banda.grande`) que empuja las canchas:**
  - La franja del buscador pasa a **fondo blanco puro** (`#FFFFFF`) con pastilla flotante blanca (`border: 1px solid #CFD7EC`, sombra sutil azulada `0 4px 18px rgba(48,86,237,.11)`) y botón **`Buscar`** en `#3056ED`.
  - Mantener un `<h1>` semántico visible y limpio encima del catálogo (ej. `"Canchas disponibles en Perú"` o el título de zona SEO) para cumplir `barrido.mjs` (`h1` obligatorio) sin ocupar 300px de banner oscuro.
- **Barra de categorías por deporte (`.cl-fila-tabs`):**
  - Íconos SVG monocromáticos de línea (`web/iconos.py`) apilados sobre la etiqueta (`flex-direction: column`), estado activo en `#3056ED` con línea inferior `2.5px solid #3056ED` + botón **`Filtros`** a la derecha.
- **Móvil (≤900px):**
  - Pastilla compacta única `"¿Dónde juegas hoy?"` arriba + categorías deslizables.
  - **Bottom Tab Bar fijo** (`Explorar`, `Favoritos`, `Reservas`, `Anfitrión`, `Perfil`) en vistas públicas y de cuenta (oculto en `pantalla="chat"` y reemplazado por la barra fija de reserva `.barra-fija` en la ficha de cancha).
- **Footer (`ui.footer()`):**
  - Pasar de fondo azul sólido a **fondo claro `#F6F8FC`** con borde superior `#E5E9F5`, 4 columnas limpias, logo azul, y fila inferior legal (razón social, RUC, Términos, Privacidad, Devoluciones y distintivo **Libro de Reclamaciones**). En páginas de cuenta/anfitrión mantener el pie compacto `.pie-bajo`.

### Ola 2 — Explorador, Tarjetas y Mapa Dividido (`explorador.py`, `estilos_v3.py`)
- **Tarjetas `.lst` sin cajas pesadas:**
  - Grilla 4 columnas a 1440px (`repeat(4, minmax(0, 1fr))`), 3 a 1180px, 2 a 900px, 1 a ≤640px.
  - Foto `aspect-ratio: 4/3` con `border-radius: 14px`, sin borde ni caja contenedora alrededor del texto (o hover sutil sobre foto).
  - Badge translúcido blanco arriba a la izquierda (`✓ Verificada` en verde `#16804A`, `Hora feliz -10%`, `Techada`), corazón arriba a la derecha (`#E5484D` al guardar), flechas de carrusel en hover y puntos indicadores abajo.
  - Debajo: Título bold `#1B2140` + `★ rating` a la derecha; distrito y deporte en `#5A6278`; próximos turnos; precio protagonista (`S/ 100 / hora`) + pastilla sutil de distancia (`A 1.1 km`).
- **Mapa Split-Screen (`Mostrar mapa`):**
  - Botón flotante centrado oscuro `#1B2140` (`Mostrar mapa`, hover `#3056ED`).
  - Al activar mapa en escritorio (≥901px): vista dividida **grilla 2 cols izquierda + mapa sticky derecha** (`top` ajustado a la altura real de cabecera para que nunca se corte el popup) con pines de precio blancos que cambian a `#3056ED` al seleccionar.

### Ola 3 — Ficha de Cancha, Reserva, Comprobante y Dividir Pago (`ficha.py`, `comun.py`, `comprobante.py`, `dividir_pago.py`, `academia.py`)
- **Galería Bento de 5 fotos (`comun._galeria()`):**
  - En escritorio con ≥3 fotos: `2fr 1fr 1fr`, primera foto `grid-row: 1/3`, `border-radius: 18px`, botón `"Mostrar todas las fotos"` abajo a la derecha (si hay 1 o 2 fotos, mantener las variantes limpias sin huecos vacíos).
- **Layout 2 columnas (`1.55fr` / `385px`):**
  - Izquierda: título `<h1>`, acciones `Compartir` y `Guardar` arriba a la derecha, subtítulo y rating verificable, franja de anfitrión verificado con botón secundario **`Escribir al club`**, 3 highlights con íconos SVG azules (`Reserva protegida`, `Hora feliz`, `Cancelación`), pasos numerados (`1. Elige tu cancha y horario`, `2. Extras opcionales`), amenidades en 2 columnas SVG y sección de reseñas con barras de calificación.
  - Derecha: **Tarjeta sticky `.panel.resumen`** con borde `#CFD7EC`, radio `18px`, sombra `--shadow-md`, caja estructurada `FECHA | TURNOS / CANCHA`, chips de medio de pago (`Yape`, `Tarjeta`, `Billetera`, `Comprobante`), CTA principal ancho completo en `#3056ED` y desglose claro.
  - Móvil: barra inferior fija `.barra-fija` con precio + botón `Reservar` (ocultando Bottom Tab Bar en ficha).
- **Comprobante (`comprobante.py`) y Dividir Pago (`dividir_pago.py`):**
  - Tarjeta blanca limpia con check verde `#16804A`, código corto + QR, y CTAs claros (`Dividir pago con amigos`, `Ver en Mis reservas`, `Escribir al club`). En `/dividir/*`: barra de progreso azul `#3056ED`, estado por amigo (`Pagado ✓` / `Pendiente`) y bloque de copia de enlace.
- **Academias (`academia.py`):**
  - Galería limpia arriba, tarjetas seleccionables de programas a la izquierda (tarifa socio vs invitado) y panel sticky de matrícula a la derecha.

### Ola 4 — Páginas del Jugador, Comunidad y Legales (`perfil.py`, `mis_reservas.py`, `jugador_*.py`, `entrar.py`, `legal/*`)
- **Eliminar emojis crudos del SO en toda la UI del jugador** (`perfil.py`, `jugador_billetera.py`, `jugador_liga.py`, `jugador_mensajes.py`, `jugador_favoritos.py`, `jugador_campeonatos.py`, `jugador_market.py`, `jugador_avisos.py`) sustituyéndolos por íconos SVG monocromáticos de `web/iconos.py`.
- **Perfil (`perfil.py`):**
  - Tarjeta de perfil verificada a la izquierda (avatar con check verde, métricas `Reservas · Puntos · Nivel`) + **grilla 3×N de tarjetas de módulos** a la derecha + banner promocional `"¿Administras un complejo deportivo?"` en `#F3F5FF`.
  - **Eliminar definitivamente** el botón flotante encimado `.perf-host` en escritorio.
- **Mis Reservas (`mis_reservas.py`):**
  - Mantener el layout dividido lista + mapa, elevando las tarjetas con foto `104×96`, estados semánticos (`Pagada`, `Pagas en la cancha`) y acciones inline (`Dividir pago`, `Reprogramar`, `Escribir`).
- **Billetera (`jugador_billetera.py`) y Liga (`jugador_liga.py`):**
  - Reemplazar las cajas azules sólidas gigantes por tarjetas blancas limpias con tipografía protagonista, recarga rápida en pastillas (`+ S/ 20 / 50 / 100 / 200`), KPIs uniformes y pestañas limpias.
- **Login (`/entrar`) y Libro de Reclamaciones (`/libro-de-reclamaciones`):**
  - `/entrar`: layout limpio con el logo azul oficial (opcional split-screen en escritorio con foto/ilustración).
  - `/libro-de-reclamaciones`: mantener todos los campos legales INDECOPI con caja de proveedor en `#F3F5FF` y pastillas limpias.

### Ola 5 — Modo Anfitrión (`nav_anfitrion.py`, `anfitrion_inicio.py`, `vista_anfitrion.py`, `estilos_anfitrion.py`, `anfitrion*.py`)
- **Cabecera del anfitrión (`nav_anfitrion.py`):**
  - Barra blanca sticky con borde superior `3px solid #3056ED`, logo apilado azul (`cl_icono_azul.png` + `cl_apilado_azul.png`), **5 accesos planos** (`Hoy` con badge de pendientes, `Calendario`, `Ingresos`, `Publicar cancha`, y desplegable **`Módulos ▾`** que agrupa los 21 módulos con íconos en grilla 2 columnas, respetando `permisos.MENU_SOLO_DUENO` para encargados/recepción).
  - Derecha: pastilla suave `Cambiar a jugador` + avatar. En móvil: pestañas en **una sola línea horizontal deslizable** sin romper el badge de `Hoy`.
- **Tablero Hoy (`anfitrion_inicio.py`):**
  - **Eliminar el hero nocturno oscuro (`.ai-hero`)**. Arrancar directo sobre fondo claro con saludo `<h1>¡Hola, {nombre}!</h1>` + botones `Abrir calendario` y `+ Publicar cancha`.
  - Tarjeta destacada arriba si existen **comprobantes por confirmar** con botones directos (`Ver voucher`, `Rechazar`, `Aprobar`).
  - 4 KPI cards limpias en fila (`Reservas hoy`, `Por confirmar`, `Cobrado hoy` por moneda, `Ocupación hoy`).
  - Tarjetas de reservas del día con clase dedicada (`.anf-res-card`, sin heredar `font-size: 28px` de KPIs) con precio alineado arriba a la derecha y botones `Registrar cobro` / `Ver en agenda` / `Chat`.
- **Calendario, Ingresos, Llenar Cancha, Bodega POS, Mi Academia y Alta de Local:**
  - Unificar tarjetas blancas `border: 1px solid #E5E9F5; border-radius: 18px`, selecciones activas en `#3056ED`, días pico del gráfico de barras en `#3056ED`, mapa de calor en escala azul `#DDE6FF → #3056ED` y estados semánticos limpios.

### Ola 6 — Torre de Control (`/admin` en `propiedad/panel.py`)
- Reemplazar la barra lateral azul oscura (`#0F1F6B`) por **sidebar blanco limpio** (`248px`, borde derecho `#E5E9F5`), isotipo oficial azul + `Torre Control`, ítem activo en pastilla `#3056ED` con texto blanco.
- Área principal sobre `#F6F8FC` con tarjetas KPI blancas tabulares, **cero emojis** (solo íconos de línea SVG), submenú de comisiones multi-país (PE/EC/BO) con borde activo `#3056ED` y tabla/estado vacío pulido de liquidaciones y disputas.

### Ola 7 — Pruebas Unitarias, Barrido E2E de las 118 Pantallas y Revisión Visual
1. Actualizar pruebas visuales afectadas (`backend/growth/tests/test_rediseno_azul.py`, `test_estilos_v2.py`, `test_estilos_anfitrion.py`) y crear `backend/growth/tests/test_rediseno_v3.py` verificando:
   - Paleta `#3056ED` + contraste WCAG AA ≥ 4.5:1.
   - Cabecera blanca sin banner oscuro bloqueante y con logo azul oficial.
   - Presencia de Libro de Reclamaciones y links legales.
   - Cabecera anfitrión de 5 elementos + permisos de encargado intactos.
   - Torre de Control clara sin emojis.
2. Ejecutar suite completa de pytest en `backend/growth/`:
   ```bash
   cd backend/growth && python -m pytest
   ```
3. Levantar el servidor local contra Postgres + semilla (`backend/growth/tests/e2e/preparar_db.py` / `semilla.sql`) y correr el **barrido E2E completo de Playwright** sobre todas las rutas en `1440px` y `390px`:
   ```bash
   cd backend/growth/tests/e2e && node barrido.mjs
   ```
   Criterio de cierre obligatorio: **0 fallas** (status 200, 0 errores JS, 0 diálogos nativos, 0 desbordes horizontales, `<h1>` en cada vista, 0 violaciones CSP, 0 errores 5xx, y flujo de reserva pasando).
4. Generar comparativa visual final Antes (`feat/web-visual-v2`) vs. Después (`feat/web-rediseno-v3`) de las capturas reales generadas por `barrido.mjs` para revisión final antes de merge a `main` / deploy a QAS.
