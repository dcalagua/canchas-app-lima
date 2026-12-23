# Rediseño CanchaLibre — Estilo Airbnb (Análisis, Sistema de Diseño y Flujos)

> **Alcance:** Auditoría visual y de flujos de las ~113 pantallas únicas (226 capturas escritorio/móvil en `CanchaLibre_capturas_2026-12-21`) y propuesta completa de rediseño estilo Airbnb para revisión con gerencia antes de tocar la rama productiva (`backend/growth/web/`).
>
> **Prototipo interactivo clickable:** [`docs/rediseno-airbnb/index.html`](../rediseno-airbnb/index.html) (abrir en el navegador con `open docs/rediseno-airbnb/index.html`).

---

## 1. Diagnóstico rápido de la plataforma actual (`v2 / Rediseño Azul`)

La plataforma ya cuenta con una arquitectura funcional muy completa (explorador multi-país, ficha con turnos por franja y hora feliz, pagos Yape/Culqi/comprobante, academias, liga, billetera, 21 módulos de anfitrión y torre de control). Sin embargo, el estilo actual **se aleja de la experiencia limpia, luminosa y orientada a la conversión de Airbnb** por 7 motivos concretos observados en las capturas:

| # | Problema detectado en `despues` (`v2`) | Impacto en UX / Percepción | Solución Estilo Airbnb |
|---|---|---|---|
| **1** | **Cromo azul pesado por encima del contenido** (barra `#3056ED`, hero oscuro nocturno de ~300px, banda celeste `#E3E8FF`, pie azul sólido, sidebar azul oscuro en Torre). | El usuario en portada (`portada.png`) tiene que hacer scroll para ver precios y tarjetas completas; la plataforma se percibe corporativa/gubernamental en vez de marketplace moderno. | **Lienzo blanco puro (`#FFFFFF`)** + tipografía carbón (`#222222`), líneas hairline (`#EBEBEB`), y color de acento **solo** en CTA principal, lupa, estados activos y favoritos. |
| **2** | **Tarjetas encerradas en cajas con bordes y sombra** + ilustraciones SVG muy saturadas. | Ruido visual y sensación de plantilla SaaS genérica. | **Tarjetas sin bordes ni caja** (estilo Airbnb Grid): foto limpia con radio `12px` (`aspect-ratio: 20/19`), badge translúcido flotante, corazón minimalista y 4 líneas limpias debajo con precio subrayado. |
| **3** | **Cabecera sobrecargada en Modo Anfitrión** (5 desplegables: `Mi club`, `Negocio`, `Academia`, `Comercio`, `Roles` + hero oscuro nocturno). | Alta carga cognitiva para dueños de canchas; la acción urgente del día (aprobar comprobantes o ver reservas de hoy) compite con 20 módulos secundarios. | **Cabecera blanca de 5 pestañas planas** (`Hoy`, `Calendario`, `Canchas`, `Mensajes`, `Menú ▾`) como `airbnb.com/hosting`, arrancando directo en `"Hoy"` con pestañas de estado y acciones en 1 clic. |
| **4** | **Emojis del sistema operativo en pantallas de cuenta** (`perfil.png`, `billetera.png`, `liga.png`, `torre_resumen.png`). | Inconsistencia visual entre macOS/Windows/Android y aspecto amateur (`🐷`, `🏆`, `📅`, `🛍️`). | **Sistema único de íconos SVG monocromáticos** de trazo fino (`1.75px`), consistente en 100% de pantallas. |
| **5** | **Solapamiento y redundancia en Perfil (`perfil.png`)**. | El botón flotante `"Cambiar a modo anfitrión"` tapa ítems de la columna derecha en escritorio; la lista vertical de 15 filas es pesada. | **Layout Airbnb Account**: tarjeta de perfil verificado a la izquierda + **grilla de tarjetas de ajustes** a la derecha + banner promocional `"Pon tu cancha en CanchaLibre"`. |
| **6** | **Ficha de reserva (`ficha_tenis.png`) con jerarquía plana**. | Una sola ilustración ancha, botón `"Escribir al local"` compitiendo con la reserva, y tarjeta lateral sin el contraste icónico de Airbnb. | **Galería Bento de 5 fotos** (`1 grande + 2×2`), columna izquierda narrativa (anfitrión, 3 highlights, selector de cancha, tira de días y grilla de horarios, amenidades, reseñas) + **Booking Card flotante sticky** a la derecha con desglose transparente. |
| **7** | **Móvil sin barra inferior nativa** (`portada_movil.png`). | Todo depende del menú hamburguesa `☰`, dificultando saltar rápido entre Explorar, Favoritos, Reservas y Perfil. | **Barra superior minimalista con pastilla flotante `"¿Dónde juegas?"`** + **Bottom Tab Bar fijo** (`Explorar`, `Favoritos`, `Reservas`, `Mensajes`, `Perfil`). |

