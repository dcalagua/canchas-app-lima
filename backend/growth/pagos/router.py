"""Endpoints de PAGOS (Culqi) — modelo inDrive.

- POST /pagos/recarga     → el dueño recarga su saldo prepago (Yape/tarjeta).
- POST /pagos/fee-reserva → el jugador paga la comisión de Pichangol (fallback
                            saldo cero). Es ingreso de Pichangol, no acredita
                            saldo de nadie.
- GET  /pagos/saldo/{id}  → saldo del dueño (céntimos y soles).
- POST /pagos/webhook     → confirmación de Culqi (idempotente; re-consulta el
                            cargo con la sk como fuente de verdad).
- GET  /pagos/config      → llave pública + modo (test/live) para el APK.

La llave secreta vive sólo en el backend. Los POST del APK exigen X-App-Key
(igual que propiedad), salvo el webhook (lo llama Culqi, no el APK).
"""

from __future__ import annotations

import os

import html as _html
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Body
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

import config
from propiedad import admin_auth
from db.store import stores, es_liquidacion_torneo

from . import culqi
from . import libelula
from . import payphone  # noqa: F401 — los cobros en USD pasan por la fachada `pasarela_ec`
from . import pasarela_ec
from . import pozos
from . import cuentas_cobro as _cc
from . import tarifas_pasarela as _tp
from . import cargo_servicio as _cs
from . import modelo_negocio as _mn
from . import stock_productos as _stock
from config import MARCA  # noqa: E402 — nombre y dominio de marca (un solo lugar)

router = APIRouter(prefix="/pagos", tags=["pagos"])


def _require_app_key(x_app_key: str | None = Header(default=None)) -> None:
    """Sólo el APK oficial (X-App-Key) puede iniciar cobros. Si APP_API_KEY no
    está configurada, no se exige (despliegue gradual)."""
    if not config.APP_API_KEY:
        return
    if x_app_key != config.APP_API_KEY:
        raise HTTPException(status_code=401, detail="app_key_invalida")


_APP = [Depends(_require_app_key)]


def _require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    """Auth de operador (torre de control) para marcar liquidaciones pagadas y
    ver las pendientes. Sin token configurado → fail-closed (503)."""
    if not config.ADMIN_PANEL_TOKEN:
        raise HTTPException(status_code=503, detail="admin_no_configurado")
    # Acepta el token clásico O una sesión firmada del login usuario+contraseña.
    if not admin_auth.token_admin_valido(x_admin_token):
        raise HTTPException(status_code=401, detail="token_invalido")


_ADMIN = [Depends(_require_admin)]


# ── AUTH POR USUARIO (endurecimiento PROD) ──────────────────────────────────
# La billetera está keyeada por CORREO: con solo la X-App-Key (que viaja en el
# APK) alguien podría consultar el saldo/movimientos de OTRO usuario o resetear
# su billetera. Con `PAGOS_AUTH_USUARIO=1` (env), esos endpoints exigen además
# el ID TOKEN de Google del usuario (header `X-User-Token`): se verifica contra
# Google (tokeninfo) y el correo del token debe COINCIDIR con el consultado.
# Apagado por defecto (piloto / APKs viejos); en PROD se prende.

# Caché token→(email, expira): un token de Google dura ~1 h; así no se llama a
# Google en cada request.
_tokens_cache: dict[str, tuple[str, datetime]] = {}


def _email_de_token(token: str) -> str | None:
    """Email verificado del ID token de Google, o None si es inválido. Usa
    tokeninfo (sin dependencias de crypto) + caché en memoria."""
    ahora = datetime.now(timezone.utc)
    en_cache = _tokens_cache.get(token)
    if en_cache is not None and en_cache[1] > ahora:
        return en_cache[0]
    import json as _json
    import urllib.parse as _up
    import urllib.request as _ur
    try:
        q = _up.urlencode({"id_token": token})
        with _ur.urlopen(  # noqa: S310
                f"https://oauth2.googleapis.com/tokeninfo?{q}",
                timeout=8) as resp:
            info = _json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
    email = (info.get("email") or "").strip().lower()
    if not email or str(info.get("email_verified")).lower() not in (
            "true", "1"):
        return None
    # Si se configuraron los client ids permitidos, exige que el token sea
    # de NUESTRA app (audiencia), no de cualquier app con login de Google.
    permitidos = [a.strip() for a in
                  (config.GOOGLE_OAUTH_CLIENT_IDS or "").split(",")
                  if a.strip()]
    if permitidos and info.get("aud") not in permitidos:
        return None
    try:
        exp = datetime.fromtimestamp(int(info.get("exp", 0)), tz=timezone.utc)
    except (TypeError, ValueError):
        exp = ahora + timedelta(minutes=10)
    # Poda simple del caché para que no crezca sin límite.
    if len(_tokens_cache) > 500:
        _tokens_cache.clear()
    _tokens_cache[token] = (email, min(exp, ahora + timedelta(hours=1)))
    return email


def _require_usuario(dueno_id: str, x_user_token: str | None) -> None:
    """Con PAGOS_AUTH_USUARIO=1: el token debe ser válido y SU correo debe ser
    el consultado. Apagado (default): no exige nada (rollout gradual)."""
    if (config.PAGOS_AUTH_USUARIO or "").strip() not in ("1", "true", "on"):
        return
    email = _email_de_token((x_user_token or "").strip()) \
        if (x_user_token or "").strip() else None
    if email is None or email != dueno_id.strip().lower():
        raise HTTPException(status_code=403, detail="usuario_no_autorizado")


def _soles_a_centimos(soles: float) -> int:
    return int(round(float(soles) * 100))


_MONEDA_ISO = {"S/": "PEN", "S/.": "PEN", "PEN": "PEN", "$": "USD", "USD": "USD",
               "BS": "BOB", "BS.": "BOB", "BOB": "BOB"}
_MONEDA_SIMBOLO = {"PEN": "S/", "USD": "$", "BOB": "Bs"}


def moneda_iso(moneda: str | None) -> str:
    """Normaliza símbolo o ISO a ISO ('S/' → PEN, '$' → USD, 'Bs' → BOB).
    Vacío/desconocido → PEN (los APKs viejos no mandan moneda)."""
    return _MONEDA_ISO.get((moneda or "").strip().upper(), "PEN")


def moneda_simbolo(moneda: str | None) -> str:
    return _MONEDA_SIMBOLO.get(moneda_iso(moneda), "S/")


def comision_centimos(monto_soles: float, moneda: str = "PEN") -> int:
    """Comisión de Pichangol por una reserva: COMISION_PORC % con MÍNIMO POR
    MONEDA (`config.comision_min`). [monto_soles] va en la unidad mayor de
    [moneda] (el nombre es histórico). Devuelve céntimos/centavos."""
    bruto = float(monto_soles) * config.COMISION_PORC / 100.0
    con_min = max(bruto, config.comision_min(moneda_iso(moneda)))
    return int(round(con_min * 100))


