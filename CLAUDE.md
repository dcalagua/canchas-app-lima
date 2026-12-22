# CLAUDE.md — Pichangol

Guía para Claude Code al trabajar en este repo. **Responder siempre en español**
(el equipo es de Lima, Perú).

## Qué es

**Pichangol** — marketplace de reserva de canchas (fútbol, tenis, pádel) en Lima,
estilo "Airbnb de canchas". App **Flutter** (jugador + panel del dueño) con
backends **FastAPI/Python**. Producto de **EBIM** (marca endosante; en la app del
jugador es 100% Pichangol, EBIM solo aparece discreto como respaldo).

- Director / contacto: Dennis Calagua (dcalagua@ebim.pe).
- Repo GitHub ÚNICO y oficial: `dcalagua/canchas-app-lima` (`origin = https://github.com/dcalagua/canchas-app-lima.git`). Paquete Flutter: `canchas_lima`. **PROHIBIDO** trabajar, configurar remotos, pushear o abrir PRs contra el fork obsoleto `edumorenoebim/canchas-app-lima`. Antes de cualquier `git push` o `gh pr`, verificar siempre `git remote -v` apunta exclusivamente a `dcalagua/canchas-app-lima`.

## Reglas de trabajo

- **ESTO ES DESARROLLO REAL PARA PRODUCCIÓN. NO es demo ni piloto.** (Regla del
  director, repetida.) No tomar atajos justificados con "para el piloto está bien"
  ni "es solo demo": construir cada feature **de forma correcta y completa, lista
  para prod** (casos borde, datos reales, robustez). Si una solución tiene una
  versión "simple" y una "correcta", implementar la **correcta**; si de verdad hay
  que diferir algo, avisarlo explícito con su costo, no asumir que "por ser piloto
  da igual". Las referencias históricas a "piloto/QAS" en este doc son de
  ambientes/infra, NO permiso para bajar la calidad del código.
- **Idioma:** todas las respuestas al usuario en **español**.
- **Rama de desarrollo:** `claude/apk-google-maps-setup-fvpl9w`. Commitear y
  pushear ahí (`git push -u origin <rama>`). No crear PRs salvo que se pida.
- **PRODUCCIÓN SOLO CON AUTORIZACIÓN EXPLÍCITA (regla del director, ago-2026):**
  nada toca PRD hasta que el director diga "pasa a PRD" / "sube a producción".
  Eso incluye: push a la rama `prd`, migraciones o SQL sobre **PCG-PRD**
  (`xjoqotzfgniinxyxvhxj`), variables de `pg-backend-prd` en Railway y builds
  de PRD. Sin esa orden, se trabaja SIEMPRE contra dev/QAS: rama
  `claude/apk-google-maps-setup-fvpl9w`, Supabase **"Pichangol"**
  (`iuwnpjbxsltgmsybooeg`, otra cuenta — el conector MCP de Claude NO la ve) y
  torre `https://pg-backend-production-c176.up.railway.app/admin`. Ojo: el
  conector Supabase de Claude sí ve PCG-PRD, así que es fácil tocar producción
  por accidente; ante la duda, preguntar. Cada torre muestra a qué proyecto
  habla en Mantenimiento → Limpiar almacenamiento (línea "Base de datos / Storage").
- **No exponer secretos** en commits/PRs/código. El usuario ha pegado en el chat
  contraseñas/tokens (DB, Factiliza) — recordar rotarlos; nunca guardarlos en el
  repo. No incluir el identificador de modelo en artefactos del repo.
- **Builds solo por CI** (no hay Android SDK local). Ver "Build" abajo.
- **Scripts SQL → SIEMPRE dar el LINK de GitHub** (no solo la ruta): cada vez que
  creas o mencionas un `.sql` que el usuario debe correr, entrégale el enlace
  clickable `https://github.com/dcalagua/canchas-app-lima/blob/<rama>/<ruta>`
  (rama actual `claude/apk-google-maps-setup-fvpl9w`). El usuario corre los SQL a
  mano en Supabase.
- **Flutter 3.24.5**: NO existe `Color.withValues`/`.a`. Por eso
  `font_awesome_flutter` está **clavado en 10.8.0** (10.9.0 rompe el build).
- **MULTI-PAÍS SIEMPRE (regla del director, ago-2026):** TODO lo que se
  construya debe estar pensado para los 3 países del despliegue — **Perú,
  Bolivia y Ecuador** — desde el día uno:
  - **Moneda por país**: usar `paisActual.moneda` (S/, Bs, $) o
    `monedaDeCoordenadas(...)` para lo anclado a una sede; NUNCA "S/" fijo en
    UI, backend ni páginas públicas. Lo que viaja a la nube guarda su moneda
    (p. ej. `Campeonato.moneda`, `pichangol_bodega_productos.moneda`) para que
    las páginas públicas la muestren bien.
  - **Sin jerga local fija**: "Yape/Plin" solo si `paisActual.iso == 'PE'`
    (fuera: "QR / transferencia"); documento = DNI/CI/cédula según
    `docIdActual`/`PaisConfig`.
  - **Catálogos y sugerencias por país**: marcas/productos (bodega:
    `_sugerenciasPE/BO/EC`), prefijo telefónico (`codigoTelActual`),
    validación de documento por país.
  - **Pasarela por país** (`PaisConfig.pasarela`, la decide `paisActual`):
    PE → **Culqi** (tokeniza en la app; `pago_tarjeta_sheet.dart`), BO →
    **Libélula** (página hospedada en WebView; `pago_libelula.dart`), EC →
    **PayPhone** (botón de pagos hospedado en USD; `pago_payphone.dart`,
    backend `pagos/payphone.py` + `/pagos/ec/*`, hecho sep-2026; desde
    oct-2026 TODO cobro en USD pasa por la FACHADA `pagos/pasarela_ec.py`
    —`nombre()`, `disponible()`, `preparar()`, `confirmar()`,
    `reembolsar()`; los textos usan `pasarela_ec.nombre()`, nunca
    "PayPhone" fijo; `PASARELA_EC` elige el módulo, hoy solo `payphone`). **La
    página de PayPhone se abre en NAVEGADOR REAL (Chrome Custom Tab vía
    `launchUrl(inAppBrowserView)`), NUNCA en WebView:** PayPhone rechaza el
    WebView de Android ("No autorizado… intenta desde la página de origen")
    aunque dominio y puente estén bien; la misma URL en Chrome carga. La app
    se queda en un diálogo que sondea `/pagos/ec/pago/{id}` (y al volver al
    frente) hasta que el retorno confirme; el WebView queda solo de respaldo. Todo cobro
    entra por `PagoTarjeta.cobrar`, que enruta por país. **Sin pasarela
    configurada, en PRODUCCIÓN nunca se simula** (`kEsProduccion`): se avisa y
    se devuelve false; en dev/QAS cae a la pasarela simulada para probar.
  - **Comisión con MÍNIMO POR MONEDA (decisión del director, sep-2026):**
    5 % con mínimo **S/ 2 · \$ 0.50 · Bs 3** (`config.comision_min` en el
    backend, `PaisConfig.comisionMin` en el APK). Los endpoints
    `/pagos/comision-reserva`, `/pagos/liquidacion-online` y `/pagos/venta`
    reciben `moneda` (ISO o símbolo; vacío = PEN para APKs viejos) y la
    GUARDAN en el pago, así el desglose de liquidaciones recalcula con la
    moneda real. El APK la manda desde el país de las coordenadas de la
    cancha (`_accionContable`) o la moneda del producto. Test
    `test_comision_moneda.py`. La cuota individual de torneo
    (`/pagos/torneo/inscribir`) recibe `moneda` = `Campeonato.monedaSimbolo`
    desde el APK (vacío = PEN para APKs viejos; saldo en otra moneda →
    `moneda_distinta`), comisión con el mínimo de esa moneda (1-oct-2026).
    Pro, su renovación, la cortesía, la recarga por QR, el bono de recarga, el
    regalo de saldo y la matrícula (`/pagos/matricula`, por `pais`) también
    guardan su moneda real; los `moneda="PEN"` que quedan en
    `pagos/router.py` son cargos de Culqi (solo soles) o Servicios Pichangol
    (oculto, tarifa en soles) y llevan un comentario. Test
    `tests/test_pro_moneda_elo.py`.
  - **Montos de recarga por país:** `PaisConfig.recargas` (chips) +
    `recargaMin`/`recargaMax` ("Otro monto"): S/ 20-200 (10-1000), \$ 5-50
    (1-300), Bs 50-500 (20-3000). Para PRD subir el mínimo de EC a \$ 5.
  - Referencia central: `lib/config/pais.dart` (`PaisConfig`, `paisActual`).
  - **TRES países, no uno (decisión del director, sep-2026, opción C):**
    (1) **país que EXPLORA** = `paisActual` (GPS, pero el usuario lo elige a
    mano en la bienvenida, en la bandera de la barra de Explorar o en el
    banner "Parece que estás en Ecuador"; con elección explícita
    `paisElegido=true` el GPS ya no lo pisa, solo propone vía
    `sugerenciaPais`, una vez por viaje); (2) **país de CASA / billetera** =
    `appState.paisBilletera` (moneda congelada del saldo → país de su 1.ª
    cancha → `paisCasa` persistido → GPS); decide la moneda del saldo y la
    pasarela de RECARGA; se cambia en Perfil → "Mi país" SOLO con saldo 0;
    (3) **país del COBRO** = `paisDeCoordenadas(cancha.ubicacion)`: decide
    moneda y pasarela del checkout ("Pagas en $ · PayPhone"). NUNCA preguntar
    el país con un modal en cada arranque. Selector único:
    `widgets/selector_pais.dart`.

## App Flutter (`lib/`)

- **Estado central:** `lib/state/app_state.dart` (`appState`, ChangeNotifier).
  Persiste en `SharedPreferences` (usuario, saldo, movimientos, reservas,
  `canchasExtra`, `canchasEliminadas`).
- **Modelos:** `lib/models/models.dart` (`Cancha`, `Reserva`, `Deporte`,
  `Distrito`), `lib/models/club.dart` (`Club` = agrupación runtime de canchas por
  `club`; no se persiste).
  - `Cancha.precioHora` es **double** (precios con 2 decimales, signo `S/`).
  - `Cancha.reservable = registrada && verificada`.
  - `Cancha.pendienteVerificacion = registrada && !verificada`.
- **Datos:** `lib/data/sample_data.dart` (demo en memoria; club demo =
  `"Club Raqueta San Borja"`), `canchas_repo.dart` (Supabase tabla
  `pichangol_canchas`, fail-safe), `reservas_repo.dart`.
- **Servicios:** `propiedad_service.dart` (reclamo/OTP/estado/aprobar contra el
  backend growth), `growth_service.dart`, `places_service.dart` (Google Places;
  heurística de detección en `docs/heuristica-deteccion-canchas.md`),
  `supabase_service.dart`, `auth_service.dart` (Google Sign-In).
- **Pantallas clave:** `explorar_home_screen.dart` (mapa + menú jugador/dueño),
  `club_detalle_screen.dart` (ficha pública + panel pendiente con diagnóstico),
  `mis_canchas_screen.dart` (panel del dueño, agrupado por local),
  `agregar_cancha_screen.dart`, `registrar_cancha_screen.dart`,
  `editar_cancha_screen.dart`, `reservas_dueno_screen.dart` (cobros del dueño),
  `verificar_propiedad_screen.dart` (OTP), `validar_reclamo_screen.dart` (motorizado).
  > La administración del SaaS (reclamos, modo de aprobación) NO está en el APK:
  > vive en la **torre de control web** `/admin` (ver backend growth).
- **Tema:** `lib/theme.dart` (tokens del handoff EBIM: lima `#AEEA94`, bosque
  `#14463A`, etc., DM Sans). `lib/brand.dart` (nombre, eslogan, respaldo EBIM).
- **dart-defines (secrets de GitHub Actions):** `GROWTH_API_URL`
  (= `https://pg-backend-production-c176.up.railway.app`), `VERIF_API_URL`
  (= `https://eexpense-production.up.railway.app`, módulo de existencia),
  `MAPS_API_KEY`, `PLACES_API_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`,
  `APP_API_KEY` (secreto app↔backend; el APK lo manda en `X-App-Key`),
  `LANDING_BASE_URL` (dominio de marca para el enlace público de la landing).
  **OJO:** `GROWTH_API_URL` ≠ `VERIF_API_URL` (servicios distintos).

## Marca configurable + torneos con marca del organizador (20-oct-2026)

Pedido del director: gente del tenis pide un nombre más genérico ("Pichangol
suena a fútbol") y quiere hacer sus torneos y alquilar canchas aquí. Se hizo:
(1) **nombre y dominio de marca en UN solo lugar** — backend `config.MARCA` /
`config.MARCA_DOMINIO` (env `MARCA_NOMBRE` / `MARCA_DOMINIO`, defaults
Pichangol / www.pichangol.app); TODO texto visible de Python usa esas
constantes (f-string, o en plantillas con llaves el marcador `⟦MARCA⟧` +
`.replace("⟦MARCA⟧", MARCA)`), `legal/home.html` usa `{{MARCA}}` /
`{{MARCA_DOMINIO}}` (`empresa.rellenar`); APK `kBrandName` / `kBrandDominio`
en `lib/brand.dart` (cada literal visible usa `$kBrandName`). **Nunca escribir
"Pichangol" a mano en un texto visible**: `tests/test_marca_configurable.py` lo
impide (docstrings y comentarios sí pueden) y prueba que con `MARCA_NOMBRE`
=CanchaLibre las páginas lo muestran. NO dependen de la marca: tablas
`pichangol_*`, paquete `pe.ebim.pichangol`, ids, salas Jitsi (`llamada_service`
`salaDeEnlace`), claves de SharedPreferences. Cambiar de nombre de verdad =
variables en Railway + `kBrandName` + logos (`static/brand/`, assets del APK) +
dominio/ficha de Play (decisión pendiente del director). Producción corre
**Python 3.11** (Dockerfile): no usar sintaxis de f-strings de 3.12 (mismas
comillas anidadas, `\` en expresiones). (2) **Torneo con la marca del
ORGANIZADOR:** campo `Campeonato.organizador` (app: "Organiza (opcional)" en
crear/editar; web: `#orga` en el asistente; se conserva al duplicar);
`campeonato_web.organizador_de(c)` = organizador → academia (`academiaId`) →
auspiciador, logo del torneo → de la academia. La página `/c/{id}` pone su logo
y "Organiza X" en el hero, `<title>`/og con su nombre y al pie "Torneo de X ·
con la tecnología de {MARCA}"; el afiche cambia el pie a "Organiza X" +
"Inscripciones en {MARCA_DOMINIO}". (3) **Portada de raqueta `GET /tenis`**
(`web/portal_tenis.py`): canchas aprobadas de tenis/pádel/pickleball por local,
torneos vivos (`datos.campeonatos_publicos`), Busco partner, Liga, Boleadores,
Organiza tu torneo y "¿Tienes un club?"; enlazada en el menú ☰ y el pie. Test
`tests/test_portal_tenis.py`. (4) **LOGO configurable en la torre**
(`backend/growth/marca_logo.py`, pedido del director el mismo día): torre →
Comunicación → Datos de la empresa → "🎨 Logo de la marca" (`GET/POST
/admin/api/marca/logo`, `…/quitar`). El PNG/JPG se normaliza a 512×512 PNG
(recorta el borde transparente, centra con margen, conserva la transparencia;
mínimo 128 px, máx. 5 MB), se sube a Storage `canchas/marca/logo_<ms>.png` y la
URL queda en `stores.config[marca_logo_url]` + `marca_logo_v` (sin Storage,
base64 en `marca_logo_b64`). TODO lo que muestra el logo lo pide a
`GET /marca/logo.png` (`?v=` = versión; og:image → `/marca/logo-og.png`):
cabecera, favicon, diálogos y banner de la web, correos de pago
(`marca_logo.url_publica(base)`); las piezas Pillow (redes, video, agente)
usan `marca_logo.abrir()`. **Nunca volver a apuntar a
`/static/brand/logo_pin.png` en HTML.** APK: `/config/canal` publica
`marca_logo_url` → `lib/services/marca_remota.dart` (`MarcaRemota`,
cache-first en SharedPreferences + caché de disco; `LogoMarcaImagen`) usado en
`LogoCuadrado`, `PichangolWordmark` (logo + `kBrandName`), `LogoPichangolVivo`
y `ChatBurbuja`. El ícono del celular y el splash nativo siguen compilados en
el APK (cambiarlos = assets nuevos + build). Test `tests/test_marca_logo.py`.

## CAMBIO DE MARCA: CanchaLibre en `www.canchalibre.pe` (21-oct-2026)

Decisión del director: la marca pasa a **CanchaLibre** y el dominio a
**`www.canchalibre.pe`** (apex `canchalibre.pe` → www); `pichangol.app`
REDIRIGE al nuevo. Defaults en código: backend `config.MARCA = "CanchaLibre"`,
`MARCA_DOMINIO = "www.canchalibre.pe"`, `MARCA_URL`, `MARCA_HASHTAG`
(`#canchalibre`); APK `kBrandName`/`kBrandDominio` + `APP_LABEL`, permisos y
canal de notificación en `tool/configure_platforms.py`; App Links del manifest
suman `www.canchalibre.pe` y `canchalibre.pe` (los de pichangol.app siguen).
**NO cambian:** paquete `pe.ebim.pichangol`, esquema `pichangol://`, tablas
`pichangol_*`, salas Jitsi, claves de SharedPreferences. **Variables nuevas:**
`CORREO_DOMINIO` (remitente `no-reply@<dominio>`; default `pichangol.app`, el
ya verificado en Resend: cambiarlo a `canchalibre.pe` recién cuando Resend lo
verifique) y `DOMINIOS_VIEJOS` (vacío por defecto; con
`pichangol.app,www.pichangol.app` todo GET/HEAD a esos hosts salta 301 a la
misma ruta en `MARCA_URL`; los POST —webhooks, callbacks de pasarela— se
atienden sin redirigir y `/.well-known/` nunca se redirige). Activarla SOLO
cuando `www.canchalibre.pe` ya resuelva con SSL en el mismo servicio. La suite
fija la marca vieja por env en `tests/conftest.py`;
`test_marca_configurable.py` prueba los defaults nuevos y
`test_dominio_raiz.py` la redirección. Las referencias a "pichangol.app" de
más abajo son históricas.

## REDISEÑO AZUL de la web (9-nov-2026, rama `feat/web-rediseno-azul`)

PDF del diseñador ("Soluciones EBIM", 7 frames). Detalle y pendientes:
`docs/plan/REDISENO_AZUL.md`. Solo web (el APK sigue con su paleta).
- **Paleta** (`web/ui.py::TOKENS`): azul `#3056ED` (CTA, barra, pie) · `#2442C4`
  (hover) · `#7E98FF` SOLO decoración (con texto blanco no llega a AA) · tinte
  `#E3E8FF` · texto `#333333`. Los nombres viejos (`--esmeralda`, `--noche`,
  `--tinte`) apuntan a estos valores; el verde queda SOLO para estados (`--ok-*`).
  **No escribir verdes de marca a mano** en pantallas nuevas.
- **CSS del rediseño** en `web/estilos_rediseno.py`, al FINAL de `ui.CSS`.
- **Cabecera** = barra azul fija + pastillas por deporte + franja celeste con el
  buscador (`ui.cabecera(extra_banda=)`); el `<header>` es `display:contents`
  (solo la barra es sticky; quien mida la cabecera suma sus franjas).
- **Íconos de línea** en `web/iconos.py` (`iconos.svg("futbol")`, `currentColor`).
- **Logo**: `static/brand/cl_*`; `ui.wordmark(color="blanco"|"azul")` y
  `ui.logo_apilado()` usan el del diseñador solo si la marca es CanchaLibre y la
  torre no tiene logo propio. `marca_logo` cae a `logo_canchalibre.png`.
- **Portada**: los estilos de sus secciones viven en `legal/home.html` (bajo
  `.marca`); el precio de Pro sale de `pro_precio_soles` (`{{PRO_PRECIO}}`).
  Las tarjetas de servicios conservan `class="prod"` (Culqi: ≥5 servicios).
  Orden: canchas → Qué ofrecemos → Servicios → Cómo funciona → Pagos →
  "Compra segura" (Términos/Devoluciones/Privacidad/Libro en 4 tarjetas con
  desplegables; el formulario del Libro sigue integrado en la raíz) → Contacto.
- Test `tests/test_rediseno_azul.py`; barrido e2e en verde (204 pantallas).

## REDISEÑO WEB v3 (21-dic-2026, rama `feat/web-rediseno-v3`)

Aprobado por gerencia. Plan: `docs/plan/PLAN_EJECUCION_REDISENO_V3.md`; capturas
antes/después: `docs/rediseno-v3/`. Solo web + torre. REEMPLAZA lo visual del
rediseño azul y del anfitrión donde se contradigan (barra azul, banner, pie azul,
5 desplegables); las reglas de datos, pagos y permisos de esas secciones siguen.
- **Paleta** (`ui.TOKENS`): azul `#3056ED` · hover `#2442C4` · tinte `#E3E8FF` ·
  suave `#F3F5FF` · tinta `#1B2140` · secundario `#5A6278` · bordes `#E5E9F5` /
  `#CFD7EC` · superficie `#F6F8FC` · verde `#16804A` solo estados · ámbar
  `#9A4F08` sobre `#FFF4E5` (AA). Cero colores de otras marcas.
- **Hojas** al FINAL de `ui.CSS`: `web/estilos_v3.py` (cabecera, pie, explorador,
  ficha, comprobante, academia), `estilos_v3_jugador.py`, `estilos_v3_anfitrion.py`.
- **Cabecera pública**: barra BLANCA fija con filo azul de 3 px, logo azul,
  secciones al centro (`ui._cab_links`), pastilla "Modo anfitrión", mensajes y
  avisos (`a.cab-ic`), pastilla ☰ + avatar (`#btnMenu.usr-pill`). Sin banner:
  buscador flotante + categorías con subrayado azul + `<h1>` VISIBLE
  (`.expl-cab`). Las páginas interiores ya no tienen `.cl-banda`.
- **Celular**: barra inferior fija `ui.barra_movil()` (no en la ficha con
  `con_barra`, ni en el chat, ni en el anfitrión). El `<body>` NO lleva clase
  nueva: el espacio lo da `.tabbar-esp`.
- **Pie** claro en 4 columnas + fila legal (razón social, RUC, Términos,
  Privacidad, Devoluciones, Libro).
- **Explorador**: tarjetas sin caja 4/3/2/1 columnas, foto 4:3, mapa dividido.
- **Ficha** (`web/ficha.py`): `_ficha_cab` (título + galería de mosaico
  `comun._galeria`: 5 fotos `bento`, 3-4 normal, 2 `par`, 1 `una`) +
  `_ficha_info` (anfitrión, 3 datos clave, servicios en 2 columnas) + pasos +
  tarjeta fija `.fx-dos .resumen`; reseñas con barras. Comprobante con código
  corto + QR. Academia con el mismo esqueleto `.fx`.
- **Jugador**: íconos de `web/iconos.py` vía `web/jugador_ui.py`; dentro de JS,
  `<i class=jgi-nombre>`. **Anfitrión** (`nav_anfitrion.py`): Hoy · Calendario ·
  Ingresos · Publicar cancha · Módulos (panel con `GRUPOS_MENU`). **Torre**:
  barra lateral blanca 248 px; íconos con el marcador `⟦i:nombre⟧`.
- **Emojis**: fuera de la interfaz. Se conservan los que son DATO (emoji del
  catálogo de servicios extra, reacciones de canales, textos de push/WhatsApp).
- Tests `tests/test_rediseno_v3.py`; barrido e2e en verde (206 pantallas).

## MEJORAS WEB v3.5 (21-dic-2026, rama `feat/web-mejoras-v35`)

Plan: `docs/plan/PLAN_MEJORAS_FASE2_V35.md`; resultado y capturas: `docs/rediseno-v35/`.
Solo web + correos. Test `tests/test_mejoras_v35.py`.
- **Íconos en JS:** `pcgIcono('nombre', tam)` / `pcgIconoDe(emojiONombre)` (mismos trazos de
  `web/iconos.py`, inyectados en `ui.JS_NAV`). `pcgConfirmar/pcgAvisar({icono})` aceptan el
  nombre del ícono (o un emoji viejo, que se traduce con `ui._ICONO_DE_EMOJI`). **No poner
  emojis en la interfaz**; `ui.boton_whatsapp` ya trae el ícono por defecto.
- **Comportamientos por atributo (en `JS_NAV`, sin manejadores en línea):** `data-compartir`
  (compartir / copiar enlace), `data-fav='<id>'` (favorito optimista con reversión),
  `.galeria[data-fotos]` (visor de fotos: `comun.galeria_visor(clase, partes, fotos)`; tras
  pintar una galería por JS llamar `pcgGaleria()`), doble envío bloqueado en todo `<form>`
  (`data-enviando` + `aria-busy`; `data-reenviable` lo excluye) y `pcgOcupado(btn, on)`.
- **Explorador:** conteo `#resCuenta` (`aria-live`), orden `#selOrden` (cerca · precio ·
  calificación) y páginas de 12 (`PAG`; con búsqueda o filtros se muestra todo).
- **Ficha:** `#btnSiguiente` "Siguiente turno libre hoy" (si hoy no queda nada, salta a mañana).
- **Mensajes:** `/mensajes` = dos columnas (340 px + chat) desde 900 px; el chat se abre sin
  recargar con `GET /web/mensajes/panel?k=` (`_panel_chat(h1=False)`: título en `<h2>`) y
  `window.mjChat(cfg)` (re-entrante: devuelve su cierre). En el celular, la lista y el chat a
  pantalla completa como antes.
- **Anfitrión · Hoy:** pastillas Todas / Pagadas / Por cobrar con contador y botón
  `data-cobrar` (solo si `permisos.canchas_para(email, MARCAR_PAGO)` incluye la cancha) →
  `pcgConfirmar` → `POST /anfitrion/reserva/{id}/pagado` y refresco de cifras en sitio.
- **Anfitrión · Calendario:** tras reservar, bloquear o quitar se refresca la grilla en sitio
  (`refrescar()` en `_JS_MC`; los datos van en `#mcCalJ` / `#mcResJ`), foco atrapado en el modal.
- **Correos (`correos.py`):** paleta de la web (`_AZUL`, `_TINTA`, `_TENUE`, `_BORDE`, `_FONDO`),
  filo superior azul, montos tabulares. Verde SOLO en la pastilla de pago confirmado
  (`_pastilla(etiqueta)`); avisos y recordatorios van en azul.
- **CSS:** se quitaron 257 reglas sin uso (307 → 288 KB). Antes de borrar una clase "sin uso",
  ojo con las que se arman por partes (`mc-n{n}`, `n{nivel}`, `p{pct}`).

## MEJORAS WEB v4 (21-dic-2026, rama `feat/web-auditoria-v4`)

Plan: `docs/plan/AUDITORIA_Y_PLAN_V4_PG.md`. Solo web, correos y torre; sin SQL. Tests
`tests/test_mejoras_v4.py` (lo crítico) y `test_mejoras_v4_{publicas,jugador,anfitrion,torre}.py`.
- **Cortacircuitos de Postgres** (`db/pg.py`): tras un fallo de conexión el pool no reintenta
  durante `PG_PAUSA_SEG` (15; 0 = apagado) y responde al instante con `BaseEnPausa`; al terminar
  la pausa UN hilo prueba. `PG_CONNECT_TIMEOUT` = 4 s. `/health` trae `db_error_hace_seg`.
- **País en el navegador:** `pcgPaisDe(lat, lng)` (en `ui.JS_NAV`, cajas de `paises._CAJAS`).
  Nunca escribir otra función de país en una página.
- **Portada:** la 1.ª tarjeta arranca a ≤320 px (PC) / ≤280 px (celular). Una franja
  `.expl-barra` (ubicación + km · conteo + orden), sin chips rápidos (todo va en Filtros). UN solo
  estado vacío: `_sin_publicados()` si no hay nada publicado, `#vacio` (`pintarAviso`) si el radio o
  los filtros lo dejan fuera. En el celular el buscador se abre desde `#busqMov`. El radio elegido
  llega a OSM (`/web/descubrir?radio_m=`, 5-30 km; Google no cambia).
- **OSM** (`web/osm.py`): `NO_DEPORTIVOS` (palabras completas) e `IDS_EXCLUIDOS`; al cambiar reglas
  subir `REGLAS` para que se vuelva a sembrar la tabla del APK.
- **`legal/home.html`** son solo las secciones de comercio (estilo claro). El formulario del Libro es
  UNO: `legal.router.libro_formulario()` (portada y página propia). `/legal/*` usan `ui.shell`.
- **Mapa de las fichas:** un componente, `web/mapa_ficha.py` (Leaflet se carga al usarse).
- **`/entrar`:** el acceso de revisión va plegado en `<details id='revision'>` (`#revision` lo abre).
- **Mensajes en escritorio:** abre sola la conversación más reciente (y queda leída).
- **Anfitrión:** los montos usan `total_con_extras`; la ocupación cuenta solo turnos que el club
  ofrece; Clientes pagina en el servidor (`POST /anfitrion/clientes/ficha`); conectar Culqi y medios
  de cobro es SOLO del dueño.
- **Correos:** `_pastilla` roja si el pago no salió; el monto va en la moneda del pago.
- **Torre** (`propiedad/panel.py`): todo dato va con `esc()`; dentro de un `onclick`, con `jsa()`; los
  enlaces, con `urlSegura()`. Diálogos solo con `modalConfirmar()`. Sección en el hash
  (`#cobros/libro`), listas con buscador + páginas, montos por moneda sin sumarlos (`Venta.moneda`),
  Consultas de canchas y reservas de solo lectura (`propiedad/consultas.py`).
- **Barrido:** rol `torre` (`E2E_ADMIN` = token de la torre).

## MODO ANFITRIÓN v4.1 (21-dic-2026)

Jerarquía y color semántico (REEMPLAZA "íconos sobre tinte" de v3). Solo web; tests en
`tests/test_mejoras_v4_anfitrion.py`.
- **Color de los íconos:** azul `#3056ED` agenda · verde `#16804A` plata cobrada · ámbar `#D97706`
  pendiente · índigo `#4F46E5` métrica · rojo `#C13515` deuda; trazo blanco. Lo secundario sigue en
  tinte (`suave`, `claro`, `tinta`). En Negocio `_cifra` elige el color por su ícono (`_COLOR_CIFRA`).
  El ámbar sólido NO es para texto: texto ámbar = `#B45309` / `#9A4F08`.
- **Hoy:** saludo → comprobantes → 4 cifras → `.ai-grid` (calendario | pendientes, ingresos, accesos) y
  las reservas del día DEBAJO del calendario. No intercalar nada entre las cifras y el calendario.
  Sin canchas: `_bienvenida` en dos columnas ("Yape" solo en Perú).
- **Barra:** suma Reportes (dueños); una sola fila hasta 861 px (textos cortos en ≤1360 px).
  Grupo nuevo de módulos = agregarlo a `nav_anfitrion.COLOR_GRUPO`.

## PULIDO WEB v4.2 (21-dic-2026)

Solo web y torre. Tests al final de `tests/test_mejoras_v4.py` y `test_mejoras_v4_anfitrion.py`.
- **`<select>` del anfitrión:** una sola flecha para todos (`body.pcg-anf select` en
  `estilos_v3_anfitrion.py`); no dibujar otra ni pisar su `padding-right` (34 px).
- **Barra del anfitrión ≤900 px:** "Módulos" va tercero y es `sticky`: siempre a la vista.
- **Tiras deslizables:** se suman a la lista de `bordesTabs()` (`ui.JS_NAV`) y a la regla
  `.mas-der/.mas-izq` de `estilos_v3_jugador.py`; el borde se desvanece solo si hay más.
- **Academia:** fotos primero, logo al final; `.con-logo` solo si el logo es la única imagen.
- **`/partidos`:** el botón flotante sube solo cuando va a tapar otro botón o enlace del pie.
- **Correr pytest sin las variables del servidor local** (`DATABASE_URL`…): si están exportadas, falla.

## FOTOS DE EJEMPLO v4.3 (21-dic-2026)

Solo web. Tests al final de `tests/test_mejoras_v4.py`.
- **Foto referencial:** un local REGISTRADO sin fotos muestra `static/brand/fotos/<deporte>.webp` (< 100 KB) con la
  etiqueta "Foto referencial". Siempre vía `comun.ref_attr(dep)` (`data-ref` + etiqueta), nunca una sin la otra. Lo no
  registrado (`.lst.pend`, `/lugar`) NO lleva foto. Los `cancha_*.svg` siguen como respaldo.
- Las URLs de esa carpeta guardadas en una cancha (demos de QAS, `docs/piloto/qas_fotos_ejemplo_canchas.sql`) no cuentan
  como fotos propias, llevan la etiqueta y desaparecen con la primera foto real (`comun.sin_referenciales`).
- **Mapa:** `pinYo()` = punto azul debajo de los precios. **Ficha:** sin turno, el botón lleva a `#reservar`.
  **Marketplace:** sin sesión no hay "Comprar", se pide iniciar sesión.

## REDISEÑO DEL MODO ANFITRIÓN (16-nov-2026, rama `feat/web-rediseno-anfitrion`)

40 capturas del diseñador (`Downloads/Soluciones EBIM_2`). Inventario, errores
del diseño que NO se copian, decisiones por defecto y fases F0–F8:
`docs/plan/REDISENO_ANFITRION.md`. Solo web.
- **F0 hecha: barra BLANCA con 5 desplegables** (`web/nav_anfitrion.py`:
  HTML + CSS + JS). Los grupos salen de `anfitrion.GRUPOS_MENU` (el diseño los
  calca); cada módulo tiene color + ícono de línea (`ICONOS`, `iconos.py`) y
  texto corto sin jerga de un país (`DESC`). `ui.shell()` la pone sola en TODA
  ruta `/anfitrion/*` con sesión (usa `ui.RUTA_REQUEST`, que fija el middleware
  `_SeoAmbiente` de `main.py`) y agrega `body.pcg-anf` (fondo celeste);
  `ui.cabecera(modo="anfitrion")` delega en `nav_anfitrion.barra()`. Las
  pestañas Hoy/Calendario/… van como sub-navegación (`.anf-subtabs`) hasta F2.
  Recepción (solo encargado) no ve `permisos.MENU_SOLO_DUENO` ni Encargados.
  Celular (≤1100 px): botón "Menú" + acordeón. Pastilla "Modo anfitrión" →
  modo jugador; el avatar abre el menú de la cuenta. **Módulo nuevo del
  anfitrión = agregarlo a `GRUPOS_MENU` + `nav_anfitrion.ICONOS`** (el test
  `tests/test_nav_anfitrion.py` lo exige). Logo de la barra = APILADO azul
  (`cl_apilado_azul.png`, variante que eligió el usuario).
- **F1 hecha: `/anfitrion` = TABLERO** (`web/anfitrion_inicio.py`; reemplaza al
  menú de tarjetas, que ahora vive en la barra). Cifras reales: Reservas de hoy,
  Pagos por confirmar (`cobro_directo_web.pendientes_operables`), Cobrado hoy
  POR MONEDA (`anfitrion_negocio.caja_dia`; otra moneda va como "+ $ 20", nunca
  se suman) y Ocupación; calendario semanal compacto de una cancha (`?cancha=`,
  4 días antes → 2 después; en celular 4 días) con la misma regla de turnos que
  el calendario operativo (reglas del club + fecha real de madrugada);
  Pendientes de hoy; Ingresos 7 días; Accesos rápidos. Recepción no ve plata.
  Sin canchas: bienvenida "Registra tu primera cancha". Test
  `tests/test_inicio_anfitrion.py`.
- **F2–F8 hechas (16-nov-2026): TODAS las vistas** sobre el kit
  `web/vista_anfitrion.py` (`cabecera`, `kpi(s)`, `panel`, `pasos`, `pill`,
  `segmentado`, `vacio`, `aviso`, `lista_lateral`, `tabla`, `vista`; tokens
  `--anf-*` en `ui.TOKENS`) y una hoja por grupo `web/estilos_v_<canchas|club|
  negocio|comercio|academia|perfil>.py` (prefijos de clase propios: `vmc`/`mc-`,
  `vcl-`, `vn-`, `vc-`…, para no chocar). **Toda vista nueva del anfitrión usa
  el kit.** Mis canchas unificado (`/anfitrion/mis-canchas` = `/calendario` =
  `/canchas`: lista de locales + calendario Semana/Día + menú contextual;
  `POST /anfitrion/bloqueo-dia`), asistente Agregar local (mismo POST,
  borrador en localStorage), copiar reglas (`POST /anfitrion/reglas/{id}/
  copiar`), sugerencias de ocupación, `POST /anfitrion/disponibilidad/lote`,
  `GET /anfitrion/fijas/vista-previa`, `POST /anfitrion/cobros/recordar-todos`,
  Mi perfil `/anfitrion/perfil` con **preferencias de avisos**
  (`prefs_avisos.py`; Novedades nace APAGADA por consentimiento; recibos,
  devoluciones y cancelaciones siempre salen; los títulos clasificados están
  amarrados por test) y **cerrar sesión en todos los dispositivos** (época por
  correo en `sesion.py`, `stores.sesion_epocas`). Detalle y pendientes de
  decisiones en `docs/plan/REDISENO_ANFITRION.md` §8 (Llenar cancha conserva el
  mensaje LIBRE con sugerencias; no-show/cobrar-en-cancha NO se implementan).

## Dominio oficial: `pichangol.app`

El dominio de marca **YA ESTÁ REGISTRADO Y VIVO**. En Railway (`pg-backend`) el
custom domain **`www.pichangol.app`** apunta al servicio (SSL activo, verde);
también existe `pg.ebim.pe`. **`https://www.pichangol.app` es el dominio de
marca/PRODUCCIÓN** de las landings. En el **piloto** (dev/QAS, provisional) las
landings usan **`https://pg.ebim.pe`** y se RESERVA `pichangol.app` para PROD
(ver «Estrategia de ambientes» más abajo). El host `*.up.railway.app` queda solo
para la API del APK.

- **Landing pública:** `https://www.pichangol.app/l/{academiaId}` (motor FastAPI
  en `backend/growth/marketing/`, ruta `GET /l/{id}`).
- **Cómo se arma la URL:** el APK usa el dart-define `LANDING_BASE_URL`
  (`lib/services/pagos_service.dart`, `landingUrl`); si está vacío cae al host del
  API. El backend emite `canonical`/`og:url` con la env `LANDING_BASE_URL`
  (`config.py` → `marketing/router.py` → `marketing/landing.py`), fallback a
  `PUBLIC_BASE_URL` o al host de la request.
- **Para activarlo hay que setear el valor en dos lados** (por entorno):
  secret `LANDING_BASE_URL` en GitHub Actions (para el APK) **y** variable
  `LANDING_BASE_URL` en Railway `pg-backend` (para el HTML) = `https://pg.ebim.pe`
  en el **piloto**, `https://www.pichangol.app` en **PROD**.
- **Home de marca en la raíz (`GET /`, hecho sep-2026):** el backend sirve
  `backend/growth/legal/home.html` (antes `landing/index.html`, que no se
  servía en ningún lado y `www.pichangol.app/` daba 404). Es la **URL del
  comercio** que se declara en Culqi/PayPhone al afiliar: razón social, RUC,
  contacto, términos, cancelaciones, Libro de Reclamaciones y enlaces a
  `/legal/*`. Test `test_home_de_marca_en_la_raiz`. **Requisitos de Culqi
  para la URL del comercio (infografía, sep-2026), ya cubiertos:** ≥5
  servicios con foto (SVG inline), descripción y precio visible + botón de
  compra (sección `#servicios`, enlaza a Play); **Libro de Reclamaciones
  INTEGRADO** (INDECOPI: no correo ni formularios externos): la home hace
  `POST /reclamaciones` (`legal/router.py`, número `PICH-AAAAMMDD-NNNN`,
  `stores.reclamaciones` en el snapshot) y el operador lo atiende en la
  torre `/admin` → Cobros → Libro de Reclamaciones (responder en ≤15 días
  hábiles); SSL en todo el dominio; contacto con número, correo y dirección.
  Culqi además exige que la app esté PUBLICADA en Play (o darles acceso de
  tester). La URL registrada en Culqi debe ser `www.pichangol.app`, NO
  `grupoebim.com` (observación de Culqi, sep-2026).
- **RESERVA WEB (fase 1, hecho sep-2026, autorizado por el director):**
  `backend/growth/web/` — `GET /canchas` (catálogo de canchas verificadas,
  agrupado por país, filtro `?deporte=`), `GET /reservar/{id}` (fecha,
  horarios libres con precio, datos del cliente, extras, **Culqi Checkout
  v4** con Yape + tarjeta), `GET /web/disponibilidad/{id}?fecha=` (JSON),
  `POST /web/asegurar` (INSERT `pichangol_reservas` estado `nueva` con
  hold de 10 min, id `web_<epoch_ms>_n`, firma HMAC), `POST /web/pagar`
  (cargo Culqi → `confirmada`+`pagado`+`medio_pago` → `/pagos/
  liquidacion-online` billetera-first → push "Nueva reserva 📅" al dueño),
  `POST /web/liberar`, `GET /reserva/{id|grupo}` (comprobante). Lee y
  escribe las MISMAS tablas del APK por Postgres directo (`web/datos.py`,
  `DATABASE_URL`, sin RLS) — el dueño ve la reserva web en su agenda como
  una online más; el UNIQUE `(cancha_id, fecha, hora_inicio)` evita la
  doble reserva. `web/horarios.py` es ESPEJO de `Cancha` (slots, cierre
  que cruza medianoche, fecha real de madrugada, hora feliz, descuentos por
  slot, bloqueos). **Multi-país:** en soles se cobra con Culqi en la misma
  página; en \$ y Bs con la pasarela HOSPEDADA del país (ver "COBRO WEB EN
  USD/BOB"); sin pasarela configurada (en PRD) la ficha manda a la app. El checkout se muestra
  con cualquier `CULQI_PUBLIC_KEY` (también `pk_test`, para que Culqi lo
  revise en PRD antes de dar las llaves live); el APK sigue apagado hasta
  `sk_live`. Tests `test_web_reservas.py` (base simulada). **Look & feel =
  el del APK** (decisión del director, sep-2026): `web/ui.py` es el sistema
  de diseño web (tokens de `lib/theme.dart`: Montserrat, azul noche
  `#0F1B2D`, esmeralda `#0E8F67`, papel `#F4F7FA`; wordmark Pichang[o]l con
  la pelota SVG; chips/tarjetas/botones Airbnb; marcas Yape/Visa/MC; sello
  "✓ Verificada"); `ui.shell()` envuelve TODAS las páginas públicas y la home
  usa los mismos tokens. Assets de marca en `backend/growth/static/brand/`
  (`/static/...`, montado en `main.py`; favicon/OG). Reserva: tira de 14
  días (Hoy/Mañana/…), selector de deporte si la loza es multiuso, resumen
  fijo "Resumen de tu reserva" (barra inferior en móvil), skeleton al
  cargar, comprobante con check animado + `.ics` + Cómo llegar + WhatsApp,
  JSON-LD `SportsActivityLocation`, 404 propio. **`/canchas` es la pantalla
  inicial "Explorar" de la web (sep-2026):** pide ubicación al cargar (y con
  el botón "Usar mi ubicación"), ordena por cercanía con la distancia en cada
  tarjeta, pone primero el país del usuario (cajas de `paises._CAJAS`
  pasadas al JS) y muestra un mapa **Leaflet + OpenStreetMap** (sin API key)
  con pines de precio y popup "Ver horarios"; la ubicación se recuerda en
  `localStorage`. **SOLO LO CERCANO (queja del director, 3-oct-2026: "estoy en Ecuador
  y me salen canchas de Perú"):** con la ubicación del usuario la web muestra
  SOLO canchas, descubiertas, academias y pines a ≤ radio (`RADIOS` 5/10/20/30
  km, **10 por defecto**, selector `#selRadio` en la línea de ubicación,
  `localStorage pcg_radio`), igual que el APK (`radioBusquedaKm`, default 10
  desde este cambio con migración única 20→10, `radio_busqueda_10_v1`). Vacío:
  "No hay canchas a N km de ti…". Buscar por nombre/zona NO aplica el radio.
  Sin permiso de ubicación se sigue mostrando todo por país (SEO/escritorio).
  Test `test_explorador_con_ubicacion_solo_muestra_lo_cercano`. Banderas como SVG (`ui.bandera`): los emoji de bandera no
  se ven en Windows. Regla anti scroll horizontal: `html,body{overflow-x:
  hidden}` + `minmax(0,1fr)`/`min-width:0` en las columnas de la grilla.
  **Canchas NO verificadas NO salen en la web hasta ser aprobadas (regla
  del director, 23-sep-2026, "sigue el flujo como en el app"; REVIERTE la
  decisión anterior de mostrarlas con "Aún sin verificar"):** el explorador
  lista solo `datos.reservable(c)` (verificada + con dueño, espejo de
  `Cancha.reservable`); `datos.canchas_publicas()` sigue trayendo todas las
  registradas para otros usos. La ficha `/reservar/{id}` de una cancha en
  verificación CON dueño responde 404 ("Esta cancha aún está en
  verificación") salvo al propio dueño (vista previa con "Reserva desde la
  app"); el LEGADO sin dueño sí se abre por enlace para reclamarlo.
  `/web/asegurar` responde `no_verificada`. El modal de filtros ya no tiene
  "Tipo de local". Dedup de descubiertas: contra las registradas CON dueño;
  el legado sin dueño no se descuenta (su pin de Google sigue) y "Reclámala"
  → `/anfitrion/nueva?place&lat&lng` ADOPTA la fila legado a ≤120 m
  (`anfitrion._legado_cerca`) en vez de duplicarla. **FICHA = LOCAL (queja
  del director: "sale el nombre de la cancha en vez del local"):** `_ficha`
  pone de título `_titulo_local(c)` (= `club`, como `club_detalle` del app),
  la cancha debajo y, si el local tiene varias (`_hermanas`: mismo `club`,
  aprobadas + las del dueño que mira), chips para cambiar de cancha;
  `<title>`, descripción, JSON-LD y "Cómo llegar" usan el local. Test
  `test_no_verificadas_no_salen_hasta_ser_aprobadas`.
  **TARJETA DEL EXPLORADOR = UN LOCAL (queja del director, 23-sep-2026:
  "sigue saliendo el nombre de la cancha como nombre del local"):**
  `_agrupar_locales` junta las canchas aprobadas por `club` (como
  `Club.agrupar`/`ClubCard` del app) y `_tarjeta(grupo, ratings, fecha)`
  pinta título = local, zona, "N canchas · deportes · horario (el más
  temprano–el último cierre) · duración", precio "desde" el más barato y ★
  ponderado de todas. `data-ids` lleva todas las canchas: el filtro de
  fecha+hora oculta el local solo si NINGUNA tiene turno libre y el enlace
  apunta a la cancha que SÍ lo tiene (`idsDe` en el JS); `data-pasos` y
  `data-sup` con varios valores para Duración/Superficie del modal.
  **Canchas DESCUBIERTAS en Google también (sep-2026):** `web/descubrir.py`
  llama a la MISMA Edge Function `places-cerca` que el APK (key de Places
  como secret de Supabase; el backend usa `SUPABASE_URL` + `SUPABASE_ANON_KEY`)
  y aplica la misma heurística de `places_service.dart` (`deporte_de`), con
  caché en memoria por celda de ~2 km + país (6 h) y dedup contra las
  registradas (nombre + <120 m). `GET /web/descubrir?lat&lng[&fotos=1][&deporte=]`
  (la pestaña activa viaja al servidor y filtra: en Tenis no salen canchas de
  fútbol descubiertas, queja del director sep-2026; `buscarEnGoogle` también
  filtra por `C.dep`); el
  explorador las pinta en "Más canchas cerca de ti" con "Aún sin registrar",
  "Reservar en la app", "Cómo llegar" y "¿Es tuya? Reclámala"; pines grises
  en el mapa. Sin Supabase/key → lista vacía, la web sigue.
- **ACADEMIAS EN EL EXPLORADOR (pedido del director, sep-2026: "he creado
  una academia, ¿cómo la busco por acá?"):** `datos.academias_publicas()`
  (`pichangol_academias` no eliminadas, `data` = `Academia.toJson`) →
  sección `#academias` (`.grupo-aca`, título "🎓 Academias [de tenis]") entre
  las canchas registradas y las descubiertas, filtrada por la pestaña de
  deporte (`academia.deporte == dep`; natación solo en "Todas") y ORDENADA
  POR CERCANÍA con las canchas (`ordenar()` también recorre `.grupo-aca`).
  `router._tarjeta_academia`: `<a class='lst aca'>` a su página `/l/{id}`,
  logo/fotos o emoji del deporte, badge "🎓 Academia", sede · zona, "N
  programas · a X km", "S/ 250 al mes desde" (mínimo `precioMes` de sus
  planes, moneda congelada o la del país de la sede) o "Consulta precios",
  botones Ver academia / 💬 WhatsApp (`span.wa[data-wa]` + handler;
  prefijo del país de la sede si el número es local) / 📍 Cómo llegar
  (`.ir`). **OJO: la tarjeta es un `<a>`; un `<a>` anidado (el WhatsApp
  fue así en la 1.ª versión) hace que el navegador parta la tarjeta en
  tres.** En el JS las academias pasan solo por texto/cercanía (`pasaBase`
  devuelve true para `.aca`, se saltan `pasaFil`), la sección se oculta si
  ninguna pasa, y en el mapa llevan pin `🎓 Deporte` con popup "Ver
  academia". **Botones (pedido del director, sep-2026):** "Ver academia"
  abre la FICHA WEB `/academia/{id}` (ver abajo; existe siempre). ~~SOLO si el dueño generó su página~~ (versión anterior: (`/l/{id}` existe en `stores.landings`;
  si no, esa ruta responde 404 "Landing no disponible"); en su lugar salen
  las REDES registradas (`Academia.redes`: instagram/facebook/tiktok/youtube/
  web, `_botones_redes` + `_url_red` acepta @usuario o URL completa) con
  logo SVG inline y color de marca (`.red-<red>`), enlace directo en pestaña
  nueva (`span.wa[data-wa]`). Sin redes → ningún botón. Una tarjeta sin
  página (`data-sinpagina='1'`, `href='#'`) no navega: el clic abre su
  primera red/WhatsApp; el popup del mapa hace lo mismo. **PESTAÑA "🎓
  Academias" en la cabecera (pedido del director, sep-2026: "¿dónde busco
  academias?"):** última de `CATEGORIAS` (`?deporte=academias`,
  `solo_aca` en `_explorar`): solo academias de TODOS los deportes,
  ordenadas por cercanía; sin canchas registradas, sin descubiertas
  (`descubrir()`/`buscarEnGoogle()` se saltan con `C.dep==='academias'`),
  sin barra/modal de Filtros (amenidades y precio por hora no aplican), el
  "Dónde" dice "Busca academias por nombre o zona" y filtra por texto;
  vacío propio y, sin academias, CTA "Publicar mi academia". Test
  `test_academias_en_el_explorador_por_deporte_y_cercania`.
- **FICHA DE ACADEMIA + MATRÍCULA WEB (`web/academia.py`, pedido del
  director, sep-2026: "si hago clic en la academia debería ir a la academia,
  ver los planes y poder matricularme"):** `GET /academia/{id}` = ficha
  tipo anuncio (galería logo+fotos, deporte, sede · zona, descripción,
  `ul.datos` con Cómo llegar → mapa Leaflet inline y WhatsApp, botones de
  redes con logo, enlace a `/l/{id}` si la landing existe), "Programas y
  tarifario" (`_tarifario`: tarjeta `.prog` por programa con etapa ·
  duración · horario, filas `.tarifa-fila` por frecuencia/modalidad con
  precio socio e invitado si hay `recargoInvitado`, "Otros planes" para los
  sin programa, descuentos hermanos/prepago) y el panel de matrícula = el
  MISMO flujo que `academia_detalle_screen._matricular` del app: sesión
  Google obligatoria (login-box como la reserva), Para mí / Para mi hijo(a)
  (+ edad 2-17; el titular queda como `apoderadoNombre`), nombre + celular,
  Mes a mes (solo mensuales) o Adelantado con cantidad 1/2/3/6/12 y
  descuento prepago si `cantidad ≥ mesesMinPrepago`, Culqi Checkout v4 en
  PEN; en $/Bs la pasarela hospedada del país (ver "COBRO WEB EN USD/BOB ·
  PARTE 2"; sin pasarela en PRD, "Matricúlate desde la app"). `POST
  /web/matricular` recalcula el total en el servidor (`_total` =
  `_HojaDatosAlumno._total`), cobra (`culqi.crear_cargo`) y escribe en
  `pichangol_matriculas` (`datos.insertar_matricula`) EXACTAMENTE la fila de
  `AppState.matricular`: `Alumno.toJson` (`al_<µs>`, `email` = cuenta
  Google, `esSocioSede` true, `sedeId` '') + `cuotas` (`cu_<µs>_i`,
  concepto "Plan · Mes", `vencimiento` = mismo día i meses después, mes a
  mes = 1 pagada + resto pendientes con `autoDebito`, `operacionId` =
  charge) + extras que el app ignora (`canal: web`, `pagoWeb {monto,
  ahorro, operacion, medio}` = lo cobrado con descuento, que el comprobante
  muestra). Luego: `pagos.router.post_matricula` (comisión del país, neto
  "por recibir"), `stores.registrar_pago(cobro_web, concepto
  matricula:<id>)`, mes a mes → `post_suscripcion_alumno` best-effort
  (débito automático de los meses restantes) y push al dueño "Nuevo alumno
  🎓" (`_aviso_push_usuario`). `GET /academia/{id}/matricula/{alumno_id}` =
  comprobante solo para el titular (cuotas ✅/⏳, N.º de operación, WhatsApp
  a la academia). `datos.academia(id)`, `insertar_matricula`, `matricula`.
  Test `test_ficha_de_academia_y_matricula_web_como_el_app`.
- **PORTADA TIPO AIRBNB (`GET /`, hecho sep-2026, pedido del director):** la
  raíz del dominio YA NO es la home de marketing sino el EXPLORADOR
  (`web/router.py::_explorar`; `/canchas` es alias): cabecera con buscador en
  pastilla (Dónde · Deporte · Cuándo · lupa), "Pon tu cancha" + "Descarga la
  app", barra de categorías con ícono y subrayado (`CATEGORIAS`), grilla de
  tarjetas Airbnb (`_tarjeta`: foto cuadrada con carrusel scroll-snap y
  puntos, corazón = favorito en `localStorage`, badge Verificada / Aún sin
  verificar, ★ promedio real de `pichangol_resenas` vía `datos.ratings()` o
  "Nuevo", zona, deportes + turnos + distancia, precio por hora), botón
  flotante "Mostrar mapa" (split view lista+mapa sticky en escritorio, mapa a
  pantalla completa en móvil; Leaflet se dibuja al abrirlo; preferencia en
  `localStorage`), "Filtros" (solo verificadas, precio máx.). El DEPORTE lo
  filtra el servidor (`?deporte=`, categorías = enlaces, SEO); zona/texto,
  verificadas y precio se filtran en el navegador; la FECHA del buscador
  viaja a la ficha (`/reservar/{id}?fecha=` preselecciona el día de la tira).
  Debajo de las canchas van las secciones de comercio que revisan Culqi e
  INDECOPI (`web/marca.py` extrae de `legal/home.html` las secciones desde
  "Qué ofrecemos" hasta el Libro de Reclamaciones y re-escribe su CSS bajo el
  prefijo `.marca` para no pisar `ui.py`); el pie (`ui.footer()`, columnas
  estilo Airbnb) lleva razón social, RUC, contacto y enlaces legales en TODAS
  las páginas. `home.html` sigue siendo el texto legal/comercial editable, ya
  no se sirve entero. Test `test_raiz_es_el_explorador_tipo_airbnb`.
  **PRIMERA FOTO SIEMPRE (regla del director, sep-2026):** la web muestra la
  primera foto como el app. Las canchas SEMBRADAS desde el app no guardan las
  fotos de Google en la base; `GET /web/foto?id|nombre&club&lat&lng`
  (`descubrir.fotos_de_lugar` → misma Edge Function `places-cerca` con radio
  250 m y `fotos=true`; `_elegir_lugar` = mejor coincidencia de palabras con
  nombre/club sin el sufijo de sede, a igual puntaje el más cercano; caché
  12 h por lugar, 10 min si vino vacío) las resuelve en vivo. Las tarjetas y
  la galería de la ficha nacen con placeholder `data-buscar` y el JS las
  rellena (cola de 3 en paralelo); también las descubiertas más allá de las
  16 con foto que devuelve la Edge. **Respaldo directo:** si la Edge no trae
  fotos (en QAS pasó: las descubiertas salían sin foto aun con `fotos=1`) y
  hay `PLACES_API_KEY` en Railway (llave SIN restricción Android, la misma
  del secret de Supabase), el backend habla con Google Places (New)
  (`_fotos_directo`: Place Details por `place_id` o Text Search por
  nombre/club a 300 m; URLs públicas vía `skipHttpRedirect`). Cada
  resolución imprime una línea `[foto] …` en los logs de Railway (lugares
  que devolvió la Edge, cuántos con foto, `diag` de Google, origen) para
  diagnosticar sin adivinar. Dedup de descubiertas también por CLUB
  (`registradas` lleva `club`; "Fútbol 1" del club "Sabor Golazo" = el
  lugar de Google). **CUOTA (trampa real, sep-2026):** la 1.ª versión pedía
  la foto de cada tarjeta vía la Edge (12 Text Search por tarjeta) →
  Google 429 "SearchTextRequest per minute" y NADA tenía foto. Regla:
  con `PLACES_API_KEY` es UNA llamada a Google por lugar (Place Details por
  id / un Text Search por club) y la Edge solo sin llave; semáforo de 3 en
  el servidor; un 429 pausa 60 s sin cachear vacíos; el navegador pide
  fotos solo de las tarjetas visibles (IntersectionObserver, 2 a la vez).
  **COSECHA de fotos** (`pichangol_lugares_fotos`, SQL
  `docs/piloto/supabase_lugares_fotos.sql`; `datos.leer/guardar_fotos_lugar`):
  la primera foto resuelta se guarda por `place_id` (o `cancha:<id>`) y se
  paga UNA vez; se refresca sola a los 30 días (tope de caché de los
  términos de Google; nunca se descarga el archivo) y, si Google falla, vale
  la guardada. Lugares que Google confirma SIN foto se reintentan cada 6 h.
  Test `test_primera_foto_siempre_como_el_app`.
- **LOGIN CON GOOGLE EN LA WEB (decisión del director, sep-2026: mismo
  flujo que el app):** `web/sesion.py`. Botón oficial de Google Identity
  Services (`GOOGLE_WEB_CLIENT_ID` = client id OAuth de tipo "Aplicación
  web" del proyecto de Google de Pichangol, con orígenes autorizados
  `https://pg.ebim.pe` y `https://www.pichangol.app`); `POST /web/sesion`
  verifica el ID token contra Google (tokeninfo, audiencia = ese client id
  o `GOOGLE_OAUTH_CLIENT_IDS`) y deja la cookie httpOnly FIRMADA
  `pcg_sesion` (HMAC con el secreto del backend, 30 días); `POST /web/salir`,
  `GET /web/sesion`, página `GET /entrar?volver=`. Con el client id
  configurado, la ficha muestra en "Tus datos" la caja "Inicia sesión con
  Google para reservar" (sin recargar: `alIniciarSesion`), luego "Reservando
  como" + Cambiar cuenta; `/web/asegurar` y `/web/pagar` responden
  `sesion_requerida` sin cookie y la reserva queda a nombre del CORREO de
  Google (`usuario`), así aparece en "Mis reservas" del app con la misma
  cuenta. La barra muestra avatar/nombre o "Iniciar sesión"
  (`ui.chip_sesion`). **Sin `GOOGLE_WEB_CLIENT_ID` la web sigue en modo
  invitado** (nombre + correo) para no romper antes de crear el client id.
  Test `test_reservar_exige_login_con_google_como_el_app`. **ACCESO DE
  REVISIÓN con usuario y contraseña (Culqi, 24-sep-2026: "no se logró
  validar el proceso de compra debido a que se requiere iniciar sesión…
  proporcionar un usuario y contraseña de prueba"):** env
  `WEB_USUARIOS_PRUEBA` = "correo:clave,…" (por ambiente). Con ella,
  `sesion.boton_google(volver=)` añade bajo el botón de Google el enlace
  "Acceso de revisión con usuario y contraseña" → `/entrar?volver=…#revision`
  (ficha de reserva y de academia) y `/entrar` muestra el formulario;
  `POST /web/sesion/prueba {usuario, clave}` (`sesion.credenciales_prueba_
  validas`, bloqueo 5 fallos → 5 min por IP real) deja la MISMA cookie
  firmada que Google (`nombre` "Cuenta de revisión"), así el revisor
  reserva/paga/ve el comprobante como un cliente. Vacía → la opción no
  existe. Test `test_acceso_de_revision_con_usuario_y_clave_para_culqi`.
  **RETIRADO el 27-sep-2026 (director: "ya no necesito acceso revisor,
  Culqi ya me dio las llaves live"):** `WEB_USUARIOS_PRUEBA` quedó VACÍA en
  Railway QAS y PRD (la de PRD era referencia a QAS); el código sigue por si
  Culqi/INDECOPI vuelven a pedir un usuario de prueba: basta volver a poner
  la variable, sin publicar código. OJO: `yoshi28012007@gmail.com` es la
  cuenta PERSONAL del director para OPERAR la torre (`ADMIN_PANEL_USUARIOS`,
  con 2 pasos enrolados en PRD): NO es la cuenta de revisión, no quitarla.
- **Paleta = la del LOGO oficial (sep-2026):** `ui.py` TOKENS: verde
  `#0B8A3E` (CTA), verde oscuro `#067A38`, lima `#7CB518`, naranja `#F28C28`
  (corazón de favorito), azul noche `#0A1B3D` (texto), fondo blanco `#FFFFFF`. El
  wordmark web es el logo real: `/static/brand/logo_pin.png` + "Pichangol"
  peso 800 SIN cursiva (`ui.wordmark`, pedido del director). Buscador con foco tipo Airbnb (pastilla gris,
  segmento activo blanco con sombra, cursor visible, chevron en el select);
  categorías centradas en escritorio.
- **CABECERA TAL CUAL AIRBNB.COM (pedido del director, sep-2026):**
  `ui.cabecera()` es la cabecera de TODAS las páginas web: fila 1 = logo a
  la izquierda · pestañas por deporte con ícono al centro (`CATEGORIAS`,
  subrayado negro en la activa) · a la derecha "Modo anfitrión" (→ Play), el
  avatar (foto de Google si hay sesión, silueta si no) y el botón ☰ con menú
  desplegable (`ui.menu_cuenta`: Iniciar sesión o registrarse / nombre +
  correo + Mis reservas + Cerrar sesión, Cómo funciona, Centro de ayuda, Pon
  tu cancha, Descarga la app, Libro de Reclamaciones; se cierra al hacer
  clic fuera o con Esc, `ui.JS_NAV`); fila 2 = buscador GRANDE centrado en
  pastilla (Dónde · Cuándo · Hora · botón verde "Buscar"; el deporte va en
  las pestañas). Bajo "Dónde" se desglosa un panel (`#sugDonde`) con
  **Búsquedas recientes** (`localStorage` `pcg_busq`, se guardan al
  Buscar/Enter/elegir) y **Zonas sugeridas** ("Cerca de ti" →
  `ubicar(true)` + las zonas con más canchas, `router._zonas_sugeridas`).
  **"Cuándo" abre un CALENDARIO tipo Airbnb** (`#panCuando`, dos meses en
  escritorio / uno en móvil, flechas, días pasados y más allá de
  `DIAS_ADELANTE` tachados, toggle "Fecha | Cualquier día", atajos Hoy /
  Mañana / Sábado / Domingo; al elegir un día se abre solo el panel de
  hora). **"Hora" abre un panel de chips** (`#panHora`: Cualquier hora +
  Mañana/Tarde/Noche, 06:00-23:00). **Con "Hoy", las horas que ya pasaron
  quedan DESHABILITADAS** (`horaPasada`: solo turnos que empiezan después
  de este momento, reloj del navegador; grupos enteros en gris y aviso si
  ya no queda ninguna); una hora elegida que pasa a ser inválida se
  descarta. **También se deshabilitan las horas en las que NINGUNA cancha
  de la lista tiene turno** (tooltip "Ninguna cancha tiene turno a esta
  hora"; con la regla "el último turno EMPIEZA a la hora de cierre", una
  que cierra 23:00 sí ofrece las 23:00) y el vacío explica el motivo ("Ninguna cancha tiene
  turno libre hoy a las 23:00…"). La tarjeta muestra el horario
  (`07:00–23:00 · 60 min`) para que se entienda por qué sale o no. **NADA se filtra hasta pulsar "Buscar"** (regla del director,
  sep-2026, como Airbnb): lo elegido vive en `pend` (zona, fecha, hora) y
  `buscar()` lo copia a `filtro`, aplica, guarda la búsqueda reciente y
  pinta el resumen "Buscando: … · Limpiar" (`#resBusq`) en la línea de
  ubicación. Elegir una zona sugerida solo rellena "Dónde" y pasa a
  "Cuándo"; **"Cerca de ti"** pone ese texto en "Dónde" y, al Buscar, pide
  la ubicación, ordena por cercanía y deja solo las canchas a ≤30 km
  (`filtro.cerca`). **FILTROS TAL CUAL AIRBNB (sep-2026):** bajo la línea
  de ubicación va la barra `_barra_filtros` (botón "⚙️ Filtros" con badge
  de filtros activos + chips rápidos con las amenidades más comunes, que
  aplican al instante) y el MODAL `_modal_filtros` (`#modalFiltros`, 568
  px, cuerpo con scroll, pie fijo): "Recomendado para ti" (tarjetas con
  ícono: estacionamiento, iluminación, vestuarios, techada — las que
  existan en los datos), "Tipo de local" (segmentado Cualquier tipo /
  Verificadas / Aún sin verificar), "Rango de precios" (histograma de los
  precios reales + doble slider + cajas Mínimo/Máximo; SOLO en la moneda
  del país del usuario o del primer grupo, `data-mon`; las canchas en
  otra moneda no se filtran por precio), "Servicios del local" (todas las
  amenidades con conteo), "Superficie" y "Duración del turno" (si hay más
  de una). Todo se cuenta en vivo ("Mostrar N canchas"), "Limpiar
  filtros" y se aplica al pulsar Mostrar (`fil` vs `filTmp`; `pasaBase` =
  buscador, `pasaFil` = modal). Datos por tarjeta: `data-am`, `data-sup`,
  `data-paso`, `data-mon`, `data-pnum`. Los viejos chips "Solo verificadas
  / precio máx." desaparecieron. **PANTALLA COMPLETA como Airbnb:**
  `.wrap-xl` ya no tiene tope de 1440 px: márgenes 80 px (≥1128), 40 px,
  24 px, 16 px; la grilla es `auto-fill minmax(250px)` (5-6 columnas en
  1900 px). El filtro de hora es REAL, no cosmético: en el navegador se ocultan las canchas cerradas a esa hora
  (`data-ap`/`data-ci`/`data-paso` de cada tarjeta, `abiertaA`) y, con
  fecha + hora, `GET /web/libres?fecha&hora` responde qué canchas
  reservables tienen un turno LIBRE que cubra esa hora (`_hora_libre`:
  inicio ≤ hora < fin, misma lógica de slots/madrugada/turnos pasados que
  la ficha; `datos.ocupados_varias` = UNA consulta para todas). La fecha y
  la hora viajan a la ficha (`/reservar/{id}?fecha=&hora=` → `cfg.hora`
  preselecciona el turno libre que la cubre) y también se aceptan en la
  URL de la portada (`/?fecha=&hora=`). Un solo desplegable abierto a la
  vez (`abrirPanel`); OJO: al repintar el calendario el día clicado sale
  del DOM, por eso el "clic fuera" ignora nodos `!isConnected`. Test
  `test_buscador_por_fecha_y_hora_como_airbnb`. Al hacer scroll la cabecera se COMPACTA
  (`.cab.chica`): pestañas y buscador se esconden y al centro queda la
  pastilla chica "Cualquier zona · Cualquier deporte · Cuándo quieras"
  (`ui.busq_mini`); tocarla vuelve arriba y enfoca "Dónde". Las páginas
  interiores (`nav_simple`) llevan la misma cabecera en modo `simple` con la
  pastilla chica enlazando a `/canchas`. Responsive: <1400 px las 8
  pestañas pasan a su propia fila centrada bajo el buscador (no caben junto
  al logo); <1060 px sin compactar, tira desplazable; <900 px se esconden
  "Modo anfitrión", "Cuándo" y el texto de Buscar. Los filtros (Solo
  verificadas, precio máx.) viven en el cuerpo, botón "⚙️ Filtros" a la
  derecha de la línea de ubicación. **Fuente = DM Sans** (Airbnb Cereal es
  propietaria y no se puede descargar; DM Sans es su equivalente libre) y
  fondo BLANCO (`--papel:#FFFFFF`) como airbnb.com. **Trampa CSS:**
  `overflow-x:hidden` en `body` convierte al body en scroll container y
  mata el `position:sticky` de la cabecera → `html{overflow-x:hidden}` +
  `body{overflow-x:clip}`.
  **MÓVIL (≤900 px, arreglado sep-2026 tras captura del director):** la
  cabecera `simple` de las páginas interiores ponía logo · pastilla · avatar
  en UNA fila y "Pichangol" se montaba sobre la pastilla. Ahora en móvil
  va en dos filas como airbnb.com en el celular: logo + avatar + ☰ arriba y
  la pastilla a TODO el ancho debajo, con lupa a la izquierda y dos líneas
  ("¿Dónde juegas?" / "Cualquier zona · Cualquier deporte · Cuándo quieras",
  `busq_mini` lleva el bloque `.mov` solo visible en móvil); la compacta
  `.chica` en móvil deja solo la pastilla. Toda pantalla web nueva se prueba
  también a 390 px (Playwright `isMobile`).
  **RESPONSIVO EN TODA LA WEB (queja del director, 29-sep-2026, captura de
  Mis canchas: "el botón Editar se sale"):** la grilla usaba
  `minmax(420px,1fr)` y a 390 px la tarjeta entera desbordaba. Regla: todo
  mínimo de grilla ≥180 px va como `minmax(min(Npx,100%),1fr)` (14 grillas
  corregidas en web, legal y torre; test `test_web_responsivo.py`). Además:
  pestañas del modo anfitrión con márgenes iguales al gutter por ancho
  (≤744: 24 px, ≤560: 16 px), `.chips .chip` parte el texto largo en vez de
  empujar la página, y el `.radio-row` del Libro de la portada envuelve.
  Barrido Playwright `$SP/pw_resp.js` (≈30 páginas a 360/390/768/1024 px;
  marca todo elemento cuyo borde derecho pase el ancho de la pantalla fuera
  de un contenedor con scroll): hoy todo en verde. Repetirlo al tocar CSS.
- **MIS RESERVAS EN LA WEB (sep-2026, pedido del director):** `GET
  /mis-reservas` (router `pagina_mis_reservas`) lista las reservas del CORREO
  de Google con sesión — las mismas que "Mis reservas" del app —
  (`datos.reservas_de_usuario`: `lower(usuario)=email`, sin retenciones
  web sin pagar), separadas en Próximas y Pasadas, con estado (Pagada /
  Pagas en la cancha / Cancelada / No asististe), precio, Comprobante
  (`/reserva/{grupo|id}`), Ver cancha / Reservar de nuevo y Cómo llegar; los
  turnos de una misma reserva se agrupan en UNA tarjeta
  (`_agrupar_reservas`: 19:00–21:00 · 2 turnos, precio sumado). Sin cookie →
  302 a `/entrar?volver=/mis-reservas`; sin `GOOGLE_WEB_CLIENT_ID` explica
  que están en la app. Enlace "📅 Mis reservas" en el menú ☰ (solo con
  sesión). **Layout = "Viajes" de Airbnb (sep-2026):** columna izquierda
  (≤520 px) con tarjetas `.viaje` (foto cuadrada — propia o resuelta con
  `/web/foto` —, cancha, club, fecha · hora · turnos, avatar del jugador,
  pill de estado, precio y "Cancelar reserva"); clic = comprobante. Derecha:
  mapa Leaflet sticky con un pin por reserva próxima (popup "Ver reserva").
  Debajo: `<details>` "Dónde has jugado" (pasadas) y "🗓️ Reservaciones
  canceladas" (historial de `stores.cancelaciones_web` con el estado de la
  devolución). Aviso verde tras cancelar (`sessionStorage` `pcg_aviso`).
  **CANCELACIÓN CON REEMBOLSO DESDE LA WEB (hecho sep-2026, autorizado por
  el director):** `POST /web/cancelar {ref}` (grupo o turno; solo con sesión
  y solo reservas del propio correo; `estado_cancelacion()` decide: no se
  cancela lo que ya empezó; con ≥ `WEB_CANCELACION_HORAS` (6, env) y pagada
  → devolución del 100 %). Flujo: (1) si el cargo fue WEB (`stores` tipo
  `cobro_web`, registrado en `/web/pagar` con el `charge_id` de Culqi y
  `concepto=web:<ref>`) → `culqi.reembolsar` (`POST /v2/refunds`, funciona
  en test y live) → `reembolsado` (o `fallo` si Culqi rechazó); si pagó en el
  APP no tenemos su cargo → `manual` (el operador devuelve); < 6 h →
  `sin_reembolso`; pago en la cancha → `no_aplica`. (2) Reversa contable del
  dueño SOLO si el cliente recupera su plata: liquidación
  (`liquidacion_full|online` por `reserva_id`) → `anulado` si aún no se le
  pagó, y la comisión `<id>_com` → `anulado` devolviendo al dueño la parte
  real a su saldo y la parte regalo (`PagoRegistro.promo_centimos`, nuevo
  campo que guarda `post_liquidacion_online`) a su bolsillo promo; si YA se
  le liquidó → pago `ajuste_cancelacion` (estado `pendiente`) +
  `deuda_dueno_centimos` en el registro para descontar en la siguiente
  liquidación. (3) Se BORRAN las filas de `pichangol_reservas` (igual que el
  app al cancelar: libera el horario y el app deja de mostrarla; los puntos
  derivados desaparecen solos). (4) Registro en `stores.cancelaciones_web`
  (snapshot) + push al dueño ("Reserva cancelada 📅 … quedó libre") y al
  jugador (qué pasa con su plata) + línea `[cancelar]` en logs. Torre: `GET
  /pagos/cancelaciones-web[?pendientes=1]` (X-Admin-Token) lista todo; las
  `fallo`/`manual`/con deuda las atiende el operador en la torre `/admin` →
  Cobros → **"↩️ Cancelaciones web"** (`cargarCancelacionesWeb` en
  `propiedad/panel.py`; pendientes primero con borde ámbar): "✅ Marcar
  devuelto" (`POST /pagos/cancelaciones-web/{id}/resolver {accion:
  devuelto, referencia}` → `reembolsado_manual`) y "➖ Marcar deuda
  descontada" (`accion: descontado` → `deuda_resuelta` y el pago
  `ajuste_cancelacion` pasa a `aplicado`). El comprobante `/reserva/{ref}` muestra "Cancelar reserva" al
  dueño de la reserva (modal `_MODAL_CANCELAR` + `JS_CANCELAR`, compartidos
  con Mis reservas) y la política con las horas configuradas.
- **PERFIL EN LA WEB (29-sep-2026, pedido del director con captura del
  Perfil del app: "esto no lo veo en la web"):** `GET /perfil`
  (`web/router.py::pagina_perfil`, sin sesión → `/entrar?volver=/perfil`) =
  pantalla Perfil del app: tarjeta de identidad (foto de Google, 👑 PRO =
  `stores.pro_activo`, ✓ = `datos.esta_verificado`) con Reservas
  (`reservas_de_usuario`), Deportes con nivel (`datos.niveles_de`,
  `pichangol_niveles`) y Retos pendientes (misma cuenta que
  `cargarRetosPendientes`: recibidos pendiente/aceptado + enviados
  aceptados, `stores.retos`); atajos Mis reservas / Marketplace (NOVEDAD),
  banner "¿Tienes una cancha o academia?" → `/anfitrion`, tarjeta de nivel y
  el MISMO menú (desde la fase 1 del lado jugador cada ítem enlaza a su
  página web; ver "LADO JUGADOR DEL APP EN LA WEB"): Mis clases y pagos (solo con matrículas,
  `datos.tiene_matriculas`), Mis bonos, Mis pagos, Mis puntos · N ⭐
  (`datos.puntos_de` = `misPuntosDisponibles`: reservas traídas por la app y
  pagadas 12 meses + bodega con saldo − canjes), Campeonatos →
  `/anfitrion/campeonatos`, 🎾 Mundo tenis (`<details>` con Liga y Ser/Soy
  boleador → `/anfitrion/boleador`), Mi billetera, Mi país, Configuración,
  Cierra la sesión (`pcgSalir`), Eliminar mi cuenta →
  `/legal/eliminar-cuenta` + botón flotante "Cambiar a modo anfitrión". Lo
  que la web aún no tiene lleva pill "En la app" y abre `pcgConfirmar`
  ("Abrir la app" → Play), nunca un enlace roto. El avatar de la cabecera y
  "👤 Perfil" del menú ☰ llevan aquí. `/perfil` NO está en las rutas de
  "abrir en la app" (no hace falta APK). Test `tests/test_web_perfil.py`.
- **LADO JUGADOR DEL APP EN LA WEB · FASE 1 (29-sep-2026, pedido del
  director: "en la web implementa las mismas funcionalidades que existen en
  el app"):** cuatro módulos propios (`web/jugador_*.py`, registrados en
  `main.py`), cada uno espejo de su pantalla Dart, con las MISMAS tablas y
  las funciones de `pagos/router.py` para la plata (nada de contabilidad
  paralela); cobro web en PEN con Culqi v4 (selector Yape/Tarjeta +
  `pcgResumenPago`); la recarga de billetera en $/Bs ya va por la pasarela
  hospedada (ver "COBRO WEB EN USD/BOB") y, desde la parte 2 (oct-2026),
  también academia, cuotas, marketplace y bonos. El Perfil web ya enlaza
  todo; lo que sigue solo en el app se lista al final. Tests
  `tests/test_web_jugador_{billetera,market,clases,liga}.py`.
  (1) `web/jugador_billetera.py`: `/mi-billetera` (= `cuenta_screen`: saldo,
  regalo, por recibir por moneda, recarga Culqi vía `post_recarga` con bono
  —en $/Bs, `POST /web/billetera/recargar-pasarela` por PayPhone/Libélula—,
  cupón vía `pagos.router.canjear_cupon` —bloqueado si la billetera no es en
  soles—, movimientos vía `pagos.router.movimientos_de` que ahora trae
  `moneda` por fila), `/mi-billetera/estado-de-cuenta` (imprimible),
  `/mis-pagos`, `/mis-puntos` (usa `datos.puntos_de`), `/mi-pais` (solo con
  saldo y regalo en 0; se guarda en `stores.clientes_pago[correo].pais_casa`
  —el APK lo lee y escribe desde el 30-sep-2026 vía `GET/POST
  /pagos/pais-casa`, gana la elección más reciente; SharedPreferences es caché—).
  (2) `web/jugador_market.py`: `/marketplace`, `/marketplace/{id}` (compra:
  UPDATE atómico del stock → cargo → `post_venta` con `venta_id` = charge →
  push "¡Te compraron!"), `/mis-ordenes` (Recibido / Problema vía
  `ventas.router.marcar_recibido|abrir_disputa`; WhatsApp del vendedor solo
  tras pagar), `/mis-bonos`, `/bonos/{cancha_id}` + `POST /web/bonos/comprar`
  (crédito `bono_<operación>` idempotente). **Stock:** web y APK apartan la
  unidad con el MISMO UPDATE atómico (`pagos/stock_productos.py`; APK vía
  `POST /pagos/venta/apartar|devolver`, idempotente por `apartado_id`,
  `stores.apartados_stock`; cron 5 min devuelve apartados >30 min sin venta).
  El canje del bono al reservar ya está también en la web (ver "BONO Y
  PUNTOS EN LA RESERVA WEB").
  (3) `web/jugador_clases.py`: `/mis-clases` (= `mis_clases_screen`:
  matrículas que pago o donde soy alumno, cuotas, débito automático con
  cancelar, "Mi familia · un solo pago"), `POST /web/mis-clases/pagar`
  (revalida y recalcula en el servidor con `FOR UPDATE`, un cargo, cargo por
  servicio con partes, `post_matricula` por academia, cuotas con el formato de
  `marcarCuotaPagada`; NO deja pagar a mano cuotas con débito automático
  activo, para evitar doble cobro), comprobante imprimible.
  (4) `web/jugador_liga.py` + `web/jugador_cuenta.py`: `/mi-nivel`
  (= `nivel_onboarding_screen`, misma fórmula `Nivel.seedDesde`; al
  reevaluar NO borra partidos/victorias, igual que el APK desde el
  30-sep-2026 con `NivelesRepo.reevaluar`),
  `/liga?tab=ranking|retos|retar|dobles` (port de `rankingGlobal`/dobles/
  temporadas/campeón, retos con `retos/router.py`, correos de otros jugadores
  viajan CIFRADOS), `/cuenta/configuracion` (foto al bucket `chat/perfiles/`,
  nombre, celular por país, bio por selección; re-emite la cookie) y
  `/cuenta/identidad` (PE/EC con `post_verificar_dni`; BO solo en el app por
  la lectura del documento + selfie). Quedan en el app: Pro, tarjetas
  guardadas, recarga por QR, chat. **ELO de retos EN EL SERVIDOR
  (1-oct-2026):** `retos/elo.py` lo aplica UNA vez por reto al pasar a
  jugado (confirmar, sin doble confirmación o auto-confirmado), con la fórmula
  de `Nivel.calcularElo` (K 0.15, divisor 2, 1.0–7.0, sin fila = 3.0; ambos
  niveles con los de ANTES del partido), +1 partido/+1 victoria, escribe
  `pichangol_niveles` en una transacción con `FOR UPDATE` (conserva
  confiabilidad); dobles se omite (como el APK). Idempotencia
  `stores.retos_elo` (snapshot: pendiente/aplicado/omitido; base caída →
  pendiente y se reintenta al listar). **Migración:** solo entran los retos
  que pasan a jugado DESDE este cambio; los ya jugados no se aplican (el APK
  ya los aplicó en cada teléfono). El APK ya no calcula ELO
  (`aplicarEloDeRetos` → `refrescarNivelesTrasRetos`, solo baja niveles). OJO:
  un APK anterior sigue aplicándolo en el teléfono → doble ajuste en retos
  nuevos hasta actualizar. **APK alineado
  (30-sep-2026):** cupón solo si la billetera es en soles (backend
  `canjear_cupon(…, moneda)` → `cupon_solo_soles`, también para APKs viejos
  por `moneda_billetera`) y cuotas con débito automático activo no se pagan a
  mano en el app (`AppState.cuotaSeCobraAutomatico`). Test
  `tests/test_apk_alineado_web.py`.
- **FASE 2-3 DEL APP EN LA WEB (30-sep-2026, pedido del director: "dale
  todas las fases de manera continua"):** (1) **Mensajería**
  (`web/jugador_mensajes.py`): `/mensajes` (bandeja con "una persona = un
  chat", no leídos por `pichangol_lecturas`, fijar/archivar/silenciar/
  eliminar en `pichangol_chat_prefs` con la misma semántica del app),
  `/mensajes/{clave}` (chat con todos los hilos de la fila, texto y foto al
  bucket `chat`, ✓✓, sondeo 4,5 s solo con la pestaña visible, bandeja en
  `localStorage` para pintar al instante), `/mensajes/nuevo?cancha=|
  academia=|persona=`, grupos (`/mensajes/grupo/nuevo`, `/mensajes/grupo/
  {id}`). El navegador NUNCA ve correos ajenos: la clave del hilo va cifrada
  (AES-GCM determinista) y las personas como `ref` opaco. El push lo dispara
  el trigger de `pichangol_mensajes` (no se duplica). Solo en el app:
  llamadas, notas de voz, documentos, GIF, ubicación, reenviar, bloquear.
  Badge de no leídos `data-badge-mensajes` (ui.shell inyecta
  `JS_BADGE_MENSAJES` cuando la página lo trae) en el menú ☰ y el Perfil;
  "💬 Escribir al local" en la ficha `/reservar/{id}` (`router._acciones_
  local`, solo local verificado con dueño y nunca al dueño) y "✉️ Escribir
  al profe" en `/academia/{id}`. Test `tests/test_web_mensajes.py`.
  **Layout tipo WhatsApp (queja del director, 1-oct-2026, captura del
  celular: la cabecera pegajosa del sitio tapaba el chat y el pie salía bajo
  el compositor):** `ui.shell(pantalla="chat")` (chat y chat de grupo) = sin
  pie y, en ≤899 px, sin cabecera del sitio: `.mj-chat` es `position:fixed`
  a toda la pantalla (cabecera ‹ + contacto arriba, mensajes con scroll
  propio que arrancan abajo, compositor abajo con safe-area); el alto sigue
  al `visualViewport` (`--mj-vh/--mj-top`) + `interactive-widget=
  resizes-content` para que el teclado no tape el compositor. En escritorio
  la caja mide `100dvh − --cab-h` (alto real de la cabecera medido por JS).
  `pantalla="mensajes"` (bandeja, nuevo, grupos) quita la pastilla de
  búsqueda en móvil (cabecera de una fila). Test
  `test_chat_web_pantalla_completa_en_movil_como_whatsapp`.
  (2) **Mi bodega** (`web/anfitrion_bodega.py` dueño, `web/jugador_bodega.py`
  jugador, `web/bodega_datos.py` = mismas 5 tablas y candados `UPDATE …
  WHERE estado = esperado` que `BodegaRepo`): `/anfitrion/bodega?tab=caja|
  productos|reporte|pedidos|cuentas` (candado Pro, carta `/b/{id}` + QR,
  stock descontado EN EL SERVIDOR dentro de la transacción de la venta),
  `/bodega/{cancha_id}/pedir` (GPS ≤250 m obligatorio, zona, prepago con
  saldo vía `pagos.router.cobrar_bodega_con_saldo` —extraído de `POST
  /pagos/bodega-pago`, que ahora guarda `moneda`; vacío = PEN para APKs
  viejos—, reembolso al rechazar/cancelar) y `/mis-pedidos-bodega`. MENU
  anfitrión "🧃 Mi bodega"; "🧃 Bodega del local" en la ficha. Test
  `tests/test_web_bodega.py`. OJO: el SQL de bodega y mensajería no se pudo
  probar contra Postgres real en el entorno de desarrollo (tests con doble
  en memoria): probar en QAS antes de PRD.
- **NEGOCIO DEL DUEÑO EN LA WEB (30-sep-2026, fase 3):**
  `web/anfitrion_negocio.py` = `reportes_hub/reportes/reporte_canchas`
  (`/anfitrion/reportes[/cobros(.csv)]`, "Cuánto vas a recibir"),
  `analitica_ocupacion` (`/anfitrion/ocupacion`, calor hora×día),
  `cancelaciones` (`/anfitrion/cancelaciones`), `caja_dia` (`/anfitrion/caja`,
  misma lógica que `cajaDia`: bono no suma, seña cuenta como cobrada; cierre y
  reapertura), `clientes` (`/anfitrion/clientes`, segmentos VIP/recurrentes/
  nuevos/en riesgo/deudores, notas privadas), `bonos_dueno`
  (`/anfitrion/bonos`, `pichangol_bonos`), `reservas_fijas`
  (`/anfitrion/fijas`, serie de 4 semanas = filas manuales `man_…`, respeta
  bloqueos y turnos pasados, recuerda lo generado), `disponibilidad` (real
  sobre `pichangol_bloqueos`) y `cobros` de academia (`/anfitrion/cobros`,
  recordar por mensaje en `<academia>|<correo>` o WhatsApp, marcar cuota
  cobrada con `FOR UPDATE`). Reservas del dueño web: chip de medio de pago,
  filtro Online/Efectivo/Manual y "No-show" (no en pagadas en línea).
  Multi-moneda con selector `?m=PEN|USD|BOB`. Cierres de caja, fijas, notas
  y "ya recordado" (cobro de academia por id de matrícula y reservas como
  `res:<id>`) viven en `stores.negocio_web[correo]` (snapshot) = **FUENTE
  ÚNICA web + APK (1-oct-2026)**: el APK usa `/negocio/*` (`negocio_app.py`,
  X-App-Key + `_require_usuario`): `GET /negocio/estado?email[&autocerrar=1]`,
  `POST /negocio/caja/cerrar|reabrir {fecha, moneda}` (cierre POR MONEDA,
  calculado en el servidor; el APK tiene chips de moneda en Caja del día),
  `POST /negocio/fijas` (id del APK, idempotente) + `/fijas/{id}/activo|
  quitar` + `/fijas/generar` (la SERIE la genera SOLO el servidor con
  `generar_fijas`: bloqueos, turnos pasados, `hechas`; una sola serie),
  `/notas`, `/recordados`, `/borrar` (Dejar en virgen) y `/migrar` (UNA vez
  por equipo sube lo que el teléfono tenía en las claves viejas; el servidor
  gana y no resucita fijas quitadas, `fijas_quitadas`). Web y APK llaman a
  las MISMAS funciones de `anfitrion_negocio.py` (`cerrar_caja_de`,
  `autocerrar_de`, `crear_fija`, `activar_fija_de`, `quitar_fija_de`,
  `guardar_nota_de`, `marcar_recordado_de`). APK: `services/
  negocio_service.dart` + `AppState.sincronizarNegocio` (caché
  `negocio_cache_json` por cuenta, cola `negocio_pend_json` para lo hecho
  sin red, en orden, 4xx se descarta). Test `tests/test_negocio_app.py`. MENU anfitrión con
  Reportes, Caja del día, Clientes, Bonos, Reservas fijas, Disponibilidad y
  Cobros de academia. Test `tests/test_web_anfitrion_negocio.py`.
- **VERIFICADOR Y ESTADO DE VERIFICACIÓN EN LA WEB (30-sep-2026):**
  `web/anfitrion_verificador.py`. `/anfitrion/verificador` (antes "está en la
  app") = `verificador_screen` + `validar_reclamo_screen`: cola de visitas de
  `verificacion_fisica.service.visitas` ordenada por cercanía al GPS (chips
  25/50/100 km), captura con fotos (`canchas/verif/…`), firma y GPS →
  `service.captura`; y validar por código + GPS → `reclamos.validar_en_sitio`
  (fotos opcionales en `canchas/validacion/…`). Cualquier cuenta con sesión
  puede ser verificador (como el app; la seguridad es código + GPS), pero
  NADIE valida su propio reclamo y hay topes de intentos en memoria (8
  códigos malos / 30 min, 12 capturas fallidas / 30 min, 5 OTP / hora).
  `/anfitrion/verificacion/{cancha_id}` (solo canchas propias) = panel
  "pendiente" del app: línea de tiempo del reclamo, "Verificar estado ahora"
  (repara la nube con `datos.marcar_verificada` si ya estaba aprobado),
  "Reenviar solicitud" (`reclamos.crear_reclamo` o recordatorio al admin) y
  OTP por WhatsApp (`propiedad.service.solicitar/confirmar`). **OTP =
  EVIDENCIA, NUNCA ACTIVA (decisión del director, 1-oct-2026: "ciérralo igual
  en el app"):** `service.confirmar` tiene `activar=False` POR DEFECTO; web y
  APK (`POST /propiedad/otp/confirmar`) llaman a
  `reclamos.registrar_evidencia_otp` (marca "✓ WhatsApp … confirmado por
  código (app|web)" en el reclamo abierto + aviso al admin con "APROBAR
  <código>"). El endpoint del app responde `estado: pendiente_revision`,
  `verificada: false` aunque el código sea correcto, así un APK viejo (que
  activaba en local con `confirmada`) tampoco se auto-verifica;
  `verificar_propiedad_screen` ya no llama a `confirmarPropiedad`. La
  propiedad la da SOLO el reclamo aprobado. Test
  `test_otp_del_app_no_activa_y_queda_como_evidencia_en_el_reclamo`. Los
  avisos de Mis canchas llevan "Ver estado y opciones ›". Test
  `tests/test_web_anfitrion_verificador.py`.
- **OPERACIÓN DE ACADEMIA EN LA WEB (30-sep-2026):**
  `web/anfitrion_academia_ops.py` (registrado antes de
  `anfitrion_academia_router`): `/anfitrion/academia/asistencia` (Vino/Faltó,
  "Avisar a los padres" por el chat `<aid>|<correo>` o WhatsApp),
  `/evaluaciones` (rúbrica Inicial/En proceso/Logrado sobre los PLANES DE
  TRABAJO propios de la academia —chips si hay varios, `?plan=`— o, sin
  ellos, la plantilla del deporte de `web/planes_semilla.json` + bitácora por
  chips),
  `/ranking` (3 pts victoria / 1 derrota, partidos con el formato
  `PartidoRanking.toJson` → el ranking global web los lee), `/reportes`
  (cobrado/por cobrar/vencido, morosidad, por programa y sede, comisión digital
  vía `get_matricula_resumen`, boletas B-000N), `/chats` (bandeja de la
  academia → `/mensajes/{clave}`), `/sedes` (sedes con mapa, horario por sede y
  programa, precio por sede y plan; merge sobre `data` con `FOR UPDATE`).
  Cobros → `/anfitrion/cobros?academia=` (no se duplicó). Accesos en la
  tarjeta de cada academia de Mi academia. **Asistencia, evaluaciones,
  bitácora y planes de trabajo = LAS MISMAS FILAS en app y web (1-oct-2026):**
  tablas `pichangol_academia_asistencias|evaluaciones|notas` (SQL
  `docs/piloto/supabase_academia_operacion.sql`) + `pichangol_academia_planes`
  (`data` = `PlanTrabajo.toJson`, borrado lógico `eliminado`) y las políticas
  para la llave del APK en `docs/piloto/supabase_academia_operacion_rls.sql`
  (**correr en QAS y, con autorización, PRD**; sin ese SQL el APK sigue solo
  con lo local y la web con lo suyo). APK: `lib/data/academia_ops_repo.dart`
  (mismas columnas y formatos que los helpers de `anfitrion_academia_ops.py`)
  + `AppState.sincronizarOperacionAcademia` (al final de
  `cargarMatriculasRemotas`: arranque, pull-to-refresh del profe): device-first
  (cada marca se guarda local y sube en segundo plano) y fusión — asistencia:
  manda la nube salvo lo pendiente de subir (`_opsPend`); "ya avisé":
  monótono; rúbrica: gana el `ts` más nuevo; bitácora: unión por id y una nota
  que estuvo en la nube y desapareció se borró allá; planes: borrado lógico,
  lo editado aquí sin subir gana. Lo que solo estaba en el teléfono se sube
  la primera vez (migración); estado en SharedPreferences
  `academia_ops_sync_json`. La web evalúa sobre el plan propio del APK con el
  MISMO `plan_id`; lo evaluado en la web sobre la plantilla
  (`plantilla_<deporte>`) sigue saliendo en la web (chip de la plantilla) pero
  el APK solo muestra planes guardados. Tests `tests/test_web_academia_ops.py`.
- **PARTIDOS, PICHANGAS, REFERIDOS Y CARNET EN LA WEB (30-sep-2026):**
  `web/jugador_partidos.py`. `/partidos` (= `partidos_screen`, pestaña
  "Match": `pichangol_partidos` + grupo de chat con el mismo id; cupo con
  bloqueo de fila; "Coordinar" → `/mensajes/{clave}`), `/pichangas[/nueva|
  /{id}|/ranking]` (= convocatorias; NO `/convocatorias`, que es la API JSON
  del APK; llama a `convocatorias/service.py`: orden de llegada / sorteo /
  equidad, lista de espera, asistencia por posición). Organiza solo el dueño
  de un local o quien creó la pichanga. **APK alineado (1-oct-2026):** ya no
  depende del login de club huérfano (`sesionIniciada`): "Pichangas de mi
  club" sale de `appState.misClubesPropios` (clubs de SUS canchas con
  `dueno == correo`; uno → directo, varios → chips, ninguno → todos los
  clubes para anotarse), crear/ranking = `esDuenoDeClub`, panel admin del
  detalle = `esAdminDePichanga` (creador o dueño del club, =
  `jugador_partidos.es_admin`; `Convocatoria.creadoPor`). `/referidos` (código `PCGxxxxxx` + CANJE del código de un amigo,
  `POST /web/referidos/canjear`). **BONO DE REFERIDOS EN EL BACKEND (1-oct-
  2026, pedido del director):** antes el bono de 10 vivía solo en el teléfono
  y `sincronizarSaldo` lo borraba. Ahora `backend/growth/referidos.py`
  (`GET /referidos/estado?email`, `POST /referidos/canjear`, X-App-Key +
  `_require_usuario`) acredita a AMBOS lados en la billetera única como un
  cupón (`stores.acreditar` + pago `bono_referido`, sale en movimientos del
  app y de la web), en la moneda de la billetera de cada uno
  (`referido_bono_soles|usd|bob` = 10 / 2.5 / 15 en `CONFIG_DEFAULT`; 0 =
  apagado), un canje por cuenta, no el propio, el código debe ser de una
  cuenta real (`stores.referidos_codigos`, que llena "Invita y gana" al
  abrirse, o correos conocidos/`pichangol_perfiles`), tope
  `referido_tope_referidor` (50; pasado el tope solo el invitado cobra),
  candado de hilo e idempotencia por `referido_inv|ref:<correo>`. Canjes en
  `stores.referidos` (snapshot) + espejo en `pichangol_referidos`
  (`referidor_dado=true`). **Migración:** las filas que dejó el APK viejo
  (bono nunca acreditado) se pagan una vez al abrir "Invita y gana" de
  cualquiera de los dos lados (`sincronizar`, `origen: app_anterior`). APK:
  `AppState.canjearReferido/estadoReferidos` → `PagosService.
  canjearReferido/referidosEstado` + `sincronizarSaldo`; se borró
  `ReferidosRepo` y el `_acreditarBono` local. Test `tests/test_referidos.py`, `/jugador/{ref}` (carnet = `perfilGlobalDe`; el
  nombre en el ranking de `/liga` enlaza aquí) y `/anfitrion/llenar` (horas
  libres de hoy/mañana con descuento real en `pichangol_descuentos_slot` +
  aviso por chat o WhatsApp; en el MENU anfitrión). Perfil: Partidos,
  Pichangas de mi club, Invita y gana. Test `tests/test_web_jugador_partidos.py`.
- **JUEGA YA (fases 1 y 2, 10-oct-2026, pedido del director: "¿cómo hace
  una persona sola para buscar u organizar un partido de fútbol o un partner
  de tenis?"):** la pestaña "Partidos" del app y `/partidos` de la web pasan a
  llamarse **"Juega ya"** con tres caminos: ⚽ Busco partido · 📣 Organizo un
  partido · 🎾 Busco partner (tenis/pickleball). Fuente única
  `backend/growth/juego.py` (catálogos + reglas; espejo Dart
  `lib/models/juego.dart`). (1) **Publicar por selección, sin texto libre:**
  `pichangol_partidos` suma `tipo` (`partido`|`partner`), `modalidad`
  (singles 2 / dobles 4 / pelotear 2), `nivel` (bandas sobre el nivel 1.0–7.0:
  inicial <2.5, intermedio, avanzado ≥4, competitivo ≥5.5; sin dato = 3.0),
  `etiquetas` (máx. 4 de `juego.ETIQUETAS`: cancha reservada, se divide,
  pechera, falta arquero, llevo pelotas, mixto/solo mujeres —excluyentes—…) y
  `cancha_id` (local reservable → "Ver cancha"); el título se arma solo
  (`titulo_auto`: "Fut 7 · Club X", "Singles de tenis · Club X"); título y
  nota libres desaparecen (la nota de APKs viejos se sigue mostrando). Otro
  lugar → la ubicación del organizador ubica el partido. SQL
  `docs/piloto/supabase_partidos_juega_ya.sql` (sin él, web y APK publican
  igual sin esos datos: la web chequea columnas con `cols_v2()` —un "no" se
  re-pregunta a los 5 min—; el APK reintenta con `toInsertBase()`). (2)
  **Buscar cerca:** filtro por radio 5/10/20/30 km desde la ubicación del
  usuario (web `pcg_ubic`/`pcg_radio`, APK `LocationService`), deporte, cuándo
  (hoy/mañana/este finde) y "De mi nivel". (3) **Partner:** publicaciones tipo
  partner ("🎾 Juego contigo") + **Jugadores disponibles cerca**
  (`juego.disponibles`: quienes se marcaron disponibles en ese deporte, dentro
  del radio de ambos, vigentes 60 días; se ve nombre, foto, nivel y distancia
  redondeada a 0,5 km, NUNCA coordenadas; web con `ref` opaco → "💬 Escribir"
  `/mensajes/nuevo?persona=` y carnet; APK → chat directo). (4)
  **Preferencias** `stores.juego_prefs[correo]` (snapshot; deportes, radio,
  franjas mañana/tarde/noche, días todos/semana/finde, `avisos`,
  `disponible`, ubicación aproximada a 3 decimales): web `POST
  /web/juego/prefs`, `/web/juego/tocar`, `GET /web/juego/disponibles`; APK
  `GET/POST /juego/prefs`, `GET /juego/disponibles`, `GET /juego/config`
  (X-App-Key + `_require_usuario`; `lib/services/juego_service.dart`,
  cache-first). Se borran con "Eliminar mi cuenta"/"Dejar en virgen"
  (`reset_billetera_de`). Privacidad lo declara. (5) **FASE 2 = avisos push de
  partidos cerca:** cron de 1 min (`main.py::_iniciar_cron_juego` →
  `juego.avisar_nuevos`) lee los partidos CREADOS en las últimas 6 h (app,
  web y APKs viejos: `jugador_partidos.partidos_creados_desde`) y avisa una
  vez por partido (`stores.juego_avisos`, poda a 7 días) a quien pidió avisos
  y le calza deporte, distancia ≤ su radio, franja, día y nivel; nunca al
  creador ni a los ya apuntados; solo con cupos libres y si empieza en > 30
  min. Tope `juego_avisos_tope_dia` (3) por persona y día; corte
  `juego_avisos_activo="0"` (ambos en `CONFIG_DEFAULT`). Push tipo `partido`
  con `partido_id`/`tipo_partido` → APK `PushService.alAbrirPartidos` abre
  "Juega ya" en su pestaña. Tests `tests/test_juego.py`; Playwright
  `$SP/pw_jy.js` (390 px, cero diálogos del navegador). Menú ☰ (`ui.py`
  `.menu-panel`): `max-height: calc(100dvh - 110px)` + scroll propio (en
  pantallas bajas los últimos ítems quedaban fuera). **Filtros
  INTELIGENTES (pedido del director, 10-oct-2026, captura: "por defecto debe
  marcar el país donde me localizo; si busco partner que marque tenis y hoy"):**
  el PAÍS es el de la ubicación real (web: el servidor manda todos los partidos
  con `data-pais` y el navegador elige con `jpPaisDe` = `paises._CAJAS`; los
  chips de país son selección manual, `?pais=` lo fija; APK: `_paisVista` =
  país del GPS, si no `paisActual`); el DEPORTE arranca con
  `juego.deporte_sugerido` (partner: raqueta de mis preferencias → la que más
  jugué en `pichangol_niveles` → tenis; partido: 1.º de mis preferencias o
  Todos; espejo Dart `_depSugerido`); CUÁNDO arranca en "Hoy" y, si hoy no hay
  nada, se abre solo a los próximos días con el aviso "Hoy no hay nada cerca:
  te mostramos los próximos días". Lo que el usuario toca manda (`cuAuto`/
  `_cuandoAuto`, `_depAuto`). Playwright `$SP/pw_jy2.js` (Quito → Ecuador;
  Lima partner → Tenis + respaldo de días). SQL corrido en QAS y PRD.
- **NOVEDADES Y CANALES EN LA WEB (30-sep-2026):** `web/jugador_novedades.py`.
  `/novedades` (feed de historias de MIS CONTACTOS de `pichangol_agenda`, sin
  bloqueados, 24 h; visor con barras, 5 s foto/texto, 15 s con música, video
  ≤30 s; responder = mensaje directo citando, "Visto por N", eliminar; limpia
  mis vencidas como `limpiarVencidosDe`), `/novedades/estado/nuevo?tipo=texto|
  foto|video` (8 fondos ARGB del app, música iTunes vía backend), `/canales`,
  `/canales/nuevo`, `/canales/{id}` (seguir, reacciones con los 8 emojis,
  publicar texto/foto/video ≤60 s) y `/canales/{id}/editar`. Mismas tablas y
  buckets (`estados/<st_id>`, `canales/<ch_id>/…`); correos ajenos nunca van
  al navegador. Video solo MP4/MOV (tope 50 MB, supuesto web). "Ocultar sus
  historias" y la última vista de cada canal son locales (como en el app). En
  el menú ☰ y el Perfil. Test `tests/test_web_novedades.py`.
- **PRO, TARJETAS, BÚSQUEDA GUIADA Y RECORDATORIOS EN LA WEB (30-sep-2026):**
  `web/jugador_pro.py`. `/pro` (= `hazte_pro_screen`: se paga SOLO con saldo,
  como el app; precio/moneda del país de la billetera; `post_pro_suscribir`;
  sin saldo → `/mi-billetera#recargar`) + **cancelar/reactivar la
  renovación automática** (`POST /web/pro/renovacion`; NUEVO en backend:
  `procesar_renovaciones_pro` salta `auto_renovar=False` y `get_pro_estado`
  devuelve `renueva` + `cortesia`; el APK lo ofrece desde el 1-oct-2026:
  interruptor "Renovación automática" en `hazte_pro_screen` →
  `AppState.cambiarRenovacionPro` → `POST /pagos/pro/renovacion {email,
  renovar}` (X-App-Key + `_require_usuario`; núcleo único
  `pagos.router.cambiar_renovacion_pro` que también usa la web; apagar pide
  `confirmarPichangol`); el APK paga Pro con el país de la BILLETERA
  (`paisBilletera`), como la web), `/pro/planes` (Gratis vs Pro
  con los candados reales), `/cuenta/tarjetas` (= `metodos_pago_screen`:
  Culqi v4 tokeniza en el navegador, el servidor solo guarda `crd_` + marca +
  últimos 4; tope 10), `/buscar` (= búsqueda guiada/asistente por reglas,
  público: turnos libres reales, 1 por local, 50 km) y
  `/anfitrion/recordatorios` (= `recordar_reservas_screen`: chat del local o
  WhatsApp, "ya recordado" desde la nube). Cobros de academia suma "➕ Agregar
  cuota" (`/anfitrion/cobros/agregar` = `_inscribir`/`_claseSuelta`, escribe
  en `pichangol_matriculas` con `FOR UPDATE`; el APK sube al instante las
  que agrega en Cobros —`inscribir` / `agregarClaseSuelta` →
  `_subirCuotasAlumno`— y `MatriculasRepo.guardar` FUSIONA con la fila de la
  nube: cuotas por id con el pago pegajoso, conserva las claves que el app no
  conoce (`pagoWeb`, `canal`), no revive matrículas eliminadas y encola por
  alumno; antes cada guardado del APK reemplazaba `data` y borraba las cuotas
  agregadas en la web). Todos los "Actívalo en la app" de Pro (bodega,
  campeonatos, calendario, liga) ahora llevan a `/pro`.
  `post_pro_suscribir`/`procesar_renovaciones_pro` registran la moneda del
  país del precio (arreglado 1-oct-2026). `planes_screen` es el
  "plan de trabajo" del profe (en `pichangol_academia_planes`, compartido con
  la web), no Pro. Test
  `tests/test_web_jugador_pro.py`.
- **MODO ANFITRIÓN EN LA WEB (sep-2026, pedido del director: mismo flujo
  que airbnb.com/hosting):** `web/anfitrion.py` (router incluido en
  `main.py`). El enlace "Modo anfitrión" de la cabecera abre `/anfitrion`
  (sin sesión → `/entrar?volver=`) = **el MISMO MENÚ del app** (pedido del
  director, sep-2026): cabecera verde "‹ Modo anfitrión · Publica tu cancha
  o academia…" + tarjetas con ícono de color (`MENU`): 🏬 Mis canchas →
  `/anfitrion/mis-canchas` (panel web completo), 📣 Mi academia y 🏪 Mi
  tienda (web, ver abajo), 🏆 Mis campeonatos y 🛡️ Verificador →
  `/anfitrion/{modulo}` (páginas "está en la app" con pill "En la app" y
  botón Abrir en la app). Dentro de Mis canchas la
  cabecera cambia a modo anfitrión (`ui.cabecera(modo="anfitrion")`: logo →
  `/anfitrion`, pestañas 📅 Hoy · 🗓️ Calendario · 📋 Reservas · 💰 Ingresos ·
  🏟️ Canchas, y a la derecha "Cambiar a modo jugador" → `/`, también en el
  menú ☰; enlace "‹ Modo anfitrión" vuelve al menú). Datos:
  `datos.canchas_de_dueno(email)` (`lower(dueno)=correo`, no eliminadas),
  `datos.reservas_de_canchas(ids, desde, hasta)` (sin holds ni canceladas),
  `datos.bloqueos_de`. Sin canchas a su nombre → onboarding "Hola 👋 …
  Registrar mi cancha en la app" (el reclamo/verificación siguen en el
  app). **Hoy** = chips Hoy / Mañana / Próximos 7 días / Por cobrar en
  efectivo con tarjetas (hora, cancha, jugador + correo + celular + botón
  WhatsApp, monto, pill Pagada en línea · yape|tarjeta / Cobrada / Cobrar en
  la cancha) + atajos. **Calendario** = agenda SEMANAL de una cancha (chips
  para cambiar, ‹ › Hoy): filas = turnos (regla "último turno empieza al
  cierre"), celdas verde = pagada, ámbar = cobrar en cancha, gris =
  bloqueado; solo lectura (bloquear/manual → app). **Reservas** = próximas y
  pasadas 30 d agrupadas por día. **Ingresos** = billetera del backend
  (`stores.saldo_centimos`, `saldo_promo_centimos`, `liquidaciones` +
  `_liquidacion_dict`): KPIs Por recibir / Saldo / Regalo, liquidaciones
  pendientes y pagadas, últimos movimientos. **Canchas** = sus locales con
  foto, verificada, deportes, horario, precio y botones Ver ficha pública /
  Calendario / Mapa / Editar. **Agrupado por LOCAL como el app (sep-2026,
  queja del director: "el nombre del local me sale el de la cancha"):**
  `pagina_canchas` arma UNA tarjeta `.anf-local` por `club` (título = local,
  dirección · zona, N canchas, pill "✓ Verificado" si todas lo están) y
  dentro una fila `.anf-fila` por cancha (emoji del deporte, nombre, pill
  ✓ Verificada / Aún sin verificar, deporte · horario · duración · precio,
  Ficha / Calendario / Editar) + "＋ Agregar cancha a este local" (abre
  `/anfitrion/nueva` prellenado con nombre, dirección y punto del local) y
  Mapa; el botón de abajo dice "Registrar otro local". Test
  `test_modo_anfitrion_en_la_web_como_airbnb`.
- **PON TU CANCHA / RECLÁMALA DESDE LA WEB (sep-2026, autorizado por el
  director: "web = vender y atender"):** `GET/POST /anfitrion/nueva`
  (`web/anfitrion.py::pagina_nueva_cancha`, `_validar_registro`,
  `registrar_cancha_web`; fotos previas al alta `POST /anfitrion/nueva/foto?id=
  u<ms>&tipo=foto|evidencia` → `canchas/<id>/` y `canchas/ev<id>/`). MISMO
  flujo que `registrar_cancha_screen.dart`: local + dirección + punto en mapa
  Leaflet (obligatorio, dentro de las cajas PE/EC/BO: de ahí salen país,
  moneda, prefijo de WhatsApp y documento) + zona en cascada (`barrio`),
  deportes (chips) con "loza multiuso (una agenda)" vs "canchas separadas
  (una por deporte)" y piso por deporte, precio + horario + duración, fotos,
  y VERIFICACIÓN (WhatsApp local con largo por país, relación
  dueño/administrador/encargado, documento opcional con largo por país, nota,
  foto de evidencia, GPS del navegador en silencio). Al enviar: INSERT en
  `pichangol_canchas` (`datos.insertar_canchas`, ids `u<ms>` o
  `u<ms>_<deporte>`, `verificada=false`, `dueno`=correo de Google, moneda por
  coordenadas, `distrito=''`) + `reclamos.crear_reclamo` EN PROCESO (nota con
  sufijo `[web · place gp_…]`); si el lugar ya tiene reclamo activo ajeno →
  409 y `datos.borrar_canchas` revierte. Entradas: onboarding de Modo
  anfitrión ("Registrar mi cancha"), "＋ Registrar otra cancha" en Canchas,
  "Pon tu cancha en Pichangol" (pie y menú ☰) y el botón **"🏷️ ¿Es tuya?
  Reclámala"** de cada cancha DESCUBIERTA del explorador (prellena nombre,
  dirección, punto, deporte y `place`). **Al tocar una cancha descubierta se
  abre su FICHA WEB `GET /lugar/{gp_id}?nombre&direccion&lat&lng&deporte`**
  (`router.pagina_lugar`: foto vía `/web/foto`, Cómo llegar, "Aún sin
  registrar", panel "¿Es tuya? Reclámala y recibe reservas" y "Abrir en la
  app"); antes la tarjeta entera mandaba a Play (queja del director). **Canchas
  REGISTRADAS sin dueño (legado reclamable):** su ficha `/reservar/{id}`
  muestra "¿Es tuya esta cancha? → Reclamar" → `/anfitrion/nueva?cancha=<id>`
  PRELLENA todo (`_legado_reclamable`: existe, no verificada, `dueno` vacío)
  y el envío ADOPTA la misma fila (`datos.adoptar_cancha`: UPDATE con
  `dueno`=correo + campos `COLS_ADOPCION`, solo si sigue sin dueño; si el
  reclamo falla, `desadoptar_cancha`). `marcar_verificada` también cubre las
  hermanas del mismo dueño a ≈150 m del reclamo (legado sin prefijo `u<ts>`).
  **BUSCAR MI LOCAL POR NOMBRE (caso "Campo deportivo Edu Jr.", sep-2026):** el
  descubrimiento por celda solo trae los ~20 lugares MÁS CERCANOS por consulta
  (Text Search `rankPreference: DISTANCE`, `maxResultCount` 20) → en zonas
  densas un local a 2-4 km no entra en ninguna lista aunque la heurística lo
  acepte. Tres arreglos: (1) `GET /web/lugares?q&lat&lng`
  (`descubrir.buscar_lugares`: Text Search con la consulta LIBRE del dueño,
  sesgo 30 km, sin filtro de deporte, caché 10 min; exige `PLACES_API_KEY`,
  sin ella `disponible:false`) y en "Pon tu cancha" la caja "🔎 Busca tu
  local en Google Maps" (`#busca`, debounce 400 ms) cuyo resultado rellena
  nombre, dirección, punto, `place` y sugiere el deporte; (2) el explorador
  web RE-DESCUBRE al mover el mapa (`moveend`, zoom ≥ 12, 1 llamada por celda
  de ~1 km) y ACUMULA las descubiertas por id (`descAcum`) recalculando la
  distancia desde el usuario o el centro del mapa; (3) la Edge `places-cerca`
  sigue `nextPageToken` (hasta 3 páginas en "canchas de fútbol" y "campo
  deportivo", 2 en "complejo deportivo" y "grass sintético") → **hay que
  redesplegarla** (`supabase functions deploy places-cerca`, laptop) en QAS y
  PRD; también beneficia al APK, que usa la misma Edge. **(4) El EXPLORADOR
  también busca por nombre:** lo escrito en "Dónde" + Buscar llama a
  `/web/lugares` (`buscarEnGoogle`, una vez por consulta) y los lugares que
  la heurística reconoce entran a "Más canchas cerca de ti" como descubiertas
  (`data-q` = consulta que los trajo, así pasan el filtro de texto aunque el
  nombre no contenga lo escrito); el vacío dice "Buscando … también en
  Google Maps…" / "No encontramos … ni en Google Maps". Flag `C.lugares`
  (= hay `PLACES_API_KEY`). Test `test_buscar_mi_local_en_google_por_nombre`.
  El panel muestra el estado real del reclamo
  (`_aviso_verificacion` en Hoy y Canchas: En verificación / falta validar /
  No aprobada…). **ESPEJO EN LA NUBE (bug que esto destapó):** la torre
  marcaba `verificada` solo en `stores.canchas` y era el APK quien escribía
  `pichangol_canchas.verificada=true` al sincronizar → un dueño solo-web
  nunca quedaba reservable. Ahora `reclamos._nube_verificada` (llamado en
  `aprobar_directo`, `activar_admin`, `validar_en_sitio` y
  `_revocar_cancha_al_rechazar`) hace `datos.marcar_verificada(cancha_id,
  dueno, bool)` sobre la reclamada y sus hermanas `u<ts>_*` (fail-safe). El OTP por
  WhatsApp ya está en la web (`/anfitrion/verificacion/{id}`); la verificación
  de existencia (IA) también corre al registrar/adoptar desde la web
  (`anfitrion.verificar_existencia` → `verificacion_fisica.service.evaluar`
  en segundo plano, como `verificarVenue` del APK; nunca bloquea). Test
  `test_registrar_y_reclamar_cancha_desde_la_web_como_el_app`.
  **FOTOS PROPIAS OBLIGATORIAS (2-oct-2026, ver "Flujo de PROPIEDAD"):** "Pon
  tu cancha" y la adopción de legado exigen ≥ `reclamo_fotos_min` fotos
  subidas a `canchas/<id>/` (`_validar_registro` → 400 `campo: fotos`; solo se
  GUARDAN las propias, las de Google se descartan); el formulario muestra
  "N de M fotos ✓" (`#fotosCont`) y el botón queda deshabilitado con la
  explicación (`actualizarEnvio`); al reclamar un legado se precargan sus
  fotos propias (`CFG.fotosPrevias`). La evidencia no cuenta.
  **AGREGAR CANCHA A UN LOCAL EXISTENTE (pedido del director, 23-sep-2026:
  "¿cómo registro otra cancha, y de otro deporte?"):** `GET/POST
  /anfitrion/cancha/{id}/agregar` (`web/anfitrion.py::pagina_agregar_cancha`,
  `_validar_agregada`, `agregar_cancha_web`) = `AgregarCanchaScreen` del app:
  la cancha nueva HEREDA club, dirección, punto, zona, fotos, servicios del
  local, moneda, dueño y ESTADO DE VERIFICACIÓN (local activo → activa al
  instante; en verificación → se activa con el local vía las hermanas de
  `marcar_verificada`); NO crea otro reclamo. Solo pide deporte (uno), piso,
  nombre opcional (auto "Fútbol 2" = siguiente número del deporte en el
  local, `_nombre_auto`), precio, horario y duración (defaults del local).
  Entradas: "＋ Agregar cancha a este local" en Mis canchas y "Pon tu
  cancha" prellenado con un local que ya es del dueño (mismo nombre o ≤120 m,
  `_local_propio`) → 303 al flujo corto (antes creaba otro local + otro
  reclamo y la 2.ª cancha quedaba "Aún sin verificar" para siempre). Aviso
  `?agregada=` en Mis canchas. Test
  `test_agregar_cancha_a_local_desde_la_web_como_el_app`. **Fotos (2-oct-2026):**
  hereda solo las fotos PROPIAS del local; si el local tiene menos del mínimo,
  la página pide las que faltan (sección `#sec-fotos`, suben a la carpeta de la
  cancha NUEVA con `/anfitrion/nueva/foto?id=<CFG.nuevoId>`; el POST manda
  `id` + `fotos`) y el servidor no agrega sin ellas (`campo: fotos`).
  **SERVICIOS EXTRA = CATÁLOGO GLOBAL EN LA TORRE (decisión del director,
  23-sep-2026: "el admin debe poder registrar más servicios extra, p. ej.
  piscina y entrada general"):** `backend/growth/servicios_extra.py`.
  Antes eran 6 claves fijas duplicadas en el app (`ServicioExtra.catalogo`) y
  la web (`catalogos.SERVICIOS_EXTRA`, retirado). Ahora: (1) el OPERADOR
  administra el catálogo en `/admin` → Comunicación → **"🧩 Servicios
  extra"** (`GET/POST /admin/api/servicios-extra`, `/{clave}/activo`,
  sugerencias `/sugerencias/{id}`): clave (slug estable), nombre, emoji,
  **tipo de cobro** `reserva` (una vez) · `persona` (× cantidad que elige el
  jugador) · `turno` (× turnos reservados), **ámbito** `local` (piscina,
  sauna, entrada general: se copia a TODAS las canchas del local) · `cancha`
  (árbitro, petos: solo esa cancha), deportes ([] = todos), activo. Semilla
  `DEFAULTS` = los 6 de siempre (misma clave y cobro, no cambia data) +
  piscina, entrada_general, sauna, gimnasio, toallas, locker,
  estacionamiento_pago, clase, iluminacion, grabacion; vive en
  `stores.servicios_extra` (+ `servicios_extra_version`,
  `sugerencias_servicios`) en el snapshot. (2) **Público** `GET
  /config/servicios-extra` (APK + web). (3) El DUEÑO solo elige de la lista
  y pone precio: editor web agrupado "Del local / De esta cancha" con la
  etiqueta del cobro; al guardar, `_validar_edicion` CONGELA `{clave, precio,
  nombre, emoji, tipo, ambito}` (`_se.congelar`) y `_propagar_servicios_local`
  copia los de ámbito local a las hermanas (mismo `club`, mismo dueño)
  conservando los propios de cada cancha; "Agregar cancha a este local"
  hereda los del local. **Sin texto libre** para el dueño: caja "💡 Sugerir"
  (`POST /anfitrion/servicios/sugerir`, solo hacia el equipo) que la torre
  lista con "➕ Agregar al catálogo". (4) **Checkout web**: los "por persona"
  llevan `<select class='cant'>` (1-12); `/web/asegurar` acepta `extras` como
  claves o `{clave, cantidad}` y guarda la LÍNEA `{clave, precio=TOTAL,
  unitario, cantidad, nombre, emoji, tipo}` (`_se.linea_reserva`; `precio`
  total = compatible con APKs que solo suman `precio`); comprobante y
  resumen muestran "Piscina × 3". (5) **APK** (`lib/models/models.dart`):
  `ServicioCatalogo` + `ServicioExtra` con `nombre/emoji/tipo/ambito/
  cantidad/unitario`, `catalogoRemoto` (cache-first en SharedPreferences
  `servicios_extra_catalogo`, `AppState.cargarCatalogoServicios` al
  arrancar junto a `cargarCanalComunicacion`; sin red, `catalogo`
  empaquetado), `linea(personas:, turnos:)`; editor del app agrupado por
  ámbito con `_ctrlServicio` bajo demanda y `AppState.
  actualizarServiciosExtraLocal` (espejo de la propagación web); resumen de
  reserva con contador − n + de personas (`_FilaServicio`/`_BotonCantidad`);
  `AgregarCanchaScreen` hereda los del local; Reservas del dueño muestran
  "× n". Test `test_servicios_extra_catalogo_global_por_local_y_por_persona`.
  **EDITAR LOCAL vs EDITAR CANCHA (pedido del director, 24-sep-2026: "los
  atributos del local no deberían repetirse al editar cada cancha"; solo
  web):** `GET/POST /anfitrion/local/{cancha_id}/editar`
  (`pagina_editar_local`, `guardar_edicion_local`) edita UNA vez lo que
  comparten todas las canchas del local: nombre del local (renombra todas),
  dirección (`COLS_EDITABLES` suma `direccion`), servicios del local
  (`amenidades`) y servicios extra de ámbito local; se escribe en cada
  hermana conservando sus extras propios de cancha. El editor de CANCHA ya no
  muestra club, amenidades ni extras del local: solo nombre, deportes/piso,
  precio, horario, fotos y "Servicios extra de esta cancha" filtrados por su
  deporte (`servicios_extra.para_cancha`; DEFAULTS: pelotero solo
  tenis/pádel/pickleball, petos solo fútbol/futsal/básquet; migración
  `servicios_extra_semilla=2` completa `deportes` en snapshots ya sembrados)
  + tarjeta "Tu local" con enlace a Editar local. `_validar_edicion` conserva
  amenidades y extras del local si el cuerpo no los trae (compat con
  clientes que sí los mandan). **Mis canchas** agrupa las filas por DEPORTE
  dentro del local (`.anf-dep`: "🎾 Tenis · 2 canchas") y tiene "✏️ Editar
  local" en la cabecera; aviso `?local_guardado=`. Test actualizado
  `test_servicios_extra_catalogo_global_por_local_y_por_persona`.
- **EDITAR CANCHA DESDE LA WEB (sep-2026, decisión del director: "web =
  vender y atender; app = operar", punto 1):** `GET/POST /anfitrion/cancha/
  {id}/editar` (`web/anfitrion.py`, calcado del editor de anuncios de
  Airbnb: nav lateral de secciones + tarjetas + barra inferior fija "Guardar
  cambios"). MISMO formulario, catálogos y validaciones que
  `editar_cancha_screen.dart`: fotos (hasta 8, portada = la primera, ★ para
  hacer portada, ✕ quita), nombre y local (único texto libre), deportes
  (chips ≥1, principal = 1.º de `deportesActivos`), tipo de piso
  (obligatorio, por deporte principal), precio + hora feliz [0,10,15,20,30]
  con rango + seña [0,20,30,50] con vista previa, horario (selects en punto,
  regla "cierre = empieza el último turno") + duración 60/90/120,
  amenidades (claves del APP: vestuario, duchas, parking, luces, techado,
  cafeteria, wifi, alquiler) y servicios extra con precio. Catálogo espejo
  en `web/catalogos.py` (**al cambiar un catálogo en el app, cambiarlo
  ahí**). Fotos: el navegador comprime a 1600 px JPEG y hace `POST
  /anfitrion/cancha/{id}/foto` (cuerpo crudo) → `web/almacen.py` sube al
  MISMO bucket `canchas/<id>/web_<ms>.jpg` por la REST de Storage con la
  llave anon (`SUPABASE_URL` + `SUPABASE_ANON_KEY` en Railway; sin ellas
  la subida queda apagada y se avisa); al guardar solo se aceptan URLs que
  ya tenía la cancha o de SU carpeta, y las quitadas se borran del bucket.
  Guardado: `datos.actualizar_cancha(id, dueno, campos)` = UPDATE con
  `lower(dueno)=correo de la sesión` en el WHERE (cancha ajena → 404) solo
  sobre `COLS_EDITABLES`; el explorador (`AMENIDAD_NOMBRE/ICONO`) reconoce
  las claves del app. **APK:** `_sincronizarConfigLocalDesdeNube` ahora
  también trae deportes, fotos y servicios extra (si no, el siguiente upsert
  del app pisaba la edición web). Test
  `test_editar_cancha_desde_la_web_como_el_app`.
- **CALENDARIO WEB OPERATIVO (sep-2026, puntos 2 y 3 del plan aprobado):**
  en `/anfitrion/calendario` cada turno es clicable (como el calendario de
  Airbnb, modal `#modalCal`): LIBRE → "📝 Reserva manual" (cliente reciente
  de sus propias reservas de 180 d, nombre, teléfono, correo opcional para
  que la vea en su app, precio sugerido = `precio_slot` con hora feliz y
  descuento del slot, "Ya pagó") o "⛔ Bloquear turno"; BLOQUEADO →
  Desbloquear; RESERVA → detalle + WhatsApp + "✅ Marcar pagada" / "↩
  Marcar por cobrar" (no en pagadas en línea) + "🗑 Quitar reserva" (SOLO
  manuales). Endpoints JSON (sesión + cancha del dueño, si no 401/404):
  `POST /anfitrion/bloqueo {cancha_id, fecha, hora, bloquear}`
  (`datos.bloquear`, tabla `pichangol_bloqueos` = la del app, 409 si hay
  reserva), `POST /anfitrion/reserva-manual` (misma fila que
  `agregarReservaManual`: id `man_<ms>_w`, `confirmada`,
  `traida_por_app=false` → sin comisión ni billetera, `medio_pago='manual'`,
  fecha REAL del slot de madrugada, rechaza pasado/bloqueado/ocupado; push
  "Reserva confirmada 🎾" al correo del cliente), `POST
  /anfitrion/reserva/{id}/pagado {pagado}` (`datos.marcar_pagado`, = 
  `marcarPago` del app; en la transición a pagado de reservas traídas por
  la app manda el push "¡Te llegaron puntos! ⭐"; también botón en la
  tarjeta de "Hoy", `JS_PAGAR`) y `POST /anfitrion/reserva/{id}/quitar`
  (`datos.borrar_reserva_manual`, solo `medio_pago='manual'`; push
  "Reserva cancelada 📅"). **Candado Pro:** `WEB_MANUAL_REQUIERE_PRO=1`
  (env, fail-open como `CM_REQUIERE_PRO`) exige `stores.pro_activo` para
  reserva manual y bloqueos (402 `requiere_pro` + aviso en el calendario);
  marcar pagado nunca es Pro. Apagado hasta que el APK también lo exija
  (backlog "Candado PRO"). Test
  `test_calendario_web_reserva_manual_bloqueo_y_marcar_pagado`. OJO tests:
  `FakeDB` copia las fixtures (`dict(c)`) — antes un test mutaba `LIMA`
  para los siguientes.
- **MI ACADEMIA Y MI TIENDA EN LA WEB (sep-2026, pedido del director):**
  `web/anfitrion_academia.py` y `web/anfitrion_tienda.py` (routers incluidos
  en `main.py` ANTES de `anfitrion_router`, porque `/anfitrion/{modulo}` es
  comodín; en `MENU` ambos van con `True` = web). **Mi tienda**
  (`/anfitrion/tienda`): candado = `puedeVender` del app
  (`datos.esta_verificado` en `pichangol_verificaciones` O dueño de canchas);
  lista con Publicado/Pausado, "＋ Publicar producto" (`/anfitrion/tienda/
  nuevo`, id `prod_<µs>_w`), editor tipo Airbnb (foto → bucket
  `productos/<id>.jpg` como el app, nombre, categoría chips
  `catalogos.CATEGORIAS_PRODUCTO`, descripción, moneda chips S/ $ Bs FIJA al
  crear —por defecto la del país de su 1.ª cancha—, precio, stock vacío =
  ilimitado, Publicado), `POST /anfitrion/tienda/guardar` (UPSERT
  `pichangol_productos` con `WHERE lower(vendedor_email)=yo`: id ajeno →
  404), `/{id}/activo`, `/{id}/eliminar` (borra fila + foto), y VENTAS
  desde `stores.ventas` por `vendedor_email`. **Mi academia**
  (`/anfitrion/academia`): lista de `pichangol_academias` del dueño
  (`data` jsonb = `Academia.toJson`), onboarding "Crear mi academia", editor
  (`/anfitrion/academia/nueva` id `ac_<µs>`, `/{id}/editar`): logo →
  `canchas/academia_<id>/logo_web.jpg`, deporte chips `DEPORTES_ACADEMIA`,
  nombre, descripción, sede (el campo "Club / local" AUTOCOMPLETA con
  Google Maps vía `/web/lugares` —pedido del director, sep-2026: escribir
  "esmon" y que el pin se ponga solo; `#resSede`, `CFG.buscar` = hay
  `PLACES_API_KEY`, sin llave es texto simple— + MAPA Leaflet clic / "Usar
  mi ubicación": del punto salen país → prefijo de WhatsApp, moneda —fija al
  crear— y zona; OJO: el div del mapa lleva la clase `.mapa-sede`, NO
  `.mapa-ficha`, que arranca en `display:none` y lo ocultaba), **zona en cascada** por país (`GET /web/geo/{iso}` sirve
  `web/geo/{pe,bo,ec}_geo.json` = COPIA de `assets/geo` del app; se guarda
  el nivel 3 como el app), WhatsApp (largo por país `TEL_LONGITUD`), fotos
  (hasta 8), redes chips + handle, **PROGRAMAS Y TARIFARIO = el MISMO
  editor del app `_EditorPrograma` (pedido del director, sep-2026: "en el
  app está perfecto, debería ser como en el app")**: tarjeta por PROGRAMA
  (Bola Roja y Naranja, Avanzados…) con etapa/edad, duración de clase, días y
  horario y el PRECIO SOCIO por frecuencia 2x…5x/sem (vacío = no se ofrece);
  al guardar se aplanan a los mismos `planes` mensuales que genera el app
  (id `prog | 2x`, nombre `prog · 2x/sem`, `programa` compartido). El editor
  web anterior ("Plan N" + programa escondido en un desplegable) hacía crear
  un plan por programa. Los planes viejos que no encajan (sin programa, sin
  frecuencia 2-5 o no mensuales) salen como "planes sueltos" solo para
  quitarlos; si no se tocan se conservan. `POST /guardar` deriva el nombre
  del plan si viene vacío con `programa`; reglas de cobro (recargo invitado, descuentos
  2.º/3.º hermano y prepago, meses mínimos, retribución al club). `POST
  /anfitrion/academia/guardar` valida como `crear_academia_screen._validar`
  y hace MERGE sobre la fila actual: `sedes`, `horarios`, `preciosSede`,
  `partidos`, `categorias`, `landingUrl` se CONSERVAN (se editan en la app).
  `/{id}/foto?tipo=logo|foto`, `/{id}/eliminar` (borrado lógico). **Alumnos**
  (`/anfitrion/academia/alumnos?academia=`): `pichangol_matriculas` con KPIs
  (alumnos, cobrado este mes, por cobrar, vencido) y tabla por alumno
  (apoderado, WhatsApp, cuotas pagadas, deuda, estado); los COBROS siguen en
  la app. Catálogos espejo en `web/catalogos.py`. Tests
  `test_mi_tienda_en_la_web_como_el_app`, `test_mi_academia_en_la_web_como_el_app`.
- **MIS CAMPEONATOS EN LA WEB (25-sep-2026, pedido del director: "el mismo
  flujo y funcionamiento que ya existe en el app, tal cual"):**
  `web/anfitrion_campeonatos.py` (router incluido en `main.py` antes del
  comodín `/anfitrion/{modulo}`; en `MENU` "campeonatos" pasa a `True`) +
  `web/campeonatos_logica.py` = port en Python de `TorneoFixture` y los
  getters de `Campeonato` (llave con byes y `recomputar_llave` que propaga
  ganadores, liga round-robin por jornadas, `tabla` reusa
  `marketing.campeonato_web._tabla`, natación `ranking_prueba`/`parse_tiempo`/
  `fmt_tiempo`, `estado` = pill `_EstadoCampeonato`, `importar_al_ranking`).
  Misma fila `pichangol_campeonatos` (`data` jsonb = `Campeonato.toJson`;
  `datos.campeonatos_de_dueno/campeonato/campeonato_existe/
  guardar_campeonato/eliminar_campeonato/canchas_para_sede`) y mismo bucket
  `canchas/campeonatos/<id>.jpg | _ausp_<ms> | _foto_<ms> | _fondo_<ms>`.
  Páginas: `GET /anfitrion/campeonatos` (lista con pill de estado; candado
  Pro = `stores.pro_activo` → modal "Es Pichangol Pro" como el app, `/nuevo`
  redirige sin Pro), `/nuevo` y `/{id}/editar` = asistente de 3 pasos de
  `CrearCampeonatoScreen` (logo, nombre, deporte con chips —bloqueado al
  editar—; formato por deporte —bloqueado si ya hay fixture—, mínimo de
  jugadores por equipo solo fútbol, categoría del catálogo + "otra"; fechas
  desde/hasta o relámpago, cierre de inscripciones, sede = cancha de
  Pichangol o Google Maps (`/web/lugares`) con mapa Leaflet, costo con la
  MONEDA de la sede, exigir DNI/CI/cédula + edades, auspiciador, premios),
  `POST /anfitrion/campeonatos/guardar` (`_validar` = solo exige nombre,
  como el app; `codigo` de 6, moneda por `paises.pais_de_coordenadas`,
  `fechas` con `fmt_rango`, edades solo con `exigeDni`). Detalle
  `/{id}` = `CampeonatoDetalleScreen` del organizador: Invitar (código
  para copiar, WhatsApp con `_publicidad`/`_resumen`, Copiar enlace, Ver
  afiche `/c/{id}/afiche.png`, Cambiar fondo (subir o arte IA por
  variante/tema), Página pública `/c/{id}`), auspiciadores, participantes
  (agregar/quitar; equipos con plantel), Generar/Regenerar fixture, llave o
  tabla+jornadas con modal de resultado (empate rechazado en llave),
  natación (pruebas del catálogo distancia×estilo, tiempos mm:ss.cc con
  serie/carril/DSQ, ranking 🥇🥈🥉), galería, Sumar al ranking de la
  academia, Duplicar (nueva edición, Pro), Eliminar. Endpoints JSON bajo
  `/anfitrion/campeonatos/{id}/…` (`foto?tipo=`, `imagen/quitar`, `afiche`,
  `participante[/{pid}/eliminar]`, `fixture`, `resultado`, `prueba[/{pid}/
  eliminar]`, `marca`, `ranking`, `duplicar`, `eliminar`); todos exigen
  sesión y que el campeonato sea del correo (404 si no). La INSCRIPCIÓN del
  jugador (con pago desde su saldo) también está en la web: ver
  "INSCRIPCIÓN A CAMPEONATOS EN LA WEB". **Trampa CSS:** el
  shell global tiene `.paso span{…círculo azul}` (pasos numerados de la
  reserva): el asistente usa la clase `.wz-p`, NO `.paso`; y `input` es
  `width:100%` global → radios/checkbox con `width:auto;flex:none`. Tests
  `tests/test_web_campeonatos.py`.
- **FORMATO "GRUPOS + ELIMINATORIA" (pedido del director, 25-sep-2026:
  "quiero asegurar que al menos cada equipo juegue 2 partidos a más"):**
  `FormatoTorneo.grupos` en app y web (JSON `formato: "grupos"`,
  `minPartidos: 2|3`). Fase de GRUPOS (todos contra todos dentro del
  grupo) + LLAVE con los 2 primeros de cada grupo. `armar_grupos(n, min)` =
  `TorneoFixture.armarGrupos` (ESPEJO exacto, no cambiar uno solo): tamaño
  mínimo de grupo `min+1`, prefiere grupos de 4 cuando `min=2`, reparto
  parejo (±1); n=6 → 3/3, 8 → 4/4, 12 → 4/4/4, 9 → 5/4; con menos de
  `min+1` equipos devuelve [] y se juega solo la final. Partidos de grupo:
  `{id: gA_j0_0, fase: 'grupo', grupo: 'A', ronda: jornada}`; llave:
  `{id: k0_0, fase: 'llave', ronda}` (esqueleto potencia de 2 con byes).
  `recomputar_grupos` / `recomputarGrupos`: al completarse la fase de grupos
  siembra la ronda 0 con la siembra estándar [1,8,4,5,2,7,3,6] (mejores
  primeros con bye; cruce 1A-2B / 1B-2A, evita rematch de grupo), SOLO
  mientras ningún partido de llave tenga resultado; luego `recomputar_llave`
  propaga. Empate permitido en grupos, rechazado en llave
  (`es_partido_llave`). `terminado`/campeón usan `partidos_llave`. Web:
  chips "Al menos 2 / 3" en el paso 2 (`#minPartBox`), detalle con tabla +
  jornadas por grupo y "Fase final", chip "🧩 Grupos + llave · N grupos de
  4/4"; página pública `_render_grupos`; afiche "GRUPOS + LLAVE". App:
  `PartidoTorneo.fase/grupo` (se conservan en `toJson`: un APK viejo que
  guarde un campeonato de grupos LOS PIERDE → actualizar el APK antes de
  usarlo), `Campeonato.minPartidos`, widget `_Grupos`, `_Liga`/`_Llave` con
  subconjunto. Test `test_grupos_garantiza_minimo_de_partidos_y_llave_cruzada`
  (garantía para n = min+1 … 40). **GRUPOS ARMADOS A MANO (pedido del
  director desde el campo, 26-sep-2026):** además del sorteo automático, el
  organizador elige CUÁNTOS grupos y quién va en cada uno; dentro de cada
  grupo sigue siendo todos contra todos y clasifican 2. `Campeonato.
  gruposManuales` (JSON `gruposManuales: [[ids],…]` en orden A, B, C…; solo
  con formato grupos) = `L.grupos_manuales(c)`; validación espejo
  `TorneoFixture.validarGruposManuales` / `L.validar_grupos_manuales`
  (1..16 grupos, ≥2 por grupo, todos asignados una vez; si entra o sale un
  equipo dejan de calzar y se sortea automático). App: al generar en formato
  grupos con ≥4 equipos, diálogo "¿Cómo armamos los grupos?" → 🎲 Sortear /
  ✋ Armar a mano → `_ArmarGruposSheet` (chips de cantidad, tarjeta por grupo,
  tocar equipo → chips de grupo, "Repartir", sin texto libre) →
  `appState.generarFixture(id, gruposManuales:)`; `sortear: true` los borra.
  Web: `POST /fixture {grupos: [[ids]]}` valida, guarda y genera (`manual`
  en la respuesta); `{sortear: true}` vuelve al automático; modal
  `elegirModoGrupos` → `armarGrupos` (select de cantidad + select por
  equipo + "Repartir parejo"); chip "✋ armados a mano · 3 grupos de
  3/2/2". Test `test_grupos_armados_a_mano_por_el_organizador`. **"MAÑANA"
  EN EL HISTORIAL (queja del director, 26-sep-2026):** `Reserva.dia` es la
  etiqueta CONGELADA al reservar; para mostrar se usa `Reserva.diaVisible`
  (Hoy / Mañana / Ayer / "jue 18 set", calculado desde `fecha`) en Mis
  reservas, Reservas y Mis pagos.
- **ENLACE DEL CAPITÁN + DESCARGA A PLAY + APP LINKS (pedido del director,
  26-sep-2026: "¿es viable que el que recibe el link por WhatsApp se
  inscriba en un equipo?" → sí, y se hicieron los 3 puntos):** (1) **Enlace
  de equipo (fútbol):** `/c/{id}?equipo=CODIGO`. La página pública
  (`campeonato_web.html_campeonato(equipo=)`, `equipo_por_codigo`) muestra
  "Te invitaron al equipo «X»" + botón "Unirme al equipo en la app" cuyo
  `intent://c/{id}?equipo=…` lleva el código; código inexistente → CTA
  normal + aviso; en deportes sin equipos se ignora. El APK
  (`EnlacesService.codigoEquipoDe` → `CampeonatoDetalleScreen.
  unirseConEnlace`) abre la ficha y, tras login/DNI, confirma "Unirme a «X»"
  y lo mete al plantel con `unirseAEquipoPorCodigo` (sin escribir el
  código). El capitán lo comparte desde el app (`textoInvitacionEquipo`:
  texto + enlace + código, en "¡Equipo creado!" y en la tarjeta del equipo)
  y el organizador desde la web (modal del equipo en Mis campeonatos:
  "🔗 Copiar enlace del equipo" + WhatsApp). (2) **Descarga por ambiente:**
  `config.APP_DOWNLOAD_URL` = Play Store si `PICHANGOL_ENTORNO` es PRD,
  Release de GitHub en dev/QAS (`APP_DOWNLOAD_URL` env lo fuerza); lo usan
  el `browser_fallback_url` del intent y el pie "Descargar la app"
  (`campeonato_web._descarga()`). (3) **Android App Links:**
  `ANDROID_CERT_SHA256` ya está en Railway QAS y PRD con la huella del
  keystore del CI (`21:E5:AD:A0:…:EC:28`, la que imprime el paso "Verificar
  firma del APK"); `/.well-known/assetlinks.json` acepta huellas con o sin
  dos puntos (`_huella_con_dos_puntos`) y varias por coma. **HECHO el
  29-sep-2026 (QAS y PRD, autorizado):** la variable lleva además las 3
  SHA-256 de Play (Protegido con Play → Firma de apps, `/keymanagement`):
  `51:1A:B0:19…1E:1D` (la que Play pone en su propio JSON de Digital Asset
  Links), `A0:71:77:CE…16:4D` y `E1:0C:68:18…3A:B1` (clásica/poscuántica/
  anterior). Así el enlace tocado en WhatsApp abre la app instalada desde
  Play sin pasar por el navegador; Android verifica al instalar/actualizar.
  Solo Android: en iPhone (sin app iOS) se queda en la web. Tests
  `test_enlace_del_capitan_une_directo_al_equipo`,
  `test_descarga_va_a_play_en_produccion`,
  `test_assetlinks_acepta_huella_sin_dos_puntos`.
- **WHATSAPP DESDE LA WEB SIN "��" (queja del director, 26-sep-2026,
  captura de un resumen compartido desde Mis campeonatos):** WhatsApp para
  WINDOWS rompe los emojis de 4 bytes (🏆 📊 👉 📍 🎁 💰 📲…) que viajan por
  `wa.me/?text=` y los pinta como "��"; los de 2 bytes (⚽ ⭐ ✅ ➡ ⚑ ✨ ▶) sí
  llegan. Regla: TODO enlace de WhatsApp que arme la web pasa por
  `ui.enlace_whatsapp(texto, tel="")` (usa `ui.texto_whatsapp`, que traduce
  con `_WA_EMOJI_SEGURO` y quita cualquier astral sin traducción). Ya lo usan
  Mis campeonatos (publicidad/resumen) y el comprobante de reserva. El APK
  comparte desde el teléfono y no tiene el problema: su texto queda igual.
  Test `test_whatsapp_desde_la_web_sin_emojis_de_4_bytes`.
- **LA VAQUITA DEL EQUIPO = cuota de torneo POR EQUIPO repartida entre el
  plantel (decisión del director, 26-sep-2026: "el campeonato es 100 soles
  por equipo… con 3 suplentes serían 100/10 y eso paga cada usuario"):**
  `pagos/pozos.py` (fuente de verdad del dinero, `stores.pozos_equipo` en
  el snapshot, clave `<campeonato_id>|<equipo_id>`) + endpoints `POST
  /pagos/torneo/equipo/aportar|completar|devolver`, `GET /pagos/torneo/
  pozos/{camp}` y `/pagos/torneo/equipo/{camp}/{equipo}`. Reglas: (1)
  `Campeonato.maxJugadoresEquipo` (nuevo, fútbol; tope de plantel, nunca
  < mínimo) define el CUPO de reparto (máximo → mínimo → 0 = quien crea
  paga entera); (2) cuota por jugador = cuota ÷ cupo redondeada HACIA
  ARRIBA a 0.50 (`pozos.cuota_jugador_centimos` = `Campeonato.
  cuotaJugadorCentimos` = `L.cuota_jugador_centimos`); (3) cada jugador
  pone su parte de su SALDO al unirse (el capitán al crear); queda
  RETENIDA (pago `aporte_equipo`, egreso en su billetera); el último paga
  solo lo que falta; los que entran con el pozo lleno no pagan; (4)
  cualquiera del plantel puede COMPLETAR el faltante; (5) al cubrirse la
  cuota se cobra la comisión UNA sola vez sobre la cuota del EQUIPO
  (`comision_centimos(cuota, moneda)`, nunca por aporte: el mínimo de S/ 2
  se comería el 20 % de cada S/ 10) y el NETO se acredita al organizador
  (`inscripcion_torneo_ingreso`); (6) si el equipo queda fuera ANTES de
  completar (quitar equipo o "Excluir y devolver" al generar el fixture),
  `devolver` regresa cada parte a cada jugador (`aporte_equipo_devolucion`);
  ya liquidado → `ya_liquidado` y la devolución queda de lado del
  organizador (aviso en app y web). El JSON del campeonato espeja
  `Integrante.aporteCentimos` solo para mostrar. Saldo en otra moneda que la
  del pozo → `moneda_distinta` sin cobrar (en `pozos.aportar`, para app y
  web). **App:** `_aportarPozo`
  (falta saldo → Recargar; otra moneda → aviso), "Crear mi equipo · pones S/ 10" (paga ANTES de
  crear, id `eq_<µs>` generado en la pantalla), `_confirmarYUnirme` (código
  o enlace: valida lleno/repetido, confirma con la parte, cobra, une),
  `_PozoEquipo` (barra + faltante) y "Completar S/ X" en la tarjeta del
  equipo, chips "N/10 jug. · S/ 60 de 100" / "✅", `_quitar` y `_generar`
  con devolución; `agregarParticipante` del ORGANIZADOR en fútbol crea el
  equipo CON código (así "Kinder 01" se llena por el enlace); `unirse`
  rechaza plantel lleno. **Web:** asistente con máximo, chips y modal con
  pozo/aportes por jugador, `POST /fixture` responde 409
  `pozos_incompletos` → modal "Generar con todos / Excluirlos y devolver"
  (`{con_todos}` / `{excluir:[ids]}`), quitar equipo devuelve; publicidad y
  página pública dicen "cada jugador pone S/ 10". Tests
  `test_pozo_equipo.py`, `test_vaquita_del_equipo_en_la_web`. La cuota
  individual (`/torneo/inscribir`) va en la moneda del campeonato desde el
  1-oct-2026.
  **EL NETO DEL TORNEO ES "POR RECIBIR", NO SALDO (decisión del director,
  26-sep-2026: "PCG le debe transferir de manera automática, así como hace
  con los dueños de cancha; ¿qué pasa si el operador se olvida?"):** antes
  `pozos._liquidar` y `/torneo/inscribir` hacían `stores.acreditar(org,
  neto)` (saldo dentro de la app, fuera de toda cola de pago). Ahora el
  ingreso `inscripcion_torneo_ingreso` nace con `culqi_charge_id =
  pozo:<camp>|<equipo>` (o `torneo:<pago_id>` en la cuota individual),
  `liquidado=False`, y entra en `stores.liquidaciones()` → la MISMA cola
  que las reservas online y ventas: torre `/admin` → Liquidaciones (agrupa
  "🏆 Torneo · Equipo"), billetera del APK "Por recibir" (el parser mapea
  el tipo a `TipoMovimiento.liquidacion`), web Ingresos, `GET
  /pagos/por-recibir/{email}`; el operador transfiere y marca pagado con
  `POST /pagos/liquidaciones/{clave}/pagar`. `es_liquidacion_torneo(p)`
  distingue los NUEVOS de los registros viejos (sin clave) que ya se
  acreditaron al saldo: esos no se liquidan dos veces. `devolver` con el
  neto pendiente (aún no pagado) ANULA la liquidación (`estado=anulado`) y
  devuelve a los jugadores; solo si la torre ya pagó responde
  `ya_liquidado`; `marcar_liquidacion_pagada` ignora anuladas. **Anti
  olvido:** `_liquidacion_dict` trae `dias`; `/pagos/liquidaciones/
  pendientes` suma `atrasadas`, `mas_antigua_dias`, `aviso_dias`
  (`LIQUIDACION_AVISO_DIAS`, env, 3); la torre pinta banner rojo, "hace N
  días" por fila y el KPI "N atrasados"; el cron `_iniciar_cron_
  liquidaciones` (cada hora) llama `recordar_liquidaciones_pendientes()`,
  que una vez al día desde las 09:00 de Lima avisa por WhatsApp al admin
  (`PICHANGOL_ADMIN_WHATSAPP` vía `reclamos._notificar_admin`) y en logs
  `[liquidaciones]` mientras haya atrasadas. NO existe transferencia
  bancaria automática (Culqi no ofrece payouts): la cola + el recordatorio
  son el mecanismo, igual que para las canchas. Tests actualizados en
  `test_pozo_equipo.py` (+ `test_recordatorio_diario_de_liquidaciones_
  atrasadas`), `test_pagos.py`, `test_web_campeonatos.py`.
- **CUENTA DE COBRO + LIQUIDACIÓN POR LOTE (BCP) (pedido del director,
  26-sep-2026, tras el primer cobro live: "¿hay forma de transferirle al
  dueño automático o desde la torre?"; "arranca con 1 y 2, el banco es
  BCP"):** Culqi cobra pero NO dispersa (sin payouts en Perú) y Yape no tiene
  API para empresas: la plata sale de la cuenta empresa de EBIM en el BCP.
  `backend/growth/pagos/cuentas_cobro.py`. (1) **Cuenta de cobro**
  (`stores.cuentas_cobro[email]`, snapshot): dónde recibe cada dueño/
  organizador/academia. PE → Yape / Plin (celular 9 dígitos) o banco del
  catálogo (`BANCOS`) + n.º de cuenta + **CCI 20 dígitos** (obligatorio si el
  banco no es BCP) + titular + DNI/CE/RUC; BO y EC → banco + cuenta + titular
  + CI/cédula/RUC. Todo por SELECCIÓN (tipo, banco, tipo de cuenta,
  documento); solo números y titular se escriben. Validación única en el
  backend (`validar`): `POST/GET/DELETE /pagos/cuenta-cobro[/{email}]` (app,
  `X-App-Key` + auth por usuario si `PAGOS_AUTH_USUARIO=1`), `GET
  /pagos/cuenta-cobro/catalogo` (público), web `POST /anfitrion/cuenta-cobro`
  (sesión). APK: tarjeta en **Mi billetera** ("Recibes tus liquidaciones en …"
  o aviso ámbar "Registra tu cuenta de cobro" si hay plata por recibir) →
  `widgets/cuenta_cobro_sheet.dart` (país = `paisBilletera`, catálogo del
  backend, prellena nombre y DNI verificado); web: tarjeta "Cuenta de cobro"
  en Modo anfitrión → Ingresos (`_tarjeta_cuenta_cobro`, `_JS_CUENTA_COBRO`).
  (2) **Lote de liquidación** (torre `/admin` → Liquidaciones → "📦 Liquidar
  por lote (BCP)"; `stores.lotes_liquidacion`, últimos 60): `POST
  /pagos/liquidaciones/lote/preparar {moneda, umbral_soles}` agrupa TODO lo
  pendiente por dueño (`armar_lote`) y clasifica: `archivo` (cuenta bancaria
  peruana → entra al TXT), `manual` (Yape/Plin u otro país: el operador paga
  a mano), `sin_cuenta`, `bajo_umbral` (se acumula; chips Sin mínimo / 20 /
  50 / 100, default 50). `GET …/lote/{id}/telecredito.txt` = planilla de
  **pagos masivos de Telecrédito Web** (`archivo_telecredito`: cabecera 112 +
  detalle 225 caracteres de ancho fijo, tablas `_CABECERA`/`_DETALLE`;
  cuenta BCP → tipo C/A con su número, otro banco → tipo B con el CCI;
  moneda 0001; doc 1 DNI / 4 CE / 6 RUC; sin tildes ni eñes; CRLF), exige la
  **cuenta BCP de CARGO de EBIM** (`POST …/config-bcp`, `stores.config[
  liq_bcp_cuenta|liq_bcp_tipo]`, por ambiente). `GET …/detalle.csv` =
  respaldo universal con TODAS las filas. `POST …/lote/{id}/pagado
  {referencia, incluir_manuales}` marca cada liquidación del lote como pagada
  (`transferencia`, o `yape` para las manuales si se marcó la casilla) con la
  misma referencia; idempotente. `GET /pagos/liquidaciones/pendientes` ahora
  trae `moneda` por fila, `cuentas` (resumen por dueño: etiqueta, canal,
  `cuenta_pago` para "⧉ Copiar"), `bcp` y `lotes`. **OJO TXT:** la estructura
  es la del formato clásico "Pago a proveedores" de Telecrédito; no se pudo
  descargar el instructivo oficial desde el entorno de desarrollo → la PRIMERA
  carga en Telecrédito es la validación (el banco rechaza con el campo exacto
  y no mueve nada hasta firmar la planilla); cualquier ajuste es una fila de
  la tabla. Las interbancarias (CCI) tienen comisión del banco: por eso el
  umbral. Backlog: dispersión por API (dLocal / Kushki / API BCP) sobre esta
  misma base = botón "Transferir" real; "Retirar" a pedido del dueño. Tests
  `tests/test_cuentas_cobro.py`.
  **TARIFA DE LA PASARELA + MARGEN REAL (pregunta del director, 26-sep-2026:
  "si pagué 15, ¿por qué al dueño le tocan 13? ¿cuánto me descuenta Culqi y
  cuál es mi comisión?"):** los S/ 2 son la comisión de Pichangol (5 % con
  mínimo S/ 2); Culqi cobra APARTE a EBIM y el dueño no la ve. Ahora la torre
  lo estima: `pagos/tarifas_pasarela.py` (una tarifa por pasarela = por
  moneda: PEN → Culqi con tarjeta/Yape distintas, USD → PayPhone, BOB →
  Libélula; `% por cobro + fijo` × `(1 + IGV/IVA)`; claves
  `tarifa_<pasarela>_<medio>_pct|fijo` y `tarifa_<pasarela>_impuesto_pct` en
  `stores.config`, defaults = tarifa publicada de Culqi 3.44 % + S/ 0.30 +
  IGV 18 %; PayPhone/Libélula en 0 = "sin configurar, no se descuenta").
  `costo_centimos(monto, moneda, medio, tipo)` devuelve 0 para lo pagado con
  SALDO (bodega, torneo: la pasarela ya se pagó al recargar). Torre → Cobros
  → **"💳 Tarifas de pasarela"** (`GET/POST /pagos/tarifas-pasarela`,
  admin; `cargarTarifas`/`guardarTarifas`/`simularTarifa`): formulario por
  pasarela + **simulador** (bruto → pasarela → comisión → margen → neto, en
  rojo si el margen es negativo). **Liquidaciones** muestra chips "Pasarela
  −S/ x" y "Margen Pichangol S/ y" (global, por local y por fila;
  `_liquidacion_dict` trae `pasarela_soles`, `margen_soles`, `medio`;
  `/liquidaciones/pendientes` suma `total_pasarela_soles`,
  `total_margen_soles`, `tarifas`). Es una ESTIMACIÓN contable con la tarifa
  contratada, no mueve plata: el número exacto está en el panel de Culqi.
  **COMISIÓN REAL SINCERADA CON CULQI (27-sep-2026, el director mostró el
  panel de Culqi del cobro de S/ 15: comisión emisor 0.38 + comisión Culqi
  0.83 = 1.21 antes de IGV, abono 13.79; "sincerar los montos y comisiones
  que ganará PCG"):** la estimación se quedaba corta (0.96). Ahora (1) la
  tarifa de referencia de TARJETA es lo observado: 6.05 % + S/ 0.30 + IGV
  (Culqi lo desglosa en "emisor", que varía por tarjeta, + "Culqi"; se
  modela como un solo %); Yape sigue en 3.44 % hasta observar un cobro; (2)
  **la torre lee de la API de Culqi la comisión REAL de cada cargo**:
  `culqi.comision_real(charge_id)` toma `net_amount`/`total_fee` del objeto
  cargo (Culqi los completa ~12 h después del pago; prefiere `monto −
  net_amount`, que incluye IGV) y `tarifas_pasarela.sincerar()` la guarda en
  `PagoRegistro.pasarela_centimos` (+ `pasarela_en`) de la fila del CARGO
  (`culqi_charge_id` = `chr_…`: tipos `reserva|academia|cobro` de
  `/pagos/cobrar`, `cobro_web`, `venta_producto`, `matricula_online` web…);
  corre en el cron horario de `main.py` (`asyncio.to_thread`, reintento por
  cargo cada 4 h, últimos 15 días, máx. 40 consultas) y con el botón "🔄
  Sincerar con Culqi ahora" (`POST /pagos/tarifas-pasarela/sincerar`). (3)
  **Enlace cargo ↔ liquidación:** `PagoRegistro.cargo_id` (nuevo) se llena
  con `charge_id` en `LiquidacionOnlineReq`, `MatriculaReq` y
  `VentaProductoReq` (la web lo manda; el APK desde este build:
  `PagoTarjeta.cobrar(onOperacion:)` → `agregarReservasJugadorMulti(
  operacionId:)` → acción contable `charge_id` → `liquidacionOnline(
  chargeId:)`; `registrarMatricula(chargeId:)` en la ficha de academia y en
  Mi familia; las ventas ya usan el `chr_` como `venta_id`). Para filas
  viejas/APKs viejos `tarifas_pasarela.cargo_de(p)` INFIERE el cargo (único
  `chr_` del mismo monto y moneda a ±20 min, no ligado a otra fila) y guarda
  el enlace. `costo_para(p)` → (céntimos, `real|estimado|saldo`);
  `_liquidacion_dict` trae `pasarela_fuente` y la torre pinta "✓ real" /
  "est." / "saldo" en cada fila. (4) `observado()` = por medio (tarjeta/
  Yape): n, bruto, lo que Culqi se quedó, % efectivo y `pct_sugerido` (el %
  que calza con el fijo e IGV configurados); tarjeta "📊 Lo que Culqi cobró
  de verdad" en el pane con "Usar en la tarifa" (`usarObservada`). Los
  campos viajan en el snapshot. **Pendiente de verificar con el primer cobro
  live:** que `total_fee`/`net_amount` vengan en la respuesta de Culqi (la
  documentación no era accesible desde el entorno de desarrollo); cada
  lectura deja `[tarifa] chr_… Culqi cobró X de Y (neto Z) detalle=…` en los
  logs de Railway. Con S/ 15: estimado S/ 1.42, comisión S/ 2, margen ≈ S/
  0.58 → en reservas chicas el mínimo de S/ 2 apenas cubre a Culqi
  (sugerido: subir el mínimo o cargo por servicio al jugador). **OJO
  defaults:** `stores.config` nace de `CONFIG_DEFAULT` (`db/store.py`) y
  PISA a `tarifas_pasarela.DEFAULTS` en los snapshots reales → al cambiar
  una tarifa por defecto hay que tocar AMBOS (el test lo exige). El APK
  también lo manda desde la reserva de una sola hora (`cancha_detalle` →
  `agregarReservaJugador(operacionId:)`). Test
  `tests/test_tarifas_pasarela.py`.
- **DATOS REALES DEL CLIENTE EN CADA CARGO DE CULQI (queja del director,
  27-sep-2026, captura del panel de Culqi: "Datos del cliente" con
  `first_last_name` y sin teléfono):** los cargos no llevaban
  `antifraud_details`. Ahora `culqi.crear_cargo(cliente=)` SIEMPRE lo manda
  (`culqi.datos_cliente`: nombre partido en nombre/apellidos con
  `partir_nombre` —"Dennis Calagua Ruiz" → Dennis / Calagua Ruiz—, celular
  solo dígitos 5-15, ciudad y país —por `pais` o por la moneda: PEN→PE/Lima,
  USD→EC/Quito, BOB→BO/La Paz—, dirección "Ciudad - ISO" si no hay; sin
  nombre alguno usa la parte local del correo; todo con los largos mínimos
  de Culqi). **Ficha del cliente** `stores.clientes_pago[correo]` (snapshot;
  `recordar_cliente` solo pisa con datos NO vacíos, `cliente_de` mezcla lo
  de la request con lo conocido): la llenan `/pagos/cobrar`, `/recarga`,
  `/fee-reserva` (campos opcionales `nombre, apellido, telefono, direccion,
  ciudad, pais` en `CobroReq/RecargaReq/FeeReq`, `_cliente_de`),
  `/pagos/metodos`, la tarjeta de suscripción de academia y la suscripción
  del alumno; los cobros AUTOMÁTICOS (renovaciones Pro/servicios y
  mensualidades) la reusan. **APK:** `PagosService.datosCliente()` (nombre
  de la cuenta de Google, `appState.miCelular`, `paisBilletera.iso`) viaja
  en cobrar/recargar/feeReserva; `guardarMetodo` manda también el celular.
  **Web:** `/web/pagar` manda nombre de Google (o el de la reserva), celular
  de la reserva y país de la cancha; `/web/matricular(-varios)` manda el
  nombre de Google del PAGADOR (no el del hijo) y el celular de la persona
  "yo" del carrito (o la primera). Tests
  `test_cargo_lleva_los_datos_reales_del_cliente_para_culqi` + asserts en
  `test_reserva_web_completa` y `test_ficha_de_academia…`.
- **COBRO WEB EN USD/BOB (PayPhone/Libélula) (oct-2026, fase 2 parte 1:
  "que la web cobre en dólares y bolivianos con los MISMOS módulos del
  APK"):** `web/pago_hospedado.py` (router en `main.py`). Aplica a la
  RESERVA (`/reservar/{id}`: total, seña, extras, boleador, cargo por
  servicio; puntos siguen solo en soles; fidelidad y bono igual que en
  soles) y a la RECARGA de billetera (`/mi-billetera`, con el bono de
  recarga). Pasarela por moneda: USD → fachada `pagos/pasarela_ec.py` (hoy
  PayPhone), BOB → `pagos/libelula.py`; PEN sigue con Culqi
  en la página. **Órdenes** `stores.pagos_web` (snapshot; id `pw_<token>`
  no adivinable): {email de la sesión, pasarela, moneda, monto_centimos
  (lo calcula el SERVIDOR: `web.router.plan_cobro_reserva` +
  `_cotizacion_reserva`), concepto, accion {reserva: ids, ref, cargo… |
  recarga}, estado pendiente → aprobado | aprobado_sin_reserva | rechazado
  | cancelado | vencido}. Flujo: el JS de la ficha, tras `/web/asegurar` y
  el "Resumen de tu pago", hace `POST /web/pago/reserva {ids, firma}` (o
  `POST /web/billetera/recargar-pasarela {monto}`) → la orden se prepara
  con los núcleos que el APK ya usaba, ahora extraídos en
  `pagos/router.py`: `preparar_pago_ec(..., response_url, cancel_url,
  orden_web)` y `registrar_deuda_bo(..., retorno, orden_web)` (los
  endpoints `/pagos/ec/pago` y `/pagos/bo/deuda` los llaman igual) → el
  navegador va a la pasarela (Ecuador por la página PUENTE
  `/pagos/ec/ir/{ident}` de nuestro dominio) → vuelve a `GET
  /web/pago/{orden}/retorno` (Ecuador: `?id=&clientTransactionId=` →
  `_confirmar_ec`, regla de los 5 min; Bolivia: consulta la deuda) →
  `/web/pago/{orden}` (espera con sondeo a `/estado` y "Cancelar este
  pago", o redirige al comprobante / `/mi-billetera?recarga=<orden>` con
  aviso). Cancelar en la pasarela → `/web/pago/{orden}/cancelado`. **La
  acción se ejecuta UNA vez** (`finalizar`, candado + `accion_hecha`) por
  el primer camino que pruebe el pago: el gancho `_al_pagar_orden_web` en
  `_confirmar_ec_inner` y `_marcar_pagada` (así el callback de Libélula
  `/pagos/bo/callback` finaliza aunque el cliente cerró la pestaña), el
  retorno, el sondeo o el barrido; el retorno finaliza SIN cookie (la
  prueba es la pasarela). La reserva se confirma con
  `web.router.confirmar_reserva_pagada` (factorizada de `/web/pagar`, misma
  para Culqi: filas, seña, fidelidad, bono, `cobro_web` con
  `culqi_charge_id = <pasarela>:<id>` o `sim:<orden>`, liquidación al dueño
  en la moneda de la cancha, push, boleador); la recarga la acredita el
  propio módulo (tipo `recarga` + `_aplicar_bono_recarga`), como el APK.
  **El apartado NO vence a los 10 min mientras paga:** `POST
  /web/pago/reserva` pone `medio_pago = 'web_pasarela'`
  (`datos.marcar_hold_pasarela`) y `datos._SQL_HOLD_VENCIDO` (ocupados,
  liberar holds) le da el tope largo `HOLD_PASARELA_MAX_SEGUNDOS` (50 min);
  `/web/liberar` responde `pago_en_curso`, `fidelidad._vigente` y
  `beneficios.barrer_vencidos` respetan la orden viva
  (`pago_hospedado.ref_pendiente`). Rechazo / cancelación / vencimiento →
  `web.router.soltar_bloque` (premio, bono y puntos vuelven; horario libre).
  Vida de la orden: Ecuador 12 min, Libélula 30 min; el barrido
  (`pago_hospedado.barrer`, en el cron de 1 min de `main.py` junto a los
  holds) reconcilia, vence y reintenta acciones fallidas, y pregunta a
  Libélula por los vencidos de las últimas 24 h. **Pago TARDÍO** (llegó con
  la orden ya vencida y el horario suelto): nunca se inventa la reserva; se
  devuelve a su SALDO si la billetera es de esa moneda (`devolucion_saldo`)
  o queda `manual` en Cancelaciones web (motivo `pago_sin_reserva`) para el
  operador. **Cancelar** una reserva pagada así: PayPhone/Libélula no
  reembolsan por API en estos módulos → `manual` (el operador devuelve
  desde la torre); si un módulo de Ecuador trae `reembolsar`, sale solo.
  A SALDO solo si la billetera es de la moneda de la reserva (arreglo
  general: antes se podía acreditar dólares en un saldo en soles). Culqi
  (`/web/pagar`) rechaza bloques en $/Bs (`usa_pasarela`). UI:
  `ui.selector_medio_pago(pasarela)` muestra un solo medio ("PayPhone ·
  tarjeta", "Libélula · QR o tarjeta"), `pcgResumenPago({medioNombre})`,
  diálogo "Tienes un pago en curso" si vuelve con atrás. **Sin pasarela
  configurada:** en PRD (y con `PICHANGOL_ENTORNO` vacío: fail-closed) la
  ficha sigue con "Reserva desde la app"; en QAS/DEV hay una pasarela
  SIMULADA (`/web/pago/{orden}/simulado`, "🧪 PAGO DE PRUEBA · QAS", aprobar
  / rechazar) que NUNCA existe en PRD, ni con `sk_live` de Culqi, ni con
  `WEB_PAGO_SIMULADO=0`. **Lo que debe configurar el director por ambiente:**
  `PICHANGOL_ENTORNO` (QAS en `pg-backend`, PRD en `pg-backend-prd`);
  `PUBLIC_BASE_URL` (base de los retornos: QAS `https://pg.ebim.pe`, PRD
  `https://www.pichangol.app`); Ecuador `PAYPHONE_TOKEN` +
  `PAYPHONE_STORE_ID` y en PayPhone Business → Developer → la app, dominio
  autorizado = host de `PUBLIC_BASE_URL` de ESE ambiente (la web usa
  `<base>/web/pago/<orden>/retorno` y `/cancelado` como responseUrl /
  cancellationUrl); Bolivia `LIBELULA_APPKEY` (callback
  `<base>/pagos/bo/callback`, retorno `<base>/web/pago/<orden>/retorno`).
  Tests `tests/test_web_pago_hospedado.py`; Playwright
  `$SP/pw_hosp.js` (390 px, pasarela simulada, cero diálogos del
  navegador).
  **PARTE 2 (oct-2026): MATRÍCULA, CUOTAS, MARKETPLACE Y BONOS en $/Bs** por
  la MISMA capa de órdenes. Cada tipo de `accion` vive en su módulo
  (`pago_hospedado._MODULOS`, import perezoso) con `al_pagar_hospedado(o)`
  (lo que su camino Culqi hace tras el cargo, FACTORIZADO en una función
  compartida por los dos caminos) y, si aparta algo,
  `al_soltar_hospedado(o)`; los endpoints crean la orden con
  `pago_hospedado.abrir_orden` (reusa la orden viva de lo mismo por
  `accion.clave`: doble clic / dos pestañas = una orden) y el JS va con
  `pcgIrPasarela` (`JS_IR_PASARELA`) tras `pcgResumenPago({medioNombre})`;
  selector de un solo chip (`pago_hospedado.selector`). N.º de operación =
  `<pasarela>:<id>` (`ref_cobro`). (1) **Matrícula** `POST
  /web/matricular-pasarela {academia_id, personas}` (una persona o el
  carrito): `_preparar_personas` + `_cotizar_matricula` (cargo con partes) y
  las personas/total se CONGELAN en la orden (ids `al_<µs>` deterministas
  por `base_us`: un reintento no duplica filas); al pagar,
  `matricular_pagado` (= Culqi: filas, `post_matricula` en la moneda del
  país, `cobro_web`, push). **Mes a mes en $/Bs = SIN débito automático**
  (decisión: PayPhone/Libélula no guardan tarjeta en estos módulos): la 1.ª
  cuota se paga hoy y las demás quedan PENDIENTES sin `autoDebito`; se pagan
  cada mes desde Mis clases (web o app). La ficha, el resumen y el
  comprobante lo dicen ("sin débito automático"); `pagoWeb.pasarela` →
  "Pagado con PayPhone/Libélula". `/web/matricular(-varios)` (Culqi) ahora
  responde `usa_pasarela` en $/Bs. (2) **Cuotas** `POST
  /web/mis-clases/pagar-pasarela {cuotas, total_centimos}`: mismas
  validaciones (`_validar_cuotas`), una cuota no puede estar en dos órdenes
  vivas (`en_curso`); al pagar, `marcar_cuotas_atomico` bloquea TODAS las
  matrículas con `FOR UPDATE` (orden de id) y aplica `aplicar_pago_atomico`
  TODO O NADA (pendiente, sin débito automático activo, mismo monto; una ya
  pagada con ESTA operación = reintento): si alguna se pagó por otro lado
  mientras tanto, no se marca ninguna y el pago se DEVUELVE
  (`cuotas_ya_pagadas`); base caída → None → el barrido reintenta (nunca se
  devuelve por un error de red). Luego `_contabilizar_cuotas` por academia
  (idempotente por `cuo_<acad>_<marca>`), pushes y aviso en
  `/mis-clases?pagado=<orden>`. (3) **Marketplace** `POST
  /web/marketplace/comprar-pasarela {producto_id}`: la unidad se APARTA
  (`apartar_unidad`, UPDATE atómico) ANTES de ir a la pasarela, sigue
  apartada mientras la orden vive y vuelve al stock UNA vez al rechazar /
  cancelar / vencer (`al_soltar_hospedado`); al pagar, `venta_pagada` (=
  Culqi: `post_venta` con la moneda del producto, escrow, `cobro_web`,
  push). (4) **Bonos** `POST /web/bonos/comprar-pasarela {cancha_id,
  oferta_id}` → `bono_pagado` (crédito `bono_<pasarela>:<id>` idempotente +
  `post_venta`). **Pago TARDÍO** (orden ya vencida/cancelada) de cualquier
  tipo: nunca se ejecuta la acción → `pago_hospedado.devolver_pago(o,
  motivo)` (saldo si la billetera es de esa moneda; si no, `manual` en
  Cancelaciones web con `tipo` y `concepto`; Mis reservas solo lista las de
  `tipo` reserva). Motivos y textos en `_MOTIVOS_DEV`. Sin pasarela en PRD
  todo sigue "desde la app"; en QAS, la simulada. Tests
  `tests/test_web_pago_hospedado_fase2.py` (USD/BOB, PayPhone/Libélula
  simuladas y la de QAS, rechazo, vencimiento, pago tardío, cuotas pagadas
  por otro lado, SQL del marcado atómico, doble confirmación); Playwright
  `$SP/pw_f2.js` (390 px, matrícula mes a mes + cuotas + rechazo en el
  marketplace, cero diálogos del navegador).
- **SEÑA EN LA RESERVA WEB (caso real PRD, 1-oct-2026: "Campo deportivo Edu
  Jr." tenía seña 50 % y la web cobraba siempre el total):** la web ahora
  hace lo mismo que `club_detalle._ResumenReserva` del app. Config
  `senaPct` en la ficha; el resumen ofrece "Pagar seña N % ahora · S/ X" (por
  defecto) o "Pagar todo ahora", con "Seña (pagas hoy)", "Resto en la
  cancha", aviso "la seña no es reembolsable" y total "A pagar hoy". Con
  boleador todo va en línea (como el app); la seña no se combina con el
  premio de fidelidad. `AsegurarReq.pago` ("sena" | "total"; vacío = total
  para JS viejo); seña por turno `router.sena_de` (= `Cancha.senaDe`, mitad
  hacia arriba) guardada en la columna `sena` de cada fila; responde `pago`,
  `sena`, `sena_pct`, `resto`. `/web/pagar` cobra seña + su cargo por
  servicio, confirma con `medio_pago='sena'` y `pagado=false`
  (`datos.confirmar_reservas(pagado=)`), liquida al dueño SOLO la seña
  (`medio sena`) y el push dice cuánto cobra en la cancha; un 2.º `/web/pagar`
  no recobra (filas `confirmada`). Comprobante: "Total de la reserva",
  "Pagaste hoy (seña)", "Por pagar en la cancha"; el modal de cancelar avisa
  que la seña no se devuelve. Test
  `test_sena_del_dueno_en_la_reserva_web_como_el_app`; Playwright
  `$SP/pw_sena.js`.
- **BONO Y PUNTOS EN LA RESERVA WEB (1-oct-2026, pedido del director: los
  mismos beneficios que el app en el checkout de `/reservar/{id}`):**
  `web/beneficios.py` (regla) + funciones `datos.*canje_web*`/`saldo_bono`/
  `bono_apartar`/`puntos_apartar` + tabla NUEVA `pichangol_canjes_web` (SQL
  `docs/piloto/supabase_canjes_web.sql`: libro de lo APARTADO con el hold,
  estados reservado → usado | devuelto; RLS sin políticas; sin la tabla la
  web no ofrece bono ni puntos). Caja `#benBox` en la ficha (con sesión,
  `GET /web/beneficios?cancha_id`). **Bono** = espejo de `metodo == 'bono'`
  del app: cubre TODOS los turnos (1 h de bono = 1 turno) solo si alcanza,
  créditos del local por `club` + `dueno` (FIFO, `FOR UPDATE` en
  `pichangol_bonos_comprados` y el libro en la MISMA transacción), fila con
  precio de lista, `pagado`, `medio_pago='bono'`, SIN liquidación ni Culqi
  (el dueño cobró al vender el pack); no se combina con seña, fidelidad,
  puntos ni boleador (`bono_con_boleador`). Los servicios extra con bono se
  COBRAN en línea y se liquidan al dueño (solo los extras, medio real
  yape/tarjeta, `charge_id` y cargo por servicio); el APK hace lo MISMO desde
  el 1-oct-2026 (ver "APP = WEB EN BONO, PUNTOS Y POZO"). **Puntos** =
  `_usarPuntos` del app: 100 pts = S/ 3, solo pago total en línea en soles,
  total > S/ 3, sin seña/bono/premio de fidelidad; el dueño liquida el precio
  COMPLETO (lo pone Pichangol) y el cargo por servicio se cotiza sobre lo
  cobrado (total − 3). Disponibles = `datos.puntos_de` − apartados vivos; el
  apartado toma `pg_advisory_xact_lock` por correo (dos pestañas no canjean
  los mismos puntos). El canje se escribe en `pichangol_puntos_canjes` (mismo
  formato que el APK, referencia `<cancha>_<fecha>_<hora>`) recién con el
  pago aprobado, en la misma transacción que marca el libro `usado`. Vuelven
  al jugador: `/web/liberar`, pago rechazado, cron de holds (`soltar` +
  `barrer_vencidos` cada minuto) y cancelación CON devolución (horas a los
  mismos créditos; puntos con fila NEGATIVA en `pichangol_puntos_canjes`,
  que APK y web suman). Una reserva con bono hecha en el APK que se cancela
  desde la web devuelve sus horas a los créditos del local (LIFO). La
  cancelación devuelve en plata solo lo PAGADO (sin bono ni los S/ 3); bono
  sin plata → `reembolso: "bono"`. Comprobante: "🎟️ Pagado con tu bono · N
  horas" y "⭐ Canje de 100 puntos"; Mis reservas: "Pagada con bono 🎟️".
  SQL probado contra Postgres 16 real (concurrencia de puntos incluida).
  **Pendiente:** correr el SQL en QAS (director) y, con autorización, en
  PRD. Tests `tests/test_web_bono_puntos.py`; Playwright `$SP/bp_pw.js`.
- **APP = WEB EN BONO, PUNTOS Y POZO (1-oct-2026, pedido del director:
  "alinea el APK y el backend para que app y web se comporten igual"):**
  (1) **Bono + servicios extra en el APK** (`club_detalle._reservar`): con
  extras, asegura el bloque ANTES de cobrar, cobra SOLO los extras (+ cargo
  por servicio si está activo) con `PagoTarjeta.cobrar` (resumen con
  "🎟️ Pagado con tu bono · N horas"), la fila queda `medio_pago='bono'`,
  `pagado` y con su cargo, y `agregarReservasJugadorMulti(extrasEnLinea:)`
  → `_accionContable` caso `'bono'` liquida al dueño SOLO los extras con el
  medio real y el `charge_id` (igual que `/web/pagar`). Bono con boleador →
  aviso y no sigue; extras sin pago en línea disponible → aviso "quítalos
  para usar tu bono" (la hoja ya lo explica en vez del botón). Pago fallido
  → se libera el horario y el bono queda intacto. (2) **Cancelar una
  reserva con bono desde el APK** pasa por el backend
  (`mis_reservas._pagadaEnLinea` incluye `esBono` → `/pagos/reserva/
  cancelacion|cancelar` = el motor `_cancelar_reserva` de la web): a tiempo
  vuelven las horas (`bono_horas_devueltas`, el app recarga `cargarMisBonos`)
  y la plata de los extras; tarde, nada. La hoja dice "con tu bono (N h)" y
  qué vuelve. (3) **Puntos en cancelaciones** (motor compartido): una reserva
  del APK con canje de puntos se detecta leyendo el NETO de
  `pichangol_puntos_canjes` por referencia `<cancha>_<fecha>_<hora>` (fecha
  real; en madrugada también el día base de APKs viejos) + `devolucion:<ref>`,
  solo canjes creados desde ~2 h antes de la reserva (id `jug_<ms>`/`grp_<ms>`;
  descarta canjes viejos de otra reserva del mismo turno)
  (`beneficios._puntos_app`, `datos.puntos_canje_neto`); con devolución vuelven
  con una fila negativa (`datos.puntos_devolver_neto`, candado por correo +
  relectura = idempotente). **Nunca se devuelve más de lo cobrado:** el monto
  a devolver se topa con el cargo de la pasarela (`cobro_web` o el `chr_` del
  app) tanto a saldo como al medio original, y una reserva con bono sin ningún
  cobro (APK viejo: extras en la fila SIN cobrarse) devuelve 0 en plata. El
  APK escribe ahora la referencia del canje con la fecha REAL del primer turno
  (como la web). `estado_cancelacion` trae `monto_centimos`. (4) **Pozo del
  equipo en otra moneda:** `pozos.aportar` (APK `/pagos/torneo/equipo/
  aportar|completar` y web) responde `moneda_distinta` si la billetera
  (`moneda_billetera`) no es la moneda del pozo, ANTES de crear el pozo o
  cobrar; el APK lo avisa con `avisarPichangol` en `_aportarPozo`. Test
  `tests/test_alineacion_bono_puntos.py`.
- **"CADA CLIC DEMORA" (queja del director, 1-oct-2026) — CAUSA RAÍZ:**
  `pg-backend-prd` corre en Railway **us-west2 (California)** y PCG-PRD está
  en **sa-east-1 (São Paulo)**: ~180 ms por ida y vuelta. psycopg abría una
  transacción implícita (BEGIN = 1 viaje) y `commit()` al salir (otro viaje) →
  cada lectura costaba 3 viajes (~550 ms); `/` tardaba 1,7 s, la ficha 1,8 s,
  `/web/disponibilidad` 2 s, el badge de mensajes 3-4 s, la bandeja 4,6 s, un
  chat 8 s (logs `[perf]`). Arreglo: (1) **transacción perezosa** en
  `pg.conexion()` (`_ConexionPerezosa`): el pool va en AUTOCOMMIT y BEGIN se
  manda recién con la 1.ª escritura / `FOR UPDATE` (`pg.es_lectura`); lectura =
  1 viaje; escrituras siguen atómicas (mismo resultado bajo READ COMMITTED);
  probado contra Postgres 16 real; test `tests/test_pg_perezoso.py`. (2) Pool
  tibio: hilo `pcg-pool` (`pg.iniciar_tibias`) hace `SELECT 1` cada 60 s y
  mantiene ≥2 conexiones (abrir una nueva = TLS + login ≈ 1 s); `POOL_MAX` 8.
  (3) Badge `/web/mensajes/no-leidos` con caché de 20 s por cuenta (se borra
  al leer un chat). (4) **PRELOAD EN TODO** (`ui.JS_NAV`): barra fina verde
  arriba (`#pcgBarra`, `pcgBarra(on)`) al instante en cada clic a un enlace
  interno / envío de formulario + velo "Cargando…" si la página tarda > 450 ms
  (se quita solo a los 15 s o al volver con el botón atrás); todo `fetch` que
  tarde > 250 ms muestra la barra, salvo los sondeos de fondo (`FONDO`: badge,
  hilo, bandeja, foto, descubrir). Excluir un enlace: `data-sin-carga`.
  Playwright `$SP/pw_preload.js`. **HECHO 1-oct-2026 (autorizado):**
  `pg-backend-prd` movido a **us-east4 (Virginia)** (~115 ms a São Paulo,
  más cerca de Lima) y el arreglo pasado a PRD (`prd` = 420be2a).
  **Ronda 3 (30-oct-2026, rama `feat/web-r3-velocidad`): MENOS VIAJES.** (1)
  Medidor por request (`pg.medir_request`, ContextVar): la línea `[perf]` dice
  `sql=N viajes/M ms` y `PERF_SQL=1` lo registra en toda request (`[sql] …`) +
  cabecera `Server-Timing`. (2) **Memoria de lecturas de la request** (solo
  GET/HEAD): `pg.memo_leer(clave, fn)` / `pg.memo_por_clave(prefijo, claves,
  leer)` / `memo_guardar`; se vacía sola con CUALQUIER escritura (`_abrir`) y
  con `datos.invalidar_canchas()`. La usan `datos.cancha`, `canchas_de_dueno`,
  `reservas_de_usuario`, `niveles_de`, `esta_verificado`, `tiene_matriculas`,
  `boleador`, `puntos_de`, `ocupados`/`descuentos`, `canjes_web_de_ref`,
  `puntos_canje_neto`, perfiles (`jugador_liga.perfiles`), agenda/prefs/
  locales/academias del chat y pasarela + medios del club (`RepoPG`). (3)
  **Precargas en UNA consulta** (con respaldo: si fallan, cada función lee
  como antes): `precargar_perfil`, `precargar_canjes_web` +
  `precargar_puntos_canjes` (Mis reservas: eran 2 consultas POR reserva),
  `precargar_dia` (reservas + bloqueos + descuentos), `canchas_por_ids`,
  `jugador_mensajes.precargar_bandeja` (academias, grupos, agenda, prefs y el
  resumen de hilos en un viaje); `puntos_de` en una consulta. (4)
  `pg.conexion(atomica=False)` = una sentencia de escritura sin BEGIN/COMMIT
  (marcar leído/entregados y `guardar_prefs` con `unnest`: antes N+2 viajes).
  (5) Portada: estrellas y academias con la caché corta de canchas
  (`datos._publico`). (6) Culqi (billetera) y Leaflet (portada) ya NO van en
  `<head>`: se piden tras el `load` / al abrir el mapa. Antes → después (100 ms
  por viaje simulados): Mis reservas 92→7 viajes, Perfil 8→2, Billetera 4→2,
  Mensajes 16→4-6, chat 24→7-9, `/mensajes/nuevo` 8→2. Test
  `tests/test_velocidad_viajes.py` (equivalencia contra Postgres real con
  `TEST_DATABASE_URL`). **Regla:** página nueva = contar sus viajes con
  `PERF_SQL=1`; nada de consultas dentro de un `for`.
- **APARTADOS WEB VENCIDOS NO OCUPAN (caso real PRD, 1-oct-2026: las 20:00
  de "Campo deportivo Edu Jr." salían "Ocupado" sin ningún pago; era un
  apartado `web_hold` de 10 min que el cliente abandonó y que solo se borraba
  cuando OTRO cliente intentaba reservar esa cancha):** `datos.ocupados` y
  `ocupados_varias` excluyen (`_SQL_SIN_HOLD_VENCIDO`) las filas `nueva` sin
  pagar con id `web_<ms>` más viejo que `HOLD_SEGUNDOS`; cron de 1 min en
  `main.py::_iniciar_cron_holds_web` → `datos.liberar_holds_vencidos_todos`
  (borra en todas las canchas + devuelve el premio de fidelidad, log
  `[holds]`); APK `ReservasRepo.esHoldWebVencido` las descarta al bajar
  reservas. Test `tests/test_holds_web.py`.
- **CORREOS DE PAGO OBLIGATORIOS (pedido del director, 1-oct-2026: "todo
  pago debe mandar correo al que pagó con el detalle de su recibo y al dueño
  de cancha / academia / boleador a quien va dirigido"):**
  `backend/growth/correos.py`. Enganche ÚNICO en `stores.registrar_pago` →
  `correos.al_pago(p)` (solo encola; app y web pasan por la misma
  contabilidad): `liquidacion_online|full` → reserva, `matricula_online` →
  matrícula/cuotas/débito automático, `venta_producto` → marketplace y bonos,
  `recarga`, `suscripcion_pro`, `suscripcion`, `venta_bodega` (+ `<ref>_deb`
  del cliente), `inscripcion_torneo[_ingreso]`, `aporte_equipo`,
  `liquidacion_boleador`; más `encolar("boleo_solicitud")` en
  `boleadores.crear_solicitud` ("Te contrataron"). Comisiones, bonos,
  cupones, devoluciones y rechazados NO mandan correo. Reserva y matrícula
  esperan 40 s (el APK liquida turno por turno; la web escribe la orden
  después) y arman UN correo por grupo (`grupo_reserva_id`) / por N.º de
  operación (base del `chr_…#k`, `datos.matriculas_por_operacion`) con datos
  REALES: turnos, extras (boleador "por confirmar"), cargo por servicio,
  "Pagaste hoy" (= fila del cargo `cobro_web|reserva|academia|cobro` si
  existe), "Por pagar en la cancha" (seña), N.º de operación, botón al
  comprobante; al que recibe: precio, comisión Pichangol y "Recibes" (=
  `_liquidacion_dict`). Bandeja `stores.correos` + eventos
  `stores.correos_eventos` en el SNAPSHOT (clave única por destinatario
  `reserva:<grupo>:cliente|dueno` → nunca se repite; reintentos 1 min → 6 h,
  `fallo` al 6.º, `vencido` a las 48 h; el HTML se borra al enviarse). Hilo
  `pcg-correos` (cada 5 s, `main.py::_iniciar_correos`, no corre en pytest).
  Proveedor: **Resend** (`RESEND_API_KEY`, HTTP con `Idempotency-Key`) o
  **SMTP** (`SMTP_HOST`, `SMTP_PORT` 587/465, `SMTP_USUARIO`, `SMTP_CLAVE`);
  `CORREO_REMITENTE` (default "Pichangol <no-reply@pichangol.app>"),
  `CORREO_RESPONDER_A` (default = correo de la empresa de la torre). Sin
  proveedor → estado `sin_proveedor` (nada se rompe). Corte de emergencia:
  `stores.config[correos_activo]="0"`. Torre → Comunicación → **"✉️ Correos
  de pago"** (`GET /admin/api/correos`, `POST …/prueba {para}`, `POST
  …/{id}/reintentar`). Plantilla tabla + estilos en línea (Gmail/Outlook),
  pie con razón social/RUC de `empresa.datos()`, "constancia, no comprobante
  electrónico". Privacidad declara el proveedor de correo. Test
  `tests/test_correos.py`. **Trampa (1-oct-2026):** Cloudflare delante de `api.resend.com` responde 403 «error code: 1010» al User-Agent por defecto de `urllib` → `_enviar_resend` manda `User-Agent: Pichangol-Backend/1.0`. **HECHO 1-oct-2026:** dominio `pichangol.app` verificado en
  Resend, `RESEND_API_KEY` en `pg-backend` y `pg-backend-prd`, correo de
  prueba recibido en QAS; remitente `no-reply@pichangol.app` (PRD = 509158f).
- **UNIRSE A UN EQUIPO CON EL FIXTURE YA PUBLICADO + CÓDIGO PARA EQUIPOS
  VIEJOS (pedido del director, 26-sep-2026: "me quiero inscribir al
  Kinder-01" con el torneo "En juego"):** (1) el fixture generado NO cierra el
  PLANTEL: `Campeonato.plantelAbierto` (app) = `campeonatos_logica.
  plantel_abierto` (web) = fútbol ∧ !cerrado ∧ inscripcionAbierta ∧
  !terminado. **La fecha "Cierre de inscripciones" (`inscripcionHasta`)
  TAMPOCO cierra el plantel** (2.ª queja, 26-sep-2026: "no puedo
  inscribirme a un equipo" con el cierre ya vencido y el fixture
  auto-sorteado por `autoSortearVencidos`): esa fecha es para sortear
  (cuántos equipos hay); los suplentes entran hasta que el torneo termine o
  el organizador lo cierre. El modal del equipo DICE por qué no se puede
  unir (`motivoPlantelCerrado`: organizador con la misma cuenta / cerrado /
  plantel lleno / sin código) en vez de esconder el botón. **CIERRE DE
  INSCRIPCIONES = DÍA + HORA (pedido del director, 26-sep-2026: "si es
  relámpago debe indicarme una hora"):** `inscripcionHasta` guarda la hora;
  el asistente del app (`_elegirCierre`: date picker → time picker) y el web
  (`#cierre` + `#cierreHora`, body `cierreHora`) la piden. En RELÁMPAGO es
  OBLIGATORIA y el día no puede pasar del día del torneo (error en el paso
  3 / snack en el app); en torneos de varios días es opcional (sin hora =
  00:00 de ese día, como antes). La hora se muestra en la ficha del app
  (`_fmtDiaHora`), en el detalle web (`_fecha_hora_corta`) y en la
  publicidad de WhatsApp ("Inscripciones hasta el 7 mar · 09:30"). Test
  `test_relampago_exige_hora_de_cierre_de_inscripciones`. Un suplente se une (y pone su parte del pozo) por
  código, por enlace del capitán o TOCANDO EL EQUIPO en la lista de la ficha
  (modal del equipo → "Unirme · pones S/ X"); la página pública `/c/{id}?
  equipo=` sigue mostrando "Te invitaron al equipo" con fixture. Lo que SÍ se
  cierra con el fixture: crear equipos nuevos e inscripción individual
  (`puedeInscribirse`). `_confirmarYUnirme` valida `plantelAbierto` ANTES de
  cobrar (nunca se debita sin poder unirse). (2) Fútbol: TODO participante es
  un equipo con CÓDIGO. Los creados por el organizador antes del build 1380
  (p. ej. "Kinder 01") no tenían código ni eran `esEquipo`/`es_equipo` → nadie
  podía unirse. `AppState.completarCodigosEquipos` (el ORGANIZADOR al abrir la
  ficha, post-frame) y `L.completar_codigos` (al abrir el detalle web) les
  asignan uno único y guardan; el organizador ve el código/compartir en el
  modal del equipo (antes solo el capitán). (3) "Unirme a un campeonato"
  acepta también el CÓDIGO DE EQUIPO: `CampeonatosRepo.porCodigoEquipo`
  (jsonb `data->participantes cs [{"codigo":…}]`, como String: postgrest-dart
  codifica una List con llaves de array) → abre la ficha y dispara
  `unirseConEnlace`. Tests `test_enlace_del_equipo_sigue_valiendo_con_el_
  fixture_publicado`, `test_equipos_viejos_sin_codigo_reciben_enlace_al_abrir_
  el_detalle`. **ENTRADA DEL JUGADOR (queja del director, 26-sep-2026:
  "tengo el código pero solo me sale Organizar"):** "Unirme a un campeonato"
  (`UnirseCampeonato.mostrar`) solo vivía en "Liga de tenis Pichangol" (Perfil,
  solo con `usaCircuito`) y en la pantalla de campeonatos de una academia.
  Ahora `MisCampeonatosScreen` es de AMBOS roles: ícono QR en la barra,
  tarjeta "Unirme a un campeonato" arriba, sección "Donde participo"
  (`AppState.campeonatosDondeParticipo`: inscrito / capitán / en un plantel,
  sin organizar; tarjeta con rol "En Kinder 01") y "Organizo"; el vacío
  ofrece "Tengo un código · Unirme" además de Organizar. Perfil tiene el ítem
  "Campeonatos" → esa pantalla para cualquier jugador (fútbol incluido).
  **WEB igual (captura del director, 26-sep-2026: "acá también debería
  ingresar el código y ver el campeonato, como en el app"):** en
  `/anfitrion/campeonatos` la caja "¿Te compartieron un código?" (`_caja_
  codigo`) → `GET /anfitrion/campeonatos/unirme?codigo=` →
  `datos.campeonato_por_codigo` (código del TORNEO `data->>'codigo'` o de un
  EQUIPO por contención jsonb en `participantes`) → 303 a la página pública
  `/c/{id}` (con `?equipo=COD` si era de equipo: ahí "Unirme al equipo
  aquí" —web, con saldo— o en la app); inexistente → `?no_encontrado=1` con
  aviso. Sección "Donde participo" (`datos.campeonatos_donde_participa`:
  prefiltro `data::text LIKE %email%` + `participa_en`; tarjeta con rol
  `_rol_en` → `/torneo/{id}`) y "Organizo". El vacío dice "Aún no tienes
  campeonatos". Test `test_web_unirme_con_codigo_y_donde_participo`.
- **INSCRIPCIÓN A CAMPEONATOS EN LA WEB (1-oct-2026, pedido del director:
  "en un campeonato el jugador debe poder hacer en la web todo lo que hace en
  el app, pagando de su saldo"):** `web/jugador_campeonatos.py`. `GET
  /torneo/{id}[?equipo=COD]` (sin sesión → `/entrar?volver=`) = panel del
  jugador de `campeonato_detalle_screen`: chips del torneo, "Tu saldo",
  "Ya estás inscrito", inscripción INDIVIDUAL (Yo / Mi hijo(a) con nombre,
  edad opcional, WhatsApp y consentimiento; "Inscribir a otro hijo(a)") y en
  FÚTBOL crear mi equipo (pagando primero mi parte), unirme por código, por
  el enlace del capitán o tocando el equipo (pozo lleno = gratis), y
  "Completar S/ X" para los del plantel; cada equipo muestra pozo, plantel
  con "pagó / sin pagar" y el MOTIVO si no se puede unir
  (`L.motivo_plantel_cerrado`, organizador, lleno, sin código). JSON con
  sesión: `POST /web/torneo/{id}/inscribir` (→ `pagos.router.
  post_torneo_inscribir`, los MISMOS pagos `inscripcion_torneo` +
  `inscripcion_torneo_ingreso` por recibir del APK; pasa `moneda` si el
  modelo la tiene), `/equipo/crear`, `/equipo/unirme {codigo|equipo_id}`,
  `/equipo/{eid}/completar` (→ `pozos.aportar`, mismo pozo/comisión/
  liquidación que `/pagos/torneo/equipo/*`), `/documento {para: yo|hijo,
  numero, nacimiento}` (`exigeDni`: PE/EC contra el registro —yo con
  `post_verificar_dni` + queda verificado; hijo solo consulta—, BO CI + fecha;
  valida la edad de la categoría con los textos del app y devuelve un token
  firmado de 30 min; "yo" ya verificado pasa directo, como
  `jugadorVerificado`). Reglas espejo en `campeonatos_logica`
  (`puede_inscribirse`, `aporte_siguiente`, `pozo_completo`,
  `agregar_inscripcion`, `crear_equipo`, `unir_al_plantel`,
  `registrar_aporte` = mismo JSON que `AppState`). Se valida TODO antes de
  cobrar; la billetera debe estar en la moneda del torneo
  (`moneda_billetera`, 409 `moneda_distinta`); sin saldo → 402 `falta_saldo`
  → modal "Recargar saldo" (`/mi-billetera#recargar`). **Concurrencia:**
  `datos.mutar_campeonato` (`SELECT … FOR UPDATE` + UPDATE en la misma
  transacción) + candado por correo; si el JSON no se guarda tras mover
  plata, se compensa (`pozos.revertir_aporte`, anular pagos de la
  inscripción y devolver al saldo). Push "Nuevo jugador en tu equipo ⚽" al
  capitán. La página pública `/c/{id}` lleva "Inscribirme aquí" / "Unirme
  al equipo aquí" (→ `/torneo/…`) como botón principal y la app como
  secundario. Test `tests/test_web_campeonato_inscripcion.py`.
- **PAGO FAMILIAR EN ACADEMIAS (pedido del director, 26-sep-2026: "yo pago
  la academia de tenis de mi esposa, de mis hijos y mi propia mensualidad,
  hago un solo pago por ellos"; "Sí, familiar, implementa los tres puntos"):**
  (1) **"Para otra persona"** = otro ADULTO de la familia (esposa, pareja,
  hermano) que el titular matricula y paga: `Alumno.parentesco`
  (`'' | 'hijo' | 'familiar'`, JSON `parentesco`) + `Alumno.emailAlumno`
  (correo propio OPCIONAL: con él la persona ve sus clases y pagos en SU
  app; `Alumno.administradaPor(correo)`, `AppState.misMatriculas` y
  `MatriculasRepo.deAlumno` con `.or('email.eq.x,data->>emailAlumno.eq.x')`;
  el comprobante web también lo ve). Sin apoderado ni foto del titular
  (`fotoUrl` solo si el alumno ES el titular). Tercer chip en la hoja de
  matrícula del app (`_HojaDatosAlumno`, `_quien`) y de la web
  (`data-quien='familiar'`, `#emailPersonaBox`; body `quien` +
  `email_persona`; `es_hijo` sigue valiendo para clientes viejos). (2)
  **"Mi familia · un solo pago"** (`mis_clases_screen._MiFamilia`): cuando
  hay cuotas pendientes de 2+ personas que pago yo (misma moneda), una
  tarjeta arriba las agrupa por persona con casillas y UN solo
  `PagoTarjeta.cobrar`; luego `PagosService.registrarMatricula` POR
  ACADEMIA (cada una congela su comisión y recibe su neto) y todas las
  cuotas quedan con el mismo `operacionId` (`_pagarFamilia`). (3)
  **Descuento familiar AUTOMÁTICO por orden:** `Academia.descuentoFamiliar`
  (bool, default true; chips "Toda la familia / Solo hijos" en el editor
  del app y de la web) decide quién cuenta; `Academia.ordenFamiliarPara(
  alumnos, emailPagador, parentescoNuevo:)` = `web/academia.py::
  orden_familiar(a, previas, parentesco)` (ESPEJO) cuenta las matrículas
  que YA paga esa cuenta en la academia (`datos.matriculas_de_pagador`) →
  1.º sin descuento, 2.º `descuentoHermano2`, 3.º+ `descuentoHermano3`
  (`dto_familiar_pct`); en "Solo hijos" solo cuentan los hijos y solo
  descuenta un hijo. Aditivo al prepago (`_pctTotal` / `_total(...,
  dto_fam)`), también en mes a mes y en el débito automático (la cuota se
  guarda con el precio descontado y el concepto lleva " (−10% familiar)";
  `ordenHermano` guarda el orden; web `pagoWeb.dtoFamiliar`). El orden lo
  calcula SIEMPRE el servidor en `/web/matricular`; el JS lo pide en
  `GET /web/academia/{id}/descuento-familiar` (`C.dtoFam[quien]`) al
  iniciar sesión. Alumnos del anfitrión web muestra "Familiar · paga
  <correo>" y "N.º de la familia". Etiquetas del tarifario: "2.º de la
  familia −10 %" (o "hermano" si es solo hijos). Test
  `test_matricula_familiar_un_pagador_varias_personas`.
- **CARRITO DE MATRÍCULA (pedido del director, 26-sep-2026: "quiero
  matricularme con mi esposa en bola verde, mi hijo en bola naranja y yo
  pago todo" → "Si haz ese carrito"):** en la ficha de la academia (app y
  web) se agregan VARIAS personas de la familia, cada una con su programa,
  sede, quién es (yo / hijo / familiar) y forma de pago (mes a mes o
  adelantado × cantidad), se ve el total con los descuentos y se PAGA UNA
  SOLA VEZ. **Descuento familiar EN SECUENCIA:** la 1.ª del carrito sigue a
  las matrículas que YA paga esa cuenta, la 2.ª cuenta también a la 1.ª, etc.
  (1.º completo, 2.º −H2, 3.º+ −H3, respetando `descuentoFamiliar`); si se
  quita a alguien las siguientes se reacomodan. Lo calcula SIEMPRE el
  servidor en la web; el navegador/app solo lo muestran. **Web**
  (`web/academia.py`): paso 5 "¿Matriculas a más personas?" + botón
  "➕ Guardar a esta persona y agregar otra" (`#btnAgregar`; el formulario
  se vacía para la siguiente, "Para mí" queda deshabilitado si ya va el
  titular), el resumen lista `.cart-it` por persona con ✕ y "Persona N (en
  edición)", botón "Pagar S/ X · N personas"; `cfg.fam` (`_fam_base`:
  previas, previasHijos, familiar, h2, h3; también en
  `/web/academia/{id}/descuento-familiar`) para el orden en secuencia en el
  JS (`ordenPara`). `POST /web/matricular-varios {academia_id, token, medio,
  personas:[PersonaReq…]}` (máx. 8) → `_preparar_personas` (valida TODO
  antes de cobrar, error con `persona` = índice y prefijo "Persona N:",
  nombre repetido → `repetida`) → `_cobrar_y_matricular`: UN
  `culqi.crear_cargo` por la suma ("Matrícula X · N personas"), una fila
  por persona (`_fila_matricula`, ids `al_<µs+k>`, mismo `operacionId`),
  `post_matricula` UNA vez por el total (comisión sobre lo cobrado),
  `registrar_pago(cobro_web, concepto matricula:<id1>,<id2>…)`,
  suscripción mes a mes por persona y UN push al dueño ("N alumnos nuevos
  🎓"). `/web/matricular` (una persona) ahora pasa por el mismo camino.
  Comprobante familiar `GET /academia/{id}/matriculas?ids=a,b,c` (solo el
  pagador; un familiar con correo propio ve solo el suyo). **Un `tkn_` de
  Culqi se usa una vez:** `SuscripcionAlumnoReq.reusar_tarjeta_de` (alumno
  de la 1.ª suscripción, misma cuenta) hace que la 2.ª persona mes a mes
  reuse la `crd_` guardada en vez de gastar el token otra vez (app:
  `crearSuscripcionAlumno(reusarTarjetaDe:)`, se esperan en orden). **App**
  (`academia_detalle_screen.dart`): `_CarritoMatricula` (ChangeNotifier en
  `_PlanesSectionState`), la hoja `_HojaDatosAlumno(carrito:)` muestra "Ya
  llevas N personas (S/ X)", calcula el orden con `_pseudoAlumnos` del
  carrito, botón secundario "Agregar otra persona (pago después, todo
  junto)" (`_DatosMatricula.agregarOtra`) y primario "Pagar todo · S/ X · N
  personas"; `_CarritoCard` bajo los planes (filas con ✕, total, "Pagar
  todo"); `_pagarMatriculas` = UN `PagoTarjeta.cobrar`, `registrarMatricula`
  una vez por el total, `appState.matricular` por persona con el mismo
  `operacionId` (`_recalcularCarrito` + `_totalMatricula`, espejo de
  `_total` web). Test `test_carrito_de_matricula_familiar_un_solo_pago`.
- **FICHA DE RESERVA (sep-2026, pedidos del director):** "Cómo llegar" abre
  el mapa DENTRO de la ficha (Leaflet + OpenStreetMap en `#mapaFicha`, con
  enlaces "Abrir en Google Maps" e "Indicaciones paso a paso" debajo), no en
  otra pestaña. Los turnos van ORDENADOS por franja (🌅 Mañana <12 · ☀️ Tarde
  12-18 · 🌙 Noche + madrugada del día siguiente) en tarjetas `.slot` con
  hora, fin, PRECIO del turno y etiqueta "⚡ hora feliz" / "−N % promo";
  ocupado = gris tachado; seleccionado = azul noche; nota "El precio varía
  según la hora: desde … hasta …" cuando hay diferencias.
- **BOLEADORES / SPARRING (módulo nuevo, pedido del director 28-sep-2026:
  "personas que quieran bolear se inscriben como boleadores, ponen cuánto
  cobran y en qué canchas atienden; el que alquila la cancha lo selecciona
  como servicio extra; PCG le cobra S/ 2 al boleador"; decisiones: el
  boleador RECIBE NOTIFICACIÓN Y ACEPTA —puede estar ocupado— y las
  categorías son las de la Liga Pichangol 5P · 5A · 5B · 4ta · 3ra · 2da ·
  1ra; diseño en `docs/diseno-boleadores.md`):** `backend/growth/boleadores.py`
  (router `/boleadores/*`) + tablas `pichangol_boleadores` (email, deporte
  tenis|padel, categoría, tarifa por turno, moneda, activo, `data` = slug,
  nombre, foto, celular, canchas, disponibilidad {dias, desde, hasta},
  etiquetas, stats) y `pichangol_boleador_solicitudes` (una por reserva:
  boleador, cliente, `reserva_ref` = grupo o id, ids, cancha/club, fecha,
  franja, turnos, `monto_centimos`, `comision_centimos`, estado `pendiente →
  aceptada | rechazada | vencida | cancelada | cancelada_boleador`, canal
  app|web, `charge_id`, `vence_en`) + columna `pichangol_canchas.
  permite_boleadores` (SQL `docs/piloto/supabase_boleadores.sql`, corrido en
  QAS y PRD el 28-sep-2026). **Dinero:** el cliente paga TODO en línea (cancha
  + boleador + cargo por servicio sobre la suma); solo con pago en línea
  (nunca seña ni efectivo: sin el cobro no hay cómo garantizarle al
  boleador). Comisión FIJA por turno **S/ 2 · \$ 0.50 · Bs 3**
  (`boleador_comision_<ISO>` en `stores.config` / `PaisConfig.
  comisionBoleador`); al ACEPTAR nace `liquidacion_boleador` (`culqi_charge_id
  = bol:<sol_id>`, comisión congelada, `disponible_en` = fin del turno; entra
  en la MISMA cola de liquidaciones y en "Por recibir" de la billetera; el
  lote BCP salta las no liberadas) y el dueño liquida SOLO el precio de la
  cancha (`/web/pagar` resta la línea; en el APK la liquidación ya era solo
  `precioHoraEfectivo`). Si el boleador RECHAZA, no responde en
  `boleador_aceptar_horas` (2; cron `_iniciar_cron_boleadores` cada 5 min →
  `vencer_pendientes`) o CANCELA un boleo aceptado → devolución PARCIAL al
  cliente (tarifa + su parte del cargo) por `culqi.reembolsar`; si falla o el
  pago fue en el app sin cargo ligado → `manual` en `stores.cancelaciones_web`
  con `boleador: true` (torre → Cancelaciones web). Cancelar la RESERVA
  (`_cancelar_reserva`) cancela también el boleo (`cancelar_por_reserva`).
  2 cancelaciones del boleador en 90 días → perfil pausado
  (`registrar_falta`). Identidad VERIFICADA obligatoria para registrarse
  (`datos.esta_verificado`). Nombre por país: "Boleador" (PE) / "Sparring"
  (BO, EC) (`nombre_por_pais` / `PaisConfig.nombreBoleador`). Endpoints:
  `GET /boleadores/config?pais`, `GET /boleadores/disponibles?cancha_id&fecha
  &hora&turnos&deporte` (públicos, sin correos; `disponibles()` = activo ∧
  local marcado ∧ día/franja ∧ sin cruce con otro boleo ∧ local que lo
  permite), `GET/POST /boleadores/perfil[/{email}]`, `/perfil/activo`, `POST
  /boleadores/solicitar` (APK tras pagar; idempotente por reserva), `GET
  /boleadores/solicitudes?email` (como boleador y como cliente, con
  `estado_visible` y `neto_centimos`), `POST /solicitudes/{id}/aceptar|
  rechazar|cancelar` (X-App-Key). Pushes tipo `boleador` ("Te contrataron
  🎾" al boleador; "Esperando…", "Boleador confirmado ✅", "Sin boleador esta
  vez 😕" al cliente). **Web:** ficha `/reservar/{id}` (tenis/pádel, local que
  permite, módulo activo) muestra "🎾 ¿Quieres un boleador?" con tarjetas
  (`.bol-card`: foto/inicial, categoría, etiquetas, precio por turno) que el
  JS carga por fecha+turno (`cargarBoleadores`), la línea entra al resumen y
  a `pcgResumenPago`; `/web/asegurar` recibe `boleador` (slug), valida
  disponibilidad y guarda la línea `{clave: boleador, precio total, unitario,
  cantidad, nombre "Boleador · X", emoji 🎾, tipo turno, boleador: slug,
  estado}` en `extras`; `/web/pagar` crea la solicitud; el comprobante muestra
  el estado. Modo anfitrión → **"🎾 Soy boleador"** (`web/anfitrion_
  boleadores.py`, `/anfitrion/boleador`): candado de verificación, pendientes
  con "✅ Aceptar · ganas S/ 18 / No puedo", confirmados con cancelar, perfil
  por SELECCIÓN (deporte, categoría, tarifa con chips + otro monto, locales
  verificados por deporte `/anfitrion/boleador/locales`, días, desde/hasta,
  etiquetas, celular, recibir solicitudes) e historial. **APK:**
  `lib/models/boleador.dart` (`BoleadorConfig`, `BoleadorPublico.linea(turnos)`
  = misma línea que el backend, `SolicitudBoleo`, `PerfilBoleador`,
  `Boleadores` = caché device-first en SharedPreferences + OUTBOX
  `boleador_solicitar_pend` que `flushContabilidad` reintenta: el cliente ya
  pagó, la solicitud no se pierde), `PagosService.boleador*`, Perfil → "Ser
  boleador / Soy boleador" con badge de pendientes (`boleador_screen.dart`,
  mismo formulario que la web; exige `jugadorVerificado` → Verificar
  identidad), `club_detalle._ResumenReserva` (sección con `_TarjetaBoleador`
  solo en tenis/pádel con pago en línea; con boleador elegido se esconden
  seña y efectivo con aviso; `ResumenResultado.boleador`; tras `agregar
  ReservasJugadorMulti` OK → `Boleadores.solicitar` con los ids asegurados,
  `charge_id` y la parte proporcional del cargo), `ServicioExtra.boleador/
  estado` (se conservan en el JSON), pase de Mis reservas con "Boleador · X ·
  S/ 20 · Esperando confirmación" (`Boleadores.deReserva`), push `boleador` →
  `BoleadorScreen` si soy boleador o Mis reservas si soy cliente, billetera
  mapea `liquidacion_boleador` a "por recibir", Editar cancha → chips
  "Boleadores en esta cancha: Permitir / No en mi cancha"
  (`Cancha.permiteBoleadores`, columna bajo el flag de columnas nuevas de
  `CanchasRepo`). Test `tests/test_boleadores.py` (7 tests: registro por
  selección con identidad, disponibles por local/franja/cruces, contratar
  en la web + aceptar + liquidación con comisión fija, rechazo/vencimiento
  con devolución parcial, cancelaciones con faltas, solicitar desde el APK,
  comisión por moneda). Backlog (fase 2): reseñas del boleador, elegir otro
  tras un rechazo, "no vino", pane en la torre, radio por zona.
- **FIDELIDAD DEL LOCAL = "cada N reservas, una hora gratis o un descuento"
  (pedido del director, 28-sep-2026: "de manera configurable, cada vez que el
  usuario alquile o reserve una cancha hasta determinado número de veces se le
  da una hora gratis o de descuento según lo que haya configurado el
  dueño"):** tarjeta tipo "sello de café" POR LOCAL, app y web.
  `backend/growth/fidelidad.py` (router `/fidelidad/*`) + columna
  `pichangol_canchas.fidelidad` jsonb `{activa, meta, premio: hora_gratis|
  descuento, descuentoPct, ventanaDias (0 = sin límite), aplica: todas|online}`
  (igual en TODAS las canchas del local, como los extras de ámbito local) +
  tabla `pichangol_fidelidad_canjes` (email, `local_key` = "dueño|club",
  reserva_ref, reserva_ids, tipo, descuento, estado `reservado → usado |
  devuelto`, `reservas_contadas`); SQL `docs/piloto/supabase_fidelidad.sql`
  (aplicado en PCG-PRD el 28-sep-2026; en QAS lo corre el director).
  `datos.py` lee la columna solo si
  existe (`col_fidelidad_disponible`, `_sel_cancha()`); `COLS_EDITABLES` la
  incluye. **Conteo** (`fidelidad.estado`): reservas PAGADAS del correo en
  cualquier cancha del local (`datos.reservas_pagadas_en`, sin canceladas /
  no-show / holds; una reserva multi-hora = 1), dentro de la ventana por
  `fecha`, con `aplica=online` solo medios en línea; se descuentan las que ya
  están en un canje vigente (`reservas_contadas` + la premiada) → sin
  contador aparte y el ciclo vuelve a cero solo. Las reservas MANUALES del
  dueño no cuentan. **Premio** (`descuento_para`, espejo en
  `FidelidadConfig.descuentoPara`): hora gratis = el turno MÁS BARATO del
  bloque a 0; descuento = % por turno. Lo asume el LOCAL: la fila de la
  reserva guarda el precio ya descontado y la liquidación al dueño va por
  ese precio (comisión sobre lo descontado); total 0 (hora gratis sin
  extras) = sin Culqi, sin cargo por servicio, sin liquidación, `medio_pago
  = fidelidad`. **Canje**: `reservar_canje` aparta el premio para una
  reserva (hold, `reservado`; caduca a los 15 min si no se paga) → `confirmar
  _canje` al pagar (`usado`) → `revertir_canje` al cancelar la reserva, al
  liberar el hold o si Culqi rechaza (`devuelto`, el jugador lo recupera).
  Endpoints APK (X-App-Key): `GET /fidelidad/estado?email&cancha_id`, `POST
  /fidelidad/canje/reservar {email, cancha_id, reserva_ref, reserva_ids,
  descuento, confirmar}` (idempotente por ref; `confirmar=true` lo usa
  directo, para efectivo), `/canje/confirmar`, `/canje/revertir`, `GET
  /fidelidad/catalogo`. **Web:** ficha con `#fidBox` (sellos ✓, "3 de 5 ·
  te faltan 2" o "¡Tienes una hora gratis!" + casilla "Usar mi premio";
  `GET /web/fidelidad?cancha_id` con sesión), línea "🎁 Hora gratis ·
  fidelidad −S/ 60" en el resumen, `/web/asegurar` recibe `fidelidad: true`
  (recalcula y aparta; `sin_premio` si no lo tiene; responde `fidelidad`,
  `sin_pago`), `/web/pagar` con `total 0` confirma SIN Culqi (`token ''`,
  `medio fidelidad`; botón "Reservar gratis 🎁" y modal "Confirmar reserva
  gratis 🎁"), comprobante con "🎁 Premio de fidelidad · ya descontado";
  `_cancelar_reserva` y `/web/liberar` devuelven el premio. Modo anfitrión →
  Editar local → sección "🎁 Tarjeta de fidelidad" (chips `fid_*` de
  selección única: activar, cada cuántas, premio, %, ventana, qué cuentan;
  `_fid.validar` en `_guardar_edicion_local`, se escribe en todas las
  hermanas). **APK:** `lib/models/fidelidad.dart` (`FidelidadConfig.de(
  cancha.fidelidad)`, `EstadoFidelidad`, `Fidelidad.estado/reservarCanje/
  confirmar/revertir`), `Cancha.fidelidad` (columna bajo el flag de columnas
  nuevas de `CanchasRepo`; `_sincronizarConfigLocalDesdeNube` la trae),
  ficha `club_detalle` con `_TarjetaFidelidad` (sellos + progreso, se carga
  con `_cargarFidelidad` al abrir), `_ResumenReserva` con el interruptor
  "Usar mi premio" (no con seña; excluye el canje de puntos), línea de
  descuento y botón "Reservar gratis con mi premio 🎁" cuando queda en 0;
  `_reservar`: con bloque asegurado aparta el premio ANTES de cobrar (si ya
  no está → libera y avisa), pago 0 → sin `PagoTarjeta`, `medioPago
  'fidelidad'`; `agregarReservasJugadorMulti(descuentos: {hora: soles})` →
  `agregarReservaJugador(descuento:)` guarda el precio descontado y liquida
  sobre él; confirma el canje al terminar (efectivo: `confirmar: true` sobre
  la reserva creada) y `cancelarReserva` lo revierte. Editar cancha →
  sección "🎁 Tarjeta de fidelidad del local" (chips) →
  `AppState.actualizarFidelidadLocal` copia la config a las hermanas. Pase
  de Mis reservas: "gratis · premio de fidelidad 🎁". NO aplica en
  `cancha_detalle_screen` (flujo de una hora del asistente) ni con seña.
  Tests `tests/test_fidelidad.py` (config/descuentos, progreso por local +
  hora gratis sin pasarela + ciclo + editor, descuento % con liquidación
  descontada y devolución al cancelar, hold/pago rechazado devuelven el
  premio + endpoints del APK).
- **ABRIR EN LA APP DESDE EL NAVEGADOR DEL CELULAR (pedido del director,
  28-sep-2026: "si estoy en la web de un celular y el usuario tiene instalado
  el PCG, que lo lleve inmediatamente al app; si no lo tiene, que siga en el
  browser; que se detecte si está en un celular o no"):** `ui.JS_ABRIR_APP`
  (concatenado a `JS_NAV` → TODAS las páginas del shell; la página del
  campeonato `/c/{id}` lo incluye aparte vía `campeonato_web._js_abrir_app`).
  Solo en ANDROID con navegador real (no en el WebView del propio APK ni en
  iPhone, que no tiene app: ahí la web sigue igual; escritorio sin cambios) y
  solo en las rutas que la app sabe abrir (`RUTAS`: `/`, `/canchas`,
  `/reservar/`, `/reserva/`, `/academia/`, `/l/`, `/mis-reservas`, `/c/`,
  `/anfitrion`; `/admin`, `/legal`, `/lugar`, `/entrar` se quedan en la web).
  (1) Al terminar de cargar la página (evento `load`; hacerlo antes CORTA la
  carga del documento) intenta UNA vez por pestaña `intent://<host><ruta>
  #Intent;scheme=pichangol;package=pe.ebim.pichangol;S.browser_fallback_url=
  <misma URL>?web=1;end`: con la app instalada Android la abre en esa misma
  pantalla; sin app, Chrome vuelve a la MISMA página con `?web=1` → la web
  guarda `localStorage pcg_sin_app` 7 días (no insiste, sin banner) y limpia
  el parámetro con `replaceState`. Chrome puede bloquear un intent sin gesto
  del usuario, por eso (2) banner "Abrir en la app Pichangol" arriba de la
  página (`#abrirApp`, logo + botón Abrir = `pcgAbrirApp()` + ✕ que lo
  esconde 7 días, `pcg_app_banner_off`; oculto en ≥901 px). (3) **App Links
  verificados**: `tool/configure_platforms.py` declara en el manifest, para
  `www.pichangol.app`, `pichangol.app` y `pg.ebim.pe`, `path` exacto `/` y
  `/canchas` + `pathPrefix` de las mismas rutas (antes solo `/c/`), así un
  enlace tocado en WhatsApp abre la app SIN pasar por el navegador
  (las SHA-256 de Play ya están en `ANDROID_CERT_SHA256` desde el
  29-sep-2026). (4) **APK** `EnlacesService` (`rutaWebDe(uri)`: https → path;
  `pichangol://c/ID` → `/c/ID`; `pichangol://www.pichangol.app/...` → path)
  enruta `/c/{id}[?equipo=]` → ficha del campeonato (como antes),
  `/reservar/{canchaId}` → `ClubDetalleScreen` del LOCAL con esa cancha
  seleccionada (baja `cargarCanchasRemotas` si aún no está), `/reserva/` y
  `/mis-reservas` → Mis reservas, `/academia/{id}` y `/l/{id}` →
  `AcademiaDetalleScreen` (baja academias si falta), `/anfitrion…` → Modo
  anfitrión, `/` y `/canchas` → Explorar (nada que empujar). `?fecha=&hora=`
  de la ficha web no se preselecciona en el app (pendiente). Test
  `tests/test_abrir_en_la_app.py` (espejo rutas JS ↔ manifest ↔ Dart);
  Playwright `$SP/pw_app.js` con UA Android / WebView / escritorio. OJO
  Playwright: el Chromium de escritorio no entiende `intent://` y tras el
  intento automático se traga los clics físicos (artefacto del harness, no
  bug): para probar el banner, presembrar `sessionStorage pcg_app_try=1`.
- **PRECIO POR HORA o POR TURNO + FÓRMULA ÚNICA WEB = APP (pedido del
  director, 29-sep-2026: "debo tener la opción de cobrar 15 soles la hora o
  15 por 1.5 h"; "todo el funcionamiento de la web y app debe estar alineado
  e igual"):** columna `pichangol_canchas.precio_turno` (SQL
  `docs/piloto/supabase_precio_turno.sql`; NULL/0 = por hora). El dueño elige
  "¿Cómo cobras? Por hora | Por turno" (web `anfitrion._bloque_precio` +
  `JS_PRECIO` en Editar cancha, Pon tu cancha y Agregar cancha; APK
  `widgets/selector_precio.dart::SelectorPrecioCancha` en editar/registrar/
  agregar) con vista previa "Cada turno de 1 h 30 cuesta S/ 15.00". Por
  turno se guarda `precio_turno` Y en `precio_hora` el EQUIVALENTE (turno ×
  60 / duración, `horarios.precio_hora_equivalente` =
  `Cancha.precioHoraEquivalente`) para que APKs viejos cobren igual; el
  filtro de precios del explorador sigue comparando por hora. **Fórmula
  ÚNICA del turno** (`horarios.precio_turno_de` / `precio_slot` en la web =
  `AppState.precioSlotEfectivo` → `Cancha.precioTurnoEn` en el APK): base =
  precio por turno o hora × duración; UN descuento: el puntual del turno
  (`pichangol_descuentos_slot`) MANDA sobre la hora feliz (antes la web los
  acumulaba y el app no); redondeo .50 hacia ARRIBA en ambos
  (`horarios.redondear_precio`; `round()` de Python redondea al par y la web
  cobraba S/ 22 el turno que el app cobraba S/ 23). Textos: web
  `horarios.precio_publico` ("por turno de 1 h 30" en ficha, JSON-LD, tarjeta
  del explorador si TODAS las canchas del local cobran por turno, Mis
  canchas); APK `Cancha.precioVisible/unidadPrecio/unidadPrecioCorta`,
  `Club.precioVisibleDesde/unidadPrecioCorta` (club_card, mapa, ficha, panel,
  asistente, búsqueda). **Bug de plata arreglado:** en el APK la liquidación
  de una reserva online usaba `precioHoraEfectivo` (UNA hora) como monto
  base → un turno de 90 min liquidaba 2/3 al dueño; ahora va el precio del
  TURNO cobrado (y el reembolso por "ocupado" igual). `cancha_detalle`
  (flujo de una hora), `llenar_cancha` y `reserva_manual` ya no calculan a
  mano. `CanchasRepo` reintenta en 3 niveles (todo → sin `precio_turno` →
  sin columnas nuevas) para que una base sin el SQL no pierda lo demás; la
  web lee/escribe la columna solo si existe (`datos._col_cancha_existe`).
  Test `tests/test_precio_por_turno.py`. **TUS DATOS obligatorios en la
  reserva del APK (misma queja):** la hoja "Resumen de tu reserva"
  (`club_detalle._ResumenReserva`) y el diálogo del flujo de una hora
  (`cancha_detalle`) piden **Nombre y apellido** (prellenado con la cuenta)
  y **Celular** (prellenado con `appState.miCelular`), editables, con la
  MISMA regla que la web (nombre ≥ 3, celular ≥ 8 dígitos); viajan a la
  reserva (`jugador`, `telefono`, también en el bloque asegurado antes de
  cobrar) y el celular queda en el perfil si la cuenta no tenía. La web
  ahora PRELLENA el celular desde `pichangol_perfiles` (misma tabla del APK:
  `datos.celular_de_perfil`, también en la respuesta de `POST /web/sesion`),
  `/web/asegurar` valida el celular en el servidor y lo guarda en el perfil
  si faltaba (`datos.guardar_celular_si_falta`, nunca pisa uno existente).
  `DialogoPichangol` ahora hace scroll (teclado). **Pendiente conocido:**
  `Reserva.precio` es ENTERO en el APK y en la web (heredado): un turno de
  $ 7.50 se cobra $ 8; pasar a céntimos es un refactor aparte.
- **SÍMBOLOS NATIVOS EN EL AAB (advertencia de Play, 29-sep-2026):**
  `configure_platforms.configurar_simbolos_nativos` inyecta `ndk {
  debugSymbolLevel 'SYMBOL_TABLE' }` en el buildType release: los símbolos
  van dentro del bundle y Play deja de advertir "código nativo sin
  símbolos". La advertencia de "archivo de desofuscación" NO aplica
  mientras R8 siga apagado en release (`configurar_r8_release`). Validado
  con el build manual 1449.
- **LENTITUD EN TODO EL SISTEMA (queja del director, 25-sep-2026: "mucho se
  demora para agregar un simple equipo, y lo mismo sucede en todo el
  sistema"). CAUSA RAÍZ:** el middleware de `main.py` corría, DENTRO de cada
  POST/PUT/DELETE y en el event loop, `pg.guardar(stores.to_state())` (abría
  una conexión NUEVA al pooler, TLS ≈ 300-500 ms, y reescribía el snapshot
  entero aunque nada hubiera cambiado) + `pg.guardar_normalizado(stores)`
  (otra conexión nueva y UNA ida y vuelta por CADA fila de saldos/pagos/
  vistas/reclamos, cientos de filas × ~20 ms). Cada guardado del app o de la
  web pagaba segundos y, como bloqueaba el loop, la recarga siguiente también
  esperaba. Además los endpoints `async def` de anfitrión hacían psycopg/
  Storage bloqueantes en el loop. **ARREGLO:** (1) `pg.guardar()` usa el
  pool y solo escribe si la huella blake2b del JSON cambió
  (`_ultimo_hash`; `forzar=True` para saltarlo); (2) `guardar_normalizado`
  es INCREMENTAL: huella por fila (`_norm_huellas`), solo viajan filas
  nuevas/cambiadas y en lote (`executemany`); la primera pasada tras
  arrancar hace el backfill completo; `limpiar_todo()` resetea huellas;
  (3) el middleware ya NO espera: `pg.persistir_en_segundo_plano(stores)`
  marca un `Event` y un hilo único `pcg-persistir` escribe con rebote de
  250 ms (varios POST = una escritura); `@app.on_event("shutdown")` vacía lo
  pendiente antes del SIGTERM de Railway; los retornos de pasarela siguen
  sincrónicos vía `pg.persistir_ahora(stores)` (= `_persistir_ahora` de
  pagos); (4) el middleware imprime `[perf] METHOD ruta tardó N ms` cuando
  una request pasa de 700 ms y `[persistir] …` cuando un guardado pasa de
  400 ms → mirar los logs de Railway antes de adivinar; (5) los endpoints
  JSON de Mis campeonatos son `def` con `Body(None)` (threadpool) y los
  `async def` de `anfitrion.py`/`anfitrion_academia.py`/`anfitrion_tienda.py`
  leen el JSON/bytes en el loop y delegan la lógica a `_nombre(...)` vía
  `run_in_threadpool` (`_leer_json`/`_JSON_INVALIDO` conservan el manejo de
  "Datos inválidos"). **Regla:** ningún handler `async def` hace psycopg,
  Storage ni HTTP bloqueante; y nada se persiste dentro de la request salvo
  los GET de retorno de pasarela. Test `tests/test_persistencia_rapida.py`.
- **Pool de conexiones Postgres (`db/pg.py::conexion()`, sep-2026):** cada
  `_conn()` abría una conexión nueva al pooler de Supabase (TLS ≈ 300-500 ms)
  y la ficha hacía 4-5 seguidas → 2 s de espera. `web/datos.py` usa
  `with pg.conexion() as conn` (hasta 4 conexiones reutilizadas, TTL 4 min,
  commit al salir / rollback+descarte si falló). Los caminos del snapshot
  siguen con `_conn()`.
- **APEX `pichangol.app` → `www` (pedido del director, 1-oct-2026: "la gente
  escribe pichangol.app y no carga"):** el "URL Redirect Record" de Namecheap
  NO sirve: `.app` está en la lista HSTS (el navegador exige HTTPS) y el
  redirector de Namecheap no tiene certificado → la página no carga. Ahora el
  apex es un custom domain de `pg-backend-prd` en Railway (puerto 8080,
  Railway emite el certificado; DNS en Namecheap: **ALIAS `@` →
  `nbizx7zo.up.railway.app`** + TXT `_railway-verify` y SIN el URL Redirect)
  y `main.py::_raiz_a_www` responde 301 (GET/HEAD) / 308 (resto) a
  `https://www.<host><ruta>?<query>` para los hosts de `DOMINIOS_A_WWW`
  (default `pichangol.app`), excepto `/.well-known/` (assetlinks de los App
  Links del apex, sin redirección). Test `tests/test_dominio_raiz.py`.
  **HECHO 1-oct-2026:** ALIAS puesto, Railway: DNS propagado y certificado VALID.

## Estrategia de ambientes (piloto → prod)

**Decisión vigente (jul-2026):** para el **piloto / primeras pruebas con
academias amigas** se usa **UN SOLO ambiente** (el actual: Railway `pg-backend` +
Supabase dev). **DEV y QAS colapsados**; NO se monta un QAS separado todavía
(acelera salir a pruebas). Cuando el piloto esté sólido se monta el PROD real.

- **Piloto (dev/QAS, ahora):** dominio de landings **`https://pg.ebim.pe`** — se
  reserva la marca. Culqi en `sk_test`. Supabase dev.
- **PROD real (fase posterior):** ambiente dedicado — Supabase prod **con
  backups** + Culqi `sk_live` + AAB a Play Store (`pe.ebim.pichangol`). Al
  montarlo se **mueve** el custom domain `www.pichangol.app` de `pg-backend` al
  backend PROD, y el piloto queda con `pg.ebim.pe` / el host `*.up.railway.app`.
  Ahí `LANDING_BASE_URL = https://www.pichangol.app`.
- Por qué reservar `pichangol.app` para PROD: no exponer la marca ni el SEO a
  páginas de prueba, y evitar que enlaces de piloto compartidos bajo el dominio
  de marca se rompan en el corte a PROD (los datos del piloto son desechables).
- Referencia técnica del salto a QAS/PROD dedicado: `docs/entornos-qas-prod.md`
  y `docs/checklist-qas.md`.

## Flujo de PROPIEDAD (clave del producto)

Existir ≠ ser dueño. Un RUC válido **no** basta. Modelo "concierge":

1. **Reclamar/registrar** (`registrar_cancha_screen` / `editar_cancha_screen`):
   crea la cancha local (`verificada=false`, `dueno=email`) y un **reclamo** en el
   backend (`POST /propiedad/reclamo`). El registro **espera** la respuesta y avisa
   si no llegó.
2. **Aprobar (piloto = aprobación directa):** el admin aprueba en el **panel web**
   (`/admin`) o en **"Reclamos (admin)"** dentro de la app. Ambos llaman a
   `aprobar_directo` → la cancha queda **`verificada=True`** al instante (sin
   validación en sitio todavía). El triage clásico NO activa; por eso el botón de
   la app usa `/propiedad/reclamo/{id}/aprobar`.
3. **Sincronizar:** la app consulta `GET /propiedad/reclamo/{cancha_id}` (método
   `PropiedadService.estado` → `AppState.sincronizarPropiedades`) al arrancar, al
   abrir "Mis canchas"/ficha, y con pull-to-refresh. Si el backend la marca
   verificada → quita el cartel "pendiente" y habilita reservas.
4. **Recuperación:** si el reclamo se perdió (p. ej. el backend se reinició), la
   ficha pendiente tiene **"Verificar estado ahora"** (diagnóstico) y **"Reenviar
   solicitud de verificación"**.

**Reglas de visibilidad (`AppState.misCanchas`):** una cancha **verificada** solo
la ve/administra su **dueño** (`dueno==email`). El "legado reclamable" (visible
para que cualquiera reclame) se limita a canchas **sin dueño y NO verificadas**.
Otros usuarios solo ven la cancha en el mapa para **reservar**.

**Borrado durable:** `canchasEliminadas` (tombstones en `SharedPreferences`) — las
canchas eliminadas no reaparecen aunque Supabase las devuelva. Re-registrar/editar
"revive" el id.

**Validación en sitio (fase posterior, ya en el código):** motorizado ingresa
código + GPS; si coincide (≤ `RECLAMO_VALIDACION_GPS_MAX_M`) activa.

**FOTOS PROPIAS OBLIGATORIAS AL RECLAMAR (decisión del director, 2-oct-2026:
"subir fotos propias debe ser una OBLIGACIÓN"):** los términos de Google no
permiten guardar sus fotos; las del dueño quedan para siempre y prueban que el
local existe. Fuente única `backend/growth/propiedad/fotos_reclamo.py`:
mínimo `stores.config["reclamo_fotos_min"]` (default **2**, espejo en
`CONFIG_DEFAULT`; **0 = apagado**), editable en la torre → Aprobación y
operación → **"📷 Fotos propias al reclamar"** (`GET/POST
/admin/api/reclamo-fotos`, 0..8) y público en `GET /config/canal`
(`reclamo_fotos_min`; el APK lo cachea en SharedPreferences
`reclamo_fotos_min`, `AppState.reclamoFotosMin`, respaldo 2). **Foto propia** =
URL pública de NUESTRO Supabase (host de `SUPABASE_URL`), bucket `canchas`, en
la carpeta de ESA cancha: `canchas/<id>/…` o la portada del APK
`canchas/<id>.jpg`; las hermanas `u<ts>_<deporte>` comparten `u<ts>`. NO
cuentan Google/googleusercontent, otro proyecto/bucket, la EVIDENCIA
(`canchas/ev<id>/`) ni otra carpeta (espejo Dart `lib/models/fotos_propias.dart`).
**Candado REAL en el servidor** (los APK viejos no validan al enviar):
`reclamos._gate_fotos` en `aprobar_directo` (solo si activa: marcha blanca),
`activar_admin`, `validar_en_sitio` (con activación automática) y por ende
`APROBAR <código>` por WhatsApp → `faltan_fotos_propias` (con `fotos_propias`,
`minimo`, `faltan`, `mensaje`); lee `datos.fotos_de_canchas` (portada +
galería en `pichangol_canchas`). Sin base configurada (dev/tests) no se exige;
si la base FALLA → `fotos_no_verificables` (no activa a ciegas). La tarjeta del
reclamo en la torre muestra "📷 N fotos propias" con miniaturas
(`reclamos.listar` suma `fotos_propias/fotos_faltan/fotos_urls/fotos_minimo`
con UNA consulta) y, si faltan, aviso ámbar + "Aprobar" deshabilitado. Al
dueño: web `anfitrion.aviso_fotos_reclamo` en `/anfitrion/verificacion/{id}` y
en los avisos de Mis canchas ("Sube N fotos de tu local para que podamos
aprobarlo" → Editar cancha `#sec-fotos` de la cancha DEL RECLAMO); APK
`_PanelPendiente._avisoFotos` en `club_detalle` (botón "Subir fotos" →
Editar cancha). APK: `registrar_cancha_screen` (galería de fotos propias
`_GaleriaFotos` con contador, cámara/galería, hasta 8; el reclamo de una
descubierta ahora tiene un paso "Fotos de tu local" y YA NO guarda las fotos
de Google en la cancha; sube a `canchas/u<ts>/app_<ms>_<i>.jpg` y si no llega
el mínimo a la nube no crea nada) y el reclamo de legado en
`editar_cancha_screen` (cuenta propias + nuevas antes de subir y solo guarda
propias). **Riesgo conocido:** los reclamos que ya estaban en curso sin fotos
no se pueden aprobar hasta que el dueño las suba (o el operador baje el
mínimo a 0). Test `tests/test_fotos_reclamo.py`.
**UBICACIÓN + 3 A 5 FOTOS PARA ENVIAR; AL APROBAR SE BORRAN LAS DE GOOGLE
(decisión del director, 2-oct-2026):** (1) con `exigir_ubicacion_reclamo` (torre
→ "Verificación de ubicación al reclamar") un reclamo NUEVO no se crea sin el GPS
del dispositivo a ≤ `RECLAMO_UBICACION_MAX_M` (150 m) del punto
(`reclamos.validar_ubicacion_envio` en `crear_reclamo` → `ubicacion_requerida` /
`ubicacion_lejos` con `mensaje`; los reenvíos del mismo dueño con reclamo vivo no
se bloquean); la web lo valida en `_validar_registro` y el JS pide la ubicación
fresca antes de enviar (`ubicacionAhora`, modal si falta o está lejos: desde una
PC normalmente no se puede, hay que reclamar desde el celular en el local); el APK
(`widgets/ubicacion_reclamo.dart`, `exigirUbicacionReclamo`) lo valida ANTES de
crear canchas o subir fotos en registro, reclamo de legado y "Volver a
solicitar". (2) Fotos: mínimo default **3** y máximo `reclamo_fotos_max`
(default **5**, `fotos_reclamo.maximo()`, editable en la torre "Hasta N") en el
formulario de reclamo (web y APK); Editar cancha fuera del reclamo sigue hasta 8.
`GET /config/canal` publica `reclamo_fotos_max`, `reclamo_exigir_ubicacion`,
`reclamo_ubicacion_max_m` (el APK los cachea). (3) Al APROBAR/activar
(`_nube_verificada` con verificada) `datos.quedar_solo_fotos_propias` deja en la
cancha y sus hermanas SOLO las fotos propias (quita Google de `foto_url`/`fotos`).
Migración única `reclamo_reglas_v2` en `load_state`: snapshots viejos pasan a
exigir ubicación, mínimo ≥3 y máximo 5 (luego manda la torre; un estado nuevo
nace con la marca). Tests en `test_fotos_reclamo.py` y `test_reclamo_propiedad.py`.

**FOTOS PROPIAS DE LOS LOCALES YA VERIFICADOS = campaña con plazo (pedido del
director, 2-oct-2026: "los que ya registraron usan fotos de Google Place; que
suban las suyas con un plazo y que la torre lo controle… así bajamos costos"):**
`backend/growth/propiedad/fotos_locales.py` (reusa la regla de "foto propia" de
`fotos_reclamo`). LOCAL = canchas reservables del mismo dueño + `club` (mismo
`local_key` que fidelidad); sus fotos = unión de las propias de sus canchas.
Config en `stores.config` (espejo en `CONFIG_DEFAULT`): `fotos_local_min` (3;
0 = campaña pausada), `fotos_local_plazo_dias` (30), `fotos_local_inicio` (ISO
del lanzamiento; vacío = no lanzada). Estados: `ok` (≥ mínimo, aunque no esté
lanzada), `pendiente` (dentro del plazo: todo como hoy), `vencido`, `inactiva`.
El plazo de cada local corre desde max(inicio, activación de su reclamo en
`stores.reclamos`) + prórrogas (`stores.fotos_locales[key].prorroga_dias`,
snapshot). **Consecuencia:** `ok` y `vencido` NUNCA piden fotos a Google: la web
(`router._fotos` → `fotos_locales.fotos_para`, `/web/foto` responde `origen:
sin_google`, tarjeta y galería sin `data-buscar`/script) muestra SOLO fotos
propias (las de Google guardadas en la fila se ocultan) y, sin ninguna, el
placeholder del deporte; la cancha NO se esconde (sigue recibiendo reservas).
El editor del dueño usa `router._fotos_crudas` (lo que hay en la fila). Mapa
cancha → estado cacheado 60 s (`invalidar()` al cambiar config/prórroga y al
guardar Editar cancha). APK: `GET /config/fotos-locales` (público: config +
`sin_google` = ids) → `AppState.canchasSinGoogle` (cache-first
`fotos_locales_sin_google`) filtra en `cargarCanchasRemotas`
(`_aplicarFotosLocales`: propias de la cancha y, si no tiene, las del local;
`Cancha.copyWith(sinFotoUrl:)`); OJO: el dueño que luego guarda desde el APK
ya no reescribe las URLs de Google (quedan fuera de la nube). Aviso al dueño:
web `fotos_locales.avisos_dueno` en Modo anfitrión → Hoy y Mis canchas (ámbar
"Sube N fotos de <local> antes del <fecha> (te quedan X días)" / rojo "<local>
ya no muestra fotos", botón "Subir fotos ›" → Editar cancha `#sec-fotos` de la
cancha PRINCIPAL del local = la que ya tiene más fotos propias) + nota "Tu local
lleva N de M" en el editor; APK `_AvisoFotosLocal` en `mis_canchas_screen` vía
`GET /fotos-locales/mios?email=` (X-App-Key + `_require_usuario`). Avisos
push (`_aviso_push_usuario`, tipo `fotos_local`) + correo (`correos` evento
`fotos_local`, botón a subir fotos) al LANZAR, a 7 días, a 1 día y al vencer,
idempotentes por `<etapa>:<vence>` en `stores.fotos_locales[key].avisos` (al
avisar una etapa se dan por cubiertas las anteriores); cron horario de
`main.py` (`_iniciar_cron_liquidaciones` → `fotos_locales.recordatorios`).
Torre → Aprobación y operación → **"🖼️ Fotos de los locales"**: KPIs (con sus
fotos / en plazo / vencidos / % migrado), chips de mínimo (2-6) y plazo
(15/30/45/60), "🚀 Lanzar campaña" (inicio = hoy + avisos), "⏸ Pausar" (mínimo
0), tabla por local con miniaturas, N/mínimo, estado y días, "🔔 Recordar
ahora" y "⏳ Dar +15 días". Endpoints `GET /admin/api/fotos-locales`, `POST
…/config|lanzar|pausar|recordar|prorroga` (X-Admin-Token). `GET /config/canal`
suma `fotos_local_min` (0 si no está lanzada). Sin SQL nuevo. Test
`tests/test_fotos_locales.py`. **Pendiente del director:** lanzar la campaña
en la torre de cada ambiente (primero QAS); hasta lanzarla solo cambia que los
locales que YA tienen 3 fotos propias dejan de usar Google.

## Backend growth (`backend/growth/`, FastAPI)

Desplegado en **Railway** servicio **`pg-backend`** (root dir `backend/growth`,
**auto-deploy de la rama `claude/apk-google-maps-setup-fvpl9w`**, "Wait for CI"
off → redeploy inmediato en cada push). URL pública:
`https://pg-backend-production-c176.up.railway.app`.

- `main.py` incluye routers: puntos, solicitudes, verificación física, propiedad,
  **panel** (`/admin`). Middleware persiste snapshot tras cada POST/PUT/DELETE.
- **Persistencia:** Stores en memoria + snapshot JSON a Postgres tabla
  `growth_state` vía `db/pg.py` (si `DATABASE_URL` está, fail-safe). Supabase
  session pooler, `?sslmode=require`, `conn.prepare_threshold=None` (pgbouncer).
- **Propiedad (`propiedad/`):** `reclamos.py` (crear/triage/`aprobar_directo`/
  validar en sitio), `service.py` (OTP), `identidad.py` (Factiliza DNI/RUC),
  `twilio_adapter.py` + `whatsapp_adapter.py` (OTP multicanal), `router.py`,
  `panel.py` (panel web admin).
- **TORRES DE CONTROL (una por ambiente, IDÉNTICAS a la vista):**
  - **QAS / dev** → `https://pg-backend-production-c176.up.railway.app/admin`
    (mismo servicio: `https://pg.ebim.pe/admin`). Habla con Supabase
    **"Pichangol"** (`iuwnpjbxsltgmsybooeg`). Es la de trabajo diario.
  - **PRD** → `https://pg-backend-prd-production.up.railway.app/admin`. Habla
    con **PCG-PRD** (`xjoqotzfgniinxyxvhxj`). NO se toca sin autorización.
  - **`www.pichangol.app` → PRD** (movido ago-2026, autorizado por el director):
    el dominio de marca apunta al servicio `pg-backend-prd`, así que
    `https://www.pichangol.app/admin` **es la torre de PRODUCCIÓN**. Antes
    apuntaba a dev/QAS y esa trampa hizo revisar producción creyendo que era
    dev. QAS queda con `pg.ebim.pe` y su host `*.up.railway.app`.
    Las landings del piloto siguen emitiendo `pg.ebim.pe` (`LANDING_BASE_URL`
    de `pg-backend` sin cambios); la de PRD se ajusta en el corte.
  - Cada torre muestra su ambiente en la barra lateral (`PICHANGOL_ENTORNO` +
    ref del proyecto Supabase; PRD sale en rojo). Ante la duda, mirar ahí.
  - **PASE A PRD del 11-sep-2026 (autorizado por el director: "Pasar todo a
    producción. El app y la parte web"):** `prd` = merge `eadf629` de la rama
    de desarrollo (web anfitrión completa, reserva web, cabecera móvil, sync
    APK). Procedimiento que se siguió y se repite en cada pase: (1) `git
    checkout -B prd origin/prd && git merge --no-ff origin/<rama-dev> && git
    push origin prd` (Railway `pg-backend-prd` redespliega solo); (2) SQL
    pendientes en PCG-PRD vía el conector Supabase `apply_migration`
    (aplicados: `pichangol_chat_prefs`, `pichangol_lugares_fotos`); (3)
    variables nuevas en `pg-backend-prd` como REFERENCIAS al servicio QAS
    cuando el valor es el mismo (`GOOGLE_WEB_CLIENT_ID=${{pg-backend.
    GOOGLE_WEB_CLIENT_ID}}`, `PLACES_API_KEY` igual); (4) APK/AAB de PRD =
    `workflow_dispatch` de `build.yml` con `ref=prd` e `inputs.entorno=prod`
    (run 1277 → `pichangol-prod-1277.aab` como artifact + APK en el Release).
    Pendiente manual del checklist `docs/prd_railway_checklist.md`: llaves
    Culqi live y `DATABASE_URL` de PCG-PRD si aún no están. **Pase del
    18-sep-2026 (autorizado: "pasa todo a PRD"):** `prd` = merge `2b9b027`
    (reclamo/registro de canchas desde la web, ficha `/lugar`, búsqueda por
    nombre en Google, redescubrir al mover el mapa); Edge `places-cerca`
    v6 (paginación) desplegada en PCG-PRD vía el conector Supabase
    `deploy_edge_function` (`verify_jwt=false`, como estaba). Sin cambios
    en `lib/` → no hizo falta APK nuevo. **`search_path` de las funciones
    de push: aplicado en QAS (13-sep, push real verificado por el director)
    y en PRD el 18-sep-2026** vía `apply_migration`
    (`push_funciones_search_path`): las 3 funciones (`notificar_push_aviso`,
    `_matricula`, `_mensaje`) con `proconfig = {search_path=public, net}`,
    SECURITY DEFINER y su trigger activo. **Pase del 21-sep-2026
    (autorizado: "pasa todo a PRD"):** `prd` = merge `670f631` (mapa de la
    sede visible con `.mapa-sede` + buscador de club con Google Maps en Mi
    academia). Solo backend/web: sin SQL, sin Edge, sin APK. **Pase del
    22-sep-2026 (autorizado):** `prd` = merge de "Programas y tarifario en
    Mi academia igual que el app" (solo web). **Pase del 22-sep-2026 (2.º,
    autorizado):** `prd` = merge de "academias en el explorador web +
    descubiertas por pestaña" (solo web). **Pase del 22-sep-2026 (3.º,
    autorizado):** `prd` = merge `3688132` (ficha web de academia
    `/academia/{id}` con programas, tarifario y matrícula en línea + redes
    con logo en la tarjeta). Solo web: sin SQL, sin Edge, sin APK. **Pase
    del 22-sep-2026 (4.º, autorizado):** `prd` = merge `b498b24` (pestaña
    "🎓 Academias" en el explorador web). Solo web. **Pase del 23-sep-2026
    (autorizado):** `prd` = merge `6922720` (requisitos de Culqi: Libro de
    Reclamaciones en página propia, /legal/devoluciones, términos de
    compra web, redes oficiales configurables; Mis canchas del anfitrión
    agrupado por local). Solo web. Pendiente del director en PRD: cargar
    las redes oficiales en la torre y tener ≥1 cancha verificada. **Pase del
    23-sep-2026 (2.º, autorizado):** `prd` = merge del ícono SVG de local
    (`ui.LOCAL_SVG`) en Mis canchas. Solo web. **Pase del 23-sep-2026 (3.º,
    autorizado):** `prd` = merge de "ficha con el LOCAL de título + canchas
    en verificación ocultas hasta aprobarse" (solo web).
    **Pase del 23-sep-2026 (4.º, autorizado):** `prd` = merge `701ae4b`
    (explorador web con una tarjeta por LOCAL, como el app). Solo web.
    **Pase del 23-sep-2026 (5.º, autorizado):** `prd` = merge `6d9a97e`
    (agregar otra cancha a un local existente desde la web). Solo web.
    **Pase del 24-sep-2026 (autorizado: "Pasa a prd"):** `prd` = merge
    `940e636` (catálogo global de servicios extra en torre/web/APK, cobro por
    persona, Editar local separado del editor de cancha, Mis canchas por
    deporte). Sin SQL ni Edge (el catálogo se siembra solo en el snapshot).
    CAMBIÓ `lib/` → APK/AAB de PRD por `workflow_dispatch` de `build.yml`
    con `ref=prd` e `inputs.entorno=prod`.
    APK/AAB de PRD = run 1335 (`pichangol-1335.apk`, artifact
    `pichangol-aab-prod`; el 1.º intento falló por Gradle transitorio y se
    relanzó). **Pase del 24-sep-2026 (2.º, autorizado):** `prd` = merge
    `c2c3bd2` (texto blanco del botón del popup del mapa). Solo web.
    **Pase del 24-sep-2026 (3.º, autorizado: "pasa a PRD"):** `prd` =
    merge `957ddca` (toda la torre de Facebook: publicar con fotos reales,
    video con pulido y subtítulos, redactor con IA, agente 24×7, Google
    Fotos, Mi música desde Drive con inicio configurable, fotos → video, pie
    con la página oficial de Facebook). Solo backend/web: sin SQL, sin Edge,
    sin APK. Variables nuevas en `pg-backend-prd` como REFERENCIAS a QAS:
    `FB_PAGE_ID`, `FB_PAGE_TOKEN`, `GOOGLE_WEB_CLIENT_SECRET`
    (`OPENAI_API_KEY` y `META_TOKEN_KEY` ya estaban). PENDIENTE MANUAL del
    director en PRD: (a) en Google Cloud, agregar la URI de redirección
    `https://www.pichangol.app/admin/api/redes/biblioteca/google/callback`
    al cliente OAuth web (sin eso "Conectar Google Fotos/Drive" falla con
    redirect_uri_mismatch en la torre de PRD); (b) el token de Facebook de
    Railway QAS puede estar vencido → pegar un token en la torre de PRD
    (Conexiones → 🔑 Token de Facebook); (c) el agente 24×7 arranca PAUSADO
    en PRD: encenderlo en la torre cuando se quiera.
    **Pase del 24-sep-2026 (4.º, autorizado: "a PRD lo mismo"):** `prd` =
    merge `61c6651` (verificación en dos pasos de la torre + pie con la
    página oficial de Facebook). Solo backend/web. En PRD cada operador
    enrola su app autenticadora en su primer ingreso (secreto propio de PRD,
    distinto al de QAS). Emergencia: `ADMIN_2FA=0` en `pg-backend-prd`.
    **Pase del 25-sep-2026 (autorizado: "Pasar a prd"):** `prd` = merge
    `6fa2b83` (Mis campeonatos web, formato "Grupos + eliminatoria",
    persistencia fuera de la request, modales + preloader, acceso de
    revisión para Culqi, enlaces sin espacios). Sin SQL ni Edge. CAMBIÓ
    `lib/` → APK/AAB de PRD por `workflow_dispatch` (`ref=prd`,
    `entorno=prod`). Variables en `pg-backend-prd`: `WEB_USUARIOS_PRUEBA`
    como REFERENCIA a QAS (`${{pg-backend.WEB_USUARIOS_PRUEBA}}`; retirarla
    cuando Culqi termine la revisión), `LANDING_BASE_URL` y
    `PUBLIC_BASE_URL` reescritas limpias a `https://www.pichangol.app`
    (`WEB_USUARIOS_PRUEBA` se vació en ambos ambientes el 27-sep-2026).
    OJO: un APK anterior a este pase pierde `fase/grupo` al guardar un
    campeonato de grupos → actualizar el APK antes de usar ese formato.
    **Pase del 26-sep-2026 (autorizado: "Pasa a PRD"):** `prd` = merge
    `249d909` (unirse al plantel con el fixture publicado y sin que la
    fecha de cierre lo bloquee, código automático para equipos viejos,
    "Unirme a un campeonato" en Mis campeonatos + Perfil, cierre de
    inscripciones con HORA obligatoria en relámpago, neto de torneo POR
    RECIBIR en la cola de liquidaciones + recordatorio diario de atrasadas,
    código del campeonato/equipo y "Donde participo" en la web). Sin SQL ni
    Edge; sin variables nuevas (`PICHANGOL_ADMIN_WHATSAPP` y Twilio ya
    estaban en PRD; `LIQUIDACION_AVISO_DIAS` opcional, default 3). CAMBIÓ
    `lib/` → APK/AAB de PRD = run 1388 (`workflow_dispatch`, `ref=prd`,
    `entorno=prod`). OJO: un APK anterior no ve "Unirme" con el fixture
    publicado ni el ingreso de torneo como "por recibir" → actualizar.
    **Pase del 26-sep-2026 (2.º, autorizado: "Pasa a PRD"):** `prd` = merge
    `46ec72b` (grupos armados a mano en formato grupos, fecha real en el
    historial de reservas, pago familiar en academias: "Para otra persona",
    "Mi familia · un solo pago" y descuento familiar por orden). Sin SQL ni
    Edge; sin variables nuevas. CAMBIÓ `lib/` → APK/AAB de PRD por
    `workflow_dispatch` (`ref=prd`, `entorno=prod`). OJO: un APK anterior no
    tiene "Para otra persona" ni la tarjeta "Mi familia" → actualizar.
    **Pase del 26-sep-2026 (3.º, autorizado: "Pasa a PRD"):** `prd` = merge
    `4fca94e` (carrito de matrícula app+web con un solo pago, cuenta de
    cobro del dueño + liquidación por lote BCP, botón del checkout web de
    Culqi sin monto duplicado). Sin SQL ni Edge; sin variables nuevas (la
    cuenta BCP de cargo de EBIM se configura en la torre de PRD →
    Liquidaciones → Liquidar por lote). CAMBIÓ `lib/` → APK/AAB de PRD por
    `workflow_dispatch` (`ref=prd`, `entorno=prod`). OJO: un APK anterior no
    tiene el carrito ni la tarjeta "Cuenta de cobro" → actualizar.
    **Pase del 26-sep-2026 (4.º, autorizado: "Pasa a PRD"):** `prd` = merge
    `f243640` (tarifa de la pasarela configurable en la torre + margen real
    por cobro en Liquidaciones). Solo backend/torre: sin SQL, sin Edge, sin
    APK, sin variables. Pendiente del director en la torre de PRD: poner la
    tarifa contratada real de Culqi (tarjeta y Yape) en Cobros → Tarifas de
    pasarela; hasta entonces usa la publicada de referencia.
    **Pase del 27-sep-2026 (autorizado: "Pasa a PRD"):** `prd` = merge
    `883a681` (comisión REAL de Culqi leída de la API y ligada a cada
    liquidación con fuente ✓ real / est. / saldo, tarifa de tarjeta
    observada 6.05 % en ambos defaults, el APK manda el N.º de operación
    del cargo con cada liquidación y matrícula; acceso de revisión
    retirado). Sin SQL ni Edge; sin variables nuevas. CAMBIÓ `lib/` →
    APK/AAB de PRD por `workflow_dispatch` (`ref=prd`, `entorno=prod`). En
    la torre de PRD → Cobros → Tarifas de pasarela, "Sincerar con Culqi
    ahora" lee el fee real del primer cobro live de S/ 15 (Culqi lo publica
    ~12 h después del pago). OJO: un APK anterior liga el cargo por
    inferencia (mismo monto ±20 min), no por `charge_id` → actualizar.
    **Pase del 27-sep-2026 (2.º, autorizado: "3. ok" tras "Dale, terminando
    el 1"):** `prd` = merge `9dc479b` (cargo por servicio fases 1-4 en
    backend/torre/web/APK, política de devoluciones con cancelación desde la
    web, desde el anfitrión y desde el APP, mes a mes agrupado por familia,
    Yape primero en el APK y en el checkout web). SQL
    `docs/piloto/supabase_reservas_cargo.sql` APLICADO en PCG-PRD vía
    `apply_migration` (`pichangol_reservas_cargo_servicio`). Sin Edge ni
    variables nuevas. CAMBIÓ `lib/` → APK/AAB de PRD = run 1422
    (`workflow_dispatch`, `ref=prd`, `entorno=prod`). **Los flags
    `cargo_activo_reservas|academias` siguen APAGADOS en QAS y PRD**: se
    encienden en la torre → Cobros → "🧾 Cargo por servicio" cuando el
    director lo decida (primero QAS). OJO: un APK anterior cancela una
    reserva pagada en línea sin pasar por la política (borra la fila y deja
    el reembolso al operador) → actualizar.
    **Pase del 27-sep-2026 (3.º, autorizado: "Pasar a prd"):** `prd` = merge
    `8a3b7f5` (selector de medio de pago en el checkout web: Yape
    preseleccionado, Culqi se abre solo con el método elegido). Solo web:
    sin SQL, sin Edge, sin APK, sin variables.
    **Pase del 28-sep-2026 (autorizado: "Pasar a prd"):** `prd` = merge
    `8dff6fe` (modal "Resumen de tu pago" antes de abrir Culqi en la reserva
    y en la matrícula web: líneas, cargo por servicio con "Qué incluye",
    total y botón "Continuar con Yape|tarjeta"). Solo web: sin SQL, sin
    Edge, sin APK, sin variables. Railway `pg-backend-prd` desplegado OK.
    **Pase del 28-sep-2026 (2.º, autorizado: "Subir a prd"):** `prd` = merge
    `9135094` (diálogos web responsivos en móvil: hoja inferior con scroll
    interno y botones siempre visibles). Solo web: sin SQL, sin Edge, sin
    APK, sin variables.
    **Pase del 28-sep-2026 (3.º, autorizado: "ya corrí el sql supabase en
    qas y prd, pasar a prd las mejoras"):** `prd` = merge `f9730c5`
    (módulo BOLEADORES en backend, web y APK + logo de Pichangol en el
    "Resumen de tu pago"). SQL `docs/piloto/supabase_boleadores.sql`
    corrido A MANO por el director en QAS y PCG-PRD (tablas
    `pichangol_boleadores`, `pichangol_boleador_solicitudes`, columna
    `permite_boleadores`). Sin Edge ni variables nuevas (`boleador_comision_*`
    y `boleadores_activo` nacen en `CONFIG_DEFAULT`). CAMBIÓ `lib/` →
    APK/AAB de PRD = run 1437 (`workflow_dispatch`, `ref=prd`,
    `entorno=prod`). OJO: un APK anterior no ofrece boleador al reservar ni
    tiene "Ser boleador" en Perfil → actualizar.
    **Pase del 28-sep-2026 (4.º, autorizado: "pasar todo a prd incluido
    dame el apk para prd"):** `prd` = merge `e0139e4` (tarjeta de FIDELIDAD
    del local en backend, web y APK). SQL `docs/piloto/supabase_fidelidad.sql`
    APLICADO en PCG-PRD vía `apply_migration` (`pichangol_fidelidad_local`:
    columna `pichangol_canchas.fidelidad` + tabla
    `pichangol_fidelidad_canjes`); en QAS lo corre el director a mano. Sin
    Edge ni variables nuevas. CAMBIÓ `lib/` → APK/AAB de PRD = run 1441
    (`workflow_dispatch`, `ref=prd`, `entorno=prod`). OJO: un APK anterior no
    muestra la tarjeta ni aplica el premio → actualizar.
    **Pase del 28-sep-2026 (5.º, autorizado: "pasar a prd"):** `prd` = merge
    `a3a07b4` (abrir en la app desde el navegador del celular: script
    `JS_ABRIR_APP` en la web, App Links ampliados en el manifest y enrutado
    de URLs web en `EnlacesService`). Sin SQL ni Edge; sin variables nuevas.
    CAMBIÓ `lib/` → APK/AAB de PRD = run 1445 (`workflow_dispatch`, `ref=prd`,
    `entorno=prod`). OJO: un APK anterior solo entiende `/c/{id}`: el salto
    desde `/reservar/…`, `/academia/…`, `/mis-reservas` o `/anfitrion` lo
    abre en Explorar → actualizar. Sigue pendiente del director agregar las
    SHA-256 de Play a `ANDROID_CERT_SHA256` para que el enlace tocado en
    WhatsApp abra la app sin pasar por el navegador.
    **Pase del 29-sep-2026 (autorizado: "pasar a prd, … lo de la web debe
    reflejarse en el app"):** `prd` = merge `740cae0` (precio por hora o por
    turno, fórmula única del turno web = app, "Tus datos" obligatorios en la
    reserva del app, símbolos nativos en el AAB) + 2.º merge con los arreglos
    del celular del director (commit `81e1954`): `MaterialApp.builder`
    reserva la barra de navegación de Android para TODA la app (con
    targetSdk 36 las hojas inferiores quedaban tapadas: "se pierden las
    opciones de abajo"), la sección de boleador sale SIEMPRE en tenis/pádel
    si el local los permite (lista, "ningún boleador atiende este turno" o
    "se contrata con el pago en línea") y mes a mes con 1 mes ya no dice
    "automático por 0 meses". SQL `supabase_precio_turno.sql` APLICADO en
    PCG-PRD (`pichangol_precio_turno`) y `pg-backend-prd` REINICIADO (el
    deploy arrancó antes de la migración y la web cachea por proceso si la
    columna existe). QAS: `PAGO_ONLINE_ACTIVO=1` en `pg-backend` para probar
    en el APK el pago en línea, boleador y cargo con llaves de prueba (sin
    eso el app solo ofrece "pagar en la cancha" y oculta el boleador). El
    SQL de precio por turno en QAS lo corre el director. `prd` final =
    `c86f552`; APK/AAB de PRD = run 1456 (`workflow_dispatch`, `ref=prd`,
    `entorno=prod`; el 1452 ya no lleva los arreglos del celular). QAS = 1453.
    **Pase del 29-sep-2026 (2.º, autorizado: "Listo pasar a prd y dame el
    APK para prd"):** `prd` = merge `dadc6ce` ("Resumen de tu pago" en la
    hoja de pago del APK como en la web + íconos con vida `IconoVivo` en todo
    el contenido del app). Solo APK: sin SQL, sin Edge, sin variables.
    APK/AAB de PRD por `workflow_dispatch` (`ref=prd`, `entorno=prod`).
    **Pase del 1-oct-2026 (autorizado: "Ya corrí el SQL en QAS, pasa a PRD"):**
    `prd` = merge del lado jugador y del negocio del dueño en la web (fases
    1-3: perfil, billetera, marketplace, clases, liga, mensajes, bodega,
    reportes/caja/clientes, verificador, operación de academia, partidos,
    pichangas, novedades, canales, Pro, tarjetas) + APK alineado (cupón solo
    en soles, país de casa en el backend, stock apartado, débito automático).
    SQL APLICADOS en PCG-PRD vía `apply_migration`:
    `pichangol_academia_operacion` (`supabase_academia_operacion.sql`) y
    `pichangol_descuentos_slot` (`supabase_descuentos_slot.sql`: la tabla
    NUNCA se había creado en PRD; el APK fallaba en silencio al poner
    descuentos de "Llenar cancha"). Sin Edge ni variables nuevas. CAMBIÓ
    `lib/` → APK/AAB de PRD = run 1476 (`workflow_dispatch`).
    **Pase del 1-oct-2026 (2.º, autorizado: "ciérralo igual en el app … pásalo
    a PRD"):** OTP por WhatsApp = evidencia también en el APK (backend
    `/propiedad/otp/confirmar` ya no activa; pantalla del app sin
    `confirmarPropiedad`). El SQL de descuentos por turno ya corrió en QAS
    (director) y PRD. Sin variables nuevas. CAMBIÓ `lib/` → APK/AAB de PRD por
    `workflow_dispatch`.
    **Pase del 1-oct-2026 (3.º, autorizado: "pasa a PRD la velocidad" +
    "mueve PRD a Virginia"):** `prd` = 420be2a (transacción perezosa, pool
    tibio, badge con caché, preload en toda la web) + cherry-pick de
    apartados web vencidos (64eccf2); `pg-backend-prd` movido a us-east4.
    **Pase del 1-oct-2026 (5.º, autorizado: "pasa a PRD lo de Google
    Places"):** `prd` = cherry-pick SOLO del ahorro de Google Places (web lee
    la cosecha, una consulta por zona cada 30 días, tope diario, botón
    "Buscar en esta zona", robots.txt) + Edge `places-cerca` v7 en PCG-PRD
    (`deploy_edge_function`, `verify_jwt=false`; caché por zona en
    `pichangol_places_consultas`, nunca guarda respuestas con error de
    Google). SQL `pichangol_places_consultas` APLICADO en PCG-PRD vía
    `apply_migration`. Sin APK ni variables. NO incluye el cobro web en
    USD/BOB (fase 2), que sigue solo en QAS. En QAS falta que el director
    corra el SQL y redespliegue la Edge por CLI.
    **Pase del 1-oct-2026 (4.º, autorizado: "pasando a PRD y esto aún queda
    pendiente" = correos sin llave):** `prd` = 3e00618 (seña en la reserva
    web, correos de pago, chat móvil tipo WhatsApp, bono de referidos en el
    backend). Sin SQL ni Edge. CAMBIÓ `lib/` → APK/AAB de PRD = run 1490
    (`workflow_dispatch`, `ref=prd`, `entorno=prod`). PENDIENTE: Resend
    verificando `pichangol.app` (DNS en Namecheap ya puestos: DKIM
    `resend._domainkey`, CNAME `rsend`/`send`, `_dmarc`; Gmail intacto) →
    crear llaves "Pichangol QAS/PRD" y poner `RESEND_API_KEY` en `pg-backend`
    y `pg-backend-prd`; hasta entonces los correos quedan `sin_proveedor`.
    **Pase del 2-oct-2026 (autorizado: "pasa a PRD"):** `prd` = e0edc37
    (arreglo de pagos que perdían `liquidado`/medio/comisión al reiniciar,
    reglas de reclamo —ubicación en el local + 3 a 5 fotos propias, Google
    fuera al aprobar; la migración `reclamo_reglas_v2` las enciende sola en el
    snapshot de PRD—, modelo de negocio 2 elegible en la torre con mínimo por
    reserva —PRD sigue en modelo 1 hasta que el director lo cambie en Cobros →
    Modelo de negocio— y menú lateral colapsable). Sin SQL, sin Edge, sin
    variables. CAMBIÓ `lib/` → APK/AAB de PRD = run 1531 (`workflow_dispatch`,
    `ref=prd`, `entorno=prod`). OJO: un APK anterior no exige ubicación ni el
    rango de fotos al enviar, pero el servidor sí (rechaza con mensaje).
    **Pase del 4-oct-2026 (autorizado: "pasa a PRD"):** `prd` = 7365e66
    (explorar solo lo cercano: radio 10 km en web y APK; tarifa de pasarela
    por medio Yape/tarjeta en el modelo 2 —PRD sigue en modelo 1, no cambia
    cobros hasta elegirlo en la torre—). Sin SQL, sin Edge, sin variables.
    CAMBIÓ `lib/` → APK/AAB de PRD por `workflow_dispatch` (`ref=prd`,
    `entorno=prod`).
    **Pase del 10-oct-2026 (autorizado: "pasa a PRD"):** `prd` = bfee428
    (Plan Academia tipo Spotify + pago directo con código de seguridad de
    Yape, fase 1, y Yape automático leyendo la notificación del celular de la
    academia, fase 2). Sin SQL ni Edge; sin variables (todo nace en
    `CONFIG_DEFAULT`: `acad_modelo=suscripcion` → al abrirse cada academia de
    PRD arranca su prueba de 30 días; se vuelve al modelo anterior en la torre
    → Cobros → Plan Academia → "Comisión"). CAMBIÓ `lib/` → APK/AAB de PRD =
    run 1543 (`workflow_dispatch`, `ref=prd`, `entorno=prod`). OJO: un APK
    anterior no conoce el modelo de suscripción (sigue cobrando en línea) ni
    el Yape automático → actualizar.
    **Pase del 10-oct-2026 (2.º, autorizado: "pasa a PRD"):** `prd` = 69afa03
    (academias ocultas en Bolivia y Ecuador: `acad_paises` = "PE" por defecto,
    editable en la torre → Cobros → Plan Academia → "Academias visibles en").
    Sin SQL, sin Edge, sin variables. CAMBIÓ `lib/` → APK/AAB de PRD = run 1546
    (`workflow_dispatch`, `ref=prd`, `entorno=prod`). OJO: un APK anterior
    sigue mostrando el chip 🎓 y "Mi academia" en BO/EC (el servidor igual
    bloquea la ficha, la matrícula y guardar una sede ahí) → actualizar.
    **Pase del 10-oct-2026 (3.º, autorizado: "pasa a PRD"):** `prd` = 9823407
    (Juega ya: buscar/organizar partido, busco partner, jugadores disponibles,
    avisos push de partidos cerca, país por ubicación y filtros inteligentes)
    + 13c88a6 (menú ☰ con scroll propio). SQL
    `docs/piloto/supabase_partidos_juega_ya.sql` APLICADO en PCG-PRD vía
    `apply_migration` (`pichangol_partidos_juega_ya`) y por el director en QAS.
    Sin Edge ni variables (`juego_avisos_*` nacen en `CONFIG_DEFAULT`). CAMBIÓ
    `lib/` → APK/AAB de PRD = run 1552 (`workflow_dispatch`, `ref=prd`,
    `entorno=prod`). OJO: un APK anterior publica partidos con título/nota
    libres (se ven igual) y no tiene "Busco partner" ni avisos → actualizar.
    **Pase del 16-oct-2026 (autorizado: "pasa a PRD y dame el apk para prd"):**
    `prd` = 4422da6 (pago por QR con monto único en academias de EC/BO con
    confirmación automática por notificación y apps de cobro elegibles; QR de
    Yape opcional en Perú). Sin SQL, sin Edge, sin variables (las intenciones
    viven en el snapshot y `qr_*` nacen en `CONFIG_DEFAULT`; las academias de
    EC/BO siguen ocultas con `acad_paises`="PE"). CAMBIÓ `lib/` → APK/AAB de
    PRD = run 1562 (`workflow_dispatch`, `ref=prd`, `entorno=prod`). OJO: un
    APK anterior no muestra el QR de Yape del dueño ni el pago por QR.
    **Pase del 20-oct-2026 (autorizado: "pasar a PRD"):** `prd` = 897e319
    (AI Marketing Agent completo: estratega/creador/guardrails/aprobación/
    publicación/métricas; locales Pro con foto ambientada, video en casa, Veo de
    Google y Veo 3 por escenas con presentador IA; marca y logo configurables;
    torneos con la marca del organizador; portada `/tenis`). SQL
    `docs/piloto/supabase_ai_marketing.sql` APLICADO en PCG-PRD vía
    `apply_migration` (`pichangol_ai_marketing`). Variable nueva en
    `pg-backend-prd`: `GEMINI_API_KEY` como REFERENCIA a QAS. El agente nace
    APAGADO (`ai_mkt_activo`) y en modo `aprobar`: se enciende en la torre de
    PRD → Marketing IA. CAMBIÓ `lib/` → APK/AAB de PRD = run 1594
    (`workflow_dispatch`, `ref=prd`, `entorno=prod`).
    **Pase del 22-oct-2026 (autorizado: "pasar a prd"):** `prd` = 5ff55e8
    (marca CanchaLibre en www.canchalibre.pe + modo anfitrión web sin canchas).
    Sin SQL ni Edge. Hecho durante la caída de Railway: el conector no estaba
    autorizado, así que NO se tocaron variables de `pg-backend-prd`
    (`PUBLIC_BASE_URL`/`LANDING_BASE_URL` siguen en pichangol.app y
    `DOMINIOS_VIEJOS` vacía hasta que `www.canchalibre.pe` tenga SSL). CAMBIÓ
    `lib/` → APK/AAB de PRD = run 1601.
    **Culqi en PRD (22-sep-2026, decisión del director):** mientras Culqi
    entrega las llaves live, `pg-backend-prd` lleva `CULQI_PUBLIC_KEY` y
    `CULQI_SECRET_KEY` como REFERENCIAS a QAS (`${{pg-backend.CULQI_*}}`,
    llaves `pk_test`/`sk_test`) para que la reserva y la matrícula web se
    vean en producción (Culqi lo revisa ahí). El director las sobrescribe A
    MANO con las live cuando lleguen; ojo: hasta entonces una tarjeta de
    prueba deja matrículas/reservas "pagadas" sin plata real en PRD. **RLS en
    `growth_*` de PCG-PRD: ACTIVADO el 12-sep-2026** (sin políticas ni
    FORCE: el backend entra como `postgres`, dueño de las tablas, y no lo
    afecta; la anon key ya no puede leerlas). **Funciones trigger de push
    `notificar_push_*` (SECURITY DEFINER): `EXECUTE` revocado a
    PUBLIC/anon/authenticated el 12-sep-2026 en PRD y el 13-sep en QAS
    (push real verificado por el director)** (script tolerante a funciones
    inexistentes: en QAS no hay `notificar_push_aviso()`, ahí el aviso va
    por Database Webhook; `docs/piloto/supabase_push_funciones_privilegios.sql`). Los
    triggers siguen disparando: Postgres pide EXECUTE al CREAR el trigger,
    no al dispararlo (probado con tabla desechable: INSERT como anon →
    dispara; llamada directa como anon → permission denied).
- **PUBLICAR EN FACEBOOK DESDE LA TORRE (pedido del director, 24-sep-2026:
  "una variante con fotos reales de canchas para mi primera publicación… y
  que en el admin haya un agente que mueva las redes"):** fase 1 en
  `backend/growth/marketing/post_redes.py` + pane `/admin` → Comunicación →
  **"📣 Publicar en Facebook"** (`GET /admin/api/redes/pichangol`, `POST
  …/plantilla|previsualizar|publicar`). El operador elige un LOCAL (fotos
  reales del bucket `canchas/` que subió el dueño, `_redes_canchas` agrupa
  por `club`) o sube fotos desde su computadora (data URL, comprimidas a
  1600 px en el navegador), hasta 4; plantilla (`PLANTILLAS`: lanzamiento,
  nuevo_local, promo, libre; `rellenar()` con {local} {zona} {deportes}
  {precio} {url}); `componer()` arma la pieza con Pillow (collage 1-4 fotos,
  degradado inferior, logo en disco, etiqueta naranja, título/subtítulo/pie;
  formatos `cuadrado` 1080², `horizontal` 1200×630, `historia` 1080×1920; DM
  Sans en `marketing/assets/`, sin emojis en la imagen). Vista previa en
  base64, "Descargar PNG" y **"Publicar en Facebook"** = Graph
  `/{FB_PAGE_ID}/photos` con el archivo en multipart (`_graph_multipart`, no
  necesita URL pública) + `message`. Credenciales `FB_PAGE_ID` +
  `FB_PAGE_TOKEN` (Page Access Token de larga duración, app propia en modo
  desarrollo: los administradores publican en sus páginas SIN App Review;
  guía en el propio pane); sin ellas el botón queda deshabilitado y la torre
  solo compone. Historial en `stores.publicaciones_redes` (snapshot, últimas
  50). **TOKEN DE PÁGINA vs DE USUARIO (trampa real, 24-sep-2026):** el
  director pegó en Railway el token de USUARIO extendido y Meta respondió
  `(#200) The permission(s) publish_actions are not available… deprecated`
  (ese mensaje NO habla de la página: sale cuando `/{page}/photos` recibe un
  token de usuario o uno sin `pages_manage_posts`). Ahora
  `post_redes._resolver_token()` pregunta `/me` con el token: si el id es la
  página → token de página (scopes vía `debug_token`); si es una persona →
  lee `/me/permissions`, pide `/{page}?fields=access_token` y publica con ESE
  token de página (caché 10 min); `estado_pagina()` devuelve `token_tipo`,
  `usuario`, `faltan`, `advertencia` y el pane lo pinta (rojo si falta
  `pages_manage_posts` o el usuario no administra la página, ámbar si es de
  usuario y se derivó solo). `_pista_error` traduce los #200/#190 a qué
  hacer. **TOKEN QUE VENCE (caso real, 24-sep-2026 22:00 PDT: "(#190)
  Session has expired"):** el token de usuario del Explorador sin extender
  dura 1-2 h. Ahora `_resolver_token()` prueba (1) el token de PÁGINA que la
  torre ya derivó y GUARDÓ cifrado en `stores.config[fb_page_token_cifrado]`
  (Fernet con `META_TOKEN_KEY` vía `redes.cifrar`; meta en
  `fb_page_token_meta`; se persiste al instante con `_persistir_ahora`) y
  (2) `FB_PAGE_TOKEN` de Railway: si es de usuario lo EXTIENDE a 60 días
  con `META_APP_ID/SECRET` (`oauth/access_token` `fb_exchange_token`) y
  pide `/{page}?fields=access_token` → token de página que NO vence
  (`debug_token` con `APP_ID|APP_SECRET` da `expires_at`, `vence`=0 =
  nunca), y lo guarda. Un guardado que Facebook rechaza se olvida solo y
  se cae al de Railway; publicar con (#190) también lo olvida. El pane tiene
  "🔑 Token de Facebook": el operador PEGA un token nuevo (`POST
  /admin/api/redes/pichangol/token`, `guardar_token_operador`: analiza,
  deriva, guarda; nunca se devuelve) sin tocar Railway, ve origen
  (torre/Railway) y vencimiento, y puede "Olvidar el guardado"
  (`/token/olvidar`). `configurado()` vale con `FB_PAGE_ID` + (Railway o
  guardado). Test `test_token_vencido_se_reemplaza_desde_la_torre_sin_
  tocar_railway`. **VIDEO (pedido
  del director, 24-sep-2026: "también debe permitir subir videos y que haga
  el post"):** bloque "🎬 O publica un VIDEO" en el pane: el archivo (MP4/MOV/
  M4V/WEBM/AVI/MKV/3GP, tope `FB_VIDEO_MAX_MB`=300) sube a la torre por XHR
  con barra de progreso (`POST /admin/api/redes/pichangol/video?nombre=`,
  cuerpo crudo por `request.stream()` a disco en `tempfile/pichangol_redes_
  videos`, 413 si pasa el tope; `video_id` temporal 2 h, `_limpiar_videos`;
  `/{id}/descartar`). La vista previa muestra el `<video>` local (el
  navegador; nada se compone en el servidor) y el título pasa a "Título del
  video (opcional)"; subtítulo/etiqueta/pie/formato se ocultan. Publicar con
  `video_id` → `publicar_video_facebook`: subida REANUDABLE de Graph
  `/{page}/videos` (`upload_phase=start` con `file_size` → `transfer` por
  trozos `video_file_chunk` con los offsets que devuelve Meta, timeout 600 s,
  corta si no avanza → `finish` con `description`=texto, `title`,
  `published=true`); URL `facebook.com/{video_id}`; Facebook lo procesa unos
  minutos. Historial con `tipo: video`, `video_nombre`, `video_bytes`; el
  temporal se borra al publicar y se conserva si Facebook falló (reintento).
  Preloader en todo (velo, barra, botón "Publicando…"). OJO Playwright: el
  Chromium del sandbox no decodifica H.264 (duración 0 con .mp4); probar con
  .webm. Test `test_video_se_sube_a_la_torre_y_se_publica_por_trozos`.
  **REDACTOR CON IA (queja del director, 24-sep-2026: "todos los posts son la
  misma temática, todos dicen llegó Pichangol; acá debe interactuar la IA
  para que sea más natural"):** `post_redes.redactar(cancha, tono, enfoque,
  tema, evitar)` + `POST /admin/api/redes/pichangol/redactar`. Chip
  "✨ Redactar con IA" es la plantilla POR DEFECTO del pane (las fijas
  siguen): controles de TONO (cercano/divertido/informativo/motivador),
  ENFOQUE (`ENFOQUES`: auto, beneficio, local, comunidad, tip, finde, promo,
  duenos, academia, humor, historia), "Algo que quieras que mencione" (texto
  del operador) y "🔁 Otra versión". Motor = Anthropic (`ANTHROPIC_API_KEY`
  + `MARKETING_MODEL`, el mismo del CM de academias) con `_SYSTEM_REDACTOR`
  (español natural, 0-3 emojis, un CTA, 3-6 hashtags con #pichangol, solo
  HECHOS del local vía `_contexto_local`: nombre, zona, deportes, precio con
  moneda del país, horario, país por `pais_de_coordenadas`; prohibido
  "¡Llegó Pichangol!" salvo pedido). ANTI-REPETICIÓN: se le pasan
  `recientes_no_repetir` (título + 1.ª línea de los últimos 10 del historial
  + lo generado en la sesión, `evitar`) y `enfoques_recientes`;
  `_elegir_enfoque` en "auto" evita los últimos 4 enfoques publicados (el
  historial guarda `enfoque` y `fuente`). Sin llave o si el modelo falla →
  `_banco` (variantes por enfoque con los datos reales, humor según el
  deporte) rotando a otro enfoque antes de repetir; un enfoque pedido a mano
  se respeta. Topes: título ≤36 (va sobre la foto), subtítulo ≤80, etiqueta
  ≤14. Test `test_redactor_ia_varia_el_enfoque_y_no_repite_lo_publicado`.
  **PULIDO DE VIDEO "ESTILO CAPCUT" EN CASA + SUBTÍTULOS WHISPER (plan
  aprobado por el director, 24-sep-2026, puntos 1 y 2; CapCut NO tiene API
  pública):** `marketing/video_pulido.py`. Con el video ya subido, el pane
  muestra "✨ Pulir con estilo Pichangol": formato (vertical 9:16 · cuadrado
  · original), Logo (marca de agua `_png_marca`), Intro 1,2 s (`_png_intro`),
  Rótulo con el título (`_png_rotulo`, 0,6-5,1 s), Cierre 3 s con título y
  www.pichangol.app (`_png_cierre`), Subtítulos automáticos y música original
  (`musica.generar_pista`) si el video no trae audio. Todo con el FFmpeg
  empaquetado de `imageio-ffmpeg` (johnvansickle static 7.0: tiene `ass`/
  `subtitles`, `gblur`, `concat`, `loudnorm`, `amix`; NO tiene `drawtext`,
  por eso los textos de marca son PNG de Pillow que se superponen). Encuadre
  que no calza → fondo desenfocado (`split` + `gblur=38` + overlay centrado);
  audio `loudnorm I=-16`; H.264 veryfast CRF 22 + AAC 128k + faststart, 30
  fps; intro/cierre = imagen en bucle + `aevalsrc` silencio → `concat`.
  **Subtítulos:** `transcribir()` extrae el audio (mono 16 kHz MP3 48k) y
  llama a Whisper (`OPENAI_API_KEY`, `WHISPER_MODEL`=whisper-1,
  `verbose_json` con `timestamp_granularities[] = word + segment`);
  `partir_segmentos` deja frases ≤6 palabras / ≤4 s; `escribir_ass` genera
  ASS con DM Sans (`fontsdir=marketing/assets`), caja oscura (BorderStyle 3)
  y la palabra en curso en LIMA con karaoke `\k` cuando hay tiempos por
  palabra (estilo Plano si no). El operador CORRIGE los textos en la torre
  ("✏️ Corregir subtítulos" → "🔁 Regenerar con mis correcciones"; una línea
  editada pierde el resaltado por palabra). Trabajo en hilo
  (`iniciar_trabajo`, progreso real de `-progress pipe:1`), endpoints
  `POST /admin/api/redes/pichangol/video/{id}/pulir` (409 si ya corre o si
  piden subtítulos sin llave), `GET …/estado` (sondeo cada 1,5 s),
  `GET …/archivo?cual=pulido|original` (la torre lo pide con fetch +
  cabecera y lo muestra como blob; un `<video src>` no puede mandar el
  token). El pulido queda junto al temporal (`<id>_pulido.mp4`,
  `anotar_video(pulido=, pulido_info=, transcripcion=)`); publicar usa la
  pulida salvo `usar_pulido=false` (radio "Publicar la pulida / el
  original"); historial con `pulido` y `subtitulos`. Un clip de 4 s se pule
  en ~6 s; el sondeo muestra fase y %. Test
  `test_pulido_estilo_pichangol_con_subtitulos_whisper` (renderiza de verdad
  con FFmpeg; Whisper simulado). **Música DE FONDO o PROTAGONISTA (pregunta
  del director, sep-2026):** chips "🎵 Música" Automática · De fondo ·
  Protagonista · Sin música + "Estilo" Chill · Enérgica · Épica en el pulido
  (`musica_modo` + `mood` en `PulirVideoRequest`, validados contra
  `video_pulido.MODOS_MUSICA/MOODS_MUSICA`). `video_pulido.mezcla_musica(
  tiene_audio, opciones)` decide volúmenes: fondo = 0.16 bajo la voz (0.55
  sola si es mudo), protagonista = música 0.8 y audio original a 0.22 de
  ambiente, no = solo el original (un mudo queda con pista en silencio,
  Facebook prefiere que exista), auto = fondo con voz / protagonista mudo.
  `musica: bool` sigue por compatibilidad; el agente usa `auto` con mood
  `energetico` (jugadores) / `chill` (dueños). Backlog del plan: (3) plantillas en la nube
  (Shotstack/Creatomate) si se quieren transiciones vistosas, (4) voz en off
  ElevenLabs, (5) IG Reels con el mismo video.
  **El entorno de Claude NO alcanza Storage de Supabase ni bancos de
  fotos (proxy 403): las piezas con fotos reales se componen en el backend.**
  **AGENTE DE MARKETING 24×7 (pedido del director, 24-sep-2026: "agentes de
  marketing que vivan 24×7, un creativo y un community manager, estratega
  comercial, que publiquen todos los días a las 7:00 am promocionando
  Pichangol —descargar la app / reservar en la web— e incitando a los dueños
  a administrar sus canchas"):** `marketing/agente_redes.py` + tarjeta
  "🤖 Agente de marketing 24×7" arriba del pane de Facebook. **REGLA del
  director (24-sep-2026, tras ver un borrador con la primera academia): la
  publicidad es de la MARCA Pichangol (la app y la web), NUNCA de un local
  por defecto; más adelante solo los locales PRO que paguen suscripción
  tendrán publicidad aquí.** Por eso: el plan base no lleva el enfoque
  "local" (`PLAN_DEFAULT`: lun beneficio · mar DUEÑOS · mié historia · jue
  tip · vie finde · sáb comunidad · dom DUEÑOS), el `tema` que viaja al
  redactor dice "no menciones ningún local", la IMAGEN es arte de marca
  (`_arte_marca`: `arte_ia.fondo_para(deporte_del_día, semana_ISO, tema)`,
  fotorrealista sin texto ni logos, cacheado en Storage por clave; sin
  proveedor → `static/brand/portada_facebook.png`; en la receta queda
  `brand:arte` y se recompone con la fecha del borrador) y `_locales()`
  devuelve SOLO locales verificados con foto cuyo dueño tiene
  `stores.pro_activo(dueno)` (la `muestra` de `_redes_canchas` ahora trae
  `dueno`). Un local Pro entra únicamente con la casilla "Destacar locales
  Pro" (`agente_fb_destacar_pro`, apagada por defecto) y en el enfoque
  "local"; sin eso, "local" cae a "beneficio". **Estratega**
  (`planificar`): plan editorial SEMANAL editable en la torre (audiencia
  `jugadores|duenos`, enfoque o "auto"), objetivo comercial por audiencia
  (`AUDIENCIAS[..]["objetivo"]`), rotación de locales Pro
  (`agente_fb_ultimo_local`). **Creativo** (`crear_pieza`): arte de marca
  (o fotos del local Pro destacado) + `post_redes.redactar` (IA, sin
  repetir) + `componer` 1080². **Community
  manager** (`tick` cada 60 s desde el cron de `main.py`
  `_iniciar_cron_agente_redes`): si `agente_fb_activo=1`, hora local ≥
  `agente_fb_hora` (zona `agente_fb_zona`: Lima/La_Paz/Guayaquil, ZoneInfo
  con fallback a offset fijo) y `agente_fb_ultimo_dia` ≠ hoy → `ejecutar()`:
  modo `auto` publica (`origen agente_auto`) o modo `aprobar` deja un
  BORRADOR (receta sin bytes en `stores.agente_fb.borradores`, snapshot; la
  imagen se recompone al verla/aprobarla); si Facebook rechaza queda como
  borrador con `motivo` y NO cuenta el día (reintenta al aprobar). Si el
  backend estuvo caído a las 07:00, publica al volver el mismo día
  (`pendiente_hoy`). Bitácora `stores.agente_fb.corridas`. Torre: activo,
  hora, zona, modo, tono, plan por día, "📝 Generar borrador ahora", "📣
  Publicar ahora" (cuenta como la de hoy), borradores con Ver pieza / editar
  título-subtítulo-texto / 🔁 Otra versión / ✅ Aprobar y publicar / 🗑
  Descartar. Endpoints `GET/POST /admin/api/redes/agente`, `POST …/correr`,
  `GET …/borrador/{id}/imagen`, `POST …/borrador/{id}/editar|aprobar|
  descartar|regenerar`. Config en `stores.config` claves `agente_fb_*`
  (arranca PAUSADO: el director lo enciende en la torre). Historial de
  publicaciones con `fuente: agente`, `audiencia`, `origen`. Test
  `test_agente_marketing_24x7_publica_a_las_7_y_alterna_audiencias` (reloj
  simulado con `_ahora`). Backlog: Instagram con la misma pieza, métricas
  de alcance por post (insights de Graph) para que el estratega aprenda.
  Portada de la página: `tool/portada_facebook.py` →
  `static/brand/portada_facebook.png` (1640×720). Test `test_redes_pichangol.py`.
  **GOOGLE FOTOS = BIBLIOTECA DE MARCA + VIDEOS CON MÚSICA (pedido del
  director, 24-sep-2026: "quiero enlazar mi Google Fotos para que desde ahí
  agarres las fotos y videos y hagas el post; ojo, los videos deben tener
  música"):** `marketing/biblioteca.py`. Google CERRÓ en 2025 la lectura de
  la biblioteca completa por API: una app solo lee lo que el usuario ELIGE en
  el selector oficial (**Google Photos Picker API**). Flujo: (1) **Conectar**
  una vez: OAuth con el MISMO cliente "Aplicación web" del login
  (`GOOGLE_WEB_CLIENT_ID` + nueva env `GOOGLE_WEB_CLIENT_SECRET`), scope
  `photospicker.mediaitems.readonly`, `state` firmado HMAC 10 min (el
  callback `GET /admin/api/redes/biblioteca/google/callback` vuelve SIN
  cabecera de admin; la firma es la prueba); el *refresh token* se guarda
  CIFRADO en `stores.config[gfotos_refresh_cifrado]` (Fernet vía
  `redes.cifrar`, como el de Facebook) + `gfotos_cuenta`. **Setup por
  ambiente (manual del director):** `GOOGLE_WEB_CLIENT_SECRET` en Railway,
  habilitar "Google Photos Picker API" en el proyecto de Google Cloud y
  registrar la URI de redirección `{PUBLIC_BASE_URL}/admin/api/redes/
  biblioteca/google/callback` en el cliente OAuth (QAS `https://pg.ebim.pe/
  …`, PRD `https://www.pichangol.app/…`); sin secreto la sección lo explica y
  `/autorizar` responde 409. (2) **Elegir**: `POST …/google/sesion` abre una
  sesión del Picker (`pickerUri` en otra pestaña), la torre sondea `GET
  …/google/sesion/{id}` y, cuando `mediaItemsSet`, `importar_sesion` DESCARGA
  cada elemento con el token (foto `=w2048-h2048`, video `=dv`; las URLs de
  Google caducan en ~1 h) y lo SUBE a Storage `canchas/marca/biblioteca/
  bm_<id>.jpg|mp4` (`almacen.subir(max_bytes=)`, tope video
  `BIBLIOTECA_VIDEO_MAX_MB`=150); catálogo en `stores.biblioteca_marca`
  (snapshot; `google_id` evita duplicados; `usos`/`ultimo_uso`); cierra la
  sesión del Picker. (3) **Usar**: sección "📷 Google Fotos · biblioteca de
  marca" bajo el paso 1 del pane (Conectar / Elegir en Google Fotos /
  Quitar; una foto se marca para el collage, un video "▶ Usar video" →
  `POST /admin/api/redes/pichangol/video/desde-biblioteca/{id}` lo copia al
  flujo de video temporal, con la casilla "🎵 Música de fondo" ENCENDIDA por
  defecto en el pulido). El **agente 24×7** prefiere la biblioteca sobre el
  arte IA: `crear_pieza` → `elegir_fotos` (las MENOS usadas primero, 3 para
  jugadores / 1 para dueños) y, en **días de video** (`DIAS_VIDEO` = jue/vie/
  sáb) con `agente_fb_videos != nunca` (casilla "Videos con música"),
  `elegir_video(14)` = un video sin usar en 14 días → `render_video` =
  `video_pulido.pulir` cuadrado con logo, intro, rótulo, cierre y **`musica:
  True` SIEMPRE** (música original `musica.generar_pista`; si el clip trae
  audio se mezcla bajito) → `publicar_video_facebook`; póster para la torre
  = frame + marca (`_poster_video`). Sin video disponible → foto de la
  biblioteca; sin biblioteca → arte IA → portada. La receta guarda
  `biblioteca_ids`/`video_id` y `_publicar_pieza` hace `marcar_uso` solo si
  Facebook aceptó; historial con `tipo: video`, `musica`, `biblioteca`.
  Acceso revocado (`invalid_grant`) → se desconecta solo y pide reconectar;
  desconectar conserva lo importado; quitar borra también de Storage. Test
  `test_biblioteca_google_fotos_importa_y_el_agente_publica_video_con_musica`
  (Google simulado, FFmpeg real con clip mudo → sale con audio).
  **UX DEL PANE = ASISTENTE POR PASOS (queja del director, 24-sep-2026: "me
  confundo mucho, se me hace difícil navegar en la pantalla"):** el pane
  "Publicar en Facebook" (`renderRedes`) ya no es una página larga sino una
  tarjeta "📣 Redes de Pichangol" con PESTAÑAS (`redesUI.tab`, recordado en
  `localStorage` `pichangol_redes_ui`): **✍️ Publicar ahora** = asistente de
  4 pasos tipo acordeón (`.rd-paso`, uno abierto a la vez, cabecera con
  número/✓ + resumen + "Editar", botones Siguiente/←): 1 Contenido (tiles
  📷 Fotos / 🎬 Video + "De dónde": Google Fotos · Fotos de un local · Mi
  computadora; tira "Elegidas n/4"; al elegir un video de la biblioteca o
  terminar de subir uno salta solo al paso 2), 2 Estilo (fotos: formato,
  etiqueta, pie; video: `pulidoHtml` con 🎵 Música y Estilo), 3 Texto
  (plantilla/IA, título, subtítulo, texto) y 4 Revisar y publicar (botones +
  `rd_msg`); vista previa sticky a la derecha. **🤖 Agente 24×7** (`#rd_agente`),
  **🕘 Historial** (completo) y **🔌 Conexiones** (estado + token de Facebook +
  guía, Google Fotos conectar/elegir/desconectar + gestión con ✕, motores del
  ambiente). Píldoras de estado en la cabecera (Facebook / Google Fotos) que
  llevan a Conexiones. TODOS los inputs (`rd_titulo`, `rd_etq`, `rd_formato`…)
  quedan SIEMPRE en el DOM (pasos/pestañas ocultos con `display:none`), porque
  `renderRedes` re-lee sus valores en cada repintado. `renderBiblioteca` pinta
  en tres contenedores (`#rd_biblioteca` fotos, `#rd_biblioteca_videos`,
  `#rd_biblioteca_con`) y los mensajes van a `.rd-bib-msg` (`bibMsg`). OJO:
  la cabecera del paso es `<div class="rd-h">`, NO `<header>` (el CSS global
  de la torre pinta `header b` en blanco y los títulos desaparecían).
  **MI MÚSICA DESDE GOOGLE DRIVE (pedido del director, 24-sep-2026: "subo mi
  música en una carpeta de mi Google Drive y desde ahí la elijo"; Spotify NO
  sirve: su API no entrega audio y Facebook silencia música comercial):**
  `marketing/musica_drive.py`. (1) **Conectar Drive** = OAuth INCREMENTAL con
  el mismo cliente de Google Fotos (`biblioteca.url_autorizacion(scopes_extra=
  [drive.readonly])`, `include_granted_scopes`; los scopes concedidos se guardan
  en `stores.config[gfotos_scopes]` al canjear el código y `musica_drive.
  conectado()` exige el de Drive; scope RESTRINGIDO de Google → en modo
  pruebas vale para los usuarios de prueba). (2) **Carpeta**: enlace
  `…/folders/<id>` o búsqueda por nombre (`buscar_carpetas`, Drive `files.list`
  de carpetas); `elegir_carpeta` valida `mimeType` de carpeta y guarda
  `gdrive_musica_carpeta[_nombre]`. (3) **Sincronizar** (`sincronizar`): lista
  los audios de la carpeta Y SUS SUBCARPETAS (el director organiza por
  género: Musica/Cumbia, Musica/Rock en español…; `listar_audio` recursivo,
  ≤3 niveles, cada pista con `carpeta` = subcarpeta; mp3/m4a/wav/ogg/aac/flac
  por mime o extensión, tope `MUSICA_PISTA_MAX_MB`=30), descarga con
  `files/{id}?alt=media` los
  nuevos o con `md5Checksum` distinto, los sube a Storage
  `canchas/marca/musica/mm_<id>.<ext>` y QUITA del catálogo (y de Storage)
  los que ya no están en Drive; catálogo `stores.musica_marca` (snapshot,
  `usos`/`ultimo_uso`). (4) **Usar**: `PulirVideoRequest.musica_pista` (id) →
  el endpoint resuelve `musica_ruta` (copia local desde Storage,
  `descargar_a_temporal`) y `video_pulido.pulir` la mete con `-stream_loop -1`
  (bucle si es más corta; `amix duration=first` la corta) con fundidos y el
  volumen del modo (fondo/protagonista) en vez de `generar_pista`; el agente
  24×7 (`planificar` → `elegir_pista` = la menos usada; receta `musica_id`/
  `musica_nombre`; `marcar_uso` solo si Facebook aceptó; historial
  `musica_nombre`) usa la pista propia y, sin pistas, la sintetizada. Torre:
  Conexiones → "🎵 Mi música · carpeta de Google Drive" (`renderMusica`,
  conectar, enlace/buscar carpeta, Sincronizar, lista con `<audio controls>` y
  ✕ que no toca Drive), paso 2 del video → "Pista" (`#rd_pista`: Original
  sintetizada, `optgroup` por subcarpeta con "🎲 Cualquiera de <género>" =
  `carpeta:<nombre>` y "🎲 Cualquiera de mis pistas" = `cualquiera`, que
  `musica_drive.resolver_pista` convierte en la menos usada; con pista se
  oculta "Estilo"),
  píldora "● Mi música · N pistas". Endpoints `GET /admin/api/redes/musica`,
  `GET …/musica/google/autorizar`, `GET …/musica/carpetas?q=`, `POST
  …/musica/carpeta {enlace}`, `POST …/musica/sincronizar`, `POST
  …/musica/{id}/quitar`. Test `test_mi_musica_desde_google_drive_en_videos_y_
  agente` (Drive simulado; FFmpeg real mezcla un WAV en bucle sobre un video
  mudo y se verifica con volumedetect). Backlog: música con licencia por API
  (Mubert / ElevenLabs Music) como catálogo de estilos.
  **DESDE QUÉ SEGUNDO ARRANCA LA PISTA + FOTOS → VIDEO CON MOVIMIENTO
  (pedido del director, 24-sep-2026: "hay veces que la música tarda 2 o 3
  segundos en sonar… y me gustaría trabajar con fotos para que salgan
  estilos con movimiento, CapCut o similar"):** (1) `PulirVideoRequest.
  musica_desde` (segundos, 0-600): `video_pulido.recortar_pista` corta la
  pista ANTES del bucle (`-ss`), así el video arranca ya con música. La
  torre SUGIERE el valor: al sincronizar Drive, `musica_drive._inicio_
  sugerido` corre `video_pulido.detectar_inicio` (FFmpeg `silencedetect`,
  umbral −35 dB, hasta 15 s) y guarda `inicio_sugerido` por pista; el paso 2
  del video muestra "Empieza en el segundo [n]" (`#rd_pista_desde`,
  `musInicioSugerido`) con "📍 Usar donde está el reproductor"
  (`pulDesdeReproductor` toma `currentTime` del `<audio>` de la vista
  previa). El agente 24×7 manda `musica_desde = inicio_sugerido` de la
  pista elegida. (2) `marketing/foto_video.py::generar(fotos, salida,
  formato, segundos)`: Ken Burns (zoom/paneo lentos con ease in-out, 5
  movimientos rotando), fundido desde negro, cruces de 0,5 s entre fotos y
  cierre a negro; frames de Pillow enviados por pipe a FFmpeg (rawvideo →
  H.264 CRF 22, 30 fps, sin audio); formatos `vertical` 1080×1920 (Reels),
  `cuadrado` 1080², `horizontal` 1280×720; hasta 10 fotos, 1,5-6 s por
  foto. `POST /admin/api/redes/pichangol/video/desde-fotos {fotos (URLs o
  data URLs), formato, segundos}` deja el clip como VIDEO TEMPORAL
  (`anotar_video(desde_fotos=n)`) y entra al mismo flujo de pulido (logo,
  intro, rótulo, cierre, música). En el paso 1 del asistente, con fotos
  elegidas, botón "🎬 Convertir estas fotos en un video con movimiento" +
  selects formato / s por foto (`fotosAVideo`, `fvOcupado`); al terminar
  salta solo al paso 2 con `redesUI.tipo='video'`. Con pista propia el pie
  del pulido recuerda tener licencia para Facebook. Test
  `test_fotos_a_video_con_movimiento_y_pista_desde_el_segundo` (3 fotos →
  clip real de ~8 s; pulido con `musica_desde=1.0` → la pista de prueba
  con 1 s de silencio ya suena desde el arranque, volumedetect). Backlog:
  transiciones vistosas (Shotstack/Creatomate), plantillas de texto
  animado, voz en off.
- **DATOS DE LA EMPRESA CONFIGURABLES DESDE LA TORRE (pedido del director,
  sep-2026):** razón social, tipo y número de documento fiscal (RUC/NIT),
  dirección, ciudad corta, **WhatsApp POR PAÍS** (Perú, Ecuador, Bolivia:
  claves `contacto_whatsapp_pe|ec|bo`, las MISMAS que ya usaba el APK vía
  `reclamos.contacto_whatsapp(pais)` → una sola fuente app+web; el pane viejo
  "Contacto WhatsApp" se fusionó aquí), correo de contacto, correo de
  privacidad (opcional; vacío = el de contacto) y horario viven en
  `stores.config` (claves `empresa_*`, defaults en `CONFIG_DEFAULT`) y se
  editan en la torre `/admin` → Comunicación → **"🏢 Datos de la empresa"**
  (`GET/POST /admin/api/empresa`, valida correo/WhatsApp local 7-10 dígitos/
  obligatorios). Un país sin número NO se muestra en la web; con varios, la
  tarjeta Contacto lista uno por línea con bandera SVG y hay un botón
  "WhatsApp Perú / Ecuador / Bolivia" por país. Migración única en
  `Stores.load_state` (`empresa_wa_migrado`): los snapshots viejos tenían
  Perú vacío y se siembra con el número que ya estaba publicado. Fuente
  única: `backend/growth/empresa.py` (`datos()` ya escapado + derivados
  `whatsapps`, `wa_url`, `whatsapp_bonito`, `anio`; `rellenar(html)`
  sustituye los marcadores `{{EMPRESA}} {{DOC_ETIQUETA}} {{RUC}} {{DIRECCION}}
  {{CIUDAD}} {{WA_URL}} {{WHATSAPP}} {{WHATSAPP_LISTA}} {{WA_BOTONES}}
  {{CORREO}} {{CORREO_PRIVACIDAD}} {{HORARIO}} {{ANIO}}`). Lo
  consumen: `legal/home.html` (secciones Contacto/Términos/Privacidad/Libro
  que la portada anida vía `web/marca.py`), el pie de TODAS las páginas web
  (`ui.footer`), `/legal/*` (`legal/router.py`, `CONTACTO` ahora es dinámico),
  la respuesta de `POST /reclamaciones` y los textos "Dudas:" del checkout,
  Mis reservas y el comprobante. **Nunca volver a escribir RUC/correo/
  teléfono a mano en HTML**: cada ambiente (QAS y PRD) tiene los suyos en su
  snapshot y el director los cambia sin publicar código. Test
  `test_datos_de_la_empresa_configurables_desde_la_torre`.
- **OBSERVACIONES DE CULQI AL AFILIAR www.pichangol.app (22-sep-2026) y cómo
  se cubrieron:** (1) **Libro de Reclamaciones "no implementado de forma
  correcta"** → antes solo era una sección anclada (`/#reclamaciones`) al
  fondo del explorador; ahora tiene PÁGINA PROPIA `GET /libro-de-reclamaciones`
  (alias `/legal/libro-de-reclamaciones`, `legal/router.py::
  libro_de_reclamaciones`, `ui.shell` con cabecera y pie) con el formato de
  hoja del D.S. 011-2011-PCM: distintivo rojo `ui.LIBRO_SVG`, datos del
  proveedor (razón social, RUC, domicilio, correo de la torre), consumidor
  (+ `c_apoderado` si es menor), bien contratado, detalle/pedido, texto legal
  (no impide denunciar ante INDECOPI; 15 días hábiles prorrogables), y tras
  registrar (`POST /reclamaciones`, mismo endpoint) muestra la HOJA completa
  con número y fecha, "Observaciones del proveedor: pendiente" y botón
  "Imprimir / guardar copia" (`window.print`, CSS `@media print` oculta
  cabecera/pie/formulario). La sección de la portada sigue y enlaza a la
  página. (2) **Política de cambios y devoluciones con razón social
  explícita** → `GET /legal/devoluciones` (reservas con `WEB_CANCELACION_
  HORAS`, matrículas, marketplace 7 días, saldo/Pro, cómo pedirla, mismo
  medio ≤7 días hábiles); la sección `#devoluciones` de `home.html` nombra a
  `{{EMPRESA}}` y enlaza. (3) **Términos visibles** → `/legal/terminos` suma
  "3-bis. Compras en la web" (precio visible, Culqi, comprobante, Libro) y
  el pie + menú ☰ enlazan Términos / Devoluciones / Libro (páginas propias,
  ya no anclas). (4) **Redes sociales** → la web NO tenía íconos; ahora
  `empresa.REDES` (instagram/facebook/tiktok/youtube) son campos de la
  torre → Comunicación → Datos de la empresa (`empresa_instagram|facebook|
  tiktok|youtube`, URL oficial o @usuario, `_url_red` valida el dominio) y
  el pie muestra "Síguenos" + ícono SOLO de las configuradas
  (`ui.redes_pie`, `empresa.redes()`); sin configurar, ningún ícono (Culqi
  rechaza íconos vacíos). **Facebook tiene RESPALDO automático (24-sep-2026,
  el director pegó `facebook.com/search/top?q=pichangol`, que es una
  BÚSQUEDA, no la página):** si `empresa_facebook` está vacío,
  `empresa.facebook_conectada()` enlaza la página desde la que PUBLICA la
  torre (`FB_PAGE_ID`): el `link` real que devuelve Graph (lo guarda
  `post_redes.estado_pagina` en `stores.config[fb_page_link]` al abrir el
  pane de Facebook, persistido al instante) o, mientras no se consulte,
  `facebook.com/<id>`. `_url_red` RECHAZA enlaces `search/`, `login/`,
  `sharer/`, `hashtag/`… (no son la página). Los SVG viven en `ui.RED_SVG`
  (router/academia los reusan). (5) **Botón de compra funcional** → la causa real era que PCG-PRD
  tenía 0 canchas públicas y `CULQI_PUBLIC_KEY` vacía (ver "Culqi en PRD"):
  sin canchas reservables ni llave, el revisor no ve ningún checkout. Hay que
  tener al menos una cancha VERIFICADA con dueño en PRD (y la academia con
  matrícula). Test `test_requisitos_culqi_libro_devoluciones_terminos_y_redes`.
- **Panel web `/admin` = TORRE DE CONTROL del operador (SaaS).** Página HTML
  self-contained, co-marca **Pichangol + EBIM** (solo aquí), protegida por
  **`ADMIN_PANEL_TOKEN`** (header `X-Admin-Token`, no viaja en URL). Endpoints
  `/admin/api/*`. **SEGURIDAD DEL LOGIN (pedido del director, 24-sep-2026:
  "esta dirección es crackeable"; `propiedad/admin_auth.py` +
  `panel.py`):** (1) **Verificación en dos pasos TOTP** (RFC 6238, apps
  Google/Microsoft Authenticator/Authy; sin dependencias nuevas): con
  `ADMIN_2FA=1` (default; `0` = corte de emergencia) `POST /admin/api/login`
  devuelve, tras usuario+contraseña, un PRE-token `p1.` de 5 min (NO sirve
  como sesión) y el paso: `enrolar` (1.ª vez: `secreto`, `otpauth`, `qr`
  data URL vía lib `qrcode`) o `codigo`; `POST /admin/api/login/2fa {pre,
  codigo, recordar}` valida el código (±30 s, sin reuso del mismo contador),
  al enrolar guarda el secreto CIFRADO (`stores.config[admin_2fa_<correo>]`,
  Fernet con `META_TOKEN_KEY` vía `redes.cifrar`) y devuelve 8 CÓDIGOS DE
  RECUPERACIÓN `XXXX-XXXX` de un solo uso (se guarda solo su SHA-256; la
  torre los muestra UNA vez con Copiar/Descargar .txt); "Confiar en este
  dispositivo 30 días" = token firmado `d1.` en `localStorage`
  `pichangol_admin_dev` que el login manda en `dispositivo` y salta el 2.º
  paso; `olvidar_dispositivos` sube un epoch por usuario que invalida los
  emitidos antes. (2) **Anti fuerza bruta real:** la IP sale de
  `X-Forwarded-For` (Railway termina TLS en su proxy; antes `request.client`
  era SIEMPRE el proxy y el bloqueo era para todos o para nadie) y se bloquea
  por IP **y por usuario** (5 fallos → 60 s, se duplica cada racha hasta
  15 min), también en el 2.º paso. (3) **Bitácora** `stores.admin_accesos`
  (últimos 200: login_ok, clave_mala, 2fa_mal, bloqueado, enrolado…, con IP;
  línea `[admin]` en logs). (4) **Cabeceras** en el middleware de `main.py`:
  HSTS, nosniff, Referrer-Policy en todo; en `/admin*` además
  `X-Frame-Options: DENY`, Permissions-Policy y `Cache-Control: no-store`
  en la API. (5) "Entrar con token de administrador" ya NO se ofrece en la
  pantalla cuando hay usuarios (`GET /admin/api/gate`); el token clásico
  sigue valiendo en la cabecera para scripts y como último recurso. (6)
  `/web/foto?refrescar=1` ya no acepta el token en la URL (queda en logs):
  solo cabecera `X-Admin-Token`. Torre: Mantenimiento → **"🔐 Seguridad de la
  torre"** (`GET /admin/api/seguridad`): estado de mi 2.º paso, "Generar
  códigos de recuperación nuevos" (`POST …/seguridad/2fa/recuperacion`, pide
  un código vigente), "Olvidar mis dispositivos" (`…/dispositivos/olvidar`),
  tabla de operadores con "Restablecer 2 pasos" (`…/2fa/restablecer
  {correo}`: perdió el teléfono → vuelve a enrolar; también con el token
  clásico desde curl) y últimos accesos. Usuarios siguen en
  `ADMIN_PANEL_USUARIOS`. Tests en `test_admin_login.py`. Aquí el operador aprueba/rechaza reclamos y configura el **modo
  de aprobación**: `marcha_blanca` (aprobar activa al instante) | `nuevo_flujo`
  (exige validación en sitio). Global + override por cancha (`/admin/api/modo`,
  `/admin/api/modo/cancha`; lógica en `reclamos` + `stores.modo_aprobacion`).
  Cada tarjeta muestra **fecha/hora** y un **mapa de desde dónde se envió la
  solicitud** (GPS del dispositivo). El operador puede **exigir ubicación al
  reclamar** (`/admin/api/ubicacion`, `config.exigir_ubicacion_reclamo`): si se
  activa, sólo se puede **Aprobar** cuando ese GPS está a ≤
  `RECLAMO_UBICACION_MAX_M` (150 m) de la cancha (anti-fraude "estás en el lugar").
  Ver `docs/flujo-reclamo-propiedad.md`.
  > **Separación de responsabilidades:** el **APK** es para **jugadores y dueños
  > de cancha** (+ rol de campo "Verificador"); **toda la administración del SaaS**
  > (aprobaciones, configuración) vive en la **torre de control web**, no en el APK.
  > **Auth:** los endpoints ADMIN de `propiedad/router.py` (`/reclamo/{id}/triage`,
  > `/aprobar`, `/activar`, `GET /reclamos`, `/config/modo*`, `/aprobar-manual`) y
  > `PUT /config/incentivos/{clave}` exigen **`X-Admin-Token`** (`_require_admin`,
  > fail-closed 503 sin token). Público (app del dueño): `POST /reclamo`,
  > `GET /reclamo/{cancha_id}` (estado), `/lugar-reclamado`, `/otp/*`,
  > `/reclamo/validar` (validador, protegido por código+GPS). Aprobación por
  > WhatsApp usa `aprobar_por_codigo` (firma Twilio), no el endpoint HTTP.
- **ESPACIOS EN `LANDING_BASE_URL`/`PUBLIC_BASE_URL` (caso real QAS,
  25-sep-2026: "Ver afiche" llevaba a `https://www.pichangol.app%20/c/…`,
  ERR_NAME_NOT_RESOLVED):** la variable de Railway QAS tenía el dominio de PRD
  con un espacio al final. Ahora `config.url_limpia()` normaliza ambas al
  leerlas (sin espacios ni barra final, en cualquier orden) y
  `anfitrion_campeonatos._base_url()` / `marketing.router._base_landing`
  la usan; QAS quedó con `LANDING_BASE_URL=https://pg.ebim.pe` (como manda
  la estrategia de ambientes). Test
  `test_enlaces_publicos_sin_espacios_aunque_la_variable_los_traiga`.
- **`PUBLIC_BASE_URL` por ambiente (trampa resuelta sep-2026):** es la base
  de TODAS las URLs que el backend le entrega a terceros para volver (retorno
  y cancelación de PayPhone, callback de Libélula, página puente `/pagos/ec/ir`,
  media del CM). QAS (`pg-backend`) DEBE ser `https://pg.ebim.pe` y PRD
  (`pg-backend-prd`) `https://www.pichangol.app`. QAS quedó con el dominio de
  marca tras moverlo a PRD y todos los retornos de pasarela de pruebas caían en
  producción (que no conoce el pago) → PayPhone "No autorizado" + reversa a
  los 5 min. Al registrar dominios autorizados en una pasarela, registrar el
  host de `PUBLIC_BASE_URL` de ESE ambiente.
- **Config (env, `config.py`):** `ADMIN_PANEL_TOKEN`, `FACTILIZA_API_TOKEN`,
  `PICHANGOL_ADMIN_WHATSAPP`, `TWILIO_*`, `WHATSAPP_*`, `OTP_CANAL_PREFERIDO`
  (`whatsapp|twilio_whatsapp|sms`), `VALIDADOR_ACTIVA_AUTOMATICO`,
  `RECLAMO_VALIDACION_GPS_MAX_M=150`, `RECLAMO_UBICACION_MAX_M=150`, `DATABASE_URL`,
  `LIBELULA_APPKEY` (Bolivia), `PAYPHONE_TOKEN` + `PAYPHONE_STORE_ID`
  (Ecuador; se sacan en PayPhone Business → Developer → Aplicaciones; sin
  ambos el módulo queda inactivo y `/pagos/ec/config` responde
  `disponible:false`). PayPhone exige CONFIRMAR cada cobro antes de 5 min o
  lo revierte: lo hace `/pagos/ec/retorno` al instante y, de respaldo, el APK
  manda el `transaction_id` al consultar `/pagos/ec/pago/{id}`.
  **Persistencia en GET (trampa, sep-2026):** el middleware de `main.py`
  solo guarda el snapshot tras POST/PUT/DELETE; los RETORNOS de pasarela
  llegan por GET (el navegador del cliente vuelve) → todo handler GET que
  mute plata debe llamar `pagos/router.py::_persistir_ahora()` (lo hacen
  `/pagos/ec/retorno`, `/pagos/ec/pago/{id}` y `/pagos/ec/cancelado`). Se
  perdió la primera recarga real de PayPhone por esto.
  `APP_API_KEY` (clave app↔backend: si está seteada, los endpoints PÚBLICOS de
  `propiedad/router.py` exigen la cabecera `X-App-Key` — solo el APK oficial la
  trae; vacía = no se exige, para rollout gradual). Debe coincidir con el
  dart-define `APP_API_KEY` del APK. `CM_REQUIERE_PRO` (candado del community
  manager con IA: si `1`, sólo un correo con **Pichangol Pro** vigente
  —`stores.pro_activo(email)`— puede generar post/reel o activar el CM;
  `marketing/router.py:_require_pro` responde **402 `requiere_pro`**. Fail-open:
  apagado por defecto y no bloquea a APKs que no mandan `email` — sólo a quien SÍ
  se identifica y no es Pro. El APK manda `email` y ante 402 ofrece activar Pro).
- **Recargas por QR (Yape directo) — código HECHO, EN STANDBY (decisión del
  director ago-2026):** NO activar hasta tener un **QR de Yape EMPRESA a
  nombre de Pichangol/EBIM** (un QR personal mata la confianza). El flujo
  completo ya está: el usuario yapea al QR, sube su constancia
  (`RecargaQrScreen`, bucket `canchas/recargas/`) y el OPERADOR
  aprueba/rechaza en la torre (`/admin` → Cobros → Recargas QR): al aprobar
  se acredita el saldo (pago `recarga`, medio `yape_qr`) y llega push vía
  `pichangol_avisos`. Mientras las envs de Railway estén VACÍAS, la opción
  queda OCULTA en el APK (así se queda por ahora). Para activar cuando exista
  el Yape Empresa: `RECARGA_YAPE_QR_URL` (imagen del QR) +
  `RECARGA_YAPE_NUMERO` + `RECARGA_YAPE_NOMBRE`. Endpoints
  `/pagos/recarga-qr*` (app) y `/pagos/recargas-qr` (admin). Una pendiente
  por usuario; tope S/1000.
- **Auth por usuario billetera (endurecimiento PROD):** `PAGOS_AUTH_USUARIO=1`
  exige ID token de Google (header `X-User-Token`) en saldo/movimientos/reset;
  apagado default. Opcional `GOOGLE_OAUTH_CLIENT_IDS` (audiencia).
- **Promos de billetera (hecho ago-2026):** BONO DE RECARGA (config en torre
  `/admin` → Cobros → Promociones: % extra + recarga mínima + tope; 0% =
  apagado; se acredita solo en TODOS los caminos de recarga — Culqi síncrono,
  webhook, QR aprobado, Libélula — idempotente por cargo, pago
  `bono_recarga` + push 🎁) y CUPONES de saldo (crear/desactivar en torre;
  canje `/pagos/cupon/canjear`, un canje por usuario, pago `cupon`). APK:
  banner de la promo en billetera y en Recargar; "¿Tienes un cupón?" en la
  billetera. El costo lo asume Pichangol (marketing).
- **MARCHA BLANCA / onboarding de dueños (hecho ago-2026):** (1) **Pro de
  CORTESÍA**: torre `/admin` → Cobros → Pichangol Pro → "🎁 Pro de cortesía"
  (correo + 30/60/90/180 días; revocable; `POST /pagos/pro/cortesia`, admin).
  La cortesía NUNCA se auto-renueva del saldo (candado en
  `procesar_renovaciones_pro`) y queda FUERA del MRR. (2) **BIENVENIDA
  AUTOMÁTICA** (config torre, mismo pane: `bienvenida_pro_dias` +
  `bienvenida_saldo_soles`, 0/0 = off): al ACTIVARSE la primera cancha de un
  dueño (`_bienvenida_al_activar` en los 3 caminos de reclamos), recibe días
  de Pro cortesía + **SALDO DE REGALO POR PAÍS** (decisión del director,
  sep-2026: **S/ 20 · \$ 5 · Bs 35**; claves `bienvenida_saldo_soles|usd|bob`,
  el país sale de las coordenadas del reclamo vía `paises.py::
  pais_de_coordenadas`, espejo de las cajas del APK) (`stores.saldos_promo`, bolsillo
  SEPARADO que SOLO consumen comisiones vía `debitar_comision` — regalo
  primero, plata real después; NO liquidable/transferible/gastable en
  Pro/torneo/bodega, así no se vuelve plata real que salga de PCG). Un regalo
  por correo (`stores.bienvenidas`), pago auditable `bono_bienvenida` + push
  🎁. `/pagos/saldo` devuelve `saldo_promo_soles`; el APK lo pinta en la
  billetera (banner 🎁 en `cuenta_screen`, silencia el aviso "saldo bajo"
  mientras haya regalo).
- **Limpieza de Storage (hecho ago-2026):** el APK borra cada archivo cuando
  muere su dueño lógico (`lib/data/storage_limpieza.dart` + los `eliminar` de
  canchas/estados/productos/bodega/campeonatos, avatares viejos al cambiar foto,
  y estados+docs de identidad en "Dejar en virgen"). Para lo ACUMULADO antes,
  la torre `/admin` → Mantenimiento → **"Limpiar almacenamiento"** hace el
  barrido (`backend/growth/storage_limpieza.py`: detecta por SQL contra
  `storage.objects` y borra por Storage API). **Principio: nunca borrar lo que
  no se reconoce** — cada consulta parte de un JOIN contra la tabla dueña y
  sólo marca el archivo si esa fila dice que murió; lo que no corresponde a
  nada conocido se REPORTA (`desconocidos`), no se borra. Buckets cubiertos:
  `canchas`, `estados`, `productos`, `chat` (avatares viejos + media de chats
  borrados), `canales`, `grupos`, `verificacion`. **Jamás se borran**
  `canchas/recargas/*` (constancias), `ilustraciones/`, `afiches/` ni
  `bodega/packshot*` (arte compartido del backend). Cuidado al escribir SQL de
  detección: `NOT IN` con un solo NULL devuelve vacío en silencio (usar JOIN),
  y una denylist de carpetas se rompe apenas el backend crea una carpeta nueva.
  La torre muestra cuántos archivos ALCANZA A VER (radiografía): un "0
  huérfanos" sin ese dato no distingue "limpio" de "no veo nada". Opcional:
  cron `STORAGE_BARRIDO_AUTO=1` (apagado por defecto) cada
  `STORAGE_BARRIDO_HORAS`. Requiere las policies de
  `docs/piloto/supabase_storage_limpieza.sql`.
- **Tests:** `cd backend/growth && python3 -m pytest -q` (deben pasar todos).
  Cumplimiento Ley 29733 (DNI = dato personal: solo validar dueño, no publicar).

> Existe además el servicio Railway `pg-places` y el backend
> `backend/onboarding_verificacion` (módulo de existencia / VERIF_API_URL).

## Build (GitHub Actions → APK)

- **Nivel de API (Play Store):** `tool/configure_platforms.py::configurar_target_sdk`
  fuerza `compileSdk`/`targetSdk` a `SDK_OBJETIVO` (**36** desde ago-2026) y
  silencia el aviso del AGP viejo (`android.suppressUnsupportedCompileSdk`). Sin
  esto Play RECHAZA el App Bundle. **El mínimo SUBE con el tiempo** (34 → 35 →
  36): cuando Play lo vuelva a subir, se cambia esa constante y nada más. Los
  subproyectos de plugin van al mismo nivel. Ojo: apuntar a 35+ activa el modo
  borde a borde — revisar que ninguna pantalla quede tapada por las barras del
  sistema.
- **AAB para Play:** sólo lo generan los builds MANUALES (`workflow_dispatch`).
  `entorno=dev` → paquete `pe.ebim.pichangol`; `entorno=qas` → `.qas`, que
  **rompe el login con Google** (el cliente OAuth está registrado para el
  paquete de producción) — no usar `.qas` para pruebas con usuarios reales.

- **LOGIN CON GOOGLE EN LA VERSIÓN DE PLAY (trampa resuelta sep-2026):** Play
  App Signing re-firma el AAB, así que la app bajada de la tienda NO lleva la
  firma del keystore del CI. Google Sign-In exige un cliente OAuth Android por
  cada certificado (paquete + SHA-1); si falta uno, `ApiException: 10`. Hoy hay
  CUATRO huellas registradas en Firebase `fire-b9e79` (app `pe.ebim.pichangol`)
  y cada una con su cliente OAuth en Google Cloud (Firebase NO crea el cliente
  solo — hay que crearlo a mano en Credenciales):
  1. keystore del CI (sideload) `B9:37:…:81:07`;
  2. **llave de firma ANTERIOR de Play** `B1:37:61:D0:…:CC:FB:83:D1` — Play la
     generó el 29-ago-2026 y la rotó el mismo día; la consola la esconde al
     fondo de "Firma de apps → Claves de firma de la app anteriores" con 0 %
     de instalaciones, pero el APK entregado la lleva como PRIMER certificado
     del historial (`signingCertificateHistory[0]`) y ES la que Google Sign-In
     valida. Fue la causa de un día entero de "error 10" con todo lo demás
     bien configurado;
  3. clásica actual `A5:C1:…:51:73:18`; 4. poscuántica `4C:55:…:42:EC:BB`.
  Para diagnosticar sin adivinar: **Ajustes → Diagnóstico → "Firma de esta
  instalación"** muestra el SHA-256 del primer certificado del historial y el
  origen (Play vs sideload); se compara contra las huellas de Play Console.
  Ojo: la consola muestra SHA-1 y SHA-256 del MISMO certificado y no se parecen
  en nada — comparar siempre el mismo algoritmo.
- Workflow `.github/workflows/build.yml`: jobs Android + iOS.
  `--build-number=${{ github.run_number }}` (versionCode único).
- APK con nombre único `dist/pichangol-<run_number>.apk` (evita cache de APK
  viejo) y se publica en el **Release `v0.1.0`**.
- Para verificar un build: GitHub MCP `mcp__github__actions_list/get` (filtrar por
  rama). El `run_number` == número de build == nombre del APK
  (`pichangol-<n>.apk`). Link de descarga:
  `https://github.com/dcalagua/canchas-app-lima/releases/tag/v0.1.0`.
- Tras instalar, confirmar versión en Ajustes → Apps → Pichangol → build N.

## Marketplace Pichangol

Feed **global único** de productos (raquetas, pelotas, indumentaria…) que
publican **dueños/academias y cualquier usuario VERIFICADO**. El comprador paga
en la app (Culqi) y **coordina la entrega por chat** con el vendedor; Pichangol
cobra su comisión (5% mín S/2) y deja el **neto "por recibir"** del vendedor
(misma contabilidad que una reserva online).
- **Modelo/datos:** `lib/models/producto.dart`, `lib/data/productos_repo.dart`
  (Supabase tabla `pichangol_productos` + bucket público `productos`, fail-safe).
- **Comprador:** `marketplace_screen.dart` (feed + buscador + categorías) →
  `producto_detalle_screen.dart` (Comprar con `PagoTarjeta.cobrar` →
  `PagosService.venta` → coordinar por chat). Acceso: Perfil → "Marketplace".
- **Vendedor:** `mis_productos_screen.dart` + `editar_producto_screen.dart`.
  Acceso: **botón flotante "Vender" DENTRO del Marketplace** (no en el Perfil) y
  Modo anfitrión → "Mi tienda".
  **Candado:** publicar exige `appState.puedeVender` (verificado **o** dueño);
  si no, manda a "Verificar identidad". Badge "Vendedor verificado ✓" (icono
  `Icons.verified` lima) en el feed y la ficha vía `appState.estaVerificado`.
- **Backend:** `POST /pagos/venta` (`backend/growth/pagos/router.py`), tipo de
  pago `venta_producto`, idempotente por `venta_id`; entra en
  `liquidaciones()`/"por recibir". El catálogo NO vive en el backend growth (es
  Supabase).

## Mi bodega (POS ligero del dueño, función Pro)

Pestaña **Bodega** del panel del dueño (`bodega_screen.dart`): caja rápida
(venta en 3 s, descuenta stock, medio efectivo/yape/cortesía — la plata NO
pasa por Pichangol, cero comisión), catálogo con stock y alertas de
reposición, reportes (hoy/7 días/top/valorizado) y **carta digital pública**
`/b/{carta_id}` con QR imprimible (`/b/{id}/qr.png`, lib `qrcode` en el
backend growth). `carta_id` = hash FNV del correo (no expone el email).
Datos: `lib/models/bodega.dart`, `lib/data/bodega_repo.dart`, tablas
`pichangol_bodega_productos`/`pichangol_bodega_ventas`
(SQL `docs/piloto/supabase_bodega.sql` + `supabase_bodega_moneda.sql`).
Candado Pro dentro de la pantalla.
**Fase 2 — PEDIDOS A LA CANCHA (hecho):** el jugador pide desde la ficha del
club (`pedir_bodega_screen.dart`, botón "Bodega del local" en club_detalle,
solo locales verificados) → push al dueño (`avisarPedidoBodega`) → pestaña
"Pedidos" de la bodega: Confirmar/Rechazar y "Entregado · cobrar" (registra
venta + descuenta stock). Candados: toggle `acepta_pedidos` (off default) +
zonas configurables + GPS ≤250 m + expira a los 10 min. Tablas
`pichangol_bodega_pedidos`/`pichangol_bodega_config`
(SQL `docs/piloto/supabase_bodega_pedidos.sql`).
**CUENTA ABIERTA (hecho):** "apúntamelo, pago al salir" — el dueño la activa
(toggle `permite_cuenta`, off default) con TOPE por cuenta (`tope_cuenta`,
chips 50/100/200/300/sin tope, moneda del local). "A la cuenta 📒" aparece al
entregar un pedido (cliente identificado) y en la caja (solo cuentas ya
abiertas); el stock baja al entregar, la VENTA se registra UNA sola vez al
CERRAR la cuenta (cobro efectivo/yape/cortesía). Cliente ve "llevas X" en
vivo en `pedir_bodega_screen`. Candados de concurrencia en cerrar/anotar
(solo si sigue abierta) y en todo cambio de estado de pedidos
(`cambiarEstadoPedidoSi`: cancelar vs confirmar, cobro doble entre equipos).
Tabla `pichangol_bodega_cuentas` + columnas config
(SQL `docs/piloto/supabase_bodega_cuentas.sql`).
**Packshots IA (hecho):** imagen automática del producto = foto real del
dueño > packshot IA genérico por TIPO sin marcas (`marketing/packshot.py`,
`GET /bodega/packshot/{tipo}`, Storage `bodega/packshot_*.jpg`,
`packshotTipoDe`/`ImagenProductoBodega` en el APK) > emoji.
**Fase 3 — PAGO CON SALDO (hecho ago-2026):** el cliente puede PREPAGAR el
pedido con su saldo Pichangol en la confirmación (solo si alcanza y la
moneda coincide): debita al pedir, el pedido nace `pagado=true` (columna
SQL `supabase_bodega_pago.sql`; insert ESTRICTO si pagado — sin la columna
no se cobra) y el dueño recibe el monto COMPLETO "por recibir" (bodega =
CERO comisión, `venta_bodega` con comisión congelada 0; egreso del cliente
`bodega_pago`). El dueño VERIFICA el pago contra el backend antes de
entregar sin cobrar (`GET /pagos/bodega-pago/{id}`) y la venta se registra
con medio `saldo`. Cancelación/rechazo → `POST /pagos/bodega-reembolso`
(idempotente, bloqueado si ya se liquidó al dueño) + push 💸. La cuenta
abierta sigue cobrándose al cierre (efectivo/yape).

## Mensajería: arquitectura DEVICE-FIRST (cache, tal cual WhatsApp)

**REGLA de arquitectura (transversal a TODA la mensajería):** chats, inbox,
estados/historias, canales, avatares y media deben comportarse **exactamente
como WhatsApp** — **pre-cargados y cacheados**, nunca "cargando" al reabrir. Toda
pantalla/feature nueva de mensajería se diseña **device-first**: pinta al
instante desde el teléfono y solo sincroniza/actualiza en segundo plano.

Piezas ya implementadas (reusar, no reinventar):
- **Inbox (`mensajes_screen.dart`):** caché local **SQLite** (`data/db_local.dart`,
  `DbLocal.leerConvs/guardarConvs`) → pinta al instante; refresco en silencio
  (`_cargar(silencioso:true)`), sin spinner de pantalla completa. **Anti-shrink:**
  la bandeja NUNCA se encoge en un refresco (conserva de la caché los chats que
  una pasada no reconstruyó porque su fuente aún no cargó); auto-refresca cuando
  cargan academias/alumnos. El borrado explícito se respeta con `chatOculto`.
- **Chat (`chat_screen.dart`):** mensajes device-first desde SQLite; solo baja lo
  nuevo. Fotos/avatares con **`CachedNetworkImage`/`CachedNetworkImageProvider`**
  (caché en disco vía `flutter_cache_manager`), nunca `NetworkImage` crudo.
- **Estados/Novedades:** pre-cache de la media de las historias vigentes
  (`AppState._precacharEstados`), avatares/íconos de Novedades pre-calentados
  (`novedades_screen._precachar` + `CachedNetworkImageProvider`); video
  device-first (archivo local → caché → red y baja a caché).
- **Canales:** lista cacheada (`AppState.leerCanalesCache/guardarCanalesCache`) y
  detalle device-first (`_seedDesdeCache`), video con la misma estrategia.
- **Perfiles** (nombre/foto) persistidos en `SharedPreferences`
  (`AppState._perfiles`) para no re-bajarlos cada vez.

- **UNA PERSONA = UN CHAT (hecho sep-2026):** con la misma persona podían
  existir varios hilos (`cancha_<dueño>|<jugador>` desde la ficha,
  `directo_a|b` desde contactos, `<academiaId>|<alumno>`) y salían como filas
  DUPLICADAS. `mensajes_screen._fusionarPorPersona` agrupa por
  `_personaDe(conv)` (correo de la contraparte) y deja UNA fila: el hilo
  principal es el más reciente (ahí se envía lo nuevo), `_Conv.hilos` lleva
  todos, no leídos sumados, título = nombre del local/academia si soy el
  jugador/alumno, si no el nombre de perfil. `ChatScreen(hilosExtra:)` muestra
  el historial de todos los hilos (`MensajesRepo.streamHilos`, `inFilter`) y
  decide "mío" por correo en los mensajes de otros hilos. Fijar/archivar/
  silenciar/eliminar aplican a TODOS los hilos de la fila. `hiloCancha`
  ahora pasa el correo del dueño a minúsculas (evita hilos gemelos por
  mayúsculas).
- **BANDEJA EN LA NUBE (hecho sep-2026):** eliminar/fijar/archivar/silenciar
  vivían SOLO en `SharedPreferences` → al reinstalar o volver a entrar, los
  chats eliminados reaparecían. Ahora se espejan en Supabase
  `pichangol_chat_prefs` (email, hilo, oculto_en, fijado, archivado,
  silenciado; SQL `docs/piloto/supabase_chat_prefs.sql`) vía
  `ChatPrefsRepo`: cada acción sube su fila (`AppState._subirPrefChat`) y
  `sincronizarBandejaChats` (al login forzado + al abrir Mensajes, cada 10
  min) baja y fusiona (la nube manda sobre los hilos que conoce; lo solo-local
  se sube). Regla "reaparece si llega algo más nuevo" intacta (`chatOculto`
  también limpia la nube). "Eliminar mi cuenta" y "Dejar en virgen" borran
  las filas.

**Al agregar cualquier cosa nueva a mensajería:** primero pregúntate "¿esto cómo
lo cachea WhatsApp?" y hazlo cache-first (disco + pre-warm) antes de mostrar
spinners. Un spinner de pantalla completa al reabrir un chat/inbox/estado se
considera un bug.

## Diseño (handoff)

`docs/handoff_v2/` (referencia). Paleta oficial EBIM, **DM Sans**, premium
minimalista. Logo: wordmark "pichang(o)l" con la "o" = pelota (anillo + punto
lima). Splash en verde claro `#AEEA94` con el pin + amarillo `#F2C94C` donde
aporta. Eslogan: "Reserva, juega, repite." La co-marca con EBIM solo en el panel
web admin; la app del jugador es 100% Pichangol.

**Estándar de UI/UX: estilo Airbnb (siempre).** Toda pantalla/componente nuevo
sigue el lenguaje Airbnb sobre la paleta EBIM. **REGLA del director (sep-2026):
TODO el diseño, app y web, debe ser similar al de Airbnb** — antes de dibujar
una pantalla nueva, buscar la pantalla equivalente en airbnb.com (Explorar =
portada, Mis reservas = "Viajes", ficha = anuncio, filtros = modal Filtros,
cabecera, menú ☰, calendario) y calcarla con la paleta y el logo de Pichangol;
no inventar layouts propios. Rasgos Airbnb:
- **Pastillas/chips:** blancas, borde gris muy suave (`#E4E4E4`), relieve leve
  (sombra `0x0F000000`), esquinas muy redondeadas. Seleccionado = relleno gris
  plomo (`#EBEBEB`) o tinte lima, **nunca borde negro**.
- **Tarjetas:** fondo blanco, radio 16–18, sombra sutil, sin bordes duros.
- **Tipografía:** DM Sans (equivalente a Cereal), jerarquía clara, tamaños
  generosos (títulos 15–19+, texto charcoal `#222`).
- **Fondos** claros; acentos con lima/bosque, no saturar.
- **Pagos/estados:** caja centrada animada (procesando → check), logos de marca
  reales (Yape morado, Visa/Mastercard). Ver `widgets/marcas_pago.dart`,
  `widgets/pago_procesando.dart`.
- **NADA de campos de texto libre para el usuario (REGLA de todo el app).**
  Toda entrada de datos del usuario se hace por SELECCIÓN (chips, listas,
  pickers, toggles) con opciones curadas — nunca un TextField libre para datos
  descriptivos. Motivo: data limpia y filtrable, cero moderación de contenido,
  menos fricción de tipeo. Texto libre SOLO donde es inevitable por naturaleza:
  nombre propio, celular, búsquedas, mensajes de chat y montos. Si un feature
  "necesita" un campo libre, proponer primero la versión con opciones.
- **Popups en la WEB (regla del director, 25-sep-2026: "evitemos este tipo de
  mensajes popup y usemos siempre modales, y también un preload en caso haya
  demora"):** PROHIBIDO `confirm()`/`alert()`/`prompt()` del navegador en
  toda la web. `ui.JS_NAV` (va en todas las páginas del `shell`) expone
  `pcgConfirmar({titulo, mensaje, confirmar, cancelar, destructivo, icono})`
  → `Promise<bool>` y `pcgAvisar({...})` (mismo formato que
  `dialogo_pichangol.dart`: tarjeta blanca radio 24, ícono en burbuja,
  primario esmeralda o rojo si `destructivo`, secundario de texto; Esc y clic
  fuera = cancelar). **Preloader:** `pcgCargando('Guardando…')` muestra el
  velo con spinner (tarjeta blanca), `pcgCargando(false)` lo quita,
  `{demora: 300}` lo muestra solo si la respuesta tarda; `pcgRecargar(msg)`
  y `pcgIr(url, msg)` dejan el velo puesto mientras el navegador navega
  (así no se ve la página vieja tras guardar). Los `post()` de Mis
  campeonatos ya lo llevan; en el resto de anfitrión se usa en eliminar /
  quitar / publicar. `pcgToast` tiene fallback global ahí mismo. Test
  Playwright: `page.on('dialog')` debe quedar en cero. **Responsivo
  (queja del director, 28-sep-2026, captura del "Resumen de tu pago" en el
  celular: el modal ocupaba toda la pantalla y los botones quedaban fuera):**
  `.pcg-dlg .caja` es flex-columna con `max-height` (100dvh − 48 px) y el
  cuerpo es `<div class='msg' id='pcgDlgMsg'>` (antes `<p>`) con
  `overflow-y:auto`: lo largo se desplaza DENTRO y Continuar/Volver quedan
  siempre a la vista; en ≤600 px el diálogo es una HOJA INFERIOR (asa gris,
  esquinas superiores, `safe-area-inset-bottom`, animación `subir`, 92dvh) y
  las líneas del resumen son grid `minmax(0,1fr) auto` con
  `overflow-wrap:anywhere` para que el monto no se parta. Playwright
  `$SP/pw_resumen_mov.js` (390×844, desglose abierto). **Logo en el resumen (pedido del director, 28-sep-2026: "en vez del celular debe salir el logo de PCG"):** `pcgResumenPago` abre el diálogo con `logo: true` → `abrirDlg` pinta `/static/brand/logo_pin.png` en la burbuja (`.pcg-dlg .ico.marca`) en vez del emoji 📱; los demás diálogos siguen con su ícono. En PRD desde el pase `f9730c5`.
- **Popups: UN SOLO formato (REGLA de todo el app).** Todo diálogo de
  confirmación/aviso usa `widgets/dialogo_pichangol.dart`: `confirmarPichangol(
  context, titulo:, mensaje:, textoConfirmar:, destructivo:, icono:)` (devuelve
  `bool`) para Sí/No, o `avisarPichangol(...)` para un solo botón. Formato: tarjeta
  blanca radio 24, ícono opcional en burbuja, título charcoal, mensaje tenue,
  primario relleno lima (rojo `clayOscuro` si `destructivo`), secundario de texto.
  **No** usar `AlertDialog`/`showDialog` suelto con estilos propios en pantallas
  nuevas; migrar los viejos a este componente cuando se toquen.
- **Íconos del menú lateral CON COLOR (Airbnb "con vida"):** los íconos de los
  rails/barras de navegación van coloreados por sección (no gris plano). La
  pestaña **Mensajes lleva un ícono de chat NORMAL** (`Icons.chat_bubble` /
  `_outline`, vía `IconoMensajesLogo`/`IconoChatPichan`, que heredan el color
  del tema o reciben el de la sección) — decisión del director sep-2026:
  ni el logo de PCG ni la burbuja con la "P" (ambas se probaron y se
  revirtieron). El globo de chat de las fichas (ChatBurbuja) sí usa el pin de
  Pichangol como fallback sin logo del local.
- **ÍCONOS CON VIDA = EMOJI A COLOR en el contenido (pedido del director,
  29-sep-2026: "a todo el app ponle íconos o imágenes como los de Agregar
  servicios"):** `widgets/icono_vivo.dart::IconoVivo(icono, size:, color:)`
  pinta el emoji del concepto (📅 fecha, 📍 dirección, 🏆 campeonatos, 👛
  billetera, 🎓 academia, 🏪 tienda, 🧾 pagos, ⚙️ ajustes…) desde UN mapa
  (`_mapa`, por `codePoint` de Material); si el ícono no está, dibuja el
  `Icon` de siempre. Se aplicó a todo `Icon(Icons.x)` de CONTENIDO (filas,
  menús de Perfil / Modo anfitrión / Ajustes / billetera, pases, vacíos,
  `leading`, `avatar`, `prefixIcon`) y a los widgets de fila que reciben
  `IconData`. **Se quedan con ícono de línea:** botones y barras de
  navegación (`icon:` / `selectedIcon:` / `suffixIcon:`), acciones (cerrar,
  agregar, flechas, editar, borrar, ⓘ de información), estrellas de
  calificación, llamada/mic/video, la marca (`widgets/marca.dart`), el
  loader del pin, el globo de chat y el `verified` lima. Toda pantalla
  nueva usa `IconoVivo` para sus íconos de contenido; para un concepto nuevo
  se agrega el par al mapa (un solo lugar para todo el app).
  **MUNDO TENIS en Perfil (pedido del director, 29-sep-2026: "agrupa esas 3
  raquetas en un menú que diga Mundo tenis y ponle figuras distintas"):**
  un solo ítem 🎾 "Mundo tenis" (badge = solicitudes de boleo + retos) abre
  la hoja `_abrirMundoTenis` con 🥇 Liga de tenis Pichangol (si
  `usaCircuito`), 🥎 Ser/Soy boleador y 🤖 Entrenador virtual (solo QAS).
  `_ItemAirbnb(emoji:)` permite un emoji propio cuando varios ítems
  comparten concepto.
- **Avatares SIEMPRE con foto real:** cualquier avatar de jugador (ranking,
  jugadores disponibles, retos —incluido el reto de dobles—, chat, perfil, etc.)
  DEBE mostrar la foto del perfil (`appState.fotoDe(email)` o `usuario.fotoUrl`),
  cayendo a la inicial de color solo si no hay foto. Nunca dejar un ícono
  genérico donde va una persona. Si la lista trae correos, precargar perfiles
  con `appState.cargarPerfiles([...])` para que la foto esté disponible.
- **Contenido CENTRADO en pantallas anchas (REGLA de todo el app):** en tablet u
  horizontal el contenido NUNCA se estira de borde a borde; va **centrado con
  ancho máximo**. Envolver el `body:` (o el ListView/formulario) con
  `AnchoTablet` (`lib/widgets/responsive.dart`, canónico) — o el equivalente
  `AnchoLectura`. `maxWidth` según el contenido: ~560–640 para menús/formularios
  de una columna (p. ej. Perfil), ~760–900 para fichas/listas con tarjetas. En
  móvil vertical no cambia nada (devuelve el hijo tal cual). Toda pantalla nueva
  debe respetarlo; el spinner/loader también centrado.

## Entrenador virtual (visión IA, HECHO fase 0 ago-2026)

"Coach que ve tu video": el jugador graba su golpe (≤20 s) →
`entrenador_screen.dart` (Perfil → Entrenador virtual; deporte/golpe por
chips, multi-deporte) sube el clip al bucket `canchas/entrenador/` →
`POST /entrenador/analizar` (backend `entrenador/router.py`): extrae frames
(imageio-ffmpeg), visión IA (`ENTRENADOR_MODEL`, default haiku) con prompt de
coach → informe JSON (resumen, fortalezas, correcciones con `tip_reloj` ≤42
chars, drills, `encuadre_ok`). Historial en Supabase
`pichangol_entrenador_analisis` (SQL `docs/piloto/supabase_entrenador.sql`;
PRD ya aplicado). **TIPS AL RELOJ** (idea del director): toggle "⌚ Tips en mi
reloj" → las correcciones salen como avisos push cortos vía
`pichangol_avisos` y Android los ESPEJA al smartwatch emparejado (sin app de
reloj); sin reloj quedan en el informe. Candados: `ENTRENADOR_REQUIERE_PRO`
(fail-open, como CM), `ENTRENADOR_LIMITE_MES` (20), `ENTRENADOR_MAX_MB` (40),
solo videos del propio Supabase. El video NO se conserva en el backend.
Fase 2 (backlog): pose estimation on-device (ML Kit — ojo plugin nativo vs
Flutter 3.24.5, probar en CI aislado).

### Páginas legales (Play Store / Ley 29733)

`backend/growth/legal/router.py` sirve, públicas y sin login:
`/legal/privacidad`, `/legal/terminos`, `/legal/eliminar-cuenta` (la que exige
Play para apps con registro) y `/legal/eliminacion-datos` (+ callback POST de
Meta, no tocar). En PRD son `https://www.pichangol.app/legal/...`.
La privacidad se reescribió (ago-2026) para declarar lo que la app realmente
recoge: ubicación, contenido subido, mensajes, documento de identidad, pagos vía
Culqi, notificaciones, videos del entrenador analizados por IA y transferencia
internacional. **Al agregar un dato nuevo hay que actualizarla**: una política
que omite un dato que sí se recoge hace que Play rechace la ficha y no cubre
nada ante la ley. **"Eliminar mi cuenta"** vive en Perfil (último ítem, en rojo)
→ `AppState.eliminarMiCuenta`: reusa `resetVirgen` (todo lo que el usuario creó,
local y nube) y suma su identidad (perfil + avatar + verificación), con doble
confirmación. NO borra comprobantes de pagos (obligación contable) ni los
mensajes que ya entregó a otros — así está declarado en la página pública.

### Pago online: interruptor por ambiente (ago-2026)

`GET /config/canal` (público, el APK ya lo consultaba) devuelve además
`pago_online`. Lo decide `propiedad/panel.py::pago_online_disponible()`: sólo
una llave **`sk_live`** de Culqi lo habilita; `PAGO_ONLINE_ACTIVO=1|0` fuerza
el valor (probar en QAS con llaves de prueba, o corte de emergencia en PRD).

En el APK, `appState.pagoOnlineDisponible` (arranca en **false**, fail-safe) hace
que el checkout de `club_detalle` ofrezca SÓLO "Reservar y pagar en la cancha".
Motivo: sin cobro real, "Pagar ahora" lleva a un pago imposible — y simularlo
sería mentirle al jugador y llenar la billetera del dueño de plata inexistente.
Al cargar la llave live, el botón de pago aparece **sin publicar un APK nuevo**.
Ojo: con seña configurada el flujo exige pago online, así que durante esta fase
las canchas del piloto van con **seña 0**.

### Feature flags por ENTORNO (`lib/config/features.dart`)

El CI inyecta `--dart-define=ENTORNO=dev|qas|prod`, y de ahí salen `kEntorno` y
`kEsProduccion`. Lo que aún se prueba se ata al entorno, NO a un booleano suelto:
así el APK de PROD lo oculta solo, sin depender de que alguien recuerde apagarlo
antes del corte.
- `kEntrenadorVirtualActivo = !kEsProduccion` — **Entrenador virtual sigue en
  QAS y NO sale a producción** (decisión del director, ago-2026). Único acceso:
  Perfil → "Entrenador virtual". El backend `/entrenador/*` queda intacto.
- `kServiciosPichangolActivo = false` — Servicios Pichangol, oculto en el piloto.
- `kHerramientasPruebaActivas = !kEsProduccion` — la **Zona de pruebas** de
  Ajustes ("Dejar en virgen", "Empezar de cero", **"Depurar academias"**,
  simuladores de llamada) NO viaja en el APK de la tienda: "Depurar academias"
  lista todas las academias con el correo de su dueño y borra cualquiera en la
  nube. En producción el usuario tiene Perfil → "Eliminar mi cuenta"; el
  **diagnóstico de push** vive fuera de esa zona (sección "Diagnóstico") porque
  sólo lee y sirve para dar soporte. `OCULTAR_PRUEBAS=1` las apaga también en
  dev/QAS.

## AI Marketing Agent (`backend/growth/marketing/agente_ia/`, oct-2026)

Reemplaza al calendario fijo de `agente_redes.py` (al activarlo se apaga
`agente_fb_activo`). Ciclo: datos reales → estrategia → copy + imagen →
**guardrails** → aprobación → publicación → métricas → aprendizaje. Detalle en
`docs/agente-marketing-ia.md`; tests en `tests/test_agente_ia.py`.

- **No inventa:** el estratega genera oportunidades con reglas deterministas y
  sus `hechos`; la IA solo ELIGE entre ellas y redacta con esos hechos;
  `guardrails.py` rechaza cualquier monto, %, hora, cifra, zona, local, promo,
  "gratis" o disponibilidad que no esté en `hechos`. El publisher REVALIDA
  contra la base justo antes de publicar.
- **Regla del director respetada:** un local solo se nombra si es Pro y
  `ai_mkt_destacar_pro=1`; si no, la publicidad es de marca o de zona.
- **Estado en tablas `ai_*`** (no en `growth_state`); repo en memoria si no hay
  `DATABASE_URL`. SQL: `docs/piloto/supabase_ai_marketing.sql` (también agrega
  `created_at`/`origen`/`utm` a `pichangol_reservas`; el código detecta si ya
  existen y, si no, inserta la reserva como siempre).
- **Torre `/admin` → Marketing IA** (`panel_ui.py`, inyectado en `panel()`):
  bandeja, calendario, publicadas con métricas, estrategia/aprendizajes,
  configuración y bitácora. API `/admin/api/mkt/*`; short-link público
  `/go/{codigo}` (cookie `pg_utm` 7 días → `utm` de la reserva web).
- Modo por defecto `aprobar`; `auto_validado` = fase 6 con tope diario;
  `ai_mkt_pausa=1` = freno de emergencia. Apagado por defecto (`ai_mkt_activo`).
- **Locales Pro con IA (20-oct-2026, decisiones del director):** cupo FIJO al
  mes por local Pro (`ai_mkt_pro_cupo_mes`, 4; piezas EXTRA repartidas parejo en
  el mes, `estratega.pro_del_dia` + `orquestador.uso_pro`), foto REAL del dueño
  AMBIENTADA con IA (`ia_media.ambientar`, gpt-image-1 edits; el lugar no
  cambia) y video opcional (`encargar_video` + `procesar_videos` en el cron:
  la ambientada + las reales con movimiento, logo, rótulo, cierre y música,
  armado EN CASA con `foto_video` + `video_pulido`, gratis; no se aprueba ni
  publica mientras se arma; si falla sale la foto). **OJO: OpenAI CERRÓ la API
  de Sora (/v1/videos) el 24-sep-2026 sin reemplazo** (el 1.er pedido real en
  QAS dio 404): no volver a usarla. **VEO DE GOOGLE (20-oct-2026, pedido del
  director):** motor elegible en la torre → Marketing IA → configuración
  ("Motor del video": En casa gratis | Veo de Google, `ai_mkt_video_motor`):
  `ia_media._veo_paso` pide image-to-video a la API de Gemini
  (`GEMINI_API_KEY` + `VEO_MODEL`, default `veo-3.1-fast-generate-preview`)
  con la foto ambientada, el cron consulta la operación y pule el clip de 8 s
  (logo, intro, cierre, música de fondo). Costo `ai_mkt_costo_video_seg`
  (0.15 USD/s) × 8 reservado al pedir dentro del tope y devuelto si Veo
  rechaza o no entrega clip; sin llave/tope, error o > 20 min → se arma EN
  CASA (`nota_veo`). Confirmar id del modelo y precio en Google AI Studio.
  Jugadores que "desaparecían" (queja del director, 20-oct-2026): el prompt de
  Veo exige los mismos jugadores todo el clip + `negativePrompt` contra
  desapariciones; el video en casa usa SOLO la foto ambientada (las reales no
  tienen gente). Música distinta por video: Mi música (Drive) o variante de la
  sintetizada (`musica.generar_pista(variante=)`); "🎬 Rehacer con Veo".
  **VEO 3 POR ESCENAS con PRESENTADOR IA (pedido del director, 20-oct-2026:
  "videos 100 % IA con una persona hablando y haciendo publicidad"):** motor
  `escenas` = 3 tomas de 8 s con audio de Veo: presentador FICTICIO que habla
  como vocero de la marca (nunca cliente falso) y dice SOLO
  `linea_presentador(título, subtítulo)` ya validados + "Reserva en {MARCA}"
  (montos en palabras), gente jugando, y el local real desde su foto
  ambientada; `_unir_clips` + `pulir` con subtítulos de la línea, logo,
  intro, cierre y música de fondo. Si Veo está saturado reintenta (4 veces,
  20 min); escenas fallidas se omiten; todas fallan → en casa. El texto suma
  `AVISO_PRESENTADOR`. Costo ≈ 3 × `costo_veo()`.
  Torre: marcar el video marca el ambientado (y quitar el ambientado apaga el
  video); botón "🎬 Hacer video" en piezas ya ambientadas
  (`orquestador.pedir_video`, acción `video`). Toda pieza IA lleva
  `guardrails.AVISO_IA` (el guardrail lo exige). Tope de gasto mensual
  `ai_mkt_media_tope_usd` (20; solo la imagen cuesta). Interruptores apagados
  por defecto y exige `ai_mkt_destacar_pro=1`. Tests
  `tests/test_agente_ia_media.py`.
- Prueba de integración contra un Postgres LOCAL DE PRUEBA (hace TRUNCATE; nunca
  apuntarla a QAS ni PRD):
  `AGENTE_IA_PG_URL=postgresql://... python3 -m pytest tests/test_agente_ia.py -k pg`
  (crear antes las tablas base con `tests/fixtures/pichangol_base.sql` + el SQL).

## Noche CanchaLibre (27-oct-2026, rama `feat/noche-canchalibre`)

Decisiones del usuario: el dinero de la reserva va **DIRECTO al club** (su Culqi
o sus medios manuales) y la plataforma vive **solo de la comisión por reserva**.
Detalle y acciones pendientes: `docs/plan/BITACORA_NOCHE.md`.
- **Migraciones versionadas:** `backend/growth/migraciones/NNNN_*.sql` +
  `python -m db.migrar [--estado|--local]` (tabla `cl_schema_migraciones`). Postgres
  local: `docker-compose.dev.yml` (55432). Tests de integración con
  `TEST_DATABASE_URL` (fixture `tests/conftest_pg.py`; sin la variable se saltan).
- **Identidad:** `auth_usuario.py` — `requiere_usuario` (ID token de Google
  `X-User-Token` o cookie web) para TODO endpoint nuevo; `correo_del_cliente`
  para legados que reciben `email` (`AUTH_USUARIO_ESTRICTO=1` exige token).
- **Reglas de reserva:** `reservas/reglas.py` (columna `reglas_reserva`, 0002) →
  "cancha efectiva del día" que usan `horarios.slots_de`/`precio_turno_de`;
  endpoints `/reservas/politica|reglas`; el APK pide el día al servidor si la
  cancha tiene reglas (`AppState.cargarDiaServidor`).
- **Cobro directo:** `pagos/cobro_directo.py` + `web/cobro_directo_web.py`
  (0003): Culqi del club con sk cifrada (`PAGOS_ENC_KEY`, fail-closed),
  `culqi.*(llave=)`, vouchers (`/web/voucher`, `/club/pagos/*`, cron de
  vencimiento), webhook `/pagos/culqi/webhook/club/{ref}`, comisión desde saldo
  o `comision_deuda` (se salda en `stores.acreditar`; tope
  `comision_deuda_tope_<ISO>` suspende cobros directos). `/web/asegurar` y
  `/web/pagar` aceptan el token del APK (mismo flujo server-side).
- **Seguridad:** `config_publica.py` (lista blanca de `/config/incentivos`);
  liquidaciones solo con cobro real (`liq_exige_cargo`, sin cargo → en revisión);
  `/pagos/reembolso-app`; 0004 impide a anon tocar `verificada`/`dueno`.
- **APK:** sistema de diseño `lib/ui/ds.dart` (usar SIEMPRE en pantallas nuevas),
  CTA `#0B7A57` (AA), **DM Sans** única (los `TextStyle` del tema heredan la
  familia), `doradoTexto` para texto dorado. Pantallas: `club_pagos_screen`,
  `pagos_por_confirmar_screen`, `reglas_reserva_screen`, `checkout_directo_screen`.
  Goldens: `flutter test --update-goldens test/goldens` (tag `golden`, CI los excluye).
- **CI:** job `backend` (Python 3.11 + Postgres + migraciones + pytest) y
  `flutter test --exclude-tags golden`.
- **Web (noche 28-oct, `docs/plan/BITACORA_NOCHE_WEB.md`):** la ficha cobra
  con la llave pública DEL CLUB o con comprobante (`pcgVoucher`); el anfitrión
  web tiene `/anfitrion/cobros-club`, `/pagos-por-confirmar` y `/reglas/{id}`
  (`web/anfitrion_cobros_club.py`, lógica compartida en `cobro_directo_web.py`).
  **Reglas:** todo JSON dentro de `<script>` va con `ui.json_js` (XSS); CSS y
  `JS_NAV` se sirven versionados desde `/web/a/` (no en línea: en tests,
  `conftest.con_assets`); `web/seguridad_web.py` = gzip, anti-iframe, CSP
  solo-reporte, CSRF por origen y límites por IP (apagados en la suite);
  colores = tokens del APK (`--esmeralda #0B7A57`), nunca hex sueltos nuevos.
- **Web ronda 2 (29-oct, `docs/plan/PLAN_MEJORAS_WEB_2.md`):** 404/500 con la
  marca para el navegador (`web/errores.py`; la API sigue en JSON);
  `datos.canchas_publicas()` con caché de 30 s (`CANCHAS_TTL`, se borra en cada
  escritura vía `@_invalida_canchas`; en tests va en 0); pestañas, títulos,
  `/tenis` y pie salen de los deportes activos de la torre (`catalogos.
  frase_deportes`, `titulo_raquetas`); **favoritos en la cuenta**
  (`web/jugador_favoritos.py`, `stores.favoritos_web` en el snapshot,
  `/mis-favoritos`); **calificar desde la web** (`web/jugador_resenas.py`, misma
  `pichangol_resenas` del APK, solo si jugaste en el local, estrellas + chips sin
  texto libre); `ui.monto`, `ui.unir_lugar`, `ui.codigo_corto`.
  Ronda 2b: **lista de espera** (`web/jugador_espera.py`, misma `pichangol_espera`
  del APK; turno ocupado → "Avísame", push al cancelar desde la web),
  **notificaciones** (`/notificaciones`, lee `pichangol_avisos`), **`/ayuda`**
  (FAQ + JSON-LD), **SEO** (`/sitemap.xml`, `/canchas/{deporte}/{zona}`),
  **manifest** instalable, **mover el pin** del local ≤ 300 m (Editar local),
  **agenda iCal** del dueño (`/anfitrion/agenda/<token>.ics`, token HMAC),
  **reprogramar** (`/reserva/{ref}/cambiar`: misma cancha, mismo precio, con la
  anticipación de cancelación; mueve las mismas filas con `datos.mover_reservas`)
  y `[js]` en los logs con los errores de JavaScript de los usuarios.
- **Encargados del local · rol único "Recepción" (ronda 3, solo web):** el
  dueño invita por correo de Google en `/anfitrion/encargados?local=<cancha_id>`
  (menú "Mi club" y Editar local → Encargados; el correo es el único texto
  libre, tope 10 por local); la persona acepta/rechaza en `/anfitrion` (push +
  correo `aviso`). Alcance = el LOCAL (`fidelidad.local_key` + canchas ancla:
  sigue un renombre; una cancha que cambia de dueño sale sola). Recepción
  PUEDE: Hoy/Calendario/Reservas del local, reserva manual (y quitarla),
  bloquear, marcar cobrada/por cobrar, no-show y Pagos por confirmar (aprobar
  o rechazar; `resuelto_por` = quien lo hizo). NO puede: ingresos, reportes,
  caja, clientes, editar cancha/local, reglas, cobros del club, cancelar con
  devolución, invitar. **Autorización en UN lugar:** `web/permisos.py`
  (`canchas_para(email, accion)`, `puede`, `es_solo_encargado`, `auditar`);
  `_contexto(..., accion=)` y `_canchas_sesion(request, accion)` de
  `anfitrion.py` lo usan; sin `accion` siguen siendo solo del dueño y quien solo
  es encargado recibe `sin_permiso` (403). El Pro de reserva manual/bloqueo es
  el del DUEÑO. Datos en `web/encargados.py`; páginas y JSON en
  `web/anfitrion_encargados.py`; migración `0005_encargados.sql`
  (`cl_encargados` + bitácora `cl_encargados_acciones`, RLS sin políticas); sin
  la migración todo queda oculto. Test `tests/test_web_encargados.py`.
  Pendiente: APK (rol en "Mis canchas", vouchers y agenda del encargado).
- **Web ronda 3 · barrido en CI + CSP en bloqueo (30-oct):** workflow
  `.github/workflows/web-e2e.yml` levanta el backend contra un Postgres de CI con
  `tests/e2e/semilla.sql` (fechas relativas a hoy; `tests/e2e/preparar_db.py`
  crea las tablas extra de `docs/piloto/`) y corre `tests/e2e/barrido.mjs`
  (Playwright, ~100 pantallas públicas/jugador/anfitrión a 390 y 1440 px + flujo
  ficha → "Resumen de tu pago"). FALLA ante HTTP inesperado, error de JS,
  diálogo del navegador, desborde horizontal, página sin `<h1>`, sin cabecera
  CSP o con violación de CSP. **Toda pantalla web nueva se agrega a `RUTAS`
  del barrido** (y sus datos a la semilla). La CSP ahora BLOQUEA
  (`Content-Security-Policy`); corte de emergencia `WEB_CSP_MODO=reporte`. Sigue
  con `'unsafe-inline'` (scripts/estilos en línea por todas partes: pasar a
  nonces es aparte). Un recurso de un dominio nuevo (script, iframe, fuente)
  hay que sumarlo a `seguridad_web.CSP` o el navegador lo bloquea. "No
  encontrada" (`router._no_encontrada`) responde 404 de verdad, no 200.
- **`web/router.py` partido en módulos (ronda 3, 30-oct):** `router.py` (136
  líneas) solo compone y RE-EXPORTA los nombres de siempre (`wr._pais_de`,
  `from web.router import …` siguen valiendo). El código vive en `web/comun.py`
  (constantes, país/moneda, fotos, `_no_encontrada`), `explorador.py` (`/`,
  `/canchas`, zonas, descubrir), `entrar.py` (sesión), `lugares.py`,
  `disponibilidad.py`, `ficha.py` (`/reservar`, `/lugar`), `reserva_pago.py`
  (asegurar/pagar/liberar, `confirmar_reserva_pagada`, `soltar_bloque`),
  `cancelacion.py`, `mis_reservas.py`, `perfil.py` y `comprobante.py`.
  **Para parchear en un test, parchea el módulo que DEFINE la función**, no
  `router` (el re-export es otra referencia y el parche no surte efecto).
  Las menciones `web/router.py::X` de este documento son históricas.
- **Ronda 3 · velocidad (30-oct):** medidor de viajes a la base por request
  (la línea `[perf]` termina en `sql=N viajes/M ms`; `PERF_SQL=1` imprime `[sql]`
  y `Server-Timing`), memo de lecturas por request GET (`pg.memo_leer`, se borra
  en cualquier escritura), precargas de una consulta (`precargar_perfil`,
  `precargar_bandeja`, `canchas_por_ids`…) y `pg.conexion(atomica=False)` para
  escrituras de una sola sentencia. Culqi v4 y Leaflet ya no bloquean la
  billetera ni la portada (se cargan al usarse). Mis reservas pasó de 92 a 7
  viajes. Las miniaturas de fotos: `web/miniaturas.py` (`/web/mini`, WebP en
  `canchas/mini/`, solo nuestro Storage; Google solo cambia el ancho de la URL;
  `WEB_MINIATURAS=0` lo apaga).
- **Cada uno paga su parte (ronda 3, 30-oct-2026):** pago DIVIDIDO de una
  reserva web entre amigos, dinero DIRECTO al club. `pagos/division.py` (reglas,
  plata, `RepoPG`/`RepoMemoria`) + `web/dividir_pago.py` (ficha, `/dividir/{token}`,
  `/web/dividir/{token}/estado|tomar|soltar|pagar|voucher|cancelar`, sección
  "Pagos divididos" de Mis reservas, `/anfitrion/cobros-club/devoluciones`).
  Migración `0006_dividir_pago.sql` (`cl_division_pago` + `cl_division_partes`,
  RLS sin políticas; únicos: una división viva por reserva, un cobro = una
  parte, un amigo = una parte viva). Solo clubes con cobro directo y sin seña,
  bono, puntos, fidelidad ni boleador (oculto y rechazado en `/web/asegurar
  {dividir: N}`). Reparto en céntimos: cada amigo ⌊total/N⌋, el organizador el
  resto; cada parte ≥ S/ 3 · $ 3 · Bs 3. Hold `medio_pago = 'division'`: plazo =
  min(2 h, inicio − 60 min) (`dividir_horas`, `dividir_margen_min`; < 30 min no
  se ofrece), tope SQL 2 h 10 (`datos.HOLD_DIVISION_MAX_SEGUNDOS`). Cada uno
  TOMA una parte (15 min) y la paga con el Culqi del club (`chr_…#n`) o voucher
  (ref `div_…#n`, misma bandeja Pagos por confirmar; plazo = el de la división).
  Un voucher en revisión NO cuenta. Todas pagadas (decidido con `FOR UPDATE`
  de la división) → `confirmar_directo` UNA vez: mismas filas (`medio_pago =
  'dividido'`, `usuario` = organizador), `cobro_directo` total `div:<id>`, una
  comisión al dueño; sin cargo por servicio (el cobro directo no lo lleva).
  Vence/cancela → se suelta el horario; Culqi → reembolso con la llave del club;
  voucher aprobado o sin revisar → `devolver` (el club marca "Ya lo devolví" /
  "No recibí ese pago"). Aviso al organizador 30 min antes ("Pagar lo que
  falta"). Reserva confirmada que se cancela → `devolver_por_cancelacion`
  (proporcional por parte, resto mayor y nunca más de lo que pagó cada parte;
  un solo reembolso por cargo base). Cron: `division.barrer` en el de 1 min de
  `main.py` (cada división con su try/except; retoma cierres cortados a mitad).
  **Reglas tras la revisión (30-oct):** una lectura fallida NUNCA se toma como
  "apartado perdido" (`datos.reservas_de(estricto=True)` → se reintenta);
  `confirmar_directo` verifica que las filas quedaron confirmadas antes de
  registrar el cobro y la comisión; el webhook de Culqi exige el MISMO club,
  PEN y cargo capturado, e ignora cargos ya devueltos
  (`cl_division_cargos_devueltos`); un voucher subido tarde retoma la parte o
  queda como "pago fuera de plazo" para devolver (`cl_division_tardios`).
  Migración `0007_dividir_pago_devoluciones.sql` (sin ella la opción no se
  ofrece). APK: pendiente. Test `tests/test_web_dividir_pago.py`.

## Pendientes / backlog

- **MODELO DE NEGOCIO DE LAS RESERVAS ELEGIBLE EN LA TORRE (decisión del
  director, 2-oct-2026, hoja «Cálculo PCG»):** `pagos/modelo_negocio.py` +
  torre → Cobros → **"💼 Modelo de negocio · reservas"** (`GET/POST
  /pagos/modelo-negocio`, `POST …/simular`, admin). `modelo_reservas` en
  `stores.config` (espejo en `CONFIG_DEFAULT`): **"1" = el de siempre**
  (comisión 5 % mín. al dueño + cargo por servicio si está encendido) o
  **"2" = reparto de la pasarela**: pasarela = P × (banco % + pasarela %) ×
  (1 + IGV %); el jugador paga P + pasarela × reparto + comisión jugador %
  (sobre esa base) y el dueño recibe P − pasarela × (1 − reparto) − comisión
  dueño %. El operador pone las comisiones jugador/dueño; banco, pasarela,
  IGV, reparto (50) y "sobre precio | sobre lo cobrado" son ajustes por
  moneda (`m2_<PEN|USD|BOB>_*`; PEN = la hoja: 1.2 / 0 / 2.5 / 5.5 / 18 / 50 /
  precio → S/ 90: jugador S/ 95.38, dueño S/ 85.75, PCG S/ 1.13;
  **MÍNIMO POR RESERVA (opción B del director, 2-oct-2026: "si la cancha es
  más barata, el % que paga el jugador es mayor"):** comisión jugador =
  max(% × base, `cliente_min`) (S/ 1 · $ 0.30 · Bs 2) con `cliente_tope_pct`
  opcional (0 = sin tope) y nunca más que la base; el dueño tiene
  `dueno_min` (0 = apagado; también en efectivo). S/ 30 → S/ 1.00 (3.18 %),
  S/ 90 → S/ 1.13 (1.2 %), monótono. `calcular` trae `cliente_pct_efectivo`
  y `cliente_min_aplicado`; el simulador de la torre suma la tabla "Según el
  precio de la cancha" (`curva`, `_CURVA_PRECIOS` por moneda).
  **TARIFA POR MEDIO + SOBRE LO COBRADO (director, 2-oct-2026, calculadora de
  Culqi: Yape 3.44 % + $ 0.20, "comisiones inafectas a IGV"):** la torre
  mostraba S/ 1.26 de ganancia pero en realidad se ganaba S/ 0.70 con tarjeta
  y S/ 6.28 con Yape (se cobraba de más al jugador). Ahora `calcular(…,
  medio=)` usa la tarifa del medio: Yape `yape_pct` + `yape_fijo` (S/ 0.77) y
  tarjeta `banco_pct` + `pasarela_pct` + `tarjeta_fijo`; IGV solo con
  `igv_aplica`="1" (default "0"); `sobre` default "cobrado" (punto fijo:
  Culqi cobra sobre lo que paga el jugador) → Pichangol gana de verdad lo
  configurado con cualquier medio. S/ 100: Yape jugador 103.39 / dueño 97.84;
  tarjeta 105.47 / 95.78; PCG ≈ 1.25. Medios por moneda `MEDIOS` (PEN: yape,
  tarjeta; USD/BOB: solo "tarjeta" = pasarela hospedada); medio desconocido
  (seña, APK viejo) = tarjeta (`medio_de`). Migración única `m2_tarifas_v2`
  (sobre=cobrado, sin IGV). Cotización con medio: `/pagos/cotizar {medio}`,
  `/web/cotizar?medio=`, `/web/asegurar {medio}`, `/web/pagar` (medio del
  token); la ficha web re-cotiza al cambiar Yape⇄Tarjeta (evento `pcg-medio`
  de `ui.JS_NAV`). Liquidación al dueño con `LiquidacionOnlineReq.medio_pago`
  (`_medio_pasarela`: medio_pago → medio → medio del cobro ligado → tarjeta).
  Torre: secciones Yape / Tarjeta / Cálculo (toggles IGV y "Culqi cobra
  sobre"), simulador con pestañas por medio, comparación y "Pichangol gana de
  verdad". APK: `CargoServicio.cotizarPorMedio`, `PagoTarjeta.cobrar(
  porMedio:)` (la hoja cambia total y resumen al tocar Yape/Tarjeta),
  `ultimoMedioCobro`, `liquidacionOnline(medioPago:)`. Solo RESERVAS.
  Engancha en: `cargo_servicio.cotizar` (reservas en modelo 2 = `_cotizar_
  modelo_2`, siempre activo, desglose "Costo del pago en línea" + "Servicio
  Pichangol"; APK y web lo toman de `/pagos/cotizar` y `/config/cargo-servicio`
  sin cambios de app), `comision_de_linea`, `post_liquidacion_online` (sin
  billetera-first; comisión CONGELADA en el pago con `PagoRegistro.
  modelo_cobro = "m2"`, que `_liquidacion_dict` respeta) y `post_comision_
  reserva` (efectivo: solo el % del dueño; 0 = no se cobra). Simulador
  modelo 1 vs 2 en la torre, en PESTAÑAS (Modelo 1 / Modelo 2, a todo el
  ancho); el operador pone el REPARTO de Culqi (% que paga el jugador; el
  dueño paga el resto) y las dos comisiones PCG (pedido del director: "Dueño
  recibe / Cliente paga antes de comisión PCG" salen de ese reparto). Test
  `tests/test_modelo_negocio.py`.
- **ACADEMIAS = PLAN ACADEMIA (suscripción tipo Spotify) + PAGO DIRECTO
  (decisión del director, 10-oct-2026: "manejemos las academias como una
  suscripción tipo Spotify, no manejamos plata ajena, pero damos beneficios;
  uno es recordar a los alumnos cuándo pagar"; canchas NO cambian):**
  `backend/growth/academia_plan.py`. Flag `acad_modelo` = "suscripcion"
  (default) | "comision" (todo como antes: matrícula/cuotas cobradas en línea
  por Pichangol con comisión). **Plan:** S/ 11.50 · $ 3.00 · Bs 21.00 al mes
  (`acad_plan_precio_<PEN|USD|BOB>`) con prueba gratis `acad_plan_prueba_dias`
  (30, arranca en el 1.er `estado()` de la academia: ficha, panel o cron), por
  ACADEMIA (`stores.planes_academia`, snapshot). Se paga con el SALDO del
  dueño en la moneda de la academia (`pagar`, pago `suscripcion_academia` →
  correo "academia_plan"); pagar en la prueba no pierde días. Renueva solo
  desde el saldo si ya pagó alguna vez y no apagó la renovación (la prueba
  NUNCA se cobra sola). Avisos al dueño (push + correo) a 3 / 1 / 0 días y al
  vencer (`procesar`, cron horario de `main.py`). Sin plan vigente =
  `beneficios(a)` False: la ficha pública queda sin matrícula ("recibe
  matrículas por WhatsApp"), sin recordatorios y con candado en la gestión
  (alumnos, asistencia, evaluaciones, ranking, reportes, chats, sedes,
  cobros); confirmar pagos reportados SIEMPRE se permite. Torre → Cobros →
  **"🎓 Plan Academia"** (`/admin/api/academias-plan[/config|/{id}/cortesia]`:
  modelo, precios, prueba, KPIs, ingreso mensual, +30 días). **Pago
  directo:** la academia registra `cobroDirecto {yape, titular}` (solo PE,
  `validar_cobro_directo`); el alumno yapea y reporta el CÓDIGO DE SEGURIDAD de
  3 dígitos de su comprobante de Yape + N.º de operación opcional
  (`reportar_pago` → cuota `reporte{estado: por_confirmar}` + push al dueño);
  la academia lo compara con la notificación de su Yape y confirma/rechaza
  (`resolver_pago` → `pagada`, `medioPago='yape_directo'`, `operacionId=
  'yape:<op>'`; recibo por correo y push). `datos.mutar_matricula` (FOR
  UPDATE). Sin Yape registrado (o fuera de PE): "Coordina el pago con la
  academia". **Recordatorios a los alumnos** (`recordatorios_alumnos`, cron
  horario, desde las 9:00 de Lima): 3 días antes, el día y al día siguiente de
  vencer, una vez por etapa (`stores.recordatorios_cuotas`); correo genérico
  `correos` evento "aviso". API APK (X-App-Key): `GET /config/academias`,
  `GET /academias/plan/{id}`, `POST …/pagar|renovacion`, `POST
  /academias/pago-directo/reportar|resolver`, `GET …/pendientes?email`. Web
  (`web/academia_plan_web.py` + `/web/matricular-directo`): matrícula sin cobro
  (cuotas pendientes, adelantado = una cuota con el total), caja "Paga a la
  academia" en comprobante y `/mis-clases`, "💜 Pagos por confirmar" en
  `/anfitrion/cobros`, `/anfitrion/academia/plan`, Yape en el editor; los
  endpoints de cobro en línea de academias responden `pago_directo`. APK:
  `academia_plan_service.dart`, `plan_academia_screen.dart`,
  `pago_directo_sheet.dart`, `Academia.cobroDirecto`, `Cuota.reporte/
  medioPago`; config sin cargar = "comision" (comportamiento anterior). Tests
  `tests/test_academia_plan.py`, `tests/test_web_academia_plan.py`.
  **ACADEMIAS OCULTAS EN BOLIVIA Y ECUADOR (decisión del director,
  10-oct-2026: "ocultamos las academias para Bolivia y Ecuador"):**
  `stores.config["acad_paises"]` (default "PE", espejo en `CONFIG_DEFAULT`;
  torre → Cobros → Plan Academia → casillas "Academias visibles en";
  `academia_plan.paises_habilitados/pais_habilitado/habilitada(a)` = país de la
  sede por `moneda_de`). Fuera de esos países: el explorador web no las lista
  (y oculta la pestaña 🎓 si el visitante está en un país no habilitado,
  `C.acadPaises`; sin ningún país la pestaña no se pinta), `/academia/{id}`
  responde "Academia no disponible" (salvo a su dueño), `/l/{id}` 404, la
  matrícula web responde `academia`, y Mi academia web/APK no deja guardar una
  sede ahí. `/config/academias` publica `paises`; el APK
  (`AcademiaPlanService.paises`, default ['PE'] sin config) oculta el chip 🎓
  de Explorar y del mapa, filtra el directorio y esconde "Mi academia" en Modo
  anfitrión si `paisBilletera` no está habilitado (salvo que ya tenga una).
  En los tests la suite habilita los 3 países (`tests/conftest.py`); la regla
  real la prueba `test_academias_ocultas_en_bolivia_y_ecuador`.
  **FASE 2 = YAPE AUTOMÁTICO (hecho 10-oct-2026, "seguimos con la fase 2"):**
  `backend/growth/yape_auto.py`. El dueño activa en el APK → Plan Academia →
  "Confirmar mis pagos automáticamente" (`widgets/yape_auto_card.dart`, solo
  Android, con Yape registrado y plan vigente; aviso destacado de Play antes de
  pedir el permiso "Acceso a notificaciones"; en APK fuera de Play Android 13+
  puede exigir "Permitir ajustes restringidos", la tarjeta lo explica). `POST
  /academias/yape/vincular` (sesión) da un TOKEN DE DISPOSITIVO (solo se guarda
  su SHA-256; un celular por dueño, vincular otro apaga el anterior). El
  servicio nativo `YapeListener` (`tool/android/YapeListener.kt`, lo copia
  `configure_platforms.py` + `<service>` en el manifest + MethodChannel
  `pichangol/yape_auto` en MainActivity: permisoActivo, abrirPermiso,
  abrirInfoApp, configurar, estado, reintentar) ve SOLO los paquetes de
  `yape_paquetes` y manda título + texto a `POST /academias/yape/notificacion`
  (X-App-Key + `X-Yape-Token`; cola de 50 sin red; 401 lo apaga solo). El
  backend lee monto / código (3 dígitos) / nombre con EXPRESIONES EDITABLES en
  la torre (`yape_regex_*`, espejo en `CONFIG_DEFAULT`; si Yape cambia su texto
  se arregla sin APK) y CONCILIA: un pago "por confirmar" de una academia del
  dueño CON plan vigente se confirma (`resolver_pago(..., auto=True)` →
  `reporte.auto`, push "Pago confirmado solo ✅" al dueño + recibo al alumno)
  si coinciden código Y monto total, dentro de `yape_ventana_horas` (48) y la
  coincidencia es ÚNICA en ambos sentidos (ambigua → queda manual, nota
  `ambigua`); cada notificación se usa una vez; Android re-publica → se
  deduplica por huella 24 h. Se concilia al llegar la notificación y al
  reportar el alumno. Notificaciones en `stores.yape_notificaciones` (7 días,
  texto ≤300) y dispositivos en `stores.yape_dispositivos` (snapshot). Torre →
  Cobros → Plan Academia → "📲 Yape automático": encender/pausar, paquetes,
  expresiones, ventana, probador de texto, KPIs y últimas notificaciones
  (`/admin/api/yape-auto[/config|/probar]`). Privacidad declara la lectura.
  **Calibrar:** los textos por defecto suponen "¡Yape! <Nombre> te envió un
  pago por S/ 50. El cód. de seguridad es: 427"; con la primera notificación
  real, revisar en la torre si se leyó (columna Resultado) y ajustar. iPhone:
  sigue manual. Test `tests/test_yape_auto.py`.
  **PAGO POR QR CON MONTO ÚNICO (Ecuador / Bolivia, 11-oct-2026, pedido del
  director: "el usuario escanea el código, paga y el sistema lo registra
  automáticamente"):** `cobroDirecto` depende del país de la sede
  (`academia_plan.medio_cobro_de_pais`): PE = Yape; EC/BO = `{tipo: qr, qr_url,
  app, titular}` (imagen subida a NUESTRO Storage `canchas/academia_<id>/
  qr_cobro_<ms>.jpg`, `_qr_url_valida`; app por SELECCIÓN de `QR_APPS` =
  espejo Dart `QrApps`). El alumno toca "Pagar con QR" → `iniciar_pago_qr`
  crea una INTENCIÓN (`stores.qr_intenciones`, snapshot, id `pq_…`) con monto
  = cuotas + 1..`qr_centimos_max` (49) centavos ÚNICOS entre las vivas del
  mismo dueño y moneda; doble clic/otra pestaña reusa (`clave`), cambiar la
  selección reemplaza; cuotas con `reporte {medio: qr, estado:
  esperando_pago, intencion, pagado}`; vence a `qr_vida_horas` (48, `vencer_qr`
  en el cron) y libera. "Ya pagué" (`marcar_pagado_qr`) → `reportado`, cuotas
  "por confirmar" (la academia confirma a mano si no tiene el celular
  vinculado; tarjeta con "Monto exacto por QR"). **Automático:** el dueño
  elige de sus apps instaladas dónde cobra (`POST /academias/yape/apps`,
  `stores.yape_dispositivos[email].paquetes`, máx. 6, nunca mensajería; native
  `apps` = apps con ícono del lanzador, `<queries>` MAIN/LAUNCHER en
  `configure_platforms.py`) y el `YapeListener` las escucha junto a Yape; el
  backend lee monto/moneda con `qr_regex_monto` (`monto_flexible`: 1.234,56 /
  1,234.56) e ignora salidas de plata (`qr_regex_egreso`: pagaste, enviaste…),
  ambas editables en la torre; `conciliar_qr` confirma la intención viva de
  ESE dueño cuyo monto calza EXACTO, misma moneda si la notificación la dice,
  llegada ≥ creada − 5 min, dentro de la ventana y única en ambos sentidos
  (ambigua → manual) → `confirmar_qr` (todas las cuotas, también familia en un
  QR; `medioPago=qr_directo`, `operacionId=qr:<pq_id>`, recibo con
  "Centavos de identificación"). Endpoints APK `POST /academias/pago-qr/
  iniciar`, `POST …/{id}/pagado`, `GET …/{id}?email=`; web `/web/academia/
  pago-qr/*` + bloque QR en Mis clases y comprobante (QR, monto grande,
  Guardar QR, Copiar monto, Ya pagué, sondeo 5 s, reabre el pago en curso con
  `data-pq-viva`). Editor web/APK: sección "Cobro directo" según el país del
  punto. APK: `CobroDirecto.qr`, `ReportePago.extra` (conserva `medio/
  intencion/pagado` al re-guardar la cuota), `_HojaPagoQr` (Compartir QR para
  abrirlo desde la app del banco), `TarjetaYapeAuto(qr: true)` con "Apps de
  cobro". Academias de EC/BO siguen OCULTAS (`acad_paises`); esto queda listo
  para cuando se abran. **Calibrar con notificaciones reales** de DeUna!/bancos
  (torre → Cobros → Plan Academia → Cobros automáticos → probador). Tests
  `tests/test_pago_qr.py`, `test_pago_por_qr_con_monto_unico_en_la_web`;
  Playwright `$SP/pw_qr.js`.
  **PERÚ: QR DE YAPE OPCIONAL (pedido del director, 15-oct-2026, captura de
  "Cobro directo por Yape": "aquí quiero que el dueño suba su QR para que los
  alumnos escaneen y paguen"):** `cobroDirecto` de PE acepta `qr_url`
  opcional junto al número (`validar_cobro_directo`/`cobro_directo`, misma
  regla `_qr_url_valida`); el flujo sigue siendo Yape + código de seguridad
  (no monto único). Editor web (sección única "Cobro directo a tu academia":
  número solo en PE, QR común "opcional · el de tu Yape" con ✕ Quitar, apps
  solo EC/BO, un solo titular `#cdTitular`) y APK (`_filaQr`); "Paga a la
  academia" muestra "O escanea su QR" + Guardar QR (web `.pd-qr`, APK hoja
  Yape). Test `test_peru_yape_con_qr_opcional`.
- **PAGOS PERDÍAN DATOS AL REINICIAR (bug de plata hallado el 2-oct-2026):**
  `pg.cargar_normalizado` REEMPLAZABA los pagos/reclamos del snapshot por las
  filas de `growth_pagos`/`growth_reclamos` (solo 10/21 columnas) → tras cada
  arranque se perdían `liquidado` (una liquidación pagada volvía a "por
  pagar"), medio, comisión congelada, cargo… Ahora `cargar_pagos_rows` /
  `cargar_reclamos_rows` MEZCLAN: manda el snapshot y la tabla solo agrega
  ids faltantes. Test `test_arranque_no_pierde_lo_que_la_tabla_no_guarda`.
- **CARGO POR SERVICIO + MODELO DE COMISIONES (diseño aprobado,
  27-sep-2026; FASES 1 a 4 HECHAS, fase 5 = encendido pendiente):**
  `docs/diseno-cargo-por-servicio.md` (decisiones del director en § 7,
  estado en § 8). Dos lados como Airbnb: comisión 5 % mín S/ 2 a quien
  recibe (reservas y academias) + cargo por servicio al cliente 5 % hasta
  S/ 500 + 2 % del excedente (mín S/ 2), Pichangol absorbe la pasarela,
  red de seguridad de margen mínimo con la tarifa real de Culqi, desglose
  ⓘ con textos por deporte en la torre, mes a mes agrupado por familia,
  Yape por defecto en PE (APK: `pago_tarjeta_sheet`; WEB, pedido del
  director 27-sep-2026 "que Yape salga como pantalla principal": el Checkout
  v4 de Culqi abre SIEMPRE en Tarjeta aunque `paymentMethods` liste Yape
  primero —probado en QAS—, así que el medio se elige en NUESTRA página con
  `ui.selector_medio_pago()` (chips Yape · Recomendado / Tarjeta en el
  resumen, Yape preseleccionado) + `ui.medio_pago_mini()` (chip en la barra
  fija móvil, alterna al tocar) sincronizados por `pcgMedioPago()` en
  `JS_NAV`, y Culqi se abre SOLO con ese método; test
  `test_yape_es_la_pestana_principal_del_checkout_web`). **RESUMEN DE TU
  PAGO antes de Culqi (pedido del director, 28-sep-2026: "a la hora de
  pagar no veo el detalle del servicio"; el iframe de Culqi solo muestra el
  total y no admite líneas):** `pcgResumenPago({moneda, medio, lineas:[{t,m}],
  cargo:{monto,titulo,html,ahorro}, total, nota})` en `JS_NAV` = modal
  `pcgConfirmar` con las líneas (turnos+extras / personas del carrito), el
  cargo con `<details>` "Qué incluye", "Ahorras…" en familia, "Total a
  pagar hoy" y botón "Continuar con Yape|tarjeta · S/ X" / "Volver". En la
  RESERVA va DESPUÉS de `/web/asegurar` (monto y cargo del servidor; Volver
  → `liberar()`); en la MATRÍCULA antes de `Culqi.open` (`pagar.confirmado`
  evita el bucle). CSS `.pcg-rp`. Playwright `$SP/pw_resumen.js`. **APK igual (queja del director, 29-sep-2026: "no veo el detalle donde se agrega el servicio PCG como en la web"):** `PagoTarjeta.cobrar(detalle: DetallePago(lineas: [LineaPago…], cargo:, nota:))` pinta `ResumenPagoCard` ("Resumen de tu pago": líneas, `FilaCargoServicio` ⓘ con el ahorro, "Total a pagar hoy") dentro de la hoja de Culqi y, en Libélula/PayPhone/simulada, como hoja previa "Continuar con … / Volver" (`_confirmarResumen`). Lo mandan la ficha del local (turnos, premio, extras + boleador, puntos; seña con "el resto lo pagas en la cancha"), el flujo de una hora, el carrito de matrícula y Mi familia/cuotas. La ficha relee `/config/cargo-servicio` al abrirse. Sin el flag de la torre encendido la línea del cargo NO sale (ni en la web ni en el app). **Fase 1:** `pagos/cargo_servicio.py`
  (`cotizar`, `cargo_centimos`, `red_de_seguridad`, `desglose`,
  `publico`, `validar_y_guardar`, `sin_cargo_recientes`; params
  `cargo_<PEN|USD|BOB>_pct|min|tramo|pct_exc|margen_min` y flags
  `cargo_activo_<linea>` en `stores.config` con espejo en `CONFIG_DEFAULT`
  —test lo exige—; textos en `stores.cargo_servicio_textos`), `GET
  /config/cargo-servicio` (público), `POST /pagos/cotizar` (X-App-Key),
  `GET/POST /pagos/cargo-servicio/config` (admin), campos
  `cargo_servicio_centimos/cargo_desglose/cargo_ajuste_centimos` en
  `LiquidacionOnlineReq`, `MatriculaReq` y `PagoRegistro` (EN la fila de la
  liquidación/matrícula, no registro aparte), `_liquidacion_dict` con
  `cargo_servicio_soles`, `ingreso_pcg_soles` y `margen = comisión + cargo −
  pasarela` (estimada sobre precio + cargo), torre → Cobros → "🧾 Cargo por
  servicio". Arranca APAGADO por flag en ambos ambientes. Test
  `tests/test_cargo_servicio.py`. **Fase 2 (web, hecha 27-sep-2026):** `GET
  /web/cotizar` (público, céntimos; usa `pagos.router.cotizacion_para`);
  reserva: `_cotizacion_reserva` = misma cotización en `/web/asegurar`
  (`total_centimos` = precio + cargo, `cargo`) y en `/web/pagar` (cobra el
  total, cargo + desglose en el `cobro_web` y en `LiquidacionOnlineReq`; el
  dueño recibe sobre el PRECIO); JS con línea "Cargo por servicio Pichangol
  ⓘ" (`pcgAvisar({html})`, `ui.py` acepta `html`), total y botón con cargo;
  academia: una cotización sobre la SUMA del carrito con `partes` → línea +
  "Ahorras S/ X pagando en familia", `pagar()` espera la cotización antes de
  abrir Culqi, `_cobrar_y_matricular` guarda `pagoWeb.cargo/cargoDesglose/
  cargoRegla/cargoPersonas/cargoAhorro`; comprobantes de reserva y matrícula
  (individual y familiar) con la línea, "Pagado hoy" y `<details>` "Qué
  incluye" (`ui.desglose_cargo_html`); tarjeta "Tu comisión Pichangol
  incluye" (`ui.tarjeta_comision`) en Ingresos y Mi academia; términos 3-bis.
  Con el flag apagado NADA cambia (cfg `cargo:false` → el JS no cotiza).
  Test `test_cargo_por_servicio_en_la_web_reserva_y_matricula`. OJO fase 4:
  la cancelación web aún devuelve el 100 % del cargo de Culqi (precio +
  cargo); con la política aprobada se devolverá el precio y el cargo solo a
  saldo. **Fase 3 (APK, hecha 27-sep-2026):** `lib/models/cargo_servicio.dart`
  (`CargoServicio.cargar()` cache-first de `GET /config/cargo-servicio`,
  `cotizar()` = `POST /pagos/cotizar` con caché → respaldo regla local sin
  red de seguridad; `CotizacionCargo`) + `widgets/cargo_servicio_info.dart`
  (`FilaCargoServicio` ⓘ, `mostrarDesgloseCargo`, `CotizadorCargo` para
  cotizar desde `build()`). Reserva (`club_detalle._ResumenReserva` +
  `_reservar`, `cancha_detalle`): cargo SOLO sobre lo pagado en línea (total
  o seña; efectivo no lleva), `PagoTarjeta.cobrar(base + cargo)`,
  `agregarReservasJugadorMulti(cargo:)` → `Reserva.cargoServicio/
  cargoDesglose` (1.ª hora; columnas `cargo_servicio`/`cargo_desglose` de
  `pichangol_reservas`, SQL `docs/piloto/supabase_reservas_cargo.sql`, el
  repo reintenta sin ellas si faltan) y `_accionContable` → `liquidacionOnline
  (cargoServicioCentimos:…)`. Academia (`_HojaDatosAlumno`, `_CarritoCard`,
  `_pagarMatriculas`, `_MiFamilia`, `_pagarCuotas`): una cotización sobre
  todo el pago con `partes` por persona ("Ahorras X"), `registrarMatricula
  (cargoServicioCentimos:…)`, `Cuota.cargoServicio/cargoPersonas` en la 1.ª
  cuota pagada (`matricular(cargoServicio:)`, `marcarCuotaPagada(
  cargoServicio:)`; varias academias → `CargoServicio.repartir`).
  Comprobantes: pase de Mis reservas, Mis pagos (`Reserva.totalPagado`),
  comprobante de cuota; el web `/reserva/{id}` lee el cargo de la fila si no
  hay `cobro_web`. Con el flag apagado el APK no cotiza ni pinta nada.
  **Fase 4 (hecha 27-sep-2026):** POLÍTICA DE DEVOLUCIONES
  (`pagos/devoluciones.py`, aprobada por el director): a SALDO 100 % con
  cargo al instante (`stores.acreditar` + `PagoRegistro devolucion_saldo`,
  `cobro_web` → `devuelto_saldo`); al medio ORIGINAL solo el precio (el
  cargo cubre lo que Culqi ya cobró); ARREPENTIMIENTO (≤ 1 h del pago y
  > 24 h para el turno, envs `ARREPENTIMIENTO_HORAS`/`_MIN_HORAS_TURNO`) y
  CANCELA EL ANFITRIÓN = 100 % con cargo; TARDE = sin devolución.
  `estado_cancelacion(..., cancela_anfitrion)` trae `politica` y
  `_cancelar_reserva(filas, c, email, medio=, cancela_anfitrion=, quien=)`
  es el único que mueve plata; `POST /web/cancelar {ref, medio}` (modal con
  radios saldo/original, `data-opciones`) y `POST
  /anfitrion/reserva/{id}/cancelar` (botón "↩ Cancelar y devolver al
  jugador" en el calendario web; costo de pasarela → `ajuste_cancelacion`
  del dueño). `/legal/devoluciones` reescrito. MES A MES AGRUPADO:
  `procesar_renovaciones_alumnos` cobra en UN cargo las vencidas de la misma
  `(email, card_id)` con una cotización (`partes`) y reparte el cargo
  (`cargo_servicio.repartir`) en cada `matricula_online` (`chr_` real en la
  1.ª, `chr_#k` en las demás, `cargo_id` en todas); rechazo → grupo entero
  `pendiente_pago`. Yape por defecto en PE (`pago_tarjeta_sheet`). Tests
  `test_politica_de_devoluciones_con_cargo_por_servicio`,
  `test_mes_a_mes_agrupado_por_familia`. **CANCELAR DESDE EL APP con la
  misma política (27-sep-2026):** `GET /pagos/reserva/cancelacion/{ref}` +
  `POST /pagos/reserva/cancelar {ref, email, medio}` (X-App-Key) reusan el
  motor web; `_cargo_app` halla el `chr_` de un pago hecho EN EL APP desde la
  liquidación (`cargo_id` / inferencia) → reembolso Culqi directo, sin él
  `manual`; APK `mis_reservas_screen._cancelarPagadaEnLinea` + hoja
  `_HojaCancelarOnline`, `AppState.cancelarReserva(r, enNube: false)`. Test
  `test_cancelacion_desde_el_app_con_la_misma_politica`. Falta solo la fase 5
  (encender en QAS y, con "pasa a PRD", en producción).

- **Community Manager AUTÓNOMO (servicio estrella, ingreso recurrente):** la
  visión del director NO es "generar posts para que el dueño publique a mano"
  (eso ya existe, `community_manager_screen.dart` + `backend/growth/marketing/`).
  Es un **agente que mueve las redes de la academia/cancha SOLO, sin intervención
  manual** (suscripción ~S/100/mes): genera foto/video/copy/hashtags y **publica
  automático** en su Instagram/Facebook, en un calendario; el dueño solo entra a
  sus redes y ve que ya se posteó. Debe ser **configurable** (auto vs
  aprobar-antes; frecuencia; tono). **Estado (Fase 0 ya en código):**
  (1) **generación de media** — flyer de marca (`marketing/flyer.py`, Pillow,
  fuente empaquetada, plantillas por tipo) **y reels/video** (`marketing/reel.py`,
  Pillow+`imageio-ffmpeg` **empaquetado**, Ken Burns con variedad de movimiento,
  9:16, con **música ORIGINAL libre de regalías** —`marketing/musica.py`, síntesis
  numpy pad+kick por mood según el tipo, muxeada como AAC); (2) **scheduler** (`main.py` cron 30 min → `cm.procesar_cm_
  pendientes` en hilo) pre-arma flyer+reel por academia suscrita; (3) **auto-
  publish Meta** — `redes.publicar(texto, imagen_url, video_url)` sube foto **o
  reel** (IG Reels: contenedor `media_type=REELS` + poll de estado + publish; FB
  `/videos`), con **modo sandbox** que simula todo (test end-to-end sin Meta);
  el CM lo dispara solo si `auto_publicar` + redes conectadas (`cm._auto_publicar`
  usa `config.PUBLIC_BASE_URL` para la URL pública de la media). **APK:** en "Post
  del día" hay toggles "Publicar automático" + "Publicar solo en mis redes" y botón
  "Crear/Compartir reel". **Bloqueador real:** **App Review + Business Verification
  de Meta** (permisos `pages_manage_posts` / `instagram_content_publish`; la ruta
  `produccion` no corre hasta que Meta apruebe — ojo cuenta ya tuvo problemas).
  Pendiente: (4) guardrails/marca, música licenciada en el reel, push "tu post está
  listo" al dueño (vía FCM de Supabase, el backend growth no hace FCM), IA de imagen
  para negocios sin buenas fotos, y el candado "usuario pro" (#28).
- **Perfil/página de cada academia = HUB (NO clonar Facebook):** decisión de
  producto — NO construir una red social horizontal desde cero (efectos de red
  brutales, alto costo, bajo ROI). En su lugar, la **landing pública
  (`/l/{id}`, SEO en pichangol.app)** evoluciona a la "página" del negocio
  (galería, horario, reseñas, botón **Seguir**), y el engagement in-app se hace
  con lo que YA existe (**canales** = difusión tipo WhatsApp Channels, **estados/
  historias**, **rankings**, **retos**, **marketplace**). El CM autónomo empuja
  el contenido HACIA AFUERA (IG/FB, donde ya está la audiencia). Tesis: **capa
  social VERTICAL (deporte) sobre un core transaccional (reservas/pagos)**, no un
  FB genérico. Comparable de mercado que valida el modelo: **Playtomic** (reservas
  + comunidad + rankings + perfiles de jugador); otros: MindBody/ClassPass,
  Spond/Heja (gestión de equipos). Pendiente: barrido de mercado ligero.
- Conexión con redes sociales (Fase 1): stub, **habilitado solo tras verificar
  dueño** (`docs/conexiones-sociales.md`).
- Política **RLS de DELETE** en `pichangol_canchas` (para que el borrado también
  sea en la nube / sobreviva reinstalación).
- ~~`search_path` fijo en las funciones trigger de push~~ HECHO en QAS y PRD
  (sep-2026, `docs/piloto/supabase_push_funciones_search_path.sql`). Si se
  crea una función `notificar_push_*` nueva, agregarla a la lista del script
  y correrlo en ambos ambientes.
- Validación en sitio (motorizado) como fase de endurecimiento.
- Apelación a Meta (cuenta bloqueada) + Twilio Sandbox como respaldo OTP.
- Idea biométrica para validación de dueño (madurar).
- **Validación de documento en "Verificar identidad" (por país):** ya implementado
  Perú (DNI vs RENIEC/Factiliza; trae fecha de nacimiento → edad para categorías
  de campeonato; no guarda foto del doc). Pendientes:
  1. **Ecuador (cédula):** el usuario tiene un API propio → falta enchufarlo
     (endpoint + token) y activar el camino "por número" poniendo `consultaDoc:
     true` en `PaisConfig['EC']` + `consultar_cedula` en el backend (espejo de
     `identidad.consultar_dni`). Devolver también fecha de nacimiento.
  2. **Bolivia (CI):** no hay API oficial → **OCR on-device** (recomendado:
     `google_mlkit_text_recognition`, gratis/offline) para (a) confirmar que la
     imagen ES un documento (palabras "CÉDULA/IDENTIDAD/ESTADO PLURINACIONAL",
     patrón de número/fecha) y bloquear imágenes cualquiera, y (b) extraer nº +
     nacimiento. **Ojo build:** agregar plugin nativo puede romper Flutter 3.24.5
     → probar en CI aislado antes de mergear. Alternativa sin plugin: OCR en la
     nube (Google Vision), pero cuesta y viaja el dato personal.
- **COSTO DE GOOGLE PLACES (factura del director, 1-oct-2026: USD 247.64,
  previsión USD 460 en octubre; el SKU dominante era "Places API Text Search
  Pro"):** cada llamada a la Edge `places-cerca` hace ~18 Text Search Pro (12
  frases + páginas extra) ≈ USD 0.60. Causas: la web llamaba DOS veces por
  visita (sin y con `fotos=1`), re-descubría al mover el mapa cada ~1 km, su
  caché vivía solo en memoria (se borraba en cada despliegue) y no leía la
  cosecha del APK; el APK llama a Google en cada apertura de Explorar si la
  zona tiene < 8 canchas cosechadas; sin `robots.txt`. Arreglos: (1)
  `web/descubrir.py`: cosecha compartida `pichangol_canchas_cache` primero
  (lee y escribe, mismo formato que `CanchasCacheRepo`), Google solo si no
  hay consulta a ≤ `places_cobertura_km` (20 km desde el 2-oct-2026, decisión del director; antes 3) en 30 días (`stores.places_zonas` {zona: {t, lat,
  lng}} en el SNAPSHOT, sobrevive despliegues; se persiste en segundo plano
  porque llega por GET), una sola llamada SIN fotos, candado por zona, tope
  diario `places_web_tope_dia` (120, `stores.places_uso`), logs `[places]`;
  (2) explorador web: una llamada por visita y botón "🔎 Buscar canchas en
  esta zona" al mover el mapa (`.btn-zona`) en vez de buscar solo; (3)
  `GET /robots.txt` bloquea `/web/`, `/admin`, `/pagos/`, `/anfitrion`…; (4)
  la Edge `places-cerca` guarda cada respuesta en `pichangol_places_consultas`
  (SQL `docs/piloto/supabase_places_consultas.sql`, sin políticas: solo
  service role) y la reusa para cualquier punto a ≤ `PLACES_CACHE_KM` (secret de la Edge,
  default 20 km; elige la consulta guardada más cercana) (30 días; 1 día si
  pide fotos) → también ahorra con APKs VIEJOS. Fail-open sin la tabla.
  **Hay que correr el SQL y redesplegar la Edge en cada ambiente** (QAS: el
  director lo hizo desde el panel de Supabase → Edge Functions → Code →
  Deploy updates, sin CLI; PRD: hecho vía conector, v7). Tests
  `tests/test_places_costo.py`. **(5) FOTOS DEL APK (2-oct-2026):** la
  tarjeta de una cancha descubierta y su ficha ya NO llaman a Google desde
  el teléfono (antes Place Details + descarga de cada imagen con la llave en
  la URL, en cada apertura y por cada usuario): `PlacesService.fotosFicha(id,
  nombre:, ubicacion:)` pide `GET /web/foto` al backend, que guarda las
  fotos por lugar en `pichangol_lugares_fotos` 30 días para todos y devuelve
  URLs públicas sin llave; una sola petición en vuelo por lugar, caché de
  sesión, fail-safe []. Los APK anteriores siguen pidiéndolas a Google hasta
  actualizarse. **(6) OPENSTREETMAP como COMPLEMENTO permanente (director,
  2-oct-2026: "siembra OSM solo con nombre… sin que afecte lo actual"):**
  Google sigue siendo la fuente principal (a OSM le faltan 27-41 % de los
  locales comerciales); OSM suma gratis y para siempre (ODbL, atribución "©
  colaboradores de OpenStreetMap") las canchas CON NOMBRE que Google no trajo.
  Datos: `backend/growth/web/osm_canchas.json.gz` (2712 filas de 12 ciudades
  PE/EC/BO, `tool/medicion_osm.py` en Actions) → `web/osm.py::procesar`: sport
  → deporte Pichangol (multi → del nombre o fútbol; vacío → `descubrir.
  deporte_de`; deportes que no reservamos, fuera), descarta nombres genéricos
  ("Cancha 2", "Losa deportiva") y los descartes de la heurística + lozas/
  polifuncionales/colegios del APK, agrupa mismo nombre a ≤150 m → **1468
  locales**. Web: `descubrir_cerca` las SUMA tras Google/cosecha (tope propio
  40, nunca desplazan un resultado de Google), sin duplicar Google, cosecha ni
  registradas (≤150 m o mismo nombre); `fuente: "osm"`, id `osm_…`; jamás van
  a la cosecha; `/web/foto` con `osm_` responde `origen: osm` sin tocar Google
  ni la Edge; tarjeta sin `data-buscar` + "© OpenStreetMap"; `/lugar/osm_…`
  funciona (Cómo llegar, Reclámala) con atribución. Tabla
  `pichangol_canchas_osm` (SQL `docs/piloto/supabase_canchas_osm.sql`, RLS
  lectura pública) que el backend siembra al arrancar en el hilo `pcg-osm`
  SOLO si está vacía o cambió el archivo (`stores.config[
  osm_semilla_version]`, log `[osm]`). Edge `places-cerca`: SOLO con `osm=1`
  (APK nuevo) suma hasta 60 OSM del radio en formato place (`fuente: 'osm'`,
  `deporte`), nunca las guarda en `pichangol_places_consultas`; sin `osm=1` la
  respuesta es idéntica (APKs viejos tratarían el id como de Google). APK:
  `Cancha.esOsm`, id `osm_…` (nunca `gp_`), deporte de la Edge, sin fotos ni
  llamadas a Google, fuera de la cosecha (no infla su conteo de ≥8), badge "◎
  EN EL MAPA" + `widgets/atribucion_osm.dart`; si la Edge trae solo OSM se
  hace el mismo fallback directo a Google de siempre y se suman. Términos
  7-bis atribuyen OSM. En tests OSM va apagado por defecto
  (`tests/conftest.py`). **Pendiente:** correr el SQL y redesplegar la Edge en
  cada ambiente (PRD con autorización). Test `tests/test_canchas_osm.py`.
- **Explorar carga rápida (idea del usuario, para más adelante):**
  1. **GPS colgado con mala señal:** Explorar se queda en "Detectando tu
     ubicación…" indefinidamente. Fix: timeout al GPS + caer a última ubicación
     conocida / default por país + botón reintentar; mostrar canchas ya con esa
     ubicación y reordenar por cercanía cuando el GPS resuelva.
  2. **Cosechar canchas a Supabase (no bajar todo en vivo cada vez):** llenar
     `pichangol_canchas` una vez con las descubiertas de Google (place_id +
     nombre + dirección + lat/lng + deporte) y que la app LEA de la tabla
     (instantáneo, offline-friendly, menos costo Google); la reserva sigue en
     vivo. Cuidados: **no** guardar fotos de Google (caducan + licencia) → foto
     diferida/placeholder en la lista y foto real sólo en canchas reclamadas;
     **refresco periódico** de la zona (frescura + ToS). Prioridad: que la lista
     NO se bloquee por GPS ni por fotos.

### Memoria sesión pagos/reservas (ago-2026)

**Ya HECHO (en el APK):**
- **Reserva online = pagada automático** (`pagado=true` si `cobro=='online'`): el
  dueño NO marca como pagado lo que el jugador pagó por Culqi. Efectivo/seña sí
  los marca (hay efectivo por cobrar).
- **Trazabilidad `medioPago`** en `Reserva` (yape/tarjeta/efectivo/sena/manual):
  se captura al reservar (online lee `PagoTarjeta.ultimoMetodo`), viaja a Supabase
  (col `medio_pago`) y se muestra como chip en Reservas del dueño.
- **Reporte "Cuánto vas a recibir"**: `_ResumenComision` (reporte_canchas) ahora
  se calcula de `appState.movimientos` (los mismos que la billetera), desglosado
  por fuente (comisión del pago vs de tu saldo) → **cuadra EXACTO con "Por
  recibir"** de la billetera. Antes estimaba 5% local y no cuadraba.
- **Recordatorio LOCAL "cobra en efectivo"** (`recordatorio_service.dart`,
  `flutter_local_notifications` + `timezone`, modo INEXACTO): se programa en el
  teléfono del DUEÑO al sincronizar, 30 min antes, para reservas efectivo/futuras/
  no pagadas de sus canchas; se cancela al marcar pagado. **Requiere desugaring**
  (inyectado en `tool/configure_platforms.py::configurar_desugaring`).
- **Fix privacidad billetera**: `sincronizarSaldo` refleja SIEMPRE el backend
  (lista vacía → limpia); `_limpiarDatosDeSesion` vacía movimientos/saldo. Un
  jugador ya NO ve los movimientos del dueño.
- **Push "tu cancha fue aprobada"** (`supabase/functions/push-aprobacion`, el
  growth la dispara al aprobar) — código listo, falta DEPLOY (tarea laptop).
- **"Dejar en virgen"** ya vacía de verdad: local + nube + tombstones (canchas y
  academias) + reclamos + billetera del backend (`/pagos/reset-mi-billetera`) +
  colas de contabilidad. Sin data demo (no se auto-siembra academia/canchas, saldo 0).

**DECISIONES de producto:**
- **Seña**: la decide el DUEÑO por cancha (`senaPct`), NO el jugador (elegirla
  mataría la protección anti no-show + baja conversión). Default recomendado 30% ⭐.
  Seña por franja pico/valle = **post-piloto** (falta data de no-shows).

**PENDIENTES (ver tasks):** SQL `medio_pago` en Supabase; deploy Edge Function
`push-aprobacion` + envs Railway; SQL limpieza (academia demo + RLS academias);
filtro Online/Efectivo en Reservas + medio en reporte/estado de cuenta;
auth por usuario en `/pagos/movimientos` (PROD).

### Memoria sesión duración de turno + Servicios + Pro (ago-2026)

**Ya HECHO (en el APK):**
- **Bug "duración 1.5h": el cliente veía 1h.** Cadena de fixes:
  (1) `AppState.canchaVigente(c)` → versión más fresca por id (canchasExtra >
  canchasRemotas > descubiertas), con **fallback por sitio**: si lo mostrado es la
  cancha DESCUBIERTA de Google (`registrada=false`, id=place_id), cae a la MISMA
  cancha registrada cercana (Supabase) para usar su duración/precio reales.
  `club_detalle`/`cancha_detalle` leen `canchaVigente` y la ficha **baja canchas
  frescas de Supabase al abrir** (`_refrescarCanchasYFicha`).
  (2) `CanchasRepo.actualizar` ahora hace **UPSERT** (antes UPDATE): persiste aunque
  la fila no existiera. `_toRow` manda `duracion_slot_min` siempre.
  (3) **Causa raíz real:** la misma cancha tenía **VARIAS filas en Supabase** (ids
  distintos por re-registros de prueba); `_dedupPorLugar` conservaba en otro equipo
  un id que seguía en 60. Fix: `_propagarEdicionADuplicados` propaga
  duración/precio/horario/seña/valle a todos los duplicados del mismo lugar (local
  + nube) al editar. SQL: `docs/piloto/supabase_duracion_slot.sql` (columna),
  `docs/piloto/diag_canchas_duplicadas.sql` (ver duplicados),
  `docs/piloto/dedupe_canchas.sql` (dejar 1 fila: reapunta reservas + borrado lógico).
- **Verificación de guardado en la nube:** al editar (no reclamo) la app reescribe y
  RELEE `duracion_slot_min` de Supabase; si no persistió (columna/RLS) avisa al dueño
  en rojo en vez de "✅ actualizada" (`CanchasRepo.leerDuracion`).
- **Diagnóstico TEMPORAL en la ficha** (`club_detalle`): línea roja
  "🔧 dur Nmin · id … · reg … · fuente …" (`AppState.fuenteCancha`). **Quitar** una
  vez cerrado el tema de duración.
- **Servicios Pichangol OCULTO en el piloto** por feature flag
  `lib/config/features.dart` → `kServiciosPichangolActivo = false`. Se ocultaron
  TODOS los accesos (Mis canchas, academia shell/Mi academia, crear/editar academia,
  "Post del día", "Generar con IA" en canales). Código y backend intactos → reactivar
  = poner el flag en `true`.
- **Versión visible en Ajustes:** pie con "Pichangol · versión X (build N)" +
  `pichangol-N.apk`, toca para copiar (`package_info_plus`). El build = `run_number`
  del CI = nombre del APK.

**PENDIENTES nuevos (ver tasks) — pedido del director:**
- **Push al JUGADOR cuando el dueño le crea una RESERVA MANUAL** (hoy la reserva
  manual no notifica al usuario). Reusar arquitectura FCM/Edge Functions (device-first).
- **Notificaciones de ACADEMIA:** matrícula de alumno, pagos/cuotas (vencida, pagada),
  etc. → push al alumno/apoderado y/o al dueño.
- **Candado PRO:** **Reserva manual** y **Bloqueo de horas** pasan a ser features de la
  **suscripción Pichangol Pro** (gate `appState` tipo `esPro`/`pro_activo`, con CTA
  "Hazte Pro" — ver `hazte_pro_screen.dart` y `stores.pro_activo` del backend).
- **PUNTOS PICHANGOL (fidelidad, HECHO ago-2026) — ARQUITECTURA DERIVADA:**
  los puntos GANADOS se DERIVAN de las reservas del jugador (`AppState.
  misPuntos/_puntosDe`: 1 pto por S/1 de `totalConExtras` de reservas
  `traidaPorApp` PAGADAS, últimos 12 meses — sin contador aparte = sin doble
  acreditación, retroactivo y consistente entre equipos). Online acredita al
  instante; EFECTIVO al `marcarPago` del dueño (el jugador exige que marquen);
  MANUAL no acumula. Lo CANJEADO vive en Supabase `pichangol_puntos_canjes`
  (`PuntosRepo`; disponibles = ganados − canjeados; `cargarPuntosCanjeados` en
  login + reset por cuenta en logout). CANJE EN CHECKOUT (hecho): toggle en el
  resumen de `club_detalle` (`usarPuntos`), 100 pts = S/3, solo pago online en
  S/, 1 canje por reserva; el descuento lo absorbe la comisión PCG (la
  liquidación al dueño va con el precio completo). La WEB lo ofrece igual
  desde el 1-oct-2026 (`web/beneficios.py`); una cancelación web con
  devolución inserta una fila NEGATIVA (−100) que devuelve los puntos; desde
  el 1-oct-2026 también para canjes hechos en el APK (y la devolución en plata
  nunca supera lo cobrado). UI: tarjeta en Mis reservas
  (`_PuntosCard`) + pantalla "Mis puntos" en Perfil (`mis_puntos_screen.dart`).
  SQL: `docs/piloto/supabase_puntos_canjes.sql`. OJO: el backend growth
  `/puntos/*` es el motor de INCENTIVOS growth (traer_cancha, etc.; ahora con
  caducidad FIFO 180d y valor 100 pts = 3 configurable) — el APK NO lo usa
  para la fidelidad de reservas. Push "te llegaron puntos": HECHO (reservas
  efectivo al `marcarPago`; bodega al entregar).
  **PUNTOS POR BODEGA (decisión del director, ago-2026):** SOLO los pedidos
  de bodega **pagados con SALDO Pichangol** suman puntos (incentivar la
  billetera; el efectivo del local NO acumula — cero comisión + fraude
  fácil). Derivado igual que reservas: `BodegaRepo.puntosBodegaCliente`
  (pedidos `pagado=true` + `entregado`, 12 meses) → `AppState._puntosBodega`
  (`cargarPuntosBodega` en login/splash/Mis puntos) se SUMA en `misPuntos`.
  Push ⭐ al entregarse (`avisarPuntosBodega`); nudge "⭐ ganas +N puntos"
  en la confirmación del pedido; historial unificado en `mis_puntos_screen`.

### Horarios de cancha (apertura/cierre) y cruce de medianoche
- `Cancha.horariosSlots()` genera los INICIOS reservables de apertura a cierre en
  pasos de `duracionSlotMin`. **REGLA (decisión del director, sep-2026): la hora
  de CIERRE es la hora en que EMPIEZA el último turno** — cierra 23:00 → último
  turno 23:00–00:00; cierra 00:00 → 00:00–01:00 (madrugada del día siguiente);
  con turnos de 90 min el último es el mayor inicio ≤ cierre (07:00→23:00:
  22:00–23:30). Excepción: 24 h (00:00→00:00) = 24 turnos sin repetir el de
  medianoche. Antes el turno debía caber COMPLETO antes del cierre (último
  22:00–23:00) y los dueños decían "sí atiendo a las 23:00". `web/horarios.py::
  slots` y `abiertaA` del explorador web son ESPEJO de esta regla; el texto de
  ayuda del selector de horario del APK lo explica al dueño.
- **Cierre que CRUZA MEDIANOCHE:** si `cierre <= apertura`, el cierre cae al día
  siguiente (`fin += 24h`). Cubre "hasta medianoche" (07:00→00:00, último turno
  23:00–00:00), cancha nocturna (18:00→02:00) y **24 h** (00:00→00:00).
  `minutosEnHora` envuelve con `% 24` (1440 → `00:00`).
- **Fecha calendario REAL (producción):** los turnos de madrugada (hora < apertura)
  se ligan a su fecha real = día base + 1. Helpers en `Cancha`: `slotEsMadrugada`,
  `fechaRealSlot(baseIso, hora)`, `reservaEnSesion(baseIso, rFecha, rHora)`. Toda
  ocupación/bloqueo/precio/guardado de reserva usa la fecha real por slot
  (`agregarReservasJugadorMulti`, `agregarReservaManual`, `club_detalle._fechaSlot`,
  `cancha_detalle`). La **agenda** muestra la SESIÓN del día (incluye la madrugada
  del día siguiente vía `reservaEnSesion`); KPIs y match por slot usan la fecha real.
- `reserva_manual_screen._ocupada` también usa la fecha real por slot (marca
  ocupado un slot de madrugada ya tomado).

### Nota billetera/reservas (recordatorio de diseño)
- **Billetera (`cuenta_screen`)** = plata que pasa por la APP: pagos ONLINE del
  dueño ("por recibir"/liquidación), comisiones, recargas, Pro. Re-sincroniza al
  abrir (`flushContabilidad` + `sincronizarSaldo`) para reflejar un pago online
  recién hecho.
- **Reserva MANUAL del dueño** (`agregarReservaManual`, `traidaPorApp:false`) =
  cliente propio, **fuera de comisión**: NO genera movimiento en la billetera (a
  propósito); aparece en **reporte/caja del día**. Solo las reservas pagadas por
  la app (online) generan "por recibir".
- **Sync config de canchas entre equipos del mismo dueño:** la nube manda.
  `cargarCanchasRemotas` → `_sincronizarConfigLocalDesdeNube` actualiza
  `canchasExtra` (duración/precio/horario) desde Supabase. "Mis canchas" la llama
  al abrir y en pull-to-refresh.
- **`build` del footer de Ajustes = versionCode de Android** (arm64 → 2xxx), NO el
  número del APK (`pichangol-N.apk`). Para comparar equipos basta que coincida.

## Tips operativos

- La red del entorno de Claude **bloquea** llamadas salientes al backend de
  Railway (proxy 403). No intentar curl al backend; usar el **botón de
  diagnóstico in-app** o pedir captura al usuario.
- Cada push a la rama **redespliega `pg-backend`** (lo reinicia). Evitar pushes
  innecesarios mientras el usuario prueba el flujo de reclamo en vivo.