---

## 2. Sistema de Diseño Airbnb para CanchaLibre

### 2.1 Paleta oficial preservada (Identidad Azul CanchaLibre)

Se respeta al 100% la paleta azul oficial de CanchaLibre (sin cambiar de color de marca ni clonar el coral de Airbnb), aplicándola con disciplina sobre un lienzo blanco limpio para lograr orden y claridad visual:

| Token | Valor oficial | Uso |
|---|---|---|
| `--bg` | `#FFFFFF` | Fondo principal (85% de la interfaz, contenido primero) |
| `--bg-subtle` | `#F6F8FC` | Fondos secundarios, footer, hover suave con matiz frío |
| `--ink` | `#1B2140` | Títulos, precios y texto principal |
| `--ink-muted` | `#5A6278` | Subtítulos, distancias, metadatos (contraste AA ≥ 5.8:1) |
| `--border` | `#E5E9F5` / `#CFD7EC` | Divisores hairline y contornos de inputs/cards |
| `--accent` | **`#3056ED`** (hover `#2442C4`) | Logo oficial, botón buscar, CTA "Reservar", pestaña y turno activo |
| `--accent-soft` | `#E3E8FF` / `#F3F5FF` | Chips suaves, botón "Modo anfitrión", foco secundario |
| `--ok` | `#16804A` (bg `#EAF7EF`) | Pagado, cancha verificada, confirmación |
| `--warn` | `#B25E09` (bg `#FFF4E5`) | Comprobante por confirmar, hora feliz |

### 2.2 Tipografía, Radios y Elevación

- **Tipografía:** `Plus Jakarta Sans` / `DM Sans` (geométrica humanista, equivalente web cercano a *Airbnb Cereal VF*), pesos `400 / 500 / 600 / 700 / 800`, `letter-spacing: -0.02em` en titulares.
- **Radios:**
  - Pastillas de búsqueda / chips / botones secundarios: `999px`
  - Fotos de tarjetas y Booking Card: `12px`
  - Contenedores grandes / modales: `16px–24px`
  - Botones primarios de checkout: `8px` (firma clásica de Airbnb)
- **Elevación:**
  - Tarjetas de catálogo: **sin sombra** (`box-shadow: none`)
  - Search pill & Booking card: `0 6px 16px rgba(0,0,0,0.12)`
  - Modales y dropdowns: `0 8px 28px rgba(0,0,0,0.18)`

---

## 3. Arquitectura de Flujos End-to-End (4 Flujos Maestros)

### Flujo 1 — Jugador: Exploración, Reserva y Post-Reserva (Core Marketplace)

