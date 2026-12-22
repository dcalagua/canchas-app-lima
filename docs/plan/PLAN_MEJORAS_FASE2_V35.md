# Plan de Mejoras Fase 2 — CanchaLibre Web v3.5 (Pulido Premium, Funcionalidad y Conversión)

> **Prerrequisito Git:** Primero commitear el trabajo ya validado de `feat/web-rediseno-v3` (1,112 pytest + 206 pantallas Playwright en 0 fallas) **sin** subir los binarios pesados de evidencia (`docs/rediseno-v3/capturas/`, `docs/rediseno-airbnb/`, `docs/rediseno-airbnb.zip`), y abrir una nueva rama `feat/web-mejoras-v35` desde ese commit limpio.
>
> **Alcance:** Solo **WEB y Correos del backend** (`backend/growth/web/`, `backend/growth/correos.py`, `backend/growth/propiedad/panel.py`, `backend/growth/tests/`). El APK Flutter (`lib/`) queda fuera de esta fase.

---

## Diagnóstico real (hallazgos detectados al auditar las 206 capturas v3 y el código)

1. **Detalles visuales residuales en pantallas reales v3:**
   - `academia.py` (`academia_pc.png`): el botón `Instagram` se estira al 100% del ancho de la columna en lugar de ser una pastilla inline; además, la galería de 2 fotos muestra un SVG de fútbol en una academia de tenis cuando falta foto.
   - `jugador_market.py` (`marketplace_pc.png`): el botón flotante `Vender` (`.mk-fab`) se encima sobre los enlaces del pie de página en escritorio.
   - `ui.py` (`selector_medio_directo()`, `medio_pago_mini()`): todavía queda el emoji crudo `🧾` en `Pagar con comprobante`.
   - `explorador.py` (`portada_pc.png`, `portada_mov.png`): la pastilla `.dist` (`a 1.1 km`) salta a su propia línea cuando el texto de horarios es largo; en móvil el selector `"Canchas a [10 km] de ti"` ocupa demasiado alto vertical.
   - `nav_anfitrion.py` (`anf_menu_mov.png`): la 4.ª pestaña `Publicar cancha` queda cortada en 390 px sin degradado lateral que revele `Módulos`.
   - **Emojis residuales en botones/avisos:** aún existen emojis del SO en `ficha.py`, `academia.py`, `dividir_pago.py`, `anfitrion.py`, `anfitrion_bodega.py`, `anfitrion_campeonatos.py`, `anfitrion_negocio.py`.
2. **Brechas funcionales y de conversión de alto impacto:**
   - **Galería sin Lightbox:** en Ficha y Academia las fotos de la galería Bento no abren visor ampliado ni botón `"Ver todas las fotos"`.
   - **Explorador sin ordenamiento ni paginación (`Ver más`):** pendiente desde `REDISENO_AZUL.md`; cuando crezca el catálogo en Lima/EC/BO, renderizar todo de golpe degrada lectura y velocidad.
   - **Mensajería en escritorio (`mensajes_pc.png`):** se ve como una sola columna vacía en 1440 px en vez de una bandeja **Split-Screen** (lista de chats izquierda + hilo activo derecha).
   - **Comprobante (`comprobante_pc.png`):** falta el acceso directo a **`Dividir pago entre amigos`** en la propia pantalla de confirmación cuando aplica.
   - **Tablero Anfitrión `Hoy` (`anfitrion_inicio.py`):** falta filtro instantáneo client-side (`Todas` / `Pagadas` / `Por cobrar`) y botón directo para marcar una reserva *"Cobrar en cancha"* como cobrada sin navegar a otra vista.
3. **Inconsistencia de marca fuera del browser (`correos.py`):**
   - `backend/growth/correos.py` sigue usando `_VERDE = "#0B7A57"` y `#0A1B3D` / `#F4F6F8` de la identidad anterior en todos los correos de confirmación, matrícula, recarga y avisos al dueño.

---

## Plan de Ejecución en 6 Olas

### Ola A — Pulido Visual Quirúrgico y Cero Emojis en UI
1. **Ficha y pagos (`ui.py`, `ficha.py`, `estilos_v3.py`):**
   - Sustituir `🧾` en `ui.selector_medio_directo()` y `ui.medio_pago_mini()` por `iconos.svg('recibo', 16)`.
   - Agregar botones limpios **`Compartir`** (copia URL + `pcgToast`) y **`Guardar ♥`** (conectado a `/web/favoritos` con estado activo `#E5484D`) en la cabecera de la ficha `.fx-cab`.
