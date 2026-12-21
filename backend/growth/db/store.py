"""Capa de datos en memoria (stub) de los 3 subsistemas: PUNTOS/PREMIOS,
SOLICITUDES POR ZONA y VERIFICACION FISICA.

En producción se reemplaza por Postgres/Supabase usando `db/schema.sql` sin
cambiar la interfaz de los servicios. Aquí todo vive en memoria para poder correr
y testear sin base de datos ni servicios externos reales.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone, timedelta


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def mes_de(dt: datetime) -> str:
    return dt.strftime("%Y-%m")


# === config_incentivos (TODO configurable, nada hardcodeado en la lógica) ======
CONFIG_DEFAULT: dict[str, str] = {
    # WhatsApp de contacto de Pichangol/EBIM para SERVICIOS (landing, redes),
    # por PAÍS y editable desde la torre de control. Se guarda el número LOCAL
    # (sin código de país); el backend antepone el código (PE 51 / EC 593 / BO 591).
    # BIENVENIDA de nuevos dueños (marcha blanca, torre → Cobros → Pro):
    # al ACTIVARSE su primera cancha reciben días de Pro de cortesía y/o un
    # saldo de REGALO (solo comisiones). 0 = apagado.
    "bienvenida_pro_dias": "0",
    "bienvenida_saldo_soles": "0",   # regalo para dueños de PERÚ (S/)
    "bienvenida_saldo_usd": "0",     # ECUADOR ($)
    "bienvenida_saldo_bob": "0",     # BOLIVIA (Bs)
    # REFERIDOS ("Invita y gana", `referidos.py`): bono de SALDO para cada lado
    # (invitado y quien invitó), en la moneda de la billetera de cada uno.
    # Proporción de la comisión mínima (S/ 2 · $ 0.50 · Bs 3). 0 = apagado.
    "referido_bono_soles": "10",
    "referido_bono_usd": "2.5",
    "referido_bono_bob": "15",
    # Tope de invitados que le pagan bono a UN referidor (anti-abuso con
    # cuentas falsas); el invitado igual recibe el suyo.
    "referido_tope_referidor": "50",
    # Correos de pago (`correos.py`): "0" = corte de emergencia (no se envía nada).
    "correos_activo": "1",
    # Tope diario de consultas a Google Places desde la WEB (web/descubrir.py):
    # cada una ≈ 20 Text Search Pro ≈ USD 0.65. Pasado el tope, solo cosecha.
    "places_web_tope_dia": "120",
    "places_cobertura_km": "20",  # reuso de una consulta a Google (2-oct-2026)
    # TARIFA DE LA PASARELA (lo que Culqi / PayPhone / Libélula cobran a
    # Pichangol por cobro): porcentaje + fijo + impuesto sobre la tarifa,
    # editable en la torre → Cobros → "Tarifas de pasarela"; con esto la torre
    # muestra el MARGEN real (comisión − pasarela). Ver pagos/tarifas_pasarela.py.
    # Tarjeta = tarifa OBSERVADA en el primer cobro live (26-sep-2026: 6.05 % +
    # S/ 0.30 + IGV); Yape sigue con la publicada. DEBEN coincidir con
    # pagos/tarifas_pasarela.DEFAULTS (este dict pisa a aquel en snapshots reales).
    "tarifa_culqi_tarjeta_pct": "6.05", "tarifa_culqi_tarjeta_fijo": "0.30",
    "tarifa_culqi_yape_pct": "3.44", "tarifa_culqi_yape_fijo": "0.30",
    "tarifa_culqi_impuesto_pct": "18",
    "tarifa_payphone_tarjeta_pct": "0", "tarifa_payphone_tarjeta_fijo": "0", "tarifa_payphone_impuesto_pct": "0",
    "tarifa_libelula_tarjeta_pct": "0", "tarifa_libelula_tarjeta_fijo": "0", "tarifa_libelula_impuesto_pct": "0",
    # CARGO POR SERVICIO al cliente (pagos/cargo_servicio.py, 27-sep-2026):
    # % base hasta el tramo + % excedente, mínimo, y margen mínimo de la red de
    # seguridad, por moneda; flags por línea (arranca APAGADO en todos lados).
    # DEBEN coincidir con cargo_servicio.PARAMS_DEFAULT (test lo exige).
    "cargo_PEN_pct": "5", "cargo_PEN_min": "2", "cargo_PEN_tramo": "500", "cargo_PEN_pct_exc": "2", "cargo_PEN_margen_min": "2",
    "cargo_USD_pct": "5", "cargo_USD_min": "0.5", "cargo_USD_tramo": "140", "cargo_USD_pct_exc": "2", "cargo_USD_margen_min": "0.5",
    "cargo_BOB_pct": "5", "cargo_BOB_min": "3", "cargo_BOB_tramo": "1000", "cargo_BOB_pct_exc": "2", "cargo_BOB_margen_min": "3",
    "cargo_activo_reservas": "0", "cargo_activo_academias": "0", "cargo_activo_marketplace": "0", "cargo_activo_torneos": "0",
    # BOLEADORES (decisión del director, 28-sep-2026): comisión FIJA por turno
    # que Pichangol descuenta al boleador (S/ 2 · $ 0.50 · Bs 3, = mínimo de
    # comisión por moneda) y horas que tiene para aceptar una solicitud.
    "boleador_comision_PEN": "2", "boleador_comision_USD": "0.5", "boleador_comision_BOB": "3",
    "boleador_aceptar_horas": "2", "boleadores_activo": "1",
    # DATOS DE LA EMPRESA (razón social, RUC, dirección, correo, horario) que
    # salen en la portada, el pie de la web, las páginas legales y el Libro de
    # Reclamaciones. Editables desde la torre (Comunicación → "Datos de la
    # empresa"); ver `empresa.py`. Cada ambiente guarda los suyos. El WhatsApp
    # es POR PAÍS: las claves `contacto_whatsapp_pe|ec|bo` de abajo (las mismas
    # que usa el APK), una sola fuente para app y web.
    "empresa_razon_social": "GRUPO EBIM S.A.C.",
    "empresa_doc_etiqueta": "RUC",
    "empresa_ruc": "20602517986",
    "empresa_direccion": "Centro Empresarial Basadre, Torre 8, Of. 1601, San Isidro, Lima, Perú",
    "empresa_ciudad": "San Isidro, Lima, Perú",
    "empresa_correo": "contacto@ebim.pe",
    "empresa_correo_privacidad": "dcalagua@ebim.pe",
    "empresa_horario": "Lun a Sáb, 9:00 a 19:00",
    "contacto_whatsapp_pe": "967923419",
    "contacto_whatsapp_ec": "998706994",
    "contacto_whatsapp_bo": "",
    # Respaldo global (legado) si ningún país tiene número.
    "contacto_whatsapp": "593998706994",
    # Precios MENSUALES (soles) de los servicios de marketing de Pichangol.
    # Editables desde la torre de control. Es lo que se debita del saldo del dueño.
    "servicio_landing_soles": "49",
    # "Manejo de redes" (unificado): contenido con IA + publicación automática en
    # IG/FB si el dueño conecta sus cuentas (o compartir con un tap). Editable.
    "servicio_redes_soles": "129",
    "servicio_presencia_soles": "149",
    # Precios DIFERENCIADOS por tipo de negocio (Fase 3): los de arriba son la
    # tarifa base (academias). Un CLUB/cancha puede tener su propia tarifa; si el
    # override está VACÍO ("") se usa el precio base. Editable en la torre de
    # control. El negocio UNIFICADO (mixto) usa la tarifa base (academia).
    "servicio_landing_soles_club": "",
    "servicio_redes_soles_club": "",
    "servicio_presencia_soles_club": "",
    # (Legado) "Gestión de redes" se fusionó en "Manejo de redes". Se conserva la
    # clave por compatibilidad con datos antiguos; ya no se ofrece en el catálogo.
    "servicio_gestion_soles": "199",
    # Comisión por COBRO DIGITAL de matrícula (cuando el alumno paga por la app).
    # Es una tarifa única "tipo POS" que la academia absorbe (el alumno paga el
    # precio limpio). Por país y editable desde la torre de control. Efectivo = 0%
    # (un pago que el profe marca a mano NO pasa por aquí). Perú arranca en 5%;
    # los demás países en 0 hasta que se configuren.
    "comision_matricula_pct_pe": "5",
    "comision_matricula_pct_ec": "0",
    "comision_matricula_pct_bo": "0",
    # Tope de generaciones de posts con IA por academia/mes (control de costo).
    # Editable desde la torre de control. 0 = sin tope.
    "marketing_posts_limite_mes": "30",
    # PICHANGOL PRO: membresía mensual del JUGADOR (se debita de su billetera
    # única/saldo). Precio BASE (Perú) editable desde la torre de control, con
    # override por país (vacío = usa el base). Rollout LATAM.
    "pro_precio_soles": "12",
    "pro_precio_soles_ec": "",
    "pro_precio_soles_bo": "",
    # Retos que un jugador SIN Pichangol Pro puede enviar por semana (Pro =
    # ilimitado). Editable desde la torre de control.
    "retos_free_limite_semana": "3",
    # Horas para CONFIRMAR el resultado de un reto. Si el otro jugador no
    # confirma ni disputa en este plazo, se da por ganador al reportado (auto-
    # confirmación). Editable desde la torre. 0 = confirmación inmediata.
    "retos_confirmacion_horas": "24",
    # Días para que una venta del marketplace se libere sola si el comprador no
    # confirma recepción ni disputa (auto-liberación a favor del vendedor).
    "ventas_liberacion_dias": "7",
    "puntos_traer_cancha": "500",
    "puntos_invitar_jugador": "100",
    "puntos_pedir_cancha": "50",
    # 100 puntos = S/ 1 de vale
    "equivalencia_puntos_por_sol": "100",
    # --- FIDELIDAD del JUGADOR (reservas pagadas, ago-2026) -----------------
    # Puntos por unidad de moneda pagada (S/ 1 o Bs 1 = 1 punto); en USD
    # (Ecuador) $1 = 3 puntos para emparejar el valor. Todo editable en torre.
    "fidelidad_puntos_por_unidad": "1",
    "fidelidad_puntos_por_usd": "3",
    # Valor del canje: 100 puntos = 3 unidades de moneda local (retorno ~3%,
    # lo absorbe la comisión de Pichangol, no el neto del dueño).
    "fidelidad_valor_100_puntos": "3",
    # Caducidad de los puntos LIBERADOS en días (0 = no caducan).
    "fidelidad_caducidad_dias": "180",
    # --- PROMOCIONES de la billetera (ago-2026, editable en torre) ----------
    # BONO DE RECARGA: % extra que se regala al recargar (0 = promo apagada),
    # con recarga mínima que la activa y tope del bono por recarga (en la
    # moneda local del saldo). Lo paga Pichangol (costo de marketing).
    "promo_bono_recarga_pct": "0",
    "promo_bono_recarga_min": "50",
    "promo_bono_recarga_tope": "20",
    # tope mensual de premios financiados por Pichangol (en soles)
    "tope_mensual_premios_pichangol_soles": "500",
    # tope de solicitudes que ACREDITAN puntos por usuario/mes
    "tope_solicitudes_usuario_mes": "5",
    # umbral de score de la IA para verificar SIN visita
    "umbral_ia_verificacion": "70",
    # modo GLOBAL de aprobación de canchas: "marcha_blanca" (aprobación directa
    # del admin, activa al instante) | "nuevo_flujo" (exige validación en sitio
    # antes de activar). Se puede sobreescribir por cancha (modo_aprobacion_overrides).
    "modo_aprobacion": "marcha_blanca",
    # Deportes que la app ofrece (plan A1, `GET /config/canal`): coma, en orden.
    "deportes_activos": "futbol,tenis,pickleball,voley,basquet",
    # Si "1", el admin sólo puede APROBAR un reclamo si el GPS del dispositivo
    # desde donde se envió coincide con la ubicación de la cancha (anti-fraude
    # ligero: "estar en el lugar" al reclamar). "0" = no se exige (piloto).
    "exigir_ubicacion_reclamo": "0",
    # FOTOS PROPIAS obligatorias al reclamar (decisión del director, 2-oct-2026):
    # mínimo de fotos que el dueño debe subir a la carpeta de SU cancha en el
    # bucket para poder APROBAR/ACTIVAR el reclamo (las de Google no cuentan:
    # sus términos no permiten guardarlas). "0" = no se exige. Editable en la
    # torre y público en `GET /config/canal` (`propiedad/fotos_reclamo.py`).
    "reclamo_fotos_min": "3",
    "reclamo_fotos_max": "5",
    # MODELO DE NEGOCIO de las reservas (2-oct-2026, `pagos/modelo_negocio.py`):
    # "1" = el de siempre; "2" = reparto de la pasarela + comisión fija.
    "modelo_reservas": "1",
    **{f"m2_{_m}_{_k}": _v for _m, _d in {
        "PEN": {"cliente_pct": "1.2", "dueno_pct": "0", "banco_pct": "2.5", "pasarela_pct": "5.5",
                "igv_pct": "18", "reparto_cliente_pct": "50", "sobre": "cobrado",
                "cliente_min": "1", "dueno_min": "0", "cliente_tope_pct": "0",
                "igv_aplica": "0", "tarjeta_fijo": "0", "yape_pct": "3.44", "yape_fijo": "0.77"},
        "USD": {"cliente_pct": "1.2", "dueno_pct": "0", "banco_pct": "2.5", "pasarela_pct": "5.5",
                "igv_pct": "15", "reparto_cliente_pct": "50", "sobre": "cobrado",
                "cliente_min": "0.3", "dueno_min": "0", "cliente_tope_pct": "0",
                "igv_aplica": "0", "tarjeta_fijo": "0", "yape_pct": "3.44", "yape_fijo": "0.77"},
        "BOB": {"cliente_pct": "1.2", "dueno_pct": "0", "banco_pct": "2.5", "pasarela_pct": "5.5",
                "igv_pct": "13", "reparto_cliente_pct": "50", "sobre": "cobrado",
                "cliente_min": "2", "dueno_min": "0", "cliente_tope_pct": "0",
                "igv_aplica": "0", "tarjeta_fijo": "0", "yape_pct": "3.44", "yape_fijo": "0.77"},
    }.items() for _k, _v in _d.items()},
    # FOTOS PROPIAS DE LOS LOCALES YA VERIFICADOS (campaña de migración desde
    # las fotos de Google, pedido del director 2-oct-2026,
    # `propiedad/fotos_locales.py`): mínimo de fotos propias por LOCAL (0 =
    # campaña apagada), plazo en días e inicio (ISO; vacío = no lanzada).
    "fotos_local_min": "3",
    "fotos_local_plazo_dias": "30",
    "fotos_local_inicio": "",
    # PLAN ACADEMIA = suscripción tipo Spotify (decisión del director,
    # 10-oct-2026, `academia_plan.py`): las academias pagan una suscripción
    # mensual a Pichangol y sus alumnos les pagan DIRECTO (Pichangol no maneja
    # plata ajena ni cobra comisión). "suscripcion" | "comision" (el modelo
    # anterior: matrícula y cuotas cobradas en línea por Pichangol).
    "acad_modelo": "suscripcion",
    "acad_plan_precio_PEN": "11.50",
    "acad_plan_precio_USD": "3.00",
    "acad_plan_precio_BOB": "21.00",
    "acad_plan_prueba_dias": "30",
    # Países donde las academias se muestran al público (decisión del
    # director, 10-oct-2026: ocultas en Bolivia y Ecuador). "PE,EC,BO" = todos.
    "acad_paises": "PE",
    # JUEGA YA (`juego.py`): avisos de partidos cerca (push) y su tope diario
    # por persona, para que no sea spam.
    "juego_avisos_activo": "1",
    "juego_avisos_tope_dia": "3",
    # Fase 2: confirmación automática leyendo la notificación de Yape en el
    # celular de la academia (`yape_auto.py`; espejo de `yape_auto.DEFAULTS`).
    "yape_auto_activo": "1",
    "yape_paquetes": "com.bcp.innovacxion.yapeapp",
    "yape_regex_monto": r"S/\.?\s*([\d][\d,]*(?:\.\d{1,2})?)",
    "yape_regex_codigo": r"c[oó]d(?:igo)?\.?\s*(?:de\s+)?seguridad\D{0,15}(\d{3})\b",
    "yape_regex_nombre": r"(?:yape!?\s*)?([A-ZÁÉÍÓÚÑa-záéíóúñ][^\n]{1,60}?)\s+te\s+(?:envi[oó]|yape[oó])",
    "yape_ventana_horas": "48",
    # Pago por QR (Ecuador/Bolivia): monto en la notificación del banco/billetera.
    "qr_regex_monto": r"(?:US\$|USD|\$|Bs\.?|BOB)\s*([\d][\d.,]*)",
    "qr_regex_egreso": r"\b(?:pagaste|enviaste|transferiste|retiraste|retiro|d[eé]bito|debitad[oa]|compra|consumo|cargo)\b",
    "qr_vida_horas": "48",
    "qr_centimos_max": "49",
    # Tasa efectiva de la PASARELA/BANCO (Culqi) sobre el BRUTO de cada cobro
    # digital: es el COSTO real que paga Pichangol al procesar la tarjeta. Se
    # resta de la comisión que PCG le cobra a la academia para saber el MARGEN
    # neto de Pichangol (torre de control → Márgenes). Culqi Perú ≈ 3.44% + IGV
    # ≈ 4.06%; editable por el operador con su tarifa real.
    "comision_banco_pct": "4.06",
    # Canal de comunicación que muestra el APK en la ficha de la academia/cancha:
    # "pcg_primero" (chat interno principal + WhatsApp de respaldo) |
    # "solo_pcg" (oculta WhatsApp: todos usan el chat del app) |
    # "whatsapp_libre" (chat + WhatsApp visibles por igual). Política de PCG
    # para empujar la retención por el chat propio sin perder al que usa WhatsApp.
    "canal_comunicacion": "pcg_primero",
    # --- CONVOCATORIAS ("pichangas" programadas) ---------------------------
    # Modo GLOBAL de asignación de cupos cuando una convocatoria no fija el suyo
    # (se puede sobreescribir por convocatoria). Los 3 modos son configurables por
    # el admin del club: "orden_llegada" (el que se anota primero entra, feedback
    # inmediato) | "sorteo" (ventana de inscripción y sorteo al cerrar) |
    # "equidad" (al cerrar prioriza a quien más quedó fuera y mejor asiste).
    "convocatoria_modo_asignacion": "orden_llegada",
    # Pesos del puntaje de EQUIDAD (todo configurable, nada hardcodeado):
    # sube quien más semanas quedó en lista de espera; baja quien ya jugó en las
    # últimas fechas y quien no se presentó (no-show).
    "convocatoria_equidad_peso_espera": "3",
    "convocatoria_equidad_peso_jugo": "2",
    "convocatoria_equidad_peso_noshow": "5",
    # Cuántas convocatorias cerradas recientes cuentan como "jugó reciente".
    "convocatoria_equidad_ventana": "4",
}

# Modos de aprobación válidos.
MODOS_APROBACION = ("marcha_blanca", "nuevo_flujo")

# Canales de comunicación válidos (qué muestra el APK para contactar al profe).
CANALES_COMUNICACION = ("pcg_primero", "solo_pcg", "whatsapp_libre")

# Modos de asignación de cupos de una convocatoria válidos.
MODOS_ASIGNACION = ("orden_llegada", "sorteo", "equidad")


@dataclass
class PuntosMovimiento:
    id: int
    usuario_id: str
    accion: str                 # traer_cancha | invitar_jugador | pedir_cancha
    puntos: int
    estado: str                 # pendiente | liberado | anulado
    ref_tipo: str | None
    ref_id: str | None
    creado_en: datetime
    liberado_en: datetime | None = None


@dataclass
class PremioCanje:
    id: int
    usuario_id: str
    puntos_usados: int
    tipo_premio: str
    vale_id: str
    fuente_financiamiento: str   # pichangol | dueno
    estado: str                  # emitido | aplicado | anulado
    valor_soles: float
    creado_en: datetime


@dataclass
class SolicitudCancha:
    id: int
    usuario_id: str
    nombre_cancha_libre: str
    direccion_texto: str
    lat: float | None
    lng: float | None
    distrito: str
    zona: str                    # lima_norte|lima_sur|lima_este|lima_moderna|callao
    estado: str                  # solicitada|en_captacion|registrada|descartada
    cancha_id: str | None
    creado_en: datetime


@dataclass
class VerificacionFisica:
    id: int
    cancha_id: str
    solicitud_id: int | None
    motivo: str                  # sin_documentos|ia_no_concluyente|alto_valor
    verificador_id: int | None
    estado: str                  # no_requerida|agendada|en_sitio|confirmada|rechazada
    fotos_geo_urls: list[str]
    lat_sitio: float | None
    lng_sitio: float | None
    firma_verificador: str | None
    observaciones: str | None
    metodo: str | None           # documental | en_sitio (interno)
    creado_en: datetime
    cerrada_en: datetime | None = None


@dataclass
class Verificador:
    id: int
    nombre: str
    zona: str
    tipo: str                    # por_encargo | dedicado
    activo: bool = True


@dataclass
class OtpPropiedad:
    """Código OTP transitorio para validar la PROPIEDAD de una cancha. NO se
    persiste (seguridad): vive en memoria con TTL y se borra al usarse/vencer.
    Sólo guardamos el hash del código, nunca el texto plano."""
    cancha_id: str
    telefono: str                # E.164 sin '+', sólo en memoria
    codigo_hash: str
    expira_en: datetime
    creado_en: datetime
    intentos: int = 0
    enviado_via: str = "stub"     # whatsapp | stub


@dataclass
class ConfirmacionPropiedad:
    """Registro durable de la DECISIÓN de propiedad (auditable). No guarda el
    teléfono completo, sólo enmascarado."""
    id: int
    cancha_id: str
    solicitante_id: str
    metodo: str                  # otp_whatsapp | manual | en_sitio
    estado: str                  # confirmada | pendiente_revision | rechazada
    telefono_enmascarado: str | None
    creado_en: datetime
    decidido_en: datetime | None = None
    nota: str | None = None


@dataclass
class ReclamoPropiedad:
    """Solicitud de reclamo con intervención humana primero (modelo concierge):
    el reclamante pide la cancha → Pichangol (admin) recibe un WhatsApp con el
    código y lo vetea → tras aprobar, el dueño configura → al guardar queda
    pendiente de validación EN SITIO por un motorizado que ingresa el código y
    cuyo GPS debe coincidir con la cancha → recién ahí se activa."""
    id: int
    cancha_id: str
    solicitante_id: str          # correo del reclamante (login)
    nombre_local: str
    codigo: str
    estado: str  # pendiente_triage|aprobado_triage|pendiente_validacion|activada|rechazada
    creado_en: datetime
    telefono_contacto: str | None = None
    dni: str | None = None
    nombre_titular: str | None = None
    ruc: str | None = None
    razon_social: str | None = None
    relacion: str | None = None
    lat: float | None = None      # ubicación de la CANCHA (del pin / Google)
    lng: float | None = None
    # Ubicación del DISPOSITIVO desde donde se envió la solicitud (GPS del
    # reclamante al reclamar). Sirve para contrastar que estaba en el lugar.
    solicitante_lat: float | None = None
    solicitante_lng: float | None = None
    decidido_en: datetime | None = None
    validado_en: datetime | None = None
    validador: str | None = None
    nota: str | None = None
    solicitante_nombre: str = ""  # nombre del reclamante (de su cuenta Google)
    # Prueba de propiedad (opcional) que dejó el reclamante para el triage.
    foto_evidencia_url: str = ""
    nota_reclamante: str = ""


@dataclass
class CanchaEstado:
    """Estado relevante de una cancha para estos subsistemas (en producción es la
    fila de `pichangol_canchas`)."""
    cancha_id: str
    verificada: bool = False
    metodo_verificacion: str | None = None   # documental | en_sitio
    verificada_en_persona: bool = False      # PLUS, nunca categoría menor
    primera_reserva: bool = False
    lat_declarada: float | None = None
    lng_declarada: float | None = None
    zona: str | None = None


@dataclass
class Convocatoria:
    """Una 'pichanga' programada de un club: partido con cupos, ventana de
    inscripción y un modo de asignación (orden_llegada|sorteo|equidad). Resuelve
    el caos del chat de WhatsApp de los jueves con lista de espera y reparto
    justo. `modo_asignacion=None` usa el modo global del club/config."""
    id: int
    club_id: str
    titulo: str
    deporte: str
    cupos: int
    estado: str                       # abierta | cerrada
    creado_en: datetime
    categoria: str | None = None      # master | menor | libre
    fecha_partido: str | None = None  # ISO/texto del partido (display)
    apertura: datetime | None = None  # desde cuándo se puede inscribir
    cierre: datetime | None = None    # hasta cuándo (y cuándo se resuelve)
    modo_asignacion: str | None = None
    semilla: str | None = None        # fijada al cerrar (sorteo reproducible)
    creado_por: str = ""
    cerrado_en: datetime | None = None


@dataclass
class Inscripcion:
    """Un socio anotado a una convocatoria. `creado_en` es la marca de tiempo de
    inscripción (clave para orden_llegada). `posicion` y el estado final se
    congelan al cerrar; `asistio` lo marca el admin tras el partido (alimenta el
    puntaje de equidad)."""
    id: int
    convocatoria_id: int
    socio_id: str
    socio_nombre: str
    estado: str                       # pendiente | confirmado | lista_espera | cancelado
    creado_en: datetime
    posicion: int | None = None
    asistio: bool | None = None


@dataclass
class Reto:
    """Un RETO P2P: un jugador reta a otro (por correo). Coordinan la cancha y
    reportan el resultado; el resultado suma al ranking global. Une reservas y
    circuito. Identidad = correo (misma que el ranking global)."""
    id: int
    retador_email: str
    retador_nombre: str
    retado_email: str
    retado_nombre: str
    deporte: str
    creado_en: datetime
    zona: str = ""
    # pendiente | aceptado | rechazado | por_confirmar | jugado | disputado
    estado: str = "pendiente"
    ganador_email: str = ""
    marcador: str = ""
    mensaje: str = ""
    jugado_en: datetime | None = None  # cuándo quedó CONFIRMADO (temporada/ranking)
    # Doble confirmación del resultado: quién lo reportó y cuándo. Si el otro no
    # confirma/disputa en el plazo, se auto-confirma a favor del reportado.
    reportado_por: str = ""
    reportado_en: datetime | None = None
    auto_confirmado: bool = False
    # ── DOBLES (2 vs 2) ──────────────────────────────────────────────────────
    # modalidad: 'singles' (1v1, por defecto) | 'dobles' (2v2). En dobles, cada
    # lado tiene un COMPAÑERO: lado retador = {retador, retador2}, lado retado =
    # {retado, retado2}. El `ganador_email` es CUALQUIER integrante del lado
    # ganador; el lado se deriva de a qué pareja pertenece ese correo.
    modalidad: str = "singles"
    retador2_email: str = ""
    retador2_nombre: str = ""
    retado2_email: str = ""
    retado2_nombre: str = ""


@dataclass
class Venta:
    """Una ORDEN del Marketplace (escrow simple). El comprador ya pagó (Culqi);
    el dinero queda RETENIDO hasta que confirme la recepción, y recién ahí se
    libera el neto al vendedor. Estados:
      pagado    → pagado, retenido (esperando entrega/recepción)
      entregado → el vendedor marcó que entregó (sigue retenido)
      recibido  → el comprador confirmó → LIBERADO (neto pagable al vendedor)
      disputado → el comprador abrió disputa (no se libera; lo revisa el operador)
    """
    id: int
    producto_id: str
    producto_nombre: str
    comprador_email: str
    comprador_nombre: str
    vendedor_email: str
    vendedor_nombre: str
    monto_soles: float
    creado_en: datetime
    estado: str = "pagado"
    entregado_en: datetime | None = None
    recibido_en: datetime | None = None
    auto_liberado: bool = False  # se liberó por vencimiento del plazo, no por el comprador
    moneda: str = ""  # ISO; vacío en las órdenes anteriores a este campo


@dataclass
class PagoRegistro:
    """Un movimiento de pasarela (Culqi). Es plata: autoritativo en el backend.
    - tipo=recarga → acredita saldo del dueño (dueno_id).
    - tipo=fee_reserva → comisión que el jugador paga a Pichangol (saldo cero);
      NO acredita saldo de nadie, es ingreso de Pichangol.
    monto_centimos en céntimos de sol (entero), como maneja Culqi."""
    id: int
    tipo: str                    # recarga | fee_reserva
    monto_centimos: int
    moneda: str                  # PEN
    estado: str                  # aprobado | rechazado
    creado_en: datetime
    dueno_id: str | None = None
    culqi_charge_id: str | None = None
    email: str | None = None
    concepto: str | None = None
    # Comisión congelada al momento del cobro (tipo=matricula_online): la tarifa
    # por cobro digital depende del país y es editable, así que se guarda aquí y
    # NO se recalcula después. neto = monto_centimos - comision_centimos.
    comision_centimos: int = 0
    # Liquidación (solo tipo=liquidacion_online): estado del pago del NETO al
    # dueño. liquidado=False → Pichangol aún le debe; True → ya se le transfirió.
    liquidado: bool = False
    liquidado_en: datetime | None = None
    metodo_liquidacion: str | None = None      # yape | transferencia | efectivo
    referencia_liquidacion: str | None = None  # nº de operación / nota
    # MEDIO con el que pagó el JUGADOR (yape | tarjeta | sena): trazabilidad
    # del origen del cobro para el estado de cuenta del dueño.
    medio: str | None = None
    # tipo=comision_reserva: cuánto de la comisión salió del saldo de REGALO
    # (bienvenida). Al revertir una cancelación, esa parte vuelve al bolsillo
    # promocional y no al saldo real (el regalo nunca se vuelve plata real).
    promo_centimos: int = 0
    # COMISIÓN REAL DE LA PASARELA (sincerada con Culqi, 27-sep-2026): en la
    # fila del CARGO (culqi_charge_id `chr_…`), lo que Culqi se quedó de verdad
    # (céntimos, con IGV) según `total_fee`/`net_amount` del cargo; None = aún
    # no consultado o Culqi todavía no lo calculó. `pasarela_en` = cuándo se leyó.
    pasarela_centimos: int | None = None
    pasarela_en: datetime | None = None
    # Enlace liquidación/matrícula/venta → cargo de Culqi (`chr_…`) con el que
    # el jugador pagó, para leer su comisión real. Lo manda el APK/web al
    # registrar la contabilidad (`charge_id`); para filas viejas se infiere.
    cargo_id: str | None = None
    # CARGO POR SERVICIO al cliente (27-sep-2026, `pagos/cargo_servicio.py`):
    # en la fila de la liquidación/matrícula, lo que el jugador/alumno pagó
    # ADEMÁS del precio como "Cargo por servicio Pichangol" (céntimos), su
    # desglose congelado (lista de {clave, nombre, pct, detalle, monto_centimos})
    # y cuánto de ese cargo puso la red de seguridad. Ingreso de Pichangol:
    # margen = comisión + cargo − pasarela. 0 = APK/web sin cargo (o apagado).
    cargo_servicio_centimos: int = 0
    cargo_desglose: list | None = None
    cargo_ajuste_centimos: int = 0
    # BOLEADORES (sep-2026, `boleadores.py`): la liquidación del boleador
    # (`liquidacion_boleador`) se LIBERA recién cuando el turno terminó (por si
    # no se presenta); hasta entonces la torre la ve pero el lote no la paga.
    disponible_en: datetime | None = None
    # MODELO DE NEGOCIO con que se liquidó (2-oct-2026): "m2" = reparto de la
    # pasarela (`pagos/modelo_negocio.py`); la comisión del dueño quedó
    # CONGELADA en `comision_centimos` y no se recalcula. "" = modelo 1.
    modelo_cobro: str = ""


def es_liquidacion_torneo(p: "PagoRegistro") -> bool:
    """¿Este ingreso de torneo es de los NUEVOS (por recibir, clave `pozo:`
    o `torneo:` en `culqi_charge_id`)? Los viejos se acreditaron al saldo."""
    return p.tipo == "inscripcion_torneo_ingreso" and str(p.culqi_charge_id or "").startswith(("pozo:", "torneo:"))


class Stores:
    def __init__(self) -> None:
        self.config: dict[str, str] = dict(CONFIG_DEFAULT)
        # Un estado NUEVO ya nace con las reglas de reclamo vigentes: la
        # migración `reclamo_reglas_v2` solo toca snapshots anteriores.
        self.config["reclamo_reglas_v2"] = "1"
        self.config["m2_tarifas_v2"] = "1"
        self.movimientos: list[PuntosMovimiento] = []
        self.canjes: list[PremioCanje] = []
        self.solicitudes: list[SolicitudCancha] = []
        self.verificaciones_fisicas: list[VerificacionFisica] = []
        self.verificadores: list[Verificador] = []
        self.canchas: dict[str, CanchaEstado] = {}
        self.visitas_liquidacion: list[dict] = []   # pagos a verificadores (stub)
        # OTP de propiedad: transitorio, NO se persiste (uno activo por cancha).
        self.otps: dict[str, OtpPropiedad] = {}
        self.confirmaciones_propiedad: list[ConfirmacionPropiedad] = []
        self.reclamos: list[ReclamoPropiedad] = []
        # Override del modo de aprobación POR cancha: {cancha_id: modo}. Si una
        # cancha no está aquí, usa el modo global (config["modo_aprobacion"]).
        self.modo_aprobacion_overrides: dict[str, str] = {}
        # Convocatorias ("pichangas" programadas) y sus inscripciones.
        self.convocatorias: list[Convocatoria] = []
        self.inscripciones: list[Inscripcion] = []
        # RETOS P2P (jugador reta a jugador; el resultado suma al ranking).
        self.retos: list[Reto] = []
        # ELO DE RETOS aplicado en el SERVIDOR (1-oct-2026, `retos/elo.py`):
        # str(reto_id) -> {estado: pendiente|aplicado|omitido, en, cambios}.
        # Solo entran los retos que pasan a JUGADO desde este cambio: los
        # anteriores ya los aplicó el APK en el teléfono de cada jugador.
        self.retos_elo: dict[str, dict] = {}
        # VENTAS del Marketplace (escrow: retenido hasta que el comprador confirme).
        self.ventas: list[Venta] = []
        # POZOS DE EQUIPO (cuota de torneo repartida entre el plantel; ver
        # pagos/pozos.py): {"<campeonato_id>|<equipo_id>": {...}}.
        self.pozos_equipo: dict[str, dict] = {}
        # Anti-fraude "1 DNI = 1 cuenta": hash(DNI) -> correo verificado. Solo se
        # guarda el HASH (Ley 29733: nunca el número). Si un DNI ya está ligado a
        # otra cuenta, no se puede verificar una segunda.
        self.dni_verificados: dict[str, str] = {}
        # CIRCUITO: jugadores que se declararon "disponibles para retar" (aunque
        # aún no hayan jugado). Resuelve el arranque en frío del ranking.
        # email -> {nombre, deporte, zona, categoria, actualizado}.
        self.jugadores_circuito: dict[str, dict] = {}
        # RANKING GLOBAL (vista para la torre): el ranking cruzado se computa en
        # el APK (las academias viven en Supabase), así que el app EMPUJA un
        # snapshot {deportes:[...], actualizado, por} que la torre solo lee.
        self.ranking_snapshot: dict = {}
        # PAGOS (Culqi): saldo prepago por dueño (céntimos) + libro de pagos.
        self.saldos: dict[str, int] = {}          # dueno_id -> céntimos
        # SALDO PROMOCIONAL (regalo de bienvenida de la marcha blanca): bolsillo
        # SEPARADO que SOLO consumen las comisiones (debitar_comision). Nunca es
        # liquidable, transferible ni gastable en torneos/Pro/bodega — así el
        # regalo no puede convertirse en plata real que salga de Pichangol.
        self.saldos_promo: dict[str, int] = {}    # dueno_id -> céntimos
        # BIENVENIDAS ya otorgadas (idempotencia: un regalo por correo, aunque
        # el dueño registre varias canchas). email -> fecha ISO.
        self.bienvenidas: dict[str, str] = {}
        self.pagos: list[PagoRegistro] = []
        # RECARGAS POR QR (Yape directo, sin pasarela): solicitudes que el
        # usuario manda con su constancia y el OPERADOR aprueba/rechaza en la
        # torre. {id, email, monto_soles, foto_url, estado, creado_en,
        # resuelto_en, motivo} — estado: pendiente | aprobada | rechazada.
        self.recargas_qr: list[dict] = []
        # CUPONES de saldo (promos): {CODIGO: {valor_soles, usos_max, activo,
        # creado_en, usados: [emails]}}. Un canje por usuario por cupón; el
        # operador los crea/desactiva en la torre.
        self.cupones: dict[str, dict] = {}
        # REFERIDOS ("Invita y gana", `referidos.py`): un canje por invitado
        # {invitado_email: {codigo, referidor, creado_en, inv_centimos,
        # inv_moneda, ref_centimos, ref_moneda, origen}} y el registro
        # código → correo del referidor (lo llena "Invita y gana" al abrirse).
        self.referidos: dict[str, dict] = {}
        self.referidos_codigos: dict[str, str] = {}
        # CORREOS DE PAGO (`correos.py`): eventos en espera (rebote) y bandeja de
        # salida con estado por correo (pendiente/enviado/fallo…), en el snapshot
        # para que un redeploy no pierda ni repita un recibo.
        self.correos_eventos: list[dict] = []
        self.correos: list[dict] = []
        # CUENTA DE COBRO de cada dueño/organizador/academia (dónde recibe sus
        # liquidaciones: Yape/Plin o banco+CCI, por país) y LOTES de liquidación
        # (archivo Telecrédito BCP + "marcar lote pagado"). Ver
        # `pagos/cuentas_cobro.py`. email → cuenta; lista de lotes (últimos 60).
        self.cuentas_cobro: dict[str, dict] = {}
        self.lotes_liquidacion: list[dict] = []
        # SUSCRIPCIONES a servicios de marketing (landing/redes/presencia). Clave
        # "{academia_id}:{servicio}" -> dict con estado y próximo cobro. Se debita
        # del saldo del dueño cada mes (mismo saldo prepago de Culqi).
        self.suscripciones: dict[str, dict] = {}
        # LANDINGS generadas (fulfillment del servicio). academia_id -> datos que
        # el backend renderiza como página pública en GET /l/{academia_id}.
        self.landings: dict[str, dict] = {}
        # USO de generación de posts con IA: academia_id -> {"YYYY-MM": conteo}.
        # Sirve para el tope mensual (control de costo Anthropic).
        self.marketing_uso: dict[str, dict] = {}
        # COMMUNITY MANAGER autónomo (Fase 0): academia_id -> config + post del día
        # {activo, cada_dias, contexto, datos, ultimo_post, ultimo_generado}. El
        # scheduler pre-genera el post; la imagen (flyer) vive en memoria.
        self.cm: dict[str, dict] = {}
        # CONEXIONES de redes (Gestión de redes / Nivel 2): academia_id -> dict con
        # el permiso OAuth de Meta del dueño (IG/FB) para publicar por él. El token
        # va CIFRADO en "token_enc" y NUNCA se expone en respuestas (se enmascara).
        self.conexiones_redes: dict[str, dict] = {}
        # Solicitudes de eliminación de datos (callback de Meta): auditoría ligera.
        self.eliminaciones: list[dict] = []
        # IMÁGENES para publicar (hosting transitorio): id -> {bytes, content_type}.
        # NO se persiste (Meta las descarga al instante al publicar); se descartan
        # las más viejas al pasar el tope (config.IMG_MAX_RETENIDAS).
        self.imagenes: "dict[str, dict]" = {}
        # VIDEOS (reels) para publicar (hosting transitorio): id -> {bytes,
        # content_type}. Igual que imágenes pero con tope MUCHO menor (pesan
        # más): se conservan sólo los últimos pocos. NO se persiste.
        self.videos: "dict[str, dict]" = {}
        # VISTAS de destacados (métrica de impacto del boost): por id (dueno_id
        # de canchas o id de academia) → {YYYY-MM-DD: nº impresiones ese día}.
        self.vistas: dict[str, dict[str, int]] = {}
        # Métodos de pago guardados (One Click). NO se guarda la tarjeta, sólo el
        # token permanente de Culqi (crd_...) + marca y últimos 4 para mostrar.
        self.customers: dict[str, str] = {}       # user_id -> cus_id de Culqi
        # FICHA DEL CLIENTE para el antifraude de la pasarela (27-sep-2026):
        # correo → {nombre, apellido, telefono, direccion, ciudad, pais,
        # actualizado}. Se completa con lo que mandan el APK y la web en cada
        # cobro/tarjeta y se reusa en los cobros AUTOMÁTICOS (renovaciones,
        # mensualidades), donde ya no hay nadie escribiendo su nombre.
        self.clientes_pago: dict[str, dict] = {}
        self.metodos: dict[str, list[dict]] = {}  # user_id -> [{id, marca, ultimos4, creado_en}]
        # Tarjeta de DÉBITO AUTOMÁTICO por academia para las suscripciones: al
        # renovar, si no hay saldo, se cobra a esta tarjeta guardada (crd_ de
        # Culqi). Guarda email + marca + últimos4, NUNCA el número completo.
        self.metodo_suscripcion: dict[str, dict] = {}  # academia_id -> {card_id,email,marca,ultimos4}
        # SUSCRIPCIÓN MENSUAL del ALUMNO a una academia (pago "mes a mes"): al
        # matricularse en modo mes a mes, paga 1 mes y guarda su tarjeta; el cron
        # cobra cada mes y acredita el neto a la academia (misma comisión POS).
        # Clave = alumno_id -> {alumno_id, academia_id, email, card_id, marca,
        # ultimos4, monto_centimos, pais, proximo_cobro, estado, concepto}.
        self.suscripciones_alumno: dict[str, dict] = {}
        # PICHANGOL PRO: membresía mensual del jugador. email -> {hasta: iso,
        # ultimo_cobro: iso}. Se debita de la billetera única (saldo del email).
        self.membresias_pro: dict[str, dict] = {}
        # LIBÉLULA (Bolivia): deudas registradas para cobro. identificador ->
        # {identificador, id_transaccion, email, monto_bs, concepto, pagado,
        # fecha_pago, tipo, ref, dueno_id, creado_en}. La app la crea (pendiente),
        # el callback la marca pagada; sobrevive reinicios vía snapshot.
        self.libelula_deudas: dict[str, dict] = {}
        # PAGOS de PayPhone (Ecuador), clave = identificador nuestro
        # (clientTransactionId). {identificador, payment_id, transaction_id,
        # email, monto_usd, concepto, tipo, ref, dueno_id, pagado, estado,
        # autorizacion, fecha_pago, creado_en}. Se crea pendiente al preparar;
        # se marca pagado al CONFIRMAR con PayPhone (nunca por un GET suelto).
        self.payphone_pagos: dict[str, dict] = {}
        # COSTO GOOGLE PLACES (oct-2026): zonas (~5 km) que la web ya consultó
        # en Google; no se vuelve a pagar por ellas en 30 días
        # (web/descubrir.py). Valor {t, lat, lng} del centro consultado. Y el uso del día {dia, llamadas} contra el tope
        # `places_web_tope_dia`.
        self.places_zonas: dict[str, dict] = {}
        self.places_uso: dict = {}
        # COBRO WEB en pasarela HOSPEDADA (PayPhone · Ecuador, Libélula ·
        # Bolivia, o la simulada de QAS): ÓRDENES de la web
        # (`web/pago_hospedado.py`), clave = id no adivinable. {id, email,
        # pasarela, moneda, monto_centimos, concepto, accion{tipo: reserva |
        # recarga, …}, estado: pendiente → aprobado | rechazado | cancelado |
        # vencido | aprobado_sin_reserva, ref_pasarela, creado_en, vence_en, …}.
        # En el snapshot: un reinicio no pierde un pago en curso.
        self.pagos_web: dict[str, dict] = {}
        # LIBRO DE RECLAMACIONES (Ley 29571 / D.S. 011-2011-PCM): hojas
        # registradas desde la home pública. INDECOPI exige que esté integrado
        # en la web (no un formulario externo) y responder en 15 días hábiles.
        # {id, numero, fecha, consumidor{...}, bien{...}, detalle{...},
        #  estado: pendiente|atendida, respuesta, respondida_en}
        self.reclamaciones: list[dict] = []
        # Cancelaciones hechas desde la WEB (historial + estado del reembolso).
        self.cancelaciones_web: list[dict] = []
        # PANEL DEL NEGOCIO web (`web/anfitrion_negocio.py`), por correo del
        # dueño: {fijas: [ReservaFija.toJson], cierres: [CierreCaja.toJson],
        #  notas: {clave_cliente: texto}, recordados: {alumno_id: iso}}.
        self.negocio_web: dict[str, dict] = {}
        # FOTOS PROPIAS DE LOS LOCALES (`propiedad/fotos_locales.py`), por
        # local_key "dueño|club": {prorroga_dias, avisos{"<etapa>:<ref>": iso},
        # ultimo_aviso, historial}.
        self.fotos_locales: dict[str, dict] = {}
        # PLAN ACADEMIA (`academia_plan.py`), por academia_id: {dueno, moneda,
        # prueba_desde, prueba_hasta, hasta, auto_renovar, pagado, avisos{}}.
        self.planes_academia: dict[str, dict] = {}
        # Recordatorios de cuota ya enviados a los alumnos:
        # "<alumno_id>|<cuota_id>" → ["antes", "hoy", "vencida"].
        self.recordatorios_cuotas: dict[str, list] = {}
        # Fase 2 del Plan Academia (`yape_auto.py`): celular vinculado por
        # dueño {token_sha, creado, ultimo, recibidas} y notificaciones de Yape
        # leídas (7 días).
        self.yape_dispositivos: dict[str, dict] = {}
        self.yape_notificaciones: list[dict] = []
        # Pagos por QR con monto único (academia_plan.iniciar_pago_qr).
        self.qr_intenciones: dict[str, dict] = {}
        # JUEGA YA (`juego.py`): preferencias de juego por correo (deportes,
        # radio, franjas, días, avisos, disponible, ubicación aproximada),
        # partidos ya avisados {partido_id: {t, n}} y avisos por persona y día.
        self.juego_prefs: dict[str, dict] = {}
        # Favoritos de la web por correo {"ids": [...], "t"} (`web/jugador_favoritos.py`).
        self.favoritos_web: dict[str, dict] = {}
        # Mi perfil del anfitrión (16-nov-2026): preferencias de avisos por correo
        # {reservas, pagos, academia, novedades: bool, t} (`prefs_avisos.py`) y
        # la ÉPOCA de sesión web por correo (`web/sesion.py`: "cerrar sesión en
        # todos los dispositivos" la sube y las cookies emitidas antes caducan).
        self.avisos_prefs: dict[str, dict] = {}
        self.sesion_epocas: dict[str, int] = {}
        self.juego_avisos: dict[str, dict] = {}
        self.juego_avisos_dia: dict[str, dict] = {}
        # MARKETPLACE: unidades APARTADAS por el APK antes de cobrar
        # (`pagos/stock_productos.py`): apartado_id → {producto_id, email,
        # estado: apartado|vendido|devuelto|vencido, ilimitado, en}.
        self.apartados_stock: dict[str, dict] = {}
        # CATÁLOGO GLOBAL de servicios extra (add-ons de pago de la reserva),
        # administrado desde la torre (`servicios_extra.py`): clave → fila.
        # `version` sube en cada cambio (el APK lo cachea por versión).
        self.servicios_extra: dict[str, dict] = {}
        self.servicios_extra_version: int = 1
        # Textos del desglose del CARGO POR SERVICIO (torre → `pagos/
        # cargo_servicio.py`); vacío = defaults del módulo.
        self.cargo_servicio_textos: dict = {}
        # Sugerencias de dueños ("mi local ofrece X"): las atiende el operador.
        self.sugerencias_servicios: list[dict] = []
        # Publicaciones hechas en la PÁGINA de Facebook de Pichangol desde la torre.
        self.publicaciones_redes: list[dict] = []
        self.admin_accesos: list[dict] = []   # bitácora de logins de la torre (últimos 200)
        # Agente de marketing 24×7 de la página (borradores por aprobar + bitácora de corridas).
        self.agente_fb: dict = {"borradores": [], "corridas": []}
        # Biblioteca de marca (fotos/videos importados de Google Fotos a Storage) para los posts.
        self.biblioteca_marca: list[dict] = []
        self.musica_marca: list[dict] = []          # pistas de "Mi música" (Google Drive → Storage)
        self._idem: dict[tuple[str, str], dict] = {}
        self._ids: dict[str, int] = {}

    # --- utilidades ---
    def next_id(self, scope: str) -> int:
        self._ids[scope] = self._ids.get(scope, 0) + 1
        return self._ids[scope]

    def cfg(self, clave: str) -> str:
        return self.config.get(clave, CONFIG_DEFAULT.get(clave, "0"))

    def cfg_int(self, clave: str) -> int:
        try:
            return int(float(self.cfg(clave)))
        except ValueError:
            return 0

    def modo_aprobacion(self, cancha_id: str | None = None) -> str:
        """Modo de aprobación efectivo: el override de la cancha si existe, si no
        el global. Siempre devuelve un modo válido."""
        glob = self.cfg("modo_aprobacion")
        if glob not in MODOS_APROBACION:
            glob = "marcha_blanca"
        if cancha_id and cancha_id in self.modo_aprobacion_overrides:
            ov = self.modo_aprobacion_overrides[cancha_id]
            if ov in MODOS_APROBACION:
                return ov
        return glob

    def pro_activo(self, email: str) -> bool:
        """¿El correo tiene membresía Pichangol Pro vigente (hasta > ahora)?"""
        m = self.membresias_pro.get((email or "").strip().lower())
        if not m:
            return False
        hasta = m.get("hasta")
        try:
            dt = datetime.fromisoformat(hasta) if hasta else None
        except (TypeError, ValueError):
            dt = None
        return dt is not None and dt > ahora()

    def pro_emails_activos(self) -> list[str]:
        """Correos con Pro vigente (para pintar la insignia PRO en el ranking)."""
        return [e for e in self.membresias_pro if self.pro_activo(e)]

    def modo_asignacion(self, override: str | None = None) -> str:
        """Modo de asignación efectivo de una convocatoria: el override de la
        convocatoria si es válido, si no el global. Siempre devuelve válido."""
        if override in MODOS_ASIGNACION:
            return override
        glob = self.cfg("convocatoria_modo_asignacion")
        return glob if glob in MODOS_ASIGNACION else "orden_llegada"

    # --- pagos / saldo prepago (Culqi) --------------------------------------
    def saldo_centimos(self, dueno_id: str) -> int:
        return self.saldos.get(dueno_id, 0)

    def acreditar(self, dueno_id: str, centimos: int) -> int:
        """Suma [centimos] al saldo del dueño y devuelve el nuevo saldo. Si el
        dueño debe comisiones de COBRO DIRECTO (plan A6), la plata que entra
        las salda primero (`cobro_directo.saldar_deudas`)."""
        self.saldos[dueno_id] = self.saldos.get(dueno_id, 0) + int(centimos)
        if int(centimos) > 0 and any(p.tipo == "comision_deuda" and p.estado == "pendiente"
                                     and p.dueno_id == dueno_id for p in self.pagos):
            try:
                from pagos import cobro_directo
                cobro_directo.saldar_deudas(dueno_id)
            except Exception as e:  # noqa: BLE001 — saldar nunca rompe una recarga
                print("store.acreditar: no se saldó la deuda:", e)
        return self.saldos[dueno_id]

    def debitar(self, dueno_id: str, centimos: int) -> int:
        """Resta [centimos] del saldo del dueño (nunca baja de 0) y devuelve el
        nuevo saldo. Se usa para cobrar la comisión de Pichangol de las reservas
        pagadas en efectivo (el jugador paga la cancha; PCG cobra del saldo)."""
        nuevo = max(0, self.saldos.get(dueno_id, 0) - int(centimos))
        self.saldos[dueno_id] = nuevo
        return nuevo

    def saldo_promo_centimos(self, dueno_id: str) -> int:
        return self.saldos_promo.get(dueno_id, 0)

    def acreditar_promo(self, dueno_id: str, centimos: int) -> int:
        """Suma saldo PROMOCIONAL (regalo de bienvenida). Solo lo consumen las
        comisiones vía `debitar_comision`; jamás se liquida ni transfiere."""
        self.saldos_promo[dueno_id] = (
            self.saldos_promo.get(dueno_id, 0) + int(centimos))
        return self.saldos_promo[dueno_id]

    def debitar_comision(self, dueno_id: str, centimos: int) -> tuple[int, int]:
        """Cobra una COMISIÓN consumiendo PRIMERO el saldo promocional (regalo
        de bienvenida) y el resto del saldo real — el dueño "no siente" la
        comisión hasta agotar su regalo (decisión del director, marcha blanca).
        Devuelve (promo_usado_centimos, nuevo_saldo_real_centimos)."""
        resto = max(0, int(centimos))
        promo = self.saldos_promo.get(dueno_id, 0)
        promo_usado = min(promo, resto)
        if promo_usado:
            self.saldos_promo[dueno_id] = promo - promo_usado
            resto -= promo_usado
        if resto > 0:
            nuevo = self.debitar(dueno_id, resto)
        else:
            nuevo = self.saldo_centimos(dueno_id)
        return (promo_usado, nuevo)

    def transferir_saldo(self, desde_id: str, hacia_id: str) -> int:
        """BILLETERA ÚNICA por usuario: mueve TODO el saldo prepago de [desde_id]
        a [hacia_id]. Se usa para consolidar el saldo que quedó bajo una llave
        secundaria (p. ej. el id de una academia) en la billetera del dueño (su
        correo). Idempotente: tras mover, [desde_id] queda en 0, así que re-llamar
        mueve 0. Devuelve el nuevo saldo de [hacia_id]. No registra un pago (no
        crea ni destruye recargas: el libro de márgenes no se altera)."""
        if not desde_id or not hacia_id or desde_id == hacia_id:
            return self.saldos.get(hacia_id, 0)
        # Re-apunta las suscripciones que cobraban de la llave secundaria para que
        # el cron de servicios siga debitando de la billetera del dueño (correo).
        # Corre SIEMPRE (aunque no haya saldo que mover): una sub puede existir
        # sin saldo actual y hay que reencaminar su cobro igual.
        for s in self.suscripciones.values():
            if s.get("dueno_id") == desde_id:
                s["dueno_id"] = hacia_id
        monto = self.saldos.get(desde_id, 0)
        if monto <= 0:
            return self.saldos.get(hacia_id, 0)
        self.saldos[desde_id] = 0
        self.saldos[hacia_id] = self.saldos.get(hacia_id, 0) + monto
        return self.saldos[hacia_id]

    def pago_por_charge(self, charge_id: str | None) -> "PagoRegistro | None":
        if not charge_id:
            return None
        for p in self.pagos:
            if p.culqi_charge_id == charge_id:
                return p
        return None

    def registrar_pago(self, **kw) -> "PagoRegistro":
        p = PagoRegistro(id=self.next_id("pago"), creado_en=ahora(), **kw)
        self.pagos.append(p)
        # Correo de pago (recibo a quien pagó + aviso a quien recibe): solo se
        # ENCOLA aquí; lo arma y envía el hilo de `correos.py`.
        try:
            import correos
            correos.al_pago(p)
        except Exception:  # noqa: BLE001 — un correo jamás rompe un cobro
            pass
        return p

    def borrar_cobros_matricula(self, academia_id: str | None = None) -> int:
        """PRUEBAS: elimina los cobros digitales de matrícula (tipo
        'matricula_online') del libro de pagos, para que el reporte del profe no
        arrastre registros de pruebas viejas tras 'Empezar de cero'. Si se pasa
        [academia_id], borra solo los de esa academia; si no, todos. Devuelve
        cuántos borró. No toca liquidaciones ni saldos."""
        antes = len(self.pagos)
        self.pagos = [
            p for p in self.pagos
            if not (p.tipo == "matricula_online"
                    and (academia_id is None or p.dueno_id == academia_id))
        ]
        return antes - len(self.pagos)

    def reiniciar_libro_pagos(self) -> int:
        """PRUEBAS: vacía TODO el libro de pagos (matrículas, reservas, recargas,
        servicios, liquidaciones). Deja el reporte de márgenes en cero para
        re-probar desde limpio. No toca saldos (se guardan aparte)."""
        n = len(self.pagos)
        self.pagos = []
        return n

    def reset_virgen(self) -> dict:
        """Deja el sistema VIRGEN conservando SOLO los reclamos de propiedad (para
        que las canchas sigan RECLAMADAS) y la config del operador. Borra todo lo
        transaccional del servidor: libro de pagos, saldos de billetera,
        suscripciones de servicios y de alumnos, tarjetas guardadas + customers de
        Culqi, y métricas de vistas. NO toca `reclamos` ni la config. Devuelve un
        conteo de lo borrado para confirmar."""
        conteo = {
            "pagos": len(self.pagos),
            "saldos": len(self.saldos),
            "suscripciones": len(self.suscripciones),
            "suscripciones_alumno": len(self.suscripciones_alumno),
            "metodos_pago": sum(len(v) for v in self.metodos.values()),
            "customers": len(self.customers),
            "vistas": len(self.vistas),
            "membresias_pro": len(self.membresias_pro),
            "retos": len(self.retos),
            "jugadores_circuito": len(self.jugadores_circuito),
        }
        self.pagos = []
        self.retos = []
        self.retos_elo = {}
        self.ventas = []
        self.correos_eventos = []
        self.correos = []
        self.pozos_equipo = {}
        self.saldos = {}
        self.saldos_promo = {}
        self.bienvenidas = {}
        self.suscripciones = {}
        self.suscripciones_alumno = {}
        self.metodo_suscripcion = {}
        self.metodos = {}
        self.customers = {}
        self.clientes_pago = {}
        self.cargo_servicio_textos = {}
        self.vistas = {}
        self.membresias_pro = {}
        self.jugadores_circuito = {}
        self.ranking_snapshot = {}
        # Se conservan: reclamos (propiedad), config/incentivos/modo del operador.
        return conteo

    def reset_billetera_de(self, dueno_id: str) -> dict:
        """Deja la BILLETERA de UN usuario como en PRD: saldo 0 y sin movimientos.
        Borra su saldo prepago y TODOS sus pagos (recargas, comisiones,
        liquidaciones "por recibir", suscripciones, etc.). Lo usa el APK al 'dejar
        en virgen' para que su billetera quede realmente vacía (el saldo/pagos
        viven en el backend y volverían al re-sincronizar). Solo toca al usuario
        que se manda; no afecta a otros. Devuelve cuánto borró."""
        clave = (dueno_id or "").strip().lower()
        if not clave:
            return {"saldo": 0, "pagos": 0}

        def _match(v: str | None) -> bool:
            return (v or "").strip().lower() == clave

        saldo_habia = 1 if clave in {k.strip().lower() for k in self.saldos} else 0
        # Quita el saldo (cualquier variante de caja del mismo correo).
        for k in [k for k in list(self.saldos) if _match(k)]:
            self.saldos.pop(k, None)
        for k in [k for k in list(self.saldos_promo) if _match(k)]:
            self.saldos_promo.pop(k, None)
        self.bienvenidas.pop(clave, None)  # re-registrar en pruebas re-regala
        # "Eliminar mi cuenta" / "Dejar en virgen": deja de aparecer como
        # disponible y de recibir avisos de partidos (`juego.py`).
        self.juego_prefs.pop(clave, None)
        self.juego_avisos_dia.pop(clave, None)
        self.favoritos_web.pop(clave, None)
        self.avisos_prefs.pop(clave, None)  # la época de sesión se conserva (no revive cookies viejas)
        antes = len(self.pagos)
        self.pagos = [p for p in self.pagos if not _match(p.dueno_id)]
        return {"saldo": saldo_habia, "pagos": antes - len(self.pagos)}

    def borrar_reclamos_de(self, solicitante: str) -> int:
        """Borra los reclamos de propiedad de un SOLICITANTE (por su correo/id).
        Lo usa el APK cuando el dueño 'deja en virgen' para que sus canchas
        reclamadas desaparezcan también de la torre de control (y pueda volver a
        reclamarlas de cero). Devuelve cuántos se borraron. Solo toca los del
        propio solicitante (no los de otros usuarios)."""
        clave = (solicitante or "").strip().lower()
        if not clave:
            return 0
        antes = len(self.reclamos)
        self.reclamos = [
            r for r in self.reclamos
            if (r.solicitante_id or "").strip().lower() != clave
        ]
        return antes - len(self.reclamos)

    def liquidaciones(self, dueno_id: str | None = None,
                      solo_pendientes: bool = False) -> "list[PagoRegistro]":
        """Liquidaciones (neto que Pichangol le debe al dueño): reservas online y
        ventas del marketplace. Filtra por dueño y/o solo las pendientes."""
        out = []
        for p in self.pagos:
            if p.tipo not in ("liquidacion_online", "liquidacion_full",
                              "venta_producto", "venta_bodega",
                              "inscripcion_torneo_ingreso", "liquidacion_boleador"):
                continue
            # Ingresos de TORNEO (pozo del equipo / cuota individual): desde
            # sep-2026 son "por recibir" como una reserva online (decisión del
            # director: "PCG le debe transferir como a los dueños de cancha").
            # Los registros VIEJOS (sin clave `pozo:`/`torneo:`) ya se habían
            # acreditado al saldo del organizador → no se liquidan dos veces.
            if p.tipo == "inscripcion_torneo_ingreso" and not es_liquidacion_torneo(p):
                continue
            if p.estado != "aprobado":
                continue  # reembolsados/anulados no se liquidan
            if dueno_id is not None and p.dueno_id != dueno_id:
                continue
            if solo_pendientes and p.liquidado:
                continue
            out.append(p)
        return out

    def marcar_liquidacion_pagada(self, reserva_id: str, metodo: str | None,
                                  referencia: str | None) -> "PagoRegistro | None":
        """Marca una liquidación como PAGADA (Pichangol transfirió el neto al
        dueño). Idempotente: si ya estaba pagada, la devuelve igual."""
        for p in self.pagos:
            if (p.tipo in ("liquidacion_online", "liquidacion_full",
                           "venta_producto", "venta_bodega",
                           "inscripcion_torneo_ingreso", "liquidacion_boleador")
                    and p.estado == "aprobado"  # una anulada no se "paga"
                    and p.culqi_charge_id == reserva_id):
                if not p.liquidado:
                    p.liquidado = True
                    p.liquidado_en = ahora()
                    p.metodo_liquidacion = metodo
                    p.referencia_liquidacion = referencia
                return p
        return None

    # --- cuenta de cobro + lotes de liquidación ---
    # --- Ficha del cliente para el antifraude de la pasarela ---------------
    CAMPOS_CLIENTE = ("nombre", "apellido", "telefono", "direccion", "ciudad", "pais")

    def recordar_cliente(self, email: str, **campos) -> dict:
        """Guarda/actualiza lo que sabemos del pagador (solo campos NO vacíos;
        nunca borra un dato previo con uno vacío). Devuelve la ficha."""
        e = (email or "").strip().lower()
        if not e:
            return {}
        ficha = dict(self.clientes_pago.get(e) or {})
        cambio = False
        for k in self.CAMPOS_CLIENTE:
            v = str(campos.get(k) or "").strip()
            if v and ficha.get(k) != v:
                ficha[k] = v[:100]
                cambio = True
        if cambio or e not in self.clientes_pago:
            ficha["actualizado"] = datetime.now(timezone.utc).isoformat()
            self.clientes_pago[e] = ficha
        return ficha

    def cliente_de(self, email: str, **campos) -> dict:
        """Ficha para `culqi.crear_cargo(cliente=)`: lo que llega en la request
        (si trae algo, se recuerda) completado con lo ya conocido del correo."""
        e = (email or "").strip().lower()
        base = dict(self.clientes_pago.get(e) or {}) if e else {}
        nuevos = {k: v for k, v in campos.items() if k in self.CAMPOS_CLIENTE and str(v or "").strip()}
        if nuevos:
            base = dict(self.recordar_cliente(e, **nuevos))
        return {k: base.get(k, "") for k in self.CAMPOS_CLIENTE}

    def cuenta_cobro(self, email: str) -> dict | None:
        c = self.cuentas_cobro.get((email or "").strip().lower())
        return dict(c) if c else None

    def guardar_cuenta_cobro(self, email: str, cuenta: dict) -> dict:
        e = (email or "").strip().lower()
        c = dict(cuenta, email=e, actualizado_en=ahora().isoformat())
        self.cuentas_cobro[e] = c
        return dict(c)

    def borrar_cuenta_cobro(self, email: str) -> bool:
        return self.cuentas_cobro.pop((email or "").strip().lower(), None) is not None

    def guardar_lote(self, lote: dict) -> dict:
        self.lotes_liquidacion = [l for l in self.lotes_liquidacion if l.get("id") != lote.get("id")]
        self.lotes_liquidacion.append(dict(lote))
        self.lotes_liquidacion = self.lotes_liquidacion[-60:]
        return dict(lote)

    def lote(self, lote_id: str) -> dict | None:
        return next((dict(l) for l in self.lotes_liquidacion if l.get("id") == lote_id), None)

    # --- vistas / impresiones de destacados (métrica de impacto del boost) ---
    def registrar_vista(self, id_: str, dia: str | None = None, n: int = 1) -> None:
        """Suma [n] impresiones a [id_] (dueno_id o academia_id) en [dia]
        (YYYY-MM-DD; por defecto hoy UTC)."""
        if not id_:
            return
        dia = dia or datetime.now(timezone.utc).date().isoformat()
        d = self.vistas.setdefault(id_, {})
        d[dia] = d.get(dia, 0) + int(n)

    def vistas_resumen(self, ids: list[str]) -> dict:
        """Impresiones agregadas de [ids]: total histórico y últimos 7 días."""
        hoy = datetime.now(timezone.utc).date()
        ventana = {(hoy - timedelta(days=i)).isoformat() for i in range(7)}
        total = 0
        semana = 0
        for id_ in ids:
            for dia, n in self.vistas.get(id_, {}).items():
                total += n
                if dia in ventana:
                    semana += n
        return {"semana": semana, "total": total}

    def migrar_suscripciones_legacy(self) -> int:
        """Unificación: renombra suscripciones del plan retirado 'gestion' a
        'redes' (Manejo de redes) para que aparezcan como activas en el catálogo
        nuevo. No pisa un 'redes' ya existente. Devuelve cuántas migró."""
        migradas = 0
        for key in list(self.suscripciones.keys()):
            s = self.suscripciones.get(key) or {}
            if s.get("servicio") != "gestion":
                continue
            aid = s.get("academia_id")
            s["servicio"] = "redes"
            destino = f"{aid}:redes"
            if destino not in self.suscripciones:
                self.suscripciones[destino] = s
            if key != destino:
                self.suscripciones.pop(key, None)
            migradas += 1
        return migradas

    def resolver_solapamiento_servicios(self) -> int:
        """Si una academia tiene 'presencia' (paquete) activa, cancela sus planes
        individuales 'landing'/'redes' activos (ya están incluidos). Evita doble
        cobro. Devuelve cuántas suscripciones canceló."""
        con_presencia = {
            s.get("academia_id")
            for s in self.suscripciones.values()
            if s.get("servicio") == "presencia"
            and s.get("estado") in ("activa", "pendiente_pago")
        }
        canceladas = 0
        for s in self.suscripciones.values():
            if (s.get("academia_id") in con_presencia
                    and s.get("servicio") in ("landing", "redes")
                    and s.get("estado") in ("activa", "pendiente_pago")):
                s["estado"] = "cancelada"
                canceladas += 1
        return canceladas

    def cancha(self, cancha_id: str) -> CanchaEstado:
        c = self.canchas.get(cancha_id)
        if c is None:
            c = CanchaEstado(cancha_id=cancha_id)
            self.canchas[cancha_id] = c
        return c

    # --- imágenes transitorias para publicar (hosting efímero) --------------
    def guardar_imagen(self, datos: bytes, content_type: str,
                       tope: int = 80) -> str:
        """Guarda una imagen en memoria y devuelve su id. Descarta las más
        viejas si se pasa el tope (dict conserva orden de inserción)."""
        img_id = f"{self.next_id('img')}"
        self.imagenes[img_id] = {"bytes": datos, "content_type": content_type}
        while len(self.imagenes) > max(1, tope):
            self.imagenes.pop(next(iter(self.imagenes)))
        return img_id

    def guardar_video(self, datos: bytes, content_type: str = "video/mp4",
                      tope: int = 6) -> str:
        """Guarda un video (reel) en memoria y devuelve su id. Tope bajo: los
        reels pesan, así que se conservan sólo los últimos pocos."""
        vid_id = f"{self.next_id('vid')}"
        self.videos[vid_id] = {"bytes": datos, "content_type": content_type}
        while len(self.videos) > max(1, tope):
            self.videos.pop(next(iter(self.videos)))
        return vid_id

    # --- idempotencia ---
    def idem_get(self, scope: str, key: str | None) -> dict | None:
        if not key:
            return None
        return self._idem.get((scope, key))

    def idem_set(self, scope: str, key: str | None, valor: dict) -> dict:
        if key:
            self._idem[(scope, key)] = valor
        return valor

    def reset(self) -> None:
        """Reinicia todo (para tests)."""
        self.__init__()

    # --- persistencia por snapshot (JSON) -----------------------------------
    def to_state(self) -> dict:
        """Serializa TODO el estado durable a un dict JSON-able."""
        return {
            "ids": dict(self._ids),
            "config": dict(self.config),
            "movimientos": [como_dict(m) for m in self.movimientos],
            "canjes": [como_dict(c) for c in self.canjes],
            "solicitudes": [como_dict(s) for s in self.solicitudes],
            "vfs": [como_dict(v) for v in self.verificaciones_fisicas],
            "verificadores": [como_dict(v) for v in self.verificadores],
            "canchas": {k: como_dict(v) for k, v in self.canchas.items()},
            "visitas_liquidacion": list(self.visitas_liquidacion),
            # OTPs NO se persisten (transitorios/seguridad). Sólo las decisiones.
            "confirmaciones_propiedad": [
                como_dict(c) for c in self.confirmaciones_propiedad
            ],
            "reclamos": [como_dict(r) for r in self.reclamos],
            "modo_aprobacion_overrides": dict(self.modo_aprobacion_overrides),
            "convocatorias": [como_dict(c) for c in self.convocatorias],
            "retos": [como_dict(r) for r in self.retos],
            "retos_elo": {k: dict(v) for k, v in self.retos_elo.items()},
            "ventas": [como_dict(v) for v in self.ventas],
            "pozos_equipo": {k: dict(v) for k, v in self.pozos_equipo.items()},
            "dni_verificados": dict(self.dni_verificados),
            "inscripciones": [como_dict(i) for i in self.inscripciones],
            "saldos": dict(self.saldos),
            "saldos_promo": dict(self.saldos_promo),
            "bienvenidas": dict(self.bienvenidas),
            "pagos": [como_dict(p) for p in self.pagos],
            "suscripciones": {k: dict(v) for k, v in self.suscripciones.items()},
            "landings": {k: dict(v) for k, v in self.landings.items()},
            "marketing_uso": {k: dict(v) for k, v in self.marketing_uso.items()},
            "cm": {k: dict(v) for k, v in self.cm.items()},
            "conexiones_redes": {k: dict(v) for k, v in self.conexiones_redes.items()},
            "vistas": {k: dict(v) for k, v in self.vistas.items()},
            "customers": dict(self.customers),
            "clientes_pago": {k: dict(v) for k, v in self.clientes_pago.items()},
            "metodos": {k: list(v) for k, v in self.metodos.items()},
            "metodo_suscripcion": {k: dict(v) for k, v in self.metodo_suscripcion.items()},
            "suscripciones_alumno": {
                k: dict(v) for k, v in self.suscripciones_alumno.items()},
            "membresias_pro": {
                k: dict(v) for k, v in self.membresias_pro.items()},
            "libelula_deudas": {
                k: dict(v) for k, v in self.libelula_deudas.items()},
            "places_zonas": dict(self.places_zonas),
            "places_uso": dict(self.places_uso),
            "payphone_pagos": {
                k: dict(v) for k, v in self.payphone_pagos.items()},
            "pagos_web": {k: dict(v) for k, v in self.pagos_web.items()},
            "reclamaciones": [dict(r) for r in self.reclamaciones],
            "cancelaciones_web": [dict(r) for r in self.cancelaciones_web],
            "negocio_web": {k: dict(v) for k, v in self.negocio_web.items()},
            "fotos_locales": {k: dict(v) for k, v in self.fotos_locales.items()},
            "planes_academia": {k: dict(v) for k, v in self.planes_academia.items()},
            "recordatorios_cuotas": {k: list(v) for k, v in self.recordatorios_cuotas.items()},
            "yape_dispositivos": {k: dict(v) for k, v in self.yape_dispositivos.items()},
            "yape_notificaciones": [dict(n) for n in self.yape_notificaciones],
            "qr_intenciones": {k: dict(v) for k, v in self.qr_intenciones.items()},
            "juego_prefs": {k: dict(v) for k, v in self.juego_prefs.items()},
            "favoritos_web": {k: dict(v) for k, v in self.favoritos_web.items()},
            "avisos_prefs": {k: dict(v) for k, v in self.avisos_prefs.items()},
            "sesion_epocas": dict(self.sesion_epocas),
            "juego_avisos": {k: dict(v) for k, v in self.juego_avisos.items()},
            "juego_avisos_dia": {k: dict(v) for k, v in self.juego_avisos_dia.items()},
            "apartados_stock": {k: dict(v) for k, v in self.apartados_stock.items()},
            "publicaciones_redes": [dict(r) for r in self.publicaciones_redes],
            "admin_accesos": [dict(r) for r in self.admin_accesos],
            "agente_fb": {"borradores": [dict(b) for b in self.agente_fb.get("borradores", [])], "corridas": [dict(c) for c in self.agente_fb.get("corridas", [])]},
            "biblioteca_marca": [dict(x) for x in self.biblioteca_marca],
            "musica_marca": [dict(x) for x in self.musica_marca],
            "servicios_extra": {k: dict(v) for k, v in self.servicios_extra.items()},
            "servicios_extra_version": int(self.servicios_extra_version),
            "cargo_servicio_textos": dict(self.cargo_servicio_textos or {}),
            "sugerencias_servicios": [dict(r) for r in self.sugerencias_servicios],
            "jugadores_circuito": {
                k: dict(v) for k, v in self.jugadores_circuito.items()},
            "ranking_snapshot": dict(self.ranking_snapshot),
            "recargas_qr": [dict(r) for r in self.recargas_qr],
            "cupones": {k: dict(v) for k, v in self.cupones.items()},
            "referidos": {k: dict(v) for k, v in self.referidos.items()},
            "referidos_codigos": dict(self.referidos_codigos),
            "correos_eventos": [dict(e) for e in self.correos_eventos],
            "correos": [dict(c) for c in self.correos[-600:]],
            "cuentas_cobro": {k: dict(v) for k, v in self.cuentas_cobro.items()},
            "lotes_liquidacion": [dict(l) for l in self.lotes_liquidacion[-60:]],
        }

    def load_state(self, data: dict) -> None:
        """Reconstruye el estado desde un snapshot (al arrancar)."""
        self.reset()
        self._ids = {k: int(v) for k, v in (data.get("ids") or {}).items()}
        self.config = {**CONFIG_DEFAULT, **(data.get("config") or {})}
        # Migración única (sep-2026): el WhatsApp de Perú pasó a ser el de la
        # web/legales (antes fijo en el HTML). Los snapshots viejos lo tenían
        # vacío; se siembra UNA vez con el número que ya estaba publicado y se
        # marca, así un vaciado posterior a propósito desde la torre se respeta.
        if not self.config.get("empresa_wa_migrado"):
            if not self.config.get("contacto_whatsapp_pe"):
                self.config["contacto_whatsapp_pe"] = CONFIG_DEFAULT["contacto_whatsapp_pe"]
            self.config["empresa_wa_migrado"] = "1"
        # Migración única (2-oct-2026, decisión del director): para RECLAMAR
        # una cancha se exige ubicación en el local y de 3 a 5 fotos propias.
        # Se aplica UNA vez a los snapshots existentes; luego la torre manda.
        if not self.config.get("reclamo_reglas_v2"):
            self.config["exigir_ubicacion_reclamo"] = "1"
            try:
                mn = int(float(self.config.get("reclamo_fotos_min") or 0))
            except (TypeError, ValueError):
                mn = 0
            self.config["reclamo_fotos_min"] = str(max(3, mn))
            self.config["reclamo_fotos_max"] = "5"
            self.config["reclamo_reglas_v2"] = "1"
        # Migración única (2-oct-2026, director: "Culqi cobra sobre lo cobrado,
        # Yape es más barato y sin IGV"): el modelo 2 pasa a calcular la
        # pasarela sobre lo COBRADO y sin IGV (Culqi: comisiones inafectas).
        if not self.config.get("m2_tarifas_v2"):
            for _m in ("PEN", "USD", "BOB"):
                self.config[f"m2_{_m}_sobre"] = "cobrado"
                self.config[f"m2_{_m}_igv_aplica"] = "0"
            self.config["m2_tarifas_v2"] = "1"
        self.movimientos = [_mov_from(d) for d in data.get("movimientos", [])]
        self.canjes = [_canje_from(d) for d in data.get("canjes", [])]
        self.solicitudes = [_sol_from(d) for d in data.get("solicitudes", [])]
        self.verificaciones_fisicas = [_vf_from(d) for d in data.get("vfs", [])]
        self.verificadores = [Verificador(**d) for d in data.get("verificadores", [])]
        self.canchas = {
            k: CanchaEstado(**v) for k, v in (data.get("canchas") or {}).items()
        }
        self.visitas_liquidacion = list(data.get("visitas_liquidacion") or [])
        self.confirmaciones_propiedad = [
            _conf_from(d) for d in data.get("confirmaciones_propiedad", [])
        ]
        self.reclamos = [_reclamo_from(d) for d in data.get("reclamos", [])]
        self.modo_aprobacion_overrides = dict(
            data.get("modo_aprobacion_overrides") or {})
        self.convocatorias = [_conv_from(d) for d in data.get("convocatorias", [])]
        self.retos = [_reto_from(d) for d in data.get("retos", [])]
        self.retos_elo = {
            str(k): dict(v) for k, v in (data.get("retos_elo") or {}).items()
            if isinstance(v, dict)}
        self.ventas = [_venta_from(d) for d in data.get("ventas", [])]
        self.pozos_equipo = {
            str(k): dict(v) for k, v in (data.get("pozos_equipo") or {}).items()
            if isinstance(v, dict)}
        self.dni_verificados = {
            k: str(v) for k, v in (data.get("dni_verificados") or {}).items()}
        self.inscripciones = [_insc_from(d) for d in data.get("inscripciones", [])]
        self.saldos = {k: int(v) for k, v in (data.get("saldos") or {}).items()}
        self.saldos_promo = {
            k: int(v) for k, v in (data.get("saldos_promo") or {}).items()}
        self.bienvenidas = {
            k: str(v) for k, v in (data.get("bienvenidas") or {}).items()}
        self.pagos = [_pago_from(d) for d in data.get("pagos", [])]
        self.suscripciones = {
            k: dict(v) for k, v in (data.get("suscripciones") or {}).items()
        }
        self.landings = {
            k: dict(v) for k, v in (data.get("landings") or {}).items()
        }
        self.marketing_uso = {
            k: dict(v) for k, v in (data.get("marketing_uso") or {}).items()
        }
        self.cm = {k: dict(v) for k, v in (data.get("cm") or {}).items()}
        self.conexiones_redes = {
            k: dict(v) for k, v in (data.get("conexiones_redes") or {}).items()
        }
        self.vistas = {
            k: {d: int(n) for d, n in (v or {}).items()}
            for k, v in (data.get("vistas") or {}).items()
        }
        self.customers = dict(data.get("customers") or {})
        self.clientes_pago = {
            k: dict(v) for k, v in (data.get("clientes_pago") or {}).items()}
        self.metodos = {
            k: list(v) for k, v in (data.get("metodos") or {}).items()
        }
        self.metodo_suscripcion = {
            k: dict(v) for k, v in (data.get("metodo_suscripcion") or {}).items()
        }
        self.suscripciones_alumno = {
            k: dict(v) for k, v in (data.get("suscripciones_alumno") or {}).items()
        }
        self.membresias_pro = {
            k: dict(v) for k, v in (data.get("membresias_pro") or {}).items()
        }
        self.libelula_deudas = {
            k: dict(v) for k, v in (data.get("libelula_deudas") or {}).items()
        }
        self.places_zonas = {
            str(k): dict(v) for k, v in (data.get("places_zonas") or {}).items()
            if isinstance(v, dict)}
        self.places_uso = dict(data.get("places_uso") or {})
        self.payphone_pagos = {
            k: dict(v) for k, v in (data.get("payphone_pagos") or {}).items()
        }
        self.pagos_web = {k: dict(v) for k, v in (data.get("pagos_web") or {}).items()}
        self.reclamaciones = [dict(r) for r in (data.get("reclamaciones") or [])]
        self.cancelaciones_web = [dict(r) for r in (data.get("cancelaciones_web") or [])]
        self.negocio_web = {k: dict(v) for k, v in (data.get("negocio_web") or {}).items()}
        self.fotos_locales = {str(k): dict(v) for k, v in (data.get("fotos_locales") or {}).items()
                              if isinstance(v, dict)}
        self.apartados_stock = {k: dict(v) for k, v in (data.get("apartados_stock") or {}).items()}
        self.planes_academia = {str(k): dict(v) for k, v in (data.get("planes_academia") or {}).items()
                                if isinstance(v, dict)}
        self.recordatorios_cuotas = {str(k): list(v) for k, v in (data.get("recordatorios_cuotas") or {}).items()
                                     if isinstance(v, list)}
        self.yape_dispositivos = {str(k): dict(v) for k, v in (data.get("yape_dispositivos") or {}).items()
                                  if isinstance(v, dict)}
        self.yape_notificaciones = [dict(n) for n in (data.get("yape_notificaciones") or []) if isinstance(n, dict)]
        self.qr_intenciones = {str(k): dict(v) for k, v in (data.get("qr_intenciones") or {}).items()
                               if isinstance(v, dict)}
        for _k in ("juego_prefs", "juego_avisos", "juego_avisos_dia", "favoritos_web", "avisos_prefs"):
            setattr(self, _k, {str(k): dict(v) for k, v in (data.get(_k) or {}).items() if isinstance(v, dict)})
        self.sesion_epocas = {}
        for k, v in (data.get("sesion_epocas") or {}).items():
            try:
                self.sesion_epocas[str(k)] = int(v)
            except (TypeError, ValueError):
                continue
        self.publicaciones_redes = [dict(r) for r in (data.get("publicaciones_redes") or [])]
        self.admin_accesos = [dict(r) for r in (data.get("admin_accesos") or [])]
        ag = data.get("agente_fb") or {}
        self.agente_fb = {"borradores": [dict(b) for b in (ag.get("borradores") or [])], "corridas": [dict(c) for c in (ag.get("corridas") or [])]}
        self.biblioteca_marca = [dict(x) for x in (data.get("biblioteca_marca") or [])]
        self.musica_marca = [dict(x) for x in (data.get("musica_marca") or [])]
        self.servicios_extra = {k: dict(v) for k, v in (data.get("servicios_extra") or {}).items()}
        self.servicios_extra_version = int(data.get("servicios_extra_version") or 1)
        self.cargo_servicio_textos = dict(data.get("cargo_servicio_textos") or {})
        self.sugerencias_servicios = [dict(r) for r in (data.get("sugerencias_servicios") or [])]
        self.jugadores_circuito = {
            k: dict(v) for k, v in (data.get("jugadores_circuito") or {}).items()
        }
        self.ranking_snapshot = dict(data.get("ranking_snapshot") or {})
        self.recargas_qr = [dict(r) for r in data.get("recargas_qr", [])]
        self.cuentas_cobro = {
            k: dict(v) for k, v in (data.get("cuentas_cobro") or {}).items()}
        self.lotes_liquidacion = [dict(l) for l in (data.get("lotes_liquidacion") or [])]
        self.cupones = {
            k: dict(v) for k, v in (data.get("cupones") or {}).items()
        }
        self.referidos = {
            k: dict(v) for k, v in (data.get("referidos") or {}).items()}
        self.referidos_codigos = dict(data.get("referidos_codigos") or {})
        self.correos_eventos = [dict(e) for e in (data.get("correos_eventos") or [])]
        self.correos = [dict(c) for c in (data.get("correos") or [])]

    # --- normalización a TABLAS SQL (fase 1: saldos/pagos/vistas/reclamos) ----
    # Estas colecciones (plata + impacto + reclamos) migran a tablas propias en
    # Supabase (ver db/pg.py). Los mapeos van/vienen como filas simples y son
    # PUROS (testables sin BD). Las fechas se manejan como ISO (str), igual que
    # en el snapshot, para reusar los mismos parsers (`_pago_from`, etc.).
    def saldos_rows(self) -> list[tuple]:
        return [(k, int(v)) for k, v in self.saldos.items()]

    def cargar_saldos_rows(self, rows) -> None:
        self.saldos = {r[0]: int(r[1]) for r in rows}

    def pagos_rows(self) -> list[dict]:
        return [como_dict(p) for p in self.pagos]

    def cargar_pagos_rows(self, rows) -> None:
        """Mezcla las filas de `growth_pagos` con lo cargado del snapshot.

        La tabla solo guarda 10 columnas (id, tipo, monto, moneda, estado,
        dueño, charge, email, concepto, fecha); el snapshot guarda el pago
        COMPLETO (liquidado, medio, comisión congelada, cargo por servicio,
        pasarela real, cargo_id…). Antes la tabla REEMPLAZABA a los pagos del
        snapshot en cada arranque y todo eso se perdía (una liquidación ya
        pagada volvía a "por pagar", bug real de PRD, 2-oct-2026). Ahora el
        pago del snapshot manda (se escribe en el mismo guardado que la tabla)
        y la tabla solo AGREGA los pagos que el snapshot no tenga."""
        por_id = {p.id: p for p in self.pagos}
        for r in rows:
            p = _pago_from(r)
            if p.id not in por_id:
                por_id[p.id] = p
        self.pagos = sorted(por_id.values(), key=lambda p: p.id)
        if self.pagos:  # mantiene el contador de ids coherente
            self._ids["pago"] = max(
                self._ids.get("pago", 0), max(p.id for p in self.pagos))

    def vistas_rows(self) -> list[tuple]:
        out: list[tuple] = []
        for id_, dias in self.vistas.items():
            for dia, n in dias.items():
                out.append((id_, dia, int(n)))
        return out

    def cargar_vistas_rows(self, rows) -> None:
        v: dict[str, dict[str, int]] = {}
        for id_, dia, n in rows:
            v.setdefault(id_, {})[str(dia)] = int(n)
        self.vistas = v

    def reclamos_rows(self) -> list[dict]:
        return [como_dict(r) for r in self.reclamos]

    def cargar_reclamos_rows(self, rows) -> None:
        """Igual que los pagos: `growth_reclamos` no tiene todas las columnas
        (evidencia, nota del reclamante, marcas del OTP…); el reclamo del
        snapshot manda y la tabla solo agrega los que falten."""
        por_id = {r.id: r for r in self.reclamos}
        for row in rows:
            r = _reclamo_from(row)
            if r.id not in por_id:
                por_id[r.id] = r
        self.reclamos = sorted(por_id.values(), key=lambda r: r.id)
        if self.reclamos:
            self._ids["reclamo"] = max(
                self._ids.get("reclamo", 0), max(r.id for r in self.reclamos))


# Singleton (en producción: repos contra Supabase).
stores = Stores()


def seed_verificadores() -> None:
    """Carga verificadores de ejemplo si no hay (para demo/tests)."""
    if stores.verificadores:
        return
    ejemplos = [
        ("Ana Quispe", "lima_norte", "dedicado"),
        ("Luis Rojas", "lima_sur", "por_encargo"),
        ("Marta Díaz", "lima_este", "por_encargo"),
        ("Jorge León", "lima_moderna", "dedicado"),
        ("Rosa Mamani", "callao", "por_encargo"),
    ]
    for nombre, zona, tipo in ejemplos:
        stores.verificadores.append(Verificador(
            id=stores.next_id("verificador"), nombre=nombre, zona=zona, tipo=tipo))


def como_dict(obj) -> dict:
    """Serializa dataclasses con fechas a ISO."""
    d = asdict(obj)
    for k, v in d.items():
        if isinstance(v, datetime):
            d[k] = v.isoformat()
    return d


def _dt(s):
    return datetime.fromisoformat(s) if s else None


def _mov_from(d: dict) -> PuntosMovimiento:
    return PuntosMovimiento(
        id=d["id"], usuario_id=d["usuario_id"], accion=d["accion"],
        puntos=d["puntos"], estado=d["estado"], ref_tipo=d.get("ref_tipo"),
        ref_id=d.get("ref_id"), creado_en=_dt(d["creado_en"]),
        liberado_en=_dt(d.get("liberado_en")))


def _canje_from(d: dict) -> PremioCanje:
    return PremioCanje(
        id=d["id"], usuario_id=d["usuario_id"], puntos_usados=d["puntos_usados"],
        tipo_premio=d["tipo_premio"], vale_id=d["vale_id"],
        fuente_financiamiento=d["fuente_financiamiento"], estado=d["estado"],
        valor_soles=d["valor_soles"], creado_en=_dt(d["creado_en"]))


def _sol_from(d: dict) -> SolicitudCancha:
    return SolicitudCancha(
        id=d["id"], usuario_id=d["usuario_id"],
        nombre_cancha_libre=d["nombre_cancha_libre"],
        direccion_texto=d["direccion_texto"], lat=d.get("lat"), lng=d.get("lng"),
        distrito=d["distrito"], zona=d["zona"], estado=d["estado"],
        cancha_id=d.get("cancha_id"), creado_en=_dt(d["creado_en"]))


def _conf_from(d: dict) -> ConfirmacionPropiedad:
    return ConfirmacionPropiedad(
        id=d["id"], cancha_id=d["cancha_id"], solicitante_id=d["solicitante_id"],
        metodo=d["metodo"], estado=d["estado"],
        telefono_enmascarado=d.get("telefono_enmascarado"),
        creado_en=_dt(d["creado_en"]), decidido_en=_dt(d.get("decidido_en")),
        nota=d.get("nota"))


def _reclamo_from(d: dict) -> ReclamoPropiedad:
    return ReclamoPropiedad(
        id=d["id"], cancha_id=d["cancha_id"], solicitante_id=d["solicitante_id"],
        nombre_local=d["nombre_local"], codigo=d["codigo"], estado=d["estado"],
        creado_en=_dt(d["creado_en"]), telefono_contacto=d.get("telefono_contacto"),
        dni=d.get("dni"), nombre_titular=d.get("nombre_titular"),
        ruc=d.get("ruc"), razon_social=d.get("razon_social"),
        relacion=d.get("relacion"),
        lat=d.get("lat"), lng=d.get("lng"),
        solicitante_lat=d.get("solicitante_lat"),
        solicitante_lng=d.get("solicitante_lng"),
        decidido_en=_dt(d.get("decidido_en")),
        validado_en=_dt(d.get("validado_en")), validador=d.get("validador"),
        nota=d.get("nota"), solicitante_nombre=d.get("solicitante_nombre", ""),
        foto_evidencia_url=d.get("foto_evidencia_url", ""),
        nota_reclamante=d.get("nota_reclamante", ""))


def _conv_from(d: dict) -> Convocatoria:
    return Convocatoria(
        id=d["id"], club_id=d["club_id"], titulo=d["titulo"],
        deporte=d["deporte"], cupos=d["cupos"], estado=d["estado"],
        creado_en=_dt(d["creado_en"]), categoria=d.get("categoria"),
        fecha_partido=d.get("fecha_partido"), apertura=_dt(d.get("apertura")),
        cierre=_dt(d.get("cierre")), modo_asignacion=d.get("modo_asignacion"),
        semilla=d.get("semilla"), creado_por=d.get("creado_por", ""),
        cerrado_en=_dt(d.get("cerrado_en")))


def _reto_from(d: dict) -> Reto:
    return Reto(
        id=d["id"], retador_email=d["retador_email"],
        retador_nombre=d.get("retador_nombre", ""),
        retado_email=d["retado_email"], retado_nombre=d.get("retado_nombre", ""),
        deporte=d.get("deporte", ""), creado_en=_dt(d["creado_en"]),
        zona=d.get("zona", ""), estado=d.get("estado", "pendiente"),
        ganador_email=d.get("ganador_email", ""), marcador=d.get("marcador", ""),
        mensaje=d.get("mensaje", ""), jugado_en=_dt(d.get("jugado_en")),
        reportado_por=d.get("reportado_por", ""),
        reportado_en=_dt(d.get("reportado_en")),
        auto_confirmado=bool(d.get("auto_confirmado", False)),
        modalidad=d.get("modalidad", "singles"),
        retador2_email=d.get("retador2_email", ""),
        retador2_nombre=d.get("retador2_nombre", ""),
        retado2_email=d.get("retado2_email", ""),
        retado2_nombre=d.get("retado2_nombre", ""))


def _venta_from(d: dict) -> Venta:
    return Venta(
        id=d["id"], producto_id=d.get("producto_id", ""),
        producto_nombre=d.get("producto_nombre", ""),
        comprador_email=d.get("comprador_email", ""),
        comprador_nombre=d.get("comprador_nombre", ""),
        vendedor_email=d.get("vendedor_email", ""),
        vendedor_nombre=d.get("vendedor_nombre", ""),
        monto_soles=float(d.get("monto_soles", 0) or 0),
        creado_en=_dt(d["creado_en"]), estado=d.get("estado", "pagado"),
        entregado_en=_dt(d.get("entregado_en")),
        recibido_en=_dt(d.get("recibido_en")),
        auto_liberado=bool(d.get("auto_liberado", False)), moneda=d.get("moneda", ""))


def _pago_from(d: dict) -> PagoRegistro:
    return PagoRegistro(
        id=d["id"], tipo=d["tipo"], monto_centimos=int(d["monto_centimos"]),
        moneda=d.get("moneda", "PEN"), estado=d["estado"],
        creado_en=_dt(d["creado_en"]), dueno_id=d.get("dueno_id"),
        culqi_charge_id=d.get("culqi_charge_id"), email=d.get("email"),
        concepto=d.get("concepto"),
        comision_centimos=int(d.get("comision_centimos", 0)),
        liquidado=bool(d.get("liquidado", False)),
        liquidado_en=_dt(d.get("liquidado_en")),
        metodo_liquidacion=d.get("metodo_liquidacion"),
        referencia_liquidacion=d.get("referencia_liquidacion"),
        medio=d.get("medio"), promo_centimos=int(d.get("promo_centimos", 0) or 0),
        pasarela_centimos=(int(d["pasarela_centimos"]) if d.get("pasarela_centimos") is not None else None),
        pasarela_en=_dt(d.get("pasarela_en")), cargo_id=d.get("cargo_id") or None,
        cargo_servicio_centimos=int(d.get("cargo_servicio_centimos", 0) or 0),
        cargo_desglose=(list(d["cargo_desglose"]) if isinstance(d.get("cargo_desglose"), list) else None),
        cargo_ajuste_centimos=int(d.get("cargo_ajuste_centimos", 0) or 0),
        disponible_en=_dt(d.get("disponible_en")),
        modelo_cobro=str(d.get("modelo_cobro") or ""))


def _insc_from(d: dict) -> Inscripcion:
    return Inscripcion(
        id=d["id"], convocatoria_id=d["convocatoria_id"],
        socio_id=d["socio_id"], socio_nombre=d["socio_nombre"],
        estado=d["estado"], creado_en=_dt(d["creado_en"]),
        posicion=d.get("posicion"), asistio=d.get("asistio"))


def _vf_from(d: dict) -> VerificacionFisica:
    return VerificacionFisica(
        id=d["id"], cancha_id=d["cancha_id"], solicitud_id=d.get("solicitud_id"),
        motivo=d["motivo"], verificador_id=d.get("verificador_id"),
        estado=d["estado"], fotos_geo_urls=list(d.get("fotos_geo_urls") or []),
        lat_sitio=d.get("lat_sitio"), lng_sitio=d.get("lng_sitio"),
        firma_verificador=d.get("firma_verificador"),
        observaciones=d.get("observaciones"), metodo=d.get("metodo"),
        creado_en=_dt(d["creado_en"]), cerrada_en=_dt(d.get("cerrada_en")))