```mermaid
flowchart LR
    A["Portada / Explorar\n(Pastilla búsqueda + Categorías)"] --> B{"¿Vista mapa?"}
    B -- "Mostrar mapa" --> C["Split-Screen Mapa + Pines S/"]
    B -- "Grilla" --> D["Tarjeta de Local\n(Foto · ★ · Distancia · Precio)"]
    C --> D
    D --> E["Ficha de Cancha\n(Galería Bento + Turnos + Booking Card)"]
    E --> F["Checkout Modal / Paso Pago\n(Yape · Tarjeta · Comprobante)"]
    F --> G["Comprobante Confirmado\n(Código CL-XXXXXX · Calendario · Compartir)"]
    G --> H["Mis Reservas (Viajes)\n(Lista + Mapa interactivo + Reprogramar)"]
```

### Flujo 2 — Jugador: Academias, Comunidad y Cuenta

```mermaid
flowchart LR
    A["Navegación Superior\n(Academias / Partidos / Menú ☰)"] --> B["Ficha de Academia\n(Programas · Horarios · Matrícula)"]
    A --> C["Perfil (Airbnb Account)\n(Tarjeta verificada + Grilla de módulos)"]
    C --> D["Billetera y Pagos\n(Saldo · Recarga Yape · Movimientos)"]
    C --> E["Liga, Retos y Nivel\n(Ranking · Retar · CanchaLibre Pro)"]
    C --> F["Mensajes\n(Chat con locales y jugadores)"]
    C --> G["Cambiar a Modo Anfitrión"]
```

### Flujo 3 — Anfitrión: Operación Diaria del Club (`airbnb.com/hosting`)

```mermaid
flowchart LR
    A["Tablero Hoy\n(Saludo + Tabs estado + KPIs)"] --> B{"Comprobantes\npor confirmar"}
    B -- "Aprobar / Rechazar" --> A
    A --> C["Calendario & Mis Canchas\n(Grilla semanal + Inspector lateral)"]
    C --> D["Bloqueo / Reserva Manual\n(1 clic en turno libre)"]
    A --> E["Reportes e Ingresos\n(Gráfico mensual + Caja + Ocupación)"]
    A --> F["Menú ▾ (Módulos avanzados)\n(Cobros · Reglas · Clientes · Bonos · Academia · Tienda)"]
    C --> G["Wizard + Agregar Local\n(Paso a paso estilo Airbnb Host)"]
```

### Flujo 4 — Operación Interna: Torre de Control (`/admin`)

```mermaid
flowchart LR
    A["Resumen Operativo\n(4 KPIs + Cola de alertas)"] --> B["Reclamos y Verificación\n(Aprobar dueños y canchas)"]
    A --> C["Cobros y Comisiones\n(PE / EC / BO + Pasarelas)"]
    A --> D["Liquidaciones a Dueños\n(Transferencia neta + Marcar pagado)"]
```

---

## 4. Mapeo Pantalla por Pantalla (Antes → Rediseño Airbnb)