2. **Academia (`academia.py`, `estilos_v3.py`):**
   - Convertir el botón de redes (`Instagram`, `Facebook`, `Web`) en pastillas compactas inline (`width: auto`, flex-wrap) en vez de barras al 100%.
   - Asegurar que el fallback de galería use el deporte real de la academia (`comun.dep_attr(academia['deporte'])`) y nunca muestre un deporte ajeno.
3. **Marketplace (`jugador_market.py`, `estilos_v3_jugador.py`):**
   - En escritorio (≥901 px), ubicar el botón **`+ Vender`** en la cabecera junto a `Mis compras` (ocultar `.mk-fab` en escritorio para eliminar el solapamiento con el footer; conservar el FAB solo en móvil sobre la barra inferior).
4. **Portada (`explorador.py`, `estilos_v3.py`):**
   - Mover `.dist` (`a 1.1 km`) a la fila del precio (`.l3`, alineada a la derecha en `justify-content: space-between`) para que todas las tarjetas tengan exactamente la misma altura y alineación limpia.
   - En móvil (≤900 px), compactar `.ubic-mini` en una sola fila limpia (`height: 36px` para el `<select>` de radio) para ganar espacio encima de la primera cancha.
5. **Cabecera anfitrión móvil (`nav_anfitrion.py`):**
   - Agregar degradado indicador de scroll horizontal (`.mas-izq` / `.mas-der`, reutilizando `bordesTabs()` de `JS_NAV`) en las pestañas del anfitrión y acortar `Publicar cancha` → `Publicar` en ≤430 px para que `Módulos` sea visible o claramente descubrible.
6. **Barrido de emojis visibles en UI (`web/*.py`):**
   - Reemplazar los emojis visibles en botones, títulos, estados y avisos de `ficha.py`, `academia.py`, `dividir_pago.py`, `comprobante.py`, `anfitrion.py`, `anfitrion_negocio.py`, `anfitrion_bodega.py`, `anfitrion_campeonatos.py`, `anfitrion_academia*.py` por `iconos.svg(...)` (respetando los mensajes de texto plano enviados a WhatsApp donde el emoji sí corresponde).

### Ola B — Conversión e Interactividad en Explorador, Ficha y Comprobante
1. **Visor Lightbox de Galería (`comun.py`, `ui.py`, `estilos_v3.py`):**
   - En galerías con fotos reales (Ficha y Academia), al hacer clic en cualquier imagen o en el botón flotante **`Mostrar todas las fotos (N)`**, abrir un modal accesible (`role="dialog"`, `aria-modal="true"`, trap de foco, teclado `←`/`→`/`Esc`, contador `1 / N`, sin `onclick` inline para respetar CSP estricta).
2. **Ordenamiento, Paginación y Skeletons en Explorador (`explorador.py`, `estilos_v3.py`):**
   - Agregar selector limpio de orden junto al título de resultados: **Más cercanas** (defecto con GPS), **Menor precio**, **Mejor calificadas**.
   - Paginación progresiva en cliente: mostrar inicialmente 12 tarjetas por sección y botón limpio **`Mostrar más canchas (N restantes)`** (al buscar por texto/filtro se muestran todas las coincidencias).
   - Skeleton pulse discreto mientras cargan `/web/libres` y `/web/descubrir` + región `aria-live="polite"` que anuncia el total de resultados filtrados.
3. **Atajo rápido en Ficha (`ficha.py`):**
   - Botón/chip **`Siguiente turno libre hoy`** (o mañana si hoy cerró) que autoselecciona el próximo horario disponible y actualiza la tarjeta sticky en 1 clic, acelerando la conversión.
4. **Comprobante → Dividir Pago (`comprobante.py`):**
   - Cuando la reserva es elegible para división de pago (`dividir_pago.py`), mostrar un botón claro **`Dividir pago con amigos`** junto a `Mis reservas` y `Escribir al club`.

### Ola C — Mensajería Split-Screen en Escritorio y Micro-Interacciones
1. **Bandeja Split-Screen en `/mensajes` (`jugador_mensajes.py`, `estilos_v3_jugador.py`):**
   - En escritorio (≥901 px), renderizar una estructura de 2 columnas (`340px` lista de conversaciones con buscador y filtros a la izquierda + panel de conversación activa o vista de bienvenida a la derecha, cargando el hilo vía `fetch` sin salir del layout o abriendo el hilo más reciente).
   - En móvil (≤900 px), conservar intacto el modo `pantalla="chat"` a pantalla completa (`100dvh`).