def comision_saldo_centimos(monto_soles: float, moneda: str = "PEN") -> int:
    """Comisión cuando se cobra del SALDO prepago del dueño (billetera-first).
    Configurable desde la torre de control (cfg `comision_saldo_pct` y
    `comision_saldo_min_soles`) — puede ser MENOR que la estándar, como
    incentivo por mantener saldo. Sin configurar → usa la comisión estándar.
    El mínimo de la torre está en SOLES y sólo aplica a PEN; en las otras
    monedas rige el mínimo por moneda de `config` (el % de la torre sí).

    OJO: `stores.cfg()` devuelve "0" para claves ausentes, así que aquí se lee
    `stores.config` directo — ausente ≠ 0% (0% sí es configurable a propósito)."""
    iso = moneda_iso(moneda)
    try:
        pct = float(stores.config.get("comision_saldo_pct"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return comision_centimos(monto_soles, iso)
    if pct < 0:
        return comision_centimos(monto_soles, iso)
    if iso == "PEN":
        try:
            min_s = max(0.0, float(stores.config.get("comision_saldo_min_soles", 0)))
        except (TypeError, ValueError):
            min_s = 0.0
    else:
        min_s = config.comision_min(iso)
    return int(round(max(float(monto_soles) * pct / 100.0, min_s) * 100))


class RecargaReq(BaseModel):
    token: str                 # source_id de Culqi (tkn_...) generado en el APK
    dueno_id: str              # a quién se le acredita el saldo (correo del dueño)
    email: str                 # correo del pagador (lo exige Culqi)
    monto_soles: float
    # Datos del pagador para el antifraude de Culqi (lo que el APK sepa: nombre
    # de Google / verificado, celular del perfil, país). Vacíos = se completa
    # con la ficha ya conocida del correo o con el propio correo.
    nombre: str = ""
    apellido: str = ""
    telefono: str = ""
    direccion: str = ""
    ciudad: str = ""
    pais: str = ""


class FeeReq(BaseModel):
    token: str
    email: str
    monto_soles: float         # la comisión a cobrar (la calcula el APK o aquí)
    concepto: str = f"Fee de reserva {MARCA}"
    reserva_id: str | None = None
    # Datos del pagador para el antifraude de Culqi (lo que el APK sepa: nombre
    # de Google / verificado, celular del perfil, país). Vacíos = se completa
    # con la ficha ya conocida del correo o con el propio correo.
    nombre: str = ""
    apellido: str = ""
    telefono: str = ""
    direccion: str = ""
    ciudad: str = ""
    pais: str = ""


class CobroReq(BaseModel):
    token: str                 # tkn_ (tarjeta nueva) o crd_ (tarjeta guardada)
    email: str
    monto_soles: float
    concepto: str = f"Pago {MARCA}"
    tipo: str = "cobro"        # reserva | academia | cobro
    # Datos del pagador para el antifraude de Culqi (lo que el APK sepa: nombre
    # de Google / verificado, celular del perfil, país). Vacíos = se completa
    # con la ficha ya conocida del correo o con el propio correo.
    nombre: str = ""
    apellido: str = ""
    telefono: str = ""
    direccion: str = ""
    ciudad: str = ""
    pais: str = ""


def _cargo_kw(req) -> dict:
    """kwargs de `registrar_pago` con el CARGO POR SERVICIO que trae la
    request (0 si el cliente no lo mandó)."""
    c = max(int(getattr(req, "cargo_servicio_centimos", 0) or 0), 0)
    d = getattr(req, "cargo_desglose", None) or []
    return {"cargo_servicio_centimos": c,
            "cargo_desglose": ([dict(x) for x in d if isinstance(x, dict)][:8] if c else None),
            "cargo_ajuste_centimos": max(int(getattr(req, "cargo_ajuste_centimos", 0) or 0), 0) if c else 0}


def _cliente_de(email: str, req=None) -> dict:
    """Ficha del pagador para `culqi.crear_cargo(cliente=)`: lo que trae la
    request (nombre, apellido, telefono, direccion, ciudad, pais) se recuerda
    en `stores.clientes_pago` y se completa con lo ya conocido del correo."""
    campos = {k: getattr(req, k, "") for k in stores.CAMPOS_CLIENTE} if req is not None else {}
    return stores.cliente_de(email, **campos)


class ComisionReservaReq(BaseModel):
    dueno_id: str              # correo del dueño de la cancha (de cuyo saldo sale)
    monto_soles: float         # precio de la reserva (base para calcular comisión)
    reserva_id: str            # id de la reserva (idempotencia: no cobrar 2 veces)
    concepto: str | None = None
    moneda: str = "PEN"        # ISO o símbolo de la cancha (PEN | USD | BOB); vacío = PEN


class LiquidacionOnlineReq(BaseModel):
    dueno_id: str              # dueño a quien Pichangol le debe el neto
    monto_soles: float         # precio BRUTO que pagó el jugador online
    reserva_id: str            # idempotencia
    concepto: str | None = None
    # MEDIO con el que pagó el jugador (yape | tarjeta | sena): trazabilidad
    # para el estado de cuenta del dueño. Vacío = no informado (APKs viejos).
    medio: str = ""
    # Medio con el que se COBRÓ en la pasarela (yape | tarjeta) aunque `medio`
    # diga "sena": el modelo 2 descuenta al dueño la pasarela de ESE medio.
    # Vacío = se toma de `medio` o del cobro ligado; si no, tarjeta (APK viejo,
    # que también cotizó con tarjeta).
    medio_pago: str = ""
    moneda: str = "PEN"        # moneda de la cancha (decide el mínimo de comisión)
    # Cargo de Culqi (`chr_…`) con el que pagó el jugador: liga la liquidación
    # con la comisión REAL de la pasarela (sincerada después). Vacío = APK viejo.
    charge_id: str = ""
    # CARGO POR SERVICIO que pagó el cliente además del precio (27-sep-2026,
    # `pagos/cargo_servicio.py`): céntimos, desglose congelado y ajuste de la
    # red de seguridad. 0/vacío = APK/web sin cargo (o línea apagada).
    cargo_servicio_centimos: int = 0
    cargo_desglose: list = []
    cargo_ajuste_centimos: int = 0


class VentaProductoReq(BaseModel):
    vendedor_id: str           # vendedor (dueño/academia) a quien se le debe el neto
    monto_soles: float         # precio BRUTO que pagó el comprador (Culqi)
    venta_id: str              # idempotencia (id de la venta/producto+comprador)
    concepto: str | None = None
    charge_id: str = ""        # cargo de Culqi (si venta_id no es ya el chr_)
    # Datos de la ORDEN (escrow) — para "marcar entregado/recibido".
    producto_id: str = ""
    producto_nombre: str = ""
    comprador_email: str = ""
    comprador_nombre: str = ""
    vendedor_nombre: str = ""
    moneda: str = "PEN"        # moneda del producto (mínimo de comisión por moneda)
    # Unidad apartada antes de cobrar (`POST /pagos/venta/apartar`): al
    # registrar la venta queda `vendido` (no vuelve al stock). Vacío = APK viejo.
    apartado_id: str = ""


class MarcarLiquidacionReq(BaseModel):
    metodo: str | None = None       # yape | transferencia | efectivo
    referencia: str | None = None   # nº de operación / nota


class CuentaCobroReq(BaseModel):
    email: str
    pais: str = "PE"
    tipo: str = ""            # yape | plin | banco
    banco: str = ""           # código del catálogo (`cuentas_cobro.BANCOS`)
    tipo_cuenta: str = ""     # ahorros | corriente
    numero: str = ""          # celular (Yape/Plin) o n.º de cuenta
    cci: str = ""             # Perú, 20 dígitos (otro banco distinto de BCP)
    titular: str = ""
    doc_tipo: str = ""        # DNI | CE | RUC | CI | NIT | CEDULA | PASAPORTE
    doc_numero: str = ""


class LotePrepararReq(BaseModel):
    moneda: str = "PEN"
    umbral_soles: float = 0   # neto mínimo acumulado por dueño para incluirlo


class LotePagadoReq(BaseModel):
    referencia: str = ""      # n.º de planilla / operación del banco
    incluir_manuales: bool = False  # también marcar los de Yape/Plin/otro país


class ConfigBcpReq(BaseModel):
    cuenta: str = ""          # cuenta de CARGO de EBIM en el BCP
    tipo: str = "C"           # C corriente · A ahorros · M maestra


class MetodoReq(BaseModel):
    token: str                 # token temporal (tkn_) de tokenizar la tarjeta
    user_id: str               # a quién pertenece (correo del jugador)
    email: str
    nombre: str = ""
    apellido: str = ""
    telefono: str = ""


@router.get("/config")
def get_config() -> dict:
    """Datos públicos para el APK (nunca la llave secreta)."""
    return {
        "disponible": culqi.disponible(),
        "modo": culqi.modo(),                 # test | live | off
        "public_key": config.CULQI_PUBLIC_KEY,
        "comision_porc": config.COMISION_PORC,
        "comision_min_soles": config.COMISION_MIN_SOLES,
    }


@router.get("/checkout", response_class=HTMLResponse)
def get_checkout(amount: int, email: str, title: str = MARCA,
                 desc: str = "Pago") -> HTMLResponse:
    """Sirve la página de Culqi Checkout (culqi.js v4) desde el propio backend,
    con la llave PÚBLICA inyectada del lado servidor. El APK la abre en un
    WebView; al generarse el token, la página redirige a un esquema propio
    `pichangol://culqi?...` que el APK intercepta (no expone el token en red)."""
    pk = config.CULQI_PUBLIC_KEY or ""
    amount = max(int(amount), 100)  # mínimo S/ 1.00
    title_s = _html.escape(title)[:40]
    desc_s = _html.escape(desc)[:80]
    email_s = _html.escape(email)[:120]
    page = f"""<!doctype html><html lang="es"><head>
<meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Pago {MARCA}</title>
<style>
 html,body{{margin:0;height:100%;background:#F4F6F1;font-family:system-ui,Segoe UI,Roboto,sans-serif;color:#14463A}}
 .c{{display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;gap:14px;padding:20px;text-align:center}}
 .b{{background:#14463A;color:#AEEA94;border:none;padding:14px 22px;border-radius:14px;font-size:16px;font-weight:700}}
 .m{{color:#7C8A80;font-size:14px}}
</style></head><body>
<div class="c">
  <div id="msg" class="m">Cargando pago seguro…</div>
  <button class="b" id="pay" style="display:none" onclick="abrir()">Pagar</button>
</div>
<script src="https://checkout.culqi.com/js/v4"></script>
<script>
  function volver(qs){{ window.location.href = "pichangol://culqi?" + qs; }}
  try {{ Culqi.publicKey = "{pk}"; }} catch(e) {{}}
  function config(){{
    Culqi.settings({{ title: "{title_s}", currency: "PEN", amount: {amount}, description: "{desc_s}" }});
    Culqi.options({{
      lang: "es",
      installments: false,
      paymentMethods: {{ tarjeta: true, yape: true, bancaMovil: false, agente: false, billetera: false, cuotealo: false }},
      style: {{ buttonBackground: "#14463A", menuColor: "#14463A", buttonText: "Pagar" }}
    }});
  }}
  window.culqi = function(){{
    if (Culqi.token && Culqi.token.id) {{
      volver("status=ok&token=" + encodeURIComponent(Culqi.token.id));
    }} else if (Culqi.error) {{
      volver("status=error&msg=" + encodeURIComponent(Culqi.error.user_message || "error"));
    }}
  }};
  function abrir(){{ try {{ config(); Culqi.open(); }} catch(e) {{ volver("status=error&msg=" + encodeURIComponent(String(e))); }} }}
  // Autoabre; si Culqi aún no cargó, muestra el botón para reintentar.
  var t = setInterval(function(){{
    if (window.Culqi) {{ clearInterval(t); document.getElementById('msg').textContent = 'Elige tu método de pago'; document.getElementById('pay').style.display='block'; abrir(); }}
  }}, 300);
  setTimeout(function(){{ if(!window.Culqi){{ document.getElementById('msg').textContent='No se pudo cargar el pago. Revisa tu conexión.'; }} }}, 8000);
</script>
</body></html>"""
    # No cachear (la página lleva parámetros del cobro).
    return HTMLResponse(content=page, headers={"Cache-Control": "no-store"})


# ── LIBÉLULA (Bolivia): registrar deuda → pagar en la pasarela → callback ─────
class DeudaBoReq(BaseModel):
    email: str
    monto_bs: float
    concepto: str = f"Pago {MARCA}"
    nombre: str = ""
    apellido: str = ""
    tipo: str = ""       # reserva | sena | matricula | producto | pro | recarga
    ref: str = ""        # id de la reserva/matrícula/… (trazabilidad)
    dueno_id: str = ""   # a quién se liquidará (opcional)


def _ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("/bo/config", dependencies=_APP)
def get_bo_config() -> dict:
    """¿Está activa la pasarela de Bolivia? (el APK decide si puede cobrar)."""
    return {"disponible": libelula.disponible(), "moneda": "BOB"}


@router.post("/bo/deuda", dependencies=_APP)
def post_bo_deuda(req: DeudaBoReq) -> dict:
    """Registra una deuda en Libélula y devuelve la URL de la pasarela donde el
    APK (WebView) manda a pagar. Guarda la deuda como PENDIENTE."""
    if not libelula.disponible():
        return {"ok": False, "error": "no_configurado"}
    email = (req.email or "").strip().lower()
    if not email:
        return {"ok": False, "error": "correo_requerido"}
    base = (config.PUBLIC_BASE_URL or "").rstrip("/")
    return registrar_deuda_bo(
        email=email, monto_bs=req.monto_bs, concepto=req.concepto, nombre=req.nombre,
        apellido=req.apellido, tipo=req.tipo, ref=req.ref, dueno_id=req.dueno_id,
        retorno=(f"{base}/pagos/bo/retorno?id={{ident}}" if base else ""), base=base)


def registrar_deuda_bo(*, email: str, monto_bs: float, concepto: str, tipo: str = "", ref: str = "",
                       dueno_id: str = "", nombre: str = "", apellido: str = "", retorno: str = "",
                       base: str = "", orden_web: str = "") -> dict:
    """Núcleo de `POST /pagos/bo/deuda` (APK) que también usa el COBRO WEB en
    bolivianos (`web/pago_hospedado.py`): registra la deuda en Libélula y la
    guarda PENDIENTE en `stores.libelula_deudas`. `retorno` admite `{ident}`
    (lo reemplaza por el identificador). `orden_web` liga la deuda con la
    orden web: al pagarse, `_marcar_pagada` ejecuta la acción de esa orden."""
    email = (email or "").strip().lower()
    ident = uuid.uuid4().hex
    base = (base or config.PUBLIC_BASE_URL or "").rstrip("/")
    callback = f"{base}/pagos/bo/callback" if base else ""
    url_ret = (retorno or "").replace("{ident}", ident)
    r = libelula.registrar_deuda(
        identificador=ident, email=email, monto_bs=monto_bs,
        concepto=concepto, callback_url=callback, url_retorno=url_ret,
        nombre=nombre, apellido=apellido)
    if not r.get("ok"):
        return r
    stores.libelula_deudas[ident] = {
        "identificador": ident,
        "id_transaccion": r.get("id_transaccion"),
        "email": email,
        "monto_bs": round(float(monto_bs), 2),
        "concepto": concepto,
        "tipo": tipo,
        "ref": ref,
        "dueno_id": (dueno_id or "").strip().lower(),
        "pagado": False,
        "fecha_pago": None,
        "creado_en": _ahora_iso(),
        "orden_web": orden_web or "",
    }
    return {
        "ok": True,
        "identificador": ident,
        "url_pasarela": r.get("url_pasarela"),
        "qr_url": r.get("qr_url"),
        "retorno": url_ret,
    }


def _al_pagar_orden_web(d: dict) -> None:
    """Pago APROBADO por la pasarela (PayPhone confirmado / Libélula pagada)
    de una ORDEN WEB (`web/pago_hospedado.py`): ejecuta su acción (confirmar
    la reserva…) una sola vez. Llega por cualquier camino: retorno del
    navegador, callback de Libélula, sondeo de la página o el barrido."""
    orden = str(d.get("orden_web") or "")
    if not orden:
        return
    try:
        from web import pago_hospedado
        pago_hospedado.al_pagar(orden)
    except Exception as ex:  # noqa: BLE001 — el barrido lo reintenta
        print(f"[pago-web] {orden} no se pudo finalizar al pagar: {ex}", flush=True)


def _marcar_pagada(ident: str) -> dict | None:
    """Marca una deuda como pagada (idempotente). Si es una RECARGA de saldo,
    acredita al dueño (una sola vez, guardado por el flag `pagado`)."""
    d = stores.libelula_deudas.get(ident)
    if not d:
        return None
    if not d.get("pagado"):
        d["pagado"] = True
        d["fecha_pago"] = _ahora_iso()
        # Recarga de billetera: el saldo lo acredita el BACKEND (no el APK) al
        # confirmarse el pago. Bolivianos en Bs (moneda BOB).
        if d.get("tipo") == "recarga" and d.get("dueno_id"):
            centimos = int(round(float(d.get("monto_bs") or 0) * 100))
            if centimos > 0:
                stores.acreditar(d["dueno_id"], centimos)
                stores.registrar_pago(
                    tipo="recarga", monto_centimos=centimos, moneda="BOB",
                    estado="aprobado", dueno_id=d["dueno_id"],
                    email=d.get("email", ""), concepto="Recarga (Libélula)")
                # PROMO bono de recarga (los umbrales aplican en Bs).
                _aplicar_bono_recarga(
                    d["dueno_id"], centimos / 100.0, f"lib_{ident}")
        _al_pagar_orden_web(d)
    return d


@router.api_route("/bo/callback", methods=["GET", "POST"])
def bo_callback(transaction_id: str = "") -> dict:
    """PAGO EXITOSO de Libélula (GET con ?transaction_id=<id_transaccion>). Antes
    de marcar pagado se VERIFICA con Libélula (consultar por identificador), para
    que un GET falso no confirme un pago. Público (lo llama Libélula)."""
    tx = (transaction_id or "").strip()
    if not tx:
        return {"ok": False}
    ident = None
    for k, d in stores.libelula_deudas.items():
        if str(d.get("id_transaccion")) == tx:
            ident = k
            break
    if not ident:
        return {"ok": False}
    est = libelula.consultar_por_identificador(ident)
    if est.get("ok") and est.get("pagado"):
        _marcar_pagada(ident)
        # Llega por GET (lo llama Libélula): el middleware no persiste, y un
        # saldo/reserva acreditado solo en memoria se perdería en un redeploy.
        _persistir_ahora()
        return {"ok": True}
    return {"ok": False}


@router.get("/bo/deuda/{identificador}", dependencies=_APP)
def get_bo_deuda(identificador: str) -> dict:
    """Estado de una deuda (el APK consulta si ya se pagó). Si sigue pendiente
    localmente, RECONCILIA con Libélula (por si el callback no llegó)."""
    d = stores.libelula_deudas.get(identificador)
    if not d:
        return {"ok": False, "error": "no_encontrada"}
    if not d.get("pagado"):
        est = libelula.consultar_por_identificador(identificador)
        if est.get("ok") and est.get("pagado"):
            _marcar_pagada(identificador)
            _persistir_ahora()  # GET: el middleware no guarda
    return {"ok": True, "pagado": bool(d.get("pagado")),
            "monto_bs": d.get("monto_bs"), "concepto": d.get("concepto")}


@router.get("/bo/retorno", response_class=HTMLResponse)
def bo_retorno(id: str = "") -> HTMLResponse:
    """Página a la que Libélula devuelve al cliente tras pagar. El WebView del
    APK la detecta y cierra confirmando; si abrió en el navegador, muestra un
    mensaje claro para volver a la app."""
    page = ("<!doctype html><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Pago {MARCA}</title>"
            "<div style='font-family:system-ui;text-align:center;padding:44px;color:#14463A'>"
            "<h2>¡Pago recibido! ✅</h2>"
            f"<p>Ya puedes volver a {MARCA}.</p></div>")
    return HTMLResponse(content=page, headers={"Cache-Control": "no-store"})


# ── PAYPHONE (Ecuador): preparar → pagar en la página hospedada → CONFIRMAR ──
# El cobro NO existe hasta que PayPhone lo confirma (Confirm es la única fuente
# de verdad) y si no se confirma en 5 minutos PayPhone lo revierte solo. Por eso
# el retorno confirma al instante y el APK, además, manda el transaction_id al
# consultar el estado (doble vía, idempotente).
class PagoEcReq(BaseModel):
    email: str
    monto_usd: float
    concepto: str = f"Pago {MARCA}"
    nombre: str = ""
    telefono: str = ""
    documento: str = ""
    tipo: str = ""       # reserva | sena | matricula | producto | pro | recarga
    ref: str = ""        # id de la reserva/matrícula/… (trazabilidad)
    dueno_id: str = ""   # a quién se liquidará / acredita (recarga)


@router.get("/ec/config", dependencies=_APP)
def get_ec_config() -> dict:
    """¿Está activa la pasarela de Ecuador? (el APK decide si puede cobrar)."""
    return {"disponible": pasarela_ec.disponible(), "moneda": "USD"}


@router.post("/ec/pago", dependencies=_APP)
def post_ec_pago(req: PagoEcReq) -> dict:
    """Prepara el pago en PayPhone y devuelve las URLs hospedadas donde el APK
    (WebView) manda a pagar. Guarda el pago como PENDIENTE."""
    if not pasarela_ec.disponible():
        return {"ok": False, "error": "no_configurado"}
    email = (req.email or "").strip().lower()
    if not email:
        return {"ok": False, "error": "correo_requerido"}
    monto = round(float(req.monto_usd), 2)
    if monto <= 0:
        return {"ok": False, "error": "monto_invalido"}
    base = (config.PUBLIC_BASE_URL or "").rstrip("/")
    if not base:
        return {"ok": False, "error": "sin_base_url"}
    return preparar_pago_ec(
        email=email, monto_usd=monto, concepto=req.concepto, tipo=req.tipo, ref=req.ref,
        dueno_id=req.dueno_id, telefono=req.telefono, documento=req.documento,
        response_url=f"{base}/pagos/ec/retorno", cancel_url=f"{base}/pagos/ec/cancelado", base=base)


def preparar_pago_ec(*, email: str, monto_usd: float, concepto: str, response_url: str, cancel_url: str,
                     base: str, tipo: str = "", ref: str = "", dueno_id: str = "", telefono: str = "",
                     documento: str = "", orden_web: str = "") -> dict:
    """Núcleo de `POST /pagos/ec/pago` (APK) que también usa el COBRO WEB en
    dólares (`web/pago_hospedado.py`, con su propio `response_url`): prepara
    en PayPhone y guarda el pago PENDIENTE en `stores.payphone_pagos`. Se
    confirma con `_confirmar_ec` (retorno / sondeo, regla de los 5 min)."""
    email = (email or "").strip().lower()
    monto = round(float(monto_usd), 2)
    ident = uuid.uuid4().hex[:16]  # PayPhone sugiere ids cortos y únicos
    base = (base or "").rstrip("/")
    r = pasarela_ec.preparar(
        client_tx_id=ident, monto_usd=monto, concepto=concepto,
        response_url=response_url, cancel_url=cancel_url,
        email=email, telefono=telefono, documento=documento)
    if not r.get("ok"):
        return r
    stores.payphone_pagos[ident] = {
        "identificador": ident,
        "payment_id": r.get("payment_id"),
        "transaction_id": None,
        # URLs hospedadas de PayPhone: las sirve la página PUENTE (/ec/ir).
        "url_tarjeta": r.get("url_tarjeta"),
        "url_payphone": r.get("url_payphone"),
        "email": email,
        "monto_usd": monto,
        "concepto": concepto,
        "tipo": tipo,
        "ref": ref,
        "dueno_id": (dueno_id or "").strip().lower(),
        "pagado": False,
        "estado": "pendiente",
        "autorizacion": None,
        "fecha_pago": None,
        "creado_en": _ahora_iso(),
        "orden_web": orden_web or "",
    }
    return {
        "ok": True,
        "identificador": ident,
        "url_pasarela": r.get("url_tarjeta") or r.get("url_payphone"),
        "url_payphone": r.get("url_payphone"),
        # El APK abre ESTA (nuestro dominio), no la de PayPhone directo: la
        # página de PayPhone exige llegar desde un dominio autorizado.
        "url_lanzador": f"{base}/pagos/ec/ir/{ident}",
        "retorno": response_url,
    }


@router.get("/ec/ir/{identificador}", response_class=HTMLResponse)
def ec_ir(identificador: str, request: Request,
          medio: str = "tarjeta") -> HTMLResponse:
    """Página PUENTE hacia la pasarela de PayPhone, servida desde NUESTRO
    dominio. PayPhone rechaza su página de pago ("No autorizado… intenta desde
    la página de origen") si el navegador llega sin un origen autorizado; un
    WebView que abre la URL a pelo no lo tiene. Esta página está en el dominio
    registrado en la app de PayPhone (AuthDomains) y navega por JavaScript a
    la pasarela, con lo que el Referer/origen es el nuestro. Sin JS, queda el
    botón. Pública: sólo redirige a una URL que PayPhone ya emitió."""
    d = stores.payphone_pagos.get(identificador)
    import logging as _logging
    _logging.getLogger("payphone").info(
        "payphone puente id=%s host=%s referer=%s ua=%s", identificador,
        request.headers.get("host"), request.headers.get("referer", "-"),
        (request.headers.get("user-agent") or "")[:60])
    if not d or d.get("pagado"):
        return _pagina_ec("Pago no disponible",
                          f"Vuelve a {MARCA} e inicia el pago otra vez.")
    url = (d.get("url_payphone") if medio == "payphone" else None) \
        or d.get("url_tarjeta") or d.get("url_payphone") or ""
    if not url:
        return _pagina_ec("Pago no disponible",
                          f"Vuelve a {MARCA} e inicia el pago otra vez.")
    u = _html.escape(url, quote=True)
    page = ("<!doctype html><html lang=es><head><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<meta name=referrer content=origin>"
            f"<title>Pago {MARCA}</title></head>"
            "<body style='font-family:system-ui;text-align:center;padding:44px;"
            f"color:#14463A'><p>Abriendo el pago seguro de {_html.escape(pasarela_ec.nombre())}…</p>"
            f"<p><a href=\"{u}\" style='display:inline-block;margin-top:12px;"
            "padding:12px 20px;border-radius:12px;background:#AEEA94;"
            "color:#14463A;font-weight:700;text-decoration:none'>"
            "Continuar al pago</a></p>"
            f"<script>setTimeout(function(){{window.location.href={_json_str(url)};}},150);"
            "</script></body></html>")
    return HTMLResponse(content=page, headers={"Cache-Control": "no-store"})


def _json_str(s: str) -> str:
    """String JS seguro (comillas y </script> escapados)."""
    import json as _json
    return _json.dumps(s).replace("</", "<\\/")


def _persistir_ahora() -> None:
    """Guarda el estado YA. El middleware de main.py solo persiste tras
    POST/PUT/DELETE, pero los retornos de pasarela llegan por GET (es el
    navegador del cliente el que vuelve): sin esto, un saldo acreditado en el
    retorno vivía solo en memoria y se PERDÍA en el siguiente redeploy. Pasó
    el 5-sep-2026 con la primera recarga real de PayPhone ($1 → $0 tras un
    push). Fail-safe: sin DATABASE_URL no hace nada."""
    try:
        from db import pg
        if not pg.habilitado:
            return
        pg.persistir_ahora(stores)
    except Exception:  # noqa: BLE001
        pass


def _confirmar_ec(ident: str, transaction_id: str) -> dict | None:
    """Confirma con PayPhone y, si aprobó, marca pagado (idempotente). Si es
    una RECARGA, acredita el saldo al dueño una sola vez. Devuelve el pago o
    None si no existe. Persiste al instante todo cambio (llega por GET)."""
    d = stores.payphone_pagos.get(ident)
    if not d:
        return None
    if d.get("pagado"):
        return d
    tx = str(transaction_id or d.get("transaction_id") or "").strip()
    if not tx:
        return d
    try:
        return _confirmar_ec_inner(d, ident, tx)
    finally:
        _persistir_ahora()


def _confirmar_ec_inner(d: dict, ident: str, tx: str) -> dict:
    d["transaction_id"] = tx
    c = pasarela_ec.confirmar(transaction_id=tx, client_tx_id=ident)
    if not c.get("ok"):
        d["estado"] = f"error: {c.get('error', '')}"[:80]
        return d
    d["estado"] = str(c.get("estado") or "")[:40]
    d["autorizacion"] = c.get("autorizacion")
    if not c.get("aprobado"):
        return d
    # Defensa: si PayPhone reporta un monto y no cuadra, NO se da por pagado.
    mc = c.get("monto_centavos")
    if isinstance(mc, (int, float)) and int(mc) != pasarela_ec.centavos(d["monto_usd"]):
        d["estado"] = "monto_no_cuadra"
        return d
    d["pagado"] = True
    d["fecha_pago"] = _ahora_iso()
    if d.get("tipo") == "recarga" and d.get("dueno_id"):
        cts = pasarela_ec.centavos(d["monto_usd"])
        if cts > 0:
            stores.acreditar(d["dueno_id"], cts)
            stores.registrar_pago(
                tipo="recarga", monto_centimos=cts, moneda="USD",
                estado="aprobado", dueno_id=d["dueno_id"],
                email=d.get("email", ""), concepto=f"Recarga ({pasarela_ec.nombre()})")
            # PROMO bono de recarga (los umbrales aplican en USD).
            _aplicar_bono_recarga(d["dueno_id"], cts / 100.0, f"pp_{ident}")
    _al_pagar_orden_web(d)
    return d


def _pagina_ec(titulo: str, cuerpo: str) -> HTMLResponse:
    page = ("<!doctype html><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Pago {MARCA}</title>"
            "<div style='font-family:system-ui;text-align:center;padding:44px;"
            f"color:#14463A'><h2>{_html.escape(titulo)}</h2>"
            f"<p>{_html.escape(cuerpo)}</p></div>")
    return HTMLResponse(content=page, headers={"Cache-Control": "no-store"})


@router.get("/ec/retorno", response_class=HTMLResponse)
def ec_retorno(id: str = "", clientTransactionId: str = "") -> HTMLResponse:
    """Página a la que PayPhone devuelve al cliente tras pagar (con ?id=<tx>&
    clientTransactionId=<ident>). CONFIRMA de inmediato (regla de los 5 min).
    Pública (la abre el navegador/WebView). Un GET con datos falsos no aprueba
    nada: la verdad la dice Confirm."""
    ident = (clientTransactionId or "").strip()
    d = _confirmar_ec(ident, id) if ident else None
    if d and d.get("pagado"):
        return _pagina_ec("¡Pago recibido! ✅", "Cierra esta ventana para volver a "
                          f"{MARCA}: tu pago ya quedó confirmado.")
    if d:
        return _pagina_ec("Pago no aprobado",
                          f"{pasarela_ec.nombre()} no aprobó el cobro. Puedes intentarlo de "
                          "nuevo desde la app; no se te cobró nada.")
    return _pagina_ec("Pago no encontrado",
                      f"Vuelve a {MARCA} e intenta otra vez.")


@router.get("/ec/cancelado", response_class=HTMLResponse)
def ec_cancelado(clientTransactionId: str = "") -> HTMLResponse:
    """PayPhone manda aquí si el cliente cancela en la pasarela."""
    d = stores.payphone_pagos.get((clientTransactionId or "").strip())
    if d and not d.get("pagado"):
        d["estado"] = "cancelado"
        _persistir_ahora()
    return _pagina_ec("Pago cancelado", "No se te cobró nada. Cierra esta "
                      f"ventana para volver a {MARCA} e intentarlo cuando quieras.")


@router.get("/ec/pago/{identificador}", dependencies=_APP)
def get_ec_pago(identificador: str, transaction_id: str = "") -> dict:
    """Estado de un pago (el APK consulta si ya se pagó). Si el APK trae el
    transaction_id que vio en la URL de retorno, CONFIRMA aquí mismo — así el
    cobro se confirma aunque el retorno nunca haya llegado al backend."""
    d = stores.payphone_pagos.get(identificador)
    if not d:
        return {"ok": False, "error": "no_encontrado"}
    if not d.get("pagado") and (transaction_id or d.get("transaction_id")):
        d = _confirmar_ec(identificador, transaction_id) or d
    return {"ok": True, "pagado": bool(d.get("pagado")),
            "estado": d.get("estado"), "monto_usd": d.get("monto_usd"),
            "concepto": d.get("concepto"), "autorizacion": d.get("autorizacion")}


@router.get("/saldo/{dueno_id}", dependencies=_APP)
def get_saldo(dueno_id: str,
              x_user_token: str | None = Header(default=None)) -> dict:
    _require_usuario(dueno_id, x_user_token)  # PROD: solo su propio saldo
    c = stores.saldo_centimos(dueno_id)
    promo = stores.saldo_promo_centimos(dueno_id)
    return {"dueno_id": dueno_id, "saldo_centimos": c, "saldo_soles": c / 100.0,
            # Regalo de bienvenida (solo comisiones): el APK lo muestra aparte.
            "saldo_promo_centimos": promo, "saldo_promo_soles": promo / 100.0}


class ResetBilleteraReq(BaseModel):
    dueno_id: str


@router.post("/reset-mi-billetera", dependencies=_APP)
def post_reset_mi_billetera(
        req: ResetBilleteraReq,
        x_user_token: str | None = Header(default=None)) -> dict:
    """El DUEÑO deja SU billetera en virgen (saldo 0 y sin movimientos) al 'dejar
    en virgen' desde la app. Como el saldo/pagos viven en el backend, sin esto
    volverían al re-sincronizar. Solo toca al usuario que se manda; no borra la
    plata de otros (por eso no exige token admin). Con PAGOS_AUTH_USUARIO=1
    exige el ID token de Google del PROPIO usuario (nadie resetea billeteras
    ajenas con solo la app key). El middleware persiste el snapshot."""
    _require_usuario(req.dueno_id, x_user_token)
    r = stores.reset_billetera_de(req.dueno_id)
    return {"ok": True, **r}


# ── RECARGAS POR QR (Yape directo, sin comisión de pasarela) ────────────────
# El usuario yapea al QR de Pichangol, sube su constancia y el OPERADOR la
# aprueba en la torre (modelo concierge, como los reclamos): al aprobar se
# acredita el saldo, se registra el pago (medio yape_qr) y le llega el push
# "Recarga acreditada". Cero comisión mientras el volumen es chico.


def _aviso_push_usuario(email: str, titulo: str, cuerpo: str,
                        tipo: str = "aviso") -> None:
    """Encola un push al usuario vía la tabla `pichangol_avisos` de Supabase
    (Database Webhook → Edge Function push-aviso). Best-effort: sin Supabase
    configurado o con error de red, no rompe el flujo. Respeta las
    preferencias de avisos del destinatario (`prefs_avisos`: nuevas reservas,
    pagos por confirmar, cuotas de la academia y novedades; lo demás siempre
    sale)."""
    try:
        import prefs_avisos
        if prefs_avisos.silenciado(email, titulo, tipo):
            print(f"[avisos] {email}: '{titulo}' no se envía (lo apagó en Mi perfil)", flush=True)
            return
    except Exception:  # noqa: BLE001 — una preferencia jamás bloquea un aviso por error
        pass
    if not config.SUPABASE_URL or not config.SUPABASE_ANON_KEY:
        return
    base = config.SUPABASE_URL
    if not base.startswith("http"):
        base = f"https://{base}"
    try:
        import json as _json
        import urllib.request as _ur
        req = _ur.Request(
            f"{base}/rest/v1/pichangol_avisos",
            data=_json.dumps({
                "email": email.strip().lower(),
                "titulo": titulo,
                "cuerpo": cuerpo,
                "tipo": tipo,
                "creado": datetime.now(timezone.utc).isoformat(),
            }).encode(),
            method="POST",
            headers={
                "apikey": config.SUPABASE_ANON_KEY,
                "Authorization": f"Bearer {config.SUPABASE_ANON_KEY}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            })
        with _ur.urlopen(req, timeout=8) as r:  # noqa: S310
            r.read()
    except Exception:  # noqa: BLE001
        pass


class RecargaQrReq(BaseModel):
    email: str                 # billetera a recargar (el propio usuario)
    monto_soles: float
    foto_url: str = ""         # constancia del Yape (subida al Storage)


@router.get("/recarga-qr/config", dependencies=_APP)
def get_recarga_qr_config() -> dict:
    """Config para el APK: si la recarga por QR está activa (hay QR subido) y
    qué mostrar (imagen del QR, número y nombre del titular)."""
    return {
        "activo": bool(config.RECARGA_YAPE_QR_URL),
        "qr_url": config.RECARGA_YAPE_QR_URL,
        "numero": config.RECARGA_YAPE_NUMERO,
        "nombre": config.RECARGA_YAPE_NOMBRE,
    }


@router.post("/recarga-qr", dependencies=_APP)
def post_recarga_qr(req: RecargaQrReq,
                    x_user_token: str | None = Header(default=None)) -> dict:
    """Crea la SOLICITUD de recarga por QR (queda pendiente de aprobación del
    operador). Una pendiente por usuario a la vez (anti-spam)."""
    email = req.email.strip().lower()
    if not email or req.monto_soles <= 0:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    if req.monto_soles > 1000:
        raise HTTPException(status_code=400, detail="monto_maximo_1000")
    _require_usuario(email, x_user_token)  # PROD: solo su propia billetera
    for r in stores.recargas_qr:
        if r.get("email") == email and r.get("estado") == "pendiente":
            return {"ok": False, "error": "ya_tienes_una_pendiente",
                    "solicitud": r}
    sol = {
        "id": stores.next_id("recarga_qr"),
        "email": email,
        "monto_soles": round(float(req.monto_soles), 2),
        # Moneda de la billetera al pedir (el monto va en esa moneda).
        "moneda": moneda_billetera(email),
        "foto_url": (req.foto_url or "").strip(),
        "estado": "pendiente",
        "creado_en": _ahora_iso(),
        "resuelto_en": None,
        "motivo": None,
    }
    stores.recargas_qr.append(sol)
    return {"ok": True, "solicitud": sol}


@router.get("/recarga-qr/estado/{email}", dependencies=_APP)
def get_recarga_qr_estado(email: str) -> dict:
    """Solicitudes del usuario (la pendiente y las últimas resueltas), para
    que la billetera muestre 'En revisión ⏳' y el desenlace."""
    e = email.strip().lower()
    mias = [r for r in stores.recargas_qr if r.get("email") == e]
    return {"solicitudes": list(reversed(mias[-5:]))}


@router.get("/recargas-qr", dependencies=_ADMIN)
def get_recargas_qr_admin(estado: str | None = None) -> dict:
    """TORRE: lista de solicitudes de recarga por QR (pendientes primero)."""
    sols = [r for r in stores.recargas_qr
            if estado is None or r.get("estado") == estado]
    orden = sorted(sols, key=lambda r: (r.get("estado") != "pendiente",
                                        -(r.get("id") or 0)))
    return {"solicitudes": orden,
            "pendientes": sum(1 for r in stores.recargas_qr
                              if r.get("estado") == "pendiente")}


class ResolverRecargaQrReq(BaseModel):
    motivo: str = ""           # al rechazar: no_llego | monto_no_coincide |
    #                            constancia_ilegible (selección en la torre)


@router.post("/recarga-qr/{solicitud_id}/aprobar", dependencies=_ADMIN)
def post_recarga_qr_aprobar(solicitud_id: int) -> dict:
    """TORRE: el operador VERIFICÓ el Yape en su app → acredita el saldo,
    registra el pago (recarga, medio yape_qr) y avisa al usuario con push.
    Idempotente: aprobar dos veces no acredita doble."""
    for r in stores.recargas_qr:
        if r.get("id") == solicitud_id:
            if r.get("estado") != "pendiente":
                return {"ok": True, "duplicada": True, "solicitud": r}
            centimos = _soles_a_centimos(r["monto_soles"])
            mon = moneda_iso(r.get("moneda") or moneda_billetera(r["email"]))
            nuevo = stores.acreditar(r["email"], centimos)
            stores.registrar_pago(
                tipo="recarga", monto_centimos=centimos, moneda=mon,
                estado="aprobado", dueno_id=r["email"],
                culqi_charge_id=f"qr_{solicitud_id}",
                concepto="Recarga por Yape (QR)", medio="yape_qr")
            r["estado"] = "aprobada"
            r["resuelto_en"] = _ahora_iso()
            _aviso_push_usuario(
                r["email"], "Recarga acreditada ✅",
                f"+{moneda_simbolo(mon)} {r['monto_soles']:.2f} a tu saldo {MARCA} por tu "
                "Yape al QR. ¡Gracias!", tipo="recarga")
            bono = _aplicar_bono_recarga(
                r["email"], r["monto_soles"], f"qr_{solicitud_id}")
            return {"ok": True, "duplicada": False, "solicitud": r,
                    "bono_soles": bono, "saldo_centimos": nuevo}
    raise HTTPException(status_code=404, detail="solicitud_no_encontrada")


@router.post("/recarga-qr/{solicitud_id}/rechazar", dependencies=_ADMIN)
def post_recarga_qr_rechazar(solicitud_id: int,
                             req: ResolverRecargaQrReq) -> dict:
    """TORRE: rechaza la solicitud (con motivo por selección) y avisa al
    usuario con push para que corrija o pregunte."""
    _MOTIVOS = {
        "no_llego": "no encontramos tu Yape",
        "monto_no_coincide": "el monto no coincide con tu Yape",
        "constancia_ilegible": "la constancia no se puede leer",
    }
    for r in stores.recargas_qr:
        if r.get("id") == solicitud_id:
            if r.get("estado") != "pendiente":
                return {"ok": True, "duplicada": True, "solicitud": r}
            r["estado"] = "rechazada"
            r["motivo"] = req.motivo or "no_llego"
            r["resuelto_en"] = _ahora_iso()
            detalle = _MOTIVOS.get(r["motivo"], "no se pudo validar")
            _aviso_push_usuario(
                r["email"], "Recarga no acreditada ❌",
                f"Tu recarga de S/ {r['monto_soles']:.2f} no se acreditó: "
                f"{detalle}. Vuelve a intentarlo o escríbenos.",
                tipo="recarga")
            return {"ok": True, "duplicada": False, "solicitud": r}
    raise HTTPException(status_code=404, detail="solicitud_no_encontrada")


# ── BODEGA fase 3: pagar el PEDIDO con saldo Pichangol ──────────────────────
# El cliente PREPAGA su pedido a la cancha con su saldo (billetera única): se
# le debita y el dueño queda con el monto COMPLETO "por recibir" (la bodega es
# CERO COMISIÓN por decisión de producto — comisión congelada en 0). Si el
# pedido se cancela/rechaza/expira, el reembolso devuelve el saldo íntegro.


class BodegaPagoReq(BaseModel):
    cliente: str               # quien paga (su saldo)
    dueno_id: str              # dueño de la bodega (recibe el neto)
    monto_soles: float
    pedido_id: str             # idempotencia (un cobro por pedido)
    concepto: str | None = None
    # Moneda del pedido (ISO o símbolo). Vacío = PEN (APKs viejos): así el
    # egreso y el "por recibir" guardan la moneda REAL del local (multi-país).
    moneda: str = ""


@router.post("/bodega-pago", dependencies=_APP)
def post_bodega_pago(req: BodegaPagoReq,
                     x_user_token: str | None = Header(default=None)) -> dict:
    """Debita el saldo del cliente y deja el monto completo por recibir del
    dueño. Idempotente por pedido_id."""
    cliente = req.cliente.strip().lower()
    if not cliente or not req.dueno_id.strip() or not req.pedido_id.strip() \
            or req.monto_soles <= 0:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    _require_usuario(cliente, x_user_token)  # PROD: solo su propio saldo
    return cobrar_bodega_con_saldo(req)


def cobrar_bodega_con_saldo(req: BodegaPagoReq) -> dict:
    """Núcleo del cobro de un pedido de bodega con saldo (sin la auth HTTP del
    APK): lo usan `POST /pagos/bodega-pago` y la web (`web/jugador_bodega`),
    que ya autenticó al cliente con su sesión de Google."""
    cliente = req.cliente.strip().lower()
    dueno = req.dueno_id.strip().lower()
    pid = req.pedido_id.strip()
    if not cliente or not dueno or not pid or req.monto_soles <= 0:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    mon = moneda_iso(req.moneda)
    ref = f"bod_{pid}"
    ya = stores.pago_por_charge(ref)
    if ya is not None:
        return {"ok": ya.estado == "aprobado", "duplicada": True,
                "estado": ya.estado}
    cent = _soles_a_centimos(req.monto_soles)
    if stores.saldo_centimos(cliente) < cent:
        return {"ok": False, "error": "saldo_insuficiente",
                "saldo_soles": stores.saldo_centimos(cliente) / 100.0}
    stores.debitar(cliente, cent)
    # Egreso del CLIENTE (visible en su billetera).
    stores.registrar_pago(
        tipo="bodega_pago", monto_centimos=cent, moneda=mon,
        estado="aprobado", dueno_id=cliente,
        culqi_charge_id=f"{ref}_deb",
        concepto=req.concepto or "Pedido de bodega", medio="saldo")
    # POR RECIBIR del DUEÑO, monto completo (comisión congelada en 0).
    stores.registrar_pago(
        tipo="venta_bodega", monto_centimos=cent, moneda=mon,
        estado="aprobado", dueno_id=dueno, culqi_charge_id=ref,
        comision_centimos=0,
        concepto=req.concepto or "Pedido de bodega (pagado con saldo)",
        medio="saldo")
    return {"ok": True, "duplicada": False,
            "saldo_centimos": stores.saldo_centimos(cliente)}


class BodegaReembolsoReq(BaseModel):
    pedido_id: str


@router.post("/bodega-reembolso", dependencies=_APP)
def post_bodega_reembolso(req: BodegaReembolsoReq) -> dict:
    """Reembolsa un pedido PAGADO con saldo que no procedió (cancelado,
    rechazado o expirado): anula ambos asientos y devuelve el saldo íntegro
    al cliente. Idempotente. Si el dueño ya cobró su liquidación, se corta
    (resolución manual del operador)."""
    ref = f"bod_{req.pedido_id.strip()}"
    venta = stores.pago_por_charge(ref)
    if venta is None or venta.tipo != "venta_bodega":
        raise HTTPException(status_code=404, detail="pago_no_encontrado")
    if venta.estado != "aprobado":
        return {"ok": True, "duplicada": True}  # ya reembolsado
    if venta.liquidado:
        return {"ok": False, "error": "ya_liquidada_al_dueno"}
    deb = stores.pago_por_charge(f"{ref}_deb")
    venta.estado = "anulado"
    cliente = deb.dueno_id if deb is not None else None
    if deb is not None:
        deb.estado = "anulado"
        stores.acreditar(deb.dueno_id, deb.monto_centimos)
        _aviso_push_usuario(
            deb.dueno_id, "Te devolvimos tu saldo 💸",
            f"Tu pedido de bodega no procedió: +{moneda_simbolo(deb.moneda)} "
            f"{deb.monto_centimos / 100:.2f} de vuelta en tu saldo.",
            tipo="recarga")
    return {"ok": True, "duplicada": False, "cliente": cliente}


@router.get("/bodega-pago/{pedido_id}", dependencies=_APP)
def get_bodega_pago(pedido_id: str) -> dict:
    """¿Este pedido está realmente PAGADO con saldo? (El dueño lo verifica
    antes de entregar sin cobrar — cierra la ventana de fraude/fallas.)"""
    ya = stores.pago_por_charge(f"bod_{pedido_id.strip()}")
    return {"pagado": ya is not None and ya.tipo == "venta_bodega"
            and ya.estado == "aprobado"}


# ── PROMOCIONES de la billetera: bono de recarga + cupones ─────────────────
# Lo paga Pichangol (costo de marketing), todo editable en la torre. El bono
# se aplica SOLO en recargas (no en liquidaciones) y es idempotente por cargo.


def _promo_bono_cfg() -> tuple[float, float, float]:
    def _f(clave: str) -> float:
        try:
            return float(stores.cfg(clave))
        except (TypeError, ValueError):
            return 0.0
    return (_f("promo_bono_recarga_pct"), _f("promo_bono_recarga_min"),
            _f("promo_bono_recarga_tope"))


def _aplicar_bono_recarga(dueno_id: str, monto_soles: float,
                          ref: str) -> float:
    """Si el bono de recarga está activo (pct > 0) y la recarga alcanza el
    mínimo, acredita el extra. Idempotente por [ref] (un bono por cargo).
    Devuelve el bono acreditado en soles (0 = no aplicó)."""
    pct, minimo, tope = _promo_bono_cfg()
    if pct <= 0 or monto_soles < minimo or not dueno_id:
        return 0.0
    bono = round(monto_soles * pct / 100, 2)
    if tope > 0:
        bono = min(bono, tope)
    if bono <= 0:
        return 0.0
    ref_bono = f"{ref}_bono"
    if stores.pago_por_charge(ref_bono) is not None:
        return 0.0  # ya se dio el bono de este cargo
    cent = _soles_a_centimos(bono)
    stores.acreditar(dueno_id, cent)
    stores.registrar_pago(
        tipo="bono_recarga", monto_centimos=cent, moneda=moneda_billetera(dueno_id),
        estado="aprobado", dueno_id=dueno_id, culqi_charge_id=ref_bono,
        concepto=f"Bono de recarga (+{pct:g}%)")
    _aviso_push_usuario(
        dueno_id, "¡Bono de recarga! 🎁",
        f"Te regalamos +{bono:.2f} extra en tu saldo por tu recarga. "
        "¡A jugar!", tipo="recarga")
    return bono


@router.get("/promos", dependencies=_APP)
def get_promos() -> dict:
    """Promos vigentes para mostrar en la billetera del APK (banner)."""
    pct, minimo, tope = _promo_bono_cfg()
    return {"bono_recarga": {
        "activo": pct > 0, "pct": pct, "min": minimo, "tope": tope}}


class PromoBonoReq(BaseModel):
    pct: float = 0
    minimo: float = 50
    tope: float = 20


@router.get("/promos/admin", dependencies=_ADMIN)
def get_promos_admin() -> dict:
    pct, minimo, tope = _promo_bono_cfg()
    return {"pct": pct, "min": minimo, "tope": tope}


@router.post("/promos/admin", dependencies=_ADMIN)
def set_promos_admin(req: PromoBonoReq) -> dict:
    """TORRE: configura el bono de recarga (pct 0 = apagado)."""
    if req.pct < 0 or req.pct > 100 or req.minimo < 0 or req.tope < 0:
        raise HTTPException(status_code=400, detail="valores_invalidos")
    stores.config["promo_bono_recarga_pct"] = str(req.pct)
    stores.config["promo_bono_recarga_min"] = str(req.minimo)
    stores.config["promo_bono_recarga_tope"] = str(req.tope)
    return {"ok": True, **get_promos_admin()}


class CuponCrearReq(BaseModel):
    codigo: str = ""           # vacío = se genera (PCG-XXXXXX)
    valor_soles: float
    usos_max: int = 100


class CuponCanjeReq(BaseModel):
    email: str
    codigo: str
    # Moneda de la billetera según el APK (`paisBilletera.monedaIso`); vacío =
    # APK viejo → el backend la deduce (`moneda_billetera`).
    moneda: str = ""


def _cupon_norm(codigo: str) -> str:
    return codigo.strip().upper().replace(" ", "")


@router.get("/cupones", dependencies=_ADMIN)
def get_cupones() -> dict:
    """TORRE: cupones con sus usos."""
    return {"cupones": [
        {"codigo": k, "valor_soles": v.get("valor_soles", 0),
         "usos_max": v.get("usos_max", 0),
         "usados": len(v.get("usados", [])),
         "activo": v.get("activo", True),
         "creado_en": v.get("creado_en")}
        for k, v in sorted(stores.cupones.items())
    ]}


@router.post("/cupones", dependencies=_ADMIN)
def post_cupon_crear(req: CuponCrearReq) -> dict:
    """TORRE: crea un cupón de saldo (campañas con academias, sorteos…)."""
    if req.valor_soles <= 0 or req.valor_soles > 500:
        raise HTTPException(status_code=400, detail="valor_invalido")
    if req.usos_max <= 0 or req.usos_max > 10000:
        raise HTTPException(status_code=400, detail="usos_invalidos")
    codigo = _cupon_norm(req.codigo) or f"PCG-{uuid.uuid4().hex[:6].upper()}"
    if codigo in stores.cupones:
        raise HTTPException(status_code=409, detail="codigo_ya_existe")
    stores.cupones[codigo] = {
        "valor_soles": round(req.valor_soles, 2),
        "usos_max": req.usos_max,
        "usados": [],
        "activo": True,
        "creado_en": _ahora_iso(),
    }
    return {"ok": True, "codigo": codigo}


@router.post("/cupones/{codigo}/desactivar", dependencies=_ADMIN)
def post_cupon_desactivar(codigo: str) -> dict:
    c = stores.cupones.get(_cupon_norm(codigo))
    if c is None:
        raise HTTPException(status_code=404, detail="cupon_no_encontrado")
    c["activo"] = False
    return {"ok": True}


@router.post("/cupon/canjear", dependencies=_APP)
def post_cupon_canjear(req: CuponCanjeReq,
                       x_user_token: str | None = Header(default=None)) -> dict:
    """El usuario canjea un cupón: acredita el valor a SU saldo. Un canje por
    usuario por cupón; respeta el candado de identidad de PROD."""
    email = req.email.strip().lower()
    codigo = _cupon_norm(req.codigo)
    if not email or not codigo:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    _require_usuario(email, x_user_token)
    return canjear_cupon(email, codigo, moneda=req.moneda)


# Mismo texto que la web (`web/jugador_billetera._MSJ_CUPON`).
MSJ_CUPON_OTRA_MONEDA = "Los cupones son en soles: tu billetera es de otro país."
_ISO_MONEDA_POR_PAIS = {"PE": "PEN", "EC": "USD", "BO": "BOB"}


def moneda_billetera(email: str) -> str:
    """ISO de la moneda de la billetera de [email] = `AppState.paisBilletera`
    (recarga congelada → 1.ª cancha → país de casa → PEN). Reusa la función de
    la web para que ambos lados decidan igual; si no carga, cae a la recarga
    y al país de casa del snapshot."""
    email = (email or "").strip().lower()
    try:
        from web.jugador_billetera import pais_billetera
        iso, _ = pais_billetera(email)
        return _ISO_MONEDA_POR_PAIS.get(iso, "PEN")
    except Exception:  # noqa: BLE001
        pass
    ult = None
    for p in stores.pagos:
        if p.tipo == "recarga" and p.estado == "aprobado" and p.dueno_id == email:
            if ult is None or p.creado_en >= ult.creado_en:
                ult = p
    if ult is not None:
        return moneda_iso(ult.moneda)
    casa = str((stores.clientes_pago.get(email) or {}).get("pais_casa") or "").upper()
    return _ISO_MONEDA_POR_PAIS.get(casa, "PEN")


def canjear_cupon(email: str, codigo: str, moneda: str = "") -> dict:
    """Núcleo del canje de cupón (APK y web, `web/jugador_billetera.py`): el
    llamador ya comprobó que [email] es el usuario autenticado.

    Los cupones valen en SOLES (`valor_soles`, pago PEN): no se acreditan a una
    billetera en $ o Bs. Se rechaza si la moneda que manda el APK O la que
    deduce el backend no es la del cupón (`cupon_solo_soles`)."""
    email = (email or "").strip().lower()
    codigo = _cupon_norm(codigo or "")
    if not email or not codigo:
        return {"ok": False, "error": "cupon_invalido"}
    c = stores.cupones.get(codigo)
    if c is None or not c.get("activo", True):
        return {"ok": False, "error": "cupon_invalido"}
    mon_cupon = moneda_iso(c.get("moneda") or "PEN")
    if (moneda.strip() and moneda_iso(moneda) != mon_cupon) or moneda_billetera(email) != mon_cupon:
        return {"ok": False, "error": "cupon_solo_soles", "mensaje": MSJ_CUPON_OTRA_MONEDA}
    usados = c.setdefault("usados", [])
    if email in usados:
        return {"ok": False, "error": "ya_lo_canjeaste"}
    if len(usados) >= int(c.get("usos_max", 0)):
        return {"ok": False, "error": "cupon_agotado"}
    valor = float(c.get("valor_soles", 0))
    cent = _soles_a_centimos(valor)
    usados.append(email)
    nuevo = stores.acreditar(email, cent)
    stores.registrar_pago(
        # Cupones = solo soles (validado arriba: billetera y cupón en PEN).
        tipo="cupon", monto_centimos=cent, moneda=mon_cupon, estado="aprobado",
        dueno_id=email, culqi_charge_id=f"cupon_{codigo}_{email}",
        concepto=f"Cupón {codigo}")
    return {"ok": True, "valor_soles": valor,
            "saldo_centimos": nuevo, "saldo_soles": nuevo / 100.0}


class ConsolidarReq(BaseModel):
    desde_id: str              # llave secundaria (p. ej. id de una academia)
    hacia_id: str              # billetera del dueño (su correo)


@router.post("/consolidar", dependencies=_APP)
def post_consolidar(req: ConsolidarReq) -> dict:
    """BILLETERA ÚNICA por usuario: mueve el saldo prepago que quedó bajo una
    llave secundaria (el id de una academia) a la billetera del dueño (su
    correo), para que vea UN solo saldo en 'Mi cuenta' y en cada academia.
    Idempotente (tras mover, la llave secundaria queda en 0). El APK lo llama al
    abrir el panel de la academia. OJO: `hacia_id` debe ser EXACTAMENTE la misma
    llave con la que el APK lee la billetera del dueño (su correo, sin
    transformar), para no partir el saldo en dos llaves por diferencias de caja."""
    hacia = req.hacia_id.strip()
    desde = req.desde_id.strip()
    nuevo = stores.transferir_saldo(desde, hacia)
    return {"ok": True, "hacia_id": hacia,
            "saldo_centimos": nuevo, "saldo_soles": nuevo / 100.0}


# ─────────────────────── PICHANGOL PRO (membresía jugador) ────────────────────
# Membresía mensual del JUGADOR que se cobra de su BILLETERA ÚNICA (saldo del
# email). Suscribir debita 1 mes y extiende la vigencia +30 días; el cron
# `/pro/renovar-vencidas` renueva desde el saldo. Si no hay saldo, no renueva
# (la membresía vence) y el APK lo manda a recargar.

def _pro_precio_centimos(pais: str = "PE") -> int:
    """Precio Pro en céntimos según el país: override por país (EC/BO) o el base
    (Perú) si el override está vacío."""
    iso = (pais or "PE").upper()
    val = ""
    if iso == "EC":
        val = stores.cfg("pro_precio_soles_ec")
    elif iso == "BO":
        val = stores.cfg("pro_precio_soles_bo")
    if not val:
        val = stores.cfg("pro_precio_soles")
    try:
        return max(0, int(round(float(val) * 100)))
    except (TypeError, ValueError):
        return 1200


def _moneda_pais(pais: str | None) -> str:
    """ISO de la moneda del país ('PE' → PEN, 'EC' → USD, 'BO' → BOB)."""
    return _ISO_MONEDA_POR_PAIS.get((pais or "PE").strip().upper(), "PEN")


def _pro_estado(email: str) -> tuple[bool, str | None]:
    m = stores.membresias_pro.get(email.strip().lower())
    if not m:
        return (False, None)
    hasta = m.get("hasta")
    try:
        dt = datetime.fromisoformat(hasta) if hasta else None
    except (TypeError, ValueError):
        dt = None
    return (dt is not None and dt > datetime.now(timezone.utc), hasta)


@router.get("/pro/config", dependencies=_APP)
def get_pro_config(pais: str = "PE") -> dict:
    c = _pro_precio_centimos(pais)
    return {"pais": pais, "precio_centimos": c, "precio_soles": c / 100.0}


@router.get("/pro/estado/{email}", dependencies=_APP)
def get_pro_estado(email: str, pais: str = "PE") -> dict:
    activa, hasta = _pro_estado(email)
    c = _pro_precio_centimos(pais)
    m = stores.membresias_pro.get(email.strip().lower()) or {}
    return {"email": email, "activa": activa, "hasta": hasta,
            "renueva": bool(m) and not m.get("cortesia") and m.get("auto_renovar") is not False,
            "cortesia": bool(m.get("cortesia")),
            "precio_centimos": c, "precio_soles": c / 100.0}


@router.get("/pro/miembros", dependencies=_APP)
def get_pro_miembros() -> dict:
    """Correos con Pichangol Pro vigente. El APK los usa para pintar la insignia
    PRO en el ranking global (prueba social). Solo correos, sin datos sensibles."""
    return {"emails": stores.pro_emails_activos()}


class ProSuscribirReq(BaseModel):
    email: str
    pais: str = "PE"


@router.post("/pro/suscribir", dependencies=_APP)
def post_pro_suscribir(req: ProSuscribirReq) -> dict:
    """Activa/renueva Pichangol Pro debitando 1 mes de la billetera única del
    jugador (su saldo). Si no le alcanza, devuelve falta_saldo (el APK lo manda a
    recargar). Extiende la vigencia +30 días desde hoy o desde el vencimiento
    vigente (lo que sea mayor), para no perder días al renovar anticipado."""
    email = req.email.strip().lower()
    if not email:
        return {"ok": False, "error": "email_requerido"}
    pais = (req.pais or "PE").upper()
    precio = _pro_precio_centimos(pais)
    saldo = stores.saldo_centimos(email)
    if saldo < precio:
        return {"ok": False, "falta_saldo": True,
                "requerido_centimos": precio, "requerido_soles": precio / 100.0,
                "saldo_centimos": saldo}
    stores.debitar(email, precio)
    ahora_dt = datetime.now(timezone.utc)
    base = ahora_dt
    m = stores.membresias_pro.get(email) or {}
    try:
        cur = datetime.fromisoformat(m["hasta"]) if m.get("hasta") else None
        if cur and cur > base:
            base = cur
    except (KeyError, TypeError, ValueError):
        pass
    hasta = (base + timedelta(days=30)).isoformat()
    stores.membresias_pro[email] = {
        "hasta": hasta, "ultimo_cobro": ahora_dt.isoformat(), "pais": pais}
    stores.registrar_pago(
        # El precio es el del país (`_pro_precio_centimos`): se registra en SU
        # moneda (S/ · $ · Bs), no siempre en soles.
        tipo="suscripcion_pro", monto_centimos=precio, moneda=_moneda_pais(pais),
        estado="aprobado", dueno_id=email, concepto=f"{MARCA} Pro (1 mes)")
    nuevo = stores.saldo_centimos(email)
    return {"ok": True, "hasta": hasta,
            "saldo_centimos": nuevo, "saldo_soles": nuevo / 100.0}


def cambiar_renovacion_pro(email: str, renovar: bool) -> dict:
    """Cancela / reactiva la renovación automática de Pichangol Pro
    (`auto_renovar` en la membresía, que `procesar_renovaciones_pro` respeta).
    Núcleo ÚNICO del APK (`POST /pagos/pro/renovacion`) y de la web (`POST
    /web/pro/renovacion`). Solo con Pro vigente y PAGADO: la cortesía nunca se
    renueva sola. Devuelve {ok, renueva} o {ok: False, error, mensaje}."""
    email = (email or "").strip().lower()
    m = stores.membresias_pro.get(email)
    activa, _h = _pro_estado(email) if email else (False, None)
    if not m or not activa:
        return {"ok": False, "error": "sin_pro",
                "mensaje": "No tienes una membresía Pro vigente."}
    if m.get("cortesia"):
        return {"ok": False, "error": "cortesia",
                "mensaje": "El Pro de cortesía no se renueva solo."}
    m["auto_renovar"] = bool(renovar)
    print(f"[pro] {email} renovación automática {'ON' if renovar else 'OFF'}",
          flush=True)
    return {"ok": True, "renueva": bool(renovar)}


class ProRenovacionReq(BaseModel):
    email: str
    renovar: bool


@router.post("/pro/renovacion", dependencies=_APP)
def post_pro_renovacion(req: ProRenovacionReq,
                        x_user_token: str | None = Header(default=None)) -> dict:
    """APK: cancela / reactiva la renovación automática de Pro (misma regla que
    la web). Con PAGOS_AUTH_USUARIO=1 solo el propio usuario."""
    email = req.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="email_requerido")
    _require_usuario(email, x_user_token)
    return cambiar_renovacion_pro(email, req.renovar)


def procesar_renovaciones_pro() -> dict:
    """Renueva las membresías Pro vencidas debitando de la billetera del jugador.
    Sin saldo suficiente → no renueva (queda vencida). La usan el endpoint
    `/pro/renovar-vencidas` y el cron interno."""
    ahora_dt = datetime.now(timezone.utc)
    renovadas, sin_saldo = 0, 0
    for email, m in list(stores.membresias_pro.items()):
        try:
            cur = datetime.fromisoformat(m.get("hasta")) if m.get("hasta") else None
        except (TypeError, ValueError):
            cur = None
        if cur and cur > ahora_dt:
            continue  # aún vigente
        if m.get("cortesia"):
            # Pro de CORTESÍA (marcha blanca): lo regaló el operador, NUNCA se
            # renueva solo debitando la billetera del dueño (ahí está la plata
            # de sus liquidaciones). Vencida la cortesía, simplemente expira;
            # si quiere seguir, se suscribe pagando como cualquier usuario.
            continue
        if m.get("auto_renovar") is False:
            # El jugador CANCELÓ la renovación automática (web /pro): al vencer
            # no se debita nada; pagar de nuevo a mano la reactiva.
            continue
        precio = _pro_precio_centimos(m.get("pais", "PE"))
        if stores.saldo_centimos(email) >= precio:
            stores.debitar(email, precio)
            m["hasta"] = (ahora_dt + timedelta(days=30)).isoformat()
            m["ultimo_cobro"] = ahora_dt.isoformat()
            stores.registrar_pago(
                tipo="suscripcion_pro", monto_centimos=precio,
                moneda=_moneda_pais(m.get("pais", "PE")),
                estado="aprobado", dueno_id=email,
                concepto=f"{MARCA} Pro (renovación)")
            renovadas += 1
        else:
            sin_saldo += 1
    return {"ok": True, "renovadas": renovadas, "sin_saldo": sin_saldo}


@router.post("/pro/renovar-vencidas", dependencies=_ADMIN)
def post_pro_renovar() -> dict:
    """Cron/manual: renueva las membresías Pro vencidas (cobra del saldo)."""
    return procesar_renovaciones_pro()


# ─────────────── PRO DE CORTESÍA (marcha blanca, torre de control) ────────────
class ProCortesiaReq(BaseModel):
    email: str
    dias: int = 90          # 0 = revocar (la membresía vence al instante)
    pais: str = "PE"


@router.post("/pro/cortesia", dependencies=_ADMIN)
def post_pro_cortesia(req: ProCortesiaReq) -> dict:
    """MARCHA BLANCA: el OPERADOR regala Pichangol Pro a un correo por N días,
    sin cobrar nada (canchas aliadas del lanzamiento). La cortesía NUNCA se
    auto-renueva del saldo (ver procesar_renovaciones_pro): al vencer expira y
    el dueño decide si paga. `dias=0` la revoca. Extiende desde el vencimiento
    vigente si es mayor (regalar 2 veces no pisa días)."""
    email = req.email.strip().lower()
    if not email or "@" not in email:
        return {"ok": False, "error": "email_invalido"}
    dias = max(0, min(int(req.dias), 365))
    ahora_dt = datetime.now(timezone.utc)
    if dias == 0:
        stores.membresias_pro.pop(email, None)
        return {"ok": True, "email": email, "revocada": True}
    base = ahora_dt
    m = stores.membresias_pro.get(email) or {}
    try:
        cur = datetime.fromisoformat(m["hasta"]) if m.get("hasta") else None
        if cur and cur > base:
            base = cur
    except (KeyError, TypeError, ValueError):
        pass
    hasta = (base + timedelta(days=dias)).isoformat()
    stores.membresias_pro[email] = {
        "hasta": hasta, "cortesia": True, "pais": (req.pais or "PE").upper()}
    # Registro auditable (monto 0): quién recibió cortesía y cuándo.
    stores.registrar_pago(
        tipo="pro_cortesia", monto_centimos=0, moneda=_moneda_pais(req.pais),
        estado="aprobado", dueno_id=email,
        concepto=f"{MARCA} Pro cortesía ({dias} días)")
    return {"ok": True, "email": email, "hasta": hasta, "cortesia": True}


class RegaloSaldoReq(BaseModel):
    email: str
    soles: float


@router.post("/regalo-saldo", dependencies=_ADMIN)
def post_regalo_saldo(req: RegaloSaldoReq) -> dict:
    """El OPERADOR regala saldo PROMOCIONAL manualmente (marcha blanca: p. ej.
    a las canchas aliadas que ya estaban activadas antes de la bienvenida
    automática). Mismo bolsillo que la bienvenida: SOLO cubre comisiones, no se
    liquida ni transfiere. Auditable (pago `bono_bienvenida`) + push 🎁."""
    email = req.email.strip().lower()
    if not email or "@" not in email:
        return {"ok": False, "error": "email_invalido"}
    soles = max(0.0, min(float(req.soles), 1000.0))
    if soles <= 0:
        return {"ok": False, "error": "monto_invalido"}
    cent = _soles_a_centimos(soles)
    # El regalo va en la moneda de la billetera del usuario (S/ · $ · Bs).
    mon = moneda_billetera(email)
    total = stores.acreditar_promo(email, cent)
    stores.registrar_pago(
        tipo="bono_bienvenida", monto_centimos=cent, moneda=mon,
        estado="aprobado", dueno_id=email,
        concepto="Regalo de saldo (cubre tus comisiones)")
    _aviso_push_usuario(
        email, "🎁 Te regalamos saldo",
        f"{MARCA} te regaló {moneda_simbolo(mon)} {soles:.2f} de saldo: tus comisiones se "
        "descuentan de ahí primero, sin tocar tu plata.")
    return {"ok": True, "email": email, "saldo_promo_centimos": total,
            "saldo_promo_soles": total / 100.0}


BIENVENIDA_CLAVE_POR_PAIS = {"PE": "bienvenida_saldo_soles",
                             "EC": "bienvenida_saldo_usd",
                             "BO": "bienvenida_saldo_bob"}


def otorgar_bienvenida(email: str, pais: str = "PE") -> dict:
    """BIENVENIDA automática de la marcha blanca: cuando a un dueño NUEVO se le
    ACTIVA su primera cancha, recibe lo configurado en la torre — días de Pro de
    cortesía y/o un saldo de REGALO que solo absorbe comisiones. El MONTO es
    POR PAÍS (decisión del director, sep-2026: S/ 20 · $ 5 · Bs 35) y se
    acredita en la moneda del país de la CANCHA activada ([pais], ISO).
    Idempotente (un regalo por correo, aunque registre varias canchas). Con la
    config en 0 no hace nada. La llama el flujo de reclamos al activar."""
    from paises import moneda_de_pais, simbolo_de_moneda
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        return {"ok": False, "error": "email_invalido"}
    pais = (pais or "PE").strip().upper()
    if pais not in BIENVENIDA_CLAVE_POR_PAIS:
        pais = "PE"
    moneda = moneda_de_pais(pais)
    simbolo = simbolo_de_moneda(moneda)

    def _num(clave: str) -> float:
        try:
            return float(stores.cfg(clave) or 0)
        except (TypeError, ValueError):
            return 0.0

    dias = int(_num("bienvenida_pro_dias"))
    saldo_soles = _num(BIENVENIDA_CLAVE_POR_PAIS[pais])
    if dias <= 0 and saldo_soles <= 0:
        return {"ok": False, "apagada": True}
    if email in stores.bienvenidas:
        return {"ok": False, "ya_otorgada": True}
    ahora_dt = datetime.now(timezone.utc)
    stores.bienvenidas[email] = ahora_dt.isoformat()
    partes = []
    if dias > 0:
        base = ahora_dt
        m = stores.membresias_pro.get(email) or {}
        try:
            cur = datetime.fromisoformat(m["hasta"]) if m.get("hasta") else None
            if cur and cur > base:
                base = cur
        except (KeyError, TypeError, ValueError):
            pass
        stores.membresias_pro[email] = {
            "hasta": (base + timedelta(days=dias)).isoformat(),
            "cortesia": True, "pais": pais}
        partes.append(f"{dias} días de {MARCA} Pro")
    if saldo_soles > 0:
        cent = _soles_a_centimos(saldo_soles)
        stores.acreditar_promo(email, cent)
        stores.registrar_pago(
            tipo="bono_bienvenida", monto_centimos=cent, moneda=moneda,
            estado="aprobado", dueno_id=email,
            concepto="Regalo de bienvenida (cubre tus comisiones)")
        partes.append(f"{simbolo} {saldo_soles:g} de saldo de regalo para "
                      "tus comisiones")
    _aviso_push_usuario(
        email, f"🎁 ¡Bienvenido a {MARCA}!",
        "Por activar tu cancha te regalamos " + " y ".join(partes) +
        ". Ya está en tu cuenta.")
    return {"ok": True, "email": email, "pro_dias": dias, "pais": pais,
            "moneda": moneda, "saldo_soles": saldo_soles}


@router.get("/pro/miembros-admin", dependencies=_ADMIN)
def get_pro_miembros_admin() -> dict:
    """Detalle de TODAS las membresías Pro para la torre: correo, vencimiento,
    si es cortesía y si sigue vigente."""
    ahora_dt = datetime.now(timezone.utc)
    filas = []
    for email, m in sorted(stores.membresias_pro.items()):
        hasta = m.get("hasta")
        try:
            dt = datetime.fromisoformat(hasta) if hasta else None
        except (TypeError, ValueError):
            dt = None
        filas.append({
            "email": email,
            "hasta": hasta,
            "cortesia": bool(m.get("cortesia")),
            "pais": m.get("pais", "PE"),
            "vigente": dt is not None and dt > ahora_dt,
        })
    return {"miembros": filas}


# ─────────────────────── INSCRIPCIÓN A TORNEO (billetera única) ───────────────
class TorneoInscribirReq(BaseModel):
    email: str                 # jugador que paga (de su saldo)
    academia_dueno: str        # correo del profe (recibe el neto en su billetera)
    cuota_soles: float          # en la unidad mayor de `moneda` (nombre histórico)
    concepto: str = ""
    moneda: str = ""            # del campeonato (ISO o símbolo); vacío = PEN (APKs viejos)


@router.post("/torneo/inscribir", dependencies=_APP)
def post_torneo_inscribir(req: TorneoInscribirReq) -> dict:
    """Cobra la inscripción a un torneo del SALDO del jugador (billetera única) y
    acredita el NETO al profe (menos la comisión POS). Si no le alcanza, devuelve
    falta_saldo (el APK lo manda a recargar). Movimiento interno saldo→saldo."""
    email = req.email.strip().lower()
    dueno = req.academia_dueno.strip().lower()
    if not email:
        return {"ok": False, "error": "email_requerido"}
    cuota = _soles_a_centimos(req.cuota_soles)
    if cuota <= 0:
        return {"ok": False, "error": "cuota_invalida"}
    if stores.saldo_centimos(email) < cuota:
        return {"ok": False, "falta_saldo": True,
                "requerido_centimos": cuota, "requerido_soles": cuota / 100.0,
                "saldo_centimos": stores.saldo_centimos(email)}
    mon = moneda_iso(req.moneda)
    if req.moneda.strip() and mon != moneda_billetera(email):
        # El saldo es de UNA moneda: una cuota en $ no se paga con saldo en S/.
        return {"ok": False, "error": "moneda_distinta", "moneda": mon,
                "moneda_billetera": moneda_billetera(email)}
    comision = comision_centimos(req.cuota_soles, mon)
    neto = max(0, cuota - comision)
    stores.debitar(email, cuota)
    # Débito del JUGADOR (aparece en su historial de billetera como egreso).
    stores.registrar_pago(
        tipo="inscripcion_torneo", monto_centimos=cuota, moneda=mon,
        estado="aprobado", dueno_id=email,
        concepto=req.concepto or "Inscripción a torneo")
    # Ingreso NETO del profe: POR RECIBIR (misma cola de liquidaciones que una
    # reserva online; la torre se lo transfiere), no a su saldo.
    if dueno and dueno != email:
        pago = stores.registrar_pago(
            tipo="inscripcion_torneo_ingreso", monto_centimos=cuota, moneda=mon,
            estado="aprobado", dueno_id=dueno, comision_centimos=comision,
            concepto=f"🏆 {req.concepto or 'Inscripción a torneo'} · {email} · inscripción individual · {datetime.now(timezone.utc).date().isoformat()}")
        pago.culqi_charge_id = f"torneo:{pago.id}"
    return {"ok": True, "cuota_centimos": cuota, "comision_centimos": comision,
            "neto_centimos": neto,
            "saldo_centimos": stores.saldo_centimos(email),
            "saldo_soles": stores.saldo_centimos(email) / 100.0}


# ─────────────── POZO DEL EQUIPO (cuota de torneo repartida) ──────────────
class PozoAporteReq(BaseModel):
    email: str                      # jugador que aporta (de su saldo)
    campeonato_id: str
    equipo_id: str
    cuota_equipo_soles: float       # cuota del EQUIPO (Campeonato.costoInscripcion)
    cupo: int = 0                   # jugadores entre los que se reparte (máx. o mín.)
    moneda: str = "PEN"             # ISO o símbolo
    organizador: str = ""           # correo del organizador (recibe el neto)
    campeonato_nombre: str = ""
    equipo_nombre: str = ""
    monto_soles: float | None = None  # solo en /completar (tope: lo que falta)


def _pozo_args(req: PozoAporteReq) -> dict:
    return dict(email=req.email, campeonato_id=req.campeonato_id.strip(), equipo_id=req.equipo_id.strip(),
                cuota_equipo_soles=req.cuota_equipo_soles, cupo=req.cupo, moneda=moneda_iso(req.moneda),
                organizador=req.organizador, campeonato_nombre=req.campeonato_nombre[:80],
                equipo_nombre=req.equipo_nombre[:80], comision_fn=comision_centimos)


@router.post("/torneo/equipo/aportar", dependencies=_APP)
def post_pozo_aportar(req: PozoAporteReq) -> dict:
    """Un jugador pone SU PARTE de la cuota del equipo al unirse (cuota ÷ cupo,
    hacia arriba a 0.50; el último solo lo que falta). Queda retenido en el
    pozo; al completarse se liquida al organizador (comisión una sola vez)."""
    return pozos.aportar(**_pozo_args(req), monto_soles=None)


@router.post("/torneo/equipo/completar", dependencies=_APP)
def post_pozo_completar(req: PozoAporteReq) -> dict:
    """Cualquiera del equipo pone lo que FALTA del pozo (o `monto_soles`, con
    tope en el faltante) para que el equipo quede inscrito."""
    st = pozos.de_equipo(req.campeonato_id.strip(), req.equipo_id.strip(), req.cuota_equipo_soles, req.cupo)
    monto = req.monto_soles if req.monto_soles and req.monto_soles > 0 else st["faltante_centimos"] / 100.0
    return pozos.aportar(**_pozo_args(req), monto_soles=monto)


class PozoDevolverReq(BaseModel):
    campeonato_id: str
    equipo_id: str
    solicitante: str = ""           # debe ser el organizador del pozo


@router.post("/torneo/equipo/devolver", dependencies=_APP)
def post_pozo_devolver(req: PozoDevolverReq) -> dict:
    """El equipo queda fuera antes de completar: cada jugador recupera su parte."""
    return pozos.devolver(campeonato_id=req.campeonato_id.strip(), equipo_id=req.equipo_id.strip(),
                          solicitante=req.solicitante)


@router.get("/torneo/pozos/{campeonato_id}", dependencies=_APP)
def get_pozos_campeonato(campeonato_id: str) -> dict:
    return {"ok": True, "pozos": pozos.de_campeonato(campeonato_id)}


@router.get("/torneo/equipo/{campeonato_id}/{equipo_id}", dependencies=_APP)
def get_pozo_equipo(campeonato_id: str, equipo_id: str, cuota_equipo_soles: float = 0, cupo: int = 0) -> dict:
    return {"ok": True, "pozo": pozos.de_equipo(campeonato_id, equipo_id, cuota_equipo_soles, cupo)}


def _validar_reserva_de_dueno(reserva_id: str, dueno_id: str, monto_soles: float) -> str:
    """'' si la reserva existe, su cancha es de `dueno_id` y el monto no supera
    lo que vale la reserva (turnos del grupo + extras); si no, código de error."""
    from db import pg
    from web import datos as _dw
    if not pg.habilitado:
        return ""
    filas = _dw.reservas_de([reserva_id])
    if not filas:
        return "reserva_no_encontrada"
    f = filas[0]
    c = _dw.cancha(str(f.get("cancha_id") or ""))
    if not c or (c.get("dueno") or "").strip().lower() != (dueno_id or "").strip().lower():
        return "no_es_el_dueno"
    grupo = str(f.get("grupo_reserva_id") or "")
    todas = _dw.reservas_por_grupo(grupo) if grupo else filas
    valor = sum(float(x.get("precio") or 0) for x in todas) + sum(
        float((e or {}).get("precio") or 0) for x in todas for e in (x.get("extras") or []) if isinstance(e, dict))
    if float(monto_soles) > valor + 0.01:
        return "monto_mayor_a_la_reserva"
    return ""


@router.post("/comision-reserva", dependencies=_APP)
def post_comision_reserva(req: ComisionReservaReq) -> dict:
    """Descuenta la comisión de Pichangol del SALDO del dueño cuando entra una
    reserva pagada EN EFECTIVO (el jugador paga la cancha; PCG cobra su comisión
    del saldo prepago del dueño). Es la contraparte de que el efectivo solo se
    ofrece al jugador si el dueño tiene saldo. Idempotente por `reserva_id`: no
    cobra dos veces la misma reserva."""
    # Seguridad C2: la comisión se descuenta del saldo del DUEÑO REAL de una
    # reserva REAL (antes cualquiera con la X-App-Key vaciaba el saldo de otro
    # mandando su correo). Sin base de datos (tests/local) no se puede mirar.
    err = _validar_reserva_de_dueno(req.reserva_id, req.dueno_id, req.monto_soles)
    if err:
        print(f"[comision-reserva] RECHAZADA {req.reserva_id} dueño={req.dueno_id}: {err}", flush=True)
        return {"ok": False, "error": err}
    # Sale del saldo → aplica la tarifa configurable de billetera (torre).
    iso = moneda_iso(req.moneda)
    comision = comision_saldo_centimos(req.monto_soles, iso)
    if _mn.es_modelo_2():
        # Modelo 2: sin pasarela ni cargo al jugador; solo el % al dueño.
        comision = _mn.comision_efectivo_centimos(_soles_a_centimos(req.monto_soles), iso)
    # Idempotencia: si esta reserva ya generó comisión, no la cobres de nuevo.
    ya = stores.pago_por_charge(req.reserva_id)
    if ya is not None and ya.tipo == "comision_reserva":
        c = stores.saldo_centimos(req.dueno_id)
        return {"ok": True, "duplicada": True,
                "comision_centimos": ya.monto_centimos,
                "saldo_centimos": c, "saldo_soles": c / 100.0}
    if comision <= 0:
        c = stores.saldo_centimos(req.dueno_id)
        return {"ok": True, "duplicada": False, "comision_centimos": 0,
                "promo_usado_centimos": 0, "saldo_centimos": c, "saldo_soles": c / 100.0}
    # El REGALO de bienvenida absorbe la comisión primero (marcha blanca): el
    # dueño no toca su plata hasta agotar el regalo.
    promo_usado, nuevo = stores.debitar_comision(req.dueno_id, comision)
    sufijo = (" · cubierta por tu saldo de regalo 🎁" if promo_usado >= comision
              and comision > 0 else
              f" · {moneda_simbolo(iso)} {promo_usado / 100.0:.2f} de tu regalo 🎁"
              if promo_usado > 0 else "")
    stores.registrar_pago(
        tipo="comision_reserva", monto_centimos=comision, moneda=iso,
        estado="aprobado", dueno_id=req.dueno_id,
        culqi_charge_id=req.reserva_id,
        concepto=(req.concepto or "Comisión de reserva") + sufijo)
    return {"ok": True, "duplicada": False, "comision_centimos": comision,
            "promo_usado_centimos": promo_usado,
            "saldo_centimos": nuevo, "saldo_soles": nuevo / 100.0}


def _medio_pasarela(req: "LiquidacionOnlineReq") -> str:
    """Medio con el que la pasarela cobró una reserva (para el modelo 2)."""
    for m in (req.medio_pago, req.medio):
        m = (m or "").strip().lower()
        if m in ("yape", "tarjeta"):
            return m
    cargo = (req.charge_id or "").strip()
    if cargo:
        p = stores.pago_por_charge(cargo)
        m = (getattr(p, "medio", "") or "").strip().lower() if p else ""
        if m in ("yape", "tarjeta"):
            return m
    return "tarjeta"


_TIPOS_LIQ = ("liquidacion_online", "liquidacion_full")
# Tipos de fila que NO son un cobro al jugador (no pueden respaldar una liquidación).
_NO_COBRO = _TIPOS_LIQ + ("comision_reserva", "comision_deuda", "cobro_directo", "venta_producto",
                          "venta_bodega", "liquidacion_boleador", "devolucion_saldo")


def _verificar_cargo_liquidacion(req: "LiquidacionOnlineReq") -> str:
    """Seguridad C2 (auditoría 26-oct-2026): una liquidación online SOLO se
    acepta respaldada por un COBRO REAL registrado por el backend (`/pagos/cobrar`,
    `cobro_web`, pasarela hospedada): antes el APK mandaba dueño + monto + id y
    cualquiera con la X-App-Key se fabricaba un "por recibir" que el lote BCP
    pagaba. Devuelve "" (verificado), "revision" (APK viejo sin `charge_id`:
    se registra EN REVISIÓN y el lote no la paga hasta que el operador la
    apruebe) o un código de error (cargo falso / ya usado / monto mayor)."""
    if str(stores.config.get("liq_exige_cargo", "1")).strip() not in ("1", "true", "on"):
        return ""
    cid = (req.charge_id or "").strip()
    if not cid:
        return "revision"
    p = stores.pago_por_charge(cid)
    if p is None or p.estado != "aprobado" or p.tipo in _NO_COBRO:
        return "cargo_no_verificado"
    if any(x.tipo in _TIPOS_LIQ and x.cargo_id == cid and x.culqi_charge_id != req.reserva_id
           for x in stores.pagos):
        return "cargo_ya_liquidado"
    # Con PUNTOS el jugador paga S/ 3 menos y el dueño recibe el precio completo.
    tolerancia = 300 if moneda_iso(req.moneda) == "PEN" else 0
    if _soles_a_centimos(req.monto_soles) > int(p.monto_centimos or 0) + tolerancia:
        return "monto_mayor_al_cargo"
    return ""


@router.post("/liquidacion-online", dependencies=_APP)
def post_liquidacion_online(req: LiquidacionOnlineReq) -> dict:
    """Ver `_liquidacion_online` (contabilidad) y `_verificar_cargo_liquidacion`
    (respaldo por un cobro real)."""
    ver = _verificar_cargo_liquidacion(req)
    if ver not in ("", "revision"):
        print(f"[liquidacion] RECHAZADA {req.reserva_id} dueño={req.dueno_id} cargo={req.charge_id!r}: {ver}", flush=True)
        return {"ok": False, "error": ver}
    out = _liquidacion_online(req)
    if ver == "revision" and not out.get("duplicada"):
        for x in stores.pagos:
            if x.tipo in _TIPOS_LIQ and x.culqi_charge_id == req.reserva_id and x.estado == "aprobado":
                x.estado = "en_revision"
        out["en_revision"] = True
    return out


class ReembolsoAppReq(BaseModel):
    charge_id: str = ""
    referencia: str = ""          # id local del APK (auditoría)
    monto_soles: float = 0
    motivo: str = ""


@router.post("/reembolso-app", dependencies=_APP)
def post_reembolso_app(req: ReembolsoAppReq, request: Request) -> dict:
    """C2 (auditoría 26-oct-2026): el APK cobró y el turno lo ganó otro. Antes
    el "reembolso" quedaba SOLO en el teléfono; ahora el backend lo hace:
    - el cobro debe ser REAL, del usuario VERIFICADO (token) y sin una
      liquidación ligada (si la hay, la reserva sí existió: no se devuelve);
    - Culqi devuelve el monto cobrado (todo); idempotente por cargo.
    Si no se puede automatizar (sin cargo, otra pasarela, falla), queda un
    `reembolso_manual` pendiente para el operador. Siempre 200: el APK limpia
    su cola."""
    import auth_usuario
    email = auth_usuario.usuario_de(request, request.headers.get("X-User-Token"))
    if not email:
        raise HTTPException(status_code=401, detail="sesion_requerida")
    cid = (req.charge_id or "").strip()
    p = stores.pago_por_charge(cid) if cid else None

    def manual(motivo: str) -> dict:
        clave = f"rm:{cid or req.referencia}"
        if stores.pago_por_charge(clave) is None:
            stores.registrar_pago(tipo="reembolso_manual", monto_centimos=_soles_a_centimos(max(req.monto_soles, 0)),
                                  moneda="PEN", estado="pendiente", email=email, culqi_charge_id=clave,
                                  concepto=f"{req.motivo[:80]} · {motivo}"[:160])
        print(f"[reembolso-app] MANUAL {clave} {email}: {motivo}", flush=True)
        return {"ok": True, "manual": True, "motivo": motivo}

    if p is None or (p.email or "").strip().lower() != email:
        return manual("cargo_no_verificado")
    if p.estado == "reembolsado":
        return {"ok": True, "duplicado": True}
    if any(x.tipo in _TIPOS_LIQ and x.cargo_id == cid and x.estado in ("aprobado", "en_revision") for x in stores.pagos):
        return manual("cargo_con_reserva")
    if not cid.startswith("chr_") or p.estado != "aprobado":
        return manual("no_automatico")
    r = culqi.reembolsar(charge_id=cid, monto_centimos=int(p.monto_centimos))
    if not r.get("ok"):
        return manual(f"culqi:{r.get('error')}")
    p.estado = "reembolsado"
    return {"ok": True, "reembolsado": True, "refund_id": r.get("refund_id")}


@router.post("/liquidacion/{reserva_id}/aprobar-revision", dependencies=[Depends(_require_admin)])
def post_aprobar_liquidacion_revision(reserva_id: str) -> dict:
    """OPERADOR: aprueba una liquidación que llegó SIN cobro ligado (APK viejo)
    después de comprobar el cobro en el panel de Culqi; recién ahí entra al lote."""
    n = 0
    for x in stores.pagos:
        if x.tipo in _TIPOS_LIQ and x.culqi_charge_id == reserva_id and x.estado == "en_revision":
            x.estado = "aprobado"
            n += 1
    if not n:
        raise HTTPException(status_code=404, detail="no_en_revision")
    return {"ok": True, "aprobadas": n}


def _liquidacion_online(req: LiquidacionOnlineReq) -> dict:
    """Reserva pagada ONLINE, modelo **BILLETERA-FIRST**:

    - Si el dueño tiene SALDO suficiente: la comisión sale de su **billetera
      prepago** (movimiento `comision_reserva`, saldo −) y el dueño recibe el
      **BRUTO completo** por recibir (`liquidacion_full`, neto = bruto). Así la
      billetera es la fuente de la comisión y el dueño cobra el 100%.
    - Si NO le alcanza el saldo: fallback → la comisión se toma de la
      **transacción** (neto por recibir, `liquidacion_online`) y se avisa que
      recargue (`requiere_recarga`).

    Idempotente por `reserva_id`."""
    bruto = _soles_a_centimos(req.monto_soles)
    iso = moneda_iso(req.moneda)
    comision = comision_centimos(req.monto_soles, iso)
    # Tarifa de BILLETERA (configurable en la torre, puede ser menor): es la que
    # aplica cuando la comisión sale del saldo.
    com_saldo = comision_saldo_centimos(req.monto_soles, iso)
    ya = stores.pago_por_charge(req.reserva_id)
    if ya is not None and ya.tipo in ("liquidacion_online", "liquidacion_full"):
        d = _liquidacion_dict(ya)
        return {"ok": True, "duplicada": True,
                "fuente": "saldo" if ya.tipo == "liquidacion_full"
                else "transaccion",
                "bruto_centimos": ya.monto_centimos,
                "comision_centimos": round(d["comision_soles"] * 100),
                "neto_centimos": round(d["neto_soles"] * 100)}

    if _mn.es_modelo_2():
        # MODELO 2: el dueño recibe el precio menos su parte de la pasarela y
        # su comisión; se descuenta de la TRANSACCIÓN (no del saldo) y queda
        # CONGELADO en el pago (si el operador cambia los % después, esta
        # reserva no cambia).
        desc = _mn.descuento_dueno_centimos(bruto, iso, _medio_pasarela(req))
        stores.registrar_pago(
            tipo="liquidacion_online", cargo_id=(req.charge_id.strip() or None), monto_centimos=bruto, moneda=iso,
            **_cargo_kw(req), estado="aprobado", dueno_id=req.dueno_id, culqi_charge_id=req.reserva_id,
            concepto=req.concepto or "Reserva online", medio=req.medio.strip() or None,
            comision_centimos=desc, modelo_cobro="m2")
        return {"ok": True, "duplicada": False, "fuente": "transaccion", "modelo": "2",
                "bruto_centimos": bruto, "comision_centimos": desc, "neto_centimos": bruto - desc}

    saldo = stores.saldo_centimos(req.dueno_id)
    promo = stores.saldo_promo_centimos(req.dueno_id)
    if saldo + promo >= com_saldo:
        # BILLETERA-FIRST: comisión del saldo (el REGALO de bienvenida primero);
        # el dueño recibe el bruto completo.
        promo_usado, nuevo = stores.debitar_comision(req.dueno_id, com_saldo)
        sufijo = (" · cubierta por tu saldo de regalo 🎁"
                  if promo_usado >= com_saldo and com_saldo > 0 else
                  f" · {moneda_simbolo(iso)} {promo_usado / 100.0:.2f} de tu regalo 🎁"
                  if promo_usado > 0 else "")
        stores.registrar_pago(
            tipo="comision_reserva", monto_centimos=com_saldo, moneda=iso,
            estado="aprobado", dueno_id=req.dueno_id,
            culqi_charge_id=f"{req.reserva_id}_com", promo_centimos=promo_usado,
            concepto=f"Comisión · {req.concepto or 'Reserva online'}{sufijo}")
        stores.registrar_pago(
            tipo="liquidacion_full", cargo_id=(req.charge_id.strip() or None), monto_centimos=bruto, moneda=iso, **_cargo_kw(req),
            estado="aprobado", dueno_id=req.dueno_id,
            culqi_charge_id=req.reserva_id,
            concepto=req.concepto or "Reserva online",
            medio=req.medio.strip() or None)
        return {"ok": True, "duplicada": False, "fuente": "saldo",
                "bruto_centimos": bruto, "comision_centimos": com_saldo,
                "neto_centimos": bruto, "saldo_centimos": nuevo,
                "saldo_soles": nuevo / 100.0}

    # Sin saldo suficiente → comisión de la transacción (neto), como antes.
    stores.registrar_pago(
        tipo="liquidacion_online", cargo_id=(req.charge_id.strip() or None), monto_centimos=bruto, moneda=iso, **_cargo_kw(req),
        estado="aprobado", dueno_id=req.dueno_id,
        culqi_charge_id=req.reserva_id,
        concepto=req.concepto or "Reserva online",
        medio=req.medio.strip() or None)
    return {"ok": True, "duplicada": False, "fuente": "transaccion",
            "requiere_recarga": True, "bruto_centimos": bruto,
            "comision_centimos": comision, "neto_centimos": bruto - comision}


@router.get("/cancelaciones-web", dependencies=_ADMIN)
def get_cancelaciones_web(pendientes: bool = False) -> dict:
    """Torre: cancelaciones hechas desde la web con el estado de su reembolso.
    `reembolso` = reembolsado | fallo (Culqi rechazó, atender a mano) | manual
    (pagó en el app: el operador devuelve) | sin_reembolso (<6 h) | no_aplica
    (pago en la cancha). `deuda_dueno_centimos` > 0 = el dueño ya había
    cobrado su liquidación y hay que descontárselo en la siguiente."""
    def _pend(c: dict) -> bool:
        return c.get("reembolso") in ("fallo", "manual") or (c.get("deuda_dueno_centimos", 0) > 0 and not c.get("deuda_resuelta"))
    lst = [c for c in stores.cancelaciones_web if not pendientes or _pend(c)]
    # Pendientes primero; dentro de cada grupo, las más recientes arriba.
    lst = sorted(lst, key=lambda c: c.get("creado_en", ""), reverse=True)
    lst = sorted(lst, key=lambda c: not _pend(c))
    return {"cancelaciones": lst, "total": len(lst), "pendientes": sum(1 for c in stores.cancelaciones_web if _pend(c))}


class ResolverCancelacionReq(BaseModel):
    accion: str          # devuelto (reembolso manual/fallido hecho a mano) | descontado (deuda del dueño aplicada)
    referencia: str = ""  # nº de operación / nota


@router.post("/cancelaciones-web/{cid}/resolver", dependencies=_ADMIN)
def post_resolver_cancelacion_web(cid: int, req: ResolverCancelacionReq) -> dict:
    """Torre: cierra lo que quedó a mano en una cancelación web.
    `devuelto` → el operador ya devolvió la plata (reembolso `manual` o
    `fallo`) → `reembolsado_manual`. `descontado` → la deuda del dueño (ya se
    le había liquidado) se descontó en su siguiente pago → `deuda_resuelta` y
    el pago `ajuste_cancelacion` pasa a `aplicado`."""
    from db.store import ahora as _ahora
    for c in stores.cancelaciones_web:
        if int(c.get("id", 0)) != cid:
            continue
        acc = (req.accion or "").strip()
        if acc == "devuelto":
            if c.get("reembolso") not in ("manual", "fallo"):
                return {"ok": False, "error": "no_pendiente"}
            c["reembolso"] = "reembolsado_manual"
            c["resuelto_en"] = _ahora().isoformat()
            c["referencia"] = (req.referencia or "").strip()[:200]
            return {"ok": True, "reembolso": c["reembolso"]}
        if acc == "descontado":
            if not c.get("deuda_dueno_centimos") or c.get("deuda_resuelta"):
                return {"ok": False, "error": "sin_deuda"}
            c["deuda_resuelta"] = True
            c["deuda_resuelta_en"] = _ahora().isoformat()
            c["deuda_referencia"] = (req.referencia or "").strip()[:200]
            aj = stores.pago_por_charge(f"{(c.get('ids') or [''])[0]}_ajuste")
            if aj is not None and aj.tipo == "ajuste_cancelacion":
                aj.estado = "aplicado"
            return {"ok": True, "deuda_resuelta": True}
        return {"ok": False, "error": "accion_invalida"}
    return {"ok": False, "error": "no_encontrada"}


@router.post("/venta", dependencies=_APP)
def post_venta(req: VentaProductoReq) -> dict:
    """MARKETPLACE: registra una VENTA de producto pagada online. El comprador ya
    le pagó a Pichangol (Culqi, vía /pagos/cobrar); aquí se descuenta la comisión
    y el NETO queda como "por recibir" del vendedor (misma contabilidad que una
    reserva online). Idempotente por `venta_id`."""
    from db.store import Venta, ahora  # local para no ensuciar el import global

    bruto = _soles_a_centimos(req.monto_soles)
    iso = moneda_iso(req.moneda)
    comision = comision_centimos(req.monto_soles, iso)
    ya = stores.pago_por_charge(req.venta_id)
    if req.apartado_id.strip():
        _stock.marcar_vendido(req.apartado_id, req.comprador_email)
    if ya is not None and ya.tipo == "venta_producto":
        com = comision_centimos(ya.monto_centimos / 100.0, ya.moneda)
        return {"ok": True, "duplicada": True, "bruto_centimos": ya.monto_centimos,
                "comision_centimos": com, "neto_centimos": ya.monto_centimos - com}
    stores.registrar_pago(
        tipo="venta_producto", cargo_id=(req.charge_id.strip() or None), monto_centimos=bruto, moneda=iso,
        estado="aprobado", dueno_id=req.vendedor_id,
        culqi_charge_id=req.venta_id,
        concepto=req.concepto or "Venta de producto (marketplace)")
    # Crea la ORDEN (escrow): retenida hasta que el comprador confirme recepción.
    stores.ventas.append(Venta(
        id=stores.next_id("venta"),
        producto_id=req.producto_id,
        producto_nombre=req.producto_nombre or (req.concepto or "Producto"),
        comprador_email=req.comprador_email.strip().lower(),
        comprador_nombre=req.comprador_nombre.strip(),
        vendedor_email=req.vendedor_id.strip().lower(),
        vendedor_nombre=req.vendedor_nombre.strip(),
        monto_soles=req.monto_soles, moneda=iso,
        creado_en=ahora(), estado="pagado"))
    return {"ok": True, "duplicada": False, "bruto_centimos": bruto,
            "comision_centimos": comision, "neto_centimos": bruto - comision}


class ApartarReq(BaseModel):
    apartado_id: str           # id del intento de compra (idempotencia)
    producto_id: str = ""
    email: str                 # comprador


@router.post("/venta/apartar", dependencies=_APP)
def post_venta_apartar(req: ApartarReq,
                       x_user_token: str | None = Header(default=None)) -> dict:
    """MARKETPLACE (APK): aparta 1 unidad ANTES de `PagoTarjeta.cobrar` con el
    mismo UPDATE atómico que la web (`pagos/stock_productos.py`). Idempotente
    por `apartado_id`. {ok:false, error:agotado, mensaje:"Se agotó…"} si ya no
    hay; nada se cobró."""
    email = req.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    _require_usuario(email, x_user_token)
    return _stock.apartar(req.apartado_id, req.producto_id, email)


@router.post("/venta/devolver", dependencies=_APP)
def post_venta_devolver(req: ApartarReq,
                        x_user_token: str | None = Header(default=None)) -> dict:
    """El cobro no pasó (rechazado / cancelado): la unidad vuelve al stock. Una
    sola vez por `apartado_id` (idempotente)."""
    email = req.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    _require_usuario(email, x_user_token)
    return _stock.devolver(req.apartado_id, email)


def liberar_apartados_vencidos() -> int:
    """Cron: devuelve al stock lo apartado por un APK que nunca cobró."""
    return _stock.liberar_vencidos()


# ── PAÍS DE CASA (billetera) compartido app ↔ web ────────────────────────────
# Mismo dato que escribe la web en Perfil → Mi país (`web/jugador_billetera.
# cambiar_mi_pais`): `stores.clientes_pago[correo]["pais_casa" | "pais_casa_en"]`.
_PAISES_CASA = ("PE", "BO", "EC")


class PaisCasaReq(BaseModel):
    email: str
    iso: str


def _puede_cambiar_pais(email: str) -> bool:
    return stores.saldo_centimos(email) <= 0 and stores.saldo_promo_centimos(email) <= 0


@router.get("/pais-casa/{email}", dependencies=_APP)
def get_pais_casa(email: str, x_user_token: str | None = Header(default=None)) -> dict:
    """País de casa guardado en el backend (el mismo que ve la web)."""
    e = email.strip().lower()
    if not e:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    _require_usuario(e, x_user_token)
    f = stores.clientes_pago.get(e) or {}
    iso = str(f.get("pais_casa") or "").upper()
    return {"pais_casa": iso if iso in _PAISES_CASA else "",
            "pais_casa_en": f.get("pais_casa_en") or "",
            "puede_cambiar": _puede_cambiar_pais(e)}


@router.post("/pais-casa", dependencies=_APP)
def post_pais_casa(req: PaisCasaReq, x_user_token: str | None = Header(default=None)) -> dict:
    """= `AppState.cambiarPaisCasa` / `POST /web/mi-pais`: SOLO con saldo real y
    regalo en 0 (cambiar la moneda con plata adentro sería convertir S/ en $
    por decreto)."""
    e = req.email.strip().lower()
    iso = req.iso.strip().upper()
    if not e or iso not in _PAISES_CASA:
        raise HTTPException(status_code=400, detail="datos_invalidos")
    _require_usuario(e, x_user_token)
    ficha = stores.clientes_pago.setdefault(e, {})
    if str(ficha.get("pais_casa") or "").upper() == iso:
        return {"ok": True, "iso": iso, "pais_casa_en": ficha.get("pais_casa_en") or "", "sin_cambio": True}
    if not _puede_cambiar_pais(e):
        return {"ok": False, "error": "tiene_saldo",
                "mensaje": "Tienes saldo en tu billetera. Para cambiar tu país primero úsalo o solicita su liquidación."}
    ficha["pais_casa"] = iso
    ficha["pais_casa_en"] = datetime.now(timezone.utc).isoformat()
    return {"ok": True, "iso": iso, "pais_casa_en": ficha["pais_casa_en"]}


# ------ Servicios de marketing (landing/redes): SUSCRIPCIÓN recurrente --------
# Se debita del mismo saldo prepago del dueño (Culqi). Precios editables en la
# torre de control (config). Catálogo:
_SERVICIOS = {
    "landing": ("Landing web", "servicio_landing_soles",
                "Tu página web para difundir la academia/cancha."),
    "redes": ("Manejo de redes", "servicio_redes_soles",
              "Community manager con IA: creamos tu contenido y lo publicamos en "
              "tu Instagram/Facebook si conectas tus cuentas (o lo compartes con "
              "un tap)."),
    "presencia": ("Presencia digital", "servicio_presencia_soles",
                  "Landing + manejo de redes, todo incluido."),
}

# Servicios RETIRADOS del catálogo pero reconocidos para mostrar suscripciones
# antiguas: "Gestión de redes" se unificó dentro de "Manejo de redes".
_SERVICIOS_LEGACY = {"gestion": "Manejo de redes"}


def _nombre_servicio(clave: str) -> str:
    if clave in _SERVICIOS:
        return _SERVICIOS[clave][0]
    return _SERVICIOS_LEGACY.get(clave, "?")


# "Presencia digital" es un PAQUETE que engloba landing + manejo de redes.
INCLUYE_SERVICIOS = {"presencia": ("landing", "redes")}


def _plan_mayor_activo(academia_id: str, servicio: str) -> str | None:
    """Devuelve el plan MAYOR activo de la academia que ya incluye `servicio`
    (p.ej. 'presencia' incluye 'landing'), o None."""
    for s in stores.suscripciones.values():
        if s.get("academia_id") != academia_id:
            continue
        if s.get("estado") not in ("activa", "pendiente_pago"):
            continue
        if servicio in INCLUYE_SERVICIOS.get(s.get("servicio"), ()):
            return s.get("servicio")
    return None


def _servicio_soles(clave: str, tipo: str | None = None) -> float:
    """Precio mensual del servicio. Con `tipo='club'` usa el override por tipo si
    está configurado (>0); si no, cae al precio base (academia). El negocio
    unificado ('mixto') usa el precio base."""
    try:
        base = float(stores.cfg(_SERVICIOS[clave][1]))
    except (KeyError, TypeError, ValueError):
        return 0.0
    if tipo == "club":
        try:
            override = stores.cfg(f"{_SERVICIOS[clave][1]}_club").strip()
            if override:
                v = float(override)
                if v > 0:
                    return v
        except (KeyError, TypeError, ValueError):
            pass
    return base


def _mas_un_mes(d: datetime) -> datetime:
    """Fecha + 1 mes (día tope 28 para no desbordar en meses cortos)."""
    m = d.month + 1
    y = d.year + (1 if m > 12 else 0)
    m = m - 12 if m > 12 else m
    return d.replace(year=y, month=m, day=min(d.day, 28))


def _sub_dict(s: dict) -> dict:
    serv = s.get("servicio")
    return {
        "academia_id": s.get("academia_id"),
        "servicio": serv,
        "nombre": _nombre_servicio(serv),
        "monto_soles": s.get("monto_centimos", 0) / 100.0,
        "estado": s.get("estado"),
        "proximo_cobro": s.get("proximo_cobro"),
        "ultimo_cobro": s.get("ultimo_cobro"),
    }


class ContratarServicioReq(BaseModel):
    dueno_id: str
    academia_id: str
    servicio: str
    tipo: str | None = None  # 'academia' | 'club' | 'mixto' (Fase 3: precio por tipo)


class CancelarServicioReq(BaseModel):
    academia_id: str
    servicio: str


@router.get("/servicios/planes")
def get_servicios_planes(tipo: str | None = None) -> dict:
    """Catálogo de servicios de marketing con su precio mensual (público). Con
    `tipo=club` devuelve la tarifa del club si la torre de control la configuró;
    academia/mixto usan la tarifa base."""
    return {"planes": [
        {"clave": k, "nombre": nom, "desc": desc,
         "soles": _servicio_soles(k, tipo)}
        for k, (nom, _cfg, desc) in _SERVICIOS.items()
    ]}


@router.post("/servicios/contratar", dependencies=_APP)
def post_contratar_servicio(req: ContratarServicioReq) -> dict:
    """Contrata un servicio: cobra el 1.er mes del SALDO del dueño y deja la
    suscripción activa con su próximo cobro. Si no hay saldo, devuelve
    falta_saldo (el APK lo manda a recargar)."""
    if req.servicio not in _SERVICIOS:
        raise HTTPException(status_code=400, detail="servicio_invalido")
    # Ya cubierto por un plan mayor (p.ej. Presencia incluye Landing/Manejo):
    # no se cobra de nuevo.
    mayor = _plan_mayor_activo(req.academia_id, req.servicio)
    if mayor:
        return {"ok": False, "incluido": True, "por": mayor,
                "nombre_por": _nombre_servicio(mayor)}
    monto = _soles_a_centimos(_servicio_soles(req.servicio, req.tipo))
    saldo = stores.saldo_centimos(req.dueno_id)
    if saldo < monto:
        return {"ok": False, "falta_saldo": True, "requerido_centimos": monto,
                "requerido_soles": monto / 100.0,
                "saldo_centimos": saldo, "saldo_soles": saldo / 100.0}
    nuevo = stores.debitar(req.dueno_id, monto)
    ahora = datetime.now(timezone.utc)
    clave = f"{req.academia_id}:{req.servicio}"
    stores.suscripciones[clave] = {
        "academia_id": req.academia_id, "dueno_id": req.dueno_id,
        "servicio": req.servicio, "monto_centimos": monto, "estado": "activa",
        "creado_en": ahora.isoformat(), "ultimo_cobro": ahora.isoformat(),
        "proximo_cobro": _mas_un_mes(ahora).isoformat(),
    }
    stores.registrar_pago(
        # Servicios Pichangol (oculto, `kServiciosPichangolActivo`): tarifa
        # en soles y débito automático con Culqi → solo Perú por ahora.
        tipo="suscripcion", monto_centimos=monto, moneda="PEN",
        estado="aprobado", dueno_id=req.dueno_id,
        concepto=f"Suscripción {req.servicio} · {req.academia_id}")
    # Al contratar un PAQUETE (Presencia), cancela los planes que engloba para
    # que no haya doble cobro.
    canceladas = []
    for incl in INCLUYE_SERVICIOS.get(req.servicio, ()):
        s = stores.suscripciones.get(f"{req.academia_id}:{incl}")
        if s and s.get("estado") in ("activa", "pendiente_pago"):
            s["estado"] = "cancelada"
            canceladas.append(incl)
    return {"ok": True, "suscripcion": _sub_dict(stores.suscripciones[clave]),
            "reemplaza": canceladas,
            "saldo_centimos": nuevo, "saldo_soles": nuevo / 100.0}


@router.post("/servicios/cancelar", dependencies=_APP)
def post_cancelar_servicio(req: CancelarServicioReq) -> dict:
    """Cancela la renovación (no reembolsa el mes en curso)."""
    s = stores.suscripciones.get(f"{req.academia_id}:{req.servicio}")
    if not s:
        return {"ok": False, "error": "no_existe"}
    s["estado"] = "cancelada"
    return {"ok": True, "suscripcion": _sub_dict(s)}


@router.get("/servicios/estado/{academia_id}", dependencies=_APP)
def get_servicios_estado(academia_id: str) -> dict:
    """Suscripciones de una academia (para el panel del dueño)."""
    subs = [_sub_dict(s) for s in stores.suscripciones.values()
            if s.get("academia_id") == academia_id]
    return {"academia_id": academia_id, "suscripciones": subs}


@router.get("/servicios/todas", dependencies=_ADMIN)
def get_servicios_todas() -> dict:
    """Todas las suscripciones + MRR (para la torre de control)."""
    subs = [_sub_dict(s) for s in stores.suscripciones.values()]
    activas = [s for s in subs if s["estado"] == "activa"]
    return {"suscripciones": subs, "activas": len(activas),
            "mrr_soles": round(sum(s["monto_soles"] for s in activas), 2)}


def _renovar_ok(s: dict, ahora: datetime) -> None:
    s["ultimo_cobro"] = ahora.isoformat()
    s["proximo_cobro"] = _mas_un_mes(ahora).isoformat()
    s["estado"] = "activa"


def procesar_renovaciones() -> dict:
    """Renueva las suscripciones vencidas. Orden de cobro:
    1) SALDO prepago del dueño; 2) si no alcanza, la TARJETA de débito automático
    guardada de la academia (Culqi). Si ninguna funciona → 'pendiente_pago'.
    La usan el endpoint /servicios/cobrar-vencidas y el cron interno."""
    ahora = datetime.now(timezone.utc)
    cobradas = por_tarjeta = pendientes = 0
    for s in stores.suscripciones.values():
        if s.get("estado") not in ("activa", "pendiente_pago"):
            continue
        prox = s.get("proximo_cobro")
        try:
            venc = datetime.fromisoformat(prox) if prox else None
        except (TypeError, ValueError):
            venc = None
        if venc is not None and venc > ahora:
            continue
        monto = s.get("monto_centimos", 0)
        aca = s.get("academia_id")
        concepto = f"Suscripción {s['servicio']} · {aca}"
        # 1) Saldo prepago.
        if stores.saldo_centimos(s["dueno_id"]) >= monto:
            stores.debitar(s["dueno_id"], monto)
            stores.registrar_pago(
                # Servicios Pichangol: tarifa en soles (solo Perú, ver contratar).
                tipo="suscripcion", monto_centimos=monto, moneda="PEN",
                estado="aprobado", dueno_id=s["dueno_id"], concepto=concepto)
            _renovar_ok(s, ahora)
            cobradas += 1
            continue
        # 2) Tarjeta de débito automático guardada.
        metodo = stores.metodo_suscripcion.get(aca)
        if metodo and metodo.get("card_id") and culqi.disponible():
            r = culqi.crear_cargo(
                token=metodo["card_id"], monto_centimos=monto,
                email=metodo.get("email") or "", descripcion=concepto,
                metadata={"tipo": "suscripcion", "academia_id": aca},
                cliente=_cliente_de(metodo.get("email") or ""))
            if r.get("ok"):
                stores.registrar_pago(
                    # Cargo de Culqi: siempre en soles.
                    tipo="suscripcion", monto_centimos=monto, moneda="PEN",
                    estado="aprobado", dueno_id=s["dueno_id"],
                    culqi_charge_id=r.get("charge_id"),
                    concepto=concepto + " (tarjeta)")
                _renovar_ok(s, ahora)
                por_tarjeta += 1
                continue
        s["estado"] = "pendiente_pago"
        pendientes += 1
    return {"ok": True, "cobradas": cobradas, "por_tarjeta": por_tarjeta,
            "pendientes": pendientes}


@router.post("/servicios/cobrar-vencidas", dependencies=_ADMIN)
def post_cobrar_vencidas() -> dict:
    """Dispara la renovación de suscripciones vencidas (torre de control). El cron
    interno hace lo mismo automáticamente."""
    return procesar_renovaciones()


class MetodoSuscripcionReq(BaseModel):
    academia_id: str
    token: str                 # tkn_ (tarjeta tokenizada en el APK)
    email: str
    nombre: str = ""
    apellido: str = ""


def _metodo_sus_publico(m: dict | None) -> dict:
    if not m:
        return {"tiene_tarjeta": False}
    return {"tiene_tarjeta": True, "marca": m.get("marca"),
            "ultimos4": m.get("ultimos4")}


@router.get("/servicios/metodo/{academia_id}", dependencies=_APP)
def get_metodo_suscripcion(academia_id: str) -> dict:
    """¿La academia tiene tarjeta de débito automático? (enmascarada)."""
    return _metodo_sus_publico(stores.metodo_suscripcion.get(academia_id))


@router.post("/servicios/metodo", dependencies=_APP)
def set_metodo_suscripcion(req: MetodoSuscripcionReq) -> dict:
    """Guarda la tarjeta de débito automático de una academia (Culqi One-Click):
    crea/reusa el customer, convierte el token en tarjeta permanente (crd_) y la
    guarda con el email para cobrarla en cada renovación."""
    if not culqi.disponible():
        raise HTTPException(status_code=503, detail="pagos_no_configurados")
    key = f"aca:{req.academia_id}"
    stores.recordar_cliente(req.email, nombre=req.nombre, apellido=req.apellido)
    cus = stores.customers.get(key)
    if not cus:
        rc = culqi.crear_customer(email=req.email, nombre=req.nombre,
                                  apellido=req.apellido)
        if not rc["ok"]:
            return {"ok": False, "error": rc.get("error", "no_se_pudo_crear_cliente")}
        cus = rc["customer_id"]
        stores.customers[key] = cus
    rcard = culqi.crear_card(customer_id=cus, token=req.token)
    if not rcard["ok"]:
        return {"ok": False, "error": rcard.get("error", "no_se_pudo_guardar_tarjeta")}
    stores.metodo_suscripcion[req.academia_id] = {
        "card_id": rcard["card_id"], "email": req.email,
        "marca": rcard["marca"], "ultimos4": rcard["ultimos4"]}
    return {"ok": True, **_metodo_sus_publico(stores.metodo_suscripcion[req.academia_id])}


@router.delete("/servicios/metodo/{academia_id}", dependencies=_APP)
def del_metodo_suscripcion(academia_id: str) -> dict:
    m = stores.metodo_suscripcion.pop(academia_id, None)
    if m and m.get("card_id"):
        culqi.eliminar_card(m["card_id"])  # best-effort
    return {"ok": True}


# ── Suscripción MENSUAL del ALUMNO (pago "mes a mes") ──────────────────────────
class SuscripcionAlumnoReq(BaseModel):
    alumno_id: str
    academia_id: str
    email: str
    token: str                 # tkn_ tokenizado en el APK (tarjeta del alumno)
    monto_soles: float         # mensualidad
    nombre: str = ""
    apellido: str = ""
    pais: str = "pe"
    concepto: str | None = None
    # Cobros AUTOMÁTICOS restantes (meses comprometidos menos el 1.º ya pagado).
    # None = indefinido (cobra hasta que el alumno cancele).
    cobros_restantes: int | None = None
    # CARRITO FAMILIAR (26-sep-2026): un `tkn_` de Culqi se usa UNA vez. Cuando el
    # titular matricula a varias personas mes a mes con un solo pago, la 1.ª
    # suscripción convierte el token en tarjeta (crd_) y las siguientes REUSAN
    # esa tarjeta indicando el alumno_id de la primera (misma cuenta pagadora).
    reusar_tarjeta_de: str = ""


def _suscripcion_alumno_publica(s: dict | None) -> dict:
    if not s:
        return {"activa": False}
    return {
        "activa": s.get("estado") == "activa",
        "estado": s.get("estado"),
        "monto_soles": s.get("monto_centimos", 0) / 100.0,
        "proximo_cobro": s.get("proximo_cobro"),
        "marca": s.get("marca"), "ultimos4": s.get("ultimos4"),
        # Cobros AUTOMÁTICOS ya realizados (sin contar el 1.er mes del signup).
        # La app lo usa para RECONCILIAR: marcar pagadas las cuotas cobradas.
        "cobros_hechos": int(s.get("cobros_hechos", 0)),
    }


@router.get("/matricula/suscripcion/{alumno_id}", dependencies=_APP)
def get_suscripcion_alumno(alumno_id: str) -> dict:
    """Estado de la suscripción mensual del alumno (enmascarada, sin tarjeta)."""
    return _suscripcion_alumno_publica(stores.suscripciones_alumno.get(alumno_id))


@router.post("/matricula/suscripcion", dependencies=_APP)
def post_suscripcion_alumno(req: SuscripcionAlumnoReq) -> dict:
    """Crea la suscripción MENSUAL del alumno (pago mes a mes): guarda su tarjeta
    (Culqi One-Click) y programa el próximo cobro a un mes. El 1.er mes lo cobró el
    APK aparte (con /matricula). El cron cobra los meses siguientes."""
    if not culqi.disponible():
        raise HTTPException(status_code=503, detail="pagos_no_configurados")
    # El token puede venir como tarjeta guardada (crd_) —se usa tal cual— o como
    # token temporal (tkn_) que hay que convertir en tarjeta permanente (crd_).
    previa = stores.suscripciones_alumno.get(req.reusar_tarjeta_de or "") if req.reusar_tarjeta_de else None
    if previa and previa.get("card_id") and (previa.get("email") or "").strip().lower() == (req.email or "").strip().lower():
        card_id, marca, ultimos4 = previa["card_id"], previa.get("marca", ""), previa.get("ultimos4", "")
    elif req.token.startswith("crd_"):
        card_id, marca, ultimos4 = req.token, "", ""
    else:
        key = f"al:{req.alumno_id}"
        cus = stores.customers.get(key)
        if not cus:
            rc = culqi.crear_customer(email=req.email, nombre=req.nombre,
                                      apellido=req.apellido)
            if not rc["ok"]:
                return {"ok": False, "error": rc.get("error", "no_se_pudo_crear_cliente")}
            cus = rc["customer_id"]
            stores.customers[key] = cus
        rcard = culqi.crear_card(customer_id=cus, token=req.token)
        if not rcard["ok"]:
            return {"ok": False, "error": rcard.get("error", "no_se_pudo_guardar_tarjeta")}
        card_id, marca, ultimos4 = rcard["card_id"], rcard["marca"], rcard["ultimos4"]
    ahora = datetime.now(timezone.utc)
    stores.recordar_cliente(req.email, nombre=req.nombre, apellido=req.apellido,
                            pais=(req.pais or "").upper())
    stores.suscripciones_alumno[req.alumno_id] = {
        "alumno_id": req.alumno_id, "academia_id": req.academia_id,
        "email": req.email, "card_id": card_id,
        "marca": marca, "ultimos4": ultimos4,
        "monto_centimos": _soles_a_centimos(req.monto_soles),
        "pais": req.pais, "estado": "activa",
        "concepto": req.concepto or "Mensualidad (mes a mes)",
        "creado_en": ahora.isoformat(),
        "proximo_cobro": _mas_un_mes(ahora).isoformat(),
        "cobros_restantes": req.cobros_restantes,
        "cobros_hechos": 0,
    }
    return {"ok": True, **_suscripcion_alumno_publica(
        stores.suscripciones_alumno[req.alumno_id])}


@router.delete("/matricula/suscripcion/{alumno_id}", dependencies=_APP)
def del_suscripcion_alumno(alumno_id: str) -> dict:
    """Cancela la suscripción mensual del alumno (deja de cobrar cada mes)."""
    s = stores.suscripciones_alumno.pop(alumno_id, None)
    if s and s.get("card_id"):
        culqi.eliminar_card(s["card_id"])  # best-effort
    return {"ok": True}


def procesar_renovaciones_alumnos() -> dict:
    """Cobra las MENSUALIDADES vencidas (alumnos con pago mes a mes) contra su
    tarjeta guardada (Culqi) y acredita el neto (menos comisión POS del país) a la
    academia como 'por recibir'. Fail-safe. La usa el cron interno."""
    ahora = datetime.now(timezone.utc)
    cobradas = pendientes = 0
    vencidas: list[dict] = []
    for s in stores.suscripciones_alumno.values():
        if s.get("estado") not in ("activa", "pendiente_pago"):
            continue
        prox = s.get("proximo_cobro")
        try:
            venc = datetime.fromisoformat(prox) if prox else None
        except (TypeError, ValueError):
            venc = None
        if venc is not None and venc > ahora:
            continue
        if not culqi.disponible() or not s.get("card_id"):
            s["estado"] = "pendiente_pago"
            pendientes += 1
            continue
        vencidas.append(s)
    # MES A MES AGRUPADO POR FAMILIA (fase 4 del cargo por servicio): las
    # mensualidades vencidas de la MISMA cuenta y la MISMA tarjeta se cobran
    # en UN solo cargo (a más personas, menos cargo por cabeza: una sola
    # cotización con `partes`). Si Culqi rechaza, el grupo entero queda
    # pendiente (no hay cobro parcial). Con la línea apagada el cargo es 0 y
    # solo cambia que el pago familiar es uno.
    grupos: dict[tuple, list[dict]] = {}
    for s in vencidas:
        grupos.setdefault(((s.get("email") or "").strip().lower(), str(s.get("card_id"))), []).append(s)
    for (email, card), grupo in grupos.items():
        montos = [int(x.get("monto_centimos", 0) or 0) for x in grupo]
        base = sum(montos)
        cot = cotizacion_para("academias", "PEN", base, medio=None,
                              deporte="", partes=(montos if len(grupo) > 1 else None))
        if len(grupo) == 1:
            concepto = grupo[0].get("concepto") or "Mensualidad"
        else:
            concepto = f"{len(grupo)} mensualidades · pago familiar"
        r = culqi.crear_cargo(
            token=card, monto_centimos=cot.total_centimos,
            email=email, descripcion=(concepto + (" + cargo por servicio" if cot.cargo_centimos else ""))[:80],
            metadata={"tipo": "mensualidad_alumno", "academia_id": grupo[0].get("academia_id"),
                      "alumno_id": grupo[0].get("alumno_id"), "alumnos": len(grupo),
                      "cargo_servicio_centimos": cot.cargo_centimos},
            cliente=_cliente_de(email))
        if not r.get("ok"):
            for s in grupo:
                s["estado"] = "pendiente_pago"
                pendientes += 1
            continue
        charge_id = str(r.get("charge_id") or "")
        reparto = _cs.repartir(cot.cargo_centimos, montos)
        for k, s in enumerate(grupo):
            monto = montos[k]
            aca = s.get("academia_id")
            pct = _comision_matricula_pct(s.get("pais"))
            comision = int(round(monto * pct / 100.0))
            conc = (s.get("concepto") or "Mensualidad") + " (mes a mes)"
            if len(grupo) > 1:
                conc += f" · pago familiar {k + 1}/{len(grupo)}"
            if reparto[k]:
                conc += f" · cargo por servicio S/ {reparto[k] / 100.0:.2f}"
            stores.registrar_pago(
                # Débito automático con tarjeta de Culqi: siempre en soles.
                tipo="matricula_online", monto_centimos=monto, moneda="PEN",
                estado="aprobado", dueno_id=aca,
                # La 1.ª fila lleva el chr_ real (sinceramiento con Culqi); las
                # demás un sufijo para no chocar en `pago_por_charge`.
                culqi_charge_id=charge_id if k == 0 else f"{charge_id}#{k}",
                cargo_id=charge_id or None, comision_centimos=comision,
                cargo_servicio_centimos=reparto[k],
                cargo_desglose=(list(cot.desglose) if (k == 0 and cot.desglose) else None),
                cargo_ajuste_centimos=(cot.ajuste_seguridad_centimos if k == 0 else 0),
                concepto=conc)
            s["ultimo_cobro"] = ahora.isoformat()
            s["proximo_cobro"] = _mas_un_mes(ahora).isoformat()
            s["cobros_hechos"] = int(s.get("cobros_hechos", 0)) + 1
            # Descuenta los cobros comprometidos; al llegar a 0, se completa
            # (deja de cobrar). None = indefinido (sigue hasta cancelar).
            rest = s.get("cobros_restantes")
            if rest is not None:
                rest = int(rest) - 1
                s["cobros_restantes"] = rest
                s["estado"] = "completada" if rest <= 0 else "activa"
            else:
                s["estado"] = "activa"
            cobradas += 1
        if cot.cargo_centimos or len(grupo) > 1:
            print(f"[mes-a-mes] {email} {len(grupo)} mensualidad(es) base={base} cargo={cot.cargo_centimos} "
                  f"total={cot.total_centimos} charge={charge_id}", flush=True)
    return {"ok": True, "cobradas": cobradas, "pendientes": pendientes}


@router.post("/matricula/cobrar-vencidas", dependencies=_ADMIN)
def post_cobrar_mensualidades() -> dict:
    """Dispara el cobro de mensualidades vencidas (torre de control). El cron
    interno hace lo mismo automáticamente."""
    return procesar_renovaciones_alumnos()


# ------ Comisión por COBRO DIGITAL de matrícula (tarifa "tipo POS") ----------
# El alumno paga el precio limpio por la app; la academia absorbe una comisión
# única por país (editable en la torre de control). Efectivo = 0% (no pasa por
# aquí). El NETO (bruto − comisión) queda como "por recibir" de la academia.
_PAISES_COMISION = ("pe", "ec", "bo")


def _comision_matricula_pct(pais: str | None) -> float:
    iso = (pais or "pe").strip().lower()
    if iso not in _PAISES_COMISION:
        iso = "pe"
    try:
        return max(0.0, float(stores.cfg(f"comision_matricula_pct_{iso}")))
    except (TypeError, ValueError):
        return 0.0


class MatriculaReq(BaseModel):
    academia_id: str          # la academia (su billetera/“por recibir”)
    monto_soles: float        # lo que pagó el alumno (precio limpio)
    matricula_id: str         # idempotencia: no registrar 2 veces
    pais: str = "pe"
    concepto: str | None = None
    charge_id: str = ""       # cargo de Culqi del pago (comisión real de la pasarela)
    # CARGO POR SERVICIO que pagó el cliente además del precio (27-sep-2026,
    # `pagos/cargo_servicio.py`): céntimos, desglose congelado y ajuste de la
    # red de seguridad. 0/vacío = APK/web sin cargo (o línea apagada).
    cargo_servicio_centimos: int = 0
    cargo_desglose: list = []
    cargo_ajuste_centimos: int = 0


@router.get("/comision-matricula")
def get_comision_matricula(pais: str = "pe") -> dict:
    """Tarifa (%) por cobro digital de matrícula para un país. Público: el APK la
    muestra al profe ('es como tu POS'). Efectivo = 0%."""
    return {"pais": pais, "pct": _comision_matricula_pct(pais)}


@router.post("/matricula", dependencies=_APP)
def post_matricula(req: MatriculaReq) -> dict:
    """Registra un cobro digital de matrícula: congela la comisión del país y deja
    el NETO como 'por recibir' de la academia. Idempotente por matricula_id. El
    alumno ya pagó el bruto a Pichangol (Culqi); esto es la contabilidad del neto
    que se le debe a la academia."""
    bruto = _soles_a_centimos(req.monto_soles)
    pct = _comision_matricula_pct(req.pais)
    comision = int(round(bruto * pct / 100.0))
    ya = stores.pago_por_charge(req.matricula_id)
    if ya is not None and ya.tipo == "matricula_online":
        return {"ok": True, "duplicada": True, "bruto_centimos": ya.monto_centimos,
                "comision_centimos": ya.comision_centimos,
                "neto_centimos": ya.monto_centimos - ya.comision_centimos,
                "pct": pct}
    stores.registrar_pago(
        # El cobro entra por la pasarela del país (Culqi PEN · PayPhone USD ·
        # Libélula BOB): se registra en la moneda de ese país.
        tipo="matricula_online", monto_centimos=bruto, moneda=_moneda_pais(req.pais),
        estado="aprobado", dueno_id=req.academia_id,
        culqi_charge_id=req.matricula_id, comision_centimos=comision,
        cargo_id=(req.charge_id.strip() or None), **_cargo_kw(req),
        concepto=req.concepto or "Matrícula (cobro digital)")
    return {"ok": True, "duplicada": False, "bruto_centimos": bruto,
            "comision_centimos": comision, "neto_centimos": bruto - comision,
            "pct": pct}


def _parse_utc(s: str | None) -> datetime | None:
    """Parsea una fecha ISO (query param) a UTC-aware para comparar con
    creado_en. Si no trae zona, asume UTC. Devuelve None si no se puede."""
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s)
        return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d
    except ValueError:
        return None


@router.get("/matricula/resumen/{academia_id}", dependencies=_APP)
def get_matricula_resumen(academia_id: str, desde: str | None = None,
                          hasta: str | None = None) -> dict:
    """Resumen de cobros digitales de matrícula de una academia (para el reporte
    del profe): bruto, comisión y neto acumulados por cobro por la app. Con
    [desde]/[hasta] (ISO) filtra por fecha del cobro, para que cuadre con el
    período que muestran las tarjetas de arriba (Este mes / Mes pasado / …)."""
    d0, d1 = _parse_utc(desde), _parse_utc(hasta)
    ms = [p for p in stores.pagos
          if p.tipo == "matricula_online" and p.dueno_id == academia_id
          and (d0 is None or p.creado_en >= d0)
          and (d1 is None or p.creado_en <= d1)]
    bruto = sum(p.monto_centimos for p in ms)
    comision = sum(p.comision_centimos for p in ms)
    return {"academia_id": academia_id, "cobros": len(ms),
            "bruto_soles": bruto / 100.0, "comision_soles": comision / 100.0,
            "neto_soles": (bruto - comision) / 100.0}


def _liquidacion_dict(p) -> dict:
    """Serializa una liquidación con su desglose y estado de pago."""
    bruto = p.monto_centimos
    # 'liquidacion_full' (billetera-first): la comisión ya salió del SALDO del
    # dueño → neto = bruto. 'venta_bodega' (pago con saldo): SIN comisión por
    # decisión de producto (la bodega es cero comisión) → usa la congelada (0).
    comision = (p.comision_centimos
                if p.tipo in ("liquidacion_full", "venta_bodega",
                              "inscripcion_torneo_ingreso", "liquidacion_boleador")
                or getattr(p, "modelo_cobro", "") == "m2"
                else comision_centimos(bruto / 100.0, p.moneda))
    neto = bruto - comision
    # Costo estimado de la PASARELA (Culqi/PayPhone/Libélula) y margen real de
    # Pichangol = comisión − pasarela (tarifa configurable en la torre).
    pasarela, pasarela_fuente = _tp.costo_para(p)
    # CARGO POR SERVICIO que pagó el cliente (ingreso de Pichangol además de la
    # comisión). Culqi cobró sobre precio + cargo: si la pasarela es ESTIMADA
    # se recalcula sobre el total cobrado.
    cargo = int(getattr(p, "cargo_servicio_centimos", 0) or 0)
    if cargo and pasarela_fuente == "estimado":
        pasarela = _tp.costo_centimos(bruto + cargo, moneda_iso(p.moneda), p.medio, p.tipo)
    # Antigüedad: para que la torre avise lo que lleva días sin pagarse.
    try:
        dias = max(0, (datetime.now(timezone.utc) - p.creado_en).days)
    except Exception:  # noqa: BLE001
        dias = 0
    # Boleadores: el neto se LIBERA cuando el turno terminó (`disponible_en`);
    # antes la torre lo ve como "se libera el …" y el lote no lo incluye.
    disp = getattr(p, "disponible_en", None)
    liberada = True
    if disp is not None:
        try:
            liberada = datetime.now(timezone.utc) >= disp
        except TypeError:
            liberada = True
    return {
        "reserva_id": p.culqi_charge_id,
        "tipo": p.tipo,
        "disponible_en": disp.isoformat() if disp is not None else None,
        "liberada": liberada,
        "moneda": moneda_iso(p.moneda),
        "dias": dias,
        "dueno_id": p.dueno_id,
        "concepto": p.concepto or "Reserva online",
        "creado_en": p.creado_en.isoformat(),
        "bruto_soles": bruto / 100.0,
        "comision_soles": comision / 100.0,
        "neto_soles": neto / 100.0,
        "pasarela_soles": pasarela / 100.0,
        "pasarela_fuente": pasarela_fuente,  # real (Culqi) | estimado (tarifa) | saldo
        "cargo_servicio_soles": cargo / 100.0,
        "ingreso_pcg_soles": (comision + cargo) / 100.0,
        "margen_soles": (comision + cargo - pasarela) / 100.0,
        "medio": p.medio or "",
        "liquidado": p.liquidado,
        "liquidado_en": p.liquidado_en.isoformat() if p.liquidado_en else None,
        "metodo_liquidacion": p.metodo_liquidacion,
        "referencia_liquidacion": p.referencia_liquidacion,
    }


@router.get("/liquidaciones/pendientes", dependencies=_ADMIN)
def get_liquidaciones_pendientes() -> dict:
    """OPERADOR: liquidaciones online PENDIENTES de pagar al dueño (Pichangol le
    debe el neto). Para saber a quién transferir y cuánto. Más antiguas primero."""
    pend = [_liquidacion_dict(p) for p in stores.liquidaciones(solo_pendientes=True)]
    total = sum(x["neto_soles"] for x in pend)
    # Cuenta de cobro de cada dueño con pendientes: la torre la pinta junto a
    # su grupo (copiar CCI / Yape) y el lote sabe a quién puede pagar por archivo.
    cuentas = {d: _cc.resumen(stores.cuenta_cobro(d)) for d in {x["dueno_id"] for x in pend if x["dueno_id"]}}
    return {"pendientes": pend, "total_neto_soles": round(total, 2),
            "total_pasarela_soles": round(sum(x["pasarela_soles"] for x in pend), 2),
            "total_cargo_soles": round(sum(x["cargo_servicio_soles"] for x in pend), 2),
            "total_margen_soles": round(sum(x["margen_soles"] for x in pend), 2),
            "tarifas": _tp.leer(),
            "mas_antigua_dias": max((x["dias"] for x in pend), default=0),
            "atrasadas": sum(1 for x in pend if x["dias"] >= LIQUIDACION_AVISO_DIAS),
            "aviso_dias": LIQUIDACION_AVISO_DIAS, "cuentas": cuentas,
            "bcp": _config_bcp(), "lotes": _lotes_resumen()}


# --- CARGO POR SERVICIO al cliente (27-sep-2026, `pagos/cargo_servicio.py`) ---
class CotizarReq(BaseModel):
    linea: str = "reservas"        # reservas | academias | marketplace | torneos
    moneda: str = "PEN"            # ISO o símbolo
    base_centimos: int = 0         # lo que paga por el servicio ANTES del cargo
    medio: str = ""                # yape | tarjeta (para la red de seguridad)
    deporte: str = ""              # textos del desglose por deporte
    comision_centimos: int | None = None  # si el cliente ya la sabe; si no, se calcula
    partes: list[int] = []         # carrito: bases por persona (para "ahorras X")


@router.post("/cotizar", dependencies=_APP)
def post_cotizar(req: CotizarReq) -> dict:
    """APK y web piden la cotización del CARGO POR SERVICIO para pintar el
    checkout (línea, total, desglose ⓘ, ahorro por pagar junto). El backend
    la recalcula al registrar la contabilidad: aquí solo se muestra."""
    cot = cotizacion_para(req.linea, req.moneda, req.base_centimos, medio=req.medio, deporte=req.deporte,
                          partes=req.partes, comision_centimos=req.comision_centimos)
    return {"ok": True, **cot.dict()}


def comision_de_linea(linea: str, base_centimos: int, iso: str, medio: str | None = None) -> int:
    """Comisión de quien RECIBE según la línea: reservas/torneos/marketplace =
    `comision_centimos` (5 % con mínimo por moneda); academias = % de matrícula
    del país. Es la que entra a la red de seguridad del cargo."""
    base = max(int(base_centimos or 0), 0)
    if base <= 0:
        return 0
    if linea == "academias":
        return int(round(base * _comision_matricula_pct(_pais_de_moneda(iso)) / 100.0))
    if linea == "reservas" and _mn.es_modelo_2():
        return _mn.descuento_dueno_centimos(base, iso, medio)
    return comision_centimos(base / 100.0, iso)


def cotizacion_para(linea: str, moneda: str, base_centimos: int, *, medio: str | None = None, deporte: str = "",
                    partes: list | None = None, comision_centimos: int | None = None) -> "_cs.Cotizacion":
    """Cotización del CARGO POR SERVICIO para una línea (la misma que usa el
    APK vía `/pagos/cotizar` y la web vía `/web/cotizar` y al COBRAR). La
    comisión del receptor se calcula aquí salvo que venga dada."""
    iso = moneda_iso(moneda)
    base = max(int(base_centimos or 0), 0)
    com = max(int(comision_centimos), 0) if comision_centimos is not None else comision_de_linea(linea, base, iso, medio)
    cot = _cs.cotizar(linea=linea, moneda=iso, base_centimos=base, medio=(medio or None), deporte=deporte or "",
                      comision_centimos=com, partes=[int(x) for x in (partes or []) if str(x).strip()])
    if cot.ajuste_seguridad_centimos:
        print(f"[cargo] {cot.linea} base={base} cargo={cot.cargo_centimos} ajuste={cot.ajuste_seguridad_centimos} "
              f"medio={medio or '-'} moneda={iso}", flush=True)
    return cot


def _pais_de_moneda(iso: str) -> str:
    return {"PEN": "pe", "USD": "ec", "BOB": "bo"}.get(iso, "pe")


def _cargo_simulacion(monto: float, moneda: str, medio: str, linea: str) -> dict:
    iso = moneda_iso(moneda)
    base = _soles_a_centimos(monto)
    com = (int(round(base * _comision_matricula_pct(_pais_de_moneda(iso)) / 100.0)) if linea == "academias"
           else comision_centimos(monto, iso))
    cot = _cs.cotizar(linea=linea, moneda=iso, base_centimos=base, medio=medio, comision_centimos=com, forzar_activo=True)
    pasarela = _tp.costo_centimos(cot.total_centimos, iso, medio, _cs._tipo_de(linea))
    return {"linea": linea, "moneda": iso, "simbolo": cot.simbolo, "medio": medio, "base_soles": base / 100.0,
            "cargo_soles": cot.cargo_centimos / 100.0, "ajuste_soles": cot.ajuste_seguridad_centimos / 100.0,
            "total_soles": cot.total_centimos / 100.0, "comision_soles": com / 100.0,
            "recibe_soles": (base - com) / 100.0, "pasarela_soles": pasarela / 100.0,
            "ingreso_pcg_soles": (com + cot.cargo_centimos) / 100.0,
            "margen_soles": (com + cot.cargo_centimos - pasarela) / 100.0, "regla": cot.regla, "desglose": cot.desglose}


@router.get("/cargo-servicio/config", dependencies=_ADMIN)
def get_cargo_servicio_config(monto: float = 300.0, moneda: str = "PEN", medio: str = "tarjeta",
                              linea: str = "academias") -> dict:
    """TORRE: parámetros por moneda, flags por línea, textos del desglose,
    simulación y KPI de operaciones sin cargo (APK viejo)."""
    return {"config": _cs.publico(), "simulacion": _cargo_simulacion(monto, moneda, medio, linea),
            "sin_cargo": _cs.sin_cargo_recientes(), "lineas": list(_cs.LINEAS)}


@router.post("/cargo-servicio/config", dependencies=_ADMIN)
def post_cargo_servicio_config(body: dict = Body(...)) -> dict:
    ok, err = _cs.validar_y_guardar(body or {})
    if not ok:
        raise HTTPException(status_code=400, detail=err)
    return {"ok": True, "config": _cs.publico()}


@router.get("/modelo-negocio", dependencies=_ADMIN)
def get_modelo_negocio(monto: float = 90.0, moneda: str = "PEN") -> dict:
    """TORRE: modelo de negocio de las reservas (1 = el de siempre, 2 =
    reparto de la pasarela) con sus parámetros por moneda y una simulación de
    ambos modelos para comparar."""
    return {**_mn.leer(), "simulacion": simular_modelos(monto, moneda)}


@router.post("/modelo-negocio", dependencies=_ADMIN)
def post_modelo_negocio(body: dict = Body(...)) -> dict:
    ok, err = _mn.guardar(body or {})
    if not ok:
        raise HTTPException(status_code=400, detail=err)
    print(f"[modelo] reservas → modelo {_mn.modelo_reservas()} · {body}", flush=True)
    return {"ok": True, **_mn.leer()}


@router.post("/modelo-negocio/simular", dependencies=_ADMIN)
def post_modelo_negocio_simular(body: dict = Body(...)) -> dict:
    """TORRE: simula con los valores que el operador está editando (sin guardar)."""
    body = body or {}
    iso = moneda_iso(body.get("moneda"))
    p = _mn.params(iso)
    for k, v in (body.get("params") or {}).items():
        if k == "sobre" and v in ("precio", "cobrado"):
            p["sobre"] = v
        elif k == "igv_aplica":
            p["igv_aplica"] = "1" if str(v) in ("1", "true", "True") else "0"
        elif k in _mn.ETIQUETAS:
            try:
                p[k] = max(0.0, float(v))
            except (TypeError, ValueError):
                pass
    try:
        monto = max(0.0, float(body.get("monto") or 0))
    except (TypeError, ValueError):
        monto = 0.0
    return simular_modelos(monto, iso, p, medio=str(body.get("medio") or ""))


def simular_modelos(monto: float, moneda: str = "PEN", p: dict | None = None, medio: str = "") -> dict:
    """Una reserva de `monto` con cada modelo: lo que paga el jugador, lo que
    recibe el dueño, el ingreso de Pichangol y el margen tras la pasarela real."""
    iso = moneda_iso(moneda)
    base = _soles_a_centimos(max(0.0, float(monto or 0)))
    medios = list(_mn.MEDIOS.get(iso, ("tarjeta",)))
    # El modelo 2 depende del medio: se simulan todos los de la moneda y el
    # "principal" es el que pidió la torre (o el primero: Yape en soles).
    por_medio = {m: _mn.calcular(base, iso, p, medio=m) for m in medios}
    m2 = por_medio[_mn.medio_de(medio or medios[0], iso)]
    # Modelo 1: comisión del dueño + cargo por servicio (si está encendido).
    com = comision_centimos(base / 100.0, iso) if base else 0
    cargo1 = 0
    if _f_cfg("cargo_activo_reservas") >= 1 and base:
        cargo1 = _cs.cargo_centimos(base, iso)
    pas1 = _tp.costo_centimos(base + cargo1, iso, "tarjeta", "liquidacion_online") if base else 0
    m1 = {"cliente_paga_centimos": base + cargo1, "dueno_recibe_centimos": base - com, "cargo_cliente_centimos": cargo1,
          "descuento_dueno_centimos": com, "ingreso_pcg_centimos": com + cargo1, "pasarela_real_centimos": pas1,
          "margen_real_centimos": com + cargo1 - pas1}
    # Curva del modelo 2: cómo cambia la comisión (y su % efectivo) según el
    # precio de la cancha, para ver el efecto del mínimo antes de guardar.
    curva = []
    for precio in _CURVA_PRECIOS.get(iso, _CURVA_PRECIOS["PEN"]):
        fila: dict = {"precio": precio, "por_medio": {}}
        for m in medios:
            c = _mn.calcular(_soles_a_centimos(precio), iso, p, medio=m)
            fila["por_medio"][m] = {
                "cliente_paga_centimos": c["cliente_paga_centimos"], "pcg_cliente_centimos": c["pcg_cliente_centimos"],
                "cliente_pct_efectivo": c["cliente_pct_efectivo"], "cliente_min_aplicado": c["cliente_min_aplicado"],
                "pcg_dueno_centimos": c["pcg_dueno_centimos"], "dueno_recibe_centimos": c["dueno_recibe_centimos"],
                "ingreso_pcg_centimos": c["ingreso_pcg_centimos"], "pasarela_real_centimos": c["pasarela_real_centimos"],
                "margen_real_centimos": c["margen_real_centimos"]}
        # Compatibilidad: los campos planos = el medio principal.
        fila.update(fila["por_medio"][m2["medio"]])
        curva.append(fila)
    return {"moneda": iso, "simbolo": moneda_simbolo(iso), "monto": base / 100.0, "modelo_1": m1, "modelo_2": m2,
            "modelo_2_medios": por_medio, "medios": medios, "curva": curva, "vigente": _mn.modelo_reservas()}


_CURVA_PRECIOS = {"PEN": (20, 30, 50, 90, 150), "USD": (5, 10, 20, 30, 50), "BOB": (30, 50, 100, 200, 300)}


def _f_cfg(clave: str) -> float:
    try:
        return float(stores.config.get(clave, 0) or 0)
    except (TypeError, ValueError):
        return 0.0


@router.get("/tarifas-pasarela", dependencies=_ADMIN)
def get_tarifas_pasarela(monto: float = 15.0, moneda: str = "PEN", medio: str = "tarjeta") -> dict:
    """TORRE: tarifas vigentes de cada pasarela + simulación de un cobro
    (bruto → pasarela → comisión Pichangol → margen → neto del dueño)."""
    return {"tarifas": _tp.leer(), "simulacion": simular_cobro(monto, moneda, medio), "observado": _tp.observado()}


@router.post("/tarifas-pasarela/sincerar", dependencies=_ADMIN)
def post_sincerar_pasarela() -> dict:
    """TORRE: lee de Culqi la comisión REAL de los cargos recientes (lo mismo
    que hace el cron cada hora) y devuelve lo observado por medio."""
    r = _tp.sincerar(max_consultas=60, reintento_horas=0)
    return {"ok": True, "resultado": r, "observado": _tp.observado()}


def simular_cobro(monto: float, moneda: str = "PEN", medio: str = "tarjeta") -> dict:
    iso = moneda_iso(moneda)
    bruto = _soles_a_centimos(max(0.0, float(monto or 0)))
    com = comision_centimos(bruto / 100.0, iso) if bruto > 0 else 0
    d = _tp.desglose(bruto, com, iso, medio, "liquidacion_online")
    return {"moneda": iso, "simbolo": moneda_simbolo(iso), "medio": d["medio"], "pasarela": d["pasarela"],
            "bruto_soles": bruto / 100.0, "pasarela_soles": d["pasarela_centimos"] / 100.0,
            "comision_soles": com / 100.0, "margen_soles": d["margen_centimos"] / 100.0,
            "neto_soles": d["neto_centimos"] / 100.0,
            "comision_pct": config.COMISION_PORC, "comision_min": config.comision_min(iso)}


@router.post("/tarifas-pasarela", dependencies=_ADMIN)
def post_tarifas_pasarela(valores: dict = Body(...)) -> dict:
    """TORRE: guarda las tarifas {culqi: {medios: {tarjeta: {pct, fijo}, yape: {…}}, impuesto_pct}, …}."""
    ok, err = _tp.guardar(valores)
    if not ok:
        raise HTTPException(status_code=400, detail=err)
    print(f"[tarifas] pasarela actualizada: {valores}", flush=True)
    return {"ok": True, "tarifas": _tp.leer()}


def _config_bcp() -> dict:
    return {"cuenta": stores.config.get("liq_bcp_cuenta", ""), "tipo": stores.config.get("liq_bcp_tipo", "C") or "C"}


def _lotes_resumen() -> list[dict]:
    out = []
    for l in stores.lotes_liquidacion[-12:][::-1]:
        out.append({"id": l["id"], "creado_en": l["creado_en"], "estado": l["estado"], "moneda": l["moneda"],
                    "referencia": l.get("referencia", ""), "n_archivo": l.get("n_archivo", 0),
                    "total_archivo_soles": l.get("total_archivo_centimos", 0) / 100.0,
                    "total_manual_soles": l.get("total_manual_centimos", 0) / 100.0,
                    "pagado_en": l.get("pagado_en", "")})
    return out


# ── CUENTA DE COBRO del dueño (dónde recibe sus liquidaciones) ──────────────

@router.get("/cuenta-cobro/catalogo")
def get_cuenta_cobro_catalogo() -> dict:
    """Catálogo por país (tipos, bancos, documentos) para el formulario del
    app y de la web. Público: no expone nada del usuario."""
    return {"paises": _cc.catalogo()}


@router.get("/cuenta-cobro/{email}", dependencies=_APP)
def get_cuenta_cobro(email: str, x_user_token: str | None = Header(default=None)) -> dict:
    _require_usuario(email, x_user_token)
    c = stores.cuenta_cobro(email)
    return {"email": email.strip().lower(), "cuenta": c, "resumen": _cc.resumen(c)}


@router.post("/cuenta-cobro", dependencies=_APP)
def post_cuenta_cobro(req: CuentaCobroReq, x_user_token: str | None = Header(default=None)) -> dict:
    """Guarda/reemplaza la cuenta de cobro del usuario (misma validación que
    la web; el backend manda). Con PAGOS_AUTH_USUARIO=1 exige su token."""
    _require_usuario(req.email, x_user_token)
    cuenta, err, campo = _cc.validar(req.model_dump())
    if cuenta is None:
        return {"ok": False, "error": err, "campo": campo}
    c = stores.guardar_cuenta_cobro(req.email, cuenta)
    print(f"[cuenta-cobro] {req.email.strip().lower()} → {_cc.resumen(c)['etiqueta']}", flush=True)
    return {"ok": True, "cuenta": c, "resumen": _cc.resumen(c)}


@router.delete("/cuenta-cobro/{email}", dependencies=_APP)
def delete_cuenta_cobro(email: str, x_user_token: str | None = Header(default=None)) -> dict:
    _require_usuario(email, x_user_token)
    return {"ok": stores.borrar_cuenta_cobro(email)}


# ── LIQUIDACIÓN POR LOTE (torre): archivo Telecrédito BCP ───────────────────

@router.post("/liquidaciones/config-bcp", dependencies=_ADMIN)
def post_config_bcp(req: ConfigBcpReq) -> dict:
    """Cuenta de CARGO de EBIM en el BCP (de donde salen las liquidaciones).
    Se guarda en la config de la torre; cada ambiente tiene la suya."""
    cuenta = _cc._digitos(req.cuenta)
    if cuenta and not (13 <= len(cuenta) <= 14):
        raise HTTPException(status_code=400, detail="La cuenta BCP de cargo tiene 13 o 14 dígitos.")
    stores.config["liq_bcp_cuenta"] = cuenta
    stores.config["liq_bcp_tipo"] = (req.tipo or "C")[:1].upper() if (req.tipo or "C")[:1].upper() in "CAM" else "C"
    return {"ok": True, **_config_bcp()}


@router.post("/liquidaciones/lote/preparar", dependencies=_ADMIN)
def post_lote_preparar(req: LotePrepararReq) -> dict:
    """Agrupa TODO lo pendiente por dueño (en la moneda pedida) y arma el lote:
    quién entra al archivo BCP, quién se paga a mano (Yape/Plin/otro país),
    quién no tiene cuenta y quién queda bajo el umbral. No marca nada aún."""
    pend = [_liquidacion_dict(p) for p in stores.liquidaciones(solo_pendientes=True)]
    cuentas = {d: (stores.cuenta_cobro(d) or {}) for d in {x["dueno_id"] for x in pend if x["dueno_id"]}}
    lote = _cc.armar_lote(pend, cuentas, moneda=req.moneda, umbral_centimos=int(round(max(0.0, req.umbral_soles) * 100)))
    stores.guardar_lote(lote)
    return {"ok": True, "lote": lote, "bcp": _config_bcp()}


@router.get("/liquidaciones/lote/{lote_id}", dependencies=_ADMIN)
def get_lote(lote_id: str) -> dict:
    l = stores.lote(lote_id)
    if not l:
        raise HTTPException(status_code=404, detail="lote_no_encontrado")
    return {"ok": True, "lote": l}


@router.get("/liquidaciones/lote/{lote_id}/telecredito.txt", dependencies=_ADMIN)
def get_lote_txt(lote_id: str):
    """Archivo de pagos masivos para Telecrédito Web (BCP). Exige la cuenta de
    cargo configurada y al menos un dueño con cuenta bancaria peruana."""
    from fastapi.responses import PlainTextResponse
    l = stores.lote(lote_id)
    if not l:
        raise HTTPException(status_code=404, detail="lote_no_encontrado")
    cfg = _config_bcp()
    if not cfg["cuenta"]:
        raise HTTPException(status_code=409, detail="Configura la cuenta BCP de cargo antes de generar el archivo.")
    if not l.get("n_archivo"):
        raise HTTPException(status_code=409, detail="Ningún dueño del lote tiene cuenta bancaria peruana: no hay nada que mandar al BCP.")
    txt = _cc.archivo_telecredito(l, cfg["cuenta"], cfg["tipo"], referencia=f"PICHANGOL {l['id'][-8:]}")
    return PlainTextResponse(txt, media_type="text/plain; charset=utf-8",
                             headers={"Content-Disposition": f"attachment; filename=pichangol_{l['id']}_bcp.txt"})


@router.get("/liquidaciones/lote/{lote_id}/detalle.csv", dependencies=_ADMIN)
def get_lote_csv(lote_id: str):
    from fastapi.responses import PlainTextResponse
    l = stores.lote(lote_id)
    if not l:
        raise HTTPException(status_code=404, detail="lote_no_encontrado")
    return PlainTextResponse(_cc.archivo_csv(l), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f"attachment; filename=pichangol_{l['id']}.csv"})


@router.post("/liquidaciones/lote/{lote_id}/pagado", dependencies=_ADMIN)
def post_lote_pagado(lote_id: str, req: LotePagadoReq) -> dict:
    """El operador ya cargó la planilla en Telecrédito (y, si marcó la casilla,
    ya pagó a mano los de Yape/otro país): marca TODAS esas liquidaciones como
    pagadas con la misma referencia. Idempotente."""
    l = stores.lote(lote_id)
    if not l:
        raise HTTPException(status_code=404, detail="lote_no_encontrado")
    canales = {"archivo"} | ({"manual"} if req.incluir_manuales else set())
    ref = (req.referencia or "").strip()[:60] or l["id"]
    marcadas = 0
    duenos = 0
    for f in l.get("filas", []):
        if f.get("canal") not in canales:
            continue
        duenos += 1
        metodo = "transferencia" if f["canal"] == "archivo" else ("yape" if (f.get("cuenta") or {}).get("tipo") in ("yape", "plin") else "transferencia")
        for rid in f.get("reserva_ids", []):
            if stores.marcar_liquidacion_pagada(rid, metodo, ref) is not None:
                marcadas += 1
    l["estado"] = "pagado"
    l["referencia"] = ref
    l["pagado_en"] = datetime.now(timezone.utc).isoformat()
    l["incluyo_manuales"] = bool(req.incluir_manuales)
    stores.guardar_lote(l)
    print(f"[liquidaciones] lote {lote_id} pagado: {marcadas} liquidaciones de {duenos} dueño(s), ref {ref}", flush=True)
    return {"ok": True, "marcadas": marcadas, "duenos": duenos, "lote": l}


# A los N días sin pagar, una liquidación cuenta como ATRASADA: la torre la
# resalta y el recordatorio diario al operador la incluye (`recordar_
# liquidaciones_pendientes`). Env `LIQUIDACION_AVISO_DIAS` (default 3).
LIQUIDACION_AVISO_DIAS = max(1, int(os.getenv("LIQUIDACION_AVISO_DIAS", "3") or 3))
_ultimo_recordatorio_dia = ""


def recordar_liquidaciones_pendientes(ahora_utc: "datetime | None" = None) -> dict:
    """Recordatorio DIARIO al operador (WhatsApp del admin + línea en logs) de
    lo que Pichangol debe a dueños y organizadores y lleva ≥ N días sin pagarse.
    Lo llama el cron de `main.py` cada hora; manda una vez por día (a partir de
    las 09:00 hora de Lima). Fail-safe. Decisión del director (26-sep-2026):
    "¿qué pasa si el operador se olvida? tendremos problemas"."""
    global _ultimo_recordatorio_dia
    ahora = ahora_utc or datetime.now(timezone.utc)
    lima = ahora - timedelta(hours=5)
    hoy = lima.date().isoformat()
    if lima.hour < 9 or _ultimo_recordatorio_dia == hoy:
        return {"enviado": False, "motivo": "fuera_de_hora" if lima.hour < 9 else "ya_hoy"}
    pend = [_liquidacion_dict(p) for p in stores.liquidaciones(solo_pendientes=True)]
    atrasadas = [x for x in pend if x["dias"] >= LIQUIDACION_AVISO_DIAS]
    _ultimo_recordatorio_dia = hoy
    if not atrasadas:
        return {"enviado": False, "motivo": "sin_atrasadas", "pendientes": len(pend)}
    total = sum(x["neto_soles"] for x in atrasadas)
    duenos = len({x["dueno_id"] for x in atrasadas})
    texto = (f"{MARCA} · {len(atrasadas)} liquidación(es) con {LIQUIDACION_AVISO_DIAS}+ días sin pagar "
             f"(S/ {total:.2f} a {duenos} dueño(s)/organizador(es); la más antigua hace {max(x['dias'] for x in atrasadas)} días). "
             f"Torre → Liquidaciones.")
    print(f"[liquidaciones] {texto}", flush=True)
    try:
        from propiedad.reclamos import _notificar_admin
        _notificar_admin(texto)
    except Exception:  # noqa: BLE001
        pass
    return {"enviado": True, "atrasadas": len(atrasadas), "total_soles": round(total, 2)}


@router.post("/liquidaciones/{reserva_id}/pagar", dependencies=_ADMIN)
def post_liquidacion_pagar(reserva_id: str, req: MarcarLiquidacionReq) -> dict:
    """OPERADOR: marca una liquidación como PAGADA (ya transfirió el neto al
    dueño). Idempotente."""
    p = stores.marcar_liquidacion_pagada(reserva_id, req.metodo, req.referencia)
    if p is None:
        raise HTTPException(status_code=404, detail="liquidacion_no_encontrada")
    return {"ok": True, **_liquidacion_dict(p)}


@router.get("/por-recibir/{dueno_id}", dependencies=_APP)
def get_por_recibir(dueno_id: str) -> dict:
    """DUEÑO: total NETO que Pichangol le debe por reservas online aún no
    liquidadas (su "por recibir"). Complementa el saldo prepago."""
    pend = stores.liquidaciones(dueno_id=dueno_id, solo_pendientes=True)
    total = sum(_liquidacion_dict(p)["neto_soles"] for p in pend)
    return {"dueno_id": dueno_id, "por_recibir_soles": round(total, 2),
            "reservas": len(pend)}


def _nivel_destacado(centimos: int) -> int:
    """Nivel de destacado según el saldo (más saldo = más visibilidad).
    3 = premium, 2 = medio, 1 = base. Umbrales en soles (tunables)."""
    s = centimos / 100.0
    if s >= 200:
        return 3
    if s >= 50:
        return 2
    return 1


@router.get("/destacados", dependencies=_APP)
def get_destacados() -> dict:
    """Conjunto de dueños DESTACADOS: los que tienen saldo prepago > 0. El APK
    lo usa para resaltar sus canchas en 'Explorar' (más saldo = más visibilidad,
    el beneficio que la plataforma le da al dueño). Se devuelve solo el id del
    dueño y un NIVEL coarse (1-3), no el saldo exacto (no se expone la plata de
    cada dueño a los demás usuarios)."""
    destacados = [
        {"dueno_id": d, "nivel": _nivel_destacado(c)}
        for d, c in stores.saldos.items()
        if c > 0
    ]
    return {"destacados": destacados}


class VistasReq(BaseModel):
    ids: list[str] = []


@router.post("/vistas/registrar", dependencies=_APP)
def post_vistas_registrar(req: VistasReq) -> dict:
    """Registra una IMPRESIÓN (vista) por cada id mostrado como destacado
    (dueno_id de canchas o id de academia). El APK lo llama cuando muestra los
    destacados. Es la métrica de impacto del boost que paga el dueño."""
    n = 0
    for id_ in req.ids:
        if id_:
            stores.registrar_vista(id_)
            n += 1
    return {"ok": True, "registradas": n}


@router.post("/vistas/consultar", dependencies=_APP)
def post_vistas_consultar(req: VistasReq) -> dict:
    """Impresiones agregadas de [ids]: {semana, total}. El dueño ve cuánta gente
    vio sus canchas (o su academia) destacadas."""
    r = stores.vistas_resumen([i for i in req.ids if i])
    return {"ok": True, **r}


@router.get("/movimientos/{dueno_id}", dependencies=_APP)
def get_movimientos(dueno_id: str,
                    x_user_token: str | None = Header(default=None)) -> dict:
    """Historial de movimientos de saldo del dueño (recargas aprobadas), del más
    reciente al más antiguo. El saldo vive en el backend, así que este historial
    SOBREVIVE a reinstalar la app (a diferencia del historial local del teléfono).
    Con PAGOS_AUTH_USUARIO=1 (PROD) solo el propio usuario ve sus movimientos.
    """
    _require_usuario(dueno_id, x_user_token)
    return {"dueno_id": dueno_id, "movimientos": movimientos_de(dueno_id)}


def movimientos_de(dueno_id: str) -> list[dict]:
    """Núcleo de `GET /movimientos/{dueno_id}` (APK) que también usa la web
    (`web/jugador_billetera.py`, con la sesión de Google ya verificada)."""
    # Trazabilidad del dueño (3 tipos):
    #  - recarga            → entra saldo (+)
    #  - comision_reserva   → sale de su saldo por reserva en efectivo (−)
    #  - liquidacion_online → reserva online: Pichangol cobró al jugador, se queda
    #                         la comisión y le debe el NETO al dueño (no toca saldo).
    # Historial COMPLETO de la billetera única del usuario: entradas (recargas,
    # ingresos por torneo) y salidas (comisión de reserva, servicios, Pichangol
    # Pro, inscripción a torneo). Cada fila lleva su N.º de comprobante (p.id).
    _EGRESOS = ("comision_reserva", "suscripcion", "suscripcion_pro",
                "inscripcion_torneo", "bodega_pago", "aporte_equipo")
    # `venta_producto` = venta del marketplace Y canje/compra de BONO de horas:
    # Pichangol cobró al comprador y le debe el NETO al dueño (misma
    # contabilidad que una reserva online). DEBE aparecer en el historial.
    _INCLUIR = ("recarga", "bono_recarga", "bono_bienvenida", "cupon", "bono_referido",
                "aporte_equipo_devolucion", "devolucion_saldo",
                "liquidacion_online", "liquidacion_full",
                "venta_producto", "venta_bodega",
                "inscripcion_torneo_ingreso", "liquidacion_boleador") + _EGRESOS
    propios = [
        p for p in stores.pagos
        if p.dueno_id == dueno_id and p.estado == "aprobado"
        and p.tipo in _INCLUIR
    ]
    _NOMBRE = {
        "recarga": "Recarga de saldo",
        "bono_recarga": "Bono de recarga 🎁",
        "bono_bienvenida": "Regalo de bienvenida 🎁",
        "cupon": "Cupón canjeado 🎁",
        "bono_referido": "Bono Invita y gana 🎁",
        "comision_reserva": "Comisión de reserva",
        "suscripcion": "Servicio de marketing",
        "suscripcion_pro": f"{MARCA} Pro",
        "inscripcion_torneo": "Inscripción a torneo",
        "inscripcion_torneo_ingreso": "Inscripción a torneo (neto por recibir)",
        "aporte_equipo": "Mi parte en el equipo (torneo)",
        "aporte_equipo_devolucion": "Devolución de mi parte (torneo)",
        "devolucion_saldo": "Devolución a tu saldo (reserva cancelada)",
        "liquidacion_online": "Reserva online (neto)",
        "liquidacion_full": "Reserva online (recibes 100%)",
        "venta_producto": "Venta / bono (neto)",
        "venta_bodega": "Venta de bodega (pagada con saldo)",
        "bodega_pago": "Bodega · pagado con saldo",
        "liquidacion_boleador": "Boleo (neto por recibir)",
    }

    def _fila(p) -> dict:
        base = {"tipo": p.tipo, "creado_en": p.creado_en.isoformat(),
                "comprobante": p.id, "moneda": moneda_iso(p.moneda),
                "concepto": p.concepto or _NOMBRE.get(p.tipo, "Movimiento")}
        # Medio con el que pagó el jugador (yape/tarjeta/sena), si se conoce:
        # el APK lo muestra en el estado de cuenta.
        if getattr(p, "medio", None):
            base["medio"] = p.medio
        if p.tipo in ("recarga", "bono_recarga", "bono_bienvenida", "cupon",
                      "aporte_equipo_devolucion", "devolucion_saldo"):
            return {**base, "monto_soles": p.monto_centimos / 100.0}
        if p.tipo in _EGRESOS:
            # Egreso de saldo: negativo.
            return {**base, "monto_soles": -(p.monto_centimos / 100.0)}
        # liquidacion_online / inscripcion_torneo_ingreso: entrada NETA (bruto −
        # comisión); para torneo la comisión ya está congelada en el pago.
        bruto = p.monto_centimos
        if p.tipo == "liquidacion_full":
            comision = 0  # la comisión ya salió del saldo (billetera-first)
        elif p.tipo in ("inscripcion_torneo_ingreso", "venta_bodega", "liquidacion_boleador"):
            comision = p.comision_centimos  # bodega: 0 (cero comisión); boleador: fija por turno
        else:
            comision = comision_centimos(bruto / 100.0, p.moneda)
        neto = bruto - comision
        return {**base,
                "monto_soles": neto / 100.0,
                "bruto_soles": bruto / 100.0,
                "comision_soles": comision / 100.0,
                "neto_soles": neto / 100.0,
                "liquidado": (p.liquidado if (p.tipo in
                              ("liquidacion_online", "liquidacion_full",
                               "venta_producto", "venta_bodega", "liquidacion_boleador")
                              or es_liquidacion_torneo(p))
                              else True)}

    # stores.pagos está en orden de inserción (viejo→nuevo); lo invertimos para
    # mostrar el más reciente primero.
    return [_fila(p) for p in reversed(propios)]


# --- Cobro genérico al jugador (reservas, academias) ---------------------
@router.post("/cobrar", dependencies=_APP)
def post_cobrar(req: CobroReq) -> dict:
    """Cobra [monto_soles] al jugador (tarjeta nueva tkn_ o guardada crd_) a la
    cuenta de Pichangol. Sirve para reservas y matrículas de academia."""
    if not culqi.disponible():
        raise HTTPException(status_code=503, detail="pagos_no_configurados")
    centimos = _soles_a_centimos(req.monto_soles)
    if centimos < 100:
        raise HTTPException(status_code=400, detail="monto_minimo_1_sol")
    r = culqi.crear_cargo(
        token=req.token,
        monto_centimos=centimos,
        email=req.email,
        descripcion=req.concepto,
        cliente=_cliente_de(req.email, req),
    )
    if not r["ok"]:
        return {
            "ok": False,
            "error": r.get("error", "cargo_rechazado"),
            "codigo": r.get("codigo"),
            "merchant": r.get("merchant"),
        }
    charge_id = r["charge_id"]
    if stores.pago_por_charge(charge_id) is None:
        stores.registrar_pago(
            # Cargo de Culqi: Culqi solo cobra en soles (PEN).
            tipo=req.tipo, monto_centimos=centimos, moneda="PEN",
            estado="aprobado", email=req.email, culqi_charge_id=charge_id,
            concepto=req.concepto)
    return {"ok": True, "charge_id": charge_id}


# --- Métodos de pago guardados (Culqi One Click) -------------------------
@router.get("/metodos/{user_id}", dependencies=_APP)
def get_metodos(user_id: str) -> dict:
    return {"metodos": stores.metodos.get(user_id, [])}


@router.post("/metodos", dependencies=_APP)
def post_metodo(req: MetodoReq) -> dict:
    """Guarda una tarjeta del usuario (One Click). Crea/reusa el customer Culqi y
    convierte el token temporal en una tarjeta permanente (crd_...). Sólo guarda
    marca + últimos 4 (nunca el número completo)."""
    if not culqi.disponible():
        raise HTTPException(status_code=503, detail="pagos_no_configurados")
    stores.recordar_cliente(req.email, nombre=req.nombre, apellido=req.apellido,
                            telefono=req.telefono)
    cus = stores.customers.get(req.user_id)
    if not cus:
        rc = culqi.crear_customer(
            email=req.email, nombre=req.nombre, apellido=req.apellido,
            telefono=req.telefono)
        if not rc["ok"]:
            return {"ok": False, "paso": "cliente",
                    "error": rc.get("error", "no_se_pudo_crear_cliente"),
                    "codigo": rc.get("codigo"), "merchant": rc.get("merchant")}
        cus = rc["customer_id"]
        stores.customers[req.user_id] = cus
    rcard = culqi.crear_card(customer_id=cus, token=req.token)
    if not rcard["ok"]:
        return {"ok": False, "paso": "tarjeta",
                "error": rcard.get("error", "no_se_pudo_guardar_tarjeta"),
                "codigo": rcard.get("codigo"), "merchant": rcard.get("merchant")}
    metodo = {
        "id": rcard["card_id"],
        "marca": rcard["marca"],
        "ultimos4": rcard["ultimos4"],
    }
    stores.metodos.setdefault(req.user_id, []).append(metodo)
    return {"ok": True, "metodo": metodo}


@router.delete("/metodos/{user_id}/{card_id}", dependencies=_APP)
def del_metodo(user_id: str, card_id: str) -> dict:
    culqi.eliminar_card(card_id)  # best-effort en Culqi
    lst = stores.metodos.get(user_id, [])
    stores.metodos[user_id] = [m for m in lst if m.get("id") != card_id]
    return {"ok": True}


@router.post("/recarga", dependencies=_APP)
def post_recarga(req: RecargaReq) -> dict:
    """Cobra la recarga por Culqi y, si se aprueba, acredita el saldo del dueño."""
    if not culqi.disponible():
        raise HTTPException(status_code=503, detail="pagos_no_configurados")
    centimos = _soles_a_centimos(req.monto_soles)
    if centimos < 100:
        raise HTTPException(status_code=400, detail="monto_minimo_1_sol")

    r = culqi.crear_cargo(
        token=req.token,
        monto_centimos=centimos,
        email=req.email,
        descripcion=f"Recarga {MARCA}",
        # Sin metadata por ahora: la recarga acredita de forma síncrona (no
        # depende del webhook). Se aísla un posible parameter_error de Culqi.
        cliente=_cliente_de(req.email, req),
    )
    if not r["ok"]:
        stores.registrar_pago(
            # Cargo de Culqi: Culqi solo cobra en soles (PEN).
            tipo="recarga", monto_centimos=centimos, moneda="PEN",
            estado="rechazado", dueno_id=req.dueno_id, email=req.email,
            concepto="Recarga (rechazada)")
        return {
            "ok": False,
            "error": r.get("error", "cargo_rechazado"),
            "codigo": r.get("codigo"),
            "merchant": r.get("merchant"),
        }

    charge_id = r["charge_id"]
    # Idempotencia: si el webhook ya acreditó este cargo, no dupliques.
    bono = 0.0
    if stores.pago_por_charge(charge_id) is None:
        stores.acreditar(req.dueno_id, centimos)
        stores.registrar_pago(
            # Cargo de Culqi: Culqi solo cobra en soles (PEN).
            tipo="recarga", monto_centimos=centimos, moneda="PEN",
            estado="aprobado", dueno_id=req.dueno_id, email=req.email,
            culqi_charge_id=charge_id, concepto="Recarga de saldo")
        # PROMO: bono de recarga (si está activa en la torre).
        bono = _aplicar_bono_recarga(
            req.dueno_id, centimos / 100.0, charge_id)
    saldo = stores.saldo_centimos(req.dueno_id)
    return {
        "ok": True,
        "charge_id": charge_id,
        "bono_soles": bono,
        "saldo_centimos": saldo,
        "saldo_soles": saldo / 100.0,
    }


@router.post("/fee-reserva", dependencies=_APP)
def post_fee(req: FeeReq) -> dict:
    """Cobra al jugador SÓLO la comisión de Pichangol (fallback saldo cero). No
    acredita saldo: es ingreso de Pichangol a su propia cuenta."""
    if not culqi.disponible():
        raise HTTPException(status_code=503, detail="pagos_no_configurados")
    centimos = _soles_a_centimos(req.monto_soles)
    if centimos < 100:
        raise HTTPException(status_code=400, detail="monto_minimo_1_sol")

    r = culqi.crear_cargo(
        token=req.token,
        monto_centimos=centimos,
        email=req.email,
        descripcion=req.concepto,
        metadata={"tipo": "fee_reserva", "reserva_id": req.reserva_id or ""},
        cliente=_cliente_de(req.email, req),
    )
    if not r["ok"]:
        return {"ok": False, "error": r.get("error", "cargo_rechazado")}

    charge_id = r["charge_id"]
    if stores.pago_por_charge(charge_id) is None:
        stores.registrar_pago(
            # Cargo de Culqi: Culqi solo cobra en soles (PEN).
            tipo="fee_reserva", monto_centimos=centimos, moneda="PEN",
            estado="aprobado", email=req.email, culqi_charge_id=charge_id,
            concepto=req.concepto)
    return {"ok": True, "charge_id": charge_id}


@router.post("/webhook")
async def post_webhook(request: Request, t: str | None = None) -> dict:
    """Confirmación de Culqi. Filtro ligero por token (?t=) y, sobre todo,
    re-consulta el cargo con la sk para no confiar en el payload. Idempotente:
    acredita la recarga una sola vez."""
    if config.CULQI_WEBHOOK_TOKEN and t != config.CULQI_WEBHOOK_TOKEN:
        raise HTTPException(status_code=401, detail="webhook_token_invalido")
    try:
        evento = await request.json()
    except Exception:  # noqa: BLE001
        return {"ok": False, "error": "payload_invalido"}

    # El id del cargo puede venir en data.id o en el objeto raíz.
    data = evento.get("data") if isinstance(evento, dict) else None
    charge_id = None
    if isinstance(data, dict):
        charge_id = data.get("id")
    if not charge_id and isinstance(evento, dict):
        charge_id = evento.get("id")
    if not charge_id:
        return {"ok": False, "error": "sin_charge_id"}

    if stores.pago_por_charge(charge_id) is not None:
        return {"ok": True, "duplicado": True}  # ya procesado

    info = culqi.obtener_cargo(charge_id)
    if not info["ok"] or not info["capturado"]:
        return {"ok": False, "error": info.get("error", "cargo_no_capturado")}

    meta = info.get("metadata") or {}
    if meta.get("tipo") == "recarga" and meta.get("dueno_id"):
        stores.acreditar(meta["dueno_id"], info["monto_centimos"])
        stores.registrar_pago(
            # Cargo de Culqi: Culqi solo cobra en soles (PEN).
            tipo="recarga", monto_centimos=info["monto_centimos"], moneda="PEN",
            estado="aprobado", dueno_id=meta["dueno_id"],
            culqi_charge_id=charge_id, concepto="Recarga (webhook)")
        _aplicar_bono_recarga(
            meta["dueno_id"], info["monto_centimos"] / 100.0, charge_id)
    else:
        # fee u otro: sólo lo registramos (idempotencia/auditoría).
        stores.registrar_pago(
            tipo=meta.get("tipo", "fee_reserva"),
            # Cargo de Culqi: Culqi solo cobra en soles (PEN).
            monto_centimos=info["monto_centimos"], moneda="PEN",
            estado="aprobado", culqi_charge_id=charge_id,
            concepto="Confirmado por webhook")
    return {"ok": True}


# --- Cancelación de reservas desde el APK (política de devoluciones) ------
# El jugador cancela desde "Mis reservas" del app una reserva PAGADA EN LÍNEA
# (app o web). Es la MISMA regla y el mismo motor que la web (`web/router.py::
# estado_cancelacion` + `_cancelar_reserva`, `pagos/devoluciones.py`): a saldo
# 100 % con cargo al instante; al medio original el precio (el cargo solo en
# arrepentimiento); tarde = sin devolución. La devolución al medio original sale
# por Culqi con el cargo ligado a la liquidación (`cargo_id`); sin él, manual.
class CancelarReservaAppReq(BaseModel):
    ref: str                 # grupo `grp_…` o id de un turno suelto
    email: str               # correo del jugador (dueño de la reserva)
    medio: str = "original"  # saldo | original


def _filas_y_cancha_de_ref(ref: str):
    from web import router as _web  # perezoso: evita el ciclo web ↔ pagos
    from web import datos as _datos
    filas = _web._filas_de_ref(ref)
    c = _datos.cancha(filas[0]["cancha_id"]) if filas else None
    return _web, filas, c


@router.get("/reserva/cancelacion/{ref}", dependencies=_APP)
def get_cancelacion_reserva(ref: str, email: str = "",
                            x_user_token: str | None = Header(default=None)) -> dict:
    """Qué pasa si el jugador cancela AHORA: si puede, horas que faltan, si
    hay devolución y las OPCIONES (a saldo / al medio original) con montos y
    notas, para que el app las muestre ANTES de confirmar. Solo lee."""
    email = (email or "").strip().lower()
    if not email:
        return {"puede": False, "motivo": "sin_usuario"}
    _require_usuario(email, x_user_token)
    _web, filas, c = _filas_y_cancha_de_ref(ref)
    return _web.estado_cancelacion(filas, c, email)


@router.post("/reserva/cancelar", dependencies=_APP)
def post_cancelar_reserva(req: CancelarReservaAppReq,
                          x_user_token: str | None = Header(default=None)) -> dict:
    """Cancela la reserva del jugador y devuelve según la política. Libera el
    horario en `pichangol_reservas` (el app luego quita la copia local), revierte
    la liquidación del dueño y avisa por push al dueño y al jugador. El
    middleware persiste el snapshot."""
    email = (req.email or "").strip().lower()
    if not email:
        return {"ok": False, "error": "sin_usuario", "mensaje": "Inicia sesión para cancelar."}
    _require_usuario(email, x_user_token)
    _web, filas, c = _filas_y_cancha_de_ref(req.ref)
    return _web._cancelar_reserva(filas, c, email, medio=req.medio, quien=email)