| Área | Pantalla actual (`comparaciones` / `despues`) | Rediseño Airbnb (incluido en el prototipo) |
|---|---|---|
| **Público** | `portada.png` / `portada_movil.png` | Header blanco 2 niveles (modo + search pill) + barra horizontal de categorías con línea inferior + grilla borderless 4 columnas + botón flotante `Mostrar mapa` + vista dividida con pines de precio + Bottom Tab Bar en móvil. |
| **Público** | `ficha_tenis.png` / `ficha_movil.png` | Galería Bento de 5 fotos + anfitrión verificado + 3 highlights + selector de cancha/día/horario + amenidades SVG + reseñas + **Booking Card sticky** con cálculo vivo de turnos y total. |
| **Público** | `comprobante_pasado` | Pantalla de confirmación minimalista con badge verde, código corto `CL-7K2P9Q`, tarjeta resumen del partido y botones rápidos (`Agregar a Google Calendar`, `Cómo llegar`, `Ir a Mis reservas`). |
| **Público** | `academia.png` | Ficha estilo *Airbnb Experiences*: galería limpia, programas con tarifa socio/invitado en tarjetas seleccionables y panel sticky de matrícula. |
| **Jugador** | `mis_reservas.png` | Layout *Airbnb Viajes*: próximas reservas con foto, estado y acciones rápidas a la izquierda + mapa limpio a la derecha con marcadores interactivos. |
| **Jugador** | `perfil.png` | Tarjeta de perfil verificada (sin botón flotante encimado) + grilla limpia de 8 tarjetas de cuenta + tarjeta promo *"Pon tu cancha en CanchaLibre"*. |
| **Jugador** | `billetera.png` | Tarjeta limpia de saldo con tipografía grande, recarga rápida en 1 clic (S/ 20, 50, 100, 200), métodos Yape/Tarjeta y tabla de movimientos sin emojis. |
| **Jugador** | `liga.png` | Header editorial limpio de Liga/Circuito, KPI de nivel verificado, pestañas limpias (`Ranking`, `Mis retos`, `Retar`, `Dobles`) y estados vacíos con CTA claro. |
| **Anfitrión** | `anf_menu.png` / `anf_menu_movil.png` | Cabecera blanca Airbnb Hosting (`Hoy`, `Calendario`, `Canchas`, `Mensajes`, `Menú ▾`), saludo personal, tarjeta destacada de acción pendiente (aprobar comprobante en vivo), KPIs limpios y agenda del día. |
| **Anfitrión** | `anf_canchas.png` / `anf_calendario` | Vista unificada Airbnb Calendar: selector lateral de locales/canchas + grilla semanal espaciosa + panel lateral de detalle de reserva/turno. |
| **Anfitrión** | `anf_reportes.png` | Estilo *Airbnb Earnings*: cifra mensual protagónica, gráfico de barras limpio, desglose Cobrado / Por cobrar / Ocupación y accesos a reportes detallados. |
| **Anfitrión** | `anf_nueva` | Wizard guiado de 3 pasos (Datos y deporte → Ubicación y fotos → Horarios y precio) con barra de progreso inferior tipo Airbnb Host Onboarding. |
| **Admin** | `torre_resumen.png`, `torre_cobros.png`, `torre_liquidaciones.png` | Sidebar blanco claro con estado activo `#222222`, KPIs tabulares sin emojis, configuración por país limpia y tabla/estado vacío pulido de liquidaciones. |

---

## 5. Ruta de Implementación en Código (una vez aprobado por gerencia)

Cuando gerencia apruebe el prototipo y elija la paleta (Opción A Coral vs Opción B Azul en lienzo Airbnb), la implementación en `backend/growth/web/` será limpia y sin romper ningún flujo de datos:

1. **Rama nueva dedicada** desde la rama actual (`git checkout -b feat/web-rediseno-airbnb`) para no perder `feat/web-visual-v2`.
2. **Capa CSS única `backend/growth/web/estilos_airbnb.py`** que reemplaza a `estilos_rediseno.py` + `estilos_v2.py` al final de `ui.CSS`, actualizando tokens en `ui.py`.
3. **Ajustes puntuales de marcado HTML** en 7 archivos clave:
   - `backend/growth/web/ui.py` (`cabecera()`, `menu_cuenta()`, `footer()`, Bottom Tab Bar móvil)
   - `backend/growth/web/explorador.py` (tarjetas borderless, categorías con borde inferior, split-map)
   - `backend/growth/web/ficha.py` (galería Bento 5 fotos, highlights, Booking Card sticky)
   - `backend/growth/web/nav_anfitrion.py` y `backend/growth/web/anfitrion_inicio.py` (cabecera 5 pestañas planas + tablero Hoy sin hero oscuro)
   - `backend/growth/web/perfil.py` y `backend/growth/web/jugador_billetera.py` (grilla de cuenta, quitar emojis y botón flotante encimado)
   - `backend/growth/propiedad/panel.py` (Torre de control clara sin emojis)
4. **Actualización de pruebas visuales** (`test_rediseno_azul.py` → `test_rediseno_airbnb.py`, `test_estilos_v2.py`) y barrido E2E completo con Playwright (`backend/growth/tests/e2e/barrido.mjs`) en 1440px y 390px.