2. **Prevención de doble envío y feedback inmediato (`ui.py` / `JS_NAV`):**
   - Deshabilitar brevemente botones `submit` tras clic (`aria-busy="true"`) durante peticiones de formularios críticos para evitar duplicados por doble tap.
   - Optimistic UI en favoritos (`♥`) y marcado de notificaciones leídas.

### Ola D — Operación en 1 Clic en Modo Anfitrión
1. **Tablero `Hoy` (`anfitrion_inicio.py`, `anfitrion.py`):**
   - Hacer que las pastillas **`Todas` · `Pagadas` · `Por cobrar`** filtren al instante las tarjetas de hoy en el cliente (con contador dinámico).
   - En tarjetas con estado *"Cobrar en cancha"*, añadir acción directa **`Registrar cobro`** (solo para roles con permiso de cobro según `permisos.py`, usando `pcgConfirmar()` — nunca `confirm()` nativo — y llamando al endpoint real de cobro para actualizar estado y KPI de caja sin fricción).
2. **Calendario semanal (`anfitrion.py`, `estilos_v3_anfitrion.py`):**
   - Pulir el panel/modal de celda libre (reserva manual o bloqueo en 2 campos + botón) asegurando cierre con `Esc`, retorno de foco y actualización visual inmediata.

### Ola E — Unificación de Correos Transaccionales a v3 (`correos.py`)
1. Actualizar la plantilla HTML en `backend/growth/correos.py`:
   - Reemplazar `_VERDE = "#0B7A57"` por paleta oficial v3:
     - `_AZUL = "#3056ED"`, `_AZUL_OSC = "#2442C4"`, `_TINTA = "#1B2140"`, `_TENUE = "#5A6278"`, `_BORDE = "#E5E9F5"`, `_FONDO = "#F6F8FC"`, `_OK_FG = "#16804A"`, `_OK_BG = "#EAF7EF"`.
   - Cabecera del correo con borde superior `3px solid #3056ED`, logo oficial (respetando `MARCA`), pastilla de estado semántica en verde suave (`#EAF7EF` / `#16804A`), CTA principal en `#3056ED` y bloque de desglose tabular con `font-variant-numeric: tabular-nums`.
   - Mantener 100% compatibilidad con clientes de correo (estilos inline, tablas `role="presentation"`, sin SVG externos bloqueados por Gmail/Outlook).

### Ola F — Optimización CSS, Higiene Git y Verificación Integral
1. **Limpieza y rendimiento CSS (`ui.py`, `estilos_rediseno.py`, `estilos_v2.py`, `estilos_v3*.py`):**
   - Revisar reglas duplicadas o muertas pisadas por `estilos_v3*.py` y reducir peso redundante sin alterar ningún selector usado por pruebas o vistas legacy.
   - Verificar que `test_web_seguridad.py::test_tokens_css_definidos_y_cta_con_contraste_aa` pase sin tokens huérfanos.
2. **Higiene Git (`.gitignore`):**
   - Ignorar carpetas locales de capturas/paquetes pesados de revisión (`docs/rediseno-v3/capturas/`, `docs/rediseno-airbnb.zip`) si el equipo no desea versionar binarios pesados en git.
3. **Pruebas y Barrido E2E Obligatorio:**
   - Agregar `backend/growth/tests/test_mejoras_v35.py` cubriendo: cero emoji `🧾` en selector de pago, botón `Instagram` no full-width en academia, Lightbox accesible en galería, ordenamiento/paginación en explorador, Split-Screen en `/mensajes`, botón dividir pago en comprobante, correos con paleta `#3056ED` (sin `#0B7A57`) y permisos de cobro en `Hoy`.
   - Correr suite completa: `cd backend/growth && .venv/bin/python -m pytest -q` → **100% verde**.
   - Correr barrido Playwright completo contra Postgres + semilla: `cd backend/growth/tests/e2e && node barrido.mjs` → **206+ pantallas · 0 fallas** (CSP en bloqueo, 0 JS errors, 0 desbordes en 390 px y 1440 px, `<h1>` en toda vista).
