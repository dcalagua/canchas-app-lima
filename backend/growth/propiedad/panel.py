"""PANEL WEB de administración (piloto).

El admin de Pichangol entra desde el navegador, ve los reclamos de canchas y los
aprueba/rechaza. La aprobación es DIRECTA: al aprobar, la cancha queda activa
(sin validación en sitio todavía).

Seguridad: login por USUARIO + CONTRASEÑA (env `ADMIN_PANEL_USUARIOS`) que
emite una sesión firmada con expiración (ver `propiedad/admin_auth.py`); el
token clásico `ADMIN_PANEL_TOKEN` sigue aceptado como respaldo. Nada viaja en
la URL: la página guarda la sesión en el navegador (localStorage) y la manda
en la cabecera X-Admin-Token. Sin `ADMIN_PANEL_TOKEN`, el panel responde 503.
"""

from __future__ import annotations

import os
import re
import base64
import time

from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

import config
import empresa
from convocatorias import service as convocatorias_service
from db import pg
from db.store import stores
import storage_limpieza
from propiedad import admin_auth, reclamos
from config import MARCA, MARCA_DOMINIO  # noqa: E402 — nombre y dominio de marca (un solo lugar)

router = APIRouter(tags=["panel"])


def _check(token: str | None) -> None:
    if not config.ADMIN_PANEL_TOKEN:
        raise HTTPException(status_code=503, detail="panel_no_configurado")
    if not admin_auth.token_admin_valido(token):
        raise HTTPException(status_code=401, detail="token_invalido")


# ── Login usuario+contraseña (+ segundo paso) ───────────────────────────────
# Anti fuerza bruta por IP REAL (X-Forwarded-For: Railway termina TLS en su
# proxy y `request.client.host` es siempre el proxy) y también POR USUARIO
# (rotar IPs no ayuda). Tras MAX_INTENTOS fallos seguidos bloquea BLOQUEO_S y
# el bloqueo se DUPLICA en cada racha (hasta BLOQUEO_MAX_S). En memoria (una
# instancia en Railway; se reinicia con el proceso, suficiente para frenar un
# ataque en línea).
_intentos: dict[str, tuple[int, float, float]] = {}  # clave -> (fallos, bloqueado_hasta, bloqueo_actual)
MAX_INTENTOS = 5
BLOQUEO_S = 60.0
BLOQUEO_MAX_S = 15 * 60.0
ACCESOS_MAX = 200


def _ip_de(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        # El ÚLTIMO valor lo agrega el proxy de Railway (IP real); los primeros
        # los controla el cliente y servían para evadir el rate limit (C4).
        return xff.split(",")[-1].strip()[:64] or "?"
    return (request.client.host if request.client else "?")[:64]


def _bloqueado(*claves: str) -> bool:
    ahora = time.time()
    return any(ahora < _intentos.get(k, (0, 0.0, 0.0))[1] for k in claves if k)


def _fallo(*claves: str) -> None:
    ahora = time.time()
    for k in claves:
        if not k:
            continue
        fallos, _hasta, bloqueo = _intentos.get(k, (0, 0.0, 0.0))
        fallos += 1
        if fallos >= MAX_INTENTOS:
            bloqueo = min(BLOQUEO_MAX_S, (bloqueo * 2) if bloqueo else BLOQUEO_S)
            _intentos[k] = (0, ahora + bloqueo, bloqueo)
        else:
            _intentos[k] = (fallos, 0.0, bloqueo)


def _exito(*claves: str) -> None:
    for k in claves:
        _intentos.pop(k, None)


def _acceso(evento: str, usuario: str, ip: str, detalle: str = "") -> None:
    """Bitácora de accesos (la ve el operador en Mantenimiento → Seguridad)."""
    stores.admin_accesos.append({"ts": int(time.time()), "evento": evento, "usuario": (usuario or "")[:120],
                                 "ip": ip, "detalle": detalle[:160]})
    del stores.admin_accesos[:-ACCESOS_MAX]
    print(f"[admin] {evento} usuario={usuario or '-'} ip={ip} {detalle}", flush=True)


def _qr_data_url(texto: str) -> str:
    """QR del otpauth:// como data URL PNG (lib qrcode ya empaquetada)."""
    try:
        import io
        import qrcode
        img = qrcode.make(texto, box_size=6, border=2)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return ""


class LoginRequest(BaseModel):
    usuario: str
    clave: str
    dispositivo: str | None = None   # token "confío en este dispositivo" (d1.) si lo hay


class Login2faRequest(BaseModel):
    pre: str
    codigo: str
    recordar: bool = False


@router.get("/admin/api/gate")
def gate_info() -> dict:
    """Lo que la pantalla de login necesita saber (público, sin datos sensibles):
    si hay usuarios (entonces NO se ofrece "Entrar con token") y si hay 2.º paso."""
    return {"configurado": bool(config.ADMIN_PANEL_TOKEN), "usuarios": bool(admin_auth.usuarios_configurados()),
            "dos_pasos": admin_auth.dos_pasos_activo()}


def _respuesta_sesion(usuario: str, recordar: bool = False) -> dict:
    out = {"ok": True, "paso": "ok", "token": admin_auth.crear_sesion(usuario), "usuario": usuario}
    if recordar:
        out["dispositivo"] = admin_auth.crear_dispositivo(usuario)
    return out


@router.post("/admin/api/login")
def login(body: LoginRequest, request: Request) -> dict:
    """Paso 1: usuario+contraseña. Con 2FA activo devuelve un PRE-token y el
    paso que sigue (`codigo` si ya enroló su app, `enrolar` con el QR si no);
    si el navegador trae un dispositivo de confianza vigente, entra directo.
    503 si el panel/usuarios no están configurados; 429 si la IP o el usuario
    están bloqueados por intentos fallidos."""
    if not config.ADMIN_PANEL_TOKEN:
        raise HTTPException(status_code=503, detail="panel_no_configurado")
    if not admin_auth.usuarios_configurados():
        raise HTTPException(status_code=503, detail="usuarios_no_configurados")
    ip = _ip_de(request)
    usuario = (body.usuario or "").strip().lower()
    k_ip, k_usr = f"ip:{ip}", f"usr:{usuario}"
    if _bloqueado(k_ip, k_usr):
        _acceso("bloqueado", usuario, ip)
        raise HTTPException(status_code=429, detail="demasiados_intentos")
    if not admin_auth.credenciales_validas(body.usuario, body.clave):
        _fallo(k_ip, k_usr)
        _acceso("clave_mala", usuario, ip)
        raise HTTPException(status_code=401, detail="credenciales_invalidas")
    _exito(k_ip, k_usr)
    if not admin_auth.dos_pasos_activo():
        _acceso("login_ok", usuario, ip, "sin 2FA (ADMIN_2FA=0)")
        return _respuesta_sesion(usuario)
    if admin_auth.enrolado(usuario):
        if body.dispositivo and admin_auth.dispositivo_valido(body.dispositivo, usuario):
            _acceso("login_ok", usuario, ip, "dispositivo de confianza")
            return _respuesta_sesion(usuario)
        _acceso("clave_ok", usuario, ip, "espera código")
        return {"ok": True, "paso": "codigo", "pre": admin_auth.crear_pre_sesion(usuario), "usuario": usuario}
    sec = admin_auth.iniciar_enrolamiento(usuario)
    uri = admin_auth.otpauth_uri(usuario, sec)
    _acceso("clave_ok", usuario, ip, "debe enrolar 2FA")
    return {"ok": True, "paso": "enrolar", "pre": admin_auth.crear_pre_sesion(usuario), "usuario": usuario,
            "secreto": sec, "otpauth": uri, "qr": _qr_data_url(uri)}


@router.post("/admin/api/login/2fa")
def login_2fa(body: Login2faRequest, request: Request) -> dict:
    """Paso 2: código de la app (o código de recuperación XXXX-XXXX). Si el
    operador estaba enrolando, guarda su secreto y devuelve los códigos de
    recuperación UNA sola vez. `recordar` = dispositivo de confianza 30 días."""
    ip = _ip_de(request)
    usuario = admin_auth.usuario_de_pre_sesion(body.pre)
    if not usuario:
        raise HTTPException(status_code=401, detail="pre_invalido")
    k_ip, k_usr = f"ip:{ip}", f"2fa:{usuario}"
    if _bloqueado(k_ip, k_usr):
        _acceso("bloqueado", usuario, ip, "2FA")
        raise HTTPException(status_code=429, detail="demasiados_intentos")
    codigo = (body.codigo or "").strip()
    if admin_auth.enrolado(usuario):
        if admin_auth.totp_valido(usuario, admin_auth.secreto_de(usuario), codigo):
            _exito(k_ip, k_usr)
            _acceso("login_ok", usuario, ip, "2FA app")
            return _respuesta_sesion(usuario, body.recordar)
        if "-" in codigo and admin_auth.usar_recuperacion(usuario, codigo):
            _exito(k_ip, k_usr)
            _acceso("login_ok", usuario, ip, f"código de recuperación (quedan {admin_auth.recuperacion_restantes(usuario)})")
            return {**_respuesta_sesion(usuario, body.recordar), "recuperacion_usada": True,
                    "recuperacion_restantes": admin_auth.recuperacion_restantes(usuario)}
        _fallo(k_ip, k_usr)
        _acceso("2fa_mal", usuario, ip)
        raise HTTPException(status_code=401, detail="codigo_invalido")
    rec = admin_auth.confirmar_enrolamiento(usuario, codigo)
    if rec is None:
        _fallo(k_ip, k_usr)
        _acceso("2fa_mal", usuario, ip, "enrolando")
        raise HTTPException(status_code=401, detail="codigo_invalido")
    _exito(k_ip, k_usr)
    _acceso("enrolado", usuario, ip)
    return {**_respuesta_sesion(usuario, body.recordar), "recuperacion": rec}


# ── Seguridad (Mantenimiento → Seguridad) ────────────────────────────────────
class CorreoRequest(BaseModel):
    correo: str


class CodigoRequest(BaseModel):
    codigo: str


def _operador(x_admin_token: str | None) -> str:
    _check(x_admin_token)
    return admin_auth.usuario_de_sesion(x_admin_token)


@router.get("/admin/api/seguridad")
def get_seguridad(x_admin_token: str | None = Header(default=None)) -> dict:
    yo = _operador(x_admin_token)
    usuarios = []
    for correo in admin_auth.usuarios_configurados():
        usuarios.append({"correo": correo, "enrolado": admin_auth.enrolado(correo),
                         "desde": admin_auth.enrolado_desde(correo),
                         "recuperacion_restantes": admin_auth.recuperacion_restantes(correo)})
    return {"dos_pasos": admin_auth.dos_pasos_activo(), "yo": yo, "token_clasico": yo == "token",
            "usuarios": usuarios, "accesos": list(reversed(stores.admin_accesos[-60:])),
            "sesion_horas": admin_auth.SESION_HORAS, "dispositivo_dias": admin_auth.DISPOSITIVO_DIAS}


@router.post("/admin/api/seguridad/2fa/restablecer")
def post_seguridad_restablecer(body: CorreoRequest, request: Request,
                               x_admin_token: str | None = Header(default=None)) -> dict:
    """Quita el 2.º paso de un operador (perdió el teléfono): vuelve a enrolar
    en su próximo login. Lo hace otro operador con sesión, o el token clásico
    de ADMIN_PANEL_TOKEN (último recurso, desde Railway)."""
    yo = _operador(x_admin_token)
    correo = (body.correo or "").strip().lower()
    if correo not in admin_auth.usuarios_configurados():
        raise HTTPException(status_code=404, detail="usuario_desconocido")
    admin_auth.restablecer(correo)
    _acceso("2fa_restablecido", correo, _ip_de(request), f"por {yo}")
    return {"ok": True}


@router.post("/admin/api/seguridad/2fa/recuperacion")
def post_seguridad_recuperacion(body: CodigoRequest, request: Request,
                                x_admin_token: str | None = Header(default=None)) -> dict:
    """Códigos de recuperación nuevos para MÍ (invalida los anteriores). Exige
    un código vigente de la app para confirmar que soy yo."""
    yo = _operador(x_admin_token)
    if yo in ("", "token") or not admin_auth.enrolado(yo):
        raise HTTPException(status_code=400, detail="sin_2fa")
    if not admin_auth.totp_valido(yo, admin_auth.secreto_de(yo), body.codigo):
        raise HTTPException(status_code=401, detail="codigo_invalido")
    rec = admin_auth.generar_recuperacion(yo)
    _acceso("recuperacion_nueva", yo, _ip_de(request))
    return {"ok": True, "recuperacion": rec}


@router.post("/admin/api/seguridad/dispositivos/olvidar")
def post_seguridad_olvidar(request: Request, x_admin_token: str | None = Header(default=None)) -> dict:
    """Invalida todos mis "dispositivos de confianza": el próximo login vuelve a pedir el código."""
    yo = _operador(x_admin_token)
    if yo in ("", "token"):
        raise HTTPException(status_code=400, detail="sin_usuario")
    admin_auth.olvidar_dispositivos(yo)
    _acceso("dispositivos_olvidados", yo, _ip_de(request))
    return {"ok": True}


class DecidirRequest(BaseModel):
    aprobado: bool
    revisor: str | None = None


class LiberarRequest(BaseModel):
    revisor: str | None = None


class ModoRequest(BaseModel):
    modo: str


class ModoCanchaRequest(BaseModel):
    cancha_id: str
    modo: str | None = None


class ExigirUbicacionRequest(BaseModel):
    exigir: bool


class FotosReclamoRequest(BaseModel):
    minimo: int
    maximo: int | None = None


class FotosLocalesConfigRequest(BaseModel):
    minimo: int | None = None
    plazo_dias: int | None = None


class FotosLocalRequest(BaseModel):
    key: str
    dias: int | None = None


class ContactoRequest(BaseModel):
    contactos: dict[str, str]


class CanalRequest(BaseModel):
    canal: str


class EmpresaRequest(BaseModel):
    datos: dict[str, str]


class BancoRequest(BaseModel):
    pct: float


class ComisionSaldoRequest(BaseModel):
    # Tarifa de la comisión de reserva cuando se cobra del SALDO (billetera).
    # pct=None (o reset) → volver a la estándar (COMISION_PORC/COMISION_MIN).
    pct: float | None = None
    min_soles: float | None = None
    reset: bool = False


class MarketingConfigRequest(BaseModel):
    landing_soles: float | None = None
    redes_soles: float | None = None
    presencia_soles: float | None = None
    posts_limite_mes: int | None = None
    # Fase 3: tarifa propia para CLUBES/canchas. 0 (o vacío) = usar la base.
    landing_soles_club: float | None = None
    redes_soles_club: float | None = None
    presencia_soles_club: float | None = None


class ComisionRequest(BaseModel):
    # % por cobro digital de matrícula, por país (efectivo = 0%).
    pe: float | None = None
    ec: float | None = None
    bo: float | None = None


@router.get("/admin/api/sesion")
def sesion(x_admin_token: str | None = Header(default=None)) -> dict:
    """Valida el token (lo usa la pantalla de login del panel)."""
    _check(x_admin_token)
    return {"ok": True}


@router.get("/admin/api/reclamos")
def listar(estado: str | None = None,
           x_admin_token: str | None = Header(default=None)) -> list[dict]:
    _check(x_admin_token)
    from paises import pais_de_coordenadas
    filas = reclamos.listar(estado)
    for f in filas:  # país de la cancha: prefijo de WhatsApp y filtro de la torre
        f["pais"] = pais_de_coordenadas(f.get("lat"), f.get("lng"))
    return filas


@router.get("/admin/api/consulta/{que}")
def get_consulta(que: str, q: str = Query("", max_length=80), estado: str = Query("", max_length=20),
                 pagina: int = Query(1, ge=1), x_admin_token: str | None = Header(default=None)) -> dict:
    """SOLO LECTURA: canchas o reservas de la base compartida, por páginas."""
    _check(x_admin_token)
    from propiedad import consultas
    buscar = {"canchas": consultas.canchas, "reservas": consultas.reservas}.get(que)
    if buscar is None:
        raise HTTPException(status_code=404, detail="consulta_desconocida")
    if not pg.habilitado:
        raise HTTPException(status_code=503, detail="sin_base_de_datos")
    return buscar(q, estado, pagina)


@router.post("/admin/api/reclamo/{reclamo_id}/decidir")
def decidir(reclamo_id: int, req: DecidirRequest,
            x_admin_token: str | None = Header(default=None)) -> dict:
    """Aprobar = aprobación directa (cancha activa). Rechazar = triage rechazado."""
    _check(x_admin_token)
    if req.aprobado:
        return reclamos.aprobar_directo(reclamo_id, req.revisor)
    return reclamos.triage(reclamo_id, False, req.revisor)


@router.post("/admin/api/reclamo/{reclamo_id}/liberar")
def liberar_lugar_panel(reclamo_id: int, req: LiberarRequest,
                        x_admin_token: str | None = Header(default=None)) -> dict:
    """LIBERA el lugar: rechaza este reclamo y todos los del mismo lugar, y revoca
    la cancha. La ficha vuelve a ser reclamable (resuelve lugares atascados)."""
    _check(x_admin_token)
    return reclamos.liberar_lugar(reclamo_id, req.revisor or "panel")


@router.get("/admin/api/modo")
def get_modo_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Modo de aprobación de canchas (torre de control)."""
    _check(x_admin_token)
    return reclamos.config_modo()


@router.post("/admin/api/modo")
def set_modo_admin(req: ModoRequest,
                   x_admin_token: str | None = Header(default=None)) -> dict:
    """Cambia el modo GLOBAL de aprobación (marcha_blanca | nuevo_flujo)."""
    _check(x_admin_token)
    return reclamos.set_modo_global(req.modo)


@router.post("/admin/api/modo/cancha")
def set_modo_cancha_admin(req: ModoCanchaRequest,
                          x_admin_token: str | None = Header(default=None)) -> dict:
    """Fija/limpia el override de UNA cancha (modo=null vuelve al global)."""
    _check(x_admin_token)
    return reclamos.set_modo_cancha(req.cancha_id, req.modo)


@router.get("/admin/api/ubicacion")
def get_ubicacion_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """¿Se exige que el reclamante esté en la cancha (GPS) para aprobar?"""
    _check(x_admin_token)
    return {"exigir": reclamos.exigir_ubicacion(),
            "max_m": config.RECLAMO_UBICACION_MAX_M}


@router.post("/admin/api/ubicacion")
def set_ubicacion_admin(req: ExigirUbicacionRequest,
                        x_admin_token: str | None = Header(default=None)) -> dict:
    """Activa/desactiva la exigencia de ubicación coincidente para aprobar."""
    _check(x_admin_token)
    return reclamos.set_exigir_ubicacion(req.exigir)


@router.get("/admin/api/reclamo-fotos")
def get_reclamo_fotos_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Mínimo de FOTOS PROPIAS del local para aprobar un reclamo (0 = apagado)."""
    _check(x_admin_token)
    from propiedad import fotos_reclamo
    return {"minimo": fotos_reclamo.minimo(), "maximo": fotos_reclamo.maximo(), "max": fotos_reclamo.MAXIMO}


@router.post("/admin/api/reclamo-fotos")
def set_reclamo_fotos_admin(req: FotosReclamoRequest,
                            x_admin_token: str | None = Header(default=None)) -> dict:
    """Cambia el mínimo de fotos propias exigido al reclamar (0..8)."""
    _check(x_admin_token)
    from propiedad import fotos_reclamo
    return fotos_reclamo.set_minimo(req.minimo, req.maximo)


# ── PLAN ACADEMIA (suscripción tipo Spotify, 10-oct-2026) ─────────────────────
# `academia_plan.py`. Torre → Cobros → "Plan Academia": modelo (suscripción
# o comisión), precio por moneda, días de prueba y lista de academias con su
# estado; "+30 días" de cortesía.

class PlanAcademiaConfigRequest(BaseModel):
    modelo: str | None = None
    precios: dict | None = None
    prueba_dias: int | None = None
    paises: list[str] | None = None


class PlanAcademiaCortesiaRequest(BaseModel):
    dias: int = 30


@router.get("/admin/api/academias-plan")
def get_academias_plan_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import academia_plan as ap
    try:
        from web import datos as _d
        acads = _d.academias_publicas()
    except Exception:  # noqa: BLE001
        acads = []
    filas = []
    for a in acads:
        if not a.get("id"):
            continue
        e = ap.estado(a)
        r = stores.planes_academia.get(str(a["id"])) or {}
        filas.append({"id": a["id"], "nombre": a.get("nombre") or "", "dueno": a.get("dueno") or "",
                      "estado": e["estado"], "vence": e.get("vence"), "vence_txt": e.get("vence_txt", ""),
                      "dias": e.get("dias_restantes"), "precio": e["precio"], "simbolo": e["simbolo"],
                      "pagado": bool(r.get("pagado")), "auto_renovar": bool(r.get("auto_renovar", True)),
                      "yape": bool(ap.cobro_directo(a)),
                      "cobro": ((ap.cobro_directo(a) or {}).get("tipo") or "")})
    orden = {"vencida": 0, "prueba": 1, "activa": 2, "libre": 3}
    filas.sort(key=lambda x: (orden.get(x["estado"], 9), x["vence"] or ""))
    kpis = {k: sum(1 for f in filas if f["estado"] == k) for k in ("prueba", "activa", "vencida")}
    mrr = {}
    for f in filas:
        if f["estado"] == "activa" and f["pagado"]:
            mrr[f["simbolo"]] = round(mrr.get(f["simbolo"], 0) + f["precio"], 2)
    return {"config": ap.config_publica(), "academias": filas, "kpis": kpis, "mrr": mrr}


@router.post("/admin/api/academias-plan/config")
def set_academias_plan_admin(req: PlanAcademiaConfigRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import academia_plan as ap
    try:
        return ap.set_config(modelo_nuevo=req.modelo, precios=req.precios, prueba=req.prueba_dias,
                             paises=req.paises)
    except ValueError as ex:
        raise HTTPException(status_code=400, detail=str(ex)) from None


@router.post("/admin/api/academias-plan/{academia_id}/cortesia")
def cortesia_academia_plan_admin(academia_id: str, req: PlanAcademiaCortesiaRequest,
                                 x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import academia_plan as ap
    from web import datos as _d
    a = _d.academia(academia_id)
    try:
        return ap.extender_cortesia(academia_id, req.dias, a)
    except ValueError as ex:
        raise HTTPException(status_code=400, detail=str(ex)) from None


# ── YAPE AUTOMÁTICO (fase 2 del Plan Academia, 10-oct-2026) ───────────────────
# `yape_auto.py`. Torre → Cobros → "Yape automático": encender/pausar,
# paquetes de Android, expresiones de lectura (editables sin publicar APK),
# probador y últimas notificaciones leídas.

class YapeAutoConfigRequest(BaseModel):
    activo: bool | None = None
    paquetes: str | None = None
    regex_monto: str | None = None
    regex_codigo: str | None = None
    regex_nombre: str | None = None
    qr_regex_monto: str | None = None
    qr_regex_egreso: str | None = None
    ventana_horas: int | None = None


class YapeAutoProbarRequest(BaseModel):
    titulo: str = ""
    texto: str = ""


@router.get("/admin/api/yape-auto")
def get_yape_auto_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import yape_auto
    return yape_auto.resumen_torre()


@router.post("/admin/api/yape-auto/config")
def set_yape_auto_admin(req: YapeAutoConfigRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import yape_auto
    try:
        return yape_auto.set_config(req.model_dump())
    except ValueError as ex:
        raise HTTPException(status_code=400, detail=str(ex)) from None


@router.post("/admin/api/yape-auto/probar")
def probar_yape_auto_admin(req: YapeAutoProbarRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import yape_auto
    return {**yape_auto.leer(req.titulo, req.texto), "qr": yape_auto.leer_qr(req.titulo, req.texto)}


# ── FOTOS PROPIAS DE LOS LOCALES YA VERIFICADOS (campaña, 2-oct-2026) ─────────
# `propiedad/fotos_locales.py`. Torre → Aprobación y operación → "Fotos de
# los locales": KPIs, mínimo, plazo, lanzar/pausar y tabla por local con
# "Recordar ahora" y "Dar +15 días".

@router.get("/admin/api/fotos-locales")
def get_fotos_locales_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from propiedad import fotos_locales
    lst = fotos_locales.locales()
    for x in lst:
        reg = stores.fotos_locales.get(x["key"]) or {}
        x["ultimo_aviso"] = reg.get("ultimo_aviso") or ""
    return {"config": fotos_locales.config_publica(), "kpis": fotos_locales.kpis(lst), "locales": lst}


@router.post("/admin/api/fotos-locales/config")
def set_fotos_locales_admin(req: FotosLocalesConfigRequest,
                            x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from propiedad import fotos_locales
    return fotos_locales.set_config(req.minimo, req.plazo_dias)


@router.post("/admin/api/fotos-locales/lanzar")
def lanzar_fotos_locales_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Fija el inicio = hoy y avisa (push + correo) a los dueños que aún no
    tienen el mínimo de fotos propias."""
    _check(x_admin_token)
    from propiedad import fotos_locales
    return fotos_locales.lanzar()


@router.post("/admin/api/fotos-locales/pausar")
def pausar_fotos_locales_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from propiedad import fotos_locales
    return fotos_locales.pausar()


@router.post("/admin/api/fotos-locales/recordar")
def recordar_fotos_local_admin(req: FotosLocalRequest,
                               x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from propiedad import fotos_locales
    return fotos_locales.recordar(req.key)


@router.post("/admin/api/fotos-locales/prorroga")
def prorroga_fotos_local_admin(req: FotosLocalRequest,
                               x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from propiedad import fotos_locales
    return fotos_locales.prorrogar(req.key, req.dias or fotos_locales.PRORROGA_DIAS)


@router.get("/config/fotos-locales")
def get_fotos_locales_publico() -> dict:
    """PÚBLICO (APK y web): campaña de fotos propias y las canchas cuyo local
    ya NO usa fotos de Google (`sin_google`: tiene sus fotos o el plazo venció).
    El APK muestra en esas canchas SOLO las fotos propias."""
    from propiedad import fotos_locales
    return {**fotos_locales.config_publica(), "sin_google": fotos_locales.sin_google_ids()}


def _app_key(x_app_key: str | None = Header(default=None)) -> None:
    from pagos.router import _require_app_key
    _require_app_key(x_app_key)


@router.get("/fotos-locales/mios")
def get_fotos_locales_mios(email: str, x_app_key: str | None = Header(default=None),
                           x_user_token: str | None = Header(default=None)) -> dict:
    """APK (X-App-Key): estado de la campaña para los locales del dueño, para
    pintar el aviso "Sube N fotos de tu local antes del…" en Mis canchas."""
    _app_key(x_app_key)
    from pagos.router import _require_usuario
    from propiedad import fotos_locales
    em = (email or "").strip().lower()
    if not em or "@" not in em:
        raise HTTPException(status_code=400, detail="email_invalido")
    _require_usuario(em, x_user_token)
    lst = fotos_locales.locales_de_dueno(em)
    return {**fotos_locales.config_publica(),
            "locales": [fotos_locales.para_app(x) for x in lst if x["dueno"] == em]}


@router.get("/admin/api/pichangas/modo")
def get_pichangas_modo(x_admin_token: str | None = Header(default=None)) -> dict:
    """Modo GLOBAL de asignación de cupos de las pichangas (convocatorias)."""
    _check(x_admin_token)
    return convocatorias_service.config_modo()


@router.post("/admin/api/pichangas/modo")
def set_pichangas_modo(req: ModoRequest,
                       x_admin_token: str | None = Header(default=None)) -> dict:
    """Cambia el modo GLOBAL de asignación (orden_llegada | sorteo | equidad)."""
    _check(x_admin_token)
    return convocatorias_service.set_modo_global(req.modo)


@router.get("/admin/api/contacto")
def get_contacto_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Números LOCALES de contacto por país (para la torre de control)."""
    _check(x_admin_token)
    return {"contactos": reclamos.contactos_whatsapp(),
            "codigos": reclamos.COD_PAIS_CONTACTO}


@router.post("/admin/api/contacto")
def set_contacto_admin(req: ContactoRequest,
                       x_admin_token: str | None = Header(default=None)) -> dict:
    """Cambia los WhatsApp de contacto por país (torre de control)."""
    _check(x_admin_token)
    return reclamos.set_contactos_whatsapp(req.contactos)


@router.get("/admin/api/canal")
def get_canal_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Canal de comunicación que muestra el APK (torre de control)."""
    _check(x_admin_token)
    return reclamos.config_canal()


@router.post("/admin/api/canal")
def set_canal_admin(req: CanalRequest,
                    x_admin_token: str | None = Header(default=None)) -> dict:
    """Cambia el canal GLOBAL (pcg_primero | solo_pcg | whatsapp_libre)."""
    _check(x_admin_token)
    return reclamos.set_canal_comunicacion(req.canal)


def _meta_wa(clave: str) -> dict:
    """Prefijo (+51…) y bandera para los campos de WhatsApp por país."""
    for iso, _nom, cod, bandera in empresa.PAISES:
        if clave == f"contacto_whatsapp_{iso}":
            return {"prefijo": cod, "bandera": bandera}
    return {}


@router.get("/admin/api/empresa")
def get_empresa_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Datos de la EMPRESA (razón social, RUC, dirección, WhatsApp, correo,
    horario) que salen en la web, las páginas legales y el Libro de
    Reclamaciones. `datos` = valores crudos para el formulario; `vista` =
    cómo se pintan (WhatsApp bonito, wa.me, correo de privacidad efectivo)."""
    _check(x_admin_token)
    return {"datos": empresa.valores(), "vista": empresa.datos(),
            "campos": [{"clave": k, "etiqueta": et, "ayuda": ay, **_meta_wa(k)} for k, (et, ay) in empresa.CAMPOS.items()]}


@router.post("/admin/api/empresa")
def set_empresa_admin(req: EmpresaRequest,
                      x_admin_token: str | None = Header(default=None)) -> dict:
    """Guarda los datos de la empresa (torre de control). Valida correo,
    WhatsApp y obligatorios; el snapshot los persiste por ambiente."""
    _check(x_admin_token)
    try:
        empresa.guardar(req.datos)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **get_empresa_admin(x_admin_token)}


class CorreoPruebaRequest(BaseModel):
    para: str = ""


@router.get("/admin/api/correos")
def get_correos_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Correos de pago (recibo al que pagó + aviso al que recibe): proveedor,
    remitente, conteo por estado y los últimos de la bandeja."""
    _check(x_admin_token)
    import correos
    return correos.resumen()


@router.post("/admin/api/correos/prueba")
def post_correo_prueba(req: CorreoPruebaRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import correos
    try:
        return correos.correo_prueba(req.para)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)[:300])


@router.post("/admin/api/correos/{correo_id}/reintentar")
def post_correo_reintentar(correo_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import correos
    if not correos.reintentar(correo_id):
        raise HTTPException(status_code=409, detail="No se puede reintentar (ya salió o no tiene contenido)")
    return {"ok": True}


class ServicioExtraRequest(BaseModel):
    clave: str = ""
    nombre: str = ""
    emoji: str = ""
    tipo: str = "reserva"
    ambito: str = "cancha"
    deportes: list[str] = []
    activo: bool = True
    nuevo: bool = False


class ActivoRequest(BaseModel):
    activo: bool


class EstadoSugerenciaRequest(BaseModel):
    estado: str = "atendida"


@router.get("/admin/api/servicios-extra")
def get_servicios_extra_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Catálogo GLOBAL de servicios extra (torre → Comunicación → Servicios
    extra) + sugerencias de dueños pendientes."""
    _check(x_admin_token)
    import servicios_extra as _se
    return {"servicios": _se.catalogo(solo_activos=False), "tipos": _se.TIPOS, "ambitos": _se.AMBITOS,
            "sugerencias": _se.sugerencias(), "version": stores.servicios_extra_version}


@router.post("/admin/api/servicios-extra")
def set_servicio_extra_admin(req: ServicioExtraRequest,
                             x_admin_token: str | None = Header(default=None)) -> dict:
    """Alta (`nuevo=true`) o edición de un servicio del catálogo."""
    _check(x_admin_token)
    import servicios_extra as _se
    try:
        fila = _se.guardar(req.model_dump(exclude={"nuevo"}), nuevo=req.nuevo)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "servicio": fila, **get_servicios_extra_admin(x_admin_token)}


@router.post("/admin/api/servicios-extra/{clave}/activo")
def set_servicio_extra_activo(clave: str, req: ActivoRequest,
                              x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import servicios_extra as _se
    if _se.activar(clave, req.activo) is None:
        raise HTTPException(status_code=404, detail="servicio_no_existe")
    return {"ok": True, **get_servicios_extra_admin(x_admin_token)}


@router.post("/admin/api/servicios-extra/sugerencias/{sug_id}")
def set_sugerencia_servicio(sug_id: str, req: EstadoSugerenciaRequest,
                            x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    import servicios_extra as _se
    if _se.atender_sugerencia(sug_id, req.estado) is None:
        raise HTTPException(status_code=404, detail="sugerencia_no_existe")
    return {"ok": True, **get_servicios_extra_admin(x_admin_token)}


class PostRedesRequest(BaseModel):
    fotos: list[str] = []          # URLs https del bucket o data:image (adjuntas)
    titulo: str = ""
    subtitulo: str = ""
    pie: str = MARCA_DOMINIO
    etiqueta: str = ""
    formato: str = "cuadrado"
    texto: str = ""                # texto del post (solo al publicar)
    plantilla: str = ""
    cancha_id: str = ""
    video_id: str = ""             # video subido antes a /admin/api/redes/pichangol/video (publica video en vez de foto)
    imagen: str = ""               # data URL de la VISTA PREVIA que el operador vio: se publica tal cual (sin recomponer)
    enfoque: str = ""              # ángulo elegido/usado por el redactor IA (se guarda en el historial para no repetir)
    fuente: str = ""               # 'ia' | 'banco' | 'plantilla' | 'manual'
    usar_pulido: bool = True       # video: publicar la versión pulida si existe (False = el original tal cual)


class PulirVideoRequest(BaseModel):
    formato: str = "vertical"      # vertical 9:16 · cuadrado 1:1 · original
    logo: bool = True
    intro: bool = True
    cierre: bool = True
    rotulo: bool = True
    titulo: str = ""
    subtitulos: bool = True
    segmentos: list[dict] | None = None   # subtítulos corregidos por el operador (None = transcribir / usar la transcripción guardada)
    resaltar: bool = True
    musica: bool | None = None            # compat: True = auto, False = sin música
    musica_modo: str = ""                 # auto | fondo | protagonista | no
    mood: str = ""                        # chill | energetico | epico
    musica_pista: str = ""                # id de "Mi música" (Google Drive); vacío = música original sintetizada
    musica_desde: float | None = None     # segundo desde el que arranca la pista (None = el inicio sugerido, donde empieza a sonar)


class RedactarRedesRequest(BaseModel):
    cancha_id: str = ""
    tono: str = "cercano"
    enfoque: str = "auto"
    tema: str = ""
    evitar: list[str] = []         # textos ya generados en esta sesión (para "otra versión")


def _redes_canchas() -> list[dict]:
    """Locales con fotos reales para el compositor (agrupados por local)."""
    from web import datos as _wd
    out: dict[str, dict] = {}
    for c in _wd.canchas_publicas():
        fotos = [u for u in ([c.get("foto_url")] + list(c.get("fotos") or [])) if isinstance(u, str) and u.startswith("https://")]
        fotos = list(dict.fromkeys(fotos))
        if not fotos:
            continue
        local = (c.get("club") or c.get("nombre") or "").strip()
        k = local.lower()
        if k not in out:
            out[k] = {"local": local, "zona": c.get("barrio") or c.get("distrito") or "", "canchas": [], "fotos": [],
                      "verificada": bool(c.get("verificada")), "muestra": {"id": c["id"], "club": c.get("club"), "nombre": c.get("nombre"),
                      "barrio": c.get("barrio"), "distrito": c.get("distrito"), "deporte": c.get("deporte"), "deportes": c.get("deportes"),
                      "precio_hora": c.get("precio_hora"), "moneda": c.get("moneda"), "lat": c.get("lat"), "lng": c.get("lng"),
                      "hora_apertura": c.get("hora_apertura"), "hora_cierre": c.get("hora_cierre"), "verificada": bool(c.get("verificada")),
                      "dueno": (c.get("dueno") or "").strip().lower()}}
        out[k]["canchas"].append({"id": c["id"], "nombre": c.get("nombre"), "deporte": c.get("deporte")})
        for u in fotos:
            if u not in out[k]["fotos"]:
                out[k]["fotos"].append(u)
    return sorted(out.values(), key=lambda x: (not x["verificada"], x["local"]))


@router.get("/admin/api/redes/pichangol")
def get_redes_pichangol(x_admin_token: str | None = Header(default=None)) -> dict:
    """Publicar en la PÁGINA de Facebook de Pichangol: estado de credenciales,
    plantillas, locales con fotos reales e historial."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    from marketing import video_pulido as _vp
    return {"facebook": _pr.estado_pagina(), "plantillas": {k: {"nombre": v["nombre"]} for k, v in _pr.PLANTILLAS.items()},
            "formatos": list(_pr.FORMATOS), "locales": _redes_canchas(), "historial": _pr.historial(), "max_fotos": _pr.MAX_FOTOS,
            "video_max_mb": _pr.VIDEO_MAX_MB, "video_extensiones": sorted(_pr.VIDEO_EXTENSIONES),
            "ia": {"disponible": bool(config.ANTHROPIC_API_KEY), "enfoques": {k: v.split(":")[0].split(".")[0][:60] for k, v in _pr.ENFOQUES.items()},
                   "tonos": list(_pr.TONOS)},
            "pulido": {"disponible": _vp.disponible(), "subtitulos": _vp.subtitulos_disponibles(), "formatos": list(_vp.FORMATOS)}}


class TokenRedesRequest(BaseModel):
    token: str = ""


@router.get("/admin/api/redes/biblioteca")
def get_redes_biblioteca(x_admin_token: str | None = Header(default=None)) -> dict:
    """Biblioteca de marca (fotos/videos importados de Google Fotos) + estado de la conexión."""
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    return {"ok": True, **_bib.estado(), "items": _bib.items(), "video_max_mb": _bib.VIDEO_MAX_BYTES // (1024 * 1024)}


@router.get("/admin/api/redes/biblioteca/google/autorizar")
def get_redes_biblioteca_autorizar(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    if not _bib.credenciales():
        raise HTTPException(status_code=409, detail="Faltan GOOGLE_WEB_CLIENT_ID y GOOGLE_WEB_CLIENT_SECRET en Railway (cliente OAuth 'Aplicación web').")
    if not _bib.redirect_uri():
        raise HTTPException(status_code=409, detail="Falta PUBLIC_BASE_URL en Railway para armar la URI de redirección.")
    return {"ok": True, "url": _bib.url_autorizacion(), "redirect_uri": _bib.redirect_uri()}


@router.get("/admin/api/redes/biblioteca/google/callback", response_class=HTMLResponse)
def get_redes_biblioteca_callback(code: str = "", state: str = "", error: str = "") -> HTMLResponse:
    """Vuelta de Google (sin cabecera de admin): el `state` firmado por la torre es la prueba."""
    from marketing import biblioteca as _bib
    def _pagina(titulo: str, cuerpo: str, ok: bool) -> HTMLResponse:
        return HTMLResponse(f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>{titulo}</title>"
                            "<style>body{font-family:system-ui,sans-serif;background:#F4F7FA;margin:0;display:flex;align-items:center;justify-content:center;height:100vh}"
                            ".c{background:#fff;border-radius:18px;padding:28px 32px;max-width:460px;box-shadow:0 8px 30px rgba(0,0,0,.08);text-align:center}"
                            f"h1{{font-size:20px;color:{'#0B7A57' if ok else '#B42318'}}}p{{color:#444;line-height:1.5}}</style></head>"
                            f"<body><div class='c'><h1>{titulo}</h1><p>{cuerpo}</p><p><b>Ya puedes cerrar esta pestaña y volver a la torre.</b></p></div></body></html>",
                            status_code=200 if ok else 400)
    if error:
        return _pagina("Google canceló la conexión", f"Motivo: {error}", False)
    if not _bib.estado_valido(state):
        return _pagina("Enlace vencido", "La autorización no salió de la torre o pasaron más de 10 minutos. Vuelve a la torre y pulsa Conectar de nuevo.", False)
    try:
        r = _bib.canjear_codigo(code)
    except Exception as exc:  # noqa: BLE001
        return _pagina("No se pudo conectar", str(exc)[:300], False)
    print(f"[biblioteca] Google Fotos conectado ({r.get('cuenta') or 'sin correo'})", flush=True)
    return _pagina("Google Fotos conectado ✓", f"Cuenta: {r.get('cuenta') or 'conectada'}. Desde la torre podrás elegir fotos y videos.", True)


@router.post("/admin/api/redes/biblioteca/google/desconectar")
def post_redes_biblioteca_desconectar(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    _bib.desconectar()
    return {"ok": True, **_bib.estado()}


@router.post("/admin/api/redes/biblioteca/google/sesion")
def post_redes_biblioteca_sesion(x_admin_token: str | None = Header(default=None)) -> dict:
    """Abre una sesión del selector de Google Fotos: la torre abre `pickerUri` en otra pestaña."""
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    if not _bib.conectado():
        raise HTTPException(status_code=409, detail="Conecta Google Fotos primero.")
    try:
        return {"ok": True, **_bib.crear_sesion()}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)[:300])


@router.get("/admin/api/redes/biblioteca/google/sesion/{sesion_id}")
def get_redes_biblioteca_sesion(sesion_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
    """Sondeo: cuando el director terminó de elegir, importa a la biblioteca y devuelve el resultado."""
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    try:
        e = _bib.estado_sesion(sesion_id)
        if not e["listo"]:
            return {"ok": True, "listo": False}
        r = _bib.importar_sesion(sesion_id)
        return {"ok": True, "listo": True, **r, "items": _bib.items(), **{k: v for k, v in _bib.estado().items() if k in ("fotos", "videos")}}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)[:300])


@router.post("/admin/api/redes/biblioteca/{item_id}/quitar")
def post_redes_biblioteca_quitar(item_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    if not _bib.quitar(item_id):
        raise HTTPException(status_code=404, detail="Ya no está en la biblioteca.")
    return {"ok": True, "items": _bib.items()}


@router.get("/admin/api/redes/musica")
def get_redes_musica(x_admin_token: str | None = Header(default=None)) -> dict:
    """Mi música: pistas propias sincronizadas desde una carpeta de Google Drive + estado de la conexión."""
    _check(x_admin_token)
    from marketing import musica_drive as _md
    return {"ok": True, **_md.estado(), "items": _md.items(), "carpetas": _md.carpetas()}


@router.get("/admin/api/redes/musica/google/autorizar")
def get_redes_musica_autorizar(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    from marketing import musica_drive as _md
    if not _bib.credenciales():
        raise HTTPException(status_code=409, detail="Faltan GOOGLE_WEB_CLIENT_ID y GOOGLE_WEB_CLIENT_SECRET en Railway (cliente OAuth 'Aplicación web').")
    if not _bib.redirect_uri():
        raise HTTPException(status_code=409, detail="Falta PUBLIC_BASE_URL en Railway para armar la URI de redirección.")
    return {"ok": True, "url": _md.url_autorizacion()}


class MusicaCarpetaRequest(BaseModel):
    enlace: str = ""


@router.get("/admin/api/redes/musica/carpetas")
def get_redes_musica_carpetas(q: str = "", x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import musica_drive as _md
    if not _md.conectado():
        raise HTTPException(status_code=409, detail="Conecta Google Drive primero.")
    try:
        return {"ok": True, "carpetas": _md.buscar_carpetas(q)}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)[:300])


@router.post("/admin/api/redes/musica/carpeta")
def post_redes_musica_carpeta(req: MusicaCarpetaRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import musica_drive as _md
    if not _md.conectado():
        raise HTTPException(status_code=409, detail="Conecta Google Drive primero.")
    try:
        c = _md.elegir_carpeta(req.enlace)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)[:300])
    return {"ok": True, "carpeta": c, **{k: v for k, v in _md.estado().items() if k != "carpeta"}}


@router.post("/admin/api/redes/musica/sincronizar")
def post_redes_musica_sincronizar(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import musica_drive as _md
    try:
        r = _md.sincronizar()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=409 if "primero" in str(exc) else 502, detail=str(exc)[:300])
    return {"ok": True, **r, "items": _md.items(), "carpetas": _md.carpetas(), **_md.estado()}


@router.post("/admin/api/redes/musica/{item_id}/quitar")
def post_redes_musica_quitar(item_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import musica_drive as _md
    if not _md.quitar(item_id):
        raise HTTPException(status_code=404, detail="Esa pista ya no está en Mi música.")
    return {"ok": True, "items": _md.items()}


class VideoDesdeFotosRequest(BaseModel):
    fotos: list[str] = []
    formato: str = "vertical"
    segundos: float = 2.8


@router.post("/admin/api/redes/pichangol/video/desde-fotos")
def post_redes_video_desde_fotos(req: VideoDesdeFotosRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    """Fotos elegidas → clip con movimiento (Ken Burns + fundidos), que entra al flujo de pulido con música."""
    _check(x_admin_token)
    from marketing import foto_video as _fv
    from marketing import post_redes as _pr
    if not req.fotos:
        raise HTTPException(status_code=400, detail="Elige al menos una foto.")
    if req.formato not in _fv.FORMATOS:
        raise HTTPException(status_code=400, detail="Formato no válido.")
    try:
        datos = [_pr._abrir_url(u) for u in req.fotos[:_fv.MAX_FOTOS]]
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo leer una foto: {str(exc)[:160]}")
    v = _pr.iniciar_video("fotos-con-movimiento.mp4")
    try:
        info = _fv.generar(datos, v["ruta"], formato=req.formato, segundos=req.segundos)
    except Exception as exc:  # noqa: BLE001
        _pr.descartar_video(v["id"])
        raise HTTPException(status_code=502, detail=f"No se pudo armar el video: {str(exc)[:200]}")
    v = _pr.confirmar_video(v["id"], os.path.getsize(v["ruta"]))
    _pr.anotar_video(v["id"], desde_fotos=len(datos))
    print(f"[fotos-video] {v['id']} · {len(datos)} fotos · {info['duracion']} s · {req.formato}", flush=True)
    return {"ok": True, "video_id": v["id"], "nombre": v["nombre"], "bytes": v["bytes"], "duracion": info["duracion"], "ancho": info["ancho"], "alto": info["alto"]}


@router.post("/admin/api/redes/pichangol/video/desde-biblioteca/{item_id}")
def post_redes_video_desde_biblioteca(item_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
    """Trae un video de la biblioteca al flujo de publicación (queda como video temporal, listo para pulir con música)."""
    _check(x_admin_token)
    from marketing import biblioteca as _bib
    from marketing import post_redes as _pr
    x = _bib.item(item_id)
    if not x or x.get("tipo") != "video":
        raise HTTPException(status_code=404, detail="Ese video ya no está en la biblioteca.")
    try:
        origen = _bib.descargar_a_temporal(item_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"No se pudo traer el video: {str(exc)[:200]}")
    v = _pr.iniciar_video(x.get("nombre") or f"{item_id}.mp4")
    import shutil
    shutil.copyfile(origen, v["ruta"])
    v = _pr.confirmar_video(v["id"], os.path.getsize(v["ruta"]))
    _pr.anotar_video(v["id"], biblioteca_id=item_id)
    return {"ok": True, "video_id": v["id"], "nombre": v["nombre"], "bytes": v["bytes"], "url": x.get("url", "")}


class AgenteConfigRequest(BaseModel):
    activo: bool | None = None
    hora: str | None = None
    zona: str | None = None
    modo: str | None = None
    tono: str | None = None
    plan: dict | None = None
    destacar_pro: bool | None = None
    videos: str | None = None      # 'auto' | 'nunca'


class AgenteCorrerRequest(BaseModel):
    publicar: bool = False         # False = deja borrador; True = publica ya
    audiencia: str | None = None
    enfoque: str | None = None


class BorradorEditarRequest(BaseModel):
    titulo: str | None = None
    subtitulo: str | None = None
    etiqueta: str | None = None
    texto: str | None = None


@router.get("/admin/api/redes/agente")
def get_redes_agente(x_admin_token: str | None = Header(default=None)) -> dict:
    """Agente de marketing 24×7: configuración, próxima corrida, borradores y bitácora."""
    _check(x_admin_token)
    from marketing import agente_redes as _ag
    return {"ok": True, **_ag.resumen()}


@router.post("/admin/api/redes/agente")
def post_redes_agente(req: AgenteConfigRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import agente_redes as _ag
    datos = {k: v for k, v in req.model_dump().items() if v is not None}
    try:
        cfg = _ag.guardar_configuracion(datos)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    print(f"[agente] configuración: activo={cfg['activo']} hora={cfg['hora']} {cfg['zona']} modo={cfg['modo']}", flush=True)
    return {"ok": True, **_ag.resumen()}


@router.post("/admin/api/redes/agente/correr")
def post_redes_agente_correr(req: AgenteCorrerRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    """Corre el agente AHORA (prueba u oportunidad): publica o deja borrador según `publicar`."""
    _check(x_admin_token)
    from marketing import agente_redes as _ag
    r = _ag.ejecutar(forzar=True, publicar=req.publicar, audiencia=req.audiencia, enfoque=req.enfoque)
    if not r.get("ok"):
        raise HTTPException(status_code=502 if r.get("motivo") == "error_facebook" else 409, detail={"sin_credenciales": "Configura el token de Facebook primero.",
                            "error_creativo": f"No se pudo crear la pieza: {r.get('detalle', '')}"}.get(r.get("motivo"), f"{r.get('motivo')}: {r.get('detalle', '')}"))
    return {"ok": True, "publicado": bool(r.get("publicado")), "url": r.get("url", ""), **_ag.resumen()}


@router.get("/admin/api/redes/agente/borrador/{bid}/imagen")
def get_redes_agente_imagen(bid: str, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import agente_redes as _ag
    from marketing import post_redes as _pr
    b = _ag.borrador(bid)
    if not b:
        raise HTTPException(status_code=404, detail="El borrador ya no existe.")
    import base64 as _b64
    png = _ag.componer_receta(b)
    return {"ok": True, "imagen": f"data:{_pr.MIME};base64," + _b64.b64encode(png).decode()}


@router.post("/admin/api/redes/agente/borrador/{bid}/editar")
def post_redes_agente_editar(bid: str, req: BorradorEditarRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import agente_redes as _ag
    b = _ag.editar_borrador(bid, **req.model_dump())
    if not b:
        raise HTTPException(status_code=404, detail="El borrador ya no existe.")
    return {"ok": True, "borrador": b}


@router.post("/admin/api/redes/agente/borrador/{bid}/{accion}")
def post_redes_agente_borrador(bid: str, accion: str, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import agente_redes as _ag
    if accion == "aprobar":
        r = _ag.aprobar_borrador(bid)
        if not r.get("ok"):
            raise HTTPException(status_code=502, detail=r.get("error", "No se pudo publicar"))
        return {"ok": True, "url": r.get("url", ""), **_ag.resumen()}
    if accion == "descartar":
        _ag.descartar_borrador(bid)
        return {"ok": True, **_ag.resumen()}
    if accion == "regenerar":
        b = _ag.regenerar_borrador(bid)
        if not b:
            raise HTTPException(status_code=404, detail="El borrador ya no existe.")
        return {"ok": True, "borrador": b, **_ag.resumen()}
    raise HTTPException(status_code=404, detail="Acción desconocida.")


@router.post("/admin/api/redes/pichangol/token")
def post_redes_token(req: TokenRedesRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    """El operador pega un token nuevo (del Explorador de la API Graph); la torre lo
    convierte en token de PÁGINA permanente y lo guarda cifrado. No pasa por Railway."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    r = _pr.guardar_token_operador(req.token)
    if not r.get("ok"):
        raise HTTPException(status_code=400, detail=r.get("error", "Token inválido"))
    print(f"[redes] token de Facebook actualizado desde la torre · tipo={r.get('tipo')} · derivado={r.get('derivado')}", flush=True)
    return {**r, "facebook": _pr.estado_pagina()}


@router.post("/admin/api/redes/pichangol/token/olvidar")
def post_redes_token_olvidar(x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import post_redes as _pr
    _pr.olvidar_token_guardado()
    return {"ok": True, "facebook": _pr.estado_pagina()}


@router.post("/admin/api/redes/pichangol/redactar")
def post_redes_redactar(req: RedactarRedesRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    """Redacta con IA título, subtítulo, etiqueta y texto para el local elegido, con un
    enfoque distinto a los recientes y sin repetir ganchos ya publicados."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    c = next((l["muestra"] for l in _redes_canchas() if any(x["id"] == req.cancha_id for x in l["canchas"])), None) if req.cancha_id else None
    r = _pr.redactar(c, req.tono, req.enfoque, req.tema, req.evitar[-8:])
    return {"ok": True, **r}


@router.post("/admin/api/redes/pichangol/video")
async def post_redes_video(request: Request, nombre: str = "", x_admin_token: str | None = Header(default=None)) -> dict:
    """Recibe un VIDEO (cuerpo crudo, streaming a disco) para publicarlo luego en la
    página. Devuelve `video_id` temporal (vence en 2 h); el tope es `FB_VIDEO_MAX_MB`."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    tope = _pr.VIDEO_MAX_MB * 1024 * 1024
    try:
        declarado = int(request.headers.get("content-length") or 0)
    except ValueError:
        declarado = 0
    if declarado > tope:
        raise HTTPException(status_code=413, detail=f"El video pesa {declarado // (1024 * 1024)} MB; el máximo es {_pr.VIDEO_MAX_MB} MB.")
    try:
        v = _pr.iniciar_video(nombre)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    total = 0
    try:
        with open(v["ruta"], "wb") as f:
            async for trozo in request.stream():
                total += len(trozo)
                if total > tope:
                    raise HTTPException(status_code=413, detail=f"El video supera el máximo de {_pr.VIDEO_MAX_MB} MB.")
                f.write(trozo)
    except HTTPException:
        _pr.descartar_video(v["id"])
        raise
    except Exception as exc:  # noqa: BLE001
        _pr.descartar_video(v["id"])
        raise HTTPException(status_code=400, detail=f"No se pudo guardar el video: {str(exc)[:120]}")
    if total == 0:
        _pr.descartar_video(v["id"])
        raise HTTPException(status_code=400, detail="El video llegó vacío.")
    v = _pr.confirmar_video(v["id"], total)
    print(f"[redes] video recibido {v['id']} · {v['nombre']!r} · {total // 1024} KB", flush=True)
    return {"ok": True, "video_id": v["id"], "nombre": v["nombre"], "bytes": total, "expira_en_s": _pr.VIDEO_TTL}


@router.post("/admin/api/redes/pichangol/video/{video_id}/descartar")
def post_redes_video_descartar(video_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import post_redes as _pr
    from marketing import video_pulido as _vp
    _pr.descartar_video(video_id)
    _vp.olvidar(video_id)
    return {"ok": True}


@router.post("/admin/api/redes/pichangol/video/{video_id}/pulir")
def post_redes_video_pulir(video_id: str, req: PulirVideoRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    """Arranca en segundo plano el PULIDO con estilo Pichangol (intro, marca de agua,
    rótulo, subtítulos Whisper, cierre, música si no hay audio). Se sondea con /estado."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    from marketing import video_pulido as _vp
    v = _pr.video(video_id)
    if not v:
        raise HTTPException(status_code=404, detail="El video ya no está en la torre (vence a las 2 h). Súbelo de nuevo.")
    if not _vp.disponible():
        raise HTTPException(status_code=503, detail="FFmpeg no está disponible en este servidor.")
    if req.formato not in _vp.FORMATOS:
        raise HTTPException(status_code=400, detail="Formato no válido.")
    if req.subtitulos and req.segmentos is None and not v.get("transcripcion") and not _vp.subtitulos_disponibles():
        raise HTTPException(status_code=409, detail="Los subtítulos automáticos necesitan OPENAI_API_KEY en este ambiente. Desmarca Subtítulos o configura la llave.")
    opciones = {"formato": req.formato, "logo": req.logo, "intro": req.intro, "cierre": req.cierre, "rotulo": req.rotulo,
                "titulo": (req.titulo or "").strip()[:80], "subtitulos": req.subtitulos, "segmentos": req.segmentos if req.subtitulos else [],
                "resaltar": req.resaltar}
    if req.musica is not None:
        opciones["musica"] = req.musica
    if req.musica_modo:
        if req.musica_modo not in _vp.MODOS_MUSICA:
            raise HTTPException(status_code=400, detail="Modo de música no válido.")
        opciones["musica_modo"] = req.musica_modo
    if req.mood:
        if req.mood not in _vp.MOODS_MUSICA:
            raise HTTPException(status_code=400, detail="Estilo de música no válido.")
        opciones["mood"] = req.mood
    if req.musica_pista:
        from marketing import musica_drive as _md
        pista = _md.resolver_pista(req.musica_pista)        # id, "carpeta:<género>" o "cualquiera"
        if not pista:
            raise HTTPException(status_code=404, detail="Esa pista ya no está en Mi música. Sincroniza la carpeta de Drive.")
        try:
            opciones["musica_ruta"] = _md.descargar_a_temporal(pista["id"])
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=502, detail=f"No se pudo traer la pista: {str(exc)[:200]}")
        opciones["musica_pista"] = pista["id"]
        opciones["musica_nombre"] = pista.get("nombre", "")
        desde = float(req.musica_desde) if req.musica_desde is not None else float(pista.get("inicio_sugerido") or 0)
        if desde < 0 or desde > 600:
            raise HTTPException(status_code=400, detail="El segundo de inicio de la pista debe estar entre 0 y 600.")
        opciones["musica_desde"] = desde
    salida = os.path.splitext(v["ruta"])[0] + "_pulido.mp4"

    def _al_terminar(vid, res, transcripcion):
        _pr.anotar_video(vid, pulido=res["ruta"], pulido_info={k: res[k] for k in ("ancho", "alto", "duracion", "bytes", "segmentos")},
                         transcripcion=transcripcion or v.get("transcripcion"))
    ok = _vp.iniciar_trabajo(video_id, v["ruta"], salida, opciones, transcripcion_previa=v.get("transcripcion") if req.segmentos is None else None,
                             al_terminar=_al_terminar)
    if not ok:
        raise HTTPException(status_code=409, detail="Ya hay un pulido en curso para este video.")
    print(f"[pulido] {video_id} iniciado · {req.formato} · subs={req.subtitulos}", flush=True)
    return {"ok": True, "estado": _vp.estado(video_id)}


@router.get("/admin/api/redes/pichangol/video/{video_id}/estado")
def get_redes_video_estado(video_id: str, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import post_redes as _pr
    from marketing import video_pulido as _vp
    v = _pr.video(video_id)
    if not v:
        raise HTTPException(status_code=404, detail="El video ya no está en la torre.")
    e = _vp.estado(video_id)
    return {"ok": True, "estado": e.get("estado"), "progreso": e.get("progreso", 0), "mensaje": e.get("mensaje", ""), "error": e.get("error", ""),
            "pulido": bool(v.get("pulido") and os.path.exists(v["pulido"])), "pulido_info": v.get("pulido_info") or {},
            "transcripcion": v.get("transcripcion") or (e.get("transcripcion") or None)}


@router.get("/admin/api/redes/pichangol/video/{video_id}/archivo")
def get_redes_video_archivo(video_id: str, cual: str = "pulido", x_admin_token: str | None = Header(default=None)):
    """El MP4 (original o pulido) para la vista previa de la torre (se pide con fetch + cabecera)."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    v = _pr.video(video_id)
    if not v:
        raise HTTPException(status_code=404, detail="El video ya no está en la torre.")
    ruta = v.get("pulido") if cual == "pulido" else v["ruta"]
    if not ruta or not os.path.exists(ruta):
        raise HTTPException(status_code=404, detail="Todavía no hay versión pulida.")
    return FileResponse(ruta, media_type="video/mp4", filename=os.path.basename(ruta))


@router.post("/admin/api/redes/pichangol/plantilla")
def post_redes_plantilla(req: PostRedesRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    """Rellena título/subtítulo/texto de una plantilla con los datos del local elegido."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    c = next((l["muestra"] for l in _redes_canchas() if any(x["id"] == req.cancha_id for x in l["canchas"])), None) if req.cancha_id else None
    return {"ok": True, "titulo": _pr.rellenar(req.plantilla, c, "titulo"), "subtitulo": _pr.rellenar(req.plantilla, c, "subtitulo"),
            "texto": _pr.rellenar(req.plantilla, c, "texto")}


@router.post("/admin/api/redes/pichangol/previsualizar")
def post_redes_previsualizar(req: PostRedesRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    _check(x_admin_token)
    from marketing import post_redes as _pr
    try:
        png = _pr.componer(req.fotos, req.titulo, req.subtitulo, req.pie, req.formato, req.etiqueta)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo componer la imagen: {str(exc)[:160]}")
    import base64 as _b64
    return {"ok": True, "imagen": f"data:{_pr.MIME};base64," + _b64.b64encode(png).decode(), "bytes": len(png), "extension": _pr.EXTENSION}


@router.post("/admin/api/redes/pichangol/publicar")
def post_redes_publicar(req: PostRedesRequest, x_admin_token: str | None = Header(default=None)) -> dict:
    """Compone y PUBLICA en la página de Facebook (foto + texto). Sin
    credenciales responde 409 `sin_credenciales` con la guía."""
    _check(x_admin_token)
    from marketing import post_redes as _pr
    if not _pr.configurado():
        raise HTTPException(status_code=409, detail="sin_credenciales")
    if not (req.texto or "").strip():
        raise HTTPException(status_code=400, detail="Escribe el texto de la publicación.")
    if req.video_id:
        # VIDEO: el archivo ya está en la torre; se sube a la página por trozos.
        v = _pr.video(req.video_id)
        if not v:
            raise HTTPException(status_code=404, detail="El video ya no está en la torre (vence a las 2 h). Súbelo de nuevo.")
        ruta_pub = v["pulido"] if (req.usar_pulido and v.get("pulido") and os.path.exists(v["pulido"])) else v["ruta"]
        pulido = ruta_pub != v["ruta"]
        r = _pr.publicar_video_facebook(req.texto.strip(), req.titulo, ruta_pub)
        fila = _pr.registrar({"red": "facebook", "tipo": "video", "plantilla": req.plantilla, "enfoque": req.enfoque, "fuente": req.fuente, "titulo": req.titulo, "texto": req.texto.strip()[:600],
                              "fotos": 0, "formato": "video", "video_nombre": v["nombre"], "video_bytes": os.path.getsize(ruta_pub) if os.path.exists(ruta_pub) else v["bytes"],
                              "pulido": pulido, "subtitulos": int((v.get("pulido_info") or {}).get("segmentos") or 0) if pulido else 0, "ok": bool(r.get("ok")),
                              "post_id": r.get("post_id", ""), "url": r.get("url", ""), "error": r.get("error", "")})
        if not r.get("ok"):
            raise HTTPException(status_code=502, detail=f"Facebook rechazó el video: {r.get('error')}")
        _pr.descartar_video(req.video_id)
        print(f"[redes] video publicado en Facebook {r.get('post_id')} · {v['nombre']!r} · {r.get('trozos')} trozo(s)", flush=True)
        return {"ok": True, "publicacion": fila, "url": r.get("url", ""), "video": True}
    # Se publica LO QUE EL OPERADOR VIO: la vista previa. Solo si no llegó se recompone
    # desde las fotos (clientes viejos). Antes, al cambiar de local se vaciaban las fotos
    # pero la vista previa seguía en pantalla y publicar fallaba con "Elige al menos una foto".
    try:
        if (req.imagen or "").startswith("data:image/"):
            png = _pr.pieza_desde_vista_previa(req.imagen)
        elif req.fotos:
            png = _pr.componer(req.fotos, req.titulo, req.subtitulo, req.pie, req.formato, req.etiqueta)
        else:
            raise ValueError("Elige o sube al menos una foto y espera la vista previa antes de publicar.")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    r = _pr.publicar_facebook(req.texto.strip(), png)
    fila = _pr.registrar({"red": "facebook", "tipo": "foto", "plantilla": req.plantilla, "enfoque": req.enfoque, "fuente": req.fuente, "titulo": req.titulo, "texto": req.texto.strip()[:600],
                          "fotos": len(req.fotos), "formato": req.formato, "ok": bool(r.get("ok")),
                          "post_id": r.get("post_id", ""), "url": r.get("url", ""), "error": r.get("error", "")})
    if not r.get("ok"):
        raise HTTPException(status_code=502, detail=f"Facebook rechazó la publicación: {r.get('error')}")
    print(f"[redes] publicado en Facebook {r.get('post_id')} · {req.titulo!r}", flush=True)
    return {"ok": True, "publicacion": fila, "url": r.get("url", "")}


@router.get("/admin/api/marketing")
def get_marketing_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Precios de los servicios de marketing + tope mensual de posts IA."""
    _check(x_admin_token)
    return {
        "landing_soles": stores.cfg_int("servicio_landing_soles"),
        "redes_soles": stores.cfg_int("servicio_redes_soles"),
        "presencia_soles": stores.cfg_int("servicio_presencia_soles"),
        "posts_limite_mes": stores.cfg_int("marketing_posts_limite_mes"),
        # 0 = sin tarifa propia de club (se usa la base de academia).
        "landing_soles_club": stores.cfg_int("servicio_landing_soles_club"),
        "redes_soles_club": stores.cfg_int("servicio_redes_soles_club"),
        "presencia_soles_club": stores.cfg_int("servicio_presencia_soles_club"),
    }


@router.post("/admin/api/marketing")
def set_marketing_admin(req: MarketingConfigRequest,
                        x_admin_token: str | None = Header(default=None)) -> dict:
    """Cambia precios de servicios y el tope de posts (torre de control)."""
    _check(x_admin_token)
    if req.landing_soles is not None:
        stores.config["servicio_landing_soles"] = str(int(req.landing_soles))
    if req.redes_soles is not None:
        stores.config["servicio_redes_soles"] = str(int(req.redes_soles))
    if req.presencia_soles is not None:
        stores.config["servicio_presencia_soles"] = str(int(req.presencia_soles))
    if req.posts_limite_mes is not None:
        stores.config["marketing_posts_limite_mes"] = str(max(0, int(req.posts_limite_mes)))
    # Overrides de club: 0 o menos = borrar (usar la tarifa base de academia).
    for campo, clave in (
        (req.landing_soles_club, "servicio_landing_soles_club"),
        (req.redes_soles_club, "servicio_redes_soles_club"),
        (req.presencia_soles_club, "servicio_presencia_soles_club"),
    ):
        if campo is not None:
            stores.config[clave] = "" if int(campo) <= 0 else str(int(campo))
    return get_marketing_admin(x_admin_token)


@router.post("/admin/api/borrar-suscripciones-alumno")
def borrar_suscripciones_alumno_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """PRUEBAS: borra todas las suscripciones mensuales de alumnos (mes a mes),
    para que al limpiar academias/alumnos no queden débitos automáticos huérfanos
    cobrando tarjetas. No toca saldos ni reportes."""
    _check(x_admin_token)
    n = len(stores.suscripciones_alumno)
    stores.suscripciones_alumno.clear()
    return {"ok": True, "borradas": n}


@router.post("/admin/api/borrar-cobros-matricula")
def borrar_cobros_matricula_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """PRUEBAS: borra los cobros digitales de matrícula del libro de pagos, para
    que el 'Reporte de pagos' del profe no arrastre montos de pruebas viejas tras
    'Empezar de cero'. No toca liquidaciones, saldos ni suscripciones."""
    _check(x_admin_token)
    n = stores.borrar_cobros_matricula()
    return {"ok": True, "borrados": n}


@router.post("/admin/api/reiniciar-pagos")
def reiniciar_pagos_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """PRUEBAS: vacía TODO el libro de pagos (matrículas, reservas, recargas,
    servicios, liquidaciones) para dejar el reporte de márgenes en cero y probar
    desde limpio. No toca saldos."""
    _check(x_admin_token)
    n = stores.reiniciar_libro_pagos()
    return {"ok": True, "borrados": n}


@router.get("/admin/api/storage/huerfanos")
def storage_huerfanos_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """DRY-RUN del barrido de Storage: cuántos archivos quedaron sin dueño
    (canchas borradas, historias vencidas, avatares viejos…) y ejemplos. No
    borra nada — es lo que la torre muestra antes de que el operador confirme."""
    _check(x_admin_token)
    return storage_limpieza.analizar()


@router.post("/admin/api/storage/limpiar")
def storage_limpiar_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """Borra los huérfanos detectados (borrado FÍSICO vía Storage API). Las
    constancias de recargas y el arte compartido quedan protegidos siempre."""
    _check(x_admin_token)
    return storage_limpieza.limpiar()


@router.post("/admin/api/reset-virgen")
def reset_virgen_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """DEJAR EN VIRGEN: borra TODO lo transaccional del servidor (pagos, saldos,
    suscripciones de servicios y de alumnos, tarjetas guardadas, customers y
    vistas) CONSERVANDO los reclamos de propiedad (las canchas siguen reclamadas)
    y la config del operador. El lado del cliente (alumnos y reservas en Supabase)
    se limpia desde la app."""
    _check(x_admin_token)
    conteo = stores.reset_virgen()
    return {"ok": True, "borrado": conteo}


@router.post("/admin/api/reset-total")
def reset_total_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """VIRGEN TOTAL: borra ABSOLUTAMENTE TODO el estado del servidor, INCLUIDOS los
    reclamos de propiedad (las canchas dejan de estar reclamadas/verificadas) y la
    config del operador. Deja el backend como recién instalado. Combínalo con el
    SQL dejar_virgen_total.sql (Supabase) y con limpiar los datos de la app en cada
    dispositivo. El snapshot vacío se persiste por el middleware tras este POST.

    NUNCA en producción (C4): bloqueado con `PICHANGOL_ENTORNO=PRD` o con llaves
    `sk_live` de Culqi (plata real), salvo `PERMITIR_RESET_TOTAL=1` explícito."""
    _check(x_admin_token)
    import os as _os
    from pagos import culqi as _culqi
    prod = config.PICHANGOL_ENTORNO in ("PRD", "PROD", "PRODUCCION") or _culqi.modo() == "live"
    if prod and _os.getenv("PERMITIR_RESET_TOTAL", "0") != "1":
        raise HTTPException(status_code=403, detail="reset_bloqueado_en_produccion")
    antes = {
        "reclamos": len(stores.reclamos),
        "canchas": len(stores.canchas),
        "pagos": len(stores.pagos),
        "saldos": len(stores.saldos),
    }
    stores.reset()
    # Vacía TAMBIÉN las tablas normalizadas (growth_reclamos, etc.): si no, un
    # reinicio recarga los reclamos desde growth_reclamos y "reaparecen".
    pg.limpiar_todo()
    return {"ok": True, "virgen_total": True, "borrado": antes}


# ─────────────────────── DISPUTAS DEL MARKETPLACE ─────────────────────────────

class ResolverDisputaRequest(BaseModel):
    accion: str  # 'liberar' (dar razón al vendedor) | 'reembolsar' (al comprador)


def _moneda_venta(v) -> str:
    """ISO de la moneda de una orden. Las anteriores a `Venta.moneda` la toman de
    su pago, que nació en la misma llamada (mismo vendedor, monto e instante)."""
    from pagos.router import moneda_iso
    if v.moneda:
        return moneda_iso(v.moneda)
    monto = int(round(v.monto_soles * 100))
    p = next((p for p in stores.pagos
              if p.tipo == "venta_producto" and p.monto_centimos == monto
              and (p.dueno_id or "").strip().lower() == v.vendedor_email
              and abs((p.creado_en - v.creado_en).total_seconds()) < 5), None)
    return moneda_iso(p.moneda if p else "")


@router.get("/admin/api/ventas/disputas")
def listar_disputas(x_admin_token: str | None = Header(default=None)) -> dict:
    """Órdenes del marketplace EN DISPUTA, para que el operador resuelva."""
    _check(x_admin_token)
    from pagos.router import comision_centimos

    out = []
    for v in stores.ventas:
        if v.estado != "disputado":
            continue
        moneda = _moneda_venta(v)
        neto = round(v.monto_soles - comision_centimos(v.monto_soles, moneda) / 100.0, 2)
        out.append({
            "id": v.id,
            "producto_nombre": v.producto_nombre,
            "comprador_email": v.comprador_email,
            "comprador_nombre": v.comprador_nombre,
            "vendedor_email": v.vendedor_email,
            "vendedor_nombre": v.vendedor_nombre,
            "monto_soles": v.monto_soles,
            "neto_soles": neto,
            "moneda": moneda,
            "creado_en": v.creado_en.isoformat(),
        })
    out.sort(key=lambda d: d["creado_en"], reverse=True)
    return {"disputas": out}


@router.post("/admin/api/venta/{venta_id}/resolver")
def resolver_disputa(venta_id: int, req: ResolverDisputaRequest,
                     x_admin_token: str | None = Header(default=None)) -> dict:
    """Resuelve una disputa: 'liberar' libera el pago al vendedor (estado
    recibido); 'reembolsar' da razón al comprador (estado reembolsado; el neto NO
    se libera y el operador devuelve al comprador fuera de la app)."""
    _check(x_admin_token)
    from db.store import ahora

    v = next((x for x in stores.ventas if x.id == venta_id), None)
    if v is None:
        raise HTTPException(status_code=404, detail="venta_no_encontrada")
    if req.accion == "liberar":
        v.estado = "recibido"
        v.recibido_en = ahora()
    elif req.accion == "reembolsar":
        v.estado = "reembolsado"
    else:
        return {"ok": False, "error": "accion_invalida"}
    return {"ok": True, "estado": v.estado}


# ─────────────────── VERIFICACIONES DE IDENTIDAD (DNI) ────────────────────────
# Registro anti-fraude "1 DNI = 1 cuenta": `stores.dni_verificados` liga el HASH
# del DNI (nunca el número, Ley 29733) a un correo. El operador puede REVOCAR ese
# vínculo para liberar un DNI (p. ej. si alguien lo tomó y el dueño legítimo quedó
# bloqueado, o para limpiar un duplicado). Revocar aquí libera el DNI para que se
# pueda volver a verificar; el flag "verificado" del lado app (Supabase
# pichangol_verificaciones) se limpia aparte desde la app.

class RevocarDniRequest(BaseModel):
    email: str


@router.get("/admin/api/dni/verificaciones")
def listar_dni_verificaciones(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """Lista los DNI verificados agrupados por correo (sin exponer el número:
    solo un prefijo del hash para poder distinguirlos)."""
    _check(x_admin_token)
    por_correo: dict[str, list[str]] = {}
    for h, email in stores.dni_verificados.items():
        por_correo.setdefault(email, []).append(h[:10])
    out = [{"email": e, "dnis": len(hs), "hashes": sorted(hs)}
           for e, hs in por_correo.items()]
    out.sort(key=lambda d: d["email"])
    return {"total": len(stores.dni_verificados), "cuentas": out}


@router.post("/admin/api/dni/revocar")
def revocar_dni(req: RevocarDniRequest,
                x_admin_token: str | None = Header(default=None)) -> dict:
    """Revoca (libera) TODAS las verificaciones de DNI ligadas a un correo, para
    que ese DNI se pueda volver a verificar en la cuenta correcta."""
    _check(x_admin_token)
    email = req.email.strip().lower()
    if not email:
        return {"ok": False, "error": "correo_requerido"}
    quitar = [h for h, e in stores.dni_verificados.items() if e == email]
    for h in quitar:
        stores.dni_verificados.pop(h, None)
    return {"ok": True, "revocados": len(quitar)}


# ─────────────────────── PICHANGOL PRO (torre de control) ─────────────────────
def _pro_precio_pais(iso: str) -> float:
    """Precio Pro efectivo de un país (override EC/BO o base PE)."""
    val = ""
    if iso == "ec":
        val = stores.cfg("pro_precio_soles_ec")
    elif iso == "bo":
        val = stores.cfg("pro_precio_soles_bo")
    if not val:
        val = stores.cfg("pro_precio_soles")
    try:
        return max(0.0, float(val))
    except (TypeError, ValueError):
        return 12.0


@router.get("/admin/api/pro")
def get_pro_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Panel Pichangol Pro: precios por país, miembros y MRR (ingreso mensual
    recurrente estimado = suma del precio del país de cada miembro activo)."""
    _check(x_admin_token)
    ahora = datetime.now(timezone.utc)
    miembros = []
    activos = 0
    # MRR POR PAÍS (cada uno en SU moneda: no se pueden sumar S/, $ y Bs).
    mrr_pais = {"pe": 0.0, "ec": 0.0, "bo": 0.0}
    activos_pais = {"pe": 0, "ec": 0, "bo": 0}
    for email, m in stores.membresias_pro.items():
        try:
            dt = datetime.fromisoformat(m.get("hasta")) if m.get("hasta") else None
        except (TypeError, ValueError):
            dt = None
        activa = dt is not None and dt > ahora
        pais = (m.get("pais") or "PE").lower()
        cortesia = bool(m.get("cortesia"))
        if activa:
            activos += 1
            # Las CORTESÍAS (marcha blanca) no pagan → fuera del MRR (que el
            # ingreso estimado sea honesto).
            if pais in mrr_pais and not cortesia:
                mrr_pais[pais] += _pro_precio_pais(pais)
                activos_pais[pais] += 1
        miembros.append({"email": email, "hasta": m.get("hasta"),
                         "activa": activa, "pais": pais.upper(),
                         "cortesia": cortesia,
                         "ultimo_cobro": m.get("ultimo_cobro")})
    miembros.sort(key=lambda x: (not x["activa"], x["email"]))
    return {"precio_soles": _pro_precio_pais("pe"),
            "precios": {"pe": _pro_precio_pais("pe"),
                        "ec": _pro_precio_pais("ec"),
                        "bo": _pro_precio_pais("bo")},
            "activos": activos, "total": len(miembros),
            # MRR de Perú por compatibilidad + desglose por país (en su moneda).
            "mrr_soles": round(mrr_pais["pe"], 2),
            "mrr_por_pais": {k: round(v, 2) for k, v in mrr_pais.items()},
            "activos_por_pais": activos_pais,
            "bienvenida": {
                "pro_dias": stores.cfg("bienvenida_pro_dias") or "0",
                "saldo_soles": stores.cfg("bienvenida_saldo_soles") or "0",
                "saldo_usd": stores.cfg("bienvenida_saldo_usd") or "0",
                "saldo_bob": stores.cfg("bienvenida_saldo_bob") or "0",
            },
            "miembros": miembros}


class BienvenidaReq(BaseModel):
    pro_dias: int = 0
    saldo_soles: float = 0.0   # Perú (S/)
    saldo_usd: float = 0.0     # Ecuador ($)
    saldo_bob: float = 0.0     # Bolivia (Bs)


@router.post("/admin/api/pro/bienvenida")
def set_bienvenida_admin(
        req: BienvenidaReq,
        x_admin_token: str | None = Header(default=None)) -> dict:
    """MARCHA BLANCA automática: qué recibe cada dueño NUEVO al activarse su
    primera cancha — días de Pro de cortesía y/o saldo de REGALO (solo cubre
    comisiones). 0 y 0 = apagada."""
    _check(x_admin_token)
    dias = max(0, min(int(req.pro_dias), 365))

    def _lim(v: float, tope: float) -> float:
        v = max(0.0, min(float(v), tope))
        return v if v % 1 else int(v)

    # Montos POR PAÍS en su moneda (S/ · $ · Bs); topes por moneda.
    saldo = _lim(req.saldo_soles, 1000.0)
    usd = _lim(req.saldo_usd, 300.0)
    bob = _lim(req.saldo_bob, 2000.0)
    stores.config["bienvenida_pro_dias"] = str(dias)
    stores.config["bienvenida_saldo_soles"] = str(saldo)
    stores.config["bienvenida_saldo_usd"] = str(usd)
    stores.config["bienvenida_saldo_bob"] = str(bob)
    return {"ok": True, "pro_dias": dias, "saldo_soles": saldo,
            "saldo_usd": usd, "saldo_bob": bob}


@router.get("/admin/api/reclamaciones")
def get_reclamaciones_admin(
        x_admin_token: str | None = Header(default=None)) -> dict:
    """Libro de Reclamaciones: todas las hojas, las pendientes primero."""
    _check(x_admin_token)
    hojas = sorted(stores.reclamaciones,
                   key=lambda h: (h.get("estado") != "pendiente", -int(h.get("id", 0))))
    pend = sum(1 for h in stores.reclamaciones if h.get("estado") == "pendiente")
    return {"reclamaciones": hojas, "pendientes": pend, "total": len(stores.reclamaciones)}


class ReclamacionRespuestaReq(BaseModel):
    respuesta: str = ""


@router.post("/admin/api/reclamaciones/{rid}/atender")
def atender_reclamacion_admin(
        rid: int, req: ReclamacionRespuestaReq,
        x_admin_token: str | None = Header(default=None)) -> dict:
    """Marca la hoja como atendida y guarda la respuesta dada al consumidor
    (la respuesta formal se le envía por correo; aquí queda el registro)."""
    _check(x_admin_token)
    for h in stores.reclamaciones:
        if int(h.get("id", 0)) == rid:
            h["estado"] = "atendida"
            h["respuesta"] = (req.respuesta or "").strip()[:2000]
            h["respondida_en"] = datetime.now(timezone.utc).isoformat()
            return {"ok": True, "numero": h.get("numero")}
    return {"ok": False, "error": "no_encontrada"}


class ProPrecioReq(BaseModel):
    precio_soles: float
    pais: str = "pe"


@router.post("/admin/api/pro/precio")
def set_pro_precio_admin(
        req: ProPrecioReq,
        x_admin_token: str | None = Header(default=None)) -> dict:
    """Fija el precio mensual de Pichangol Pro de un país (pe = base; ec/bo =
    override)."""
    _check(x_admin_token)
    precio = max(0.0, float(req.precio_soles))
    txt = str(precio if precio % 1 else int(precio))
    iso = (req.pais or "pe").lower()
    clave = "pro_precio_soles" if iso == "pe" else f"pro_precio_soles_{iso}"
    stores.config[clave] = txt
    return {"ok": True, "pais": iso.upper(),
            "precios": {"pe": _pro_precio_pais("pe"),
                        "ec": _pro_precio_pais("ec"),
                        "bo": _pro_precio_pais("bo")}}


def _pagos_por_moneda(pagos) -> dict:
    """{ISO: [pagos]}: la torre muestra cada moneda por separado, nunca sumadas."""
    from pagos.router import moneda_iso
    out: dict[str, list] = {}
    for p in pagos:
        out.setdefault(moneda_iso(p.moneda), []).append(p)
    return out


@router.get("/admin/api/circuito")
def get_circuito_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Ingresos del CIRCUITO para Pichangol: membresías Pro (todo el monto es
    ingreso) + comisión de inscripciones a torneos. Da visibilidad del ingreso
    que genera la capa de comunidad."""
    _check(x_admin_token)
    pro_n = pro_total = 0
    torneo_n = torneo_bruto = torneo_comision = 0
    for p in stores.pagos:
        if p.estado != "aprobado":
            continue
        if p.tipo == "suscripcion_pro":
            pro_n += 1
            pro_total += p.monto_centimos
        elif p.tipo == "inscripcion_torneo_ingreso":
            torneo_n += 1
            torneo_bruto += p.monto_centimos
            torneo_comision += p.comision_centimos
    ingreso = pro_total + torneo_comision
    por_moneda = {}
    for iso, xs in _pagos_por_moneda(p for p in stores.pagos if p.estado == "aprobado"
                                     and p.tipo in ("suscripcion_pro", "inscripcion_torneo_ingreso")).items():
        pro = sum(p.monto_centimos for p in xs if p.tipo == "suscripcion_pro")
        tor = [p for p in xs if p.tipo == "inscripcion_torneo_ingreso"]
        com = sum(p.comision_centimos for p in tor)
        por_moneda[iso] = {"pro_soles": pro / 100.0, "torneos_comision_soles": com / 100.0,
                           "torneos_bruto_soles": sum(p.monto_centimos for p in tor) / 100.0,
                           "ingreso_soles": (pro + com) / 100.0}

    # Salud del circuito (datos que vive el growth): directorio de jugadores
    # disponibles + actividad de retos + líderes por retos ganados.
    por_deporte: dict[str, int] = {}
    for d in stores.jugadores_circuito.values():
        dep = (d.get("deporte") or "—")
        por_deporte[dep] = por_deporte.get(dep, 0) + 1

    retos_pend = retos_acep = retos_jug = 0
    wins: dict[str, int] = {}
    plays: dict[str, int] = {}
    names: dict[str, str] = {}
    for r in stores.retos:
        if r.estado == "pendiente":
            retos_pend += 1
        elif r.estado == "aceptado":
            retos_acep += 1
        elif r.estado == "jugado":
            retos_jug += 1
        if r.estado == "jugado" and r.ganador_email:
            for email, name in ((r.retador_email, r.retador_nombre),
                                (r.retado_email, r.retado_nombre)):
                if not email:
                    continue
                plays[email] = plays.get(email, 0) + 1
                if name:
                    names[email] = name
            wins[r.ganador_email] = wins.get(r.ganador_email, 0) + 1
    lideres = sorted(
        ({"email": e, "nombre": names.get(e, e),
          "ganados": wins.get(e, 0), "jugados": plays.get(e, 0)}
         for e in plays),
        key=lambda x: (-x["ganados"], -x["jugados"]))[:5]

    try:
        from retos.router import _limite_free
        _lim = _limite_free()
    except Exception:
        _lim = 3

    return {
        "pro": {"cobros": pro_n, "total_soles": pro_total / 100.0},
        "torneos": {"inscripciones": torneo_n,
                    "bruto_soles": torneo_bruto / 100.0,
                    "comision_soles": torneo_comision / 100.0},
        "ingreso_circuito_soles": round(ingreso / 100.0, 2),
        "por_moneda": por_moneda,
        "directorio": {"total": len(stores.jugadores_circuito),
                       "por_deporte": por_deporte},
        "retos": {"total": len(stores.retos), "pendientes": retos_pend,
                  "aceptados": retos_acep, "jugados": retos_jug},
        "lideres_retos": lideres,
        "limite_retos_free": _lim,
    }


class LimiteRetosReq(BaseModel):
    limite: int


@router.post("/admin/api/circuito/limite-retos")
def set_limite_retos_admin(
        req: LimiteRetosReq,
        x_admin_token: str | None = Header(default=None)) -> dict:
    """Fija cuántos retos por semana puede enviar un jugador SIN Pichangol Pro
    (Pro = ilimitado). Mínimo 1."""
    _check(x_admin_token)
    limite = max(1, int(req.limite))
    stores.config["retos_free_limite_semana"] = str(limite)
    return {"ok": True, "limite": limite}


@router.get("/admin/api/ranking")
def get_ranking_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Snapshot del ranking global cruzado que empuja el APK (las academias viven
    en Supabase, no en el growth). La torre solo lo muestra."""
    _check(x_admin_token)
    return stores.ranking_snapshot or {"deportes": [], "actualizado": None}


@router.get("/admin/api/comision")
def get_comision_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """Comisión por cobro digital de matrícula, por país (torre de control)."""
    _check(x_admin_token)

    def _pct(iso: str) -> float:
        try:
            return max(0.0, float(stores.cfg(f"comision_matricula_pct_{iso}")))
        except (TypeError, ValueError):
            return 0.0

    return {"pe": _pct("pe"), "ec": _pct("ec"), "bo": _pct("bo")}


@router.post("/admin/api/comision")
def set_comision_admin(req: ComisionRequest,
                       x_admin_token: str | None = Header(default=None)) -> dict:
    """Cambia la comisión por cobro digital por país (torre de control)."""
    _check(x_admin_token)
    for iso in ("pe", "ec", "bo"):
        val = getattr(req, iso)
        if val is not None:
            stores.config[f"comision_matricula_pct_{iso}"] = str(max(0.0, float(val)))
    return get_comision_admin(x_admin_token)


def _banco_pct() -> float:
    """Tasa efectiva de la pasarela/banco (Culqi) sobre el bruto (config)."""
    try:
        return max(0.0, float(stores.cfg("comision_banco_pct")))
    except (TypeError, ValueError):
        return 0.0


@router.get("/admin/api/margenes")
def get_margenes_admin(x_admin_token: str | None = Header(default=None)) -> dict:
    """DESGLOSE del margen de Pichangol: sus INGRESOS por comisiones (matrículas +
    reservas) menos el COSTO real de la pasarela/banco (Culqi) sobre TODO lo que
    pasa por tarjeta (matrículas de alumnos + recargas de saldo de dueños). Las
    comisiones de reserva se debitan del saldo (que el dueño recargó por tarjeta),
    por eso las recargas entran en la base de costo del banco."""
    _check(x_admin_token)
    tipos = ("matricula_online", "comision_reserva", "recarga", "suscripcion")
    pagos = [p for p in stores.pagos if p.tipo in tipos]
    n = {t: sum(1 for p in pagos if p.tipo == t) for t in tipos}
    banco_pct = _banco_pct()

    def _desglose(xs: list) -> dict:
        def total(tipo: str, campo: str = "monto_centimos") -> int:
            return sum(getattr(p, campo) for p in xs if p.tipo == tipo)
        com_mat = total("matricula_online", "comision_centimos")
        com_res = total("comision_reserva")  # la comisión ES el monto
        # Servicios (landing/redes/marketing): el monto COMPLETO es ingreso.
        servicios = total("suscripcion")
        bruto = total("matricula_online") + total("recarga") + servicios  # todo lo cobrado a tarjeta
        ingresos = com_mat + com_res + servicios
        costo = int(round(bruto * banco_pct / 100.0))
        return {
            "comision_matricula_soles": com_mat / 100.0,
            "comision_reserva_soles": com_res / 100.0,
            "ingresos_servicios_soles": servicios / 100.0,
            "ingresos_pcg_soles": ingresos / 100.0,
            "bruto_procesado_soles": bruto / 100.0,
            "costo_banco_soles": costo / 100.0,
            "margen_pcg_soles": (ingresos - costo) / 100.0,
        }

    # Tarifa de comisión cuando sale del SALDO (billetera): configurable; vacía
    # = usa la estándar. `stores.config` directo (cfg() devuelve "0" si falta,
    # y ausente ≠ 0%): None = sin configurar.
    def _cfg_float(clave: str) -> float | None:
        try:
            return float(stores.config.get(clave))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None

    saldo_pct = _cfg_float("comision_saldo_pct")
    saldo_min = _cfg_float("comision_saldo_min_soles")
    return {
        "comision_std_pct": config.COMISION_PORC,
        "comision_std_min_soles": config.COMISION_MIN_SOLES,
        "comision_saldo_pct": saldo_pct,
        "comision_saldo_min_soles": saldo_min,
        "cobros_matricula": n["matricula_online"],
        "cobros_reserva": n["comision_reserva"],
        "cobros_servicios": n["suscripcion"],
        "banco_pct": banco_pct,
        **_desglose(pagos),
        "por_moneda": {iso: _desglose(xs) for iso, xs in _pagos_por_moneda(pagos).items()},
    }


@router.post("/admin/api/margenes/banco")
def set_banco_admin(req: BancoRequest,
                    x_admin_token: str | None = Header(default=None)) -> dict:
    """Fija la tasa de la pasarela/banco (Culqi) y devuelve el desglose recalculado."""
    _check(x_admin_token)
    stores.config["comision_banco_pct"] = str(max(0.0, float(req.pct)))
    return get_margenes_admin(x_admin_token)


@router.post("/admin/api/margenes/comision-saldo")
def set_comision_saldo_admin(
        req: ComisionSaldoRequest,
        x_admin_token: str | None = Header(default=None)) -> dict:
    """Configura la comisión de reserva cuando se cobra del SALDO (billetera):
    % y mínimo en soles. Con `reset` (o pct vacío) vuelve a la estándar."""
    _check(x_admin_token)
    if req.reset or req.pct is None:
        stores.config.pop("comision_saldo_pct", None)
        stores.config.pop("comision_saldo_min_soles", None)
    else:
        stores.config["comision_saldo_pct"] = str(max(0.0, float(req.pct)))
        stores.config["comision_saldo_min_soles"] = str(
            max(0.0, float(req.min_soles or 0.0)))
    return get_margenes_admin(x_admin_token)


@router.get("/config/contacto")
def get_contacto_publico(pais: str | None = None) -> dict:
    """PÚBLICO: el APK lee el WhatsApp de contacto COMPLETO del país detectado
    (?pais=PE|EC|BO). Sin país, devuelve el primero configurado."""
    return {"whatsapp": reclamos.contacto_whatsapp(pais)}


@router.get("/config/servicios-extra")
def get_servicios_extra_publico() -> dict:
    """PÚBLICO: catálogo GLOBAL de servicios extra que el APK y la web usan en
    el editor del dueño y en el checkout (nombre, emoji, tipo de cobro,
    ámbito). El APK lo cachea por `version`; sin red usa su lista empaquetada."""
    import servicios_extra as _se
    return _se.publico()


@router.get("/config/cargo-servicio")
def get_cargo_servicio_publico() -> dict:
    """PÚBLICO: parámetros, flags por línea y textos del CARGO POR SERVICIO
    (APK cache-first + web). Con la línea apagada el checkout no muestra la
    línea; la cotización exacta se pide a `POST /pagos/cotizar`."""
    from pagos import cargo_servicio as _cs
    return _cs.publico()


@router.get("/config/canal")
def get_canal_publico() -> dict:
    """PÚBLICO: el APK lee el canal de comunicación para decidir si muestra el
    botón de WhatsApp (pcg_primero | solo_pcg | whatsapp_libre), y si el PAGO
    ONLINE está disponible."""
    from propiedad import fotos_reclamo
    return {
        "canal": reclamos.canal_comunicacion(),
        "pago_online": pago_online_disponible(),
        # Mínimo de fotos PROPIAS que el APK exige antes de enviar un reclamo
        # (decisión del director, 2-oct-2026; 0 = no se exige).
        "reclamo_fotos_min": fotos_reclamo.minimo(),
        # Tope de fotos del formulario de reclamo (3 a 5, 2-oct-2026).
        "reclamo_fotos_max": fotos_reclamo.maximo(),
        # Ubicación obligatoria al ENVIAR el reclamo: el GPS del celular debe
        # estar a ≤ max_m del punto de la cancha.
        "reclamo_exigir_ubicacion": reclamos.exigir_ubicacion(),
        "reclamo_ubicacion_max_m": config.RECLAMO_UBICACION_MAX_M,
        # Campaña de fotos propias de los locales ya verificados (0 = apagada).
        "fotos_local_min": _fotos_local_min(),
        # Logo de la marca configurable en la torre (vacío = el que trae el APK).
        **_marca_logo_publico(),
        # DEPORTES que la app ofrece (plan A1): el operador los prende/apaga
        # en la torre (`deportes_activos`, coma) sin publicar un APK nuevo;
        # p. ej. reactivar pádel. El APK ignora los que no conoce.
        "deportes_activos": deportes_activos(),
    }


DEPORTES_CONOCIDOS = ("futbol", "tenis", "padel", "pickleball", "voley", "basquet")


def deportes_activos() -> list[str]:
    from db.store import stores
    raw = str(stores.config.get("deportes_activos") or "futbol,tenis,pickleball,voley,basquet")
    out = [d for d in (x.strip().lower() for x in raw.split(",")) if d in DEPORTES_CONOCIDOS]
    return list(dict.fromkeys(out)) or ["futbol"]


def _marca_logo_publico() -> dict:
    import correos
    import marca_logo
    return marca_logo.publico(correos.base_url())


def _fotos_local_min() -> int:
    from propiedad import fotos_locales
    return fotos_locales.minimo() if fotos_locales.lanzada() else 0


def pago_online_disponible() -> bool:
    """¿Se puede cobrar de verdad con tarjeta/Yape en este ambiente?

    Mientras no haya llaves LIVE de Culqi, un jugador que toque "Pagar ahora"
    se topa con un cobro que no puede completarse. Antes que mostrarle una
    pantalla de pago rota —o peor, simular que pagó— el APK esconde esa opción
    y deja sólo "Pagar en la cancha". Cuando lleguen las llaves reales, esto se
    vuelve true solo y el botón reaparece SIN publicar un APK nuevo.

    `PAGO_ONLINE_ACTIVO` permite forzarlo a mano ("1"/"0") para probar en QAS
    con llaves de prueba; sin esa env se decide por la llave: sólo `sk_live`
    habilita el cobro."""
    forzado = (os.getenv("PAGO_ONLINE_ACTIVO", "") or "").strip()
    if forzado:
        return forzado == "1"
    return (config.CULQI_SECRET_KEY or "").startswith("sk_live")


@router.get("/admin", response_class=HTMLResponse)
def panel() -> HTMLResponse:
    """La torre de QAS y la de PRD son idénticas: se distinguen sólo por la URL,
    y confundirlas hace tomar decisiones sobre el ambiente equivocado (o creer
    que producción está sucia cuando lo sucio es dev). Por eso la página lleva
    SIEMPRE, a la vista, el ambiente y el proyecto Supabase con el que habla."""
    # `no-store`: el JS de la torre viaja DENTRO de este HTML, así que una
    # página cacheada significa lógica vieja corriendo contra un backend nuevo
    # — y el operador viendo resultados que ya no corresponden al código.
    from marketing.agente_ia import panel_ui  # pestaña "Marketing IA" (AI Marketing Agent)
    return HTMLResponse(
        content=_con_iconos(panel_ui.inyectar(_HTML)).replace("__AMBIENTE__", _etiqueta_ambiente())
        .replace("__LOGO__", _logo_torre()),
        headers={"Cache-Control": "no-store, must-revalidate",
                 "Pragma": "no-cache"})


def _logo_torre() -> str:
    """Isotipo azul oficial; si la torre tiene un logo propio subido (o la marca
    es otra), ese logo configurable (`/marca/logo.png`), como en la web."""
    try:
        from web import ui
        if ui._logo_propio_cl():
            return "/static/brand/cl_icono_azul.png"
    except Exception:
        pass
    return "/marca/logo.png"


# ── Íconos de línea de la torre (rediseño v3: cero emojis en la interfaz) ──
# En el HTML se escribe el marcador ⟦i:nombre⟧ y `_con_iconos` lo cambia por
# `<svg class=ti><use href=#i-nombre></use></svg>`: sin comillas, para que el
# mismo marcador sirva dentro de cualquier cadena del JavaScript de la página.
# Los dibujos viven una sola vez en un <svg> oculto al inicio del <body>
# (24×24, trazo 2, `currentColor`). Primero se busca aquí y luego en
# `web/iconos.py` (los mismos de la web).
_ICONOS_TORRE: dict[str, str] = {
    "correo": "<rect x='3' y='5' width='18' height='14' rx='2.2'/><path d='M3.5 7l8.5 6 8.5-6'/>",
    "candado": "<rect x='4.5' y='10.5' width='15' height='10' rx='2.2'/><path d='M8 10.5V7.5a4 4 0 0 1 8 0v3'/>",
    "candado_abierto": "<rect x='4.5' y='10.5' width='15' height='10' rx='2.2'/><path d='M8 10.5V7.5a4 4 0 0 1 7.6-1.7'/>",
    "ojo": "<path d='M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z'/><circle cx='12' cy='12' r='3'/>",
    "llave": "<circle cx='8' cy='15' r='4.5'/><path d='M11.3 11.7L20 3M16.5 6.5l3 3M14 9l2.2 2.2'/>",
    "descargar": "<path d='M12 3.5v11M7.5 10.5l4.5 4.5 4.5-4.5M4 19.5h16'/>",
    "check": "<circle cx='12' cy='12' r='9'/><path d='M8 12.3l2.8 2.8L16.2 9.5'/>",
    "menu": "<path d='M4 6.5h16M4 12h16M4 17.5h16'/>",
    "refrescar": "<path d='M21 4.5v5.5h-5.5M3 19.5V14h5.5'/><path d='M5 9.5a7.5 7.5 0 0 1 12.4-2.8L21 10M3 14l3.6 3.3A7.5 7.5 0 0 0 19 14.5'/>",
    "salir": "<path d='M9 20.5H5.5a2 2 0 0 1-2-2v-13a2 2 0 0 1 2-2H9M16 16.5l4.5-4.5L16 7.5M20.5 12H9'/>",
    "maletin": "<rect x='3' y='7.5' width='18' height='12.5' rx='2.2'/><path d='M8.5 7.5V6a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v1.5M3 13h18'/>",
    "banco": "<path d='M3.5 9.5L12 4l8.5 5.5M5 9.5h14M6.5 9.5v8M10.2 9.5v8M13.8 9.5v8M17.5 9.5v8M4 20h16'/>",
    "megafono": "<path d='M4 10v4a1 1 0 0 0 1 1h2.5l8.5 4V5L7.5 9H5a1 1 0 0 0-1 1zM19 9.5a3.5 3.5 0 0 1 0 5M8 15v3.5a1.5 1.5 0 0 0 3 0v-2.1'/>",
    "celular": "<rect x='6.5' y='2.5' width='11' height='19' rx='2.4'/><path d='M11 18h2'/>",
    "regalo": "<rect x='3.5' y='8.5' width='17' height='4' rx='1'/><path d='M5 12.5v8h14v-8M12 8.5v12M12 8.5c-1.5-3.5-5.5-4-5.5-1.5S10 8.5 12 8.5zM12 8.5c1.5-3.5 5.5-4 5.5-1.5S14 8.5 12 8.5z'/>",
    "deshacer": "<path d='M9 14L4 9l5-5'/><path d='M4 9h10.5a5.5 5.5 0 0 1 0 11H11'/>",
    "camara": "<path d='M4 8h3l1.5-2.5h7L17 8h3a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 20 20H4a1.5 1.5 0 0 1-1.5-1.5v-9A1.5 1.5 0 0 1 4 8z'/><circle cx='12' cy='13.5' r='3.5'/>",
    "imagen": "<rect x='3' y='4' width='18' height='16' rx='2.2'/><circle cx='8.5' cy='9.5' r='1.6'/><path d='M21 15.5l-5-5L5.5 20'/>",
    "alerta": "<path d='M10.3 4.2L2.6 17.5a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z'/><path d='M12 9.5v4.5M12 17.2h.01'/>",
    "info": "<circle cx='12' cy='12' r='9'/><path d='M12 11v5.5M12 7.8h.01'/>",
    "rayo": "<path d='M13 2.5L4.5 13.5H12l-1 8 8.5-11H12z'/>",
    "enviar": "<path d='M21 3L10.5 13.5M21 3l-6.5 18-4-7.5L3 9.5z'/>",
    "guardar": "<path d='M5 3.5h11.5l4 4V19a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V5A1.5 1.5 0 0 1 5 3.5z'/><path d='M7.5 3.5v5h8v-5M7.5 20.5V14h9v6.5'/>",
    "pausa": "<path d='M8.5 5v14M15.5 5v14'/>",
    "play": "<path d='M7 4.5l12 7.5-12 7.5z'/>",
    "mas": "<path d='M12 5v14M5 12h14'/>",
    "menos": "<path d='M5 12h14'/>",
    "foco": "<path d='M9 18h6M10 21h4M8.5 14.5a6 6 0 1 1 7 0c-.6.5-1 1.2-1 2v.5h-5v-.5c0-.8-.4-1.5-1-2z'/>",
    "video": "<rect x='3' y='5.5' width='13' height='13' rx='2.2'/><path d='M16 10.5l5-3v9l-5-3z'/>",
    "destello": "<path d='M12 3l1.9 5.6 5.6 1.9-5.6 1.9L12 18l-1.9-5.6-5.6-1.9 5.6-1.9zM19 16v4M17 18h4'/>",
    "musica": "<path d='M9 18V5.5l11-2V16'/><circle cx='6.5' cy='18' r='2.5'/><circle cx='17.5' cy='16' r='2.5'/>",
    "carpeta": "<path d='M3.5 7A1.5 1.5 0 0 1 5 5.5h4.5l2 2.5H19a1.5 1.5 0 0 1 1.5 1.5V18a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 18z'/>",
    "computadora": "<rect x='3' y='4.5' width='18' height='12' rx='2'/><path d='M8.5 20h7M12 16.5V20'/>",
    "enlace": "<path d='M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7'/><path d='M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7'/>",
    "lapiz": "<path d='M4 20l1-4.5L16.5 4a2.1 2.1 0 0 1 3 3L8 18.5z'/><path d='M14.5 6l3 3'/>",
    "x_circulo": "<circle cx='12' cy='12' r='9'/><path d='M9 9l6 6M15 9l-6 6'/>",
    "robot": "<rect x='4.5' y='8.5' width='15' height='11' rx='2.5'/><path d='M12 8.5V5M9 13.5h.01M15 13.5h.01M9.5 16.5h5M2.5 13v3M21.5 13v3'/><circle cx='12' cy='3.8' r='1.2'/>",
    "papelera": "<path d='M4 6.5h16M9.5 6.5v-2h5v2M6 6.5l1 13a1.5 1.5 0 0 0 1.5 1.4h7a1.5 1.5 0 0 0 1.5-1.4l1-13M10 11v6M14 11v6'/>",
    "bloqueo": "<circle cx='12' cy='12' r='9'/><path d='M5.7 5.7l12.6 12.6'/>",
    "usuario": "<circle cx='12' cy='8' r='4'/><path d='M4 20.5c.8-4 4-6 8-6s7.2 2 8 6'/>",
    "calculadora": "<rect x='5' y='2.5' width='14' height='19' rx='2.2'/><path d='M8.5 7h7M8.5 11.5h.01M12 11.5h.01M15.5 11.5h.01M8.5 15h.01M12 15h.01M15.5 15h.01M8.5 18.2h.01M12 18.2h3.5'/>",
    "matraz": "<path d='M9.5 3h5M10.5 3v6L4.8 18.5a1.5 1.5 0 0 0 1.3 2.3h11.8a1.5 1.5 0 0 0 1.3-2.3L13.5 9V3M7.5 15h9'/>",
    "identidad": "<rect x='2.5' y='5' width='19' height='14' rx='2.2'/><circle cx='8.5' cy='11' r='2.2'/><path d='M5.2 16c.5-1.6 1.8-2.3 3.3-2.3s2.8.7 3.3 2.3M14.5 9.5h4M14.5 13h4'/>",
    "tendencia": "<path d='M3.5 17l6-6 4 4 7-7.5M15 7.5h5.5V13'/>",
    "balanza": "<path d='M12 4v16M7 20h10M5 7.5h14M5 7.5l-2.5 6a3 3 0 0 0 5 0zM19 7.5l-2.5 6a3 3 0 0 0 5 0z'/>",
}
_RE_ICONO = re.compile(r"⟦i:([a-z_]+)⟧")


def _dibujo_icono(nombre: str) -> str:
    if nombre in _ICONOS_TORRE:
        return _ICONOS_TORRE[nombre]
    from web import iconos
    return iconos._I.get(nombre, "")


def _con_iconos(html: str) -> str:
    """Cambia cada marcador ⟦i:nombre⟧ por su ícono de línea y deja en el
    <body> la hoja con los dibujos que la página usa."""
    nombres = sorted(set(_RE_ICONO.findall(html)))
    if not nombres:
        return html
    html = _RE_ICONO.sub(lambda m: f"<svg class=ti aria-hidden=true><use href=#i-{m.group(1)}></use></svg>"
                         if _dibujo_icono(m.group(1)) else "", html)
    simbolos = "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{_dibujo_icono(n)}</symbol>'
                       for n in nombres if _dibujo_icono(n))
    hoja = f'<svg id="ti-hoja" width="0" height="0" style="position:absolute" aria-hidden="true">{simbolos}</svg>'
    return html.replace("<body>", "<body>\n" + hoja, 1)


def _etiqueta_ambiente() -> str:
    """`PICHANGOL_ENTORNO` manda si está seteado (QAS / PRD); si no, se muestra
    el ref del proyecto Supabase, que ya identifica el ambiente sin ambigüedad."""
    entorno = (os.getenv("PICHANGOL_ENTORNO", "") or "").strip().upper()
    ref = storage_limpieza._ref_de_url(config.SUPABASE_URL)
    if entorno and ref:
        return f"{entorno} · {ref}"
    return entorno or ref or "ambiente sin identificar"


_HTML = ((r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>⟦MARCA⟧ · Torre de control</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
  /* Paleta del rediseño web v3 — co-marca ⟦MARCA⟧ + EBIM, solo web admin.
     Los nombres viejos ('bosque', 'green', 'teal', 'verde') se conservan y apuntan
     al azul de marca; el verde queda solo para estados (--ok). */
  :root{
    --bg:#F6F8FC; --card:#FFFFFF; --border:#E5E9F5; --border-2:#CFD7EC; --text:#1B2140; --muted:#5A6278;
    --green:#3056ED; --green-deep:#2442C4; --sage:#16804A; --verde:#3056ED;
    --bosque:#3056ED; --lima:#FFFFFF; --teal:#2442C4; --amarillo:#9A4F08;
    --limaSuave:#E3E8FF; --suave:#F3F5FF; --rojo:#C13515;
    --ok:#16804A; --ok-bg:#EAF7EF; --aviso:#9A4F08; --aviso-bg:#FFF4E5; --error-bg:#FEF0ED;
    --sombra-sm:0 1px 3px rgba(27,33,64,.06),0 4px 12px rgba(48,86,237,.05);
    --sombra-md:0 8px 24px rgba(27,33,64,.10);
    /* Tipografías (referencia handoff eSupplier): titulares en serif elegante,
       cuerpo/UI en DM Sans, códigos/ids en monoespaciado. */
    /* Tipografía de marca (LookFeel EBIM 2026): DM Sans para TODO — Regular en
       cuerpo, Semibold/Bold para títulos y énfasis. Sin serifas (se retiró
       Lora). La var conserva el nombre para no tocar cada uso. */
    --serif:'DM Sans',system-ui,sans-serif;
    --mono:ui-monospace,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace;
    --ink:#1B2140;
  }
  *{box-sizing:border-box}
  body{margin:0;font-family:'DM Sans',system-ui,sans-serif;background:var(--bg);
    color:var(--text);-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
  /* Wordmark "Pichang[o]l" — la "o" es una PELOTA (igual que el app). */
  .wm{font-weight:800;letter-spacing:-.02em;display:inline-flex;align-items:center}
  .wm .ball{width:.86em;height:.86em;display:inline-block;vertical-align:-.1em;margin:0 .02em}
  /* El icono es el LOGO del app (cuadro + pin), como SVG. */
  .pin svg{width:100%;height:100%;display:block}
  /* Lockup EBIM (respaldo, marca endosante) */
  .ebim{font-weight:900;letter-spacing:.06em;color:var(--teal);text-transform:uppercase}
  header{position:sticky;top:0;z-index:5;
    background:var(--green);color:#fff;
    padding:15px 26px;display:flex;align-items:center;gap:12px}
  header .pin{width:32px;height:32px;border-radius:50%;background:#fff;
    display:flex;align-items:center;justify-content:center;font-size:16px;
    box-shadow:0 1px 4px rgba(0,0,0,.15)}
  header .brand{display:flex;align-items:center;gap:10px}
  header .wm{font-size:18px;color:#fff}
  header .div{width:1px;height:20px;background:rgba(255,255,255,.25)}
  header .ebim{font-size:13px;color:var(--lima)}
  header .sub{font-size:11px;color:rgba(255,255,255,.6);font-weight:600;margin-left:2px}
  header .sp{flex:1}
  header button{background:rgba(255,255,255,.14);color:#fff;border:0;border-radius:12px;
    padding:8px 12px;font-family:inherit;font-weight:700;cursor:pointer;font-size:13px}
  header button:hover{background:rgba(255,255,255,.24)}
  .wrap{max-width:1440px;margin:0 auto;padding:24px 28px 40px}
  footer{max-width:1440px;margin:0 auto;padding:8px 28px 50px;text-align:center;
    color:var(--muted);font-size:12px;font-weight:600}
  footer .ebim{font-size:12px}
  /* Dashboard: config en fila (grid), listas a ancho completo. */
  .sec{font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.11em;
    color:var(--green-deep);margin:30px 0 14px;padding-bottom:9px;
    border-bottom:1px solid var(--limaSuave)}
  .sec:first-of-type{margin-top:6px}
  .cfg-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));
    gap:16px;align-items:stretch}
  .cfg-grid > div{display:flex}
  .cfg-grid .card{flex:1;display:flex;flex-direction:column;margin:0}
  /* --- Maestro–detalle (estilo signNow): lista de rubros + detalle --- */
  .md{display:flex;gap:18px;align-items:flex-start}
  .md-list{width:272px;flex-shrink:0;display:flex;flex-direction:column;gap:8px;
    position:sticky;top:76px}
  .md-item{display:flex;align-items:center;gap:11px;background:#fff;
    border:1px solid var(--border);border-radius:12px;padding:11px 12px;width:100%;
    text-align:left;cursor:pointer;font-family:inherit;transition:.12s}
  .md-item:hover{background:#F6F8FC}
  .md-item.on{border-color:var(--green);background:#F3F5FF;
    box-shadow:inset 3px 0 0 var(--green)}
  .md-ico{width:36px;height:36px;border-radius:9px;background:#F3F5FF;flex-shrink:0;
    display:flex;align-items:center;justify-content:center;font-size:17px}
  .md-txt{min-width:0}
  .md-txt b{display:block;font-size:13.5px;color:var(--ink)}
  .md-txt small{color:var(--muted);font-size:11.5px;font-weight:600}
  .md-detail{flex:1;min-width:0}
  .md-detail .card{margin:0}
  .md-detail .card+.card{margin-top:14px}
  @media(max-width:900px){
    .md{flex-direction:column}
    .md-detail{width:100%}
    .md-list{width:100%;position:static;flex-direction:row;overflow-x:auto;
      padding-bottom:4px;-webkit-overflow-scrolling:touch}
    .md-item{width:auto;white-space:nowrap;flex-shrink:0}
    .md-txt small{display:none}
  }
  /* Dashboard (Resumen): tarjetas KPI clicables */
  .kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:14px}
  .kpi{background:#fff;border:1px solid var(--border);border-radius:16px;padding:18px;
    cursor:pointer;transition:.12s;box-shadow:0 3px 10px rgba(0,0,0,.05);text-align:left;
    font-family:inherit}
  .kpi:hover{transform:translateY(-2px);box-shadow:0 8px 18px rgba(0,0,0,.09)}
  .kpi .ki{width:40px;height:40px;border-radius:11px;display:flex;align-items:center;
    justify-content:center;font-size:19px;margin-bottom:12px}
  .kpi .kv{font-size:30px;font-weight:800;color:var(--ink);line-height:1;
    letter-spacing:-.02em}
  .kpi .kl{margin-top:6px;font-size:13px;font-weight:700;color:var(--muted)}
  /* Liquidaciones: encabezado con total grande + filas limpias */
  .liq-head{display:flex;align-items:flex-end;justify-content:space-between;margin:2px 0 14px}
  .liq-total{font-size:34px;font-weight:800;color:var(--ink);letter-spacing:-.02em}
  .liq-sub{color:var(--muted);font-size:13px;font-weight:600;margin-top:2px}
  .liq-row{display:flex;justify-content:space-between;align-items:center;gap:14px;
    padding:14px 0;border-bottom:1px solid var(--border)}
  .liq-row:last-child{border-bottom:0}
  .liq-dueno{font-weight:800;font-size:15px}
  .liq-det{color:var(--muted);font-size:13px;margin-top:2px;overflow:hidden;
    text-overflow:ellipsis;white-space:nowrap}
  .liq-der{text-align:right;white-space:nowrap;display:flex;align-items:center;gap:14px}
  .liq-monto{font-weight:800;font-size:18px}
  .liq-btn{background:var(--verde);color:#fff;border:0;border-radius:999px;
    padding:9px 16px;font-family:inherit;font-weight:700;font-size:13px;cursor:pointer}
  .liq-btn:hover{filter:brightness(1.06)}
  #liquidaciones{margin-top:16px}
  #liquidaciones:empty{display:none}
  /* Liquidaciones agrupadas por LOCAL: encabezado del grupo + chips */
  .liq-resumen{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
  .liq-grupo-top{display:flex;justify-content:space-between;align-items:flex-start;
    gap:14px;flex-wrap:wrap;border-bottom:1px solid var(--border);padding-bottom:10px}
  .liq-grupo-local{font-weight:800;font-size:17px;letter-spacing:-.01em}
  .liq-grupo-dueno{color:var(--muted);font-size:13px;font-weight:600;margin-top:2px}
  .liq-grupo-tot{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}
  .liq-mini{background:#F6F8FC;color:var(--ink);border-radius:999px;padding:5px 11px;
    font-size:12px;font-weight:800;white-space:nowrap}
  .liq-mini-pcg{background:#FFF4E5;color:#9A4F08}
  .liq-mini-neto{background:#EAF7EF;color:#16804A}
  .liq-canchas{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
  .liq-cuenta{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px;font-size:12.5px;font-weight:600;color:var(--ink)}
  .liq-cuenta.sin{color:#9A4F08;background:#FFF4E5;border-radius:10px;padding:6px 10px}
  .liq-copy{background:#fff;border:1px solid var(--border);border-radius:999px;padding:4px 10px;font-family:inherit;font-weight:700;font-size:12px;cursor:pointer}
  .liq-copy:disabled{opacity:.5;cursor:default}
  .liq-tag{background:#F6F8FC;color:var(--muted);border-radius:999px;padding:3px 9px;font-size:11px;font-weight:800}
  .liq-tag.ok{background:#EAF7EF;color:#16804A}
  .cq-est{display:flex;align-items:center;gap:8px}
  .cq-est .liq-tag,.cq-est a{white-space:nowrap}
  .cq-est a{color:#2442C4;font-weight:700}
  .liq-lote{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:8px 0;border-top:1px solid var(--border);font-size:13px}
  .lt-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px}
  .lt-lbl{font-weight:700;font-size:12.5px;margin-bottom:6px}
  .lt-chips{display:flex;gap:6px;flex-wrap:wrap}
  @media(max-width:700px){.lt-grid{grid-template-columns:1fr}}
  .liq-cancha{background:#F6F8FC;color:var(--muted);border-radius:999px;
    padding:4px 10px;font-size:11.5px;font-weight:700}
  /* Chips de estado compactos de la lista de reclamos (maestro–detalle). */
  .chip-est{margin-left:auto;flex-shrink:0;border-radius:999px;padding:3px 9px;
    font-size:10.5px;font-weight:800;white-space:nowrap}
  .chip-est.e-pend{background:#FFF4E5;color:#9A4F08}
  .chip-est.e-act{background:#EAF7EF;color:#16804A}
  .chip-est.e-rech{background:#FEF0ED;color:#C13515}
  .chip-est.e-otro{background:#F6F8FC;color:#5A6278}
  /* --- Layout SaaS (estilo signNow): sidebar CLARO fijo + topbar limpia --- */
  .shell{display:flex;min-height:100vh}
  .side{width:254px;flex-shrink:0;position:sticky;top:0;height:100vh;overflow-y:auto;
    background:#F6F8FC;border-right:1px solid var(--border);
    display:flex;flex-direction:column;padding:16px 12px}
  .side-brand{display:flex;align-items:center;gap:10px;padding:4px 10px 14px;
    border-bottom:1px solid var(--border);margin-bottom:10px}
  .side-brand .pin{width:34px;height:34px;border-radius:10px;overflow:hidden;flex-shrink:0}
  .side-brand .wm{font-size:18px;color:var(--ink)}
  .side-sub{font-size:10.5px;font-weight:700;color:var(--muted);margin-top:1px}
    .side-amb{font-size:11px;font-weight:800;letter-spacing:.4px;margin-top:4px;padding:2px 8px;border-radius:999px;display:inline-block;background:#E3E8FF;color:#5A6278}
    .side-amb.prd{background:#C13515;color:#fff}
  .side-sub .ebim{color:var(--green-deep);font-size:10.5px}
  .nav{display:flex;flex-direction:column;gap:2px;flex:1}
  .side-cred{text-align:center;font-size:11px;color:var(--muted);font-weight:600;
    padding:12px 0 4px;border-top:1px solid var(--border)}
  .side-cred .ebim{color:var(--green-deep);font-size:11px}
  .colmain{flex:1;min-width:0;display:flex;flex-direction:column}
  /* Menú lateral COLAPSABLE (pedido del director, 2-oct-2026): el botón de menú lo deja en
     solo íconos y gana espacio; la elección se recuerda en este navegador. */
  .side{transition:width .18s ease}
  .tb-menu{font-size:17px;padding:6px 11px;line-height:1}
  @media(min-width:821px){
    .shell.side-mini .side{width:68px;padding:16px 8px}
    .shell.side-mini .side-brand{justify-content:center;padding:4px 0 14px}
    .shell.side-mini .side-brand > div:not(.pin),.shell.side-mini .side-cred,.shell.side-mini .topnav-tab .tx{display:none}
    .shell.side-mini .topnav-tab{justify-content:center;padding-left:0;padding-right:0}
    .shell.side-mini .topnav-tab .ico{margin:0;font-size:19px}
    .shell.side-mini .topnav-tab{position:relative}
    .shell.side-mini .topnav-tab .badge{position:absolute;top:2px;right:4px;margin:0}
  }
  @media(max-width:820px){#btnSide{display:none!important}}
  .main{flex:1;min-width:0}
  .page-h{font-family:var(--serif);font-size:29px;font-weight:700;letter-spacing:-.01em;
    color:var(--ink);margin:0 0 18px;line-height:1.15}
  /* Encabezado de página: eyebrow (tema) + título serif + subtítulo de contexto. */
  .page-head{margin:0 0 22px;padding-bottom:16px;border-bottom:1px solid var(--border)}
  .page-head .page-eyebrow{font-size:11px;font-weight:800;text-transform:uppercase;
    letter-spacing:.12em;color:var(--green-deep);margin:0 0 7px}
  .page-head .page-h{margin:0 0 7px}
  .page-head .page-sub{margin:0;font-size:14px;color:var(--muted);line-height:1.55;
    max-width:74ch}
  /* Encabezados de tabla estilo handoff: versalitas gris, espaciado de letra. */
  .main th{text-transform:uppercase;letter-spacing:.06em;font-size:10.5px;
    color:var(--muted);font-weight:800}
  /* ===== Ítems del menú lateral (estilo signNow: pill gris al activo) =====
     Conservan la clase histórica .topnav-tab para no tocar el JS. */
  .topnav-tab{display:flex;align-items:center;gap:11px;background:transparent;border:0;
    color:#5A6278;text-align:left;padding:10px 12px;border-radius:9px;width:100%;
    font-family:inherit;font-weight:600;font-size:14px;cursor:pointer;transition:.12s}
  .topnav-tab .ico{font-size:16px;width:20px;text-align:center}
  .topnav-tab:hover{background:#F3F5FF;color:var(--ink)}
  .topnav-tab.on{background:#E3E8FF;color:var(--green-deep);font-weight:800}
  .topnav-tab .badge{background:var(--rojo);color:#fff;border-radius:999px;
    font-size:10.5px;font-weight:800;min-width:17px;height:17px;padding:0 5px;
    display:inline-flex;align-items:center;justify-content:center;line-height:1;
    margin-left:auto}
  /* ===== Barra superior limpia: título de la página + acciones + avatar ===== */
  .topbar{position:sticky;top:0;z-index:6;display:flex;align-items:center;gap:10px;
    background:#fff;color:var(--ink);padding:11px 26px;
    border-bottom:1px solid var(--border)}
  .topbar .tb-title{font-weight:800;font-size:16.5px;letter-spacing:-.01em}
  .topbar .sp{flex:1}
  .topbar .tb-btn{background:#fff;color:var(--text);border:1px solid var(--border);
    border-radius:10px;padding:8px 14px;font-family:inherit;font-weight:700;
    font-size:13px;cursor:pointer;display:inline-flex;align-items:center;gap:7px}
  .topbar .tb-btn:hover{background:#F6F8FC}
  .topbar .avatar{width:34px;height:34px;border-radius:50%;background:var(--green-deep);
    color:#fff;font-weight:800;font-size:14px;display:flex;align-items:center;
    justify-content:center;user-select:none;flex-shrink:0}
  .content{max-width:1200px;margin:0;padding:24px 28px 60px}
  .content:has(#redesPanel[style*="block"]){max-width:none}
  .content:has(#modeloPanel[style*="block"]){max-width:none}
  #redesPanel .rd-grid{display:grid;grid-template-columns:minmax(min(380px,100%),520px) minmax(0,1fr);gap:22px;margin-top:10px}
  @media(max-width:1100px){#redesPanel .rd-grid{grid-template-columns:minmax(0,1fr)}}
  /* Preloader del pane de Facebook (pedido del director: "agrega un preload siempre"). */
  @keyframes rdgira{to{transform:rotate(360deg)}}
  .rd-spin{display:inline-block;width:18px;height:18px;border:3px solid rgba(0,0,0,.12);border-top-color:var(--green);border-radius:50%;animation:rdgira .8s linear infinite;vertical-align:-4px}
  .rd-spin.chico{width:14px;height:14px;border-width:2px;vertical-align:-3px}
  .rd-spin.blanco{border-color:rgba(255,255,255,.35);border-top-color:#fff}
  #rd_prev{position:relative}
  #rd_prev .rd-velo{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;background:rgba(255,255,255,.82);color:var(--text);font-weight:700;font-size:14px;z-index:2;border-radius:14px;backdrop-filter:blur(1.5px)}
  #rd_prev .rd-velo .rd-spin{width:40px;height:40px;border-width:4px}
  #rd_prev .rd-velo small{font-weight:400;color:var(--muted)}
  #rd_prev img.opaca,#rd_prev video.opaca{opacity:.35;filter:grayscale(.3)}
  #redesPanel button[disabled]{opacity:.6;cursor:progress}
  #redesPanel .rd-tabs{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0 14px;border-bottom:1px solid var(--border);padding-bottom:10px}
  #redesPanel .rd-tabs button{border:1px solid var(--border);background:#fff;border-radius:999px;padding:8px 14px;font-family:inherit;font-weight:700;font-size:13px;cursor:pointer;color:var(--text)}
  #redesPanel .rd-tabs button.on{background:var(--green-deep);color:#fff;border-color:transparent}
  #redesPanel .rd-paso{border:1px solid var(--border);border-radius:14px;background:#fff;margin-bottom:10px;overflow:hidden}
  #redesPanel .rd-paso.abierta{border-color:var(--green);box-shadow:0 2px 12px rgba(0,0,0,.05)}
  #redesPanel .rd-paso>.rd-h{display:flex;align-items:center;gap:12px;padding:12px 14px;cursor:pointer;background:#F6F8FC;user-select:none}
  #redesPanel .rd-paso.abierta>.rd-h{background:#F3F5FF}
  #redesPanel .rd-paso>.rd-h>div{flex:1;min-width:0}
  #redesPanel .rd-paso>.rd-h b{display:block;font-size:14px}
  #redesPanel .rd-paso>.rd-h small{color:var(--muted);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #redesPanel .rd-num{width:28px;height:28px;border-radius:50%;background:#E5E9F5;color:var(--text);font-weight:800;display:flex;align-items:center;justify-content:center;font-size:13px;flex-shrink:0}
  #redesPanel .rd-paso.abierta .rd-num{background:var(--green);color:#fff}
  #redesPanel .rd-paso.lista .rd-num{background:#EAF7EF;color:#16804A}
  #redesPanel .rd-edit{font-size:12.5px;color:var(--green);font-weight:700;flex-shrink:0}
  #redesPanel .rd-cuerpo{padding:12px 14px 14px}
  #redesPanel .rd-tiles{display:grid;grid-template-columns:1fr 1fr;gap:10px}
  #redesPanel .rd-tile{border:2px solid var(--border);border-radius:14px;padding:12px 14px;cursor:pointer;background:#fff;text-align:left;font-family:inherit;color:var(--text)}
  #redesPanel .rd-tile.on{border-color:var(--green);background:#F3F5FF}
  #redesPanel .rd-tile b{display:block;font-size:15px;margin-bottom:2px}
  #redesPanel .rd-tile small{color:var(--muted);line-height:1.35;display:block}
  #redesPanel .rd-subs{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 8px}
  #redesPanel .rd-sub{border:1px solid var(--border);background:#fff;border-radius:999px;padding:6px 12px;font-family:inherit;font-size:12.5px;font-weight:700;cursor:pointer;color:var(--text)}
  #redesPanel .rd-sub.on{background:#E3E8FF;border-color:transparent}
  #redesPanel .rd-next{display:flex;gap:8px;align-items:center;margin-top:14px;padding-top:10px;border-top:1px solid var(--border)}
  #redesPanel .rd-next .btn-ap:only-child{margin-left:auto}
  #redesPanel .rd-pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:5px 11px;font-size:12.5px;font-weight:700;cursor:pointer;border:1px solid transparent}
  #redesPanel .rd-pill.ok{background:#EAF7EF;color:#16804A}
  #redesPanel .rd-pill.warn{background:#FFF4E5;color:#9A4F08}
  #redesPanel .rd-pill.bad{background:#FEF0ED;color:var(--rojo)}
  #redesPanel .rd-pill.off{background:#F6F8FC;color:var(--muted)}
  .rd-cargando{display:flex;align-items:center;gap:10px;color:var(--muted);padding:14px 4px}
  @media(max-width:640px){
    .topbar{padding:10px 14px}
    .content{padding:18px 14px 50px}
    .topbar .tb-btn .lbl{display:none}
  }
  @media(max-width:820px){
    .shell{flex-direction:column}
    .side{width:auto;height:auto;position:static;padding:10px 10px 4px;overflow:visible}
    .side-brand{border-bottom:0;margin-bottom:2px;padding-bottom:4px}
    .nav{flex-direction:row;overflow-x:auto;gap:4px;padding-bottom:6px;
      -webkit-overflow-scrolling:touch;scrollbar-width:thin}
    .topnav-tab{white-space:nowrap;width:auto;padding:9px 12px;font-size:13.5px}
    .topnav-tab .badge{margin-left:2px}
    .side-cred{display:none}
  }
  .tabs{display:flex;gap:8px;overflow:auto;padding:4px 0 14px}
  .tab{white-space:nowrap;border:1px solid var(--border);background:#fff;color:var(--text);
    border-radius:999px;padding:8px 14px;font-weight:700;font-size:13px;cursor:pointer}
  .tab.on{background:var(--bosque);color:var(--lima);border-color:var(--bosque)}
  .tab .n{display:inline-block;margin-left:6px;background:var(--limaSuave);color:var(--bosque);
    border-radius:999px;padding:0 7px;font-size:11px;font-weight:900}
  .tab.on .n{background:rgba(255,255,255,.2);color:#fff}
  .card{background:var(--card);border:1px solid var(--border);border-radius:18px;
    padding:18px;margin:0;box-shadow:0 1px 2px rgba(48,86,237,.04),
    0 10px 26px -18px rgba(48,86,237,.28)}
  .card .top{display:flex;align-items:flex-start;gap:10px}
  .card h3{margin:0;font-family:var(--serif);font-size:18px;font-weight:700;
    letter-spacing:-.01em;color:var(--ink);flex:1;line-height:1.25}
  .cod{font-family:var(--mono);background:#F6F8FC;color:var(--green-deep);font-weight:600;
    font-size:11.5px;letter-spacing:.01em;border:1px solid #E5E9F5;
    border-radius:8px;padding:4px 9px;white-space:nowrap}
  .row{font-size:13px;color:var(--muted);margin-top:5px}
  .row b{color:var(--text);font-weight:700}
  .chip{display:inline-block;border-radius:999px;padding:4px 11px;font-size:11px;
    font-weight:700;letter-spacing:.02em;margin-top:8px}
  .est-pendiente_triage{background:#FFF4E5;color:#9A4F08}
  .est-aprobado_triage{background:#E3E8FF;color:#2442C4}
  .est-pendiente_validacion{background:#FFF4E5;color:#9A4F08}
  .est-activada{background:#EAF7EF;color:#16804A}
  .est-rechazada{background:#FEF0ED;color:#C13515}
  .wa{display:inline-flex;align-items:center;gap:7px;margin-top:10px;text-decoration:none;
    background:#EAF7EF;border:1px solid #EAF7EF;border-radius:10px;padding:8px 12px;
    color:#16804A;font-weight:800;font-size:13px}
  .actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}
  .actions button{flex:1;border-radius:16px;padding:11px;font-family:inherit;
    font-weight:800;font-size:14px;cursor:pointer;border:1px solid var(--border)}
  .btn-ap{background:var(--bosque);color:var(--lima);border-color:var(--bosque)}
  .btn-sec{background:#fff;color:var(--bosque);border-color:var(--border)}
  .btn-rc{background:#fff;color:var(--rojo);border-color:rgba(193,53,21,.3)}
  .btn-ap:disabled,.btn-rc:disabled{opacity:.5;cursor:default}
  .btn-lib{width:100%;border-radius:14px;padding:9px;font-family:inherit;
    font-weight:700;font-size:13px;cursor:pointer;background:#fff;color:#9A4F08;
    border:1px solid #CFD7EC}
  .btn-lib:disabled{opacity:.5;cursor:default}
  .actions .seg{background:#fff;color:var(--text)}
  .actions .seg.on{background:var(--bosque);color:var(--lima);border-color:var(--bosque)}
  .modosel{font-family:inherit;font-size:12px;padding:5px 8px;border:1px solid var(--border);
    border-radius:8px;margin-left:6px;background:#fff;color:var(--text)}
  .fecha{font-size:12px;color:var(--muted);font-weight:700;margin-top:6px;
    display:flex;align-items:center;gap:6px}
  .mapbox{margin-top:12px;border:1px solid var(--border);border-radius:14px;
    overflow:hidden;background:#F6F8FC}
  .mapbox iframe{display:block;width:100%;height:180px;border:0}
  .maphead{display:flex;align-items:center;gap:8px;flex-wrap:wrap;
    padding:9px 12px;font-size:12px;font-weight:700;color:var(--text);
    border-bottom:1px solid var(--border);background:#F6F8FC}
  .maphead .lnk{margin-left:auto;color:var(--teal);text-decoration:none;font-weight:800}
  .badge-ubi{border-radius:999px;padding:2px 9px;font-size:11px;font-weight:800}
  .ubi-ok{background:#EAF7EF;color:#16804A}
  .ubi-no{background:#FEF0ED;color:#C13515}
  .ubi-sd{background:#F6F8FC;color:#5A6278}
  .nomap{padding:12px;font-size:12px;color:var(--muted);font-weight:700}
  /* switch */
  .sw{display:inline-flex;align-items:center;gap:10px;cursor:pointer;margin-top:12px}
  .sw input{display:none}
  .sw .track{width:46px;height:26px;border-radius:999px;background:#CFD7EC;
    position:relative;transition:.15s}
  .sw .knob{position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;
    background:#fff;transition:.15s;box-shadow:0 1px 3px rgba(0,0,0,.25)}
  .sw input:checked + .track{background:var(--verde)}
  .sw input:checked + .track .knob{left:23px}
  .empty{text-align:center;color:var(--muted);padding:50px 10px;grid-column:1/-1}
  .toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);
    background:var(--bosque);color:#fff;padding:12px 18px;border-radius:12px;
    font-weight:700;font-size:14px;z-index:10001;width:max-content;max-width:calc(100vw - 32px);box-shadow:0 6px 20px rgba(0,0,0,.2)}
  /* login (split estilo eChange: lado de marca verde + formulario blanco) */
  .gate{position:fixed;inset:0;background:#F6F8FC;display:flex;align-items:center;
    justify-content:center;padding:24px;z-index:30}
  .gate .split{display:flex;width:100%;max-width:1000px;min-height:580px;background:#fff;
    border-radius:24px;overflow:hidden;box-shadow:0 28px 80px rgba(0,0,0,.20)}
  .gate .lado{flex:1.08;background:#F3F5FF;
    color:var(--ink);padding:46px 42px;display:none;flex-direction:column}
  .gate .lado .marca{display:flex;align-items:center;gap:10px;margin-bottom:42px}
  .gate .lado .pin{width:34px;height:34px;border-radius:10px;overflow:hidden}
  .gate .lado h1{margin:0 0 6px;font-family:var(--serif);font-weight:700;font-size:34px;
    letter-spacing:-.01em}
  .gate .lado .eyebrow{font-size:12px;font-weight:800;letter-spacing:.14em;color:#2442C4;
    text-transform:uppercase;margin-bottom:18px}
  .gate .lado .pitch{color:#5A6278;font-size:14.5px;line-height:1.55;margin:0 0 30px;max-width:400px}
  .gate .feat{display:flex;gap:14px;margin-bottom:22px;align-items:flex-start}
  .gate .feat .fi{flex:0 0 auto;width:38px;height:38px;border-radius:50%;background:rgba(126,152,255,.16);
    display:flex;align-items:center;justify-content:center;font-size:17px}
  .gate .feat b{display:block;font-size:14.5px;margin-bottom:3px}
  .gate .feat span{color:#5A6278;font-size:13px;line-height:1.5}
  .gate .lado .foot{margin-top:auto;color:#5A6278;font-size:12px}
  .gate .form{flex:1;padding:46px 42px;display:flex;flex-direction:column;justify-content:center;
    max-width:520px;margin:0 auto;width:100%}
  .gate .form h2,.gate .form>div>h2{margin:0 0 4px;font-family:var(--serif);font-weight:700;font-size:26px;
    letter-spacing:-.01em;color:var(--ink)}
  .gate .form .sub{margin:0 0 24px;color:var(--muted);font-size:14px}
  .gate .campo{position:relative;margin-bottom:14px}
  .gate .campo label{position:absolute;top:-7px;left:12px;background:#fff;padding:0 5px;
    font-size:11.5px;font-weight:700;color:var(--muted)}
  .gate .campo input{width:100%;padding:14px 44px 14px 40px;border:1px solid var(--border);
    border-radius:12px;font-family:inherit;font-size:15px;background:#F6F8FC}
  .gate .campo input:focus{outline:2px solid rgba(48,86,237,.2);border-color:#3056ED}
  .gate .campo .ic{position:absolute;left:12px;top:50%;transform:translateY(-50%);
    color:var(--muted);font-size:16px}
  .gate .campo .ojo{position:absolute;right:10px;top:50%;transform:translateY(-50%);
    background:none;border:0;cursor:pointer;color:var(--muted);font-size:17px;padding:4px;width:auto}
  .gate .form button.cta{width:100%;background:var(--bosque);color:#fff;border:0;
    border-radius:12px;padding:14px;font-family:inherit;font-weight:800;font-size:15px;
    cursor:pointer;margin-top:6px}
  .gate .form button.cta:hover{filter:brightness(1.08)}
  .gate .err{color:var(--rojo);font-size:13px;font-weight:700;min-height:18px;margin-bottom:8px}
  .gate .alt{margin-top:18px;text-align:center;font-size:12.5px;color:var(--muted)}
  .gate .alt a{color:#3056ED;font-weight:700;cursor:pointer;text-decoration:none}
  .gate .form .foot{margin-top:26px;text-align:center;color:var(--muted);font-size:12px;font-weight:600}
  @media(min-width:820px){ .gate .lado{display:flex} .gate .form{margin:0} }
  /* ── Torre v3 (rediseño web): barra lateral blanca, lienzo #F6F8FC, tarjetas
     blancas con borde, cifras tabulares e íconos de línea (sin emojis). ── */
  .ti{width:1.15em;height:1.15em;flex:0 0 auto;display:inline-block;vertical-align:-.2em;fill:none;
    stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
  .ti-pais{display:inline-block;min-width:26px;text-align:center;border-radius:6px;padding:1px 5px;
    background:#E3E8FF;color:#2442C4;font-size:10.5px;font-weight:800;letter-spacing:.04em;vertical-align:1px}
  .ti-pos{display:inline-flex;align-items:center;justify-content:center;min-width:22px;height:22px;
    border-radius:999px;background:#F3F5FF;color:#2442C4;font-size:11.5px;font-weight:800;
    font-variant-numeric:tabular-nums}
  .shell{background:var(--bg)}
  .side{width:248px;background:#FFFFFF;border-right:1px solid #E5E9F5;padding:20px 14px}
  .side-brand{border-bottom:1px solid #E5E9F5;padding:4px 8px 16px;margin-bottom:12px;align-items:flex-start}
  .side-brand .pin{width:36px;height:36px;border-radius:10px;background:#FFFFFF;padding:0}
  .pin img{width:100%;height:100%;object-fit:contain;display:block}
  .side-brand .wm{font-size:17px;color:#1B2140;letter-spacing:-.02em}
  .side-sub{font-size:11.5px;font-weight:500;color:#5A6278;margin-top:2px}
  .side-sub .ebim,.side-cred .ebim{color:#2442C4}
  .side-cred{color:#5A6278;border-top:1px solid #E5E9F5}
  .side-amb{background:#F6F8FC;color:#5A6278;border:1px solid #E5E9F5;margin-top:6px}
  .side-amb.prd{background:#C13515;color:#FFFFFF;border-color:#C13515}
  .nav{gap:4px}
  .topnav-tab{color:#5A6278;font-weight:600;font-size:14.5px;padding:11px 12px;border-radius:12px;gap:12px}
  .topnav-tab .ico{width:20px;height:20px;display:inline-flex;align-items:center;justify-content:center;font-size:17px}
  .topnav-tab:hover{background:#F6F8FC;color:#1B2140}
  .topnav-tab.on{background:#3056ED;color:#FFFFFF;font-weight:700}
  .topnav-tab .badge{background:#E3E8FF;color:#2442C4}
  .topnav-tab.on .badge{background:#FFFFFF;color:#2442C4}
  .topbar{background:#FFFFFF;border-bottom:1px solid #E5E9F5}
  .topbar .tb-btn{border-color:#E5E9F5;color:#1B2140;border-radius:12px}
  .topbar .tb-btn:hover{background:#F6F8FC}
  .topbar .tb-btn .ti{color:#5A6278}
  .tb-menu{padding:8px 10px}
  .topbar .avatar{background:#E3E8FF;color:#2442C4}
  .content{padding:32px 40px 80px}
  .page-head{border-bottom:0;padding-bottom:0;margin-bottom:24px}
  .page-head .page-eyebrow{color:#5A6278;letter-spacing:.1em;font-size:11.5px;font-weight:700}
  .page-h{font-size:32px;font-weight:800;letter-spacing:-.025em}
  .page-head .page-sub{font-size:15px}
  .sec{color:#5A6278;border-bottom-color:#E5E9F5}
  /* KPI: tarjeta blanca, etiqueta arriba y cifra tabular */
  .kpi-grid{gap:16px}
  .kpi{border:1px solid #E5E9F5;border-radius:18px;padding:20px 22px;box-shadow:none;display:flex;flex-direction:column}
  .kpi:hover{transform:none;border-color:#CFD7EC;box-shadow:var(--sombra-sm)}
  .kpi .ki{order:0;width:36px;height:36px;border-radius:10px;font-size:18px;margin-bottom:14px;
    background:#F3F5FF!important;color:#3056ED}
  .kpi .kl{order:1;margin-top:0;font-size:13px;font-weight:700;color:#5A6278}
  .kpi .kv{order:2;margin-top:8px;font-size:30px;font-weight:800;letter-spacing:-.025em;
    font-variant-numeric:tabular-nums}
  .kpi .kl b{color:#C13515!important}
  .liq-total,.liq-monto,.mn-kpi b,.main td,.main input[inputmode]{font-variant-numeric:tabular-nums}
  /* Tarjetas, tablas y listas laterales */
  .card{border:1px solid #E5E9F5;border-radius:18px;padding:22px 24px;box-shadow:none}
  .card h3{font-size:18px;font-weight:800;letter-spacing:-.015em}
  .card .top h3{min-width:0;overflow-wrap:anywhere}
  .card h3 .ti,.mn-h .ti,.mn-top h2 .ti{color:#3056ED;margin-right:4px}
  .main table{border-collapse:collapse}
  .main th{color:#5A6278;letter-spacing:.05em;font-weight:700}
  .md-list{width:260px;gap:6px}
  .md-item{border:1px solid #E5E9F5;border-radius:12px;padding:12px 14px;gap:12px}
  .md-item:hover{background:#F6F8FC}
  .md-item.on{border-color:#3056ED;background:#F3F5FF;box-shadow:inset 0 0 0 1px #3056ED}
  .md-ico{background:#F3F5FF;color:#3056ED;border-radius:10px;font-size:18px}
  .md-item.on .md-ico{background:#FFFFFF}
  .md-txt small{font-weight:500;font-size:12px}
  .empty{background:#FFFFFF;border:1px dashed #CFD7EC;border-radius:18px;padding:44px 20px;font-weight:600}
  .t-vacio{display:inline-flex;width:56px;height:56px;border-radius:50%;background:#F3F5FF;color:#3056ED;
    align-items:center;justify-content:center;font-size:28px}
  /* Botones y controles */
  .btn-ap,.btn-sec,.btn-rc{font-family:inherit;font-weight:700;font-size:13.5px;border-radius:12px;
    padding:9px 14px;border:1px solid var(--border);cursor:pointer}
  .actions button{border-radius:12px}
  .btn-ap,.liq-btn{background:#3056ED;color:#FFFFFF;border-color:#3056ED}
  .btn-ap:hover,.liq-btn:hover{background:#2442C4;border-color:#2442C4;filter:none}
  .btn-sec{color:#2442C4;border-color:#CFD7EC}
  .btn-sec:hover{background:#F3F5FF}
  .btn-rc{color:#C13515}
  .btn-lib{color:#9A4F08;border-color:#CFD7EC}
  .tab{border-color:#E5E9F5;color:#1B2140}
  .tab.on{background:#3056ED;border-color:#3056ED;color:#FFFFFF}
  .cod{background:#F3F5FF;border-color:#E5E9F5;color:#2442C4}
  .wa{background:#EAF7EF;border-color:#EAF7EF;color:#16804A}
  .toast{background:#1B2140;border-radius:14px;box-shadow:var(--sombra-md)}
  .sw input:checked + .track{background:#3056ED}
  .liq-mini-neto,.liq-tag.ok,.chip-est.e-act{background:#EAF7EF;color:#16804A}
  .liq-mini-pcg{background:#F3F5FF;color:#2442C4}
  input:focus-visible,select:focus-visible,textarea:focus-visible,button:focus-visible{outline:2px solid #3056ED;outline-offset:2px}
  /* Ingreso: tarjeta blanca, logo azul, botón azul */
  .gate{background:#F6F8FC}
  .gate .split{border:1px solid #E5E9F5;box-shadow:var(--sombra-md)}
  .gate .lado{border-right:1px solid #E5E9F5}
  .gate .lado .pin{width:40px;height:40px;background:transparent;padding:0}
  .gate .lado .wm{color:#1B2140!important}
  .gate .lado h1{font-weight:800;letter-spacing:-.025em;color:#1B2140}
  .gate .lado .eyebrow{color:#2442C4}
  .gate .lado .pitch{color:#5A6278}
  .gate .feat .fi{background:#FFFFFF;border:1px solid #E5E9F5;color:#3056ED;font-size:18px;border-radius:12px}
  .gate .feat b{color:#1B2140}
  .gate .feat span{color:#5A6278}
  .gate .lado .foot{color:#5A6278}
  .gate .lado .foot .ebim{color:#2442C4!important}
  .gate .campo input{background:#FFFFFF;border-color:#CFD7EC}
  .gate .campo .ic,.gate .campo .ojo{display:inline-flex;font-size:18px;color:#5A6278}
  .gate .form button.cta{background:#3056ED}
  .gate .form button.cta:hover{background:#2442C4;filter:none}
  @media(min-width:821px){ .shell.side-mini .side-brand{align-items:center} }
  @media(max-width:900px){ .md-list{width:100%} }
  @media(max-width:820px){ .side{width:auto;border-right:0;border-bottom:1px solid #E5E9F5;padding:12px 12px 6px} .content{padding:20px 16px 60px} }
  /* ── Resumen: 4 + 4 cifras, pendientes y actividad ── */
  .kpi-grid{grid-template-columns:repeat(4,minmax(0,1fr))}
  .kpi-ops{margin-top:16px}
  .kpi.urge{border-color:#9A4F08}
  .kpi.urge .ki{background:#FFF4E5!important;color:#9A4F08}
  .kpi .kv span,.liq-total span{display:block}
  .kpi .kv:has(span+span){font-size:20px;line-height:1.25}
  .kpi .kl{line-height:1.35}
  .res-cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:16px;align-items:start}
  .res-cols h2{margin:0 0 8px;font-size:17px;font-weight:800;letter-spacing:-.015em;color:var(--ink)}
  .res-fila{display:flex;align-items:center;gap:12px;padding:12px 0;border-top:1px solid var(--border);color:var(--text);text-decoration:none;font-size:14px}
  .res-fila:hover{color:#2442C4}
  .res-fila .ti{color:#3056ED;font-size:18px}
  .res-fila span{flex:1;min-width:0;overflow-wrap:anywhere}
  .res-fila small{display:block;color:var(--muted);font-size:12px;margin-top:2px}
  .res-fila i{font-style:normal;font-weight:700;font-size:13px;color:#2442C4}
  .res-vacio{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:14px;padding:12px 0;border-top:1px solid var(--border)}
  /* ── Listas: buscador, filtros, páginas ── */
  .lst-barra{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:0 0 14px}
  .lst-q{flex:1 1 260px;min-width:0;display:flex;align-items:center;gap:8px;background:#fff;border:1px solid #CFD7EC;border-radius:12px;padding:0 12px;color:var(--muted)}
  .lst-q:focus-within{border-color:#3056ED;box-shadow:0 0 0 1px #3056ED}
  .lst-q input{flex:1;min-width:0;border:0;outline:0!important;background:none;padding:11px 0;font:inherit;font-size:14px;color:var(--text)}
  .lst-barra select{max-width:100%;border:1px solid #CFD7EC;border-radius:12px;background:#fff;color:var(--text);font:inherit;font-size:14px;padding:10px 12px}
  .lst-n{color:var(--muted);font-size:13px;font-weight:600;font-variant-numeric:tabular-nums}
  .lst-pie{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:12px;margin-top:14px;color:var(--muted);font-size:13px;font-weight:600}
  .lst-pie:empty{display:none}
  .lst-pag{outline:0}
  .btn-ap:disabled,.btn-sec:disabled{opacity:.5;cursor:default}
  .tabla{overflow-x:auto;margin-top:10px}
  .tabla table{width:100%;font-size:13.5px}
  .tabla th{text-align:left;padding:8px 10px;white-space:nowrap}
  .tabla td{padding:10px;border-top:1px solid var(--border);vertical-align:top;overflow-wrap:break-word}
  .tabla td small{display:block;color:var(--muted);margin-top:2px}
  .tabla .num{white-space:nowrap}
  .tabla th.num,.tabla td.num:not(:first-child){text-align:right}
  .tabla .fuerte td{font-weight:800;color:var(--ink)}
  /* ── Rubros en bloques; sin resultados, el vacío ocupa todo el ancho ── */
  .md>aside:not(.md-list){width:260px;flex-shrink:0;position:sticky;top:76px}
  .md>aside>.md-list{width:100%;position:static}
  .md-tit{margin:14px 4px 2px;font-size:12px;font-weight:700;color:var(--muted)}
  .md-tit:first-child{margin-top:0}
  .md.sin-detalle{display:block}
  .md.sin-detalle>aside{width:100%;position:static}
  .md.sin-detalle #lista:empty{display:none}
  .tab{font-family:inherit}
  /* ── Modales ── */
  .tm-velo{position:fixed;inset:0;z-index:9999;background:rgba(27,33,64,.45);display:flex;align-items:center;justify-content:center;padding:16px}
  .tm-caja{background:#fff;border-radius:20px;width:100%;max-width:440px;max-height:calc(100dvh - 32px);overflow:auto;padding:22px 24px;box-shadow:0 18px 50px rgba(27,33,64,.25)}
  .tm-caja h2{margin:0;font-size:18px;font-weight:800;letter-spacing:-.015em;color:var(--ink);overflow-wrap:anywhere}
  .tm-msg{color:var(--muted);font-size:14px;line-height:1.5;margin-top:6px;overflow-wrap:anywhere}
  .tm-campo{display:block;margin-top:14px;font-size:13px;font-weight:700;color:var(--text)}
  .tm-campo input,.tm-campo textarea{display:block;width:100%;margin-top:6px;padding:11px 12px;border:1px solid #CFD7EC;border-radius:12px;font:inherit;font-size:15px;font-weight:400;color:var(--text);resize:vertical}
  .tm-campo small{display:block;font-weight:400;color:var(--muted);margin-top:4px}
  .tm-err{display:block;color:var(--rojo);min-height:18px;margin-top:4px;font-size:12.5px}
  .tm-pre{margin:12px 0 0;padding:12px 14px;background:#F6F8FC;border:1px solid var(--border);border-radius:12px;font:600 14px/1.7 var(--mono);white-space:pre-wrap;user-select:all}
  .tm-pie{display:flex;justify-content:flex-end;flex-wrap:wrap;gap:8px;margin-top:20px}
  .tm-no,.tm-si{border:0;border-radius:12px;padding:11px 18px;font:inherit;font-size:14px;font-weight:700;cursor:pointer}
  .tm-no{background:transparent;color:var(--text)}
  .tm-no:hover{background:#F6F8FC}
  .tm-si{background:#3056ED;color:#fff}
  .tm-si:hover{background:#2442C4}
  .tm-si.peligro{background:#C13515}
  .tm-si.peligro:hover{background:#A32C11}
  .mp-chip{padding:8px 14px;border-radius:999px;font:inherit;font-size:13.5px;font-weight:700;cursor:pointer;border:1px solid #CFD7EC;background:#fff;color:var(--text)}
  .mp-chip.on{background:#E3E8FF;border-color:#3056ED;color:#2442C4}
  .liq-head{gap:14px;flex-wrap:wrap}
  .liq-tag{vertical-align:2px}
  @media(max-width:1100px){.kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
  @media(max-width:900px){
    .res-cols{grid-template-columns:minmax(0,1fr)}
    .md>aside:not(.md-list){width:100%;position:static}
    .md-tit{display:none}
    .md-list{gap:8px;padding:2px 2px 6px;scrollbar-width:none}
    .md-list::-webkit-scrollbar{display:none}
  }
  /* Tiras que se deslizan: el borde se desvanece hacia donde queda contenido. */
  @media(max-width:820px){.nav{gap:4px;padding:0 0 6px;scrollbar-width:none}.nav::-webkit-scrollbar{display:none}}
  .mas-der{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 44px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 44px),transparent)}
  .mas-izq{-webkit-mask-image:linear-gradient(270deg,#000 calc(100% - 44px),transparent);mask-image:linear-gradient(270deg,#000 calc(100% - 44px),transparent)}
  .mas-izq.mas-der{-webkit-mask-image:linear-gradient(90deg,transparent,#000 44px,#000 calc(100% - 44px),transparent);mask-image:linear-gradient(90deg,transparent,#000 44px,#000 calc(100% - 44px),transparent)}
  @media(max-width:640px){
    .kpi-grid{gap:10px}
    .kpi-ops{margin-top:10px}
    .kpi{padding:14px}
    .kpi .ki{width:30px;height:30px;font-size:16px;margin-bottom:8px}
    .kpi .kv{font-size:24px;margin-top:4px}
    .kpi .kv:has(span+span){font-size:16px}
    .kpi .kl{font-size:12.5px}
    .page-h{font-size:25px}
    .page-head{margin-bottom:16px}
    .liq-row{flex-direction:column;align-items:stretch;gap:8px}
    .liq-det{white-space:normal}
    .liq-der{flex-wrap:wrap;gap:8px 14px;text-align:left;white-space:normal}
    .liq-grupo-tot{justify-content:flex-start}
    .liq-mini{white-space:normal}
    .lst-barra select{flex:1 1 140px;min-width:0}
    .tm-pie button{flex:1}
  }
</style>
</head>
<body>
<div class="gate" id="gate">
  <div class="split">
    <div class="lado">
      <div class="marca">
        <div class="pin"><img src="__LOGO__" alt="" width="36" height="36"></div>
        <span class="wm" style="font-size:20px;color:#fff">⟦MARCA⟧</span>
      </div>
      <h1>Torre de control</h1>
      <div class="eyebrow">Operación del marketplace</div>
      <p class="pitch">Desde aquí el equipo opera ⟦MARCA⟧: reclamos de
        propiedad, cobros y liquidaciones, disputas y comunicación con dueños
        y jugadores.</p>
      <div class="feat"><div class="fi">⟦i:portapapeles⟧</div><div><b>Reclamos con evidencia</b>
        <span>Cada solicitud llega con fecha, identidad validada y el mapa de
        dónde se envió, para aprobar con confianza.</span></div></div>
      <div class="feat"><div class="fi">⟦i:billete⟧</div><div><b>La plata, clara</b>
        <span>Cobros online, comisiones y "por recibir" de cada dueño, cuadrados
        con la billetera de la app.</span></div></div>
      <div class="feat"><div class="fi">⟦i:escudo⟧</div><div><b>Sesión protegida</b>
        <span>Usuario, contraseña y código de tu app autenticadora (verificación en dos pasos); la sesión expira sola.</span></div></div>
      <div class="foot">Conexión cifrada · ⟦MARCA⟧ · una solución de <span class="ebim">EBIM</span></div>
    </div>
    <div class="form">
      <div id="paso1">
      <h2>Entrar</h2>
      <p class="sub">Con tu cuenta de operador de la torre de control.</p>
      <div class="err" id="gateErr"></div>
      <div class="campo" id="campoUsr">
        <label>Correo</label>
        <span class="ic">⟦i:correo⟧</span>
        <input id="usr" type="email" placeholder="tucorreo@ebim.pe" autocomplete="username">
      </div>
      <div class="campo">
        <label id="lblPwd">Contraseña</label>
        <span class="ic">⟦i:candado⟧</span>
        <input id="pwd" type="password" placeholder="••••••••" autocomplete="current-password">
        <button type="button" class="ojo" onclick="verPwd()" title="Mostrar/ocultar">⟦i:ojo⟧</button>
      </div>
      <button class="cta" onclick="entrar()">Iniciar sesión</button>
      <div class="alt" id="altModo" style="display:none">¿Sin usuario? <a onclick="modoToken(true)">Entrar con token de administrador</a></div>
      </div>
      <div id="paso2" style="display:none">
        <h2>Verificación en dos pasos</h2>
        <p class="sub" id="p2sub">Escribe el código de 6 dígitos de tu app autenticadora.</p>
        <div class="err" id="gateErr2"></div>
        <div class="campo">
          <label id="lblCod">Código</label>
          <span class="ic">⟦i:candado⟧</span>
          <input id="cod" type="text" inputmode="numeric" autocomplete="one-time-code" placeholder="123 456" maxlength="12">
        </div>
        <label class="chk" style="display:flex;gap:8px;align-items:center;font-size:13px;margin:-4px 0 12px"><input type="checkbox" id="recordar"> Confiar en este dispositivo por 30 días</label>
        <button class="cta" onclick="verificar2fa()">Verificar y entrar</button>
        <div class="alt"><a onclick="usarRecuperacion()" id="altRec">¿Sin tu teléfono? Usa un código de recuperación</a> · <a onclick="volverPaso1()">Volver</a></div>
      </div>
      <div id="pasoEnrolar" style="display:none">
        <h2>Activa la verificación en dos pasos</h2>
        <p class="sub">Es tu primer ingreso con el nuevo esquema. Escanea este QR con <b>Google Authenticator</b>, <b>Microsoft Authenticator</b> o <b>Authy</b> y escribe el código que te muestra.</p>
        <div class="err" id="gateErr3"></div>
        <div style="display:flex;gap:14px;align-items:center;margin-bottom:12px;flex-wrap:wrap">
          <img id="qr2fa" alt="QR para la app autenticadora" style="width:168px;height:168px;border:1px solid var(--border);border-radius:12px;background:#fff">
          <div style="font-size:12.5px;color:var(--muted);flex:1;min-width:180px">Si no puedes escanear, agrega la cuenta a mano con esta clave:<br><code id="sec2fa" style="font-size:12px;word-break:break-all;user-select:all"></code></div>
        </div>
        <div class="campo">
          <label>Código de la app</label>
          <span class="ic">⟦i:candado⟧</span>
          <input id="codEnrolar" type="text" inputmode="numeric" autocomplete="one-time-code" placeholder="123 456" maxlength="8">
        </div>
        <label class="chk" style="display:flex;gap:8px;align-items:center;font-size:13px;margin:-4px 0 12px"><input type="checkbox" id="recordarEnrolar"> Confiar en este dispositivo por 30 días</label>
        <button class="cta" onclick="verificar2fa(true)">Activar y entrar</button>
        <div class="alt"><a onclick="volverPaso1()">Volver</a></div>
      </div>
      <div id="pasoRec" style="display:none">
        <h2>Guarda tus códigos de recuperación</h2>
        <p class="sub">Si pierdes el teléfono, cada uno de estos códigos te deja entrar UNA vez. Guárdalos en un lugar seguro: no se vuelven a mostrar.</p>
        <div id="recLista" style="display:grid;grid-template-columns:1fr 1fr;gap:6px;font-family:ui-monospace,Menlo,monospace;font-size:14px;font-weight:700;background:#F6F8FC;border:1px solid var(--border);border-radius:12px;padding:12px 14px;margin-bottom:12px"></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
          <button type="button" class="btn-sec" onclick="copiarRec()">⟦i:portapapeles⟧ Copiar</button>
          <button type="button" class="btn-sec" onclick="descargarRec()">⟦i:descargar⟧ Descargar .txt</button>
        </div>
        <button class="cta" onclick="mostrarApp()">Ya los guardé, entrar</button>
      </div>
      <div class="foot">⟦MARCA⟧ · una solución de <span class="ebim">EBIM</span></div>
    </div>
  </div>
</div>

<div id="app" style="display:none">
 <div class="shell">
  <aside class="side" id="side">
    <div class="side-brand">
      <div class="pin"><img src="__LOGO__" alt="" width="36" height="36"></div>
      <div>
        <span class="wm">Torre Control</span>
        <div class="side-sub">⟦MARCA⟧ · <span class="ebim">EBIM</span></div>
        <div class="side-amb" id="side_amb" title="Proyecto Supabase al que habla esta torre"></div>
      </div>
    </div>
    <nav class="nav" id="topnav">
      <button class="topnav-tab on" data-sec="resumen" onclick="mostrarSeccion('resumen')" title="Resumen"><span class="ico">⟦i:barras⟧</span> <span class="tx">Resumen</span></button>
      <button class="topnav-tab" data-sec="reclamos" onclick="mostrarSeccion('reclamos')" title="Reclamos"><span class="ico">⟦i:portapapeles⟧</span> <span class="tx">Reclamos</span></button>
      <button class="topnav-tab" data-sec="operacion" onclick="mostrarSeccion('operacion')" title="Operación"><span class="ico">⟦i:check⟧</span> <span class="tx">Operación</span></button>
      <button class="topnav-tab" data-sec="cobros" onclick="mostrarSeccion('cobros')" title="Cobros"><span class="ico">⟦i:tarjeta⟧</span> <span class="tx">Cobros</span></button>
      <button class="topnav-tab" data-sec="liquidaciones" onclick="mostrarSeccion('liquidaciones')" title="Liquidaciones"><span class="ico">⟦i:billete⟧</span> <span class="tx">Liquidaciones</span></button>
      <button class="topnav-tab" data-sec="disputas" onclick="mostrarSeccion('disputas')" title="Disputas"><span class="ico">⟦i:balanza⟧</span> <span class="tx">Disputas</span></button>
      <button class="topnav-tab" data-sec="identidad" onclick="mostrarSeccion('identidad')" title="Identidad"><span class="ico">⟦i:identidad⟧</span> <span class="tx">Identidad</span></button>
      <button class="topnav-tab" data-sec="consultas" onclick="mostrarSeccion('consultas')" title="Consultas"><span class="ico">⟦i:lupa⟧</span> <span class="tx">Consultas</span></button>
      <button class="topnav-tab" data-sec="comunicacion" onclick="mostrarSeccion('comunicacion')" title="Comunicación"><span class="ico">⟦i:chat⟧</span> <span class="tx">Comunicación</span></button>
      <button class="topnav-tab" data-sec="pruebas" onclick="mostrarSeccion('pruebas')" title="Pruebas"><span class="ico">⟦i:matraz⟧</span> <span class="tx">Pruebas</span></button>
    </nav>
    <div class="side-cred">Una solución de <span class="ebim">EBIM</span></div>
  </aside>
  <div class="colmain">
  <header class="topbar">
    <button class="tb-btn tb-menu" id="btnSide" onclick="alternarSide()" title="Ocultar / mostrar el menú" aria-label="Ocultar o mostrar el menú">⟦i:menu⟧</button>
    <div class="tb-title" id="tbTitle">Resumen</div>
    <div class="sp"></div>
    <button class="tb-btn" onclick="actualizarTodo()" title="Actualizar">⟦i:refrescar⟧ <span class="lbl">Actualizar</span></button>
    <button class="tb-btn" onclick="salir()" title="Cerrar sesión">⟦i:salir⟧ <span class="lbl">Salir</span></button>
    <div class="avatar" id="avatarOp" title="Operador">P</div>
  </header>
  <main class="main content">
    <section id="page-resumen" class="page">
      <div class="page-head">
        <div class="page-eyebrow">Hoy</div>
        <h1 class="page-h">Resumen de la operación</h1>
        <p class="page-sub">El pulso del marketplace y lo que espera por ti. Cada
          cifra lleva a su sección.</p>
      </div>
      <div class="kpi-grid" id="kpis"></div>
      <div class="kpi-grid kpi-ops" id="kpis2"></div>
      <div class="res-cols"><div class="card" id="pendientes"></div><div class="card" id="actividad"></div></div>
    </section>
    <section id="page-reclamos" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Propiedad</div>
        <h1 class="page-h">Reclamos de propiedad</h1>
        <p class="page-sub">Aprueba, rechaza o libera los reclamos de canchas. Cada
          tarjeta muestra desde dónde se envió la solicitud y su estado.</p>
      </div>
      <div class="tabs" id="tabs"></div>
      <div class="lst-barra" id="reclamosBarra"></div>
      <!-- Maestro–detalle: solicitudes a la izquierda, expediente a la derecha. -->
      <div class="md" id="reclamosMd">
        <aside><div class="md-list" id="lista"></div><div class="lst-pie" id="reclamosPie"></div></aside>
        <div class="md-detail" id="reclamoDetalle"></div>
      </div>
    </section>
    <section id="page-liquidaciones" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Finanzas</div>
        <h1 class="page-h">Liquidaciones a dueños</h1>
        <p class="page-sub">Reservas online pagadas por el jugador: transfiere el
          neto al dueño (Yape/banco) y márcalo como pagado.</p>
      </div>
      <div id="liquidaciones"></div>
    </section>
    <section id="page-cobros" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Finanzas</div>
        <h1 class="page-h">Cobros, comisiones y márgenes</h1>
        <p class="page-sub">Cuánto gana la plataforma, qué planes vende, qué promociones
          ofrece y las colas de atención al cliente.</p>
      </div>
      <!-- Maestro–detalle: lista de rubros a la izquierda,
           detalle del rubro seleccionado a la derecha. -->
      <div class="md">
        <aside class="md-list">
          <h2 class="md-tit">Comisiones y márgenes</h2>
          <button type="button" class="md-item on" data-sub="comision" data-pane="comision">
            <span class="md-ico">⟦i:maletin⟧</span>
            <span class="md-txt"><b>Comisión</b><small>Por cobro digital y país</small></span>
          </button>
          <button type="button" class="md-item" data-sub="margenes" data-pane="margenes">
            <span class="md-ico">⟦i:banco⟧</span>
            <span class="md-txt"><b>Márgenes</b><small>Ingresos menos pasarela</small></span>
          </button>
          <button type="button" class="md-item" data-sub="modelo" data-pane="modeloPanel">
            <span class="md-ico">⟦i:balanza⟧</span>
            <span class="md-txt"><b>Modelo de negocio</b><small>Quién paga la pasarela en reservas</small></span>
          </button>
          <button type="button" class="md-item" data-sub="tarifas" data-pane="tarifasPanel">
            <span class="md-ico">⟦i:tarjeta⟧</span>
            <span class="md-txt"><b>Tarifas de pasarela</b><small>Lo que cobra cada pasarela</small></span>
          </button>
          <button type="button" class="md-item" data-sub="cargo-servicio" data-pane="cargoPanel">
            <span class="md-ico">⟦i:recibo⟧</span>
            <span class="md-txt"><b>Cargo por servicio</b><small>Lo que paga el cliente aparte</small></span>
          </button>
          <h2 class="md-tit">Planes y suscripciones</h2>
          <button type="button" class="md-item" data-sub="pro" data-pane="proPanel">
            <span class="md-ico">⟦i:estrella⟧</span>
            <span class="md-txt"><b>⟦MARCA⟧ Pro</b><small>Membresía mensual</small></span>
          </button>
          <button type="button" class="md-item" data-sub="plan-academia" data-pane="planAcadPanel">
            <span class="md-ico">⟦i:academias⟧</span>
            <span class="md-txt"><b>Plan Academia</b><small>Suscripción y pago directo</small></span>
          </button>
          <button type="button" class="md-item" data-sub="marketing" data-pane="marketing">
            <span class="md-ico">⟦i:megafono⟧</span>
            <span class="md-txt"><b>Marketing</b><small>Servicios y precios</small></span>
          </button>
          <button type="button" class="md-item" data-sub="circuito" data-pane="circuitoPanel">
            <span class="md-ico">⟦i:tenis⟧</span>
            <span class="md-txt"><b>Circuito</b><small>Retos y torneos</small></span>
          </button>
          <h2 class="md-tit">Promociones y recargas</h2>
          <button type="button" class="md-item" data-sub="promociones" data-pane="promosPanel">
            <span class="md-ico">⟦i:regalo⟧</span>
            <span class="md-txt"><b>Promociones</b><small>Bono de recarga y cupones</small></span>
          </button>
          <button type="button" class="md-item" data-sub="recargas" data-pane="recargasQr">
            <span class="md-ico">⟦i:celular⟧</span>
            <span class="md-txt"><b>Recargas QR</b><small>Aprobar o rechazar</small></span>
          </button>
          <button type="button" class="md-item" data-sub="ranking" data-pane="rankingPanel">
            <span class="md-ico">⟦i:trofeo⟧</span>
            <span class="md-txt"><b>Ranking</b><small>Incentivos a jugadores</small></span>
          </button>
          <h2 class="md-tit">Atención al cliente</h2>
          <button type="button" class="md-item" data-sub="libro" data-pane="reclamacionesPanel">
            <span class="md-ico">⟦i:libro⟧</span>
            <span class="md-txt"><b>Libro de Reclamaciones</b><small>Responder en 15 días hábiles</small></span>
          </button>
          <button type="button" class="md-item" data-sub="cancelaciones" data-pane="cancelacionesPanel">
            <span class="md-ico">⟦i:deshacer⟧</span>
            <span class="md-txt"><b>Cancelaciones web</b><small>Devoluciones y deudas</small></span>
          </button>
        </aside>
        <div class="md-detail">
          <div class="md-pane" id="comision"></div>
          <div class="md-pane" id="margenes" style="display:none"></div>
          <div class="md-pane" id="marketing" style="display:none"></div>
          <div class="md-pane" id="circuitoPanel" style="display:none"></div>
          <div class="md-pane" id="rankingPanel" style="display:none"></div>
          <div class="md-pane" id="proPanel" style="display:none"></div>
          <div class="md-pane" id="recargasQr" style="display:none"></div>
          <div class="md-pane" id="promosPanel" style="display:none"></div>
          <div class="md-pane" id="planAcadPanel" style="display:none"></div>
          <div class="md-pane" id="modeloPanel" style="display:none"></div>
          <div class="md-pane" id="tarifasPanel" style="display:none"></div>
          <div class="md-pane" id="cargoPanel" style="display:none"></div>
          <div class="md-pane" id="reclamacionesPanel" style="display:none"></div>
          <div class="md-pane" id="cancelacionesPanel" style="display:none"></div>
        </div>
      </div>
    </section>
    <section id="page-disputas" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Finanzas</div>
        <h1 class="page-h">Disputas del marketplace</h1>
        <p class="page-sub">Resuelve reclamos de compras: dar la razón al vendedor
          (liberar) o reembolsar al comprador.</p>
      </div>
      <div id="disputas"></div>
    </section>
    <section id="page-identidad" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Confianza</div>
        <h1 class="page-h">Verificaciones de identidad</h1>
        <p class="page-sub">1 documento = 1 cuenta. Revoca una verificación de DNI
          si hubo un error o fraude.</p>
      </div>
      <div id="dniPanel"></div>
    </section>
    <section id="page-operacion" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Propiedad</div>
        <h1 class="page-h">Aprobación y operación</h1>
        <p class="page-sub">Modo de aprobación de canchas (marcha blanca / nuevo
          flujo), exigir ubicación y fotos propias al reclamar y modo de pichangas.</p>
      </div>
      <div class="md">
        <aside class="md-list">
          <button type="button" class="md-item on" data-sub="modo" data-pane="modo">
            <span class="md-ico">⟦i:escudo⟧</span>
            <span class="md-txt"><b>Modo de aprobación</b><small>Marcha blanca / nuevo flujo</small></span>
          </button>
          <button type="button" class="md-item" data-sub="ubicacion" data-pane="ubic">
            <span class="md-ico">⟦i:pin⟧</span>
            <span class="md-txt"><b>Ubicación al reclamar</b><small>Anti-fraude por GPS</small></span>
          </button>
          <button type="button" class="md-item" data-sub="fotos-reclamo" data-pane="fotosRec">
            <span class="md-ico">⟦i:camara⟧</span>
            <span class="md-txt"><b>Fotos propias al reclamar</b><small>Mínimo para aprobar</small></span>
          </button>
          <button type="button" class="md-item" data-sub="fotos-locales" data-pane="fotosLoc">
            <span class="md-ico">⟦i:imagen⟧</span>
            <span class="md-txt"><b>Fotos de los locales</b><small>Migrar de Google a fotos propias</small></span>
          </button>
          <button type="button" class="md-item" data-sub="pichangas" data-pane="pichangaModo">
            <span class="md-ico">⟦i:futbol⟧</span>
            <span class="md-txt"><b>Pichangas</b><small>Partidos abiertos</small></span>
          </button>
        </aside>
        <div class="md-detail">
          <div class="md-pane" id="modo"></div>
          <div class="md-pane" id="ubic" style="display:none"></div>
          <div class="md-pane" id="fotosRec" style="display:none"></div>
          <div class="md-pane" id="fotosLoc" style="display:none"></div>
          <div class="md-pane" id="pichangaModo" style="display:none"></div>
        </div>
      </div>
    </section>
    <section id="page-consultas" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Soporte</div>
        <h1 class="page-h">Canchas y reservas</h1>
        <p class="page-sub">Busca una cancha o una reserva de la base real. Aquí no se cambia nada.</p>
      </div>
      <div class="md">
        <aside class="md-list">
          <button type="button" class="md-item on" data-sub="canchas" data-pane="canchasPanel">
            <span class="md-ico">⟦i:cancha⟧</span>
            <span class="md-txt"><b>Canchas</b><small>Locales, dueños y estado</small></span>
          </button>
          <button type="button" class="md-item" data-sub="reservas" data-pane="reservasPanel">
            <span class="md-ico">⟦i:calendario⟧</span>
            <span class="md-txt"><b>Reservas</b><small>Fecha, jugador y pago</small></span>
          </button>
        </aside>
        <div class="md-detail">
          <div class="md-pane" id="canchasPanel"></div>
          <div class="md-pane" id="reservasPanel" style="display:none"></div>
        </div>
      </div>
    </section>
    <section id="page-comunicacion" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Sistema</div>
        <h1 class="page-h">Comunicación con la app</h1>
        <p class="page-sub">Canal de avisos que ve el APK y los datos de la empresa
          (WhatsApp por país, correo, razón social…) que usan el app, la web y
          las páginas legales.</p>
      </div>
      <div class="md">
        <aside class="md-list">
          <button type="button" class="md-item on" data-sub="avisos" data-pane="canal">
            <span class="md-ico">⟦i:megafono⟧</span>
            <span class="md-txt"><b>Canal de avisos</b><small>Mensajes que ve el APK</small></span>
          </button>
          <button type="button" class="md-item" data-sub="empresa" data-pane="empresaPanel">
            <span class="md-ico">⟦i:edificio⟧</span>
            <span class="md-txt"><b>Datos de la empresa</b><small>Razón social · RUC · dirección · WhatsApp por país · correo · horario</small></span>
          </button>
          <button type="button" class="md-item" data-sub="correos" data-pane="correosPanel">
            <span class="md-ico">⟦i:correo⟧</span>
            <span class="md-txt"><b>Correos de pago</b><small>Recibo al que paga y aviso al dueño/academia/boleador · estado de envíos</small></span>
          </button>
          <button type="button" class="md-item" data-sub="servicios" data-pane="serviciosPanel">
            <span class="md-ico">⟦i:todas⟧</span>
            <span class="md-txt"><b>Servicios extra</b><small>Catálogo global de add-ons (piscina, árbitro, entrada general…) · sugerencias de dueños</small></span>
          </button>
          <button type="button" class="md-item" data-sub="facebook" data-pane="redesPanel">
            <span class="md-ico">⟦i:megafono⟧</span>
            <span class="md-txt"><b>Publicar en Facebook</b><small>Piezas con fotos reales de las canchas · publicación directa en la página de ⟦MARCA⟧</small></span>
          </button>
        </aside>
        <div class="md-detail">
          <div class="md-pane" id="canal"></div>
          <div class="md-pane" id="empresaPanel" style="display:none"></div>
          <div class="md-pane" id="correosPanel" style="display:none"></div>
          <div class="md-pane" id="serviciosPanel" style="display:none"></div>
          <div class="md-pane" id="redesPanel" style="display:none"></div>
        </div>
      </div>
    </section>
    <section id="page-pruebas" class="page" style="display:none">
      <div class="page-head">
        <div class="page-eyebrow">Sistema</div>
        <h1 class="page-h">Pruebas y mantenimiento</h1>
        <p class="page-sub">Reiniciar libros de prueba y dejar el servidor en virgen.
          Acciones sensibles — úsalas con cuidado.</p>
      </div>
      <div class="cfg-grid">
        <div id="seguridad"></div>
        <div id="mantenimiento"></div>
      </div>
    </section>
  </main>
  </div>
 </div>
</div>

<script>
// ── Utilidades comunes de la torre ─────────────────────────────────────────
// `esc`: único escape de HTML (texto y atributos). `jsa`: argumento de texto para un
// manejador en línea, `onclick="f(${jsa(x)})"`; ahí `esc` solo no basta, porque el
// navegador decodifica el atributo antes de interpretar el JavaScript.
const ESC_HTML = {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'};
function esc(s){ return (s==null?'':String(s)).replace(/[&<>"']/g, c=>ESC_HTML[c]); }
function jsa(s){ return esc(JSON.stringify(s==null?'':String(s))); }
// Solo http(s): una dirección que escribió un usuario nunca puede ser `javascript:`.
function urlSegura(u){
  try{ const x = new URL(String(u||''), location.origin); return /^https?:$/.test(x.protocol) ? x.href : ''; }
  catch(e){ return ''; }
}
// Dinero: cada monto en SU moneda; dos monedas nunca se suman.
const MONEDAS = {PEN:{s:'S/', pais:'Perú'}, USD:{s:'$', pais:'Ecuador'}, BOB:{s:'Bs', pais:'Bolivia'}};
const PAISES = {PE:'Perú', EC:'Ecuador', BO:'Bolivia'};
const docDe = pais => ({EC:'Cédula', BO:'CI'}[pais] || 'DNI');
function monedaIso(m){
  const k = String(m||'').trim().toUpperCase().replace(/[.]$/,'');
  return MONEDAS[k] ? k : ({'S/':'PEN', '$':'USD', 'BS':'BOB'}[k] || 'PEN');
}
function dinero(n, m){ return MONEDAS[monedaIso(m)].s+' '+(Math.round((Number(n)||0)*100)/100).toFixed(2); }
// {PEN: suma, USD: suma…} de `valor(x)` según `moneda(x)`, en el orden de MONEDAS.
function sumaPorMoneda(items, valor, moneda){
  const t = {};
  for(const iso of Object.keys(MONEDAS)){
    const de = items.filter(x=>monedaIso(moneda(x))===iso);
    if(de.length) t[iso] = de.reduce((a,x)=>a+(Number(valor(x))||0), 0);
  }
  return t;
}
function dineros(t){ const ks = Object.keys(t||{}); return ks.length ? ks.map(k=>dinero(t[k],k)).join(' · ') : dinero(0,'PEN'); }
// Fechas en el español del navegador (es-PE, es-EC, es-BO…); si no está en español, español neutro.
const IDIOMA = /^es\b/i.test(navigator.language||'') ? navigator.language : 'es';
function fmtFecha(iso){
  if(!iso) return '—';
  const d = new Date(iso);
  return isNaN(d) ? String(iso) : d.toLocaleString(IDIOMA,{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:true});
}
// Aviso breve: dura según lo que haya que leer.
function toast(msg){
  document.querySelectorAll('.toast').forEach(t=>t.remove());
  const d = document.createElement('div'); d.className='toast'; d.setAttribute('role','status'); d.textContent = msg;
  document.body.appendChild(d); setTimeout(()=>d.remove(), Math.min(9000, Math.max(2600, String(msg).length*70)));
}

// ── Modales (nunca los diálogos del navegador) ─────────────────────────────
// `abrirModal` pone el velo, atrapa el foco, cierra con Esc / clic fuera y devuelve el
// foco a donde estaba. `alCerrar` corre solo si se cerró sin decidir.
let modalN = 0;
function abrirModal(html, alCerrar, ancho){
  const antes = document.activeElement, id = 'tm'+(++modalN);
  const ov = document.createElement('div'); ov.className = 'tm-velo';
  ov.innerHTML = `<div class="tm-caja" role="dialog" aria-modal="true" aria-labelledby="${id}"${ancho?` style="max-width:${ancho}px"`:''}>${html.replace('<h2>', `<h2 id="${id}">`)}</div>`;
  const cerrar = () => { ov.remove(); if(antes && antes.isConnected) antes.focus(); };
  const soltar = () => { cerrar(); if(alCerrar) alCerrar(); };
  ov.addEventListener('mousedown', e=>{ if(e.target===ov) soltar(); });
  ov.addEventListener('keydown', e=>{
    if(e.key==='Escape'){ e.stopPropagation(); soltar(); return; }
    if(e.key!=='Tab') return;
    const f = [...ov.querySelectorAll('button,input,select,textarea,a[href]')].filter(x=>!x.disabled && x.offsetParent);
    if(!f.length) return;
    const ult = f[f.length-1];
    if(e.shiftKey && document.activeElement===f[0]){ e.preventDefault(); ult.focus(); }
    else if(!e.shiftKey && document.activeElement===ult){ e.preventDefault(); f[0].focus(); }
  });
  document.body.appendChild(ov);
  const foco = ov.querySelector('[data-foco]') || ov.querySelector('button,input'); if(foco) foco.focus();
  return {ov, cerrar, soltar};
}
// Pregunta. Sin `op.campo` resuelve true/false; con campo, el texto escrito o null si se
// canceló. op: {peligro, campo:{etiqueta, tipo, valor, ayuda, opcional}}.
function modalConfirmar(titulo, mensaje, textoOk, op){
  op = op||{};
  const c = op.campo, no = c ? null : false;
  return new Promise(res=>{
    const campo = !c ? '' : `<label class="tm-campo">${esc(c.etiqueta)}
        ${c.tipo==='textarea' ? `<textarea rows="3" data-foco>${esc(c.valor||'')}</textarea>`
          : `<input type="${esc(c.tipo||'text')}" value="${esc(c.valor||'')}" autocomplete="off" data-foco${c.numerico?' inputmode="numeric"':''}>`}
        ${c.ayuda?`<small>${esc(c.ayuda)}</small>`:''}<span class="tm-err" role="alert"></span></label>`;
    const m = abrirModal(`<h2>${esc(titulo)}</h2><div class="tm-msg">${esc(mensaje||'')}</div>${campo}
      <div class="tm-pie"><button type="button" class="tm-no">Cancelar</button>
        <button type="button" class="tm-si${op.peligro?' peligro':''}"${c||op.peligro?'':' data-foco'}>${esc(textoOk||'Confirmar')}</button></div>`, ()=>res(no));
    const inp = c && m.ov.querySelector('.tm-campo input,.tm-campo textarea');
    const ok = () => {
      const v = c ? inp.value.trim() : true;
      if(c && !v && !c.opcional){ m.ov.querySelector('.tm-err').textContent = 'Completa este dato.'; inp.focus(); return; }
      m.cerrar(); res(v);
    };
    m.ov.querySelector('.tm-no').onclick = m.soltar;
    m.ov.querySelector('.tm-si').onclick = ok;
    if(c && c.tipo!=='textarea') inp.addEventListener('keydown', e=>{ if(e.key==='Enter'){ e.preventDefault(); ok(); } });
  });
}
// Aviso que hay que leer (un solo botón); `detalle` sale en monoespaciado para copiarlo.
function modalAviso(titulo, mensaje, detalle){
  return new Promise(res=>{
    const m = abrirModal(`<h2>${esc(titulo)}</h2><div class="tm-msg">${esc(mensaje||'')}</div>${detalle?`<pre class="tm-pre">${esc(detalle)}</pre>`:''}
      <div class="tm-pie"><button type="button" class="tm-si" data-foco>Entendido</button></div>`, ()=>res());
    m.ov.querySelector('.tm-si').onclick = ()=>{ m.cerrar(); res(); };
  });
}

// ── Listas con buscador, filtros y páginas (en el navegador) ───────────────
// La barra se pinta una sola vez por carga: al escribir solo se repinta el cuerpo, así no
// se pierde el foco. Lo escrito en los campos de cada fila (con id) se conserva.
// cfg: {cont, items, texto(x), filtros:[{id, etiqueta, opciones:[[valor, texto]], pasa(x, valor)}],
//       buscar, porPagina, unidad:[uno, varios], pintar(pagina, filtrados), vacio, barra, cuerpo, pie}
const LISTAS = {};
const sinTildes = s => String(s==null?'':s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
function guardaCampos(L){ L.cfg.cuerpo.querySelectorAll('input[id],select[id],textarea[id]').forEach(e=>{ L.est.borr[e.id] = e.value; }); }
function listaTorre(id, cfg){
  if(LISTAS[id]) guardaCampos(LISTAS[id]);
  const est = (LISTAS[id]||{}).est || {q:'', f:{}, pag:1, borr:{}};
  const L = LISTAS[id] = {cfg, est};
  if(cfg.cont){
    cfg.cont.innerHTML = `<div class="lst-barra" id="lst_b_${id}"></div><div id="lst_c_${id}"></div><div class="lst-pie" id="lst_p_${id}"></div>`;
    cfg.barra = document.getElementById('lst_b_'+id); cfg.cuerpo = document.getElementById('lst_c_'+id); cfg.pie = document.getElementById('lst_p_'+id);
  }
  // Los índices de texto se arman una vez por carga: buscar no recorre los objetos en cada tecla.
  L.idx = new Map(cfg.items.map(x=>[x, sinTildes(cfg.texto(x))]));
  const hay = cfg.items.length > 0;
  cfg.barra.style.display = hay ? '' : 'none';
  cfg.barra.innerHTML = !hay ? '' : `<label class="lst-q">⟦i:lupa⟧<input type="search" id="lst_q_${id}" value="${esc(est.q)}" placeholder="${esc(cfg.buscar||'Buscar')}" aria-label="${esc(cfg.buscar||'Buscar')}" oninput="listaPon('${id}','q',this.value)"></label>`
    + (cfg.filtros||[]).filter(f=>f.opciones.length>1).map(f=>`<select aria-label="${esc(f.etiqueta)}" onchange="listaPon('${id}',${jsa(f.id)},this.value)">
        <option value="">${esc(f.etiqueta)}</option>${f.opciones.map(([v,t])=>`<option value="${esc(v)}"${est.f[f.id]===v?' selected':''}>${esc(t)}</option>`).join('')}</select>`).join('')
    + `<span class="lst-n" id="lst_n_${id}" role="status"></span>`;
  // Un filtro recordado cuya opción ya no existe no puede dejar la lista vacía sin explicación.
  for(const f of cfg.filtros||[]) if(est.f[f.id] && !(f.opciones.length>1 && f.opciones.some(o=>o[0]===est.f[f.id]))) delete est.f[f.id];
  listaPinta(id);
}
function listaPon(id, k, v){
  const est = LISTAS[id].est; est.pag = 1;
  if(k==='q') est.q = v; else if(v) est.f[k] = v; else delete est.f[k];
  listaPinta(id);
}
function listaPagina(id, n){
  LISTAS[id].est.pag = n; listaPinta(id);
  const b = LISTAS[id].cfg.barra; b.scrollIntoView({block:'nearest'});
  const p = LISTAS[id].cfg.pie.querySelector('.lst-pag'); if(p) p.focus();
}
function listaLimpia(id){ LISTAS[id].est.q=''; LISTAS[id].est.f={}; LISTAS[id].est.pag=1; listaTorre(id, LISTAS[id].cfg); const q=document.getElementById('lst_q_'+id); if(q) q.focus(); }
function listaPinta(id){
  const {cfg, est, idx} = LISTAS[id];
  const pal = sinTildes(est.q).split(/\s+/).filter(Boolean);
  const vis = cfg.items.filter(x=>pal.every(p=>idx.get(x).includes(p)) && (cfg.filtros||[]).every(f=>!est.f[f.id] || f.pasa(x, est.f[f.id])));
  const por = cfg.porPagina||20, pags = Math.max(1, Math.ceil(vis.length/por));
  est.pag = Math.min(Math.max(1, est.pag), pags);
  const u = cfg.unidad||['resultado','resultados'], ini = (est.pag-1)*por;
  guardaCampos(LISTAS[id]);
  if(vis.length || !cfg.items.length) cfg.cuerpo.innerHTML = vis.length ? cfg.pintar(vis.slice(ini, ini+por), vis) : (cfg.vacio||'');
  else cfg.cuerpo.innerHTML = `<div class="empty">Nada coincide con tu búsqueda.<br><button type="button" class="btn-sec" style="margin-top:12px" onclick="listaLimpia('${id}')">Limpiar búsqueda y filtros</button></div>`;
  cfg.cuerpo.querySelectorAll('input[id],select[id],textarea[id]').forEach(e=>{ if(est.borr[e.id]!=null) e.value = est.borr[e.id]; });
  if(cfg.alPintar) cfg.alPintar(vis);
  const n = document.getElementById('lst_n_'+id);
  if(n) n.textContent = (vis.length===cfg.items.length ? '' : vis.length+' de ')+cfg.items.length+' '+(cfg.items.length===1?u[0]:u[1]);
  cfg.pie.innerHTML = pags<2 ? '' : `<button type="button" class="btn-sec" ${est.pag===1?'disabled':''} onclick="listaPagina('${id}',${est.pag-1})">Anterior</button>
    <span class="lst-pag" tabindex="-1">Página ${est.pag} de ${pags}</span>
    <button type="button" class="btn-sec" ${est.pag===pags?'disabled':''} onclick="listaPagina('${id}',${est.pag+1})">Siguiente</button>`;
}
// Opciones de un filtro con solo los valores que existen en los datos.
function opcionesDe(items, valor, nombres){
  const hay = new Set(items.map(valor)); return Object.entries(nombres).filter(([k])=>hay.has(k));
}
const nombreMoneda = Object.fromEntries(Object.entries(MONEDAS).map(([k,m])=>[k, m.pais+' · '+m.s]));

const FILTROS = [
  ['pendiente_triage','Por aprobar'],
  ['activada','Activadas'],
  ['rechazada','Rechazadas'],
  ['','Todas'],
];
const SLUG_FILTRO = {pendiente_triage:'por-aprobar', activada:'activadas', rechazada:'rechazadas', '':'todas'};
let filtro = 'pendiente_triage';
let cache = [];
let modoGlobal = 'marcha_blanca';
let overrides = {};
let exigirUbic = false;   // ¿se exige GPS coincidente para aprobar?
let ubicMaxM = 150;
let fotosMin = 3;         // mínimo de fotos propias del local para aprobar (0 = no se exige)
let fotosMax = 5;         // tope de fotos del formulario de reclamo

function tok(){ return localStorage.getItem('pichangol_admin_tok') || ''; }
function headers(){ return {'Content-Type':'application/json','X-Admin-Token':tok()}; }
function alternarSide(forzar){
  const sh = document.querySelector('#app .shell'); if(!sh) return;
  const mini = forzar === undefined ? !sh.classList.contains('side-mini') : !!forzar;
  sh.classList.toggle('side-mini', mini);
  try{ localStorage.setItem('pichangol_side_mini', mini ? '1' : '0'); }catch(e){}
}
document.addEventListener('DOMContentLoaded', ()=>{ try{ if(localStorage.getItem('pichangol_side_mini')==='1') alternarSide(true); }catch(e){} });

let conToken = false; // modo respaldo: entrar con el token clásico

function modoToken(on){
  conToken = on;
  document.getElementById('campoUsr').style.display = on ? 'none' : '';
  document.getElementById('lblPwd').textContent = on ? 'Token de administrador' : 'Contraseña';
  document.getElementById('pwd').placeholder = on ? 'Token' : '••••••••';
  document.getElementById('altModo').innerHTML = on
    ? '<a onclick="modoToken(false)">← Volver al ingreso con usuario y contraseña</a>'
    : '¿Sin usuario? <a onclick="modoToken(true)">Entrar con token de administrador</a>';
  document.getElementById('gateErr').textContent='';
}

function verPwd(){
  const p = document.getElementById('pwd');
  p.type = p.type === 'password' ? 'text' : 'password';
}

let pre2fa = '', recCodigos = [];
function mostrarPaso(id){
  ['paso1','paso2','pasoEnrolar','pasoRec'].forEach(x=>{ const el=document.getElementById(x); if(el) el.style.display = (x===id)?'':'none'; });
  const foco = {paso2:'cod', pasoEnrolar:'codEnrolar', paso1:'usr'}[id];
  if(foco){ const f=document.getElementById(foco); if(f) setTimeout(()=>f.focus(),50); }
}
function volverPaso1(){ pre2fa=''; document.getElementById('cod').value=''; document.getElementById('codEnrolar').value=''; mostrarPaso('paso1'); }
function usarRecuperacion(){
  document.getElementById('lblCod').textContent='Código de recuperación';
  document.getElementById('cod').placeholder='XXXX-XXXX'; document.getElementById('cod').inputMode='text';
  document.getElementById('p2sub').textContent='Escribe uno de los códigos de recuperación que guardaste al activar la verificación. Cada uno vale una sola vez.';
  document.getElementById('altRec').style.display='none';
  document.getElementById('cod').focus();
}
function guardarSesion(j){
  localStorage.setItem('pichangol_admin_tok', j.token);
  localStorage.setItem('pichangol_admin_usr', j.usuario || '');
  if(j.dispositivo) localStorage.setItem('pichangol_admin_dev', j.dispositivo);
}
async function entrar(){
  const err = document.getElementById('gateErr');
  err.textContent='';
  const clave = document.getElementById('pwd').value.trim();
  if(conToken){
    if(!clave){ err.textContent='Ingresa el token.'; return; }
    const r = await fetch('/admin/api/sesion',{headers:{'X-Admin-Token':clave}});
    if(r.ok){ localStorage.setItem('pichangol_admin_tok',clave); mostrarApp(); }
    else if(r.status===503) err.textContent='El panel no está configurado en el servidor (ADMIN_PANEL_TOKEN).';
    else err.textContent='Token inválido.';
    return;
  }
  const usuario = document.getElementById('usr').value.trim();
  if(!usuario || !clave){ err.textContent='Ingresa tu correo y contraseña.'; return; }
  const dispositivo = localStorage.getItem('pichangol_admin_dev') || '';
  const r = await fetch('/admin/api/login',{method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({usuario, clave, dispositivo})});
  if(r.ok){
    const j = await r.json();
    if(j.paso==='codigo'){ pre2fa=j.pre; mostrarPaso('paso2'); return; }
    if(j.paso==='enrolar'){
      pre2fa=j.pre;
      document.getElementById('qr2fa').src = j.qr || '';
      document.getElementById('sec2fa').textContent = j.secreto || '';
      mostrarPaso('pasoEnrolar'); return;
    }
    guardarSesion(j);
    mostrarApp();
  } else if(r.status===429){
    err.textContent='Demasiados intentos. Espera unos minutos y vuelve a probar.';
  } else if(r.status===503){
    const j = await r.json().catch(()=>({}));
    err.textContent = (j.detail==='usuarios_no_configurados')
      ? 'Aún no hay usuarios configurados (ADMIN_PANEL_USUARIOS). Usa "Entrar con token".'
      : 'El panel no está configurado en el servidor (ADMIN_PANEL_TOKEN).';
    if(j.detail==='usuarios_no_configurados') document.getElementById('altModo').style.display='';
  } else {
    err.textContent='Correo o contraseña incorrectos.';
  }
}
async function verificar2fa(enrolando){
  const err = document.getElementById(enrolando?'gateErr3':'gateErr2');
  err.textContent='';
  const codigo = document.getElementById(enrolando?'codEnrolar':'cod').value.trim();
  const recordar = !!document.getElementById(enrolando?'recordarEnrolar':'recordar').checked;
  if(!codigo){ err.textContent='Escribe el código.'; return; }
  const r = await fetch('/admin/api/login/2fa',{method:'POST',headers:{'Content-Type':'application/json'},
    body: JSON.stringify({pre:pre2fa, codigo, recordar})});
  if(r.ok){
    const j = await r.json();
    guardarSesion(j);
    if(j.recuperacion && j.recuperacion.length){
      recCodigos = j.recuperacion;
      document.getElementById('recLista').innerHTML = recCodigos.map(c=>`<span>${esc(c)}</span>`).join('');
      mostrarPaso('pasoRec'); return;
    }
    if(j.recuperacion_usada) toast('Entraste con un código de recuperación · te quedan '+j.recuperacion_restantes+'. Genera nuevos en Mantenimiento → Seguridad.');
    mostrarApp();
  } else if(r.status===429){ err.textContent='Demasiados intentos. Espera unos minutos.'; }
  else if(r.status===401){
    const j = await r.json().catch(()=>({}));
    if(j.detail==='pre_invalido'){ err.textContent='Se venció el tiempo. Vuelve a ingresar tu contraseña.'; setTimeout(volverPaso1, 1500); }
    else err.textContent = enrolando ? 'Ese código no coincide. Revisa la hora del teléfono y vuelve a intentar.' : 'Código incorrecto.';
  } else err.textContent='No se pudo verificar. Intenta de nuevo.';
}
function copiarRec(){ navigator.clipboard && navigator.clipboard.writeText(recCodigos.join('\n')).then(()=>toast('Códigos copiados')); }
function descargarRec(){
  const usr = localStorage.getItem('pichangol_admin_usr')||'';
  const blob = new Blob([`⟦MARCA⟧ · Torre de control · códigos de recuperación de ${usr}\nCada código vale UNA vez. Guárdalos en un lugar seguro.\n\n`+recCodigos.join('\n')+'\n'],{type:'text/plain'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'pichangol-torre-recuperacion.txt'; a.click();
}
['cod','codEnrolar'].forEach(id=>{ document.addEventListener('DOMContentLoaded',()=>{ const el=document.getElementById(id); if(el) el.addEventListener('keydown',e=>{ if(e.key==='Enter') verificar2fa(id==='codEnrolar'); }); }); });
fetch('/admin/api/gate').then(r=>r.ok?r.json():null).then(g=>{ if(g && !g.usuarios){ const a=document.getElementById('altModo'); if(a) a.style.display=''; } }).catch(()=>{});
function salir(){
  localStorage.removeItem('pichangol_admin_tok');
  localStorage.removeItem('pichangol_admin_usr');
  location.reload();
}
function mostrarApp(){
  document.getElementById('gate').style.display='none';
  document.getElementById('app').style.display='block';
  // Avatar del operador: inicial del correo con el que se logueó.
  const usr = localStorage.getItem('pichangol_admin_usr') || '';
  const av = document.getElementById('avatarOp');
  if(av){ av.textContent = (usr[0]||'P').toUpperCase(); av.title = usr || 'Operador'; }
  renderResumen();
  aplicarRuta();
  cargarDisputas();
  cargarPendientes();
  cargarModo();
  cargarCanal();
  cargarPichangaModo();
  cargarUbicacion();
  cargarFotosReclamo();
  cargarMarketing();
  cargarComision();
  cargarMargenes();
  cargarCircuito();
  cargarRanking();
  cargarPro();
  renderMantenimiento();
  cargarLiquidaciones();
  cargar();
}

// --- Mantenimiento / pruebas: disparar cobros automáticos manualmente ---------
function renderMantenimiento(){
  document.getElementById('mantenimiento').innerHTML =
    `<div class="card"><div class="top"><h3>Mantenimiento (pruebas)</h3></div>
      <div class="row">Dispara AHORA los cobros automáticos que normalmente corren
        cada 12 h. Útil para probar el flujo sin esperar. Cobra a las tarjetas
        guardadas de Culqi.</div>
      <div class="actions" style="flex-wrap:wrap;gap:8px">
        <button class="btn-ap" onclick="cobrarMensualidades()">Cobrar mensualidades vencidas (alumnos)</button>
        <button class="btn-ap" onclick="cobrarServicios()">Cobrar suscripciones de marketing vencidas</button>
      </div>
      <div class="row" style="margin-top:12px;color:var(--muted)">Al limpiar academias/alumnos
        (SQL en Supabase), borra también los débitos automáticos para que no queden cobrando huérfanos:</div>
      <div class="actions" style="flex-wrap:wrap;gap:8px">
        <button class="btn-rc" onclick="borrarSuscripcionesAlumno()">Borrar suscripciones de alumnos (pruebas)</button>
        <button class="btn-rc" onclick="borrarCobrosMatricula()">Borrar cobros de matrícula del reporte (pruebas)</button>
        <button class="btn-rc" onclick="reiniciarPagos()">Reiniciar TODO el libro de pagos (pruebas)</button>
      </div>
      <div class="row" style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border)">
        <b>⟦i:papelera⟧ Dejar en virgen (servidor)</b><br/>
        Borra TODO lo transaccional del servidor: pagos, saldos de billetera,
        suscripciones (servicios + alumnos), tarjetas guardadas y métricas de
        vistas. <b>CONSERVA las canchas reclamadas</b> (reclamos de propiedad) y la
        config. Los alumnos y reservas viven en Supabase: límpialos desde la app
        (Ajustes → “Dejar en virgen”).
      </div>
      <div class="actions" style="flex-wrap:wrap;gap:8px">
        <button class="btn-rc" style="font-weight:800" onclick="resetVirgen()">⟦i:papelera⟧ Dejar el servidor en virgen</button>
      </div>
      <div class="row" style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border)">
        <b>⟦i:alerta⟧ VIRGEN TOTAL (servidor)</b><br/>
        Borra <b>ABSOLUTAMENTE TODO</b> del servidor, <b>incluidos los reclamos de
        propiedad</b> (las canchas dejan de estar reclamadas/verificadas) y la
        config. Úsalo junto con el SQL <code>dejar_virgen_total.sql</code> en
        Supabase y con limpiar los datos de la app en cada teléfono.
      </div>
      <div class="actions" style="flex-wrap:wrap;gap:8px">
        <button class="btn-rc" style="font-weight:800;background:#C13515;color:#fff;border-color:#C13515" onclick="resetTotal()">⟦i:alerta⟧ Borrar TODO (virgen total)</button>
      </div>
      <div class="row" style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border)">
        <b>⟦i:papelera⟧ Limpiar almacenamiento (archivos huérfanos)</b><br/>
        Borra del Storage los archivos cuyo dueño ya no existe: fotos de canchas
        eliminadas, historias vencidas, fotos de productos borrados, afiches de
        campeonatos, avatares viejos y documentos de identidad sin referencia.
        <b>Nunca toca</b> las constancias de recargas ni el arte compartido.
        Primero revisa qué encontró; recién ahí borra.
      </div>
      <div class="actions" style="flex-wrap:wrap;gap:8px">
        <button class="btn-ap" onclick="revisarStorage()">⟦i:lupa⟧ Revisar archivos huérfanos</button>
        <button class="btn-rc" onclick="limpiarStorage()">⟦i:papelera⟧ Borrar huérfanos</button>
      </div>
      <div id="stg_res" class="row" style="margin-top:8px;color:var(--muted)"></div>
      <div id="mant_res" class="row" style="margin-top:10px;color:var(--muted)"></div>
    </div>`;
}
function pintarStorage(j){
  const el = document.getElementById('stg_res');
  if(!j || !j.ok){ el.textContent = 'No se pudo revisar: ' + ((j&&j.error)||'error'); return; }
  const rx = j.radiografia||{};
  // Los diagnósticos se muestran SIEMPRE con su valor: si sólo se avisara
  // cuando fallan, un dato que no se pudo leer se vería igual que "todo bien".
  const bd = rx.proyecto_bd || '(no reconocido)';
  const stg = rx.proyecto_storage || '(no reconocido)';
  const mismo = rx.proyecto_bd && rx.proyecto_storage && rx.proyecto_bd === rx.proyecto_storage;
  const veTodo = rx.ve_todo === true ? 'sí' : (rx.ve_todo === false ? 'NO' : '(no se pudo leer)');
  let cabecera = `<div style="margin-bottom:6px">Base de datos: <code>${esc(bd)}</code> · ` +
    `Storage: <code>${esc(stg)}</code> ` +
    (mismo ? '✓ mismo proyecto'
           : '<b style="color:#C13515">⟦i:alerta⟧ NO es el mismo proyecto: se comparan archivos de uno contra filas de otro</b>') +
    `<br/>Usuario BD: <code>${esc(rx.usuario_bd||'?')}</code> · ve todas las filas: ` +
    (rx.ve_todo === true ? '<b>sí</b>'
      : `<b style="color:#C13515">${veTodo}</b> (si no las ve todas, un 0 no significa "limpio")`) +
    `<br/>Barrido automático: ` +
    (rx.barrido_auto
      ? `<b style="color:#16804A">activado</b> (cada ${Number(rx.barrido_horas)||24} h)`
      : `<b>apagado</b> — sólo se limpia cuando pulsas el botón`) +
    `</div>`;
  // OJO: aquí va `+=`, no `=`. Con asignación estas ramas BORRABAN el
  // diagnóstico de arriba, que es justamente el dato que hacía falta para
  // interpretar el conteo (y por eso nunca llegó a verse en pantalla).
  if(rx.objetos_vistos === -1){
    cabecera += `<b style="color:#C13515">⟦i:alerta⟧ No se puede leer storage.objects</b>` +
      `<br/>${esc(rx.error_storage||'')}<br/>Sin esto el barrido no ve nada (0 no significa "limpio").<br/>`;
  } else if(rx.objetos_vistos === 0){
    // Cero archivos NO siempre es un problema: en un ambiente recién montado
    // el Storage está legítimamente vacío. Sólo se alarma cuando además hay
    // algo mal cableado; si el proyecto coincide y el usuario ve todas las
    // filas, el dato es simplemente "todavía no hay nada". Una alarma roja en
    // un caso normal enseña al operador a ignorar las alarmas.
    cabecera += (mismo && rx.ve_todo === true)
      ? `El Storage está vacío: no hay ningún archivo todavía.<br/>`
      : `<b style="color:#C13515">⟦i:alerta⟧ El barrido no ve ningún archivo</b>` +
        `<br/>Revisa que DATABASE_URL apunte al mismo proyecto que el Storage.<br/>`;
  } else if(rx.objetos_vistos !== undefined){
    const porB = rx.objetos_por_bucket||{};
    const det = Object.keys(porB).map(b=>`${esc(b)}: ${Number(porB[b])||0}`).join(' · ');
    cabecera += `Archivos vistos: <b>${Number(rx.objetos_vistos)||0}</b> (${det})<br/>`;
  }
  const fam = j.familias||{};
  const lineas = Object.keys(fam).map(k=>{
    const f = fam[k];
    if(f.error) return `• ${esc(k)}: no se pudo leer (${esc(f.error)})`;
    if(f.omitida) return `• ${esc(k)}: <span style="color:#9A4F08">omitida</span> — ${esc(f.omitida)}`;
    return `• ${esc(k)}: ${Number(f.n)||0}` + (f.n && f.ejemplos&&f.ejemplos.length ? ` (ej. ${esc(f.ejemplos[0])})` : '');
  });
  let desc = '';
  if((rx.desconocidos||[]).length){
    desc = `<br/><br/><b>No reconocidos (NO se borran):</b> ${rx.desconocidos.length}` +
      `<br/>${rx.desconocidos.slice(0,5).map(x=>'· '+esc(x)).join('<br/>')}` +
      `<br/><i>Archivos que no corresponden a ninguna cancha ni a una carpeta conocida del sistema. Se listan para que los revises a mano.</i>`;
  }
  el.innerHTML = cabecera + `<b>Huérfanos detectados: ${Number(j.total)||0}</b><br/>` + lineas.join('<br/>') + desc;
}
async function revisarStorage(){
  const el = document.getElementById('stg_res');
  el.textContent = 'Revisando…';
  try{
    const r = await fetch('/admin/api/storage/huerfanos',{headers:headers(),cache:'no-store'});
    if(r.status===401){ salir(); return; }
    pintarStorage(await r.json());
  }catch(e){ el.textContent='No se pudo revisar.'; }
}
async function limpiarStorage(){
  const ok = await modalConfirmar('¿Borrar los archivos huérfanos?',
    'Se eliminan del Storage los archivos cuyo dueño ya no existe. Las constancias de recargas y el arte compartido quedan intactos. Esto no se puede deshacer.',
    'Sí, borrar', {peligro:true});
  if(!ok) return;
  const el = document.getElementById('stg_res');
  el.textContent = 'Borrando… (puede tomar un minuto)';
  try{
    const r = await fetch('/admin/api/storage/limpiar',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    if(!j.ok){ el.textContent = 'No se pudo: ' + (j.error||'error'); return; }
    el.innerHTML = `<b>Listo:</b> ${j.borrados||0} archivos borrados` +
      (j.fallidos ? `, ${j.fallidos} fallaron (¿falta la policy de DELETE del bucket?)` : '') +
      (j.pendientes ? `, ${j.pendientes} quedaron para la próxima corrida` : '') + '.';
    toast('Almacenamiento limpio');
  }catch(e){ el.textContent='No se pudo borrar.'; }
}
async function resetTotal(){
  if(!await modalConfirmar('¿Borrar todo el servidor?', 'Se borra absolutamente todo, incluidos los reclamos de propiedad (las canchas dejan de estar reclamadas) y la configuración. No se puede deshacer.', 'Continuar', {peligro:true})) return;
  const clave = await modalConfirmar('Última confirmación', 'Se borrará todo el estado del servidor.', 'Borrar todo', {peligro:true, campo:{etiqueta:'Escribe BORRAR para confirmar'}});
  if(clave===null) return;
  if(clave.toUpperCase()!=='BORRAR'){ toast('No se borró nada: la palabra no coincide.'); return; }
  try{
    const r = await fetch('/admin/api/reset-total',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    const b = j.borrado||{};
    document.getElementById('mant_res').textContent =
      `Servidor VIRGEN TOTAL. Borrado: ${b.reclamos||0} reclamos, ${b.canchas||0} canchas, `+
      `${b.pagos||0} pagos, ${b.saldos||0} saldos. Ahora corre el SQL en Supabase y limpia la app.`;
    toast('Servidor en virgen TOTAL');
    cargar();
  }catch(e){ document.getElementById('mant_res').textContent='No se pudo.'; }
}
async function resetVirgen(){
  if(!await modalConfirmar('¿Dejar el servidor en virgen?', 'Borra pagos, saldos, suscripciones, tarjetas guardadas y vistas. Conserva las canchas reclamadas y la configuración. No se puede deshacer.', 'Continuar', {peligro:true})) return;
  if(!await modalConfirmar('Última confirmación', 'Todos los saldos quedan en 0 y se borra el historial de transacciones.', 'Dejar en virgen', {peligro:true})) return;
  try{
    const r = await fetch('/admin/api/reset-virgen',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    const b = j.borrado||{};
    document.getElementById('mant_res').textContent =
      `Servidor en virgen. Borrado: ${b.pagos||0} pagos, ${b.saldos||0} saldos, `+
      `${(b.suscripciones||0)+(b.suscripciones_alumno||0)} suscripciones, `+
      `${b.metodos_pago||0} tarjetas, ${b.vistas||0} vistas. Reclamos conservados.`;
    toast('Servidor en virgen');
    cargarMargenes();
  }catch(e){ document.getElementById('mant_res').textContent='No se pudo.'; }
}
async function borrarCobrosMatricula(){
  if(!await modalConfirmar('¿Borrar los cobros de matrícula?', 'Solo salen del reporte (pruebas). No toca saldos ni liquidaciones.', 'Borrar cobros', {peligro:true})) return;
  try{
    const r = await fetch('/admin/api/borrar-cobros-matricula',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    document.getElementById('mant_res').textContent = `Cobros de matrícula borrados: ${j.borrados||0}.`;
    toast('Cobros de matrícula borrados');
  }catch(e){ document.getElementById('mant_res').textContent='No se pudo.'; }
}
async function reiniciarPagos(){
  if(!await modalConfirmar('¿Reiniciar todo el libro de pagos?', 'Borra matrículas, reservas, recargas, servicios y liquidaciones del reporte (pruebas). No toca saldos.', 'Reiniciar', {peligro:true})) return;
  try{
    const r = await fetch('/admin/api/reiniciar-pagos',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    document.getElementById('mant_res').textContent = `Libro de pagos reiniciado: ${j.borrados||0} registros.`;
    toast('Libro de pagos reiniciado');
    cargarMargenes();
  }catch(e){ document.getElementById('mant_res').textContent='No se pudo.'; }
}
async function borrarSuscripcionesAlumno(){
  if(!await modalConfirmar('¿Borrar las suscripciones de alumnos?', 'Se borran todos los débitos mes a mes (pruebas).', 'Borrar', {peligro:true})) return;
  try{
    const r = await fetch('/admin/api/borrar-suscripciones-alumno',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    document.getElementById('mant_res').textContent = `Suscripciones de alumnos borradas: ${j.borradas||0}.`;
    toast('Suscripciones de alumnos borradas');
  }catch(e){ document.getElementById('mant_res').textContent='No se pudo.'; }
}
async function cobrarMensualidades(){
  document.getElementById('mant_res').textContent='Cobrando mensualidades…';
  try{
    const r = await fetch('/pagos/matricula/cobrar-vencidas',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    document.getElementById('mant_res').textContent =
      `Mensualidades: ${j.cobradas||0} cobradas, ${j.pendientes||0} pendientes.`;
    toast('Mensualidades procesadas');
  }catch(e){ document.getElementById('mant_res').textContent='No se pudo (revisa Culqi/red).'; }
}
async function cobrarServicios(){
  document.getElementById('mant_res').textContent='Cobrando suscripciones de marketing…';
  try{
    const r = await fetch('/pagos/servicios/cobrar-vencidas',{method:'POST',headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    document.getElementById('mant_res').textContent =
      `Marketing: ${j.cobradas||0} del saldo, ${j.por_tarjeta||0} por tarjeta, ${j.pendientes||0} pendientes.`;
    toast('Suscripciones procesadas');
  }catch(e){ document.getElementById('mant_res').textContent='No se pudo (revisa Culqi/red).'; }
}

// --- Servicios de marketing: precios + tope de posts IA --------------------
let mkt = {landing_soles:0, redes_soles:0, presencia_soles:0, posts_limite_mes:0};
async function cargarMarketing(){
  try{
    const r = await fetch('/admin/api/marketing',{headers:headers()});
    if(!r.ok) return;
    mkt = await r.json();
    renderMarketing();
  }catch(e){}
}
function renderMarketing(){
  const campo = (id,lbl,val,suf,desc)=>`
    <div style="margin-top:12px">
      <div style="display:flex;align-items:center;gap:8px">
        <span style="flex:1;font-weight:700;font-size:13.5px">${lbl}</span>
        <input id="${id}" value="${val}" inputmode="numeric" style="width:96px;padding:9px 10px;
          border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:14px;text-align:right">
        <span style="color:var(--muted);font-size:13px;min-width:44px">${suf}</span>
      </div>
      ${desc?`<div style="color:var(--muted);font-size:12px;margin-top:2px">${desc}</div>`:''}
    </div>`;
  const sub = t=>`<div style="font-weight:800;font-size:11.5px;text-transform:uppercase;
    letter-spacing:.06em;color:var(--green-deep);margin:18px 0 2px">${t}</div>`;
  document.getElementById('marketing').innerHTML =
    `<div class="card"><div class="top"><h3>Servicios de marketing</h3></div>
      <div class="row">Precios MENSUALES; se cobran del saldo del dueño. La academia
        contrata UNO de estos servicios.</div>
      ${sub('Precios para academias')}
      ${campo('mkt_landing','Landing web', mkt.landing_soles, 'S/ /mes',
        'Página web propia de la academia.')}
      ${campo('mkt_redes','Manejo de redes', mkt.redes_soles, 'S/ /mes',
        'Contenido con IA + publicación en sus redes.')}
      ${campo('mkt_presencia','Presencia digital', mkt.presencia_soles, 'S/ /mes',
        'PAQUETE: incluye Landing web + Manejo de redes (todo junto, no se paga por separado).')}
      ${sub('Límite de uso')}
      ${campo('mkt_limite','Tope de posts con IA', mkt.posts_limite_mes, '/mes',
        'Máx. de posts que la IA genera por academia al mes (control de costo). La landing no cuenta.')}
      ${sub('Precios para clubes / canchas (opcional)')}
      <div class="row" style="color:var(--muted);font-size:12px;margin-top:2px">Déjalos en 0
        para cobrar lo MISMO que a las academias. El negocio unificado (academia + canchas)
        siempre usa el precio de academia.</div>
      ${campo('mkt_landing_club','Landing web', mkt.landing_soles_club||0, 'S/ /mes')}
      ${campo('mkt_redes_club','Manejo de redes', mkt.redes_soles_club||0, 'S/ /mes')}
      ${campo('mkt_presencia_club','Presencia digital', mkt.presencia_soles_club||0, 'S/ /mes')}
      <div class="actions"><button class="btn-ap" onclick="guardarMarketing()">Guardar</button></div>
    </div>`;
}
async function guardarMarketing(){
  const n = id => parseInt((document.getElementById(id).value||'0').replace(/[^0-9]/g,''))||0;
  const r = await fetch('/admin/api/marketing',{method:'POST',headers:headers(),
    body:JSON.stringify({landing_soles:n('mkt_landing'),redes_soles:n('mkt_redes'),
      presencia_soles:n('mkt_presencia'),posts_limite_mes:n('mkt_limite'),
      landing_soles_club:n('mkt_landing_club'),redes_soles_club:n('mkt_redes_club'),
      presencia_soles_club:n('mkt_presencia_club')})});
  if(r.status===401){ salir(); return; }
  if(r.ok){ mkt = await r.json(); renderMarketing(); toast('Servicios de marketing actualizados'); }
  else toast('No se pudo guardar');
}

// --- Comisión por cobro digital de matrícula (por país) --------------------
let com = {pe:0, ec:0, bo:0};
async function cargarComision(){
  try{
    const r = await fetch('/admin/api/comision',{headers:headers()});
    if(!r.ok) return;
    com = await r.json();
    renderComision();
  }catch(e){}
}
function renderComision(){
  const campo = (id,bandera,lbl,val)=>`
    <div style="display:flex;align-items:center;gap:8px;margin-top:8px">
      <span style="flex:1;font-weight:600;font-size:13px">${bandera} ${lbl}</span>
      <input id="${id}" value="${val}" inputmode="decimal" style="width:80px;padding:9px 10px;
        border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:14px;text-align:right">
      <span style="color:var(--muted);font-size:13px;min-width:16px">%</span>
    </div>`;
  document.getElementById('comision').innerHTML =
    `<div class="card"><div class="top"><h3>Comisión por cobro digital</h3></div>
      <div class="row">Tarifa "tipo POS" que la academia absorbe cuando el alumno
        paga la matrícula por la app (el alumno paga el precio limpio). El pago en
        efectivo es 0%. Ajusta el % por país.</div>
      ${campo('com_pe','<span class=ti-pais>PE</span>','Perú', com.pe)}
      ${campo('com_ec','<span class=ti-pais>EC</span>','Ecuador', com.ec)}
      ${campo('com_bo','<span class=ti-pais>BO</span>','Bolivia', com.bo)}
      <div class="actions"><button class="btn-ap" onclick="guardarComision()">Guardar</button></div>
    </div>`;
}
async function guardarComision(){
  const f = id => parseFloat((document.getElementById(id).value||'0').replace(',','.'))||0;
  const r = await fetch('/admin/api/comision',{method:'POST',headers:headers(),
    body:JSON.stringify({pe:f('com_pe'),ec:f('com_ec'),bo:f('com_bo')})});
  if(r.status===401){ salir(); return; }
  if(r.ok){ com = await r.json(); renderComision(); toast('Comisión actualizada'); }
  else toast('No se pudo guardar');
}

// --- Márgenes ⟦MARCA⟧: desglose de la comisión (banco vs PCG) -------------
async function cargarMargenes(){
  const r = await fetch('/admin/api/margenes',{headers:headers()});
  if(!r.ok) return;
  renderMargenes(await r.json());
}
// Una columna por moneda con movimiento: los países nunca se suman entre sí.
function tablaMonedas(porMoneda, filas){
  const isos = Object.keys(MONEDAS).filter(k=>porMoneda[k]);
  if(!isos.length) return '<div class="row" style="margin:10px 0">Aún no hay cobros registrados.</div>';
  return `<div class="tabla"><table><thead><tr><th></th>${isos.map(k=>`<th class="num">${nombreMoneda[k]}</th>`).join('')}</tr></thead>
    <tbody>${filas.map(([t,k,fuerte])=>`<tr${fuerte?' class="fuerte"':''}><td>${t}</td>${isos.map(i=>`<td class="num">${dinero(porMoneda[i][k], i)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function renderMargenes(m){
  document.getElementById('margenes').innerHTML =
    `<div class="card"><div class="top"><h3>Márgenes ⟦MARCA⟧ (comisiones)</h3></div>
      <div class="row">Tus INGRESOS (comisiones de matrículas y reservas + servicios)
        menos el COSTO del banco/pasarela sobre todo lo cobrado por
        tarjeta (matrículas + recargas de saldo + servicios). Ajusta la tasa del
        banco con tu tarifa real.</div>
      ${tablaMonedas(m.por_moneda||{}, [
        ['Comisión de matrículas · '+m.cobros_matricula, 'comision_matricula_soles'],
        ['Comisión de reservas · '+m.cobros_reserva, 'comision_reserva_soles'],
        ['Ingresos por servicios · '+(m.cobros_servicios||0), 'ingresos_servicios_soles'],
        ['Ingresos ⟦MARCA⟧', 'ingresos_pcg_soles', true],
        ['Procesado por tarjeta', 'bruto_procesado_soles'],
        ['Costo de la pasarela (estimado)', 'costo_banco_soles'],
        ['Margen neto ⟦MARCA⟧', 'margen_pcg_soles', true]])}
      <div style="display:flex;align-items:center;gap:8px;margin:8px 0">
        <span style="flex:1;font-weight:600;font-size:13px">Tasa del banco/pasarela</span>
        <input id="banco_pct" aria-label="Tasa del banco o pasarela" value="${m.banco_pct}" inputmode="decimal" style="width:80px;padding:9px 10px;
          border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:14px;text-align:right">
        <span style="color:var(--muted);font-size:13px;min-width:16px">%</span>
      </div>
      <div class="actions"><button class="btn-ap" onclick="guardarBanco()">Guardar tasa banco</button></div>
    </div>
    <div class="card"><div class="top"><h3>Comisión cobrada del saldo (billetera)</h3></div>
      <div class="row">Cuando el dueño tiene saldo, la comisión de la reserva se
        descuenta de su billetera y él recibe el pago completo. Aquí defines la
        tarifa de ESE camino — puede ser menor que la estándar
        (${Number(m.comision_std_pct)}% mín S/ ${Number(m.comision_std_min_soles).toFixed(2)})
        como premio por mantener saldo. Vacío = usa la estándar.</div>
      <div style="display:flex;align-items:center;gap:8px;margin:10px 0;flex-wrap:wrap">
        <span style="font-weight:600;font-size:13px">Comisión</span>
        <input id="saldo_pct" value="${m.comision_saldo_pct ?? ''}" placeholder="${m.comision_std_pct}"
          inputmode="decimal" style="width:74px;padding:9px 10px;border:1px solid var(--border);
          border-radius:10px;font-family:inherit;font-size:14px;text-align:right">
        <span style="color:var(--muted);font-size:13px">%</span>
        <span style="font-weight:600;font-size:13px;margin-left:10px">mínimo S/</span>
        <input id="saldo_min" value="${m.comision_saldo_min_soles ?? ''}" placeholder="${m.comision_std_min_soles}"
          inputmode="decimal" style="width:74px;padding:9px 10px;border:1px solid var(--border);
          border-radius:10px;font-family:inherit;font-size:14px;text-align:right">
      </div>
      <div class="row" style="color:var(--muted)">Vigente:
        <b>${m.comision_saldo_pct==null
          ? 'estándar ('+Number(m.comision_std_pct)+'% mín S/ '+Number(m.comision_std_min_soles).toFixed(2)+')'
          : Number(m.comision_saldo_pct)+'% mín S/ '+Number(m.comision_saldo_min_soles||0).toFixed(2)}</b>
        · aplica a comisiones que salen del saldo (reserva online con saldo y
        reserva en efectivo). Sin saldo, sigue la estándar sobre la transacción.</div>
      <div class="actions">
        <button class="btn-ap" onclick="guardarComisionSaldo(false)">Guardar</button>
        <button class="btn-sec" onclick="guardarComisionSaldo(true)">Usar estándar</button>
      </div>
    </div>`;
}
async function guardarComisionSaldo(reset){
  const pctRaw = (document.getElementById('saldo_pct').value||'').replace(',','.').trim();
  const minRaw = (document.getElementById('saldo_min').value||'').replace(',','.').trim();
  const body = reset || pctRaw===''
    ? {reset:true}
    : {pct: parseFloat(pctRaw)||0, min_soles: parseFloat(minRaw)||0};
  const r = await fetch('/admin/api/margenes/comision-saldo',{method:'POST',
    headers:headers(), body:JSON.stringify(body)});
  if(r.status===401){ salir(); return; }
  if(r.ok){ renderMargenes(await r.json());
    toast(reset||pctRaw==='' ? 'Comisión de saldo: estándar' : 'Comisión de saldo actualizada'); }
  else toast('No se pudo guardar');
}
async function guardarBanco(){
  const pct = parseFloat((document.getElementById('banco_pct').value||'0').replace(',','.'))||0;
  const r = await fetch('/admin/api/margenes/banco',{method:'POST',headers:headers(),
    body:JSON.stringify({pct})});
  if(r.status===401){ salir(); return; }
  if(r.ok){ renderMargenes(await r.json()); toast('Tasa del banco actualizada'); }
  else toast('No se pudo guardar');
}

// --- Ingresos del CIRCUITO (Pro + torneos) ----------------------------------
async function cargarCircuito(){
  try{
    const r = await fetch('/admin/api/circuito',{headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    const fila = (t,v,extra='') => `<div class="row" style="display:flex;justify-content:space-between;${extra}"><span>${t}</span><span>${v}</span></div>`;
    const dir = j.directorio || {total:0, por_deporte:{}};
    const ret = j.retos || {total:0, pendientes:0, aceptados:0, jugados:0};
    const porDep = Object.entries(dir.por_deporte||{})
      .map(([d,n])=>`${esc(d)} ${n}`).join(' · ') || '—';
    const lideres = (j.lideres_retos||[]).map((l,i)=>{
      const m = `<span class=ti-pos>${i+1}</span>`;
      return `<tr><td style="padding:4px 6px">${m}</td>`+
             `<td style="padding:4px 6px">${esc(l.nombre||l.email)}</td>`+
             `<td style="padding:4px 6px;text-align:right">${l.ganados}G / ${l.jugados}J</td></tr>`;
    }).join('') || '<tr><td colspan="3" style="color:var(--muted);padding:6px">Aún sin retos jugados.</td></tr>';
    const mini = (n,t) => `<div><div style="font-size:20px;font-weight:800;color:#1B2140">${n}</div><div class="row">${t}</div></div>`;
    document.getElementById('circuitoPanel').innerHTML =
      `<div class="card"><div class="top"><h3>⟦i:trofeo⟧ Ingresos del circuito</h3></div>
        <div class="row">Lo que genera la capa de comunidad: membresías Pro (todo el
          monto es ingreso ⟦MARCA⟧) + comisión de inscripciones a torneos.</div>
        ${tablaMonedas(j.por_moneda||{}, [
          ['Membresías Pro · '+(j.pro.cobros||0), 'pro_soles'],
          ['Comisión de torneos · '+(j.torneos.inscripciones||0), 'torneos_comision_soles'],
          ['Volumen bruto de torneos', 'torneos_bruto_soles'],
          ['Ingreso del circuito', 'ingreso_soles', true]])}
      </div>
      <div class="card"><div class="top"><h3>⟦i:rayo⟧ Salud del circuito</h3></div>
        <div class="row">Actividad de la comunidad (retos + jugadores disponibles).
          Pro es ilimitado; el tope gratis es editable:</div>
        <div class="actions" style="align-items:center;gap:8px;margin-top:6px">
          <span style="font-size:12px;font-weight:600">Retos gratis / semana</span>
          <input id="limiteRetos" value="${j.limite_retos_free||3}" inputmode="numeric"
            style="width:60px;padding:8px;border:1px solid var(--border);border-radius:8px;text-align:right">
          <button class="btn-ap" onclick="guardarLimiteRetos()">✓</button>
        </div>
        <div style="display:flex;gap:20px;margin:12px 0 4px;flex-wrap:wrap">
          ${mini(dir.total, 'Disponibles')}
          ${mini(ret.total, 'Retos')}
          ${mini(ret.pendientes, 'Pendientes')}
          ${mini(ret.aceptados, 'Aceptados')}
          ${mini(ret.jugados, 'Jugados')}
        </div>
        ${fila('Jugadores por deporte', porDep, 'color:var(--muted);font-size:12px')}
        <div class="row" style="margin-top:10px;font-weight:700">Líderes por retos</div>
        <table style="width:100%;border-collapse:collapse;font-size:13px">
          <tbody>${lideres}</tbody>
        </table>
      </div>`;
  }catch(e){ document.getElementById('circuitoPanel').innerHTML =
      '<div class="card">No se pudo cargar el circuito.</div>'; }
}
async function guardarLimiteRetos(){
  const v = parseInt(document.getElementById('limiteRetos').value||'3',10);
  if(!(v>=1)){ toast('Mínimo 1'); return; }
  const r = await fetch('/admin/api/circuito/limite-retos',{method:'POST',headers:headers(),
    body:JSON.stringify({limite:v})});
  if(r.status===401){ salir(); return; }
  if(r.ok){ await cargarCircuito(); toast('Límite de retos actualizado'); }
  else toast('No se pudo guardar');
}

// --- Ranking global cruzado (snapshot que empuja el APK) --------------------
async function cargarRanking(){
  try{
    const r = await fetch('/admin/api/ranking',{headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    const deportes = j.deportes || [];
    let fresco = '—';
    try{ if(j.actualizado) fresco = fmtFecha(j.actualizado); }catch(e){}
    let cuerpo;
    if(!deportes.length){
      cuerpo = `<div class="row" style="color:var(--muted)">Aún no llega el ranking.
        Se llena cuando alguien abre el Ranking Global en el app.</div>`;
    } else {
      cuerpo = deportes.map(d=>{
        const camp = d.campeon
          ? `<div class="row" style="color:#1B2140">⟦i:trofeo⟧ Campeón ${esc(d.temporada||'')}: <b>${esc(d.campeon.nombre)}</b> · ${d.campeon.puntos} pts</div>`
          : '';
        const filas = (d.top||[]).map((p,i)=>{
          const m = `<span class=ti-pos>${i+1}</span>`;
          const pro = p.pro ? ' <span style="background:#1B2140;color:#fff;border-radius:4px;padding:0 4px;font-size:9px;font-weight:800">PRO</span>' : '';
          return `<tr><td style="padding:3px 6px">${m}</td>`+
                 `<td style="padding:3px 6px">${esc(p.nombre)}${pro}</td>`+
                 `<td style="padding:3px 6px;color:var(--muted);font-size:12px">${esc(p.academia||'')}</td>`+
                 `<td style="padding:3px 6px;text-align:right"><b>${p.puntos}</b> · ${p.pg||0}G-${p.pp||0}P</td></tr>`;
        }).join('');
        return `<div style="margin-top:12px">
          <div style="font-weight:800;color:#1B2140">${esc((d.deporte||'').toUpperCase())}</div>
          ${camp}
          <table style="width:100%;border-collapse:collapse;font-size:13px"><tbody>${filas}</tbody></table>
        </div>`;
      }).join('');
    }
    document.getElementById('rankingPanel').innerHTML =
      `<div class="card"><div class="top"><h3>⟦i:barras⟧ Ranking global (vista del app)</h3></div>
        <div class="row">El ranking cruzado se calcula en el app (las academias viven
          en Supabase). Esta es la última foto que envió un dispositivo.</div>
        ${cuerpo}
        <div class="row" style="margin-top:10px;color:var(--muted);font-size:12px">Actualizado: ${fresco}</div>
      </div>`;
  }catch(e){ document.getElementById('rankingPanel').innerHTML =
      '<div class="card">No se pudo cargar el ranking.</div>'; }
}

// --- ⟦MARCA⟧ Pro (membresía del jugador): precios por país + miembros + MRR -
async function cargarPro(){
  try{
    const r = await fetch('/admin/api/pro',{headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    const pr = j.precios || {pe:j.precio_soles, ec:0, bo:0};
    // Cada país cobra en SU moneda (no todo es soles).
    const SYM = {pe:'S/', ec:'$', bo:'Bs'};
    const mrrP = j.mrr_por_pais || {pe:j.mrr_soles||0, ec:0, bo:0};
    const actP = j.activos_por_pais || {pe:0, ec:0, bo:0};
    const filas = (j.miembros||[]).map(m=>{
      const est = m.activa
        ? '<span style="color:#16804A;font-weight:800">Activa</span>'
        : '<span style="color:#C13515">Vencida</span>';
      const tipo = m.cortesia
        ? '<span style="background:#FFF4E5;color:#9A4F08;font-weight:800;font-size:11px;padding:2px 8px;border-radius:999px">⟦i:regalo⟧ cortesía</span>'
        : '<span style="color:var(--muted);font-size:12px">pagada</span>';
      let hasta = '—';
      try{ if(m.hasta) hasta = new Date(m.hasta).toLocaleDateString(IDIOMA); }catch(e){}
      const acc = m.cortesia && m.activa
        ? `<button class="btn-rc" style="padding:3px 10px;font-size:11.5px" onclick="revocarCortesia(${jsa(m.email)})">Revocar</button>`
        : '';
      return `<tr><td style="padding:4px 6px">${esc(m.email)}</td>`+
             `<td style="padding:4px 6px">${esc(m.pais||'PE')}</td>`+
             `<td style="padding:4px 6px">${tipo}</td>`+
             `<td style="padding:4px 6px">${est}</td>`+
             `<td style="padding:4px 6px">${hasta}</td>`+
             `<td style="padding:4px 6px">${acc}</td></tr>`;
    }).join('') || '<tr><td colspan="6" style="color:var(--muted);padding:6px">Sin miembros aún.</td></tr>';
    const precioInput = (iso,label) =>
      `<div style="display:flex;align-items:center;gap:6px">
         <span style="font-size:12px;font-weight:600">${label} ${SYM[iso]||''}</span>
         <input id="proPrecio_${iso}" value="${pr[iso]}" inputmode="decimal"
           style="width:66px;padding:8px;border:1px solid var(--border);border-radius:8px;text-align:right">
         <button class="btn-ap" onclick="guardarProPrecio('${iso}')">✓</button>
       </div>`;
    document.getElementById('proPanel').innerHTML =
      `<div class="card"><div class="top"><h3>⟦i:estrella⟧ ⟦MARCA⟧ Pro (jugadores)</h3></div>
        <div class="row">Membresía mensual del jugador. Se cobra de su billetera única
          (saldo) y se renueva sola cada 12 h. Precio por país:</div>
        <div class="actions" style="align-items:center;gap:12px;flex-wrap:wrap;margin-top:8px">
          ${precioInput('pe','<span class=ti-pais>PE</span> Perú')}
          ${precioInput('ec','<span class=ti-pais>EC</span> Ecuador')}
          ${precioInput('bo','<span class=ti-pais>BO</span> Bolivia')}
          <button class="btn-ap" onclick="renovarPro()">Renovar vencidas</button>
        </div>
        <div style="display:flex;gap:22px;margin:14px 0 6px">
          <div><div style="font-size:22px;font-weight:800;color:#1B2140">${j.activos}</div><div class="row">Activos</div></div>
          <div><div style="font-size:22px;font-weight:800;color:#1B2140">${j.total}</div><div class="row">Total</div></div>
        </div>
        <div class="row" style="font-weight:700;margin-top:4px">MRR estimado (cada país en su moneda)</div>
        <div style="display:flex;gap:18px;margin:4px 0 6px;flex-wrap:wrap">
          <div><div style="font-size:18px;font-weight:800;color:#1B2140">S/ ${(Number(mrrP.pe)||0).toFixed(2)}</div><div class="row"><span class=ti-pais>PE</span> Perú · ${actP.pe||0}</div></div>
          <div><div style="font-size:18px;font-weight:800;color:#1B2140">$ ${(Number(mrrP.ec)||0).toFixed(2)}</div><div class="row"><span class=ti-pais>EC</span> Ecuador · ${actP.ec||0}</div></div>
          <div><div style="font-size:18px;font-weight:800;color:#1B2140">Bs ${(Number(mrrP.bo)||0).toFixed(2)}</div><div class="row"><span class=ti-pais>BO</span> Bolivia · ${actP.bo||0}</div></div>
        </div>
        <div style="border:1px dashed var(--border);border-radius:12px;padding:12px;margin:12px 0">
          <div style="font-weight:800;margin-bottom:2px">⟦i:regalo⟧ Regalos manuales (marcha blanca)</div>
          <div class="row">Regala Pro y/o SALDO a las canchas aliadas del lanzamiento, sin cobrarles.
            La cortesía NUNCA se renueva sola del saldo del dueño (al vencer, expira) y el
            saldo de regalo SOLO cubre comisiones (no se liquida ni transfiere).</div>
          <div class="actions" style="align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px">
            <input id="cortesiaEmail" placeholder="correo del dueño"
              style="flex:1;min-width:210px;padding:8px;border:1px solid var(--border);border-radius:8px">
            <select id="cortesiaDias" style="padding:8px;border:1px solid var(--border);border-radius:8px">
              <option value="30">30 días</option>
              <option value="60">60 días</option>
              <option value="90" selected>90 días</option>
              <option value="180">180 días</option>
            </select>
            <button class="btn-ap" onclick="darCortesia()">Dar Pro de cortesía</button>
          </div>
          <div class="actions" style="align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px">
            <span style="font-size:12.5px;font-weight:600">Saldo de regalo S/</span>
            <input id="regaloSaldo" inputmode="decimal" placeholder="200"
              style="width:80px;padding:8px;border:1px solid var(--border);border-radius:8px;text-align:right">
            <button class="btn-ap" onclick="darRegaloSaldo()">Regalar saldo ⟦i:regalo⟧</button>
            <span class="row" style="margin:0">al mismo correo de arriba</span>
          </div>
        </div>
        <div style="border:1px dashed var(--border);border-radius:12px;padding:12px;margin:12px 0">
          <div style="font-weight:800;margin-bottom:2px">⟦i:enviar⟧ Bienvenida AUTOMÁTICA de nuevos dueños</div>
          <div class="row">Cada dueño nuevo, al ACTIVARSE su primera cancha, recibe esto solo
            (un regalo por correo). El saldo de regalo SOLO cubre comisiones (no se liquida
            ni se gasta en otra cosa) y va en la MONEDA del país de la cancha. Pon todo en 0
            para apagarla.</div>
          <div class="actions" style="align-items:center;gap:10px;flex-wrap:wrap;margin-top:8px">
            <span style="font-size:12.5px;font-weight:600">Pro de cortesía</span>
            <select id="bvDias" style="padding:8px;border:1px solid var(--border);border-radius:8px">
              <option value="0">sin Pro</option>
              <option value="30">30 días</option>
              <option value="60">60 días</option>
              <option value="90">90 días</option>
              <option value="180">180 días</option>
            </select>
            <span style="font-size:12.5px;font-weight:600">Regalo <span class=ti-pais>PE</span> S/</span>
            <input id="bvSaldo" inputmode="decimal"
              style="width:64px;padding:8px;border:1px solid var(--border);border-radius:8px;text-align:right">
            <span style="font-size:12.5px;font-weight:600"><span class=ti-pais>EC</span> $</span>
            <input id="bvSaldoUsd" inputmode="decimal"
              style="width:64px;padding:8px;border:1px solid var(--border);border-radius:8px;text-align:right">
            <span style="font-size:12.5px;font-weight:600"><span class=ti-pais>BO</span> Bs</span>
            <input id="bvSaldoBob" inputmode="decimal"
              style="width:64px;padding:8px;border:1px solid var(--border);border-radius:8px;text-align:right">
            <button class="btn-ap" onclick="guardarBienvenida()">Guardar</button>
          </div>
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:13px">
          <thead><tr style="border-bottom:1px solid var(--border)">
            <th style="text-align:left;padding:4px 6px">Jugador</th>
            <th style="text-align:left;padding:4px 6px">País</th>
            <th style="text-align:left;padding:4px 6px">Tipo</th>
            <th style="text-align:left;padding:4px 6px">Estado</th>
            <th style="text-align:left;padding:4px 6px">Vigente hasta</th>
            <th style="text-align:left;padding:4px 6px"></th></tr></thead>
          <tbody>${filas}</tbody>
        </table>
        <div id="pro_res" class="row" style="margin-top:8px;color:var(--muted)"></div>
      </div>`;
    const bv = j.bienvenida || {};
    const sel = document.getElementById('bvDias');
    if(sel){
      const d = String(parseInt(bv.pro_dias)||0);
      if([...sel.options].some(o=>o.value===d)) sel.value = d;
      document.getElementById('bvSaldo').value = bv.saldo_soles || '0';
      document.getElementById('bvSaldoUsd').value = bv.saldo_usd || '0';
      document.getElementById('bvSaldoBob').value = bv.saldo_bob || '0';
    }
  }catch(e){ document.getElementById('proPanel').innerHTML =
      '<div class="card">No se pudo cargar ⟦MARCA⟧ Pro.</div>'; }
}
async function guardarProPrecio(iso){
  const v = parseFloat((document.getElementById('proPrecio_'+iso).value||'0').replace(',','.'))||0;
  const r = await fetch('/admin/api/pro/precio',{method:'POST',headers:headers(),
    body:JSON.stringify({precio_soles:v, pais:iso})});
  if(r.status===401){ salir(); return; }
  if(r.ok){ await cargarPro(); toast('Precio Pro actualizado'); }
  else toast('No se pudo guardar');
}
async function renovarPro(){
  if(!await modalConfirmar('¿Renovar las membresías Pro vencidas?', 'Se cobra ahora de la billetera de cada jugador.', 'Renovar y cobrar')) return;
  const r = await fetch('/pagos/pro/renovar-vencidas',{method:'POST',headers:headers()});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  document.getElementById('pro_res').textContent =
    `Renovadas: ${j.renovadas||0} · sin saldo: ${j.sin_saldo||0}.`;
  await cargarPro();
}
async function guardarBienvenida(){
  const dias = parseInt(document.getElementById('bvDias').value)||0;
  const num = id => parseFloat((document.getElementById(id).value||'0').replace(',','.'))||0;
  const saldo = num('bvSaldo'), usd = num('bvSaldoUsd'), bob = num('bvSaldoBob');
  const r = await fetch('/admin/api/pro/bienvenida',{method:'POST',headers:headers(),
    body:JSON.stringify({pro_dias:dias, saldo_soles:saldo, saldo_usd:usd, saldo_bob:bob})});
  if(r.status===401){ salir(); return; }
  if(r.ok) toast((dias||saldo||usd||bob) ? `Bienvenida activa: ${dias} días de Pro + S/ ${saldo} · $ ${usd} · Bs ${bob}` : 'Bienvenida apagada');
  else toast('No se pudo guardar');
}
async function darCortesia(){
  const email = (document.getElementById('cortesiaEmail').value||'').trim().toLowerCase();
  const dias = parseInt(document.getElementById('cortesiaDias').value)||90;
  if(!email || !email.includes('@')){ toast('Pon el correo del dueño'); return; }
  const r = await fetch('/pagos/pro/cortesia',{method:'POST',headers:headers(),
    body:JSON.stringify({email, dias})});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({}));
  if(j.ok){ toast(`Pro de cortesía activado (${dias} días)`); await cargarPro(); }
  else toast('No se pudo activar: '+(j.error||'error'));
}
async function darRegaloSaldo(){
  const email = (document.getElementById('cortesiaEmail').value||'').trim().toLowerCase();
  const soles = parseFloat((document.getElementById('regaloSaldo').value||'0').replace(',','.'))||0;
  if(!email || !email.includes('@')){ toast('Pon el correo del dueño'); return; }
  if(soles<=0){ toast('Pon el monto del regalo'); return; }
  const r = await fetch('/pagos/regalo-saldo',{method:'POST',headers:headers(),
    body:JSON.stringify({email, soles})});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({}));
  if(j.ok) toast(`Saldo de regalo acreditado: S/ ${soles} (total S/ ${j.saldo_promo_soles})`);
  else toast('No se pudo regalar: '+(j.error||'error'));
}
async function revocarCortesia(email){
  if(!await modalConfirmar('¿Revocar el Pro de cortesía?', email+' pierde el acceso Pro al instante.', 'Revocar', {peligro:true})) return;
  const r = await fetch('/pagos/pro/cortesia',{method:'POST',headers:headers(),
    body:JSON.stringify({email, dias:0})});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({}));
  if(j.ok){ toast('Cortesía revocada'); await cargarPro(); }
  else toast('No se pudo revocar');
}

// --- Datos de la EMPRESA (web, legales, Libro de Reclamaciones) ----------------
// Razón social, RUC, dirección, WhatsApp POR PAÍS (las mismas claves que usa
// el APK), correo y horario que pinta TODO lo público (portada, pie, /legal/*,
// comprobantes). Se guardan en el snapshot de ESTE ambiente: QAS y PRD tienen
// cada uno los suyos.
let empresaCampos = [];
async function cargarEmpresa(){
  const box = document.getElementById('empresaPanel');
  if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/admin/api/empresa',{headers:headers()});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json();
    empresaCampos = j.campos||[];
    renderEmpresa(j.datos||{}, j.vista||{});
    cargarLogoMarca();
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
function renderEmpresa(d, v){
  const inp = 'style="display:block;width:100%;margin-top:4px;padding:10px 12px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:14px;font-weight:400"';
  const filas = empresaCampos.map(c=>`
    <label style="display:block;margin-top:12px;font-size:12.5px;font-weight:700">${tiPais(c.bandera)}${esc(c.etiqueta)}
      ${c.prefijo ? `<span style="display:flex;gap:8px;align-items:center;margin-top:4px">
          <span style="color:var(--muted);font-weight:700;font-size:14px;white-space:nowrap">+${esc(c.prefijo)}</span>
          <input id="emp_${c.clave}" value="${esc(d[c.clave]||'')}" inputmode="numeric" placeholder="número local" ${inp.replace('margin-top:4px;','')}></span>`
        : `<input id="emp_${c.clave}" value="${esc(d[c.clave]||'')}" ${c.clave.includes('correo')?'type="email"':''} ${inp}>`}
      <small style="display:block;color:var(--muted);font-weight:400;margin-top:3px">${esc(c.ayuda)}</small>
    </label>`).join('');
  document.getElementById('empresaPanel').innerHTML =
    `<div id="logoMarcaBox"></div><div class="card"><div class="top"><h3>Datos de la empresa</h3></div>
      <div class="row">Salen en la portada (Contacto, Términos, Privacidad), en el pie de
        TODAS las páginas web, en <code>/legal/*</code> y en el Libro de Reclamaciones.
        Culqi, INDECOPI y Play revisan que sean los reales. Los cambios se ven al instante,
        sin publicar código, y son de <b>este ambiente</b>. <b>WhatsApp por país:</b> el app
        propone al usuario el número de su país y la web lista todos los configurados
        (un país sin número no se muestra).</div>
      ${filas}
      <div class="actions">
        <button class="btn-ap" onclick="guardarEmpresa()">Guardar datos</button>
        <a class="btn-sec" href="/#contacto" target="_blank" rel="noopener" style="text-decoration:none">Ver en la web ↗</a>
      </div>
      <div class="row" style="margin-top:14px;padding-top:12px;border-top:1px solid var(--border)">
        <b>Así se ve hoy:</b><br>
        ${esc(v.razon_social)} · ${esc(v.doc_etiqueta||'RUC')} ${esc(v.ruc)}<br>
        ${esc(v.direccion)}<br>
        WhatsApp: ${(v.whatsapps||[]).length ? v.whatsapps.map(w=>`${tiPais(w.bandera)}<a href="${esc(urlSegura(w.url))}" target="_blank" rel="noopener">${esc(w.bonito)}</a> ${esc(w.pais)}`).join(' · ') : '<span style="color:var(--rojo)">ninguno configurado</span>'}<br>
        <a href="mailto:${esc(v.correo)}">${esc(v.correo||'—')}</a> · ${esc(v.horario)}<br>
        <span style="color:var(--muted)">Privacidad / eliminar cuenta: ${esc(v.correo_privacidad||v.correo||'—')}</span>
      </div></div>`;
}
async function cargarCorreos(){
  const box = document.getElementById('correosPanel');
  if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/admin/api/correos',{headers:headers()});
    if(r.status===401){ salir(); return; }
    const j = await r.json();
    const est = {enviado:'enviado', pendiente:'pendiente', fallo:'falló', sin_proveedor:'sin proveedor', vencido:'vencido'};
    const cuenta = Object.entries(j.cuenta||{}).map(([k,v])=>`<span class="liq-tag">${esc(est[k]||k)} · ${Number(v)}</span>`).join(' ');
    colaCorreos(j);
    const fila = m=>`<tr>
        <td>${fmtFecha(m.creado)}</td>
        <td>${esc(m.para||'')}<small>${esc(m.rol==='dueno'?'recibe':(m.rol==='cliente'?'pagó':m.rol||''))} · ${esc(m.tipo||'')}</small></td>
        <td>${esc(m.asunto||'')}${m.error?`<small style="color:var(--rojo)">${esc(m.error)}</small>`:''}</td>
        <td>${esc(est[m.estado]||m.estado||'')}${['fallo','sin_proveedor'].includes(m.estado)?` <button class="btn-sec" onclick="reintentarCorreo(${jsa(m.id)})">Reintentar</button>`:''}</td></tr>`;
    box.innerHTML = `<div class="card"><div class="top"><h3>Correos de pago</h3></div>
      <div class="row">Cada pago (reserva, matrícula y cuotas, marketplace y bonos, recarga, Pro, bodega, torneo, boleador)
        manda un <b>recibo</b> a quien pagó y un <b>aviso</b> a quien recibe (dueño de la cancha, academia, vendedor,
        organizador o boleador) con lo que le toca. App y web por igual.</div>
      <div class="row"><b>Proveedor:</b> ${j.proveedor?esc(j.proveedor):'<span style="color:var(--rojo)">ninguno — configura RESEND_API_KEY (o SMTP_HOST) en Railway</span>'}
        · <b>Remitente:</b> ${esc(j.remitente||'')} · <b>Responder a:</b> ${esc(j.responder_a||'—')}
        · <b>En espera:</b> ${j.en_espera||0}</div>
      <div class="row">${cuenta||'Aún no hay correos.'}</div>
      <div class="actions" style="align-items:center">
        <input id="correoPrueba" type="email" placeholder="tu@correo.com" style="padding:10px 12px;border:1px solid var(--border);border-radius:10px;font-family:inherit">
        <button class="btn-ap" onclick="probarCorreo()">Enviar correo de prueba</button>
        <button class="btn-sec" onclick="cargarCorreos()">Actualizar</button>
      </div>
      <div id="correosLista" style="margin-top:14px"></div>
    </div>`;
    const ultimos = j.ultimos||[];
    listaTorre('correos', {cont:document.getElementById('correosLista'), items:ultimos, unidad:['correo','correos'], porPagina:20, buscar:'Buscar por destinatario o asunto',
      texto:m=>[m.para, m.asunto, m.tipo, m.error].join(' '),
      filtros:[{id:'estado', etiqueta:'Todos los estados', opciones:opcionesDe(ultimos, m=>m.estado, est), pasa:(m,v)=>m.estado===v}],
      vacio:'', pintar:pag=>`<div class="tabla"><table><thead><tr><th>Fecha</th><th>Para</th><th>Asunto</th><th>Estado</th></tr></thead><tbody>${pag.map(fila).join('')}</tbody></table></div>`});
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
async function probarCorreo(){
  const para = (document.getElementById('correoPrueba')||{}).value||'';
  const r = await fetch('/admin/api/correos/prueba',{method:'POST',headers:headers(),body:JSON.stringify({para})});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({}));
  if(r.ok && j.ok) toast('Correo de prueba enviado ('+(j.proveedor||'')+')'); else toast(j.detail||'No se pudo enviar');
}
async function reintentarCorreo(id){
  const r = await fetch('/admin/api/correos/'+encodeURIComponent(id)+'/reintentar',{method:'POST',headers:headers()});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({}));
  if(r.ok) { toast('En cola de nuevo'); cargarCorreos(); } else toast(j.detail||'No se pudo');
}
// --- LOGO de la marca (configurable, 20-oct-2026) ------------------------------
// Un PNG/JPG cuadrado; el servidor lo centra en 512×512 y lo usa en la web, los
// correos, las piezas de redes y el app (que lo lee de /config/canal).
async function cargarLogoMarca(){
  const box = document.getElementById('logoMarcaBox');
  if(!box) return;
  try{
    const r = await fetch('/admin/api/marca/logo',{headers:headers()});
    if(!r.ok){ box.innerHTML=''; return; }
    renderLogoMarca(await r.json());
  }catch(e){ box.innerHTML=''; }
}
function renderLogoMarca(j){
  const box = document.getElementById('logoMarcaBox');
  if(!box) return;
  box.innerHTML = `<div class="card"><div class="top"><h3>⟦i:imagen⟧ Logo de la marca</h3></div>
    <div class="row">El isotipo (cuadrado) que sale en la cabecera y el ícono de la web, la vista previa de
      enlaces, los correos de pago, las piezas de Facebook y dentro del app. Sube un <b>PNG con fondo
      transparente</b> (o JPG) de al menos 512×512 px; se centra solo. Es de <b>este ambiente</b>.
      <br><small style="color:var(--muted)">El ícono del app en el celular y su pantalla de arranque van dentro del APK: para
      cambiarlos hay que generar un APK nuevo.</small></div>
    <div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin-top:10px">
      <div style="text-align:center"><img id="logoMarcaImg" src="${esc(j.url||'/marca/logo.png')}" alt=""
        style="width:96px;height:96px;object-fit:contain;border:1px solid var(--border);border-radius:22px;background:#fff;padding:6px">
        <div style="font-size:12px;color:var(--muted);margin-top:4px">${j.personalizado?'Logo propio':'Logo original'}</div></div>
      <div style="text-align:center"><div style="width:44px;height:44px;border-radius:12px;overflow:hidden;border:1px solid var(--border);margin:auto">
        <img src="${esc(j.url||'/marca/logo.png')}" alt="" style="width:100%;height:100%;object-fit:contain;background:#fff"></div>
        <div style="font-size:12px;color:var(--muted);margin-top:4px">Pequeño</div></div>
      <div style="display:flex;align-items:center;gap:8px;padding:10px 14px;border:1px solid var(--border);border-radius:14px;background:#fff">
        <img src="${esc(j.url||'/marca/logo.png')}" alt="" style="width:30px;height:30px;object-fit:contain">
        <b style="font-size:19px">${esc(j.nombre||'')}</b></div>
    </div>
    <div class="actions">
      <label class="btn-ap" style="cursor:pointer">Subir logo nuevo<input type="file" accept="image/png,image/jpeg,image/webp" style="display:none" onchange="subirLogoMarca(this)"></label>
      ${j.personalizado?'<button class="btn-sec" onclick="quitarLogoMarca()">Volver al logo original</button>':''}
      <span id="logoMarcaMsg" style="font-size:13px;color:var(--muted)"></span>
    </div></div>`;
}
async function subirLogoMarca(inp){
  const f = inp.files && inp.files[0]; inp.value='';
  if(!f) return;
  const msg = document.getElementById('logoMarcaMsg');
  if(f.size > 5*1024*1024){ msg.textContent='La imagen pesa más de 5 MB.'; return; }
  msg.textContent='Subiendo…';
  const dataUrl = await new Promise((ok,mal)=>{ const fr=new FileReader(); fr.onload=()=>ok(fr.result); fr.onerror=mal; fr.readAsDataURL(f); });
  try{
    const r = await fetch('/admin/api/marca/logo',{method:'POST',headers:{...headers(),'Content-Type':'application/json'},body:JSON.stringify({imagen:dataUrl})});
    const j = await r.json().catch(()=>({}));
    if(!r.ok){ msg.textContent = j.detail || 'No se pudo guardar.'; return; }
    toast('Logo actualizado'); cargarLogoMarca();
  }catch(e){ msg.textContent='Error de red.'; }
}
async function quitarLogoMarca(){
  if(!await modalConfirmar('¿Volver al logo original?', 'Se quita el logo que subiste en la web, los correos y el app.', 'Volver al original', {peligro:true})) return;
  const r = await fetch('/admin/api/marca/logo/quitar',{method:'POST',headers:headers()});
  if(r.ok){ toast('Volviste al logo original'); cargarLogoMarca(); } else toast('No se pudo');
}
async function guardarEmpresa(){
  const datos = {};
  for(const c of empresaCampos){ datos[c.clave] = document.getElementById('emp_'+c.clave).value||''; }
  const r = await fetch('/admin/api/empresa',{method:'POST',headers:headers(),body:JSON.stringify({datos})});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({}));
  if(r.ok && j.ok){ renderEmpresa(j.datos||{}, j.vista||{}); toast('Datos de la empresa guardados'); }
  else toast(j.detail || 'No se pudo guardar');
}
// ── Servicios extra: catálogo global + sugerencias de dueños ──
let servCat = {servicios:[], tipos:{}, ambitos:{}, sugerencias:[]};
async function cargarServicios(){
  const box = document.getElementById('serviciosPanel'); if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/admin/api/servicios-extra',{headers:headers()});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    servCat = await r.json(); renderServicios();
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
function renderServicios(){
  const inp = 'style="padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:13.5px"';
  const selTipo = (v,id)=>`<select id="${id}" ${inp}>${Object.entries(servCat.tipos).map(([k,n])=>`<option value="${k}"${k===v?' selected':''}>${esc(n)}</option>`).join('')}</select>`;
  const selAmb = (v,id)=>`<select id="${id}" ${inp}>${Object.entries(servCat.ambitos).map(([k,n])=>`<option value="${k}"${k===v?' selected':''}>${esc(n)}</option>`).join('')}</select>`;
  const filas = (servCat.servicios||[]).map(s=>`
    <tr style="${s.activo?'':'opacity:.55'}">
      <td style="font-size:20px">${esc(s.emoji||'')}</td>
      <td><b>${esc(s.nombre)}</b><br><code style="font-size:11px;color:var(--muted)">${esc(s.clave)}</code></td>
      <td>${selTipo(s.tipo,'st_'+s.clave)}</td>
      <td>${selAmb(s.ambito,'sa_'+s.clave)}</td>
      <td><input id="sn_${s.clave}" value="${esc(s.nombre)}" style="width:100%;min-width:160px;padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:13.5px"></td>
      <td style="white-space:nowrap">
        <button class="btn-sec" title="Guardar cambios" onclick="guardarServicio(${jsa(s.clave)})">⟦i:guardar⟧</button>
        <button class="btn-sec" title="${s.activo?'Ocultar a dueños nuevos':'Volver a ofrecer'}" onclick="activarServicio(${jsa(s.clave)},${s.activo?'false':'true'})">${s.activo?'⟦i:pausa⟧':'⟦i:play⟧'}</button>
      </td>
    </tr>`).join('');
  const pend = (servCat.sugerencias||[]).filter(x=>x.estado==='pendiente');
  const sug = pend.length ? pend.map(x=>`
    <div class="row" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;border:1px solid #9A4F08;background:#FFF4E5;border-radius:12px;padding:10px 12px;margin-top:8px">
      <div style="flex:1;min-width:220px"><b>${esc(x.texto)}</b><br><small style="color:var(--muted)">${esc(x.email)}${x.local?' · '+esc(x.local):''} · ${new Date((x.creado_en||0)*1000).toLocaleString(IDIOMA)}</small></div>
      <button class="btn-ap" onclick="usarSugerencia(${jsa(x.id)},${jsa(x.texto)})">⟦i:mas⟧ Agregar al catálogo</button>
      <button class="btn-sec" onclick="atenderSugerencia(${jsa(x.id)},'descartada')">Descartar</button>
    </div>`).join('') : '<div class="row" style="color:var(--muted)">Sin sugerencias pendientes.</div>';
  document.getElementById('serviciosPanel').innerHTML =
    `<div class="card"><div class="top"><h3>Servicios extra (catálogo global)</h3></div>
      <div class="row">Add-ons de pago que el jugador suma a su reserva. El catálogo es ÚNICO para los 3 países
        y lo ve el app y la web al instante (sin publicar código). El dueño solo elige de esta lista y pone su precio:
        <b>Del local</b> (piscina, sauna, entrada general…) se aplica a todas las canchas del local;
        <b>De la cancha</b> (árbitro, petos…) solo a esa cancha. <b>Cobro:</b> por reserva, por persona (el jugador
        elige cuántas) o por turno (× turnos reservados). Desactivar oculta el servicio a dueños nuevos; lo ya
        configurado sigue vigente.</div>
      <div style="overflow:auto;margin-top:10px"><table style="width:100%;border-collapse:collapse;font-size:13.5px">
        <thead><tr style="text-align:left;color:var(--muted);font-size:12px"><th></th><th>Servicio</th><th>Cobro</th><th>Ámbito</th><th>Nombre visible</th><th></th></tr></thead>
        <tbody>${filas}</tbody></table></div>
      <div class="row" style="margin-top:16px;padding-top:12px;border-top:1px solid var(--border)"><b>⟦i:mas⟧ Nuevo servicio</b>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:8px;margin-top:8px;align-items:center">
          <input id="ns_emoji" placeholder="🏊" maxlength="4" ${inp}>
          <input id="ns_nombre" placeholder="Nombre visible (ej. Piscina)" ${inp}>
          <input id="ns_clave" placeholder="clave (ej. piscina)" ${inp}>
          ${selTipo('reserva','ns_tipo')}${selAmb('local','ns_ambito')}
          <button class="btn-ap" onclick="nuevoServicio()">Agregar</button>
        </div></div>
      <div class="row" style="margin-top:16px;padding-top:12px;border-top:1px solid var(--border)"><b>⟦i:foco⟧ Sugerencias de dueños</b> <small style="color:var(--muted)">("mi local ofrece X y no está en la lista", desde Editar cancha en la web)</small>${sug}</div>
    </div>`;
}
async function postServicio(body){
  const r = await fetch('/admin/api/servicios-extra',{method:'POST',headers:headers(),body:JSON.stringify(body)});
  if(r.status===401){ salir(); return false; }
  const j = await r.json().catch(()=>({}));
  if(r.ok && j.ok){ servCat = j; renderServicios(); toast('Catálogo guardado'); return true; }
  toast(j.detail || 'No se pudo guardar'); return false;
}
function guardarServicio(clave){
  const s = (servCat.servicios||[]).find(x=>x.clave===clave); if(!s) return;
  postServicio({...s, nombre: document.getElementById('sn_'+clave).value, tipo: document.getElementById('st_'+clave).value, ambito: document.getElementById('sa_'+clave).value, nuevo:false});
}
function nuevoServicio(){
  const nombre = document.getElementById('ns_nombre').value.trim();
  let clave = document.getElementById('ns_clave').value.trim().toLowerCase();
  if(!clave) clave = nombre.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[^a-z0-9]+/g,'_').replace(/^_+|_+$/g,'').slice(0,40);
  postServicio({clave, nombre, emoji: document.getElementById('ns_emoji').value.trim(), tipo: document.getElementById('ns_tipo').value, ambito: document.getElementById('ns_ambito').value, activo:true, nuevo:true});
}
async function activarServicio(clave, activo){
  const r = await fetch('/admin/api/servicios-extra/'+encodeURIComponent(clave)+'/activo',{method:'POST',headers:headers(),body:JSON.stringify({activo})});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({})); if(r.ok && j.ok){ servCat = j; renderServicios(); } else toast(j.detail||'No se pudo');
}
async function atenderSugerencia(id, estado){
  const r = await fetch('/admin/api/servicios-extra/sugerencias/'+encodeURIComponent(id),{method:'POST',headers:headers(),body:JSON.stringify({estado})});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({})); if(r.ok && j.ok){ servCat = j; renderServicios(); } else toast(j.detail||'No se pudo');
}
function usarSugerencia(id, texto){
  document.getElementById('ns_nombre').value = texto; document.getElementById('ns_clave').value = '';
  document.getElementById('ns_nombre').scrollIntoView({behavior:'smooth', block:'center'}); document.getElementById('ns_nombre').focus();
  atenderSugerencia(id, 'atendida');
}
// ── Publicar en Facebook (página de ⟦MARCA⟧): fotos reales + plantilla + vista previa ──
let redes = {facebook:{}, locales:[], plantillas:{}, historial:[], ia:{}}, redesSel = {fotos:[], cancha:'', plantilla:'ia', formato:'cuadrado', img:'', tono:'cercano', enfoque:'auto', ia:null, evitar:[], redactando:false};
const ENFOQUE_NOMBRE = {auto:'Que varíe solo', beneficio:'Beneficio de reservar', local:'El local protagonista', comunidad:'Comunidad / armar partido', tip:'Tip deportivo', finde:'Plan de fin de semana', promo:'Precio / promo', duenos:'Para dueños de cancha', academia:'Para padres (academias)', humor:'Humor ligero', historia:'La historia de ⟦MARCA⟧'};
async function cargarRedes(){
  const box = document.getElementById('redesPanel'); if(!box) return;
  box.innerHTML = '<div class="card"><div class="rd-cargando"><span class="rd-spin"></span> Cargando locales, fotos y estado de la página…</div></div>';
  try{
    const r = await fetch('/admin/api/redes/pichangol',{headers:headers()});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    redes = await r.json(); renderRedes();
    if(!redesSel.cancha && redes.locales.length) redesSel.cancha = redes.locales[0].canchas[0].id;
    aplicarPlantilla(); cargarAgente(); cargarBiblioteca(); cargarMusica();
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
// ── Estado de la interfaz del pane (pestaña, paso del asistente, tipo y fuente del contenido). Se recuerda en el navegador.
let redesUI = {tab:'publicar', paso:1, tipo:'foto', fuente:'biblioteca', fuenteVideo:'biblioteca'};
try{ Object.assign(redesUI, JSON.parse(localStorage.getItem('pichangol_redes_ui')||'{}'), {paso:1}); }catch(e){}
function rdUI(k, v){ redesUI[k]=v; try{ localStorage.setItem('pichangol_redes_ui', JSON.stringify({tab:redesUI.tab, tipo:redesUI.tipo, fuente:redesUI.fuente, fuenteVideo:redesUI.fuenteVideo})); }catch(e){} renderRedes(); }
function rdPaso(n){ redesUI.paso = n; renderRedes(); const el=document.querySelector('.rd-paso[data-paso="'+n+'"]'); if(el && el.getBoundingClientRect().top < 0) el.scrollIntoView({block:'start', behavior:'smooth'}); }
async function rdTipo(t){
  if(t==='foto' && redesSel.video){ if(!await modalConfirmar('¿Cambiar a fotos?', 'Se descarta el video elegido.', 'Cambiar a fotos')) return; quitarVideoRedes(); }
  rdUI('tipo', t);
}
function bibMsg(h){ document.querySelectorAll('.rd-bib-msg').forEach(m=>{ m.innerHTML = h; }); }
function renderRedes(){
  const fb = redes.facebook || {};
  const g = id => (document.getElementById(id)||{}).value; const prev = {t:g('rd_titulo'), s:g('rd_sub'), x:g('rd_texto'), e:g('rd_etq'), p:g('rd_pie'), f:g('rd_formato'), tema:g('rd_tema')};
  const inp = 'style="display:block;width:100%;margin-top:4px;padding:10px 12px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:14px"';
  const esVideo = !!redesSel.video, vd = redesSel.video || {};
  if(esVideo) redesUI.tipo = 'video';
  const tipo = redesUI.tipo === 'video' ? 'video' : 'foto';
  const listoPub = esVideo ? (vd.estado==='listo' && !!vd.id) : !!redesSel.img;
  const mb = b => b < 1048576 ? Math.max(1, Math.round(b/1024))+' KB' : (b/1048576).toFixed(b>=104857600?0:1)+' MB';
  // ── Facebook: tipo de token (de PÁGINA = lo correcto; de USUARIO la torre saca sola el de página) y permisos.
  const faltaPublicar = (fb.faltan||[]).includes('pages_manage_posts');
  const tokenInfo = !fb.configurado || !fb.nombre ? '' :
    (fb.advertencia && (faltaPublicar || !fb.token_tipo || (fb.advertencia.indexOf('no entregó')>=0))
      ? `<div style="margin-top:6px;padding:8px 10px;border-radius:10px;background:#FEF0ED;color:var(--rojo);font-weight:600">⟦i:alerta⟧ ${esc(fb.advertencia)} <small>(ver "Cómo conectar la página", paso 2)</small></div>`
      : fb.advertencia ? `<div style="margin-top:6px;padding:8px 10px;border-radius:10px;background:#FFF4E5;color:#9A4F08">⟦i:info⟧ ${esc(fb.advertencia)}</div>`
      : fb.token_tipo==='pagina' ? `<small style="color:var(--muted);margin-left:8px">token de página ✓${(fb.faltan||[]).length?' · sin '+esc(fb.faltan.join(', ')):''}</small>` : '');
  const vence = fb.vence ? `vence el ${new Date(fb.vence*1000).toLocaleDateString(IDIOMA,{day:'2-digit',month:'short',year:'numeric'})}` : (fb.nombre ? 'no vence' : '');
  const origen = fb.origen==='torre' ? 'token guardado en la torre' : fb.origen==='railway' ? 'token de Railway' : '';
  const tokenCaja = `<details style="margin-top:8px" ${fb.configurado && !fb.nombre ? 'open' : ''}><summary style="cursor:pointer;font-weight:700;font-size:12.5px">⟦i:llave⟧ Token de Facebook ${fb.nombre?`<small style="color:var(--muted);font-weight:400">· ${esc(origen)}${vence?' · '+vence:''}</small>`:''}</summary>
      <div style="margin-top:6px;padding:10px 12px;border:1px solid var(--border);border-radius:10px;background:#F6F8FC">
        <small style="color:var(--muted)">Pega aquí un token nuevo del <b>Explorador de la API Graph</b> (de página o de usuario, con <code>pages_manage_posts</code>, <code>pages_read_engagement</code> y <code>pages_show_list</code>). La torre lo extiende, obtiene el token de la PÁGINA (que no vence) y lo guarda cifrado; ya no hace falta tocar Railway. El token nunca se muestra de vuelta.</small>
        <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap"><input id="rd_token" type="password" placeholder="EAAB…" autocomplete="off" style="flex:1;min-width:260px;padding:9px 12px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:13px">
          <button type="button" class="btn-ap" id="rd_token_btn" onclick="guardarTokenRedes()">Guardar y verificar</button>
          ${fb.guardado?'<button type="button" class="btn-sec" onclick="olvidarTokenRedes()">Olvidar el guardado</button>':''}</div>
        <div id="rd_token_msg" style="margin-top:6px;font-size:12.5px"></div>
      </div></details>`;
  const estadoFb = fb.configurado
    ? (fb.nombre ? `<span style="color:var(--green);font-weight:700">● Conectado a la página <b>${esc(fb.nombre)}</b></span> ${fb.link?`<a href="${esc(fb.link)}" target="_blank" rel="noopener">abrir ↗</a>`:''}${tokenInfo}`
                 : `<span style="color:var(--rojo);font-weight:700">● Credenciales configuradas pero Facebook respondió: ${esc(fb.error||'error')}</span>${/expired|190|venci/i.test(fb.error||'')?'<div style="margin-top:4px;color:var(--rojo)">El token venció (los de usuario sin extender duran 1-2 h). Pega uno nuevo abajo: la torre lo convierte en uno de página que no vence.</div>':''}`)
    : `<span style="color:var(--muted);font-weight:700">○ Sin credenciales de Facebook</span>: la torre compone y descarga la pieza; para publicar directo, pon <code>FB_PAGE_ID</code> en Railway y pega el token abajo (o <code>FB_PAGE_TOKEN</code> en Railway).`;
  const fbPill = !fb.configurado ? `<span class="rd-pill off" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">○ Facebook sin conectar</span>`
    : !fb.nombre ? `<span class="rd-pill bad" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">⟦i:alerta⟧ Facebook: ${esc((fb.error||'error').slice(0,60))}</span>`
    : (faltaPublicar || !fb.token_tipo) ? `<span class="rd-pill warn" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">⟦i:alerta⟧ Página ${esc(fb.nombre)} · revisar permisos</span>`
    : `<span class="rd-pill ok" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">● Página ${esc(fb.nombre)}</span>`;
  const bibPill = !bib ? '' : bib.conectado ? `<span class="rd-pill ok" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">● Google Fotos · ${bib.fotos||0} fotos · ${bib.videos||0} videos</span>` : `<span class="rd-pill off" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">○ Google Fotos sin conectar</span>`;
  const musPill = !mus ? '' : mus.conectado ? `<span class="rd-pill ok" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">● Mi música · ${mus.pistas||0} pistas</span>` : `<span class="rd-pill off" onclick="rdUI('tab','conexiones')" title="Ir a Conexiones">○ Mi música sin conectar</span>`;

  // ── PASO 1 · Contenido ───────────────────────────────────────────────────
  const locales = (redes.locales||[]).map(l=>`<option value="${esc(l.canchas[0].id)}"${redesSel.cancha===l.canchas[0].id?' selected':''}>${esc(l.local)}${l.zona?' · '+esc(l.zona):''} (${l.fotos.length} fotos)</option>`).join('');
  const loc = (redes.locales||[]).find(l=>l.canchas.some(c=>c.id===redesSel.cancha));
  const fotosLocal = loc ? loc.fotos.map(u=>`<label style="position:relative;cursor:pointer"><img src="${esc(u)}" style="width:118px;height:118px;object-fit:cover;border-radius:12px;border:3px solid ${redesSel.fotos.includes(u)?'var(--green)':'transparent'};display:block"><input type="checkbox" ${redesSel.fotos.includes(u)?'checked':''} onchange="toggleFotoRedes(${jsa(u)},this.checked)" style="position:absolute;top:8px;left:8px;width:18px;height:18px"></label>`).join('') : '<small style="color:var(--muted)">Elige un local arriba. Si este ambiente no tiene locales con fotos, usa Google Fotos o tu computadora.</small>';
  const fuenteBtn = (k, txt) => `<button type="button" class="rd-sub${redesUI.fuente===k?' on':''}" onclick="rdUI('fuente','${k}')">${txt}</button>`;
  const fuenteFoto = redesUI.fuente==='local'
    ? `<select id="rd_local" ${inp} onchange="cambiarLocalRedes(this.value)"><option value="">— elige un local —</option>${locales}</select>
       <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px" id="rd_fotos">${fotosLocal}</div>
       <small style="display:block;margin-top:6px;color:var(--muted)">Fotos reales que subió el dueño de cada local (bucket de canchas).</small>`
    : redesUI.fuente==='pc'
    ? `<label class="btn-sec" for="rd_subir" style="cursor:pointer">⟦i:camara⟧ Elegir fotos de mi computadora</label><input type="file" id="rd_subir" accept="image/*" multiple hidden onchange="subirFotosRedes(this)">
       <small style="display:block;margin-top:6px;color:var(--muted)">Se comprimen en tu navegador (1600 px) y entran directo al collage. No se guardan en la biblioteca.</small>`
    : `<div id="rd_biblioteca"></div>`;
  const elegidas = redesSel.fotos.length ? `<div style="margin-top:12px;padding:10px 12px;border-radius:12px;background:#F3F5FF"><small style="font-weight:700">Elegidas para esta publicación · ${redesSel.fotos.length}/${redes.max_fotos||4}</small>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">${redesSel.fotos.map(u=>`<span style="position:relative;display:inline-block"><img src="${esc(u)}" style="width:72px;height:72px;object-fit:cover;border-radius:10px;display:block"><button type="button" title="Quitar" onclick="toggleFotoRedes(${jsa(u)},false)" style="position:absolute;top:-6px;right:-6px;width:22px;height:22px;border-radius:50%;border:0;background:#1B2140;color:#fff;font-weight:700;cursor:pointer;line-height:1">✕</button></span>`).join('')}</div>
      <small style="color:var(--muted)">1 foto = imagen completa · 2 a 4 = collage. La primera es la principal.</small>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px;padding-top:8px;border-top:1px solid #E5E9F5"><button type="button" class="btn-sec" onclick="fotosAVideo()" ${fvOcupado?'disabled':''}>${fvOcupado?'<span class="rd-spin chico"></span> Armando el video…':'⟦i:video⟧ Convertir estas fotos en un video con movimiento'}</button>
        <select id="rd_fv_formato" style="padding:6px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:12.5px"><option value="vertical">Vertical 9:16 · Reels</option><option value="cuadrado">Cuadrado 1:1</option></select>
        <select id="rd_fv_seg" style="padding:6px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:12.5px"><option value="2">2 s por foto</option><option value="2.8" selected>3 s por foto</option><option value="4">4 s por foto</option></select>
        <small style="color:var(--muted)">Zoom y paneo lentos con fundidos (estilo CapCut); luego le pones intro, rótulo, cierre y música en el paso 2.</small></div></div>` : '';
  const fuenteVBtn = (k, txt) => `<button type="button" class="rd-sub${redesUI.fuenteVideo===k?' on':''}" onclick="rdUI('fuenteVideo','${k}')">${txt}</button>`;
  const videoEstado = !esVideo ? '' : `<div style="margin-top:10px;padding:10px 12px;border-radius:12px;background:#F3F5FF;display:flex;gap:10px;align-items:center;flex-wrap:wrap"><b>⟦i:video⟧ ${esc(vd.nombre||'video')}</b><small style="color:var(--muted)">${mb(vd.bytes||0)}${vd.dur?' · '+Math.round(vd.dur)+' s':''}</small>
        <span id="rd_video_estado" style="flex:1;min-width:160px">${vd.estado==='subiendo'?'<span class="rd-spin chico"></span> Subiendo a la torre… <b id="rd_video_pct">'+(vd.pct||0)+'%</b>':vd.estado==='listo'?'<span style="color:var(--green);font-weight:700">✓ Video listo</span>':'<span style="color:var(--rojo)">'+esc(vd.error||'No se pudo subir')+'</span>'}</span>
        <button type="button" class="btn-sec" onclick="quitarVideoRedes()">✕ Quitar video</button>
        <div style="flex-basis:100%;height:6px;border-radius:3px;background:#E5E9F5;overflow:hidden;${vd.estado==='subiendo'?'':'display:none'}"><div id="rd_video_prog" style="height:100%;width:${vd.pct||0}%;background:var(--green);transition:width .2s"></div></div></div>`;
  const fuenteVideo = esVideo ? videoEstado
    : redesUI.fuenteVideo==='pc'
    ? `<label class="btn-sec" for="rd_video" style="cursor:pointer">⟦i:video⟧ Elegir un video de mi computadora</label><input type="file" id="rd_video" accept="video/mp4,video/quicktime,video/x-m4v,video/webm,video/*" hidden onchange="subirVideoRedes(this)"><small style="display:block;margin-top:6px;color:var(--muted)">MP4 o MOV · hasta ${redes.video_max_mb||300} MB. Sube a la torre con barra de progreso.</small>`
    : `<div id="rd_biblioteca_videos"></div>`;
  const paso1 = `<div class="rd-tiles">
      <button type="button" class="rd-tile${tipo==='foto'?' on':''}" onclick="rdTipo('foto')"><b>⟦i:camara⟧ Fotos</b><small>Una imagen o collage de hasta ${redes.max_fotos||4} fotos con el logo, un título y el pie ⟦MARCA_DOMINIO⟧.</small></button>
      <button type="button" class="rd-tile${tipo==='video'?' on':''}" onclick="rdTipo('video')"><b>⟦i:video⟧ Video</b><small>Un clip pulido con intro, marca de agua, cierre, subtítulos y música original.</small></button></div>
    ${tipo==='foto' ? `<div class="rd-subs"><small style="align-self:center;color:var(--muted);font-weight:700;margin-right:4px">De dónde</small>${fuenteBtn('biblioteca','⟦i:camara⟧ Google Fotos'+(bib?' ('+(bib.fotos||0)+')':''))}${fuenteBtn('local','⟦i:cancha⟧ Fotos de un local')}${fuenteBtn('pc','⟦i:computadora⟧ Mi computadora')}</div>${fuenteFoto}${elegidas}`
                    : (esVideo ? videoEstado : `<div class="rd-subs"><small style="align-self:center;color:var(--muted);font-weight:700;margin-right:4px">De dónde</small>${fuenteVBtn('biblioteca','⟦i:camara⟧ Google Fotos'+(bib?' ('+(bib.videos||0)+')':''))}${fuenteVBtn('pc','⟦i:computadora⟧ Mi computadora')}</div>${fuenteVideo}`)}
    <div class="rd-next"><button type="button" class="btn-ap" onclick="rdPaso(2)" ${(tipo==='foto'?redesSel.fotos.length:(esVideo&&vd.estado==='listo'))?'':'disabled'}>Siguiente: Estilo →</button></div>`;
  const res1 = tipo==='foto' ? (redesSel.fotos.length ? `${redesSel.fotos.length} foto(s) elegida(s)` : 'Elige fotos o un video') : (esVideo ? `Video: ${esc(vd.nombre||'')} · ${mb(vd.bytes||0)}${vd.estado==='subiendo'?' · subiendo '+(vd.pct||0)+'%':''}` : 'Elige un video');
  const ok1 = tipo==='foto' ? !!redesSel.fotos.length : (esVideo && vd.estado==='listo');

  // ── PASO 2 · Estilo ──────────────────────────────────────────────────────
  const estiloFoto = `<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">
        <label style="font-size:12.5px;font-weight:700">Formato<select id="rd_formato" ${inp} onchange="redesSel.formato=this.value"><option value="cuadrado">Cuadrado 1080×1080 (feed)</option><option value="horizontal">Horizontal 1200×630</option><option value="historia">Historia 1080×1920</option></select></label>
        <label style="font-size:12.5px;font-weight:700">Etiqueta<input id="rd_etq" ${inp} maxlength="16" placeholder="Nuevo"></label>
        <label style="font-size:12.5px;font-weight:700">Pie<input id="rd_pie" ${inp} value="⟦MARCA_DOMINIO⟧" maxlength="40"></label></div>
      <small style="display:block;margin-top:8px;color:var(--muted)">La etiqueta es la pastilla naranja arriba a la derecha (Tip, Nuevo, Promo…); el pie es la pastilla blanca de abajo. El título y el subtítulo que van sobre la imagen se escriben en el paso 3.</small>`;
  const estiloVideo = !esVideo ? '<small style="color:var(--muted)">Primero elige un video en el paso 1.</small>'
    : vd.estado!=='listo' ? '<small style="color:var(--muted)"><span class="rd-spin chico"></span> Espera a que el video termine de subir.</small>'
    : `<small style="display:block;color:var(--muted);margin-bottom:4px">Opcional: si no generas la versión pulida, se publica el video tal cual.</small>${pulidoHtml(vd)}`;
  const paso2 = `<div style="${tipo==='foto'?'':'display:none'}">${estiloFoto}</div><div style="${tipo==='video'?'':'display:none'}">${estiloVideo}</div>
    <div class="rd-next"><button type="button" class="btn-sec" onclick="rdPaso(1)">← Contenido</button><span style="flex:1"></span><button type="button" class="btn-ap" onclick="rdPaso(3)">Siguiente: Texto →</button></div>`;
  const pl = vd.pulido || {}, po = pl.opciones || {};
  const MUS = {auto:'música automática', fondo:'música de fondo', protagonista:'música protagonista', no:'sin música'};
  const res2 = tipo==='foto' ? `${{cuadrado:'Cuadrado 1080×1080',horizontal:'Horizontal 1200×630',historia:'Historia 1080×1920'}[prev.f||redesSel.formato]||'Cuadrado'}${prev.e?' · etiqueta "'+esc(prev.e)+'"':''}`
    : !esVideo ? '—' : (pl.estado==='listo' && pl.url ? `${pl.usar?'Versión pulida':'Original'} · ${po.formato||'vertical'} · ${MUS[po.musica_modo||'auto']}${po.musica_pista&&mus?' · '+esc(po.musica_pista==='cualquiera'?'cualquiera':po.musica_pista.startsWith('carpeta:')?po.musica_pista.slice(8):(((mus.items||[]).find(t=>t.id===po.musica_pista)||{}).nombre||''))+(po.musica_desde!==''&&po.musica_desde!=null&&Number(po.musica_desde)>0?' desde '+po.musica_desde+' s':''):''}` : (pl.estado==='transcribiendo'||pl.estado==='renderizando') ? 'Puliendo… '+(pl.progreso||0)+'%' : 'Sin pulir (se publica el original)');
  const ok2 = redesUI.paso > 2;

  // ── PASO 3 · Texto ───────────────────────────────────────────────────────
  const ia = redes.ia || {};
  const plantillas = [`<button class="btn-sec" style="${redesSel.plantilla==='ia'?'border-color:var(--green);background:#F3F5FF;font-weight:700':''}" onclick="redesSel.plantilla='ia';aplicarPlantilla()">⟦i:destello⟧ Redactar con IA</button>`]
    .concat(Object.entries(redes.plantillas||{}).map(([k,v])=>`<button class="btn-sec" style="${redesSel.plantilla===k?'border-color:var(--green);background:#F3F5FF':''}" onclick="redesSel.plantilla='${k}';aplicarPlantilla()">${esc(v.nombre)}</button>`)).join(' ');
  const tonos = (ia.tonos||['cercano','divertido','informativo','motivador']).map(t=>`<button type="button" class="btn-sec" style="padding:5px 10px;font-size:12.5px;${redesSel.tono===t?'border-color:var(--green);background:#F3F5FF;font-weight:700':''}" onclick="redesSel.tono='${t}';redactarRedes()">${t.charAt(0).toUpperCase()+t.slice(1)}</button>`).join(' ');
  const enfoques = Object.keys(ia.enfoques||ENFOQUE_NOMBRE).map(k=>`<option value="${k}"${redesSel.enfoque===k?' selected':''}>${esc(ENFOQUE_NOMBRE[k]||k)}</option>`).join('');
  const iaEstado = redesSel.redactando ? '<span class="rd-spin chico"></span> Redactando…'
    : redesSel.ia ? `<span style="color:var(--green);font-weight:700">⟦i:destello⟧ ${redesSel.ia.fuente==='ia'?'Redactado con IA':'Variante del banco (sin IA)'}</span> · enfoque: <b>${esc(ENFOQUE_NAME(redesSel.ia.enfoque))}</b>` : '';
  const iaHtml = redesSel.plantilla!=='ia' ? '' : `
          <div style="margin-top:10px;padding:12px 14px;border:1px solid var(--border);border-radius:12px;background:#F6F8FC">
            <div style="display:flex;gap:14px;flex-wrap:wrap;align-items:center">
              <div><small style="font-weight:700;color:var(--muted)">Tono</small><div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px">${tonos}</div></div>
              <label style="font-size:12.5px;font-weight:700;min-width:220px;flex:1">Enfoque<select id="rd_enfoque" ${inp} onchange="redesSel.enfoque=this.value;redactarRedes()">${enfoques}</select></label>
            </div>
            <label style="display:block;margin-top:8px;font-size:12.5px;font-weight:700">Algo que quieras que mencione (opcional)<input id="rd_tema" ${inp} maxlength="200" placeholder="p. ej. este sábado hay torneo relámpago · nueva iluminación LED · feriado largo"></label>
            <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px">
              <button type="button" class="btn-sec" id="rd_otra" onclick="redactarRedes(true)" ${redesSel.redactando?'disabled':''}>⟦i:refrescar⟧ Otra versión</button>
              <span id="rd_ia_estado" style="font-size:12.5px;color:var(--muted)">${iaEstado}</span>
              ${ia.disponible===false?'<small style="color:#9A4F08">Sin ANTHROPIC_API_KEY en este ambiente: se usa el banco de variantes.</small>':''}
            </div>
            <small style="display:block;margin-top:6px;color:var(--muted)">La IA cambia el ángulo en cada pieza y evita repetir los ganchos de lo ya publicado. Edita lo que quieras antes de publicar.</small>
          </div>`;
  const paso3 = `<small style="font-weight:700;color:var(--muted)">¿Quién escribe?</small><div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px">${plantillas}</div>${iaHtml}
    <label style="display:block;margin-top:12px;font-size:12.5px;font-weight:700">${esVideo?'Título del video (va en el rótulo y el cierre; opcional)':'Título sobre la imagen'}<input id="rd_titulo" ${inp} maxlength="60" ${redesSel.redactando?'disabled placeholder="Redactando con IA…"':''}></label>
    <label style="display:${esVideo?'none':'block'};margin-top:8px;font-size:12.5px;font-weight:700">Subtítulo sobre la imagen<input id="rd_sub" ${inp} maxlength="90"></label>
    <label style="display:block;margin-top:12px;font-size:12.5px;font-weight:700">Texto de la publicación (lo que se lee en Facebook)<textarea id="rd_texto" rows="7" ${inp} ${redesSel.redactando?'disabled placeholder="Redactando con IA…"':''}></textarea></label>
    <div class="rd-next"><button type="button" class="btn-sec" onclick="rdPaso(2)">← Estilo</button><span style="flex:1"></span><button type="button" class="btn-ap" onclick="rdPaso(4)">Siguiente: Revisar y publicar →</button></div>`;
  const res3 = redesSel.redactando ? 'Redactando con IA…' : [prev.t ? `"${esc(prev.t)}"` : '', redesSel.plantilla==='ia' ? (redesSel.ia ? `IA · ${esc(ENFOQUE_NAME(redesSel.ia.enfoque))}` : 'IA') : 'plantilla ' + esc(((redes.plantillas||{})[redesSel.plantilla]||{}).nombre||redesSel.plantilla)].filter(Boolean).join(' · ');
  const ok3 = !!prev.t || !!prev.x;

  // ── PASO 4 · Revisar y publicar ──────────────────────────────────────────
  const paso4 = `<div style="font-size:13px;color:var(--muted);margin-bottom:8px">${esVideo ? 'Revisa el video en la vista previa (la versión pulida si la generaste) y el texto del paso 3.' : 'La vista previa de la derecha es exactamente lo que se publica. Si cambias algo en los pasos anteriores, se rearma sola.'}</div>
    <div class="actions" style="margin-top:4px">
      <button class="btn-sec" id="rd_prev_btn" onclick="previsualizarRedes()" ${esVideo?'style="display:none"':''}>⟦i:ojo⟧ Rearmar vista previa</button>
      <button class="btn-sec" id="rd_descargar" onclick="descargarRedes()" ${redesSel.img&&!esVideo?'':'disabled'} ${esVideo?'style="display:none"':''}>⟦i:descargar⟧ Descargar imagen</button>
      <button class="btn-ap" id="rd_publicar" onclick="publicarRedes()" ${fb.configurado?(listoPub?'':'disabled title="'+(esVideo?'Espera a que termine de subir el video':'Primero arma la vista previa')+'"'):'disabled data-bloqueado="1" title="Conecta la página de Facebook en la pestaña Conexiones"'}>⟦i:megafono⟧ Publicar ${esVideo?'video ':''}en Facebook</button>
    </div>
    ${!fb.configurado?'<small style="display:block;margin-top:8px;color:#9A4F08">Facebook no está conectado: puedes descargar la imagen y publicarla a mano, o conectar la página en <a href="#" onclick="rdUI(\'tab\',\'conexiones\');return false">Conexiones</a>.</small>':''}
    <div id="rd_msg" class="row" style="margin-top:8px"></div>
    <div class="rd-next"><button type="button" class="btn-sec" onclick="rdPaso(3)">← Texto</button></div>`;
  const paso = (n, titulo, resumen, body, ok) => `<section class="rd-paso${redesUI.paso===n?' abierta':''}${ok&&redesUI.paso!==n?' lista':''}" data-paso="${n}">
      <div class="rd-h" onclick="rdPaso(${n})"><span class="rd-num">${ok&&redesUI.paso!==n?'✓':n}</span><div><b>${titulo}</b><small>${resumen||''}</small></div><span class="rd-edit">${redesUI.paso===n?'':'Editar'}</span></div>
      <div class="rd-cuerpo" style="${redesUI.paso===n?'':'display:none'}">${body}</div></section>`;

  // ── Historial ────────────────────────────────────────────────────────────
  const histN = (redes.historial||[]).length;
  const hist = (redes.historial||[]).map(h=>`<div class="row" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;border-bottom:1px solid var(--border);padding:8px 0"><span>${h.ok?'⟦i:check⟧':'⟦i:alerta⟧'}</span><div style="flex:1;min-width:200px">${h.tipo==='video'?'⟦i:video⟧ ':'⟦i:imagen⟧ '}<b>${esc(h.titulo||h.video_nombre||'(sin título)')}</b> <small style="color:var(--muted)">· ${h.fuente==='agente'?'⟦i:robot⟧ agente'+(h.audiencia?' · '+esc(h.audiencia):''):esc(h.plantilla||'')} · ${h.tipo==='video'?('video '+esc(h.video_nombre||'')+' · '+Math.round((h.video_bytes||0)/1048576)+' MB'+(h.pulido?' · ⟦i:destello⟧ pulido'+(h.musica?' · ⟦i:musica⟧':'')+(h.subtitulos?' · '+h.subtitulos+' subtítulos':''):'')):(h.fotos+' foto(s)')} · ${new Date((h.creado_en||0)*1000).toLocaleString(IDIOMA)}</small>${h.error?`<br><small style="color:var(--rojo)">${esc(h.error)}</small>`:''}</div>${h.url?`<a class="btn-sec" href="${esc(h.url)}" target="_blank" rel="noopener">Ver en Facebook ↗</a>`:''}</div>`).join('') || '<div class="row" style="color:var(--muted)">Todavía no hay publicaciones.</div>';

  // ── Pestañas ─────────────────────────────────────────────────────────────
  const tabBtn = (k, txt) => `<button type="button" class="${redesUI.tab===k?'on':''}" onclick="rdUI('tab','${k}')">${txt}</button>`;
  const tab = (k, html) => `<div class="rd-tab" data-tab="${k}" style="${redesUI.tab===k?'':'display:none'}">${html}</div>`;
  const agActivo = agente && agente.config && agente.config.activo;
  document.getElementById('redesPanel').innerHTML = `
    <div class="card">
      <div class="top" style="flex-wrap:wrap;gap:8px"><h3>⟦i:megafono⟧ Redes de ⟦MARCA⟧</h3><span style="flex:1"></span>${fbPill} ${bibPill} ${musPill}</div>
      <div class="rd-tabs">${tabBtn('publicar','⟦i:lapiz⟧ Publicar ahora')}${tabBtn('agente','⟦i:robot⟧ Agente 24×7'+(agente?(agActivo?' · activo':' · pausado'):''))}${tabBtn('historial','⟦i:reloj⟧ Historial'+(histN?' ('+histN+')':''))}${tabBtn('conexiones','⟦i:enlace⟧ Conexiones')}</div>
      ${tab('publicar', `<div class="rd-grid">
        <div>
          ${paso(1,'Contenido',res1,paso1,ok1)}
          ${paso(2,'Estilo',res2,paso2,ok2)}
          ${paso(3,'Texto',res3,paso3,ok3)}
          ${paso(4,'Revisar y publicar','',paso4,false)}
        </div>
        <div style="position:sticky;top:12px;align-self:start"><label style="font-size:12.5px;font-weight:700">Vista previa <small id="rd_prev_estado" style="color:var(--muted);font-weight:400"></small></label>
          <div id="rd_prev" style="margin-top:4px;border:1px dashed var(--border);border-radius:14px;min-height:360px;display:flex;align-items:center;justify-content:center;color:var(--muted);background:#F6F8FC;overflow:hidden">${esVideo?`<video src="${(vd.pulido&&vd.pulido.usar&&vd.pulido.url)||vd.url}" controls playsinline style="max-width:100%;max-height:78vh;display:block;background:#1B2140"></video>`:(redesSel.img?`<img src="${redesSel.img}" style="max-width:100%;max-height:78vh;display:block">`:'Elige fotos o un video en el paso 1: la vista previa se arma sola.')}</div>
          ${esVideo?`<small style="display:block;margin-top:6px;color:var(--muted)">${(vd.pulido&&vd.pulido.usar&&vd.pulido.url)?'Vista previa de la VERSIÓN PULIDA. ':''}Así se verá el video en la página; Facebook lo procesa unos minutos después de publicar. El texto de la publicación va debajo del video.</small>`:''}
        </div>
      </div>`)}
      ${tab('agente', `<div id="rd_agente"></div>`)}
      ${tab('historial', `<div class="row"><b>Publicaciones hechas desde la torre y por el agente</b>${hist}</div>`)}
      ${tab('conexiones', `<div class="row" style="padding:12px 14px;border:1px solid var(--border);border-radius:14px"><b>⟦i:libro⟧ Página de Facebook</b><div style="margin-top:6px">${estadoFb}</div>${tokenCaja}
          <details class="row" style="margin-top:10px"><summary style="cursor:pointer;font-weight:700">Cómo conectar la página (una sola vez)</summary>
            <ol style="margin:8px 0 0 18px;line-height:1.6">
              <li>Entra a <b>developers.facebook.com</b> con la cuenta que administra la página ⟦MARCA⟧ → <b>Mis apps → Crear app</b> (tipo Empresa). Puede quedarse en <b>modo desarrollo</b>: los administradores de la app pueden publicar en sus propias páginas sin revisión de Meta.</li>
              <li>En la app: <b>Herramientas → Explorador de la API Graph</b>. Elige la app, en "Usuario o página" selecciona <b>Obtener token de acceso a la página</b> → marca la página ⟦MARCA⟧ y los permisos <code>pages_manage_posts</code>, <code>pages_read_engagement</code>, <code>pages_show_list</code> → Generar. <b>Tiene que ser el token de la PÁGINA</b> (en el desplegable debe quedar elegida "⟦MARCA⟧", no tu nombre): con un token de usuario Facebook responde <i>"(#200) publish_actions… deprecated"</i>. Si pegas uno de usuario, la torre intenta obtener el de página sola, pero igual necesita que hayas marcado <code>pages_manage_posts</code>.</li>
              <li>Convierte ese token en uno de LARGA duración: <b>Herramientas → Depurador de tokens de acceso</b> → pega el token → "Extender token de acceso". Un token de PÁGINA obtenido desde un token de usuario extendido no caduca.</li>
              <li>Copia el <b>ID de la página</b> (Configuración de la página → Información de la página) y ponlo en Railway como <code>FB_PAGE_ID</code>. El token pégalo arriba en <b>⟦i:llave⟧ Token de Facebook</b> (la torre lo extiende y guarda el de la página, que no vence) o, si prefieres, en Railway como <code>FB_PAGE_TOKEN</code>. <b>No lo pegues en el chat ni en el repo.</b></li>
            </ol></details></div>
        <div class="row" style="margin-top:12px;padding:12px 14px;border:1px solid var(--border);border-radius:14px"><b>⟦i:camara⟧ Google Fotos · biblioteca de marca</b><div id="rd_biblioteca_con" style="margin-top:6px"></div></div>
        <div class="row" style="margin-top:12px;padding:12px 14px;border:1px solid var(--border);border-radius:14px"><b>⟦i:musica⟧ Mi música · carpeta de Google Drive</b><div id="rd_musica_con" style="margin-top:6px"></div></div>
        <div class="row" style="margin-top:12px;font-size:12.5px;color:var(--muted)">Motores de este ambiente: redactor IA ${ia.disponible===false?'<b style="color:#9A4F08">apagado (sin ANTHROPIC_API_KEY)</b>':'<b style="color:var(--green)">activo</b>'} · pulido de video ${(redes.pulido||{}).disponible===false?'<b style="color:#9A4F08">sin FFmpeg</b>':'<b style="color:var(--green)">activo</b>'} · subtítulos Whisper ${(redes.pulido||{}).subtitulos===false?'<b style="color:#9A4F08">apagados (sin OPENAI_API_KEY)</b>':'<b style="color:var(--green)">activos</b>'}.</div>`)}
    </div>`;
  const set=(id,v)=>{ const el=document.getElementById(id); if(el && v!==undefined && v!==null && v!=='') el.value=v; };
  set('rd_titulo',prev.t); set('rd_sub',prev.s); set('rd_texto',prev.x); set('rd_etq',prev.e); set('rd_pie',prev.p); set('rd_formato', prev.f || redesSel.formato); set('rd_tema', prev.tema);
  ['rd_titulo','rd_sub','rd_etq','rd_pie'].forEach(id=>{ const el=document.getElementById(id); if(el) el.addEventListener('input', autoPrevRedes); });
  const fm=document.getElementById('rd_formato'); if(fm) fm.addEventListener('change', ()=>{ redesSel.formato=fm.value; autoPrevRedes(); });
  renderAgente(); renderBiblioteca(); renderMusica();
}
function cambiarLocalRedes(id){
  // Cambiar de local suelta las fotos del bucket del local anterior, pero CONSERVA las subidas
  // desde la computadora; si no queda ninguna, la vista previa se limpia (antes quedaba una
  // imagen vieja en pantalla y publicar fallaba con "Elige al menos una foto").
  redesSel.cancha = id || '';
  redesSel.fotos = redesSel.fotos.filter(u=>u.startsWith('data:'));
  if(!redesSel.fotos.length){ redesSel.img = ''; redesSel.ext = ''; }
  renderRedes(); aplicarPlantilla();
}
function toggleFotoRedes(u, on){
  const i = redesSel.fotos.indexOf(u);
  if(on && i<0){ if(redesSel.fotos.length >= (redes.max_fotos||4)){ toast('Máximo '+(redes.max_fotos||4)+' fotos.'); renderRedes(); return; } redesSel.fotos.push(u); }
  if(!on && i>=0) redesSel.fotos.splice(i,1);
  if(!redesSel.fotos.length){ redesSel.img = ''; redesSel.ext = ''; }
  const g = id => (document.getElementById(id)||{}).value || '';
  const t=g('rd_titulo'), s=g('rd_sub'), x=g('rd_texto'), e=g('rd_etq'), pie=g('rd_pie'); redesSel.formato = g('rd_formato') || redesSel.formato;
  renderRedes();
  const p = (id,v)=>{ const el=document.getElementById(id); if(el && v) el.value=v; };
  p('rd_titulo',t); p('rd_sub',s); p('rd_texto',x); p('rd_etq',e); p('rd_pie',pie);
  autoPrevRedes();
}
function quitarSubidaRedes(i){
  const subidas = redesSel.fotos.filter(u=>u.startsWith('data:')); const u = subidas[i]; if(!u) return;
  toggleFotoRedes(u, false);
}
function subirFotosRedes(inp){
  const files = Array.from(inp.files||[]); inp.value='';
  const max = redes.max_fotos||4, libres = max - redesSel.fotos.length;
  if(libres <= 0){ toast('Ya tienes '+max+' fotos elegidas. Quita alguna para subir otra.'); return; }
  if(files.length > libres) toast('Solo entran '+libres+' foto(s) más (máximo '+max+' por publicación). Se toman las primeras.');
  const msgUp = document.getElementById('rd_msg'); if(msgUp) msgUp.innerHTML = '<span class="rd-spin chico"></span> Preparando '+Math.min(files.length, libres)+' foto(s)…';
  files.slice(0, libres).forEach(f=>{ const img = new Image(), url = URL.createObjectURL(f); img.onload = ()=>{ const M=1600,k=Math.min(1,M/Math.max(img.width,img.height)); const cv=document.createElement('canvas'); cv.width=Math.round(img.width*k); cv.height=Math.round(img.height*k); cv.getContext('2d').drawImage(img,0,0,cv.width,cv.height); URL.revokeObjectURL(url); toggleFotoRedes(cv.toDataURL('image/jpeg',0.86), true); }; img.onerror = ()=>{ URL.revokeObjectURL(url); toast('No se pudo leer "'+f.name+'".'); }; img.src=url; });
}
async function guardarTokenRedes(){
  const inp = document.getElementById('rd_token'), msg = document.getElementById('rd_token_msg'), btn = document.getElementById('rd_token_btn');
  const tok = (inp.value||'').trim(); if(!tok){ msg.innerHTML='<span style="color:var(--rojo)">Pega el token primero.</span>'; return; }
  btn.disabled = true; msg.innerHTML = '<span class="rd-spin chico"></span> Verificando con Facebook y obteniendo el token de la página…';
  try{
    const r = await fetch('/admin/api/redes/pichangol/token',{method:'POST',headers:headers(),body:JSON.stringify({token:tok})});
    const j = await r.json().catch(()=>({}));
    if(r.status===401){ salir(); return; }
    if(r.ok && j.ok){ inp.value=''; toast('Token guardado'); redes.facebook = j.facebook || redes.facebook; renderRedes(); const m2=document.getElementById('rd_token_msg'); if(m2) m2.innerHTML = `<span style="color:var(--green);font-weight:700">✓ Listo.</span> Era un token de ${j.tipo==='pagina'?'página':'usuario'}${j.derivado?' → se obtuvo el de la página':''}${j.extendido?' (extendido a 60 días antes)':''}; ${j.vence?'vence el '+new Date(j.vence*1000).toLocaleDateString(IDIOMA):'no vence'}.`; }
    else msg.innerHTML = `<span style="color:var(--rojo)">${esc(j.detail||'No se pudo guardar')}</span>`;
  }catch(e){ msg.innerHTML = '<span style="color:var(--rojo)">Error de red.</span>'; }
  btn.disabled = false;
}
async function olvidarTokenRedes(){
  if(!await modalConfirmar('¿Olvidar el token guardado?', 'Volverá a usarse solo el del servidor (Railway).', 'Olvidar', {peligro:true})) return;
  const r = await fetch('/admin/api/redes/pichangol/token/olvidar',{method:'POST',headers:headers()});
  const j = await r.json().catch(()=>({})); if(j.facebook) redes.facebook = j.facebook; renderRedes();
}
function ENFOQUE_NAME(k){ return ENFOQUE_NOMBRE[k] || k || ''; }
async function redactarRedes(otra){
  // Redacta con IA (o banco de variantes) título, subtítulo, etiqueta y texto; "otra versión" manda lo ya generado para no repetirlo.
  if(redesSel.redactando) return;
  redesSel.redactando = true; redesSel.plantilla = 'ia';
  const tema = (document.getElementById('rd_tema')||{}).value || '';
  renderRedes(); botonesRedes('componiendo');
  try{
    const r = await fetch('/admin/api/redes/pichangol/redactar',{method:'POST',headers:headers(),body:JSON.stringify({cancha_id:redesSel.cancha, tono:redesSel.tono, enfoque:redesSel.enfoque, tema:tema, evitar:redesSel.evitar.slice(-8)})});
    if(r.status===401){ salir(); return; }
    const j = await r.json().catch(()=>({}));
    redesSel.redactando = false;
    if(r.ok && j.ok){
      redesSel.ia = {enfoque:j.enfoque, fuente:j.fuente}; redesSel.evitar.push(j.texto);
      renderRedes();
      const p=(id,v)=>{ const el=document.getElementById(id); if(el) el.value = v||''; };
      p('rd_titulo', j.titulo); p('rd_sub', j.subtitulo); p('rd_etq', j.etiqueta); p('rd_texto', j.texto); p('rd_tema', tema);
      if(otra) toast('Nueva versión lista');
    } else { renderRedes(); const e=document.getElementById('rd_ia_estado'); if(e) e.innerHTML = `<span style="color:var(--rojo)">${esc(j.detail||'No se pudo redactar')}</span>`; }
  }catch(e){ redesSel.redactando = false; renderRedes(); const el=document.getElementById('rd_ia_estado'); if(el) el.innerHTML = '<span style="color:var(--rojo)">No se pudo redactar (red).</span>'; }
  autoPrevRedes();
}
async function aplicarPlantilla(){
  if(redesSel.plantilla==='ia'){ redesSel.ia = null; await redactarRedes(false); return; }
  redesSel.ia = null;
  const estP = document.getElementById('rd_prev_estado'); if(estP) estP.innerHTML = '<span class="rd-spin chico"></span> aplicando plantilla…';
  const r = await fetch('/admin/api/redes/pichangol/plantilla',{method:'POST',headers:headers(),body:JSON.stringify({plantilla:redesSel.plantilla,cancha_id:redesSel.cancha})});
  const j = await r.json().catch(()=>({}));
  if(j.ok){ const t=document.getElementById('rd_titulo'); if(t){ t.value=j.titulo; document.getElementById('rd_sub').value=j.subtitulo; document.getElementById('rd_texto').value=j.texto; } }
  renderRedes(); autoPrevRedes();
}
let rdTimer = null;
function veloPrev(on, texto){
  const prev = document.getElementById('rd_prev'); if(!prev) return;
  prev.querySelectorAll('.rd-velo').forEach(v=>v.remove());
  prev.querySelectorAll('img,video').forEach(i=>i.classList.toggle('opaca', !!on));
  if(on){ const v=document.createElement('div'); v.className='rd-velo'; v.innerHTML='<span class="rd-spin"></span><div>'+esc(texto||'Componiendo la pieza…')+'</div><small>Fotos reales + logo + texto · unos segundos</small>'; prev.appendChild(v); if(!prev.querySelector('img')) prev.style.minHeight='360px'; }
}
function botonesRedes(ocupado){
  const b = id => document.getElementById(id);
  const pub = b('rd_publicar'), des = b('rd_descargar'), pre = b('rd_prev_btn');
  const puliendo = !!(redesSel.video && redesSel.video.pulido && (redesSel.video.pulido.estado==='transcribiendo' || redesSel.video.pulido.estado==='renderizando'));
  const listo = redesSel.video ? (redesSel.video.estado==='listo' && !!redesSel.video.id && !puliendo) : !!redesSel.img;
  if(pub){ if(ocupado) pub.dataset.txt = pub.dataset.txt || pub.innerHTML; if(!pub.dataset.bloqueado){ pub.disabled = !!ocupado || !listo; pub.title = pub.disabled ? (ocupado ? 'Espera a que termine…' : (redesSel.video ? 'Espera a que termine de subir el video' : 'Primero arma la vista previa')) : ''; } pub.innerHTML = ocupado==='publicando' ? '<span class="rd-spin blanco"></span> Publicando…' : (pub.dataset.txt || pub.innerHTML); }
  if(des) des.disabled = !!ocupado || !redesSel.img || !!redesSel.video;
  const otra = b('rd_otra'); if(otra) otra.disabled = ocupado==='publicando' || redesSel.redactando;
  if(pre) pre.disabled = !!ocupado;
}
function autoPrevRedes(){ clearTimeout(rdTimer); if(redesSel.video){ botonesRedes(false); return; } if(!redesSel.fotos.length) return; veloPrev(true, 'Preparando la vista previa…'); botonesRedes('componiendo'); rdTimer = setTimeout(()=>previsualizarRedes(true), 700); }
function cuerpoRedes(conImagen){ const g=id=>(document.getElementById(id)||{}).value||''; const c = {fotos:redesSel.fotos, titulo:g('rd_titulo'), subtitulo:g('rd_sub'), pie:g('rd_pie'), etiqueta:g('rd_etq'), formato:g('rd_formato')||redesSel.formato, texto:g('rd_texto'), plantilla:redesSel.plantilla, cancha_id:redesSel.cancha, video_id:(redesSel.video&&redesSel.video.id)||'', enfoque:(redesSel.ia&&redesSel.ia.enfoque)||'', fuente:(redesSel.ia&&redesSel.ia.fuente)||(redesSel.plantilla==='libre'?'manual':'plantilla'), usar_pulido: !!(redesSel.video&&redesSel.video.pulido&&redesSel.video.pulido.usar&&redesSel.video.pulido.url)}; if(conImagen && !c.video_id && redesSel.img) c.imagen = redesSel.img; return c; }
// ── Biblioteca de marca + Google Fotos (Picker API) ──
let bib = null, bibOcupado = '', bibSesion = null, bibTimer = null, bibAbierta = false;
let mus = null, musOcupado = '', musCarpetas = null;
async function cargarBiblioteca(){
  try{ const r = await fetch('/admin/api/redes/biblioteca',{headers:headers()}); if(r.ok) bib = await r.json(); }catch(e){}
  renderBiblioteca();
}
function renderBiblioteca(){
  // Tres lugares: fotos (paso 1 · Fotos), videos (paso 1 · Video) y la conexión/gestión (pestaña Conexiones).
  const bF = document.getElementById('rd_biblioteca'), bV = document.getElementById('rd_biblioteca_videos'), bC = document.getElementById('rd_biblioteca_con');
  if(!bF && !bV && !bC) return;
  const cargando = '<div class="rd-cargando" style="padding:8px 4px"><span class="rd-spin chico"></span> Cargando biblioteca…</div>';
  if(!bib){ [bF,bV,bC].forEach(b=>{ if(b) b.innerHTML = cargando; }); return; }
  const items = bib.items || [], fotos = items.filter(x=>x.tipo!=='video'), videos = items.filter(x=>x.tipo==='video');
  const enUso = new Set(redesSel.fotos);
  const quitar = it => `<button type="button" title="Quitar de la biblioteca" onclick="bibQuitar(${jsa(it.id)})" style="position:absolute;top:6px;right:6px;width:22px;height:22px;border-radius:50%;border:0;background:rgba(0,0,0,.65);color:#fff;font-weight:700;cursor:pointer;line-height:1">✕</button>`;
  const tFoto = (it, conQuitar) => `<div style="position:relative;width:118px"><label style="cursor:pointer;display:block"><img src="${esc(it.url)}" loading="lazy" style="width:118px;height:118px;object-fit:cover;border-radius:12px;border:3px solid ${enUso.has(it.url)?'var(--green)':'transparent'};display:block"><input type="checkbox" ${enUso.has(it.url)?'checked':''} onchange="toggleFotoRedes(${jsa(it.url)},this.checked)" style="position:absolute;top:8px;left:8px;width:18px;height:18px"></label><small style="display:block;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${it.usos?it.usos+' uso(s)':'sin usar'}</small>${conQuitar?quitar(it):''}</div>`;
  const tVideo = (it, conQuitar) => `<div style="position:relative;width:118px"><div style="width:118px;height:118px;border-radius:12px;background:#1B2140;display:flex;align-items:center;justify-content:center;color:#fff;font-size:28px">⟦i:play⟧</div><small style="display:block;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="${esc(it.nombre||'video')}">${esc(it.nombre||'video')}${it.usos?' · '+it.usos+' uso(s)':''}</small>
        ${conQuitar?quitar(it):`<button type="button" class="btn-ap" style="width:100%;margin-top:3px;padding:6px;font-size:12px" onclick="bibUsarVideo(${jsa(it.id)})" ${bibOcupado?'disabled':''}>${bibOcupado==='video:'+it.id?'<span class="rd-spin blanco"></span>':'Usar este video'}</button>`}</div>`;
  const elegir = `<button type="button" class="btn-sec" onclick="bibElegir()" ${bibOcupado?'disabled':''}>${bibOcupado==='elegir'?'<span class="rd-spin blanco"></span> Esperando tu selección en Google Fotos…':'⟦i:camara⟧ Elegir en Google Fotos'}</button>${bibOcupado==='elegir'?' <button type="button" class="btn-sec" onclick="bibCancelarEspera()">Cancelar</button>':''}`;
  const sinConexion = !bib.credenciales
    ? `<small style="color:#9A4F08">Para conectar Google Fotos faltan <code>GOOGLE_WEB_CLIENT_SECRET</code> (secreto del mismo cliente OAuth "Aplicación web" del login) en Railway y, en Google Cloud, habilitar la <b>Google Photos Picker API</b> y registrar la URI de redirección <code>${esc(bib.redirect_uri||'(PUBLIC_BASE_URL)/admin/api/redes/biblioteca/google/callback')}</code>.</small>`
    : `<button type="button" class="btn-ap" onclick="bibConectar()">⟦i:enlace⟧ Conectar Google Fotos</button> <small style="color:var(--muted)">Se abre Google para autorizar; solo se leen las fotos y videos que TÚ elijas en el selector.</small>`;
  const msg = '<div class="rd-bib-msg" style="margin-top:6px;font-size:12.5px"></div>';
  if(bF) bF.innerHTML = !bib.conectado ? `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">${sinConexion}</div>${msg}`
    : `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><small style="color:var(--muted)">Marca las fotos que entran a esta publicación.</small><span style="flex:1"></span>${elegir}</div>${msg}
       ${fotos.length?`<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:8px">${fotos.map(it=>tFoto(it,false)).join('')}</div>`:'<small style="display:block;margin-top:8px;color:var(--muted)">Aún no hay fotos en la biblioteca: pulsa "Elegir en Google Fotos".</small>'}`;
  if(bV) bV.innerHTML = !bib.conectado ? `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">${sinConexion}</div>${msg}`
    : `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><small style="color:var(--muted)">Elige un video: pasa al paso 2 para pulirlo con música.</small><span style="flex:1"></span>${elegir}</div>${msg}
       ${videos.length?`<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:8px">${videos.map(it=>tVideo(it,false)).join('')}</div>`:'<small style="display:block;margin-top:8px;color:var(--muted)">Aún no hay videos en la biblioteca: pulsa "Elegir en Google Fotos" y marca uno.</small>'}`;
  if(bC) bC.innerHTML = `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">${!bib.conectado ? sinConexion : `<span style="color:var(--green);font-weight:700">● Google Fotos conectado</span> <small style="color:var(--muted)">${esc(bib.cuenta||'')}</small> ${elegir} <button type="button" class="btn-sec" onclick="bibDesconectar()" ${bibOcupado?'disabled':''}>Desconectar</button>`}</div>
      ${!bib.storage?'<small style="color:var(--rojo)">Sin SUPABASE_URL/ANON_KEY en Railway no se pueden guardar los archivos importados.</small>':''}${msg}
      <small style="display:block;margin-top:8px;color:var(--muted)">Lo que eliges en Google Fotos se copia a la biblioteca de ⟦MARCA⟧ (${bib.fotos||0} fotos · ${bib.videos||0} videos). El agente 24×7 publica con estas fotos y, jueves a sábado, con un video que no haya usado en 14 días. Con ✕ se quita de la biblioteca y de Storage.</small>
      ${items.length?`<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:8px">${items.map(it=>it.tipo==='video'?tVideo(it,true):tFoto(it,true)).join('')}</div>`:''}`;
}
async function bibConectar(){
  try{ const r = await fetch('/admin/api/redes/biblioteca/google/autorizar',{headers:headers()}); const j = await r.json().catch(()=>({}));
    if(r.ok && j.ok){ window.open(j.url, '_blank', 'noopener'); const m=({set innerHTML(h){ bibMsg(h); }}); if(m) m.innerHTML='<span class="rd-spin chico"></span> Autoriza en la pestaña de Google y vuelve aquí; la biblioteca se actualiza sola.'; let n=0; const t=setInterval(async()=>{ await cargarBiblioteca(); n++; if((bib&&bib.conectado)||n>60) clearInterval(t); }, 3000); }
    else toast(j.detail||'No se pudo iniciar la conexión'); }catch(e){ toast('Error de red'); }
}
async function bibDesconectar(){
  if(!await modalConfirmar('¿Desconectar Google Fotos?', 'Lo ya importado se queda en la biblioteca.', 'Desconectar', {peligro:true})) return;
  await fetch('/admin/api/redes/biblioteca/google/desconectar',{method:'POST',headers:headers()}); cargarBiblioteca();
}
async function bibElegir(){
  bibOcupado='elegir'; renderBiblioteca();
  try{ const r = await fetch('/admin/api/redes/biblioteca/google/sesion',{method:'POST',headers:headers()}); const j = await r.json().catch(()=>({}));
    if(!(r.ok && j.ok)){ toast(j.detail||'No se pudo abrir el selector'); bibOcupado=''; renderBiblioteca(); return; }
    bibSesion = j.id; window.open(j.pickerUri, '_blank', 'noopener');
    const m=({set innerHTML(h){ bibMsg(h); }}); if(m) m.innerHTML='<span class="rd-spin chico"></span> Elige las fotos y videos en la pestaña de Google Fotos y pulsa "Listo" allá. Cuando termines, se importan solos.';
    bibTimer = setTimeout(bibSondear, Math.max(2000, j.poll_ms||3000));
  }catch(e){ toast('Error de red'); bibOcupado=''; renderBiblioteca(); }
}
async function bibSondear(){
  if(!bibSesion) return;
  try{ const r = await fetch('/admin/api/redes/biblioteca/google/sesion/'+encodeURIComponent(bibSesion),{headers:headers()}); const j = await r.json().catch(()=>({}));
    if(!r.ok){ const m=({set innerHTML(h){ bibMsg(h); }}); if(m) m.innerHTML=`<span style="color:var(--rojo)">${esc(j.detail||'Error')}</span>`; bibOcupado=''; bibSesion=null; renderBiblioteca(); return; }
    if(!j.listo){ bibTimer = setTimeout(bibSondear, 3000); return; }
    bibSesion=null; bibOcupado=''; await cargarBiblioteca();
    const m=({set innerHTML(h){ bibMsg(h); }}); if(m) m.innerHTML = `<span style="color:var(--green);font-weight:700">✓ Importados ${j.importados}</span>${j.omitidos?` · omitidos ${j.omitidos}`:''}${(j.detalle||[]).length?'<br><small style="color:var(--muted)">'+j.detalle.map(esc).join('<br>')+'</small>':''}`;
    toast('Biblioteca actualizada');
  }catch(e){ bibTimer = setTimeout(bibSondear, 4000); }
}
function bibCancelarEspera(){ clearTimeout(bibTimer); bibSesion=null; bibOcupado=''; renderBiblioteca(); }
async function bibQuitar(id){
  if(!await modalConfirmar('¿Quitar este archivo?', 'Sale de la biblioteca y se borra también del almacenamiento.', 'Quitar', {peligro:true})) return;
  const r = await fetch('/admin/api/redes/biblioteca/'+id+'/quitar',{method:'POST',headers:headers()}); if(r.ok){ const it=(bib.items||[]).find(x=>x.id===id); if(it && it.url){ const i=redesSel.fotos.indexOf(it.url); if(i>=0) redesSel.fotos.splice(i,1); } await cargarBiblioteca(); renderRedes(); }
}
async function bibUsarVideo(id){
  bibOcupado='video:'+id; renderBiblioteca();
  try{ const r = await fetch('/admin/api/redes/pichangol/video/desde-biblioteca/'+id,{method:'POST',headers:headers()}); const j = await r.json().catch(()=>({}));
    if(r.ok && j.ok){
      if(redesSel.video && redesSel.video.url && redesSel.video.url.startsWith('blob:')) URL.revokeObjectURL(redesSel.video.url);
      redesSel.video = {nombre:j.nombre, bytes:j.bytes, url:j.url, estado:'listo', pct:100, id:j.video_id, dur:0, pulido:null};
      redesUI.tipo='video'; redesUI.paso=2; toast('Video listo: elige la música y púlelo'); renderRedes(); botonesRedes(false);
    } else toast(j.detail||'No se pudo traer el video'); }catch(e){ toast('Error de red'); }
  bibOcupado=''; renderBiblioteca();
}
// ── Mi música: pistas propias desde una carpeta de Google Drive (Spotify no da audio y Facebook silencia música comercial) ──
async function cargarMusica(){
  const primera = !mus;
  try{ const r = await fetch('/admin/api/redes/musica',{headers:headers()}); if(r.ok) mus = await r.json(); }catch(e){}
  if(primera && mus && document.getElementById('redesPanel')) renderRedes(); else renderMusica();   // la 1.ª carga pinta la píldora y el selector de pista
}
function musMsg(h){ const m=document.getElementById('rd_mus_msg'); if(m) m.innerHTML=h; }
function musInicioSugerido(id){ const t = (mus&&mus.items||[]).find(x=>x.id===id); return t ? (Number(t.inicio_sugerido)||0) : 0; }
function pulDesdeReproductor(){
  const a = document.querySelector('.rd-paso[data-paso="2"] audio'); const pl = redesSel.video && redesSel.video.pulido; if(!pl) return;
  if(!a){ toast('Elige una pista concreta (no "cualquiera") para usar el reproductor.'); return; }
  pl.opciones.musica_desde = Math.round((a.currentTime||0)*2)/2; renderRedes(); toast('La pista arrancará en el segundo '+pl.opciones.musica_desde);
}
let fvOcupado = false;
async function fotosAVideo(){
  if(!redesSel.fotos.length){ toast('Elige al menos una foto.'); return; }
  const formato = (document.getElementById('rd_fv_formato')||{}).value||'vertical', segundos = Number((document.getElementById('rd_fv_seg')||{}).value||2.8);
  fvOcupado = true; renderRedes();
  try{
    const r = await fetch('/admin/api/redes/pichangol/video/desde-fotos',{method:'POST',headers:headers(),body:JSON.stringify({fotos:redesSel.fotos, formato, segundos})});
    const j = await r.json().catch(()=>({}));
    if(r.status===401){ salir(); return; }
    if(!(r.ok && j.ok)){ fvOcupado=false; renderRedes(); toast(j.detail||'No se pudo armar el video'); return; }
    const ra = await fetch('/admin/api/redes/pichangol/video/'+encodeURIComponent(j.video_id)+'/archivo?cual=original',{headers:headers()});
    const url = ra.ok ? URL.createObjectURL(await ra.blob()) : '';
    if(redesSel.video && redesSel.video.url && redesSel.video.url.startsWith('blob:')) URL.revokeObjectURL(redesSel.video.url);
    redesSel.video = {nombre:j.nombre, bytes:j.bytes, url, estado:'listo', pct:100, id:j.video_id, dur:j.duracion, pulido:null};
    redesUI.tipo='video'; redesUI.paso=2; fvOcupado=false; toast('Video armado: '+j.duracion+' s · elige la música y púlelo'); renderRedes(); botonesRedes(false);
  }catch(e){ fvOcupado=false; renderRedes(); toast('Error de red'); }
}
function musOpciones(sel){
  // Pistas agrupadas por subcarpeta de Drive (= género) + "cualquiera de ese género" (la torre rota la menos usada).
  const items = (mus&&mus.items)||[]; if(!items.length) return '';
  const grupos = {}; items.forEach(t=>{ const c=t.carpeta||''; (grupos[c]=grupos[c]||[]).push(t); });
  const opt = (v,txt)=>`<option value="${esc(v)}"${sel===v?' selected':''}>${txt}</option>`;
  let h = Object.keys(grupos).length>1 ? opt('cualquiera','Cualquiera de mis pistas (rota la menos usada)') : '';
  Object.keys(grupos).sort((a,b)=>a.localeCompare(b)).forEach(c=>{ const lista = grupos[c].map(t=>opt(t.id,''+esc(t.nombre))).join('');
    h += c ? `<optgroup label="${esc(c)}">${opt('carpeta:'+c,'Cualquiera de '+esc(c))}${lista}</optgroup>` : `<optgroup label="(raíz de la carpeta)">${lista}</optgroup>`; });
  return h;
}
function renderMusica(){
  const box = document.getElementById('rd_musica_con'); if(!box) return;
  if(!mus){ box.innerHTML = '<div class="rd-cargando" style="padding:8px 4px"><span class="rd-spin chico"></span> Cargando Mi música…</div>'; return; }
  const items = mus.items || [], c = mus.carpeta || {};
  const mb = b => b < 1048576 ? Math.max(1, Math.round(b/1024))+' KB' : (b/1048576).toFixed(1)+' MB';
  let cab;
  if(!mus.credenciales) cab = `<small style="color:#9A4F08">Faltan las credenciales de Google en Railway (las mismas de Google Fotos).</small>`;
  else if(!mus.conectado) cab = `<button type="button" class="btn-ap" onclick="musConectar()">⟦i:enlace⟧ Conectar Google Drive</button> <small style="color:var(--muted)">${mus.google?'Google Fotos ya está conectado; falta autorizar la lectura de Drive (solo lectura). ':''}Se abre Google para autorizar; la torre solo LEE la carpeta que elijas.</small>`;
  else cab = `<span style="color:var(--green);font-weight:700">● Google Drive conectado</span> <small style="color:var(--muted)">${esc(mus.cuenta||'')}</small>`;
  const carpeta = !mus.conectado ? '' : `<div style="margin-top:10px;padding:10px 12px;border-radius:12px;background:#F6F8FC;border:1px solid var(--border)">
      <div style="font-size:12.5px;font-weight:700">Carpeta de música ${c.id?`<span style="color:var(--green)">· ⟦i:carpeta⟧ ${esc(c.nombre||c.id)}</span>`:'<span style="color:#9A4F08">· sin elegir</span>'}</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px;align-items:center">
        <input id="rd_mus_enlace" placeholder="Pega el enlace de la carpeta de Drive (…/drive/folders/…)" style="flex:1;min-width:260px;padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:13px">
        <button type="button" class="btn-sec" onclick="musCarpeta()" ${musOcupado?'disabled':''}>Usar esta carpeta</button>
        <span style="color:var(--muted);font-size:12.5px">o</span>
        <input id="rd_mus_q" placeholder="buscar carpeta por nombre" style="min-width:180px;padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:13px" onkeydown="if(event.key==='Enter') musBuscar()">
        <button type="button" class="btn-sec" onclick="musBuscar()" ${musOcupado?'disabled':''}>⟦i:lupa⟧ Buscar</button></div>
      ${musCarpetas?`<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${musCarpetas.length?musCarpetas.map(f=>`<button type="button" class="rd-sub${c.id===f.id?' on':''}" onclick="musCarpeta(${jsa(f.id)})">⟦i:carpeta⟧ ${esc(f.nombre)}</button>`).join(''):'<small style="color:var(--muted)">No se encontraron carpetas con ese nombre.</small>'}</div>`:''}
      <small style="display:block;margin-top:6px;color:var(--muted)">Sube ahí MP3, M4A, WAV, OGG, AAC o FLAC con derechos de uso (hasta ${mus.max_mb||30} MB cada uno) y pulsa Sincronizar. Se leen también las SUBCARPETAS (Cumbia, Rock…) y quedan como género para elegir. La torre copia las pistas a Storage; lo que borres de la carpeta desaparece al sincronizar.</small></div>`;
  const sync = !(mus.conectado && c.id) ? '' : `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px"><button type="button" class="btn-ap" onclick="musSincronizar()" ${musOcupado?'disabled':''}>${musOcupado==='sync'?'<span class="rd-spin blanco"></span> Sincronizando…':'⟦i:refrescar⟧ Sincronizar con Drive'}</button><small style="color:var(--muted)">${mus.sync_en?'última sincronización '+new Date(mus.sync_en*1000).toLocaleString(IDIOMA):'aún no se ha sincronizado'} · ${items.length} pista(s)</small></div>`;
  const fila = t => `<div style="display:flex;gap:10px;align-items:center;padding:8px 10px;border-bottom:1px solid #E5E9F5"><audio controls preload="none" src="${esc(t.url)}" style="height:30px;width:230px"></audio><div style="flex:1;min-width:160px"><b style="font-size:13px">${esc(t.nombre)}</b><br><small style="color:var(--muted)">${mb(t.bytes||0)} · ${t.usos?t.usos+' uso(s)':'sin usar'}</small></div><button type="button" class="btn-sec" title="Quitar de Mi música (no toca tu Drive)" onclick="musQuitar(${jsa(t.id)})">✕</button></div>`;
  const grupos = {}; items.forEach(t=>{ const k=t.carpeta||''; (grupos[k]=grupos[k]||[]).push(t); });
  const lista = items.length ? `<div style="margin-top:8px;border:1px solid var(--border);border-radius:12px;overflow:hidden">${Object.keys(grupos).sort((a,b)=>a.localeCompare(b)).map(k=>`<div style="padding:6px 10px;background:#F6F8FC;font-size:12.5px;font-weight:700;border-bottom:1px solid #E5E9F5">⟦i:carpeta⟧ ${k?esc(k):'(raíz de la carpeta)'} <small style="color:var(--muted);font-weight:400">· ${grupos[k].length} pista(s)</small></div>${grupos[k].map(fila).join('')}`).join('')}</div>` : (mus.conectado && c.id ? '<small style="display:block;margin-top:8px;color:var(--muted)">Todavía no hay pistas: sube audios a la carpeta (o a sus subcarpetas) y sincroniza.</small>' : '');
  box.innerHTML = `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">${cab}</div><div id="rd_mus_msg" style="margin-top:6px;font-size:12.5px"></div>${carpeta}${sync}${lista}
    <small style="display:block;margin-top:8px;color:var(--muted)">Las pistas aparecen en el paso Estilo de cada video ("Pista") y el agente 24×7 rota la menos usada. Spotify no sirve: su API no entrega el audio y Facebook silencia la música comercial.</small>`;
}
async function musConectar(){
  try{ const r = await fetch('/admin/api/redes/musica/google/autorizar',{headers:headers()}); const j = await r.json().catch(()=>({}));
    if(r.ok && j.ok){ window.open(j.url, '_blank', 'noopener'); musMsg('<span class="rd-spin chico"></span> Autoriza Google Drive en la pestaña de Google y vuelve aquí.'); let n=0; const t=setInterval(async()=>{ await cargarMusica(); await cargarBiblioteca(); n++; if((mus&&mus.conectado)||n>60) clearInterval(t); }, 3000); }
    else toast(j.detail||'No se pudo iniciar la conexión'); }catch(e){ toast('Error de red'); }
}
async function musBuscar(){
  const q = (document.getElementById('rd_mus_q')||{}).value||''; musOcupado='buscar'; renderMusica();
  try{ const r = await fetch('/admin/api/redes/musica/carpetas?q='+encodeURIComponent(q),{headers:headers()}); const j = await r.json().catch(()=>({}));
    musOcupado=''; if(r.ok && j.ok){ musCarpetas = j.carpetas||[]; renderMusica(); const el=document.getElementById('rd_mus_q'); if(el) el.value=q; } else { renderMusica(); musMsg(`<span style="color:var(--rojo)">${esc(j.detail||'No se pudo buscar')}</span>`); }
  }catch(e){ musOcupado=''; renderMusica(); musMsg('<span style="color:var(--rojo)">Error de red.</span>'); }
}
async function musCarpeta(id){
  const enlace = id || (document.getElementById('rd_mus_enlace')||{}).value||''; if(!enlace.trim()){ musMsg('<span style="color:var(--rojo)">Pega el enlace de la carpeta o elige una de la lista.</span>'); return; }
  musOcupado='carpeta'; renderMusica();
  try{ const r = await fetch('/admin/api/redes/musica/carpeta',{method:'POST',headers:headers(),body:JSON.stringify({enlace})}); const j = await r.json().catch(()=>({}));
    musOcupado=''; if(r.ok && j.ok){ mus = {...mus, ...j, items: mus.items}; musCarpetas=null; renderMusica(); toast('Carpeta guardada: '+(j.carpeta.nombre||'')); musSincronizar(); }
    else { renderMusica(); musMsg(`<span style="color:var(--rojo)">${esc(j.detail||'No se pudo usar esa carpeta')}</span>`); }
  }catch(e){ musOcupado=''; renderMusica(); musMsg('<span style="color:var(--rojo)">Error de red.</span>'); }
}
async function musSincronizar(){
  musOcupado='sync'; renderMusica();
  try{ const r = await fetch('/admin/api/redes/musica/sincronizar',{method:'POST',headers:headers()}); const j = await r.json().catch(()=>({}));
    musOcupado=''; if(r.ok && j.ok){ mus = {...mus, ...j}; renderMusica(); renderRedes(); musMsg(`<span style="color:var(--green);font-weight:700">✓ ${j.nuevos} nueva(s) · ${j.actualizados} actualizada(s) · ${j.quitados} quitada(s)</span>${j.omitidos?` · ${j.omitidos} omitida(s)`:''}${(j.detalle||[]).length?'<br><small style="color:var(--muted)">'+j.detalle.map(esc).join('<br>')+'</small>':''}`); toast('Mi música sincronizada'); }
    else { renderMusica(); musMsg(`<span style="color:var(--rojo)">${esc(j.detail||'No se pudo sincronizar')}</span>`); }
  }catch(e){ musOcupado=''; renderMusica(); musMsg('<span style="color:var(--rojo)">Error de red.</span>'); }
}
async function musQuitar(id){
  if(!await modalConfirmar('¿Quitar esta pista?', 'Tu archivo en Drive no se toca (si sigue en la carpeta, volverá al sincronizar).', 'Quitar', {peligro:true})) return;
  const r = await fetch('/admin/api/redes/musica/'+id+'/quitar',{method:'POST',headers:headers()}); const j = await r.json().catch(()=>({}));
  if(r.ok && j.ok){ mus.items = j.items; mus.pistas = j.items.length; if(redesSel.video&&redesSel.video.pulido&&redesSel.video.pulido.opciones.musica_pista===id) redesSel.video.pulido.opciones.musica_pista=''; renderRedes(); }
}
// ── Agente de marketing 24×7 (estratega + creativo + community manager de la página) ──
let agente = null, agOcupado = '', agImg = {}, agAbierto = null;
async function cargarAgente(){
  try{ const r = await fetch('/admin/api/redes/agente',{headers:headers()}); if(r.ok){ agente = await r.json(); } }catch(e){}
  renderAgente();
}
function renderAgente(){
  const box = document.getElementById('rd_agente'); if(!box) return;
  if(!agente){ box.innerHTML = '<div class="rd-cargando"><span class="rd-spin"></span> Cargando el agente de marketing…</div>'; return; }
  const c = agente.config, px = agente.proxima || {}, plan = c.plan || {};
  const inp = 'style="padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:13px;background:#fff"';
  const horas = []; for(let h=5; h<=21; h++){ ['00','30'].forEach(m=>{ const v=(h<10?'0':'')+h+':'+m; horas.push(`<option value="${v}"${c.hora===v?' selected':''}>${v}</option>`); }); }
  if(!horas.some(o=>o.includes('selected'))) horas.unshift(`<option value="${esc(c.hora)}" selected>${esc(c.hora)}</option>`);
  const zonas = (agente.zonas||[]).map(z=>`<option value="${z}"${c.zona===z?' selected':''}>${z.replace('America/','')}</option>`).join('');
  const tonos = ['cercano','divertido','informativo','motivador'].map(t=>`<option value="${t}"${c.tono===t?' selected':''}>${t.charAt(0).toUpperCase()+t.slice(1)}</option>`).join('');
  const cuando = px.pendiente_hoy ? '<b style="color:#9A4F08">hoy, en el próximo minuto</b> (ya pasó la hora y aún no publicó)' : (px.local ? `<b>${esc(px.local)}</b>` : '—');
  const filas = (agente.dias||[]).map((d,i)=>{ const f = plan[String(i)]||{}; const esD = f.audiencia==='duenos';
    return `<tr><td style="padding:4px 6px;font-weight:700;text-transform:capitalize">${d}</td>
      <td style="padding:4px 6px"><select data-plan-aud="${i}" ${inp} onchange="renderAgentePlan()">${Object.entries(agente.audiencias||{}).map(([k,v])=>`<option value="${k}"${f.audiencia===k?' selected':''}>${esc(v)}</option>`).join('')}</select></td>
      <td style="padding:4px 6px"><select data-plan-enf="${i}" ${inp} ${esD?'disabled':''}>${esD?'<option value="duenos" selected>Para dueños de cancha</option>':(agente.enfoques_jugadores||[]).map(k=>`<option value="${k}"${f.enfoque===k?' selected':''}>${esc(ENFOQUE_NOMBRE[k]||k)}</option>`).join('')}</select></td></tr>`; }).join('');
  const bor = (agente.borradores||[]).map(b=>{ const ab = agAbierto===b.id; return `<div style="border:1px solid var(--border);border-radius:12px;padding:10px 12px;margin-top:8px;background:#fff">
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><b>${b.video_id?'⟦i:video⟧ ':''}${esc(b.titulo||'(sin título)')}</b><small style="color:var(--muted)">${esc(b.fecha||'')} · ${esc((agente.audiencias||{})[b.audiencia]||b.audiencia||'')} · ${esc(ENFOQUE_NOMBRE[b.enfoque]||b.enfoque||'')}${b.local?' · '+esc(b.local):''}${b.video_id?' · video con música ('+esc(b.video_nombre||'')+')':''}${b.fuente==='ia'?' · ⟦i:destello⟧ IA':''}</small>${b.motivo?`<small style="color:var(--rojo)">${esc(b.motivo)}</small>`:''}<span style="flex:1"></span><button type="button" class="btn-sec" onclick="agAbierto=${ab?'null':`${jsa(b.id)}`};renderAgente();${ab?'':`agVerImagen(${jsa(b.id)})`}">${ab?'Cerrar':'⟦i:ojo⟧ Ver pieza'}</button></div>
      ${ab?`<div class="rd-grid" style="margin-top:8px"><div>
          <label style="font-size:12.5px;font-weight:700">Título en la imagen<input id="ag_t_${b.id}" value="${esc(b.titulo||'')}" ${inp} style="display:block;width:100%;margin-top:4px;padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit"></label>
          <label style="display:block;margin-top:6px;font-size:12.5px;font-weight:700">Subtítulo<input id="ag_s_${b.id}" value="${esc(b.subtitulo||'')}" style="display:block;width:100%;margin-top:4px;padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit"></label>
          <label style="display:block;margin-top:6px;font-size:12.5px;font-weight:700">Texto de la publicación<textarea id="ag_x_${b.id}" rows="7" style="display:block;width:100%;margin-top:4px;padding:8px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:13px">${esc(b.texto||'')}</textarea></label>
          <div class="actions" style="margin-top:8px;flex-wrap:wrap">
            <button type="button" class="btn-sec" onclick="agEditar(${jsa(b.id)})" ${agOcupado?'disabled':''}>⟦i:guardar⟧ Guardar cambios</button>
            <button type="button" class="btn-sec" onclick="agAccion(${jsa(b.id)},'regenerar')" ${agOcupado?'disabled':''}>⟦i:refrescar⟧ Otra versión</button>
            <button type="button" class="btn-sec" onclick="agAccion(${jsa(b.id)},'descartar')" ${agOcupado?'disabled':''}>⟦i:papelera⟧ Descartar</button>
            <button type="button" class="btn-ap" onclick="agAccion(${jsa(b.id)},'aprobar')" ${agOcupado||!agente.credenciales?'disabled':''}>${agOcupado==='aprobar:'+b.id?'<span class="rd-spin blanco"></span> Publicando…':'⟦i:check⟧ Aprobar y publicar'}</button>
          </div></div>
          <div id="ag_img_${b.id}" style="border:1px dashed var(--border);border-radius:12px;min-height:240px;display:flex;align-items:center;justify-content:center;background:#F6F8FC;overflow:hidden">${agImg[b.id]?`<img src="${agImg[b.id]}" style="max-width:100%;max-height:60vh;display:block">`:'<span class="rd-spin"></span>'}</div></div>`:''}
    </div>`; }).join('') || '<small style="color:var(--muted)">No hay borradores pendientes.</small>';
  const log = (agente.corridas||[]).map(k=>`<div style="display:flex;gap:8px;align-items:center;padding:4px 0;border-bottom:1px solid #E5E9F5;font-size:12.5px"><span>${k.resultado==='publicado'?'⟦i:check⟧':k.resultado==='borrador'?'⟦i:lapiz⟧':'⟦i:alerta⟧'}</span><span style="color:var(--muted);min-width:120px">${new Date((k.en||0)*1000).toLocaleString(IDIOMA,{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})}</span><span style="flex:1">${esc(k.resultado)}${k.audiencia?' · '+esc((agente.audiencias||{})[k.audiencia]||k.audiencia):''}${k.titulo?' · '+esc(k.titulo):''}${k.detalle?' · <span style="color:var(--rojo)">'+esc(k.detalle)+'</span>':''}</span>${k.url?`<a href="${esc(k.url)}" target="_blank" rel="noopener">ver ↗</a>`:''}</div>`).join('') || '<small style="color:var(--muted)">Todavía no corrió.</small>';
  box.innerHTML = `<div class="top"><h3>⟦i:robot⟧ Agente de marketing 24×7</h3>${c.activo?`<span style="color:var(--green);font-weight:700">● Activo · publica a las ${esc(c.hora)} (${esc(c.zona.replace('America/',''))})</span>`:'<span style="color:var(--muted);font-weight:700">○ Pausado</span>'}</div>
    <div class="row" style="color:var(--muted);font-size:13px">Estratega + creativo + community manager de la página: cada día arma una pieza de <b>la MARCA ⟦MARCA⟧</b> (fotos y videos de tu biblioteca de Google Fotos si los hay, si no arte de marca por deporte; copy con IA que no se repite y un objetivo comercial: jugadores → descargar la app o reservar en la web; dueños → administrar su cancha con ⟦MARCA⟧) y la publica solo a la hora fijada, o te la deja para aprobar. Ningún local sale en la publicidad salvo que sea <b>Pro</b> y actives "Destacar locales Pro". Próxima: ${cuando} → ${esc((agente.audiencias||{})[px.audiencia]||'')} · ${esc(ENFOQUE_NOMBRE[px.enfoque]||px.enfoque||'')}. Hora local del agente: ${esc(agente.hora_local||'')}.${!agente.credenciales?' <b style="color:var(--rojo)">Falta el token de Facebook: el agente no puede publicar.</b>':''}${agente.ia===false?' <span style="color:#9A4F08">Sin ANTHROPIC_API_KEY: usa el banco de variantes.</span>':''}${agente.arte_ia===false?' <span style="color:#9A4F08">Sin proveedor de imágenes IA (OPENAI_API_KEY): usa la portada de marca.</span>':''}</div>
    <div class="row" style="display:flex;gap:14px;flex-wrap:wrap;align-items:end">
      <label style="display:flex;align-items:center;gap:8px;font-weight:700"><input type="checkbox" id="ag_activo" ${c.activo?'checked':''} style="width:18px;height:18px"> Activo</label>
      <label style="display:flex;align-items:center;gap:8px;font-size:12.5px" title="Solo locales verificados cuyo dueño tiene ⟦MARCA⟧ Pro vigente entran en la rotación (enfoque 'El local protagonista')"><input type="checkbox" id="ag_pro" ${c.destacar_pro?'checked':''} style="width:16px;height:16px"> Destacar locales Pro <small style="color:var(--muted)">(${agente.locales_pro||0} disponibles)</small></label>
      <label style="display:flex;align-items:center;gap:8px;font-size:12.5px" title="Jueves, viernes y sábado: si hay un video de la biblioteca sin usar hace 14 días, ese día publica video pulido con música"><input type="checkbox" id="ag_videos" ${c.videos!=='nunca'?'checked':''} style="width:16px;height:16px"> Videos con música <small style="color:var(--muted)">(biblioteca: ${(agente.biblioteca||{}).fotos||0} fotos · ${(agente.biblioteca||{}).videos||0} videos · ${(agente.biblioteca||{}).pistas||0} pistas propias${(agente.biblioteca||{}).pistas?', rota la menos usada':', usa la música original'})</small></label>
      <label style="font-size:12.5px;font-weight:700">Hora<br><select id="ag_hora" ${inp}>${horas.join('')}</select></label>
      <label style="font-size:12.5px;font-weight:700">Zona<br><select id="ag_zona" ${inp}>${zonas}</select></label>
      <div style="font-size:12.5px;font-weight:700">Modo<br><label style="font-weight:400;margin-right:8px"><input type="radio" name="ag_modo" value="auto" ${c.modo==='auto'?'checked':''}> Publicar solo</label><label style="font-weight:400"><input type="radio" name="ag_modo" value="aprobar" ${c.modo==='aprobar'?'checked':''}> Dejarme aprobar</label></div>
      <label style="font-size:12.5px;font-weight:700">Tono<br><select id="ag_tono" ${inp}>${tonos}</select></label>
      <button type="button" class="btn-ap" id="ag_guardar" onclick="agGuardar()" ${agOcupado?'disabled':''}>${agOcupado==='guardar'?'<span class="rd-spin blanco"></span> Guardando…':'Guardar'}</button>
    </div>
    <details class="row" ${agente._planAbierto?'open':''} ontoggle="agente._planAbierto=this.open"><summary style="cursor:pointer;font-weight:700">⟦i:calendario⟧ Plan semanal (audiencia y enfoque por día)</summary>
      <table style="margin-top:6px;border-collapse:collapse"><thead><tr><th style="text-align:left;padding:4px 6px;font-size:12px;color:var(--muted)">Día</th><th style="text-align:left;padding:4px 6px;font-size:12px;color:var(--muted)">Audiencia</th><th style="text-align:left;padding:4px 6px;font-size:12px;color:var(--muted)">Enfoque</th></tr></thead><tbody>${filas}</tbody></table>
      <small style="color:var(--muted)">"Que varíe solo" deja que la IA elija el ángulo evitando los últimos publicados. Los días de dueños siempre invitan a registrar y administrar la cancha. "El local protagonista" solo aplica con "Destacar locales Pro" activo; si no, cae a "Beneficio de reservar". Se guarda con el botón Guardar.</small></details>
    <div class="row actions" style="flex-wrap:wrap">
      <button type="button" class="btn-sec" onclick="agCorrer(false)" ${agOcupado?'disabled':''}>${agOcupado==='correr'?'<span class="rd-spin chico"></span> Creando…':'⟦i:lapiz⟧ Generar borrador ahora'}</button>
      <button type="button" class="btn-ap" onclick="agCorrer(true)" ${agOcupado||!agente.credenciales?'disabled':''}>${agOcupado==='publicar'?'<span class="rd-spin blanco"></span> Publicando…':'⟦i:megafono⟧ Publicar ahora'}</button>
      <small style="color:var(--muted)">Prueba la pieza del día sin esperar a la hora. "Publicar ahora" cuenta como la publicación de hoy.</small>
    </div>
    <div class="row"><b>Borradores por aprobar (${(agente.borradores||[]).length})</b>${bor}</div>
    <div class="row" style="padding-top:10px;border-top:1px solid var(--border)"><b>Bitácora</b>${log}</div>`;
}
function renderAgentePlan(){ const plan = {}; (agente.dias||[]).forEach((d,i)=>{ const a=document.querySelector(`[data-plan-aud="${i}"]`), e=document.querySelector(`[data-plan-enf="${i}"]`); plan[String(i)] = {audiencia: a?a.value:'jugadores', enfoque: e?e.value:'auto'}; }); agente.config.plan = plan; renderAgente(); }
function agLeerForm(){
  const plan = {}; (agente.dias||[]).forEach((d,i)=>{ const a=document.querySelector(`[data-plan-aud="${i}"]`), e=document.querySelector(`[data-plan-enf="${i}"]`); plan[String(i)] = {audiencia: a?a.value:'jugadores', enfoque: e?e.value:'auto'}; });
  const modo = (document.querySelector('input[name="ag_modo"]:checked')||{}).value || 'auto';
  return {activo: document.getElementById('ag_activo').checked, destacar_pro: document.getElementById('ag_pro').checked, videos: document.getElementById('ag_videos').checked ? 'auto' : 'nunca', hora: document.getElementById('ag_hora').value, zona: document.getElementById('ag_zona').value, modo: modo, tono: document.getElementById('ag_tono').value, plan: plan};
}
async function agGuardar(){
  const cuerpo = agLeerForm(); agOcupado='guardar'; renderAgente();
  try{ const r = await fetch('/admin/api/redes/agente',{method:'POST',headers:headers(),body:JSON.stringify(cuerpo)}); const j = await r.json().catch(()=>({})); if(r.status===401){ salir(); return; }
    if(r.ok && j.ok){ agente = j; toast(cuerpo.activo ? 'Agente activo: publica a las '+cuerpo.hora : 'Agente en pausa'); } else toast(j.detail||'No se pudo guardar'); }
  catch(e){ toast('Error de red'); }
  agOcupado=''; renderAgente();
}
async function agCorrer(publicar){
  if(publicar && !await modalConfirmar('¿Publicar la pieza del día?', 'Sale ahora en la página de Facebook y cuenta como la publicación de hoy.', 'Publicar ahora')) return;
  agOcupado = publicar ? 'publicar' : 'correr'; renderAgente();
  try{ const r = await fetch('/admin/api/redes/agente/correr',{method:'POST',headers:headers(),body:JSON.stringify({publicar:!!publicar})}); const j = await r.json().catch(()=>({})); if(r.status===401){ salir(); return; }
    if(r.ok && j.ok){ agente = j; toast(j.publicado ? 'Publicado en Facebook' : 'Borrador listo'); if(!j.publicado && (j.borradores||[]).length){ agAbierto = j.borradores[0].id; agVerImagen(agAbierto); } cargarRedes(); }
    else toast(j.detail||'No se pudo'); }
  catch(e){ toast('Error de red'); }
  agOcupado=''; renderAgente();
}
async function agVerImagen(bid){
  if(agImg[bid]) return;
  try{ const r = await fetch('/admin/api/redes/agente/borrador/'+bid+'/imagen',{headers:headers()}); const j = await r.json().catch(()=>({})); if(j.ok){ agImg[bid]=j.imagen; const d=document.getElementById('ag_img_'+bid); if(d) d.innerHTML=`<img src="${j.imagen}" style="max-width:100%;max-height:60vh;display:block">`; } }catch(e){}
}
async function agEditar(bid){
  const g = id => (document.getElementById(id)||{}).value;
  agOcupado='editar'; renderAgente();
  try{ const r = await fetch('/admin/api/redes/agente/borrador/'+bid+'/editar',{method:'POST',headers:headers(),body:JSON.stringify({titulo:g('ag_t_'+bid), subtitulo:g('ag_s_'+bid), texto:g('ag_x_'+bid)})}); const j = await r.json().catch(()=>({}));
    if(r.ok && j.ok){ delete agImg[bid]; toast('Borrador guardado'); await cargarAgente(); agVerImagen(bid); return; } else toast(j.detail||'No se pudo guardar'); }catch(e){ toast('Error de red'); }
  agOcupado=''; renderAgente();
}
async function agAccion(bid, accion){
  if(accion==='descartar' && !await modalConfirmar('¿Descartar este borrador?', 'No se publicará.', 'Descartar', {peligro:true})) return;
  if(accion==='aprobar' && !await modalConfirmar('¿Publicar este borrador?', 'Sale ahora en la página de Facebook.', 'Publicar')) return;
  agOcupado = accion+':'+bid; renderAgente();
  try{ const r = await fetch('/admin/api/redes/agente/borrador/'+bid+'/'+accion,{method:'POST',headers:headers()}); const j = await r.json().catch(()=>({})); if(r.status===401){ salir(); return; }
    if(r.ok && j.ok){ agente = j; delete agImg[bid]; if(accion==='aprobar'){ toast('Publicado en Facebook'); agAbierto=null; cargarRedes(); } if(accion==='descartar') agAbierto=null; if(accion==='regenerar'){ toast('Nueva versión'); agAbierto=bid; agVerImagen(bid); } }
    else toast(j.detail||'No se pudo'); }
  catch(e){ toast('Error de red'); }
  agOcupado=''; renderAgente();
}
// ── Pulido con estilo ⟦MARCA⟧ (FFmpeg en el backend) + subtítulos Whisper ──
const PUL_DEF = {formato:'vertical', logo:true, intro:true, rotulo:true, cierre:true, subtitulos:true, musica:true, musica_modo:'auto', mood:'chill', musica_pista:'', musica_desde:''};
function pulidoHtml(vd){
  const cap = redes.pulido || {};
  if(cap.disponible===false) return '<small style="display:block;margin-top:8px;color:var(--muted)">Este servidor no tiene FFmpeg: el video se publica tal cual.</small>';
  const pl = vd.pulido || (vd.pulido = {estado:'ninguno', progreso:0, mensaje:'', url:'', info:null, transcripcion:null, usar:true, opciones:{...PUL_DEF, subtitulos: cap.subtitulos!==false}});
  const o = pl.opciones;
  const ocupado = pl.estado==='transcribiendo' || pl.estado==='renderizando';
  const chip = (k,v,txt)=>`<button type="button" class="btn-sec" style="padding:5px 10px;font-size:12.5px;${o[k]===v?'border-color:var(--green);background:#F3F5FF;font-weight:700':''}" onclick="pulOpt('${k}','${v}')" ${ocupado?'disabled':''}>${txt}</button>`;
  const chk = (k,txt,extra)=>`<label style="display:inline-flex;align-items:center;gap:6px;font-size:12.5px;margin-right:12px;${extra&&extra.off?'opacity:.55':''}"><input type="checkbox" ${o[k]?'checked':''} onchange="pulOpt('${k}',this.checked)" ${ocupado||(extra&&extra.off)?'disabled':''}>${txt}</label>`;
  const subsOff = cap.subtitulos===false && !(pl.transcripcion && pl.transcripcion.segmentos && pl.transcripcion.segmentos.length);
  const estado = ocupado ? `<div style="margin-top:10px"><span class="rd-spin chico"></span> <b>${esc(pl.mensaje||'Procesando…')}</b> <span id="rd_pul_pct">${pl.progreso||0}%</span>
        <div style="height:8px;border-radius:4px;background:#E5E9F5;margin-top:6px;overflow:hidden"><div id="rd_pul_prog" style="height:100%;width:${pl.progreso||0}%;background:var(--green);transition:width .3s"></div></div>
        <small style="color:var(--muted)">Intro, marca de agua, ${o.subtitulos?'subtítulos, ':''}cierre y volumen normalizado. Según el peso del video puede tomar de 20 s a unos minutos.</small></div>`
    : pl.estado==='error' ? `<div style="margin-top:8px;color:var(--rojo)">⟦i:alerta⟧ ${esc(pl.error||'No se pudo pulir el video')}</div>` : '';
  const listo = pl.estado==='listo' && pl.url;
  const info = pl.info || {};
  const usar = listo ? `<div style="margin-top:10px;padding:8px 10px;border-radius:10px;background:#F3F5FF;display:flex;gap:14px;flex-wrap:wrap;align-items:center">
        <span style="font-weight:700;color:var(--green)">✓ Versión pulida lista</span><small style="color:var(--muted)">${info.ancho||''}×${info.alto||''} · ${Math.round(info.duracion||0)} s · ${Math.round((info.bytes||0)/1048576*10)/10} MB${info.segmentos?' · '+info.segmentos+' subtítulos':''}</small>
        <span style="flex:1"></span>
        <label style="font-size:12.5px"><input type="radio" name="rd_usar" ${pl.usar?'checked':''} onchange="pulUsar(true)"> Publicar la pulida</label>
        <label style="font-size:12.5px"><input type="radio" name="rd_usar" ${!pl.usar?'checked':''} onchange="pulUsar(false)"> Publicar el original</label></div>` : '';
  const segs = (pl.transcripcion && pl.transcripcion.segmentos) || [];
  const editor = (segs.length && !ocupado) ? `<details style="margin-top:10px" ${pl.editorAbierto?'open':''} ontoggle="if(redesSel.video&&redesSel.video.pulido) redesSel.video.pulido.editorAbierto=this.open">
        <summary style="cursor:pointer;font-weight:700;font-size:12.5px">⟦i:lapiz⟧ Corregir subtítulos (${segs.length})</summary>
        <div style="max-height:260px;overflow:auto;margin-top:6px;border:1px solid var(--border);border-radius:10px;padding:6px 8px;background:#fff">
          ${segs.map((sg,i)=>`<div style="display:flex;gap:8px;align-items:center;padding:4px 0;border-bottom:1px solid #E5E9F5"><small style="color:var(--muted);min-width:78px">${fmtT(sg.inicio)}–${fmtT(sg.fin)}</small><input data-seg="${i}" value="${esc(sg.texto)}" style="flex:1;padding:6px 8px;border:1px solid var(--border);border-radius:8px;font-family:inherit;font-size:13px"></div>`).join('')}
        </div>
        <div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap;align-items:center"><button type="button" class="btn-sec" onclick="pulRegenerar()">⟦i:refrescar⟧ Regenerar con mis correcciones</button><small style="color:var(--muted)">Si cambias el texto de una línea, esa línea pierde el resaltado palabra por palabra (no hay tiempos para las palabras nuevas).</small></div>
      </details>` : (pl.transcripcion && pl.transcripcion.sin_audio ? '<small style="display:block;margin-top:6px;color:var(--muted)">El video no trae audio: sin subtítulos; se le puso música de fondo.</small>' : '');
  return `<div style="margin-top:12px;padding:10px 12px;border-radius:12px;border:1px dashed var(--border);background:#fff">
      <div style="font-size:12.5px;font-weight:700">⟦i:destello⟧ Pulir con estilo ⟦MARCA⟧</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;align-items:center"><small style="color:var(--muted);font-weight:700;margin-right:4px">Formato</small>${chip('formato','vertical','Vertical 9:16 · Reels')} ${chip('formato','cuadrado','Cuadrado 1:1')} ${chip('formato','original','Original')}</div>
      <div style="margin-top:8px">${chk('logo','Logo')}${chk('intro','Intro')}${chk('rotulo','Rótulo con el título')}${chk('cierre','Cierre con título y web')}${chk('subtitulos','Subtítulos automáticos', {off: subsOff})}</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;align-items:center"><small style="color:var(--muted);font-weight:700;margin-right:4px">⟦i:musica⟧ Música</small>${chip('musica_modo','auto','Automática')} ${chip('musica_modo','fondo','De fondo')} ${chip('musica_modo','protagonista','Protagonista')} ${chip('musica_modo','no','Sin música')}
        <small style="color:var(--muted);margin-left:4px">${o.musica_modo==='fondo'?'Suave bajo la voz del video (sola si el video es mudo).':o.musica_modo==='protagonista'?'La música manda; el audio original queda de ambiente, bajito.':o.musica_modo==='no'?'Se conserva solo el audio original.':'De fondo si el video trae voz; protagonista si es mudo.'}</small></div>
      ${o.musica_modo!=='no'?`<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;align-items:center"><small style="color:var(--muted);font-weight:700;margin-right:4px">Pista</small>
          <select id="rd_pista" style="padding:6px 10px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:12.5px;max-width:320px" onchange="pulOpt('musica_pista',this.value)" ${ocupado?'disabled':''}><option value="">Original de ⟦MARCA⟧ (sintetizada)</option>${musOpciones(o.musica_pista)}</select>
          ${(mus&&mus.items&&mus.items.length)?'':`<small style="color:var(--muted)">Sin pistas propias: conéctalas en <a href="#" onclick="rdUI('tab','conexiones');return false">Conexiones → Mi música</a>.</small>`}
          ${o.musica_pista&&mus&&(mus.items||[]).some(t=>t.id===o.musica_pista)?`<audio controls preload="none" src="${esc((mus.items.find(t=>t.id===o.musica_pista)||{}).url||'')}" style="height:30px;max-width:260px"></audio>`:(o.musica_pista?'<small style="color:var(--muted)">la torre elige la menos usada de ese género</small>':'')}</div>
        ${o.musica_pista?`<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px"><small style="color:var(--muted);font-weight:700;margin-right:4px">Empieza en el segundo</small><input id="rd_pista_desde" type="number" min="0" max="600" step="0.5" value="${esc(o.musica_desde===''||o.musica_desde==null?musInicioSugerido(o.musica_pista):o.musica_desde)}" onchange="pulOpt('musica_desde',this.value)" style="width:80px;padding:6px 8px;border:1px solid var(--border);border-radius:10px;font-family:inherit;font-size:12.5px" ${ocupado?'disabled':''}><button type="button" class="btn-sec" style="padding:5px 10px;font-size:12px" onclick="pulDesdeReproductor()" title="Pausa el reproductor donde quieras que arranque y pulsa aquí">⟦i:pin⟧ Usar donde está el reproductor</button><small style="color:var(--muted)">${musInicioSugerido(o.musica_pista)>0?'La torre detectó que empieza a sonar a los '+musInicioSugerido(o.musica_pista)+' s.':'Empieza a sonar desde el inicio.'}</small></div><small style="display:block;margin-top:4px;color:var(--muted)">La pista se pone en bucle si es más corta que el video y se corta al terminar, con fundido.</small>`:`<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;align-items:center"><small style="color:var(--muted);font-weight:700;margin-right:4px">Estilo</small>${chip('mood','chill','Chill')} ${chip('mood','energetico','Enérgica')} ${chip('mood','epico','Épica')}</div>`}`:''}
      ${subsOff?'<small style="color:#9A4F08">Subtítulos automáticos apagados: falta OPENAI_API_KEY en este ambiente.</small>':''}
      <div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <button type="button" class="btn-ap" id="rd_pulir" onclick="pulirVideo()" ${ocupado?'disabled':''}>${ocupado?'<span class="rd-spin blanco"></span> Procesando…':(listo?'⟦i:video⟧ Volver a generar':'⟦i:video⟧ Generar versión pulida')}</button>
        <small style="color:var(--muted)">Usa el título de arriba para el rótulo y el cierre. ${o.musica_pista?'Vas a usar tu propia pista: asegúrate de tener licencia para publicarla en Facebook (una canción comercial puede silenciarse o bloquear el post).':'La música es original de ⟦MARCA⟧ (libre de regalías), sin problemas de derechos en Facebook.'}</small>
      </div>
      ${estado}${usar}${editor}
    </div>`;
}
function fmtT(s){ s=Math.max(0,Number(s)||0); const m=Math.floor(s/60), r=s-m*60; return m+':'+(r<10?'0':'')+r.toFixed(1); }
function pulOpt(k, v){ const pl = redesSel.video && redesSel.video.pulido; if(!pl) return; if(k==='musica_pista'){ pl.opciones.musica_pista=v; pl.opciones.musica_desde=''; } else if(k==='formato'||k==='musica_modo'||k==='mood'||k==='musica_desde') pl.opciones[k]=v; else pl.opciones[k]=!!v; renderRedes(); }
function pulUsar(u){ const pl = redesSel.video && redesSel.video.pulido; if(!pl) return; pl.usar=!!u; renderRedes(); mostrarVideoPreview(); }
function mostrarVideoPreview(){
  const v = document.querySelector('#rd_prev video'); const vd = redesSel.video; if(!v || !vd) return;
  const src = (vd.pulido && vd.pulido.usar && vd.pulido.url) ? vd.pulido.url : vd.url;
  if(v.getAttribute('src')!==src){ v.setAttribute('src', src); v.load(); }
}
let pulTimer = null;
async function pulirVideo(segmentos){
  const vd = redesSel.video; if(!vd || !vd.id) return;
  const pl = vd.pulido; const o = pl.opciones;
  const titulo = (document.getElementById('rd_titulo')||{}).value || '';
  pl.estado = (o.subtitulos && !segmentos && !(pl.transcripcion && pl.transcripcion.segmentos)) ? 'transcribiendo' : 'renderizando'; pl.progreso = 0; pl.mensaje = 'Preparando…'; pl.error='';
  renderRedes(); botonesRedes('componiendo');
  const cuerpo = {formato:o.formato, logo:!!o.logo, intro:!!o.intro, cierre:!!o.cierre, rotulo:!!o.rotulo, titulo:titulo, subtitulos:!!o.subtitulos, segmentos: segmentos||null, musica:o.musica_modo!=='no', musica_modo:o.musica_modo||'auto', mood:o.mood||'chill', musica_pista:o.musica_modo!=='no'?(o.musica_pista||''):'', musica_desde:(o.musica_pista&&o.musica_desde!==''&&o.musica_desde!=null)?Number(o.musica_desde):null};
  try{
    const r = await fetch('/admin/api/redes/pichangol/video/'+encodeURIComponent(vd.id)+'/pulir',{method:'POST',headers:headers(),body:JSON.stringify(cuerpo)});
    const j = await r.json().catch(()=>({}));
    if(r.status===401){ salir(); return; }
    if(!r.ok || !j.ok){ pl.estado='error'; pl.error=j.detail||('HTTP '+r.status); renderRedes(); botonesRedes(false); return; }
  }catch(e){ pl.estado='error'; pl.error='No se pudo iniciar (red).'; renderRedes(); botonesRedes(false); return; }
  clearTimeout(pulTimer); sondearPulido();
}
async function sondearPulido(){
  const vd = redesSel.video; if(!vd || !vd.id || !vd.pulido) return;
  const pl = vd.pulido;
  try{
    const r = await fetch('/admin/api/redes/pichangol/video/'+encodeURIComponent(vd.id)+'/estado',{headers:headers()});
    const j = await r.json().catch(()=>({}));
    if(!r.ok){ pl.estado='error'; pl.error=j.detail||('HTTP '+r.status); renderRedes(); botonesRedes(false); return; }
    if(j.transcripcion) pl.transcripcion = j.transcripcion;
    if(j.estado==='transcribiendo' || j.estado==='renderizando'){
      pl.estado=j.estado; pl.progreso=j.progreso||0; pl.mensaje=j.mensaje||'';
      const b=document.getElementById('rd_pul_prog'), t=document.getElementById('rd_pul_pct'); if(b&&t){ b.style.width=pl.progreso+'%'; t.textContent=pl.progreso+'%'; } else renderRedes();
      pulTimer = setTimeout(sondearPulido, 1500); return;
    }
    if(j.estado==='listo' && j.pulido){
      pl.estado='listo'; pl.progreso=100; pl.info=j.pulido_info||{}; pl.usar=true;
      const rv = await fetch('/admin/api/redes/pichangol/video/'+encodeURIComponent(vd.id)+'/archivo?cual=pulido',{headers:headers()});
      if(rv.ok){ const blob = await rv.blob(); if(pl.url) URL.revokeObjectURL(pl.url); pl.url = URL.createObjectURL(blob); }
      renderRedes(); mostrarVideoPreview(); botonesRedes(false); toast('Versión pulida lista'); return;
    }
    if(j.estado==='error'){ pl.estado='error'; pl.error=j.error||'No se pudo pulir'; renderRedes(); botonesRedes(false); return; }
    pulTimer = setTimeout(sondearPulido, 1500);
  }catch(e){ pulTimer = setTimeout(sondearPulido, 2500); }
}
function pulRegenerar(){
  const pl = redesSel.video && redesSel.video.pulido; if(!pl || !pl.transcripcion) return;
  const segs = (pl.transcripcion.segmentos||[]).map((sg,i)=>{ const inp=document.querySelector('input[data-seg="'+i+'"]'); const texto = inp ? inp.value.trim() : sg.texto; const cambiado = texto !== (sg.texto||'').trim(); return {inicio:sg.inicio, fin:sg.fin, texto:texto, palabras: cambiado ? [] : (sg.palabras||[])}; }).filter(x=>x.texto);
  pl.transcripcion = {...pl.transcripcion, segmentos: segs};
  pl.opciones.subtitulos = true;
  pulirVideo(segs);
}
// ── Video: se sube a la torre con barra de progreso; al publicar, la torre lo manda a la página por trozos.
function subirVideoRedes(inp){
  const f = (inp.files||[])[0]; inp.value=''; if(!f) return;
  const ext = (f.name.split('.').pop()||'').toLowerCase(), permitidas = redes.video_extensiones || ['mp4','mov','m4v','webm','avi','mkv','3gp'];
  if(!permitidas.includes(ext)){ toast('Formato no admitido ('+ext+'). Sube un video MP4 o MOV.'); return; }
  const maxMb = redes.video_max_mb || 300;
  if(f.size > maxMb*1048576){ toast('El video pesa '+(f.size/1048576).toFixed(0)+' MB; el máximo es '+maxMb+' MB. Comprímelo o recórtalo.'); return; }
  if(redesSel.video && redesSel.video.url) URL.revokeObjectURL(redesSel.video.url);
  redesSel.video = {nombre:f.name, bytes:f.size, url:URL.createObjectURL(f), estado:'subiendo', pct:0, id:'', dur:0};
  renderRedes();
  // Duración con un <video> aparte (el de la vista previa se re-crea en cada renderRedes).
  const sonda = document.createElement('video'); sonda.preload = 'metadata';
  sonda.onloadedmetadata = ()=>{ if(redesSel.video && redesSel.video.url === sonda.src){ redesSel.video.dur = sonda.duration; renderRedes(); } sonda.removeAttribute('src'); };
  sonda.src = redesSel.video.url;
  const xhr = new XMLHttpRequest();
  xhr.open('POST', '/admin/api/redes/pichangol/video?nombre='+encodeURIComponent(f.name));
  xhr.setRequestHeader('X-Admin-Token', tok()); xhr.setRequestHeader('Content-Type', f.type || 'application/octet-stream');
  xhr.upload.onprogress = e => { if(!e.lengthComputable || !redesSel.video) return; redesSel.video.pct = Math.round(e.loaded*100/e.total); const b=document.getElementById('rd_video_prog'), t=document.getElementById('rd_video_pct'); if(b) b.style.width = redesSel.video.pct+'%'; if(t) t.textContent = redesSel.video.pct+'%'; };
  xhr.onload = () => { if(!redesSel.video) return; let j={}; try{ j=JSON.parse(xhr.responseText||'{}'); }catch(e){} if(xhr.status===401){ salir(); return; } if(xhr.status>=200 && xhr.status<300 && j.ok){ redesSel.video.id=j.video_id; redesSel.video.estado='listo'; redesSel.video.pct=100; redesUI.paso=2; toast('Video listo: elige la música y púlelo'); } else { redesSel.video.estado='error'; redesSel.video.error = j.detail || ('No se pudo subir (HTTP '+xhr.status+')'); } renderRedes(); botonesRedes(false); };
  xhr.onerror = () => { if(!redesSel.video) return; redesSel.video.estado='error'; redesSel.video.error='Se cortó la subida (red). Inténtalo de nuevo.'; renderRedes(); };
  xhr.send(f);
}
function quitarVideoRedes(){
  const v = redesSel.video; if(!v) return;
  if(v.id) fetch('/admin/api/redes/pichangol/video/'+encodeURIComponent(v.id)+'/descartar',{method:'POST',headers:headers()}).catch(()=>{});
  if(v.url) URL.revokeObjectURL(v.url);
  if(v.pulido && v.pulido.url) URL.revokeObjectURL(v.pulido.url);
  clearTimeout(pulTimer);
  redesSel.video = null; redesUI.paso = 1; renderRedes(); autoPrevRedes();
}
let rdSeq = 0;
async function previsualizarRedes(auto){
  const msg = document.getElementById('rd_msg'), est = document.getElementById('rd_prev_estado');
  if(!redesSel.fotos.length){ if(!auto) msg.innerHTML = '<span style="color:var(--rojo)">Elige o sube al menos una foto.</span>'; return; }
  const seq = ++rdSeq; const t0 = Date.now();
  veloPrev(true, 'Componiendo la pieza…'); botonesRedes('componiendo');
  if(est) est.innerHTML = '<span class="rd-spin chico"></span> componiendo…'; if(!auto) msg.innerHTML = '<span class="rd-spin chico"></span> Componiendo…';
  try{
    const r = await fetch('/admin/api/redes/pichangol/previsualizar',{method:'POST',headers:headers(),body:JSON.stringify(cuerpoRedes())});
    const j = await r.json().catch(()=>({}));
    if(seq !== rdSeq) return; // llegó otra más nueva: esa pintará y quitará el velo
    veloPrev(false); botonesRedes(false);
    if(r.ok && j.ok){ redesSel.img = j.imagen; redesSel.ext = j.extension||'jpg'; document.getElementById('rd_prev').innerHTML = `<img src="${j.imagen}" style="max-width:100%;max-height:78vh;display:block">`; botonesRedes(false); if(est) est.textContent = '· '+Math.round(j.bytes/1024)+' KB · '+((Date.now()-t0)/1000).toFixed(1)+' s'; if(!auto) msg.textContent = 'Lista. Revisa y publica o descarga.'; }
    else { if(est) est.textContent = ''; msg.innerHTML = `<span style="color:var(--rojo)">${esc(j.detail||'No se pudo componer')}</span>`; }
  }catch(e){ if(seq !== rdSeq) return; veloPrev(false); botonesRedes(false); if(est) est.textContent = ''; msg.innerHTML = '<span style="color:var(--rojo)">No se pudo componer (red). Inténtalo de nuevo.</span>'; }
}
function descargarRedes(){ if(!redesSel.img) return; const a=document.createElement('a'); a.href=redesSel.img; a.download='pichangol-post-'+Date.now()+'.'+(redesSel.ext||'jpg'); a.click(); }
async function publicarRedes(){
  const esVideo = !!(redesSel.video && redesSel.video.id);
  if(!await modalConfirmar(esVideo ? '¿Publicar este video?' : '¿Publicar esta pieza?', 'Sale ahora en la página de Facebook de ⟦MARCA⟧.', 'Publicar')) return;
  const msg = document.getElementById('rd_msg'); msg.innerHTML = '<span class="rd-spin chico"></span> ' + (esVideo ? 'Subiendo el video a Facebook por partes… puede tardar según su peso.' : 'Publicando en la página… (componiendo la pieza final y subiéndola a Facebook)');
  botonesRedes('publicando'); veloPrev(true, esVideo ? 'Subiendo el video a Facebook…' : 'Publicando en Facebook…');
  try{
    const r = await fetch('/admin/api/redes/pichangol/publicar',{method:'POST',headers:headers(),body:JSON.stringify(cuerpoRedes(true))});
    const j = await r.json().catch(()=>({}));
    if(r.ok && j.ok){ toast(esVideo ? 'Video enviado a Facebook' : 'Publicado en Facebook'); if(esVideo){ if(redesSel.video.url) URL.revokeObjectURL(redesSel.video.url); if(redesSel.video.pulido&&redesSel.video.pulido.url) URL.revokeObjectURL(redesSel.video.pulido.url); redesSel.video=null; } await cargarRedes(); const m2=document.getElementById('rd_msg'); if(m2) m2.innerHTML = esVideo ? `⟦i:check⟧ Video enviado. Facebook lo procesa unos minutos y luego aparece en la página. ${j.url?`<a href="${esc(j.url)}" target="_blank" rel="noopener">Ver el video ↗</a>`:''}` : `⟦i:check⟧ Publicado. ${j.url?`<a href="${esc(j.url)}" target="_blank" rel="noopener">Ver la publicación ↗</a>`:''}`; return; }
    msg.innerHTML = `<span style="color:var(--rojo)">${esc(j.detail||'No se pudo publicar')}</span>`;
  }catch(e){ msg.innerHTML = '<span style="color:var(--rojo)">No se pudo publicar (red). Revisa el historial antes de reintentar.</span>'; }
  veloPrev(false); botonesRedes(false);
}
// ── Navegación: la sección y la subsección viven en la dirección (#cobros/libro),
// así F5, atrás/adelante y un enlace guardado llevan al mismo sitio.
const CARGA_PANE = {recargasQr:()=>cargarRecargasQr(), promosPanel:()=>cargarPromos(), planAcadPanel:()=>cargarPlanAcademia(),
  modeloPanel:()=>cargarModeloNegocio(), tarifasPanel:()=>cargarTarifas(), cargoPanel:()=>cargarCargoServicio(),
  reclamacionesPanel:()=>cargarReclamaciones(), cancelacionesPanel:()=>cargarCancelacionesWeb(), fotosLoc:()=>cargarFotosLocales(),
  empresaPanel:()=>cargarEmpresa(), correosPanel:()=>cargarCorreos(), serviciosPanel:()=>cargarServicios(), redesPanel:()=>cargarRedes(),
  canchasPanel:()=>cargarConsulta('canchas'), reservasPanel:()=>cargarConsulta('reservas')};

function rutaActual(){
  const [sec, sub] = decodeURIComponent(location.hash.slice(1)).split('/');
  return document.getElementById('page-'+sec) ? [sec, sub||''] : ['resumen', ''];
}
// Ir a una sección (y subsección): cambia la dirección y `hashchange` pinta.
function mostrarSeccion(sec, sub){
  const h = '#'+sec+(sub?'/'+sub:'');
  if(location.hash===h) aplicarRuta(); else location.hash = h;
}
function aplicarRuta(){
  if(document.getElementById('app').style.display==='none') return;   // aún en el ingreso
  const [sec, sub] = rutaActual();
  document.querySelectorAll('.page').forEach(p=>{ p.style.display = p.id==='page-'+sec ? 'block' : 'none'; });
  document.getElementById('tbTitle').textContent = TITULOS_SEC[sec] || '';
  document.querySelectorAll('.topnav-tab').forEach(b=>{
    const on = b.dataset.sec===sec;
    b.classList.toggle('on', on);
    if(on){ b.setAttribute('aria-current','page'); centrarEnTira(b); } else b.removeAttribute('aria-current');
  });
  window.scrollTo(0, 0);
  if(sec==='reclamos') setFiltro(Object.keys(SLUG_FILTRO).find(k=>SLUG_FILTRO[k]===sub) ?? filtro);
  mostrarPane(sec, sub);
  if(sec==='disputas') cargarDisputas();
  if(sec==='identidad') cargarDni();
  if(sec==='pruebas') cargarSeguridad();
}
// Lista + detalle (Cobros, Operación, Comunicación…): muestra el rubro `sub`; sin él, el
// que ya estaba elegido, y completa la dirección sin sumar un paso al historial.
function mostrarPane(sec, sub){
  const page = document.getElementById('page-'+sec), items = [...page.querySelectorAll('.md-item[data-sub]')];
  if(!items.length) return;
  const it = items.find(b=>b.dataset.sub===sub) || items.find(b=>b.classList.contains('on')) || items[0];
  page.querySelectorAll('.md-pane').forEach(p=>{ p.style.display = p.id===it.dataset.pane ? 'block' : 'none'; });
  items.forEach(b=>{ b.classList.toggle('on', b===it); if(b===it) b.setAttribute('aria-current','true'); else b.removeAttribute('aria-current'); });
  centrarEnTira(it);
  if(it.dataset.sub!==sub) history.replaceState(null, '', '#'+sec+'/'+it.dataset.sub);
  const carga = CARGA_PANE[it.dataset.pane]; if(carga) carga();
}
// En el celular el menú y los rubros son tiras que se deslizan: deja el activo a la vista.
function centrarEnTira(el){
  const t = el.closest('.nav,.md-list'); if(!t || t.scrollWidth<=t.clientWidth) return;
  t.scrollLeft += el.getBoundingClientRect().left - t.getBoundingClientRect().left - (t.clientWidth-el.offsetWidth)/2;
}
// Marca si a una tira le queda contenido a la izquierda / derecha (sombra que invita a deslizar).
function marcarTira(t){
  t.classList.toggle('mas-izq', t.scrollLeft>4);
  t.classList.toggle('mas-der', t.scrollLeft+t.clientWidth < t.scrollWidth-4);
}
window.addEventListener('hashchange', aplicarRuta);
document.querySelectorAll('.nav,.md-list').forEach(t=>{
  t.addEventListener('scroll', ()=>marcarTira(t), {passive:true});
  new ResizeObserver(()=>marcarTira(t)).observe(t);
});
document.addEventListener('click', e=>{ const b = e.target.closest('.md-item[data-sub]'); if(b) mostrarSeccion(b.closest('.page').id.slice(5), b.dataset.sub); });
function actualizarTodo(){ cargar(); cargarLiquidaciones(); cargarDisputas(); cargarPendientes(); aplicarRuta(); }

// ── Resumen: cifras del marketplace, colas por atender y actividad reciente ──
const kpi = {reclamosPend:null, activas:null, liqTotal:null, liqN:null, liqAtras:null, disputas:null,
  recargas:null, libro:null, cancelaciones:null, correos:null};
const actividad = {};   // cola → [{t: ISO, texto, sec, sub}]
// Colas de trabajo: [cifra, ícono, singular, plural, sección, subsección]
const COLAS = [
  ['reclamosPend','portapapeles','reclamo de propiedad por aprobar','reclamos de propiedad por aprobar','reclamos','por-aprobar'],
  ['liqAtras','reloj','liquidación atrasada','liquidaciones atrasadas','liquidaciones',''],
  ['disputas','balanza','disputa abierta','disputas abiertas','disputas',''],
  ['libro','libro','hoja del Libro de Reclamaciones por responder','hojas del Libro de Reclamaciones por responder','cobros','libro'],
  ['cancelaciones','deshacer','cancelación web con dinero por devolver o descontar','cancelaciones web con dinero por devolver o descontar','cobros','cancelaciones'],
  ['recargas','celular','recarga por QR por verificar','recargas por QR por verificar','cobros','recargas'],
  ['correos','correo','correo de pago que no salió','correos de pago que no salieron','comunicacion','correos'],
];
const ICO = {portapapeles:'⟦i:portapapeles⟧', reloj:'⟦i:reloj⟧', balanza:'⟦i:balanza⟧', libro:'⟦i:libro⟧', deshacer:'⟦i:deshacer⟧',
  celular:'⟦i:celular⟧', correo:'⟦i:correo⟧', check:'⟦i:check⟧', billete:'⟦i:billete⟧'};
function renderResumen(){
  const v = x => x==null ? '…' : x;
  const tarjeta = (ico, valor, txt, sec, sub, urge) => `<button type="button" class="kpi${urge?' urge':''}" onclick="mostrarSeccion('${sec}','${sub||''}')">
      <span class="ki">${ICO[ico]}</span><span class="kv">${valor}</span><span class="kl">${txt}</span></button>`;
  const plata = kpi.liqTotal===null ? '…' : (Object.keys(kpi.liqTotal).length ? Object.entries(kpi.liqTotal).map(([m,n])=>`<span>${dinero(n,m)}</span>`).join('') : dinero(0,'PEN'));
  document.getElementById('kpis').innerHTML =
    tarjeta('portapapeles', v(kpi.reclamosPend), 'Reclamos por aprobar', 'reclamos', 'por-aprobar', kpi.reclamosPend>0)
    + tarjeta('check', v(kpi.activas), 'Canchas activadas', 'reclamos', 'activadas')
    + tarjeta('billete', plata, (kpi.liqN===null?'Por liquidar a dueños':(kpi.liqN===1?'1 pago por liquidar':kpi.liqN+' pagos por liquidar'))
        + (kpi.liqAtras?` · <b>${kpi.liqAtras} atrasado${kpi.liqAtras===1?'':'s'}</b>`:''), 'liquidaciones', '', kpi.liqAtras>0)
    + tarjeta('balanza', v(kpi.disputas), 'Disputas abiertas', 'disputas', '', kpi.disputas>0);
  document.getElementById('kpis2').innerHTML =
    tarjeta('celular', v(kpi.recargas), 'Recargas QR pendientes', 'cobros', 'recargas', kpi.recargas>0)
    + tarjeta('libro', v(kpi.libro), 'Libro de Reclamaciones por atender', 'cobros', 'libro', kpi.libro>0)
    + tarjeta('deshacer', v(kpi.cancelaciones), 'Cancelaciones web pendientes', 'cobros', 'cancelaciones', kpi.cancelaciones>0)
    + tarjeta('correo', v(kpi.correos), 'Correos fallidos', 'comunicacion', 'correos', kpi.correos>0);
  const pend = COLAS.filter(c=>kpi[c[0]]>0), cargando = COLAS.some(c=>kpi[c[0]]===null);
  document.getElementById('pendientes').innerHTML = `<h2>Pendientes inmediatos</h2>` + (pend.length
    ? pend.map(([k,ico,uno,varios,sec,sub])=>`<a class="res-fila" href="#${sec}${sub?'/'+sub:''}">${ICO[ico]}<span><b>${kpi[k]}</b> ${kpi[k]===1?uno:varios}</span><i>Atender</i></a>`).join('')
    : `<div class="res-vacio">${cargando?'Revisando las colas…':ICO.check+' Todo al día: no hay colas por atender.'}</div>`);
  const act = Object.values(actividad).flat().filter(a=>a.t).sort((a,b)=>new Date(b.t)-new Date(a.t)).slice(0,7);
  document.getElementById('actividad').innerHTML = `<h2>Actividad reciente</h2>` + (act.length
    ? act.map(a=>`<a class="res-fila" href="#${a.sec}${a.sub?'/'+a.sub:''}">${ICO[a.ico]}<span>${esc(a.texto)}<small>${fmtFecha(a.t)}</small></span></a>`).join('')
    : '<div class="res-vacio">Aún no hay movimiento en las colas.</div>');
  const badge = (sec, n) => { const b = document.querySelector('.topnav-tab[data-sec="'+sec+'"]'); if(!b) return;
    let s = b.querySelector('.badge'); if(!n){ if(s) s.remove(); return; }
    if(!s){ s = document.createElement('span'); s.className = 'badge'; b.appendChild(s); } s.textContent = n>99?'99+':n; };
  badge('reclamos', kpi.reclamosPend); badge('disputas', kpi.disputas); badge('liquidaciones', kpi.liqAtras);
  badge('cobros', (kpi.recargas||0)+(kpi.libro||0)+(kpi.cancelaciones||0)); badge('comunicacion', kpi.correos);
}
// Cada cola avisa su conteo y sus últimos movimientos; una que falla no frena a las demás.
function anotarCola(k, n, ico, items){ kpi[k] = n; if(items) actividad[k] = items.map(x=>({ico, ...x})); renderResumen(); }
const colaRecargas = j => anotarCola('recargas', j.pendientes||0, 'celular', (j.solicitudes||[]).map(s=>({t:s.creado_en,
  texto:'Recarga por QR de '+dinero(s.monto_soles, s.moneda)+' · '+s.email, sec:'cobros', sub:'recargas'})));
const colaLibro = j => anotarCola('libro', j.pendientes||0, 'libro', (j.reclamaciones||[]).map(h=>({t:h.fecha,
  texto:((h.detalle||{}).tipo||'Hoja')+' '+(h.numero||'')+' · '+((h.consumidor||{}).nombre||''), sec:'cobros', sub:'libro'})));
const colaCancelaciones = j => anotarCola('cancelaciones', j.pendientes||0, 'deshacer', (j.cancelaciones||[]).map(c=>({t:c.creado_en,
  texto:'Reserva cancelada · '+(c.club||c.cancha||'Cancha')+' · '+dinero(c.monto, c.moneda), sec:'cobros', sub:'cancelaciones'})));
const colaCorreos = j => anotarCola('correos', (j.cuenta||{}).fallo||0, 'correo', (j.ultimos||[]).filter(m=>m.estado==='fallo').map(m=>({t:m.creado,
  texto:'Correo sin entregar a '+(m.para||'')+' · '+(m.asunto||''), sec:'comunicacion', sub:'correos'})));
async function cargarPendientes(){
  await Promise.all([['/pagos/recargas-qr', colaRecargas], ['/admin/api/reclamaciones', colaLibro],
    ['/pagos/cancelaciones-web', colaCancelaciones], ['/admin/api/correos', colaCorreos]].map(async ([url, pon])=>{
      try{ const r = await fetch(url,{headers:headers(), cache:'no-store'}); if(r.ok) pon(await r.json()); }catch(e){}
    }));
  const on = document.querySelector('.nav .on'); if(on) centrarEnTira(on);  // los contadores ensancharon la tira
}

const TITULOS_SEC = {resumen:'Resumen', reclamos:'Reclamos', operacion:'Operación', cobros:'Cobros',
  liquidaciones:'Liquidaciones', disputas:'Disputas', identidad:'Identidad', consultas:'Consultas',
  comunicacion:'Comunicación', pruebas:'Pruebas'};

// ── Seguridad de la torre (2.º paso, dispositivos, bitácora de accesos) ────
async function cargarSeguridad(){
  const box = document.getElementById('seguridad'); if(!box) return;
  const r = await fetch('/admin/api/seguridad',{headers:headers()});
  if(r.status===401){ salir(); return; }
  if(!r.ok){ box.innerHTML=''; return; }
  const g = await r.json();
  const yo = g.usuarios.find(u=>u.correo===g.yo);
  const fecha = ts => ts ? new Date(ts*1000).toLocaleString(IDIOMA,{dateStyle:'short',timeStyle:'short'}) : '—';
  const EV = {login_ok:'⟦i:check⟧ Ingreso', clave_ok:'⟦i:llave⟧ Contraseña OK', clave_mala:'⟦i:x_circulo⟧ Contraseña incorrecta', '2fa_mal':'⟦i:x_circulo⟧ Código incorrecto',
    bloqueado:'⟦i:bloqueo⟧ Bloqueado por intentos', enrolado:'⟦i:celular⟧ Activó 2 pasos', '2fa_restablecido':'⟦i:refrescar⟧ 2 pasos restablecido',
    recuperacion_nueva:'⟦i:recibo⟧ Códigos nuevos', dispositivos_olvidados:'⟦i:celular⟧ Dispositivos olvidados'};
  const estado = !g.dos_pasos
    ? `<div class="row" style="color:#9A4F08"><b>⟦i:alerta⟧ Verificación en dos pasos APAGADA</b> (ADMIN_2FA=0 en Railway). Solo se pide contraseña.</div>`
    : g.token_clasico
      ? `<div class="row" style="color:#9A4F08">Entraste con el <b>token de administrador</b> (sin 2.º paso). Úsalo solo para emergencias; para operar, entra con tu usuario.</div>`
      : yo && yo.enrolado
        ? `<div class="row">⟦i:check⟧ Tu cuenta <b>${esc(g.yo)}</b> tiene la verificación en dos pasos activa desde ${fecha(yo.desde)} · códigos de recuperación disponibles: <b>${yo.recuperacion_restantes}</b>.</div>
           <div class="actions" style="flex-wrap:wrap;gap:8px">
             <button class="btn-sec" onclick="segRecuperacion()">⟦i:recibo⟧ Generar códigos de recuperación nuevos</button>
             <button class="btn-sec" onclick="segOlvidar()">⟦i:celular⟧ Olvidar mis dispositivos de confianza</button>
           </div>`
        : `<div class="row">Tu cuenta <b>${esc(g.yo)}</b> aún no activó el 2.º paso: se te pedirá en tu próximo ingreso.</div>`;
  const filas = g.usuarios.map(u=>`<tr><td style="padding:6px 8px;border-top:1px solid var(--border)">${esc(u.correo)}</td>
      <td style="padding:6px 8px;border-top:1px solid var(--border)">${u.enrolado?'⟦i:check⟧ activo desde '+fecha(u.desde):'⟦i:reloj⟧ pendiente'}</td>
      <td style="padding:6px 8px;border-top:1px solid var(--border);text-align:right">${u.enrolado?`<button class="btn-rc" style="padding:4px 10px;font-size:12px" onclick="segRestablecer(${jsa(u.correo)})">Restablecer 2 pasos</button>`:''}</td></tr>`).join('');
  const accesos = (g.accesos||[]).slice(0,25).map(a=>`<tr><td style="padding:4px 8px;border-top:1px solid var(--border);white-space:nowrap">${fecha(a.ts)}</td>
      <td style="padding:4px 8px;border-top:1px solid var(--border)">${EV[a.evento]||esc(a.evento)}</td>
      <td style="padding:4px 8px;border-top:1px solid var(--border)">${esc(a.usuario||'—')}</td>
      <td style="padding:4px 8px;border-top:1px solid var(--border);color:var(--muted)">${esc(a.ip)} ${esc(a.detalle||'')}</td></tr>`).join('');
  box.innerHTML = `<div class="card"><div class="top"><h3>⟦i:candado⟧ Seguridad de la torre</h3></div>
    <div class="row" style="color:var(--muted)">Ingreso con usuario + contraseña + código de app autenticadora (Google/Microsoft Authenticator, Authy). Sesión de ${g.sesion_horas} h; "confiar en este dispositivo" evita el código por ${g.dispositivo_dias} días. Los usuarios se administran en Railway (<code>ADMIN_PANEL_USUARIOS</code>).</div>
    ${estado}
    <div class="row" style="margin-top:12px"><b>Operadores</b></div>
    <table style="width:100%;border-collapse:collapse;font-size:13px"><tbody>${filas||'<tr><td style="padding:6px 8px;color:var(--muted)">Sin usuarios configurados.</td></tr>'}</tbody></table>
    <div class="row" style="margin-top:12px"><b>Últimos accesos</b> <small style="color:var(--muted)">(los 25 más recientes)</small></div>
    <div style="max-height:280px;overflow:auto"><table style="width:100%;border-collapse:collapse;font-size:12.5px"><tbody>${accesos||'<tr><td style="padding:6px 8px;color:var(--muted)">Aún no hay accesos registrados.</td></tr>'}</tbody></table></div>
  </div>`;
}
async function segRestablecer(correo){
  if(!await modalConfirmar('¿Restablecer la verificación en dos pasos?', correo+' tendrá que volver a escanear el QR en su próximo ingreso; sus códigos de recuperación y dispositivos de confianza dejan de valer.', 'Restablecer', {peligro:true})) return;
  const r = await fetch('/admin/api/seguridad/2fa/restablecer',{method:'POST',headers:headers(),body:JSON.stringify({correo})});
  toast(r.ok ? 'Listo: '+correo+' volverá a enrolar su app.' : 'No se pudo restablecer.');
  cargarSeguridad();
}
async function segRecuperacion(){
  const codigo = await modalConfirmar('Generar códigos de recuperación', 'Los códigos anteriores dejan de valer.', 'Generar códigos', {campo:{etiqueta:'Código actual de tu app autenticadora', numerico:true}});
  if(!codigo) return;
  const r = await fetch('/admin/api/seguridad/2fa/recuperacion',{method:'POST',headers:headers(),body:JSON.stringify({codigo})});
  const j = await r.json().catch(()=>({}));
  if(!r.ok){ toast(r.status===401?'Código incorrecto.':'No se pudo generar.'); return; }
  recCodigos = j.recuperacion||[];
  await modalAviso('Tus códigos de recuperación nuevos', 'Guárdalos ahora: no se vuelven a mostrar. Se descargará también un archivo de texto.', recCodigos.join('\n'));
  descargarRec();
  cargarSeguridad();
}
async function segOlvidar(){
  if(!await modalConfirmar('¿Olvidar tus dispositivos de confianza?', 'La próxima vez, en cada navegador, se pedirá el código otra vez.', 'Olvidar', {peligro:true})) return;
  const r = await fetch('/admin/api/seguridad/dispositivos/olvidar',{method:'POST',headers:headers()});
  if(r.ok) localStorage.removeItem('pichangol_admin_dev');
  toast(r.ok?'Dispositivos olvidados.':'No se pudo.');
  cargarSeguridad();
}

// --- Libro de Reclamaciones ------------------------------------------------------
async function cargarReclamaciones(){
  const box = document.getElementById('reclamacionesPanel');
  if(!LISTAS.libro) box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/admin/api/reclamaciones',{headers:headers(), cache:'no-store'});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json(), hs = j.reclamaciones||[];
    colaLibro(j);
    const con = h => h.consumidor||{}, det = h => h.detalle||{}, bien = h => h.bien||{};
    const tarjeta = h => `
      <div class="card" style="margin-bottom:12px;${h.estado==='pendiente'?'border-left:4px solid #9A4F08':''}">
        <div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <div style="font-weight:800;font-size:15px">${esc(h.numero)} · ${esc(det(h).tipo)}</div>
          <div style="color:#5A6278;font-size:12.5px">${fmtFecha(h.fecha)} · <b>${esc(h.estado)}</b></div>
        </div>
        <div style="font-size:13px;margin-top:6px;overflow-wrap:anywhere">
          <b>Consumidor:</b> ${esc(con(h).nombre)} · DNI/CE ${esc(con(h).doc)} ·
          <a href="mailto:${esc(con(h).email)}">${esc(con(h).email)}</a>
          ${con(h).tel?(' · '+esc(con(h).tel)):''}${con(h).menor==='Sí'?' · <b>menor de edad</b>':''}</div>
        <div style="font-size:13px;margin-top:4px;overflow-wrap:anywhere"><b>Bien:</b> ${esc(bien(h).tipo)}${bien(h).monto?(' · monto '+esc(bien(h).monto)):''}${bien(h).desc?(' · '+esc(bien(h).desc)):''}</div>
        <div style="font-size:13px;margin-top:6px;white-space:pre-wrap;overflow-wrap:anywhere"><b>Detalle:</b> ${esc(det(h).detalle)}</div>
        <div style="font-size:13px;margin-top:4px;white-space:pre-wrap;overflow-wrap:anywhere"><b>Pedido:</b> ${esc(det(h).pedido)}</div>
        ${h.estado==='pendiente' ? `
        <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input id="resp${h.id}" placeholder="Respuesta dada al consumidor (resumen)" aria-label="Respuesta dada al consumidor"
            style="flex:1;min-width:min(240px,100%);padding:8px;border:1px solid var(--border);border-radius:8px">
          <button class="btn-ap" onclick="atenderReclamacion(${Number(h.id)})">⟦i:check⟧ Marcar atendida</button>
        </div>` : `<div style="font-size:12.5px;color:#5A6278;margin-top:6px">Atendida ${fmtFecha(h.respondida_en)}${h.respuesta?(' · '+esc(h.respuesta)):''}</div>`}
      </div>`;
    listaTorre('libro', {cont:box, items:hs, unidad:['hoja','hojas'], porPagina:10, buscar:'Buscar por número, nombre, documento o detalle',
      texto:h=>[h.numero, con(h).nombre, con(h).doc, con(h).email, con(h).tel, bien(h).tipo, bien(h).desc, det(h).tipo, det(h).detalle, det(h).pedido, h.respuesta].join(' '),
      filtros:[{id:'estado', etiqueta:'Todos los estados', opciones:opcionesDe(hs, h=>h.estado==='pendiente'?'pendiente':'atendida', {pendiente:'Por atender', atendida:'Atendidas'}),
        pasa:(h,v)=>(h.estado==='pendiente')===(v==='pendiente')}],
      vacio:'<div class="empty">Sin hojas de reclamación. Se registran desde el <a href="/libro-de-reclamaciones" target="_blank" rel="noopener">Libro de Reclamaciones</a> de la web.</div>',
      pintar:pag=>`<div class="row" style="margin-bottom:10px">${j.pendientes||0} por atender. Plazo legal: 15 días hábiles desde la fecha.</div>`+pag.map(tarjeta).join('')});
  }catch(e){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; }
}
async function atenderReclamacion(id){
  const respuesta = (document.getElementById('resp'+id)||{}).value||'';
  if(!await modalConfirmar('¿Marcar la hoja como atendida?', 'Recuerda enviar la respuesta formal al correo del consumidor.', 'Marcar atendida')) return;
  const r = await fetch('/admin/api/reclamaciones/'+id+'/atender',{method:'POST',headers:headers(),
    body:JSON.stringify({respuesta})});
  if(r.status===401){ salir(); return; }
  if(r.ok){ toast('Hoja atendida'); await cargarReclamaciones(); }
  else toast('No se pudo guardar');
}
async function cargarCancelacionesWeb(){
  const box = document.getElementById('cancelacionesPanel');
  if(!LISTAS.cancelaciones) box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/pagos/cancelaciones-web',{headers:headers(), cache:'no-store'});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json(), cs = j.cancelaciones||[];
    colaCancelaciones(j);
    const ETQ = {reembolsado:['Reembolso de la pasarela hecho','#16804A'], saldo:['Devuelto a su saldo ⟦MARCA⟧','#16804A'], reembolsado_manual:['Devuelto a mano','#16804A'], manual:['Devolver a mano (pagó en el app)','#9A4F08'],
                 fallo:['La pasarela rechazó el reembolso: devolver a mano','#C13515'], sin_reembolso:['Sin devolución (canceló tarde)','#5A6278'], no_aplica:['Pagaba en la cancha · sin costo','#5A6278'], bono:['Volvió a su bono','#16804A']};
    const mon = c => dinero(c.monto, c.moneda);
    const porDevolver = c => c.reembolso==='manual'||c.reembolso==='fallo';
    const porDescontar = c => (c.deuda_dueno_centimos||0)>0 && !c.deuda_resuelta;
    const tarjeta = c => {
      const pendRe = porDevolver(c), pendDe = porDescontar(c), et = ETQ[c.reembolso]||[c.reembolso,'#5A6278'];
      return `<div class="card" style="margin-bottom:12px;overflow-wrap:anywhere;${(pendRe||pendDe)?'border-left:4px solid #9A4F08':''}">
        <div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <div style="font-weight:800;font-size:15px">${esc(c.cancha||'Cancha')}${c.club?(' · '+esc(c.club)):''} · ${esc(c.fecha)} ${esc(c.hora_inicio)}–${esc(c.hora_fin)}${c.turnos>1?(' · '+Number(c.turnos)+' turnos'):''}</div>
          <div style="color:#5A6278;font-size:12.5px">${fmtFecha(c.creado_en)} · canceló ${Number(c.horas_antes||0).toFixed(1)} h antes</div>
        </div>
        <div style="font-size:13px;margin-top:6px"><b>Jugador:</b> <a href="mailto:${esc(c.usuario)}">${esc(c.usuario)}</a> · <b>Monto:</b> ${mon(c)}${c.pagado?'':' (no pagado)'}
          · <b>Dueño:</b> ${esc(c.dueno||'—')} · <b>Ref:</b> <code>${esc(c.ref)}</code>${c.refund_id?(' · reembolso <code>'+esc(c.refund_id)+'</code>'):''}</div>
        <div style="font-size:13px;margin-top:6px"><span style="font-weight:800;color:${et[1]}">● ${esc(et[0])}</span>${c.detalle?(' · <span style="color:#C13515">'+esc(c.detalle)+'</span>'):''}
          ${c.resuelto_en?(' · devuelto '+fmtFecha(c.resuelto_en)+(c.referencia?(' · '+esc(c.referencia)):'')):''}</div>
        ${(c.deuda_dueno_centimos||0)>0 ? `<div style="font-size:13px;margin-top:6px;color:${c.deuda_resuelta?'#16804A':'#C13515'}"><b>Deuda del dueño:</b> ${dinero(c.deuda_dueno_centimos/100, c.moneda)} — ya se le había liquidado esta reserva${c.deuda_resuelta?(' · descontada '+fmtFecha(c.deuda_resuelta_en)+(c.deuda_referencia?(' · '+esc(c.deuda_referencia)):'')):': descontar en su siguiente liquidación'}</div>`:''}
        ${(pendRe||pendDe) ? `<div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input id="refc${c.id}" placeholder="Nº de operación / nota" aria-label="Número de operación o nota" style="flex:1;min-width:min(220px,100%);padding:8px;border:1px solid var(--border);border-radius:8px">
          ${pendRe?`<button class="btn-ap" onclick="resolverCancelacion(${Number(c.id)},'devuelto')">⟦i:check⟧ Marcar devuelto (${mon(c)})</button>`:''}
          ${pendDe?`<button class="btn-ap" onclick="resolverCancelacion(${Number(c.id)},'descontado')">⟦i:menos⟧ Marcar deuda descontada</button>`:''}
        </div>`:''}
      </div>`;};
    listaTorre('cancelaciones', {cont:box, items:cs, unidad:['cancelación','cancelaciones'], porPagina:15, buscar:'Buscar por local, jugador, dueño o referencia',
      texto:c=>[c.cancha, c.club, c.usuario, c.dueno, c.ref, c.refund_id, c.fecha, c.referencia].join(' '),
      filtros:[{id:'estado', etiqueta:'Todos los estados', opciones:opcionesDe(cs, c=>porDevolver(c)||porDescontar(c)?'pend':'listo', {pend:'Por atender', listo:'Resueltas'}),
          pasa:(c,v)=>(porDevolver(c)||porDescontar(c))===(v==='pend')},
        {id:'moneda', etiqueta:'Todos los países', opciones:opcionesDe(cs, c=>monedaIso(c.moneda), nombreMoneda), pasa:(c,v)=>monedaIso(c.moneda)===v}],
      vacio:'<div class="empty">Sin cancelaciones desde la web todavía. Aparecen cuando un jugador cancela en Mis reservas o en su comprobante.</div>',
      pintar:pag=>`<div class="row" style="margin-bottom:10px">${j.pendientes||0} por atender. Lo pagado en la web se reembolsa solo; lo pagado en el app o lo que la pasarela rechazó se devuelve a mano.</div>`+pag.map(tarjeta).join('')});
  }catch(e){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; }
}
async function resolverCancelacion(id, accion){
  const referencia = (document.getElementById('refc'+id)||{}).value||'';
  if(!await modalConfirmar(accion==='devuelto' ? '¿Ya devolviste el dinero?' : '¿Ya descontaste la deuda?',
    accion==='devuelto' ? 'Confirma solo si la transferencia al jugador ya salió: la torre no mueve plata, solo deja constancia.' : 'Confirma solo si ya la descontaste en la liquidación del dueño.',
    accion==='devuelto' ? 'Sí, ya lo devolví' : 'Sí, ya la desconté')) return;
  const r = await fetch('/pagos/cancelaciones-web/'+id+'/resolver',{method:'POST',headers:headers(),body:JSON.stringify({accion, referencia})});
  if(r.status===401){ salir(); return; }
  const j = r.ok ? await r.json() : {ok:false};
  if(j.ok){ toast('Guardado'); await cargarCancelacionesWeb(); } else toast('No se pudo guardar');
}
// --- Recargas por QR (Yape directo): el operador verifica y aprueba -------------
async function cargarRecargasQr(){
  const box = document.getElementById('recargasQr');
  if(!LISTAS.recargas) box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/pagos/recargas-qr',{headers:headers(), cache:'no-store'});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json(), sols = j.solicitudes||[];
    colaRecargas(j);
    const EST = {pendiente:'Por verificar', aprobada:'Aprobada', rechazada:'Rechazada'};
    const tarjeta = s => { const foto = urlSegura(s.foto_url && String(s.foto_url)); return `
      <div class="card" style="margin-bottom:12px">
        <div style="display:flex;gap:14px;align-items:flex-start;flex-wrap:wrap">
          ${s.foto_url && foto
            ? `<a href="${esc(foto)}" target="_blank" rel="noopener" title="Ver constancia completa">
                 <img src="${esc(foto)}" alt="Constancia de pago" loading="lazy" style="width:110px;height:140px;object-fit:cover;border-radius:10px;border:1px solid var(--border)"></a>`
            : `<div style="width:110px;height:140px;border-radius:10px;background:#F6F8FC;display:flex;align-items:center;justify-content:center;color:#5A6278;font-size:12px">sin<br>constancia</div>`}
          <div style="flex:1;min-width:min(220px,100%)">
            <div style="font-weight:800;font-size:16px;overflow-wrap:anywhere">${dinero(s.monto_soles, s.moneda)} · ${esc(s.email)}</div>
            <div style="color:#5A6278;font-size:12.5px;margin-top:2px">
              ${fmtFecha(s.creado_en)} · <b>${esc(EST[s.estado]||s.estado)}</b>${s.motivo?(' · '+esc(String(s.motivo).replaceAll('_',' '))):''}</div>
            ${s.estado==='pendiente' ? `
            <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <button class="btn-ap" onclick="resolverRecargaQr(${Number(s.id)},'aprobar')">⟦i:check⟧ Aprobar (verifiqué el pago)</button>
              <select id="motivoRq${s.id}" aria-label="Motivo del rechazo" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
                <option value="no_llego">No llegó el pago</option>
                <option value="monto_no_coincide">Monto no coincide</option>
                <option value="constancia_ilegible">Constancia ilegible</option>
              </select>
              <button class="btn-rc" onclick="resolverRecargaQr(${Number(s.id)},'rechazar')">Rechazar</button>
            </div>` : ''}
          </div>
        </div>
      </div>`; };
    listaTorre('recargas', {cont:box, items:sols, unidad:['solicitud','solicitudes'], porPagina:15, buscar:'Buscar por correo',
      texto:s=>s.email+' '+s.estado, filtros:[{id:'estado', etiqueta:'Todos los estados', opciones:opcionesDe(sols, s=>s.estado, EST), pasa:(s,v)=>s.estado===v}],
      vacio:'<div class="empty">Sin solicitudes de recarga por QR. Aparecen cuando un usuario paga al QR y sube su constancia.</div>',
      pintar:pag=>pag.map(tarjeta).join('')});
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
async function resolverRecargaQr(id, accion){
  let body = '{}';
  if(accion==='rechazar'){
    const sel = document.getElementById('motivoRq'+id);
    body = JSON.stringify({motivo: sel ? sel.value : 'no_llego'});
  } else if(!await modalConfirmar('¿Aprobar la recarga?', 'El saldo se acredita al instante. Confirma que el pago llegó y que el monto coincide.', 'Aprobar recarga')){
    return;
  }
  const r = await fetch('/pagos/recarga-qr/'+id+'/'+accion,
    {method:'POST',headers:headers(),body:body});
  if(r.ok){ toast(accion==='aprobar'?'Recarga acreditada':'Recarga rechazada'); cargarRecargasQr(); } else toast('No se pudo ('+r.status+').');
}

// --- Promociones: bono de recarga (config) + cupones de saldo -------------------
async function cargarPromos(){
  const box = document.getElementById('promosPanel');
  if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const [rb, rc] = await Promise.all([
      fetch('/pagos/promos/admin',{headers:headers()}),
      fetch('/pagos/cupones',{headers:headers()}),
    ]);
    if(!rb.ok || !rc.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const b = await rb.json();
    const cupones = (await rc.json()).cupones||[];
    box.innerHTML = `
      <div class="card" style="margin-bottom:12px">
        <div style="font-weight:800;font-size:15px;margin-bottom:4px">⟦i:regalo⟧ Bono de recarga</div>
        <div style="color:#5A6278;font-size:12.5px;margin-bottom:10px">
          "Recarga S/ ${b.min} o más y te regalamos ${b.pct}% extra (máx S/ ${b.tope})".
          Lo paga ⟦MARCA⟧. <b>0% = promo apagada.</b></div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:end">
          <label style="font-size:12px">% extra<br>
            <input id="promoPct" type="number" min="0" max="100" step="1" value="${b.pct}"
              style="width:90px;padding:8px;border-radius:10px;border:1px solid var(--border)"></label>
          <label style="font-size:12px">Recarga mínima (S/)<br>
            <input id="promoMin" type="number" min="0" step="1" value="${b.min}"
              style="width:110px;padding:8px;border-radius:10px;border:1px solid var(--border)"></label>
          <label style="font-size:12px">Tope del bono (S/)<br>
            <input id="promoTope" type="number" min="0" step="1" value="${b.tope}"
              style="width:110px;padding:8px;border-radius:10px;border:1px solid var(--border)"></label>
          <button class="btn-ap" onclick="guardarPromoBono()">Guardar</button>
        </div>
      </div>
      <div class="card">
        <div style="font-weight:800;font-size:15px;margin-bottom:4px">⟦i:bono⟧ Cupones de saldo</div>
        <div style="color:#5A6278;font-size:12.5px;margin-bottom:10px">Para campañas con
          academias, sorteos o disculpas. Un canje por usuario por cupón.</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin-bottom:12px">
          <label style="font-size:12px">Código (vacío = automático)<br>
            <input id="cupCod" placeholder="BIENVENIDA"
              style="width:150px;padding:8px;border-radius:10px;border:1px solid var(--border)"></label>
          <label style="font-size:12px">Valor (S/)<br>
            <input id="cupVal" type="number" min="1" max="500" value="10"
              style="width:90px;padding:8px;border-radius:10px;border:1px solid var(--border)"></label>
          <label style="font-size:12px">Usos máx.<br>
            <input id="cupUsos" type="number" min="1" max="10000" value="100"
              style="width:90px;padding:8px;border-radius:10px;border:1px solid var(--border)"></label>
          <button class="btn-ap" onclick="crearCupon()">Crear cupón</button>
        </div>
        ${cupones.length ? cupones.map(c=>`
          <div style="display:flex;gap:10px;align-items:center;padding:8px 0;border-top:1px solid var(--border);flex-wrap:wrap">
            <b style="font-family:monospace">${esc(c.codigo)}</b>
            <span>S/ ${Number(c.valor_soles).toFixed(2)}</span>
            <span style="color:#5A6278;font-size:12.5px">${c.usados}/${c.usos_max} usados</span>
            <span style="font-size:12px;font-weight:700;color:${c.activo?'var(--bosque)':'#5A6278'}">${c.activo?'activo':'desactivado'}</span>
            ${c.activo?`<button class="btn-rc" onclick="desactivarCupon(${jsa(c.codigo)})">Desactivar</button>`:''}
          </div>`).join('') : '<div style="color:#5A6278">Aún no hay cupones.</div>'}
      </div>`;
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
async function guardarPromoBono(){
  const body = JSON.stringify({
    pct: Number(document.getElementById('promoPct').value||0),
    minimo: Number(document.getElementById('promoMin').value||0),
    tope: Number(document.getElementById('promoTope').value||0)});
  const r = await fetch('/pagos/promos/admin',{method:'POST',headers:headers(),body});
  if(r.ok){ cargarPromos(); } else { toast('Valores inválidos.'); }
}
async function crearCupon(){
  const body = JSON.stringify({
    codigo: document.getElementById('cupCod').value||'',
    valor_soles: Number(document.getElementById('cupVal').value||0),
    usos_max: Number(document.getElementById('cupUsos').value||0)});
  const r = await fetch('/pagos/cupones',{method:'POST',headers:headers(),body});
  if(r.ok){ cargarPromos(); }
  else if(r.status===409){ toast('Ese código ya existe.'); }
  else { toast('Datos inválidos (valor 1–500, usos 1–10000).'); }
}
async function desactivarCupon(codigo){
  if(!await modalConfirmar('¿Desactivar el cupón '+codigo+'?', 'Ya no se podrá canjear.', 'Desactivar', {peligro:true})) return;
  const r = await fetch('/pagos/cupones/'+encodeURIComponent(codigo)+'/desactivar',
    {method:'POST',headers:headers()});
  if(r.ok) cargarPromos();
}

// --- Tarifas de la PASARELA (Culqi / PayPhone / Libélula) + simulador de margen ---
// Pedido del director (26-sep-2026): "¿cuánto me descuenta Culqi y cuál es mi
// comisión?". La torre estima el costo de la pasarela con la tarifa contratada
// y muestra el margen real (comisión ⟦MARCA⟧ − pasarela).
let tarifasCache = null;
async function cargarPlanAcademia(){
  const box = document.getElementById('planAcadPanel');
  if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/admin/api/academias-plan',{headers:headers(), cache:'no-store'});
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json(); const c = j.config;
    const inp = (id, v, step, w) => `<input id="${id}" type="number" min="0" step="${step}" value="${v}" style="width:${w||90}px;padding:8px;border-radius:10px;border:1px solid var(--border)">`;
    const pill = e => ({prueba:'<span class="liq-tag">⟦i:regalo⟧ prueba</span>', activa:'<span class="liq-tag ok">✓ activa</span>',
      vencida:'<span class="liq-tag" style="background:#FEF0ED;color:#C13515">vencida</span>', libre:'<span class="liq-tag">libre</span>'}[e]||esc(e));
    const mrr = Object.entries(j.mrr||{}).map(([s,v])=>`${esc(s)} ${Number(v).toFixed(2)}`).join(' · ') || '—';
    const filas = (j.academias||[]).map(a=>`<tr>
        <td><b>${esc(a.nombre)}</b><br><small style="color:#5A6278">${esc(a.dueno)}</small></td>
        <td>${pill(a.estado)}${a.pagado?' <small style="color:#5A6278">pagó</small>':''}</td>
        <td>${esc(a.vence_txt||'—')}${a.dias!=null&&a.estado!=='vencida'?'<br><small style="color:#5A6278">'+a.dias+' días</small>':''}</td>
        <td>${a.cobro==='qr'?'✓ QR':(a.yape?'✓ Yape':'<small style="color:#9A4F08">sin cobro directo</small>')}</td>
        <td><button class="btn-sec" onclick="cortesiaPlanAcademia(${jsa(a.id)})">+30 días</button></td></tr>`).join('');
    box.innerHTML = `
      <div class="card" style="margin-bottom:12px;background:#EAF7EF">
        <div style="font-weight:800;font-size:15px;margin-bottom:4px">⟦i:academias⟧ Plan Academia · tipo Spotify</div>
        <div style="color:#5A6278;font-size:12.5px">Las academias pagan una suscripción mensual fija con su saldo y sus alumnos les pagan <b>directo</b> (Yape de la academia + código de seguridad de 3 dígitos que la academia confirma). ⟦MARCA⟧ no maneja plata ajena ni cobra comisión. Beneficios: recordatorios automáticos a los alumnos (push + correo), matrícula en línea y panel de cobros. Sin plan vigente la academia queda solo con su ficha pública.</div>
      </div>
      <div class="card" style="margin-bottom:12px">
        <div style="display:flex;gap:14px;flex-wrap:wrap;align-items:end">
          <label style="font-size:12px">Modelo de academias<br>
            <select id="pa_modelo" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
              <option value="suscripcion" ${c.modelo==='suscripcion'?'selected':''}>Suscripción (alumnos pagan directo)</option>
              <option value="comision" ${c.modelo==='comision'?'selected':''}>Comisión (cobro en línea por ⟦MARCA⟧)</option>
            </select></label>
          <label style="font-size:12px">Precio S/ al mes<br>${inp('pa_PEN', c.precios.PEN, '0.10')}</label>
          <label style="font-size:12px">Precio $ al mes<br>${inp('pa_USD', c.precios.USD, '0.10')}</label>
          <label style="font-size:12px">Precio Bs al mes<br>${inp('pa_BOB', c.precios.BOB, '0.10')}</label>
          <label style="font-size:12px">Prueba gratis (días)<br>${inp('pa_prueba', c.prueba_dias, '1', 80)}</label>
          <div style="font-size:12px">Academias visibles en<br>${['PE','EC','BO'].map(p=>`<label style="margin-right:10px;white-space:nowrap"><input type="checkbox" class="pa_pais" value="${p}" style="width:auto;flex:none" ${(c.paises||[]).includes(p)?'checked':''}> ${({PE:'Perú',EC:'Ecuador',BO:'Bolivia'})[p]}</label>`).join('')}</div>
          <button class="btn-ap" onclick="guardarPlanAcademia()">Guardar</button>
          <span id="pa_msg" style="font-size:12.5px;color:#5A6278"></span>
        </div>
      </div>
      <div class="kpi-row" style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px">
        <div class="card" style="flex:1;min-width:130px"><small>En prueba</small><div style="font-size:22px;font-weight:800">${j.kpis.prueba||0}</div></div>
        <div class="card" style="flex:1;min-width:130px"><small>Activas (pagando)</small><div style="font-size:22px;font-weight:800">${j.kpis.activa||0}</div></div>
        <div class="card" style="flex:1;min-width:130px"><small>Vencidas</small><div style="font-size:22px;font-weight:800">${j.kpis.vencida||0}</div></div>
        <div class="card" style="flex:1;min-width:130px"><small>Ingreso mensual</small><div style="font-size:18px;font-weight:800">${mrr}</div></div>
      </div>
      <div class="card" style="overflow-x:auto"><table class="tabla" style="width:100%;font-size:13px">
        <thead><tr><th>Academia</th><th>Estado</th><th>Vence</th><th>Cobro directo</th><th></th></tr></thead>
        <tbody>${filas || '<tr><td colspan="5">Aún no hay academias.</td></tr>'}</tbody></table></div>
      <div id="yapeAutoBox" style="margin-top:12px"></div>`;
    cargarYapeAuto();
  }catch(e){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; }
}
// Fase 2 (10-oct-2026): confirmación automática con la notificación de Yape
// del celular de la academia (`yape_auto.py`).
async function cargarYapeAuto(){
  const box = document.getElementById('yapeAutoBox');
  if(!box) return;
  box.innerHTML = '<div class="card">Cargando Yape automático…</div>';
  try{
    const r = await fetch('/admin/api/yape-auto',{headers:headers(), cache:'no-store'});
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar Yape automático.</div>'; return; }
    const j = await r.json(); const c = j.config, k = j.kpis;
    const campo = (id, v, w) => `<input id="${id}" value="${esc(v)}" style="width:${w||'100%'};padding:8px;border-radius:10px;border:1px solid var(--border);font-family:monospace;font-size:12px">`;
    const notas = {sin_datos:'<span class="liq-tag" style="background:#FFF4E5;color:#9A4F08">no se leyó</span>', ambigua:'<span class="liq-tag" style="background:#FFF4E5;color:#9A4F08">ambigua</span>', egreso:'<span class="liq-tag">salida de plata · se ignora</span>'};
    const filas = (j.notificaciones||[]).map(n=>`<tr>
        <td><small>${esc((n.recibida||'').slice(0,16).replace('T',' '))}</small><br><small style="color:#5A6278">${esc(n.email)}</small></td>
        <td style="max-width:340px"><small>${esc(n.titulo)} · ${esc(n.texto)}</small></td>
        <td>${n.monto!=null?({USD:'$ ',BOB:'Bs '}[n.moneda]||'S/ ')+Number(n.monto).toFixed(2):'—'}</td><td>${n.tipo==='qr'?'<small>QR</small>':esc(n.codigo||'—')}</td>
        <td>${n.usada?'<span class="liq-tag ok">✓ confirmó '+esc(n.usada.alumno||'')+'</span>':(notas[n.nota]||'<small style="color:#5A6278">'+(n.tipo==='qr'?'sin pago en curso con ese monto':'esperando reporte')+'</small>')}</td></tr>`).join('');
    const disp = (j.dispositivos||[]).map(d=>`<li>${esc(d.email)} · ${esc(d.modelo||'Android')} · ${d.recibidas||0} leídas${(d.apps||[]).length?' · apps de cobro: '+esc(d.apps.join(', ')):''}${d.ultimo?' · última '+esc(d.ultimo.slice(0,16).replace('T',' ')):''}</li>`).join('');
    box.innerHTML = `
      <div class="card" style="margin-bottom:12px;background:#F3F5FF">
        <div style="font-weight:800;font-size:15px;margin-bottom:4px">⟦i:celular⟧ Cobros automáticos · Yape (Perú) y QR (Ecuador / Bolivia)</div>
        <div style="color:#5A6278;font-size:12.5px">El celular Android de la academia lee la notificación de su Yape y ⟦MARCA⟧ confirma solo el pago reportado cuyo <b>código de seguridad y monto</b> coinciden (una sola coincidencia, dentro de la ventana). Lo ambiguo o no leído queda para que la academia confirme a mano. En Ecuador y Bolivia el alumno paga el QR de la academia con un <b>monto único</b> (su cuota + 1 a 49 centavos) y la notificación de la app de cobros que eligió la academia (DeUna!, su banco…) lo confirma sola si el monto calza con un solo pago en curso. Las notificaciones de salida de plata (“pagaste”, “enviaste”) se ignoran. Si una app cambia su texto, ajusta aquí las expresiones (no hace falta publicar un APK).</div>
      </div>
      <div class="kpi-row" style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px">
        <div class="card" style="flex:1;min-width:120px"><small>Celulares vinculados</small><div style="font-size:22px;font-weight:800">${k.dispositivos}</div></div>
        <div class="card" style="flex:1;min-width:120px"><small>Notificaciones (7 días)</small><div style="font-size:22px;font-weight:800">${k.recibidas}</div></div>
        <div class="card" style="flex:1;min-width:120px"><small>Leídas bien</small><div style="font-size:22px;font-weight:800">${k.leidas}</div></div>
        <div class="card" style="flex:1;min-width:120px"><small>Confirmadas solas</small><div style="font-size:22px;font-weight:800">${k.confirmadas}</div></div>
        <div class="card" style="flex:1;min-width:120px"><small>QR leídas · pagos QR en curso</small><div style="font-size:22px;font-weight:800">${k.qr||0} · ${k.intenciones_vivas||0}</div></div>
        <div class="card" style="flex:1;min-width:120px"><small>No leídas / ambiguas</small><div style="font-size:22px;font-weight:800">${k.sin_datos} / ${k.ambiguas}</div></div>
      </div>
      <div class="card" style="margin-bottom:12px;display:grid;gap:10px">
        <label style="font-size:12.5px;display:flex;gap:8px;align-items:center"><input type="checkbox" id="ya_activo" style="width:auto;flex:none" ${c.activo?'checked':''}> Confirmación automática encendida</label>
        <label style="font-size:12px">Paquetes de Android (separados por coma)<br>${campo('ya_paquetes', (c.paquetes||[]).join(', '))}</label>
        <label style="font-size:12px">Expresión del MONTO<br>${campo('ya_monto', c.regex_monto)}</label>
        <label style="font-size:12px">Expresión del CÓDIGO de seguridad (3 dígitos)<br>${campo('ya_codigo', c.regex_codigo)}</label>
        <label style="font-size:12px">Expresión del NOMBRE de quien yapeó<br>${campo('ya_nombre', c.regex_nombre)}</label>
        <label style="font-size:12px">QR · expresión del MONTO (Ecuador $ / Bolivia Bs)<br>${campo('ya_qr_monto', c.qr_regex_monto)}</label>
        <label style="font-size:12px">QR · expresión de SALIDA de plata (se ignora)<br>${campo('ya_qr_egreso', c.qr_regex_egreso)}</label>
        <label style="font-size:12px">Ventana entre el reporte y el yapeo (horas)<br><input id="ya_ventana" type="number" min="1" max="168" value="${c.ventana_horas}" style="width:90px;padding:8px;border-radius:10px;border:1px solid var(--border)"></label>
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><button class="btn-ap" onclick="guardarYapeAuto()">Guardar</button>
          <span id="ya_msg" style="font-size:12.5px;color:#5A6278"></span></div>
      </div>
      <div class="card" style="margin-bottom:12px">
        <div style="font-weight:700;margin-bottom:6px">⟦i:matraz⟧ Probar con un texto de notificación</div>
        ${campo('ya_prueba','Yape! Juan Pérez te envió un pago por S/ 50. El cód. de seguridad es: 427')}
        <div style="margin-top:8px;display:flex;gap:10px;align-items:center;flex-wrap:wrap"><button class="btn-sec" onclick="probarYapeAuto()">Leer</button><span id="ya_res" style="font-size:12.5px"></span></div>
      </div>
      ${disp?`<div class="card" style="margin-bottom:12px"><div style="font-weight:700;margin-bottom:6px">Celulares vinculados</div><ul style="margin:0;padding-left:18px;font-size:12.5px">${disp}</ul></div>`:''}
      <div class="card" style="overflow-x:auto"><table class="tabla" style="width:100%;font-size:13px">
        <thead><tr><th>Llegó</th><th>Notificación</th><th>Monto</th><th>Código</th><th>Resultado</th></tr></thead>
        <tbody>${filas || '<tr><td colspan="5">Aún no llega ninguna notificación.</td></tr>'}</tbody></table></div>`;
  }catch(e){ box.innerHTML='<div class="card">No se pudo cargar Yape automático.</div>'; }
}
async function guardarYapeAuto(){
  const v = id => document.getElementById(id).value;
  const body = {activo: document.getElementById('ya_activo').checked, paquetes: v('ya_paquetes'),
    regex_monto: v('ya_monto'), regex_codigo: v('ya_codigo'), regex_nombre: v('ya_nombre'), qr_regex_monto: v('ya_qr_monto'), qr_regex_egreso: v('ya_qr_egreso'), ventana_horas: parseInt(v('ya_ventana')||'48',10)};
  const msg = document.getElementById('ya_msg');
  const r = await fetch('/admin/api/yape-auto/config',{method:'POST', headers:{...headers(),'Content-Type':'application/json'}, body: JSON.stringify(body)});
  const j = await r.json().catch(()=>({}));
  if(!r.ok){ msg.textContent = j.detail || 'No se pudo guardar.'; msg.style.color='#C13515'; return; }
  msg.textContent = 'Guardado ✓'; msg.style.color='#3056ED';
}
async function probarYapeAuto(){
  const res = document.getElementById('ya_res');
  const r = await fetch('/admin/api/yape-auto/probar',{method:'POST', headers:{...headers(),'Content-Type':'application/json'}, body: JSON.stringify({texto: document.getElementById('ya_prueba').value})});
  const j = await r.json().catch(()=>({}));
  const ok = j.monto!=null && j.codigo;
  const q = j.qr || {};
  res.innerHTML = `${ok?'⟦i:check⟧':'⟦i:alerta⟧'} Yape · Monto: <b>${j.monto!=null?Number(j.monto).toFixed(2):'—'}</b> · Código: <b>${esc(j.codigo||'—')}</b> · Nombre: <b>${esc(j.nombre||'—')}</b><br>`
    + `${q.monto!=null&&!q.egreso?'⟦i:check⟧':'⟦i:alerta⟧'} QR · Monto: <b>${q.monto!=null?Number(q.monto).toFixed(2):'—'}</b> ${esc(q.moneda||'')}${q.egreso?' · <b>salida de plata (se ignora)</b>':''}`;
}
async function guardarPlanAcademia(){
  const v = id => document.getElementById(id).value;
  const body = {modelo: v('pa_modelo'), precios: {PEN: v('pa_PEN'), USD: v('pa_USD'), BOB: v('pa_BOB')}, prueba_dias: parseInt(v('pa_prueba')||'0',10),
    paises: [...document.querySelectorAll('.pa_pais')].filter(x=>x.checked).map(x=>x.value)};
  const msg = document.getElementById('pa_msg');
  const r = await fetch('/admin/api/academias-plan/config',{method:'POST', headers:{...headers(),'Content-Type':'application/json'}, body: JSON.stringify(body)});
  const j = await r.json().catch(()=>({}));
  if(!r.ok){ msg.textContent = j.detail || 'No se pudo guardar.'; msg.style.color='#C13515'; return; }
  msg.textContent = 'Guardado ✓'; msg.style.color='#3056ED';
  setTimeout(cargarPlanAcademia, 600);
}
async function cortesiaPlanAcademia(id){
  const r = await fetch('/admin/api/academias-plan/'+encodeURIComponent(id)+'/cortesia',{method:'POST', headers:{...headers(),'Content-Type':'application/json'}, body: JSON.stringify({dias:30})});
  if(r.ok) cargarPlanAcademia();
}
async function cargarTarifas(){
  const box = document.getElementById('tarifasPanel');
  if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/pagos/tarifas-pasarela',{headers:headers(), cache:'no-store'});
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json(); tarifasCache = j.tarifas;
    const inp = (id, v, step, w) => `<input id="${id}" type="number" min="0" step="${step}" value="${v}" style="width:${w||88}px;padding:8px;border-radius:10px;border:1px solid var(--border)">`;
    const bloques = Object.entries(j.tarifas).map(([k,t])=>`
      <div class="card" style="margin-bottom:12px">
        <div style="display:flex;justify-content:space-between;gap:10px;align-items:center;flex-wrap:wrap">
          <div style="font-weight:800;font-size:15px">⟦i:tarjeta⟧ ${esc(t.nombre)} <span style="color:#5A6278;font-weight:600;font-size:12.5px">· ${esc(t.pais)} · cobra en ${esc(t.simbolo)}</span></div>
          ${t.configurada?'<span class="liq-tag ok">configurada</span>':'<span class="liq-tag">sin configurar · no se descuenta</span>'}
        </div>
        <div style="color:#5A6278;font-size:12.5px;margin:4px 0 10px">${esc(t.nota)}</div>
        <div style="display:flex;gap:14px;flex-wrap:wrap;align-items:end">
          ${Object.entries(t.medios).map(([m,v])=>`
            <div style="display:flex;gap:8px;align-items:end;padding:8px 10px;border:1px solid var(--border);border-radius:12px">
              <div style="font-weight:700;font-size:13px;min-width:56px">${m==='yape'?'Yape':'Tarjeta'}</div>
              <label style="font-size:12px">% por cobro<br>${inp('tp_'+k+'_'+m+'_pct', v.pct, '0.01')}</label>
              <label style="font-size:12px">+ fijo (${esc(t.simbolo)})<br>${inp('tp_'+k+'_'+m+'_fijo', v.fijo, '0.01')}</label>
            </div>`).join('')}
          <label style="font-size:12px">${esc(t.impuesto)} sobre la tarifa (%)<br>${inp('tp_'+k+'_imp', t.impuesto_pct, '1', 80)}</label>
        </div>
      </div>`).join('');
    box.innerHTML = `
      <div class="card" style="margin-bottom:12px;background:#EAF7EF">
        <div style="font-weight:800;font-size:15px;margin-bottom:4px">¿Cómo se reparte cada cobro?</div>
        <div style="color:#5A6278;font-size:12.5px">El jugador paga el <b>bruto</b>. La pasarela se queda con su tarifa (se la cobra a ⟦MARCA⟧, el dueño no la ve).
          ⟦MARCA⟧ cobra su <b>comisión</b> (${j.simulacion.comision_pct}% con mínimo por moneda) y le transfiere el <b>neto</b> al dueño.
          <b>Margen real = comisión − pasarela.</b> Es una estimación con la tarifa contratada: el número exacto está en el panel de la pasarela.</div>
      </div>
      ${bloques}
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:14px">
        <button class="btn-ap" onclick="guardarTarifas()">Guardar tarifas</button>
        <span id="tp_msg" style="font-size:12.5px;color:#5A6278"></span>
      </div>
      ${observadoHtml(j.observado)}
      <div class="card">
        <div style="font-weight:800;font-size:15px;margin-bottom:6px">⟦i:calculadora⟧ Simulador de un cobro</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin-bottom:10px">
          <label style="font-size:12px">Monto<br>${inp('sim_monto', j.simulacion.bruto_soles, '0.5', 100)}</label>
          <label style="font-size:12px">Moneda<br><select id="sim_mon" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
            <option value="PEN"${j.simulacion.moneda==='PEN'?' selected':''}>S/ · Perú (Culqi)</option>
            <option value="USD"${j.simulacion.moneda==='USD'?' selected':''}>$ · Ecuador (PayPhone)</option>
            <option value="BOB"${j.simulacion.moneda==='BOB'?' selected':''}>Bs · Bolivia (Libélula)</option></select></label>
          <label style="font-size:12px">Medio<br><select id="sim_medio" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
            <option value="tarjeta">Tarjeta</option><option value="yape"${j.simulacion.medio==='yape'?' selected':''}>Yape</option></select></label>
          <button class="btn-rc" onclick="simularTarifa()">Calcular</button>
        </div>
        <div id="sim_out">${simHtml(j.simulacion)}</div>
      </div>`;
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
// Lo que Culqi cobró DE VERDAD (leído de la API por cargo, ~12 h después del
// pago): por medio, con el % que habría que poner en la tarifa para calzar.
let tarifasObs = null;
function observadoHtml(ob){
  tarifasObs = ob || {medios:{}};
  const S = n => dinero(n, 'PEN');
  const m = tarifasObs.medios || {};
  const filas = Object.entries(m).map(([k,v])=>`
    <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:8px 0;border-top:1px solid var(--border)">
      <b style="min-width:64px">${k==='yape'?'Yape':'Tarjeta'}</b>
      <span style="color:#5A6278;font-size:13px">${v.n} ${v.n===1?'cobro':'cobros'} · bruto ${S(v.bruto_soles)} · Culqi se quedó ${S(v.pasarela_soles)} (${v.efectivo_pct}% efectivo)</span>
      <span class="liq-tag ok">sugerido ${v.pct_sugerido}% + fijo</span>
      <button class="btn-rc" onclick="usarObservada('${k}', ${v.pct_sugerido})">Usar en la tarifa</button>
    </div>`).join('');
  const cuando = tarifasObs.sincerado_en ? ('Última lectura: ' + fmtFecha(tarifasObs.sincerado_en)) : 'Aún no se ha leído ningún cobro.';
  return `<div class="card" style="margin-bottom:14px">
    <div style="display:flex;justify-content:space-between;gap:10px;align-items:center;flex-wrap:wrap">
      <div style="font-weight:800;font-size:15px">⟦i:barras⟧ Lo que Culqi cobró de verdad</div>
      <button class="btn-rc" id="tp_sinc" onclick="sincerarTarifas()">⟦i:refrescar⟧ Sincerar con Culqi ahora</button>
    </div>
    <div style="color:#5A6278;font-size:12.5px;margin:4px 0 6px">La torre lee de la API de Culqi la comisión real de cada cobro (Culqi la publica unas 12 h después del pago) y la usa en Liquidaciones en vez de la estimación. Cada hora se revisa solo; con este botón lo haces ahora. ${cuando}</div>
    ${filas || '<div style="color:#5A6278;font-size:13px">Todavía no hay cobros con comisión real leída. Los cobros de las últimas horas aparecen cuando Culqi termina de calcularla.</div>'}
    <div id="tp_sinc_msg" style="font-size:12.5px;color:#5A6278;margin-top:6px"></div>
  </div>`;
}
async function sincerarTarifas(){
  const b = document.getElementById('tp_sinc'); if(b){ b.disabled = true; b.textContent = 'Leyendo Culqi…'; }
  try{
    const r = await fetch('/pagos/tarifas-pasarela/sincerar',{method:'POST',headers:headers()});
    if(!r.ok){ toast('No se pudo leer Culqi.'); return; }
    const j = await r.json(), x = j.resultado||{};
    toast(x.disponible === false ? 'Culqi no está configurado en este ambiente.' : `Culqi: ${x.consultados||0} consultados · ${x.actualizados||0} con comisión real · ${x.pendientes||0} aún sin calcular`);
    cargarTarifas();
  }finally{ if(b){ b.disabled = false; b.textContent = 'Sincerar con Culqi ahora'; } }
}
function usarObservada(medio, pct){
  const el = document.getElementById('tp_culqi_' + medio + '_pct'); if(!el) return;
  el.value = pct; el.focus();
  const msg = document.getElementById('tp_msg'); if(msg) msg.textContent = 'Tarifa de ' + (medio==='yape'?'Yape':'tarjeta') + ' puesta en ' + pct + '% (lo observado). Pulsa "Guardar tarifas".';
  el.scrollIntoView({behavior:'smooth', block:'center'});
}
function simHtml(x){
  const S = n => x.simbolo + ' ' + (Math.round(n*100)/100).toFixed(2);
  const neg = x.margen_soles < 0;
  return `<div class="liq-resumen" style="gap:8px">
      <span class="liq-mini">Paga el jugador ${S(x.bruto_soles)}</span>
      <span class="liq-mini" style="background:#FFF4E5;color:#9A4F08">Pasarela (${esc(x.pasarela)} · ${x.medio}) −${S(x.pasarela_soles)}</span>
      <span class="liq-mini liq-mini-pcg">Comisión ⟦MARCA⟧ ${S(x.comision_soles)}</span>
      <span class="liq-mini liq-mini-neto">Al dueño ${S(x.neto_soles)}</span>
      <span class="liq-mini" style="background:${neg?'#FEF0ED':'#EAF7EF'};color:${neg?'#C13515':'#3056ED'};font-weight:800">Margen ⟦MARCA⟧ ${S(x.margen_soles)}</span>
    </div>
    <div style="color:#5A6278;font-size:12.5px;margin-top:8px">Comisión ${x.comision_pct}% con mínimo ${S(x.comision_min)}${neg?' · <b style="color:#C13515">en este monto la pasarela cuesta más que la comisión: pierdes plata</b>':''}.</div>`;
}
async function simularTarifa(){
  const monto = Number(document.getElementById('sim_monto').value||0), mon = document.getElementById('sim_mon').value, medio = document.getElementById('sim_medio').value;
  const r = await fetch('/pagos/tarifas-pasarela?monto='+encodeURIComponent(monto)+'&moneda='+mon+'&medio='+medio,{headers:headers(), cache:'no-store'});
  if(!r.ok) return;
  const j = await r.json();
  document.getElementById('sim_out').innerHTML = simHtml(j.simulacion);
}
async function guardarTarifas(){
  if(!tarifasCache) return;
  const body = {};
  for(const [k,t] of Object.entries(tarifasCache)){
    body[k] = {medios:{}, impuesto_pct: Number(document.getElementById('tp_'+k+'_imp').value||0)};
    for(const m of Object.keys(t.medios)) body[k].medios[m] = {pct: Number(document.getElementById('tp_'+k+'_'+m+'_pct').value||0), fijo: Number(document.getElementById('tp_'+k+'_'+m+'_fijo').value||0)};
  }
  const msg = document.getElementById('tp_msg'); msg.textContent = 'Guardando…';
  const r = await fetch('/pagos/tarifas-pasarela',{method:'POST',headers:headers(),body:JSON.stringify(body)});
  if(r.ok){ toast('Tarifas guardadas ✓'); cargarTarifas(); }
  else { let d=''; try{ d=(await r.json()).detail||''; }catch(e){} msg.textContent = d || 'Valores inválidos.'; }
}


// --- Modelo de negocio de las reservas (Cobros → Modelo de negocio) ------
// Modelo 1 = el de siempre (comisión al dueño + cargo por servicio).
// Modelo 2 = reparto de la pasarela + comisión ⟦MARCA⟧ al jugador y al dueño
// que pone el operador; lo demás es calculado (`pagos/modelo_negocio.py`).
let mnCfg = null, mnMon = 'PEN', mnSel = '1', mnMonto = 90, mnTimer = null;
const MN_CAMPOS_OP = [['reparto_cliente_pct','Costo de Culqi que paga el jugador (%)','El dueño paga el resto'],
                      ['cliente_pct','Comisión ⟦MARCA⟧ al jugador (%)','Sobre lo que paga el jugador antes de la comisión'],
                      ['cliente_min','Mínimo por reserva · jugador','Si el % da menos, se cobra este monto: en canchas baratas el % sube solo'],
                      ['cliente_tope_pct','Tope de la comisión al jugador (%)','Máximo % efectivo aunque aplique el mínimo · 0 = sin tope'],
                      ['dueno_pct','Comisión ⟦MARCA⟧ al dueño (%)','Sobre lo que recibe el dueño antes de la comisión'],
                      ['dueno_min','Mínimo por reserva · dueño','0 = sin mínimo · también aplica en efectivo']];
const MN_MONTO = {cliente_min:1, dueno_min:1, yape_fijo:1, tarjeta_fijo:1};
// TARIFA POR MEDIO (2-oct-2026): Yape y tarjeta cuestan distinto; el jugador y
// el dueño pagan la del medio con que se cobró.
const MN_CAMPOS_YAPE = [['yape_pct','Comisión Culqi con Yape (%)','Calculadora de Culqi: 3.44 %'],
                        ['yape_fijo','Fijo por cobro con Yape','$ 0.20 ≈ S/ 0.77 (va en dólares: revisa con el tipo de cambio)']];
const MN_CAMPOS_TARJ = [['banco_pct','Comisión del banco (%)','Comisión del emisor de la tarjeta'],['pasarela_pct','Comisión Culqi (%)',''],
                        ['tarjeta_fijo','Fijo por cobro con tarjeta','0 = sin fijo']];
const MN_CAMPOS_PAS = [...MN_CAMPOS_YAPE, ...MN_CAMPOS_TARJ, ['igv_pct','IGV / IVA (%)','Solo se suma si la pasarela cobra IGV']];
const MN_TOGGLES = {igv_aplica:[['0','No'],['1','Sí']], sobre:[['cobrado','Lo cobrado'],['precio','El precio']]};
let mnMedio = 'yape';
function mnF(c, s){ return (s||'S/')+' '+((c||0)/100).toFixed(2); }
async function cargarModeloNegocio(){
  const box = document.getElementById('modeloPanel'); if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  const r = await fetch('/pagos/modelo-negocio?monto='+mnMonto+'&moneda='+mnMon,{headers:headers(), cache:'no-store'});
  if(r.status===401){ salir(); return; }
  if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
  mnCfg = await r.json(); mnSel = mnCfg.modelo_reservas;
  renderModeloNegocio(mnCfg.simulacion);
}
function mnValores(){
  const p = {};
  [...MN_CAMPOS_OP, ...MN_CAMPOS_PAS].forEach(([k])=>{ const el=document.getElementById('mn_'+k); if(el) p[k]=el.value; });
  Object.keys(MN_TOGGLES).forEach(k=>{ const el=document.querySelector('.mn-seg[data-k="'+k+'"] .on'); if(el) p[k]=el.dataset.v; });
  return p;
}
let mnTab = null;
function renderModeloNegocio(sim){
  const box = document.getElementById('modeloPanel'); if(!box || !mnCfg) return;
  if(!mnTab) mnTab = mnCfg.modelo_reservas;
  const vig = mnCfg.modelo_reservas, p = mnCfg.monedas[mnMon];
  const tab = (m, ico, tit, sub) => `<button type="button" class="mn-tab ${mnTab===m?'on':''}" onclick="mnTab='${m}';renderModeloNegocio(mnCfg.simulacion)">
      <span class="mn-tab-ico">${ico}</span><span class="mn-tab-txt"><b>${tit}</b><small>${sub}</small></span>
      ${vig===m?'<span class="mn-vig">● En uso</span>':''}</button>`;
  const chips = ['PEN','USD','BOB'].map(m=>`<button type="button" class="mn-chip ${m===mnMon?'on':''}" onclick="mnMon='${m}';cargarModeloNegocio()">${mnCfg.monedas[m].simbolo} · ${m}</button>`).join('');
  const inp = (k, lab, ayuda, v) => { const paso = MN_PASO[k]||0.1, max = k==='reparto_cliente_pct'?100:999;
    return `<div class="mn-row"><label class="mn-lab" for="mn_${k}"><b>${lab}</b>${ayuda?`<small>${ayuda}</small>`:''}</label>
      <div class="mn-num"><button type="button" aria-label="Bajar" onclick="mnPaso('${k}',-${paso})">−</button>
        <input id="mn_${k}" type="number" inputmode="decimal" min="0" max="${max}" step="${paso}" value="${v}" oninput="mnSimular()">
        <span class="mn-suf">${MN_MONTO[k]?esc(p.simbolo):'%'}</span>
        <button type="button" aria-label="Subir" onclick="mnPaso('${k}',${paso})">+</button></div></div>`; };
  const usar = m => vig===m
      ? `<span class="mn-ok">✓ Este es el modelo en uso para las reservas</span>`
      : `<button class="btn-ap" onclick="usarModelo('${m}')">Usar el modelo ${m} desde ahora</button>`;
  const precio = `<label class="mn-precio">Precio de la cancha (${esc(p.simbolo)})
      <input id="mn_monto" type="number" min="1" step="1" value="${mnMonto}" oninput="mnMonto=+this.value||0;mnSimular()"></label>`;
  let cuerpo;
  if(mnTab==='1'){
    cuerpo = `<div class="mn-grid">
      <div class="mn-col">
        <div class="mn-h">Cómo funciona</div>
        <ul class="mn-lista">
          <li>El <b>dueño</b> paga la comisión de ⟦MARCA⟧: <b>5 %</b> de cada reserva pagada en línea, con mínimo por moneda (S/ 2 · $ 0.50 · Bs 3). Si tiene saldo, sale de su billetera.</li>
          <li>El <b>jugador</b> paga el precio y, si lo encendiste, el <b>cargo por servicio</b> (Cobros → ⟦i:recibo⟧ Cargo por servicio).</li>
          <li><b>⟦MARCA⟧ paga la pasarela</b> (Culqi / PayPhone / Libélula) de su comisión.</li>
          <li>En efectivo: la comisión se descuenta del saldo del dueño.</li>
        </ul>
        <div class="mn-acc">${usar('1')}</div>
      </div>
      <div class="mn-col"><div class="mn-simhead"><div class="mn-h">⟦i:calculadora⟧ Simulador</div>${precio}</div><div id="mn_sim"></div></div>
    </div>`;
  } else {
    const seg = (k, lab, ayuda) => `<div class="mn-row"><div class="mn-lab"><b>${lab}</b>${ayuda?`<small>${ayuda}</small>`:''}</div>
        <div class="mn-seg" data-k="${k}">${MN_TOGGLES[k].map(([v,t])=>`<button type="button" data-v="${v}" class="${String(p[k])===v?'on':''}" onclick="mnToggle('${k}','${v}')">${t}</button>`).join('')}</div></div>`;
    const conYape = (p.medios||[]).includes('yape');
    const pas = (conYape ? `<div class="mn-sub">⟦i:celular⟧ Yape</div>` + MN_CAMPOS_YAPE.map(([k,l,a])=>inp(k,l,a,p[k])).join('') : '')
      + `<div class="mn-sub">⟦i:tarjeta⟧ ${conYape?'Tarjeta':'Pasarela del país'}</div>` + MN_CAMPOS_TARJ.map(([k,l,a])=>inp(k,l,a,p[k])).join('')
      + `<div class="mn-sub">⟦i:filtros⟧ Cálculo</div>`
      + seg('igv_aplica','La pasarela cobra IGV / IVA','Culqi: «comisiones inafectas a IGV» · tu cobro real de S/ 15 se abonó sin IGV')
      + inp('igv_pct','IGV / IVA (%)','Solo se usa si la pasarela cobra IGV',p.igv_pct)
      + seg('sobre','Culqi cobra sobre','Real = sobre lo que paga el jugador; la hoja original lo calculaba sobre el precio');
    cuerpo = `<div class="mn-grid">
      <div class="mn-col">
        <div class="mn-h">Lo que pones tú <span class="mn-chips">${chips}</span></div>
        <div class="mn-filas">${MN_CAMPOS_OP.map(([k,l,a])=>inp(k,l,(k==='reparto_cliente_pct'?`<span id="mn_rep_txt">El dueño paga el ${(100-(+p[k]||0)).toFixed(1).replace(/\.0$/,'')} % restante</span>`:a),p[k])).join('')}</div>
        <div class="mn-h" style="margin-top:18px">Tarifa de la pasarela por medio <small>(el jugador y el dueño pagan la del medio con que se cobró)</small></div>
        <div class="mn-filas">${pas}</div>
        <div class="mn-nota">Ecuador y Bolivia arrancan con las tasas de Perú (IVA 15 % y 13 %): pon las tarifas reales de PayPhone y Libélula. En efectivo no hay pasarela: solo se cobra la comisión al dueño.</div>
        <div class="mn-acc"><button class="btn-sec" onclick="guardarModeloNegocio(false)">Guardar comisiones</button>
          ${vig==='2'?usar('2'):`<button class="btn-ap" onclick="guardarModeloNegocio(true)">Guardar y usar el modelo 2</button>`}
          <span id="mn_msg"></span></div>
      </div>
      <div class="mn-col"><div class="mn-simhead"><div class="mn-h">⟦i:calculadora⟧ Simulador</div>${precio}</div><div id="mn_sim"></div></div>
    </div>`;
  }
  box.innerHTML = `<style>
    .mn-card{background:#fff;border:1px solid var(--border);border-radius:18px;padding:18px 20px}
    .mn-top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:14px}
    .mn-top h2{margin:0;font-size:19px} .mn-top p{margin:4px 0 0;color:#5A6278;font-size:13px;max-width:780px}
    .mn-tabs{display:flex;gap:10px;flex-wrap:wrap;border-bottom:1px solid var(--border);margin:0 -20px 18px;padding:0 20px}
    .mn-tab{display:flex;align-items:center;gap:10px;padding:10px 14px 12px;border:0;background:none;cursor:pointer;border-bottom:3px solid transparent;margin-bottom:-1px;text-align:left;font-family:inherit}
    .mn-tab.on{border-bottom-color:#3056ED} .mn-tab-ico{font-size:22px}
    .mn-tab-txt{display:grid} .mn-tab-txt b{font-size:15px;color:#1B2140} .mn-tab-txt small{color:#5A6278;font-size:12px}
    .mn-tab:not(.on) .mn-tab-txt b{color:#5A6278}
    .mn-vig{background:#E3E8FF;color:#3056ED;font-weight:800;font-size:11.5px;padding:3px 9px;border-radius:999px;white-space:nowrap}
    .mn-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:22px}
    @media(max-width:1100px){.mn-grid{grid-template-columns:1fr}}
    .mn-col{min-width:0}
    .mn-h{font-weight:800;font-size:15px;margin-bottom:10px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
    .mn-h small{font-weight:400;color:#5A6278}
    .mn-chips{display:flex;gap:6px;flex-wrap:wrap}
    .mn-chip{padding:6px 12px;border-radius:999px;border:1px solid #E5E9F5;background:#fff;font-weight:800;cursor:pointer;font-size:12.5px}
    .mn-chip.on{border-color:#3056ED;background:#E3E8FF}
    .mn-filas{border:1px solid var(--border);border-radius:14px;overflow:hidden}
    .mn-row{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:10px 14px;border-bottom:1px solid #F6F8FC}
    .mn-row:last-child{border-bottom:0}
    .mn-lab{display:grid;gap:2px;min-width:0;cursor:pointer}
    .mn-lab b{font-size:13.5px;color:#1B2140} .mn-lab small{font-size:12px;color:#5A6278;font-weight:400}
    .mn-num{display:flex;align-items:center;flex:none;border:1px solid #E5E9F5;border-radius:999px;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.05)}
    .mn-num button{width:30px;height:30px;border:0;background:none;border-radius:999px;font-size:17px;font-weight:700;color:#5A6278;cursor:pointer;line-height:1}
    .mn-num button:hover{background:#F6F8FC}
    .mn-num input{width:52px;border:0;text-align:right;font-size:15px;font-weight:800;font-family:inherit;padding:4px 0;background:none;-moz-appearance:textfield}
    .mn-num input::-webkit-outer-spin-button,.mn-num input::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}
    .mn-num input:focus{outline:none} .mn-num:focus-within{border-color:#3056ED;box-shadow:0 0 0 3px #E3E8FF}
    .mn-suf{font-size:13px;font-weight:700;color:#5A6278;padding:0 4px 0 2px}
    @media(max-width:480px){.mn-row{flex-wrap:wrap}.mn-num{margin-left:auto}}
    .mn-nota{font-size:12px;color:#5A6278;margin-top:10px}
    .mn-acc{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:16px}
    .mn-ok{color:#3056ED;font-weight:800;font-size:13.5px}
    .mn-lista{margin:0;padding-left:18px;display:grid;gap:8px;font-size:13.5px;color:#1B2140}
    .mn-simhead{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
    .mn-precio{font-size:12.5px;font-weight:700;display:flex;align-items:center;gap:8px}
    .mn-precio input{width:110px;padding:8px 10px;border-radius:10px;border:1px solid var(--border);font-size:15px;font-weight:800}
    .mn-sim{border:1px solid var(--border);border-radius:14px;overflow:hidden}
    .mn-fila{display:flex;justify-content:space-between;gap:12px;padding:8px 14px;border-bottom:1px solid #F6F8FC;font-size:14px}
    .mn-fila span:last-child{white-space:nowrap;text-align:right}
    .mn-fila.sub{padding-left:28px;color:#5A6278;font-size:13px}
    .mn-fila.fuerte{font-weight:800} .mn-fila.total{background:#F6F8FC;font-weight:800;font-size:15px}
    .mn-sub{padding:8px 14px;background:#F6F8FC;font-weight:800;font-size:12.5px;color:#5A6278;border-bottom:1px solid #F6F8FC}
    .mn-seg{display:flex;flex:none;border:1px solid #E5E9F5;border-radius:999px;overflow:hidden;background:#fff}
    .mn-seg button{border:0;background:none;padding:7px 12px;font-weight:700;font-size:12.5px;cursor:pointer;font-family:inherit;color:#5A6278}
    .mn-seg button.on{background:#E3E8FF;color:#3056ED}
    .mn-medios{display:flex;gap:8px;margin:2px 0 10px;flex-wrap:wrap}
    .mn-medios button{padding:7px 14px;border-radius:999px;border:1px solid #E5E9F5;background:#fff;font-weight:800;cursor:pointer;font-family:inherit;font-size:13px}
    .mn-medios button.on{border-color:#3056ED;background:#E3E8FF;color:#3056ED}
    .mn-compara{font-size:12.5px;color:#5A6278;margin:-4px 0 12px}
    .mn-curva{border:1px solid var(--border);border-radius:14px;overflow-x:auto}
    .mn-curva table{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap}
    .mn-curva th{background:#F6F8FC;color:#5A6278;font-weight:700;text-align:right;padding:7px 8px;text-transform:none;letter-spacing:0;font-size:12px;white-space:normal;line-height:1.2;vertical-align:bottom}
    .mn-curva td{text-align:right;padding:7px 8px;border-top:1px solid #F6F8FC}
    .mn-curva th:first-child,.mn-curva td:first-child{text-align:left}
    .mn-curva tr.on td{background:#EAF7EF}
    .mn-tag{background:#FFF4E5;color:#9A4F08;font-weight:800;font-size:11px;padding:1px 6px;border-radius:999px}
    .mn-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:10px;margin-bottom:12px}
    .mn-kpi{border:1px solid var(--border);border-radius:14px;padding:10px 12px}
    .mn-kpi small{display:block;color:#5A6278;font-size:12px} .mn-kpi b{font-size:20px}
    .btn-sec{padding:9px 14px;border-radius:10px;border:1px solid var(--border);background:#fff;font-weight:700;cursor:pointer;font-family:inherit}
  </style>
  <div class="mn-card">
    <div class="mn-top"><div><h2>⟦i:maletin⟧ Modelo de negocio · reservas de cancha</h2>
      <p>Elige con qué modelo cobras. Aplica a todas las reservas pagadas desde ese momento (app y web); lo ya cobrado no cambia. Academias, marketplace y torneos siguen igual.</p></div></div>
    <div class="mn-tabs">
      ${tab('1','⟦i:banco⟧','Modelo 1 · el actual','Comisión al dueño + cargo por servicio')}
      ${tab('2','⟦i:intercambio⟧','Modelo 2 · reparto de la pasarela','Tú pones la comisión al jugador y al dueño')}
    </div>
    ${cuerpo}
  </div>`;
  pintarSimModelo(sim);
}
const MN_PASO = {reparto_cliente_pct:5, cliente_pct:0.1, dueno_pct:0.1, banco_pct:0.1, pasarela_pct:0.1, igv_pct:1,
                 cliente_min:0.1, dueno_min:0.1, cliente_tope_pct:1, yape_pct:0.01, yape_fijo:0.01, tarjeta_fijo:0.01};
function mnToggle(k, v){
  document.querySelectorAll('.mn-seg[data-k="'+k+'"] button').forEach(b=>b.classList.toggle('on', b.dataset.v===v));
  mnSimular();
}
function mnPaso(k, d){
  const el = document.getElementById('mn_'+k); if(!el) return;
  const max = k==='reparto_cliente_pct' ? 100 : 999;
  el.value = String(Math.min(max, Math.max(0, Math.round(((+el.value||0)+d)*100)/100)));
  mnSimular();
}
function mnSimular(){
  clearTimeout(mnTimer);
  const rep = document.getElementById('mn_reparto_cliente_pct'), rt = document.getElementById('mn_rep_txt');
  if(rep && rt){ const v = Math.min(100, Math.max(0, +rep.value||0)); rt.textContent = 'El dueño paga el '+(100-v).toFixed(1).replace(/\.0$/,'')+' % restante'; }
  mnTimer = setTimeout(async ()=>{
    const r = await fetch('/pagos/modelo-negocio/simular',{method:'POST',headers:headers(),
      body:JSON.stringify({monto:mnMonto, moneda:mnMon, medio:mnMedio, params: mnTab==='2' ? mnValores() : {}})});
    if(r.ok){ const j = await r.json(); mnCfg.simulacion = j; pintarSimModelo(j); }
  }, 250);
}
function pintarSimModelo(sim){
  const el = document.getElementById('mn_sim'); if(!el || !sim) return;
  const s = sim.simbolo;
  const fila = (t, v, cls, color) => `<div class="mn-fila ${cls||''}"${color?` style="color:${color}"`:''}><span>${t}</span><span>${v}</span></div>`;
  const kpis = (x) => `<div class="mn-kpis">
      <div class="mn-kpi"><small>⟦i:usuario⟧ El jugador paga</small><b>${mnF(x.cliente_paga_centimos,s)}</b></div>
      <div class="mn-kpi"><small>⟦i:cancha⟧ El dueño recibe</small><b>${mnF(x.dueno_recibe_centimos,s)}</b></div>
      <div class="mn-kpi"><small>⟦i:etiqueta⟧ Comisión ⟦MARCA⟧</small><b style="color:#3056ED">${mnF(x.ingreso_pcg_centimos,s)}</b></div>
      ${mnTab==='2' ? `<div class="mn-kpi"><small>Costo de la pasarela (repartido)</small><b>${mnF(x.pasarela_total_centimos,s)}</b></div>`
        : `<div class="mn-kpi"><small>Margen tras la pasarela</small><b style="color:${x.margen_real_centimos<0?'#C13515':'#3056ED'}">${mnF(x.margen_real_centimos,s)}</b></div>`}</div>`;
  if(mnTab==='1'){
    const b = sim.modelo_1;
    el.innerHTML = kpis(b) + `<div class="mn-sim">
      ${fila('Precio de la cancha', mnF(sim.monto*100,s))}
      ${fila('Cargo por servicio al jugador', b.cargo_cliente_centimos?('+'+mnF(b.cargo_cliente_centimos,s)):'apagado', 'sub')}
      ${fila('⟦i:usuario⟧ El jugador paga', mnF(b.cliente_paga_centimos,s), 'fuerte')}
      ${fila('Comisión ⟦MARCA⟧ al dueño (5 %, con mínimo)', '−'+mnF(b.descuento_dueno_centimos,s), 'sub')}
      ${fila('⟦i:cancha⟧ El dueño recibe', mnF(b.dueno_recibe_centimos,s), 'fuerte')}
      ${fila('⟦i:etiqueta⟧ Ingreso ⟦MARCA⟧ (comisión + cargo)', mnF(b.ingreso_pcg_centimos,s), 'fuerte', '#3056ED')}
      ${fila('Pasarela que paga ⟦MARCA⟧ (Tarifas de pasarela)', '−'+mnF(b.pasarela_real_centimos,s), 'sub')}
      ${fila('Margen de ⟦MARCA⟧', mnF(b.margen_real_centimos,s), 'total', b.margen_real_centimos<0?'#C13515':'#3056ED')}
    </div>`;
    return;
  }
  const medios = sim.medios || ['tarjeta'];
  if(!medios.includes(mnMedio)) mnMedio = medios[0];
  const pm = sim.modelo_2_medios || {}; const a = pm[mnMedio] || sim.modelo_2;
  const nom = m => m==='yape' ? '⟦i:celular⟧ Yape' : (medios.length>1 ? '⟦i:tarjeta⟧ Tarjeta' : '⟦i:tarjeta⟧ Pasarela');
  const tabsMedio = medios.length>1 ? `<div class="mn-medios">${medios.map(m=>`<button type="button" class="${m===mnMedio?'on':''}" onclick="mnMedio='${m}';pintarSimModelo(mnCfg.simulacion)">${nom(m)}</button>`).join('')}</div>
    <div class="mn-compara">${medios.map(m=>`${nom(m)}: jugador ${mnF((pm[m]||{}).cliente_paga_centimos,s)} · dueño ${mnF((pm[m]||{}).dueno_recibe_centimos,s)}`).join(' &nbsp;|&nbsp; ')}</div>` : '';
  const partes = (a.partes_pasarela||[]).map(x=>fila(esc(x.nombre)+' ('+x.pct+' %)', mnF(x.centimos,s), 'sub')).join('');
  const sobre = a.sobre==='cobrado' ? 'sobre lo cobrado' : 'sobre el precio';
  el.innerHTML = tabsMedio + kpis(a) + `<div class="mn-sim">
    ${fila('Precio de la cancha', mnF(a.precio_centimos,s))}
    ${partes}
    ${a.fijo_centimos ? fila('Fijo por cobro', mnF(a.fijo_centimos,s), 'sub') : ''}
    ${a.igv_aplica ? fila('IGV / IVA de la pasarela', mnF(a.igv_centimos,s), 'sub') : ''}
    ${fila('Comisión total de la pasarela <small style="color:#5A6278">('+sobre+(a.igv_aplica?'':' · sin IGV')+')</small>', mnF(a.pasarela_total_centimos,s), 'fuerte')}
    ${fila('· lo paga el jugador ('+(+a.reparto_pct||0)+' %)', mnF(a.pasarela_cliente_centimos,s), 'sub')}
    ${fila('· lo paga el dueño ('+(100-(+a.reparto_pct||0))+' %)', mnF(a.pasarela_dueno_centimos,s), 'sub')}
    ${fila('Dueño recibe antes de comisión PCG', mnF(a.base_dueno_centimos,s), 'sub')}
    ${fila('Jugador paga antes de comisión PCG', mnF(a.base_cliente_centimos,s), 'sub')}
    ${fila('Comisión ⟦MARCA⟧ al jugador'+(a.cliente_min_aplicado?' <small style="color:#9A4F08">· mínimo ('+a.cliente_pct_efectivo+' %)</small>':''), mnF(a.pcg_cliente_centimos,s), 'sub')}
    ${fila('Comisión ⟦MARCA⟧ al dueño', mnF(a.pcg_dueno_centimos,s), 'sub')}
    ${fila('⟦i:usuario⟧ El jugador paga', mnF(a.cliente_paga_centimos,s)+' <small style="color:#5A6278">(+'+mnF(a.cargo_cliente_centimos,s)+')</small>', 'fuerte')}
    ${fila('⟦i:cancha⟧ El dueño recibe', mnF(a.dueno_recibe_centimos,s)+' <small style="color:#5A6278">(−'+mnF(a.descuento_dueno_centimos,s)+')</small>', 'fuerte')}
    ${fila('⟦i:etiqueta⟧ Comisión ⟦MARCA⟧', mnF(a.ingreso_pcg_centimos,s), 'fuerte', '#3056ED')}
    ${fila('La pasarela cobra de verdad (sobre lo cobrado)', '−'+mnF(a.pasarela_real_centimos,s), 'sub')}
    ${fila('⟦MARCA⟧ gana de verdad', mnF(a.margen_real_centimos,s), 'total', a.margen_real_centimos<0?'#C13515':'#3056ED')}
  </div>
  ${(sim.curva||[]).length ? `<div class="mn-h" style="margin-top:16px">⟦i:tendencia⟧ Según el precio de la cancha <small>(${nom(mnMedio)} · con lo que tienes en pantalla)</small></div>
  <div class="mn-curva"><table><thead><tr><th>Cancha</th><th>Jugador paga</th><th>Comisión jugador</th><th>%</th><th>Dueño recibe</th><th>PCG gana</th></tr></thead><tbody>
  ${sim.curva.map(c0=>{ const c = (c0.por_medio||{})[mnMedio] || c0; return `<tr class="${Math.abs(c0.precio-sim.monto)<0.005?'on':''}"><td>${mnF(c0.precio*100,s)}</td><td>${mnF(c.cliente_paga_centimos,s)}</td>
    <td>${mnF(c.pcg_cliente_centimos,s)}${c.cliente_min_aplicado?' <span class="mn-tag">mín.</span>':''}</td><td><b>${c.cliente_pct_efectivo} %</b></td>
    <td>${mnF(c.dueno_recibe_centimos,s)}</td><td style="color:#3056ED;font-weight:800">${mnF(c.margen_real_centimos!=null?c.margen_real_centimos:c.ingreso_pcg_centimos,s)}</td></tr>`; }).join('')}
  </tbody></table></div>` : ''}
`;
}
async function usarModelo(m){
  const r = await fetch('/pagos/modelo-negocio',{method:'POST',headers:headers(),body:JSON.stringify({modelo_reservas:m})});
  if(r.status===401){ salir(); return; }
  if(r.ok){ toast('Ahora las reservas se cobran con el modelo '+m+' ✓'); mnTab=m; cargarModeloNegocio(); }
  else toast('No se pudo cambiar el modelo');
}
async function guardarModeloNegocio(usar){
  const msg = document.getElementById('mn_msg');
  const body = {monedas: {}};
  if(usar) body.modelo_reservas = '2';
  body.monedas[mnMon] = mnValores();
  const r = await fetch('/pagos/modelo-negocio',{method:'POST',headers:headers(),body:JSON.stringify(body)});
  if(r.status===401){ salir(); return; }
  const j = await r.json().catch(()=>({}));
  if(!r.ok){ if(msg) msg.textContent = 'No se pudo guardar: '+(j.detail||r.status); return; }
  toast(usar ? 'Guardado: las reservas ya se cobran con el modelo 2 ✓' : 'Comisiones guardadas ✓');
  cargarModeloNegocio();
}

// --- Cargo por servicio al cliente (Cobros → Cargo por servicio) --------
let cargoCfg = null;
const CS_LINEAS = {reservas:'Reservas de cancha', academias:'Academias', marketplace:'Marketplace', torneos:'Torneos'};
async function cargarCargoServicio(){
  const box = document.getElementById('cargoPanel');
  if(!box) return;
  box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/pagos/cargo-servicio/config',{headers:headers(), cache:'no-store'});
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json(); cargoCfg = j.config;
    const inp = (id, v, step, w) => `<input id="${id}" type="number" min="0" step="${step}" value="${v}" style="width:${w||88}px;padding:8px;border-radius:10px;border:1px solid var(--border)">`;
    const sc = j.sin_cargo || {};
    const flags = Object.entries(CS_LINEAS).map(([l,n])=>`
      <label style="display:flex;gap:8px;align-items:center;padding:8px 12px;border:1px solid var(--border);border-radius:12px;font-weight:700;font-size:13px">
        <input type="checkbox" id="cs_act_${l}" ${cargoCfg.activo[l]?'checked':''} style="width:auto"> ${n}
        ${cargoCfg.activo[l] && (sc[l]||0)>0 ? `<span class="liq-tag" title="Cobros en línea de los últimos 30 días que llegaron SIN cargo (APK viejo)">${sc[l]} sin cargo</span>`:''}
      </label>`).join('');
    const monedas = Object.entries(cargoCfg.monedas).map(([m,p])=>`
      <div style="display:flex;gap:10px;align-items:end;flex-wrap:wrap;padding:8px 10px;border:1px solid var(--border);border-radius:12px">
        <div style="font-weight:800;min-width:70px">${esc(p.simbolo)} · ${m}</div>
        <label style="font-size:12px">% base<br>${inp('cs_'+m+'_pct', p.pct, '0.1', 70)}</label>
        <label style="font-size:12px">hasta (${esc(p.simbolo)})<br>${inp('cs_'+m+'_tramo', p.tramo, '1', 80)}</label>
        <label style="font-size:12px">% excedente<br>${inp('cs_'+m+'_pct_exc', p.pct_exc, '0.1', 70)}</label>
        <label style="font-size:12px">mínimo (${esc(p.simbolo)})<br>${inp('cs_'+m+'_min', p.min, '0.5', 70)}</label>
        <label style="font-size:12px" title="Red de seguridad: si comisión + cargo no cubre la pasarela + este margen, el cargo sube solo">margen mín. (${esc(p.simbolo)})<br>${inp('cs_'+m+'_margen_min', p.margen_min, '0.5', 70)}</label>
      </div>`).join('');
    const textos = ['reservas','academias'].map(l=>{
      const t = cargoCfg.textos[l] || {componentes:[], por_deporte:{}};
      const comps = (t.componentes||[]).map((c,i)=>`
        <div style="display:grid;grid-template-columns:180px 70px 1fr;gap:8px;align-items:start;margin-bottom:6px" data-cs-comp="${l}">
          <input data-k="nombre" value="${esc(c.nombre||'')}" placeholder="Nombre" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
          <input data-k="pct" type="number" step="0.5" min="0" value="${c.pct||0}" title="Peso referencial (%)" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
          <input data-k="detalle" value="${esc(c.detalle||'')}" placeholder="Qué cubre" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
          <input data-k="clave" type="hidden" value="${esc(c.clave||'')}">
        </div>`).join('');
      const dep = Object.entries(t.por_deporte||{}).map(([d,x])=>`
        <div style="display:grid;grid-template-columns:110px 180px 1fr;gap:8px;margin-bottom:6px" data-cs-dep="${l}">
          <input data-k="deporte" value="${esc(d)}" readonly style="padding:8px;border-radius:10px;border:1px solid var(--border);background:#F6F8FC">
          <input data-k="nombre" value="${esc(x.nombre||'')}" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
          <input data-k="detalle" value="${esc(x.detalle||'')}" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
        </div>`).join('');
      return `<div class="card" style="margin-bottom:12px">
        <div style="font-weight:800;font-size:15px;margin-bottom:4px">ⓘ Desglose que ve el cliente · ${CS_LINEAS[l]}</div>
        <div style="color:#5A6278;font-size:12.5px;margin-bottom:8px">Describe SOLO lo que ⟦MARCA⟧ entrega (nunca mantenimiento ni servicios del local: eso son servicios extra del dueño). Los pesos son referenciales; el cliente paga el total. Se congela en cada pago.</div>
        <div style="font-size:12px;color:#5A6278;display:grid;grid-template-columns:180px 70px 1fr;gap:8px;margin-bottom:4px"><b>Componente</b><b>Peso %</b><b>Qué cubre</b></div>
        ${comps}
        <div style="font-weight:700;font-size:13px;margin:10px 0 4px">Texto del último componente por deporte</div>
        ${dep || '<div style="color:#5A6278;font-size:12.5px">Sin variantes por deporte.</div>'}
      </div>`;
    }).join('');
    box.innerHTML = `
      <div class="card" style="margin-bottom:12px;background:#EAF7EF">
        <div style="font-weight:800;font-size:15px;margin-bottom:4px">Dos lados: quien paga y quien recibe</div>
        <div style="color:#5A6278;font-size:12.5px">Quien RECIBE paga la comisión de siempre (5 % con mínimo). Quien PAGA ve una línea aparte <b>"Cargo por servicio ⟦MARCA⟧"</b>:
          <b>${esc(cargoCfg.regla.PEN)}</b>. ⟦MARCA⟧ absorbe la pasarela: <b>margen = comisión + cargo − pasarela</b>.
          Una sola regla para reservas y academias; un pago = un cargo (pagar en familia sale más barato que por separado).
          Si la línea está APAGADA, el checkout no muestra la línea y todo sigue como hoy.</div>
      </div>
      <div class="card" style="margin-bottom:12px">
        <div style="font-weight:800;font-size:15px;margin-bottom:8px">Encendido por línea</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap">${flags}</div>
        <div style="color:#5A6278;font-size:12.5px;margin-top:8px">Un APK anterior sigue cobrando sin cargo: el contador "sin cargo" mide cuánto se está dejando de cobrar. La web aplica el cargo al instante.</div>
      </div>
      <div class="card" style="margin-bottom:12px">
        <div style="font-weight:800;font-size:15px;margin-bottom:8px">Regla por moneda</div>
        <div style="display:flex;flex-direction:column;gap:8px">${monedas}</div>
      </div>
      ${textos}
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:14px">
        <button class="btn-ap" onclick="guardarCargoServicio()">Guardar cargo por servicio</button>
        <span id="cs_msg" style="font-size:12.5px;color:#5A6278"></span>
      </div>
      <div class="card">
        <div style="font-weight:800;font-size:15px;margin-bottom:6px">⟦i:calculadora⟧ Simulador de un cobro con cargo</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin-bottom:10px">
          <label style="font-size:12px">Línea<br><select id="cs_sim_linea" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
            ${Object.entries(CS_LINEAS).map(([l,n])=>`<option value="${l}"${j.simulacion.linea===l?' selected':''}>${n}</option>`).join('')}</select></label>
          <label style="font-size:12px">Monto<br>${inp('cs_sim_monto', j.simulacion.base_soles, '0.5', 100)}</label>
          <label style="font-size:12px">Moneda<br><select id="cs_sim_mon" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
            <option value="PEN">S/ · Perú</option><option value="USD">$ · Ecuador</option><option value="BOB">Bs · Bolivia</option></select></label>
          <label style="font-size:12px">Medio<br><select id="cs_sim_medio" style="padding:8px;border-radius:10px;border:1px solid var(--border)">
            <option value="tarjeta">Tarjeta</option><option value="yape">Yape</option></select></label>
          <button class="btn-rc" onclick="simularCargo()">Calcular</button>
        </div>
        <div id="cs_sim_out">${cargoSimHtml(j.simulacion)}</div>
      </div>`;
  }catch(e){ box.innerHTML='<div class="card">Error de red.</div>'; }
}
function cargoSimHtml(x){
  const S = n => x.simbolo + ' ' + (Math.round(n*100)/100).toFixed(2);
  const neg = x.margen_soles < 0;
  return `<div class="liq-resumen" style="gap:8px">
      <span class="liq-mini">Precio ${S(x.base_soles)}</span>
      <span class="liq-mini liq-mini-pcg">+ Cargo por servicio ${S(x.cargo_soles)}${x.ajuste_soles>0?' (incl. '+S(x.ajuste_soles)+' de la red de seguridad)':''}</span>
      <span class="liq-mini" style="font-weight:800">Paga el cliente ${S(x.total_soles)}</span>
      <span class="liq-mini liq-mini-neto">Recibe el dueño/academia ${S(x.recibe_soles)}</span>
      <span class="liq-mini liq-mini-pcg">Comisión ${S(x.comision_soles)}</span>
      <span class="liq-mini" style="background:#FFF4E5;color:#9A4F08">Pasarela (${x.medio}) −${S(x.pasarela_soles)}</span>
      <span class="liq-mini" style="background:${neg?'#FEF0ED':'#EAF7EF'};color:${neg?'#C13515':'#3056ED'};font-weight:800">Margen ⟦MARCA⟧ ${S(x.margen_soles)}</span>
    </div>
    <div style="color:#5A6278;font-size:12.5px;margin-top:8px">Regla: ${esc(x.regla)}. Desglose ⓘ: ${(x.desglose||[]).map(d=>esc(d.nombre)+' '+S(d.monto_centimos/100)).join(' · ')}.${neg?' <b style="color:#C13515">Con esta tarifa de pasarela pierdes plata en este monto.</b>':''}</div>`;
}
async function simularCargo(){
  const q = new URLSearchParams({monto: document.getElementById('cs_sim_monto').value||0, moneda: document.getElementById('cs_sim_mon').value,
    medio: document.getElementById('cs_sim_medio').value, linea: document.getElementById('cs_sim_linea').value});
  const r = await fetch('/pagos/cargo-servicio/config?'+q.toString(),{headers:headers(), cache:'no-store'});
  if(!r.ok) return;
  const j = await r.json();
  document.getElementById('cs_sim_out').innerHTML = cargoSimHtml(j.simulacion);
}
async function guardarCargoServicio(){
  if(!cargoCfg) return;
  const body = {activo:{}, monedas:{}, textos:{}};
  for(const l of Object.keys(CS_LINEAS)){ const el = document.getElementById('cs_act_'+l); if(el) body.activo[l] = el.checked; }
  for(const m of Object.keys(cargoCfg.monedas)){
    body.monedas[m] = {};
    for(const k of ['pct','tramo','pct_exc','min','margen_min']){ const el = document.getElementById('cs_'+m+'_'+k); if(el) body.monedas[m][k] = Number(el.value||0); }
  }
  for(const l of ['reservas','academias']){
    const comps = [...document.querySelectorAll(`[data-cs-comp="${l}"]`)].map(row=>({
      clave: row.querySelector('[data-k="clave"]').value, nombre: row.querySelector('[data-k="nombre"]').value,
      pct: Number(row.querySelector('[data-k="pct"]').value||0), detalle: row.querySelector('[data-k="detalle"]').value}));
    const dep = {};
    for(const row of document.querySelectorAll(`[data-cs-dep="${l}"]`)) dep[row.querySelector('[data-k="deporte"]').value] = {nombre: row.querySelector('[data-k="nombre"]').value, detalle: row.querySelector('[data-k="detalle"]').value};
    body.textos[l] = {componentes: comps, por_deporte: dep};
  }
  const msg = document.getElementById('cs_msg'); msg.textContent = 'Guardando…';
  const r = await fetch('/pagos/cargo-servicio/config',{method:'POST',headers:headers(),body:JSON.stringify(body)});
  if(r.ok){ toast('Cargo por servicio guardado ✓'); cargarCargoServicio(); }
  else { let d=''; try{ d=(await r.json()).detail||''; }catch(e){} msg.textContent = d || 'Valores inválidos.'; }
}

// --- Identidad (DNI): revocar la verificación 1 DNI = 1 cuenta ------------------
async function cargarDni(){
  const box = document.getElementById('dniPanel');
  if(!LISTAS.dni) box.innerHTML = '<div class="card">Cargando…</div>';
  try{
    const r = await fetch('/admin/api/dni/verificaciones',{headers:headers(), cache:'no-store'});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const j = await r.json(), cuentas = j.cuentas||[];
    const fila = c => `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:12px 0;border-top:1px solid var(--border)">
        <div style="min-width:0">
          <b style="word-break:break-all">${esc(c.email)}</b>
          <div style="color:var(--muted);font-size:12px;overflow-wrap:anywhere">
            ${Number(c.dnis)||0} ${c.dnis===1?'documento':'documentos'} · huella ${(c.hashes||[]).map(esc).join(', ')}…</div>
        </div>
        <button class="btn-rc" onclick="revocarDni(${jsa(c.email)})">Revocar</button>
      </div>`;
    listaTorre('dni', {cont:box, items:cuentas, unidad:['cuenta','cuentas'], porPagina:20, buscar:'Buscar por correo o huella',
      texto:c=>c.email+' '+(c.hashes||[]).join(' '),
      filtros:[{id:'varios', etiqueta:'Todas las cuentas', opciones:opcionesDe(cuentas, c=>c.dnis>1?'mas':'uno', {uno:'Con un documento', mas:'Con más de un documento'}), pasa:(c,v)=>(c.dnis>1)===(v==='mas')}],
      vacio:'<div class="empty">Aún no hay documentos verificados.</div>',
      pintar:pag=>`<div class="card"><div class="top"><h3>Documentos verificados</h3><b>${Number(j.total)||0}</b></div>
        <p style="color:var(--muted);font-size:13px;margin:6px 0 4px">Cada documento (guardado solo como huella, nunca el número) queda ligado a una
          cuenta. <b>Revocar</b> lo libera para volver a verificarlo en la cuenta correcta. El estado "verificado" del
          lado del app se limpia aparte, desde el app del usuario.</p>${pag.map(fila).join('')}</div>`});
  }catch(e){ box.innerHTML='<div class="card">Error al cargar.</div>'; }
}

async function revocarDni(email){
  if(!await modalConfirmar('¿Revocar la verificación?', 'El documento de '+email+' quedará libre para volver a verificarse en otra cuenta.', 'Revocar', {peligro:true})) return;
  const r = await fetch('/admin/api/dni/revocar',
    {method:'POST',headers:headers(),body:JSON.stringify({email})});
  if(r.ok){ toast('Verificación revocada'); cargarDni(); } else toast('No se pudo revocar.');
}

// --- Disputas del marketplace: el operador libera al vendedor o reembolsa ------
async function cargarDisputas(){
  const box = document.getElementById('disputas');
  try{
    const r = await fetch('/admin/api/ventas/disputas',{headers:headers(), cache:'no-store'});
    if(r.status===401){ salir(); return; }
    if(!r.ok){ box.innerHTML='<div class="card">No se pudo cargar.</div>'; return; }
    const d = (await r.json()).disputas||[];
    anotarCola('disputas', d.length, 'balanza', d.map(v=>({t:v.creado_en, texto:'Disputa · '+(v.producto_nombre||'Producto')+' · '+dinero(v.monto_soles, v.moneda), sec:'disputas'})));
    const fila = v => `
      <div style="padding:14px 0;border-top:1px solid var(--border)">
        <div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <div style="min-width:0;overflow-wrap:anywhere">
            <b>${esc(v.producto_nombre||'Producto')}</b>
            <div style="color:var(--muted);font-size:13px">
              Comprador: ${esc(v.comprador_nombre||v.comprador_email)} ·
              Vendedor: ${esc(v.vendedor_nombre||v.vendedor_email)}</div>
            <div style="color:var(--muted);font-size:12px">${fmtFecha(v.creado_en)}</div>
          </div>
          <div style="text-align:right;white-space:nowrap">
            <div style="font-weight:800;font-size:17px">${dinero(v.monto_soles, v.moneda)}</div>
            <div style="color:var(--muted);font-size:12px">neto ${dinero(v.neto_soles, v.moneda)}</div>
          </div>
        </div>
        <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap">
          <button class="btn-ap" onclick="resolverDisputa(${Number(v.id)},'liberar')">Liberar al vendedor</button>
          <button class="btn-rc" onclick="resolverDisputa(${Number(v.id)},'reembolsar')">Reembolsar al comprador</button>
        </div>
      </div>`;
    listaTorre('disputas', {cont:box, items:d, unidad:['disputa','disputas'], porPagina:10, buscar:'Buscar por producto, comprador o vendedor',
      texto:v=>[v.producto_nombre, v.comprador_nombre, v.comprador_email, v.vendedor_nombre, v.vendedor_email].join(' '),
      filtros:[{id:'moneda', etiqueta:'Todos los países', opciones:opcionesDe(d, v=>monedaIso(v.moneda), nombreMoneda), pasa:(v,m)=>monedaIso(v.moneda)===m}],
      vacio:'<div class="empty"><span class="t-vacio">⟦i:check⟧</span><div style="font-weight:800;font-size:17px;margin-top:10px;color:var(--ink)">Sin disputas abiertas</div><div style="font-weight:500;font-size:13.5px;margin-top:4px">Aparecen cuando un comprador reporta un problema con su pedido.</div></div>',
      pintar:pag=>`<div class="card"><h3>Órdenes en disputa</h3>
        <p style="color:var(--muted);font-size:13px;margin:6px 0 4px">El comprador reportó un problema. Revisa (chat y pruebas) y decide: liberar
          el pago al vendedor o reembolsar al comprador (la devolución se hace fuera de la torre).</p>${pag.map(fila).join('')}</div>`});
  }catch(e){ box.innerHTML='<div class="card">Error al cargar disputas.</div>'; }
}

async function resolverDisputa(id, accion){
  if(!await (accion==='liberar'
    ? modalConfirmar('¿Liberar el pago al vendedor?', 'Le das la razón al vendedor: su neto pasa a "por recibir".', 'Liberar al vendedor')
    : modalConfirmar('¿Reembolsar al comprador?', 'El neto no se libera al vendedor. La devolución al comprador la haces tú, fuera de la torre.', 'Reembolsar', {peligro:true}))) return;
  const r = await fetch('/admin/api/venta/'+id+'/resolver',
    {method:'POST',headers:headers(),body:JSON.stringify({accion})});
  if(r.ok){ toast('Disputa resuelta'); cargarDisputas(); } else toast('No se pudo resolver.');
}

// --- Liquidaciones: pagos pendientes de ⟦MARCA⟧ al dueño (reservas online) ---
async function cargarLiquidaciones(){
  const box = document.getElementById('liquidaciones');
  try{
    // no-store: sin esto el navegador puede CACHEAR el GET y, tras marcar un
    // pago, la lista se re-pintaba con la respuesta VIEJA (bug reportado por
    // el director: "tengo que refrescar para ver el cambio").
    const r = await fetch('/pagos/liquidaciones/pendientes',
        {headers:headers(), cache:'no-store'});
    if(r.status===401){ salir(); return; }
    if(!r.ok) throw new Error(r.status);
    const j = await r.json();
    const pend = j.pendientes||[], cuentas = j.cuentas||{}, AVISO = j.aviso_dias||3;
    liqBcp = j.bcp||{cuenta:'',tipo:'C'}; liqLotes = j.lotes||[];
    const mon = p => p.moneda;
    kpi.liqTotal = sumaPorMoneda(pend, p=>p.neto_soles, mon); kpi.liqN = pend.length;
    anotarCola('liqAtras', j.atrasadas||0, 'billete', pend.slice(-8).map(p=>({t:p.creado_en, texto:'Por liquidar '+dinero(p.neto_soles, p.moneda)+' · '+(p.concepto||p.dueno_id||''), sec:'liquidaciones'})));
    // Desarma el concepto "Local · Cancha · Jugador · Día hora" para agrupar
    // por LOCAL y sub-agrupar por CANCHA (pedido del director: cuánto se lleva
    // cada local, cada cancha y cuánto le toca a ⟦MARCA⟧).
    const partes = c => (c||'').split(' · ');
    const localDe = p => partes(p.concepto)[0] || (p.dueno_id||'—');
    const canchaDe = p => { const s = partes(p.concepto);
      return s.length >= 4 ? s[1] : s[0] || '—'; };
    const restoDe = p => { const s = partes(p.concepto);
      return s.slice(s.length >= 4 ? 2 : 1).join(' · '); };
    const atrasada = p => (p.dias||0)>=AVISO;
    const suma = (xs, k) => xs.reduce((a,p)=>a+(p[k]||0), 0);
    const chips = (xs, m, conCargo) => { const mar = suma(xs,'margen_soles'), cargo = suma(xs,'cargo_servicio_soles'); return `
      <span class="liq-mini">Bruto ${dinero(suma(xs,'bruto_soles'), m)}</span>
      <span class="liq-mini liq-mini-pcg">Comisión ⟦MARCA⟧ ${dinero(suma(xs,'comision_soles'), m)}</span>
      ${conCargo && cargo>0?`<span class="liq-mini liq-mini-pcg" title="Cargo por servicio que pagaron los clientes además del precio (Cobros → Cargo por servicio)">Cargo por servicio ${dinero(cargo, m)}</span>`:''}
      <span class="liq-mini" style="background:#FFF4E5;color:#9A4F08" title="Real si la pasarela ya la publicó; si no, estimada con Cobros → Tarifas de pasarela">Pasarela −${dinero(suma(xs,'pasarela_soles'), m)}</span>
      <span class="liq-mini" style="background:${mar<0?'#FEF0ED':'#F3F5FF'};color:${mar<0?'#C13515':'#2442C4'}" title="Comisión + cargo por servicio − pasarela">Margen ${dinero(mar, m)}</span>
      <span class="liq-mini liq-mini-neto">Neto a dueños ${dinero(suma(xs,'neto_soles'), m)}</span>`; };

    // Un grupo = local + dueño + MONEDA: así ningún subtotal mezcla monedas.
    const grupos = new Map();
    for(const p of pend){
      const m = monedaIso(p.moneda), k = [localDe(p), p.dueno_id||'', m].join('||');
      if(!grupos.has(k)) grupos.set(k, {local: localDe(p), dueno: p.dueno_id||'—', moneda: m, items: []});
      grupos.get(k).items.push(p);
    }
    const FUENTE = {real:['real','Comisión real leída de la pasarela'], saldo:['saldo','Pagado con saldo: la pasarela se pagó al recargar']};
    const fila = p => { const m = p.moneda, [fu, fuT] = FUENTE[p.pasarela_fuente]||['est.','Estimada con la tarifa configurada; la pasarela publica la real horas después']; return `
        <div class="liq-row"${atrasada(p)?' style="border-left:3px solid #C13515;padding-left:10px"':''}>
          <div style="min-width:0">
            <div class="liq-dueno">${esc(canchaDe(p))}${atrasada(p)?` <span style="color:#C13515;font-size:12px;font-weight:800">· hace ${Number(p.dias)} días</span>`:''}${p.liberada===false?` <span class="liq-tag">se libera ${fmtFecha(p.disponible_en)}</span>`:''}</div>
            <div class="liq-det">${esc(restoDe(p))} · ${fmtFecha(p.creado_en)}</div>
          </div>
          <div class="liq-der">
            <div class="liq-monto" title="${esc('Bruto '+dinero(p.bruto_soles,m)+' − comisión '+dinero(p.comision_soles,m)+(p.medio?' · '+p.medio:''))}">${dinero(p.neto_soles, m)}</div>
            <div class="liq-det" style="font-size:11.5px">${(p.cargo_servicio_soles||0)>0?`cargo por servicio ${dinero(p.cargo_servicio_soles, m)} · `:''}pasarela −${dinero(p.pasarela_soles, m)} <span title="${fuT}">(${fu})</span> · margen <b style="color:${(p.margen_soles||0)<0?'#C13515':'#2442C4'}">${dinero(p.margen_soles, m)}</b></div>
            <button class="liq-btn" onclick="pagarLiquidacion(${jsa(p.reserva_id)},${jsa(dinero(p.neto_soles, m))},${jsa(monedaIso(m))})">Marcar pagado</button>
          </div>
        </div>`; };
    const bloque = g => {
      const porCancha = new Map();
      for(const p of g.items){ const c = canchaDe(p); if(!porCancha.has(c)) porCancha.set(c, []); porCancha.get(c).push(p); }
      const cta = cuentas[g.dueno] || {tiene:false};
      const ctaHtml = cta.tiene
        ? `<div class="liq-cuenta">${cta.canal==='archivo'?'⟦i:banco⟧':'⟦i:celular⟧'} <span>${esc(cta.etiqueta)}</span>
             <button class="liq-copy" onclick="copiarTexto(${jsa(cta.cuenta_pago||cta.numero||'')})" title="Copiar ${cta.cci?'CCI':'número'}">Copiar</button>
             ${cta.canal==='archivo'?'<span class="liq-tag ok">entra al lote BCP</span>':'<span class="liq-tag">pago a mano</span>'}</div>`
        : `<div class="liq-cuenta sin">⟦i:alerta⟧ Sin cuenta de cobro: el dueño aún no registró dónde recibir (Billetera → Cuenta de cobro, en la app o en Ingresos de la web).</div>`;
      return `
      <div class="card" style="padding:16px 18px;margin-bottom:14px">
        <div class="liq-grupo-top">
          <div style="min-width:0">
            <div class="liq-grupo-local">${esc(g.local)} <span class="liq-tag">${MONEDAS[g.moneda].pais} · ${MONEDAS[g.moneda].s}</span></div>
            <div class="liq-grupo-dueno">${esc(g.dueno)} · ${g.items.length} ${g.items.length===1?'pago pendiente':'pagos pendientes'}</div>
            ${ctaHtml}
          </div>
          <div class="liq-grupo-tot">${chips(g.items, g.moneda, false)}</div>
        </div>
        ${porCancha.size > 1 ? `<div class="liq-canchas">${[...porCancha].map(([c,xs])=>
          `<span class="liq-cancha">${esc(c)} · ${xs.length} ${xs.length===1?'pago':'pagos'} · neto ${dinero(suma(xs,'neto_soles'), g.moneda)}</span>`).join('')}</div>` : ''}
        <div style="margin-top:4px">${g.items.map(fila).join('')}</div>
      </div>`;
    };
    const atras = pend.filter(atrasada);
    const banner = atras.length ? `<div class="card" style="border-left:4px solid #C13515;background:#FEF0ED;padding:12px 16px;margin-bottom:12px">
        <b style="color:#C13515">⟦i:reloj⟧ ${atras.length} ${atras.length===1?'liquidación lleva':'liquidaciones llevan'} ${AVISO}+ días sin pagar</b>
        <span style="color:var(--muted);font-size:13px"> · ${dineros(sumaPorMoneda(atras, p=>p.neto_soles, mon))} · la más antigua hace ${Number(j.mas_antigua_dias)||0} días. Transfiere y marca pagado: el recordatorio diario por WhatsApp sigue hasta que quede en cero.</span>
      </div>` : '';
    // Los filtros se aplican al grupo; los totales de arriba son los de lo filtrado.
    const TIPO = {reservas:'Reservas', ventas:'Marketplace', bodega:'Bodega', torneos:'Torneos', boleador:'Boleadores'};
    const tipoDe = p => ({venta_producto:'ventas', venta_bodega:'bodega', inscripcion_torneo_ingreso:'torneos', liquidacion_boleador:'boleador'}[p.tipo]||'reservas');
    const gs = [...grupos.values()];
    const estados = [['atrasadas','Atrasadas'], ['sin_cuenta','Sin cuenta de cobro'], ['archivo','Entran al lote BCP'], ['manual','Pago a mano']];
    const pasaEstado = (g, v) => { const c = cuentas[g.dueno]||{tiene:false};
      return v==='atrasadas' ? g.items.some(atrasada) : v==='sin_cuenta' ? !c.tiene : v==='archivo' ? !!c.tiene && c.canal==='archivo' : !!c.tiene && c.canal!=='archivo'; };
    box.innerHTML = `${banner}<div id="liqLista"></div>${lotesHtml()}`;
    listaTorre('liq', {cont:document.getElementById('liqLista'), items:gs, unidad:['local por pagar','locales por pagar'], porPagina:10, buscar:'Buscar por local, dueño, cancha o jugador',
      texto:g=>g.local+' '+g.dueno+' '+((cuentas[g.dueno]||{}).etiqueta||'')+' '+g.items.map(p=>p.concepto+' '+p.reserva_id).join(' '),
      filtros:[{id:'moneda', etiqueta:'Todos los países', opciones:opcionesDe(gs, g=>g.moneda, nombreMoneda), pasa:(g,v)=>g.moneda===v},
        {id:'estado', etiqueta:'Todos los estados', opciones:estados.filter(e=>gs.some(g=>pasaEstado(g,e[0]))), pasa:pasaEstado},
        {id:'tipo', etiqueta:'Todo tipo de pago', opciones:opcionesDe(pend, tipoDe, TIPO), pasa:(g,v)=>g.items.some(p=>tipoDe(p)===v)}],
      vacio:`<div class="empty"><span class="t-vacio">⟦i:check⟧</span>
        <div style="font-weight:800;font-size:17px;margin-top:10px;color:var(--ink)">Todo liquidado</div>
        <div style="font-weight:500;font-size:13.5px;margin-top:4px">No tienes pagos pendientes a dueños.</div></div>`,
      pintar:(pag, vis)=>{
        const xs = vis.flatMap(g=>g.items), tot = sumaPorMoneda(xs, p=>p.neto_soles, mon);
        return `<div class="liq-head">
          <div style="min-width:0">
            <div class="liq-total">${Object.entries(tot).map(([m,n])=>`<span>${dinero(n,m)}</span>`).join('')}</div>
            <div class="liq-sub">${xs.length===1?'1 pago pendiente':xs.length+' pagos pendientes'} · reservas online, ventas y torneos · transfiere el neto y márcalo</div>
            ${Object.keys(tot).map(m=>`<div class="liq-resumen">${chips(xs.filter(p=>monedaIso(p.moneda)===m), m, true)}</div>`).join('')}
          </div>
          <button class="liq-btn" style="padding:11px 18px;font-size:14px" onclick="abrirLote()">⟦i:caja⟧ Liquidar por lote (BCP)</button>
        </div>${pag.map(bloque).join('')}`;
      }});
  }catch(e){
    box.innerHTML = '<div class="empty">No se pudieron cargar las liquidaciones.<br><button type="button" class="btn-sec" style="margin-top:12px" onclick="cargarLiquidaciones()">Reintentar</button></div>';
  }
}
// ── Liquidación POR LOTE: agrupa por dueño, archivo Telecrédito BCP, marca todo pagado ──
let liqBcp = {cuenta:'', tipo:'C'}, liqLotes = [], loteActual = null;
function copiarTexto(t){ if(!t) return; navigator.clipboard.writeText(t).then(()=>toast('Copiado ✓')).catch(()=>toast(t)); }
function lotesHtml(){
  if(!liqLotes.length) return '';
  return `<div class="card" style="padding:14px 18px;margin-top:6px">
    <div style="font-weight:800;font-size:14px;margin-bottom:6px">Lotes de liquidación</div>
    ${liqLotes.map(l=>`<div class="liq-lote">
      <span>${fmtFecha(l.creado_en)} · <b>${esc(l.id)}</b> · ${l.n_archivo} al BCP por ${dinero(l.total_archivo_soles, l.moneda)}${l.total_manual_soles?` · a mano ${dinero(l.total_manual_soles, l.moneda)}`:''}${l.referencia?` · ref ${esc(l.referencia)}`:''}</span>
      <span>${l.estado==='pagado'?'<span class="liq-tag ok">pagado</span>':'<span class="liq-tag">preparado</span>'}
        <button class="liq-copy" onclick="descargarLote(${jsa(l.id)},'csv')">CSV</button>
        ${l.n_archivo?`<button class="liq-copy" onclick="descargarLote(${jsa(l.id)},'txt')">TXT BCP</button>`:''}</span>
    </div>`).join('')}
  </div>`;
}
async function descargarLote(id, tipo){
  const url = '/pagos/liquidaciones/lote/'+encodeURIComponent(id)+(tipo==='txt'?'/telecredito.txt':'/detalle.csv');
  const r = await fetch(url,{headers:headers(), cache:'no-store'});
  if(!r.ok){ let m='No se pudo generar el archivo.'; try{ m = (await r.json()).detail || m; }catch(e){} toast(m); return; }
  const blob = await r.blob(); const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'pichangol_'+id+(tipo==='txt'?'_bcp.txt':'.csv'); document.body.appendChild(a); a.click();
  setTimeout(()=>{ URL.revokeObjectURL(a.href); a.remove(); }, 800);
}
async function abrirLote(){
  const {ov, cerrar} = abrirModal(`<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px">
        <div><h2>Liquidar por lote · Telecrédito BCP</h2>
        <div class="tm-msg">Una transferencia por dueño. Descarga la planilla, cárgala en Telecrédito Web (Pagos → Pago a proveedores), fírmala y luego marca el lote como pagado.</div></div>
        <button type="button" id="lt_x" class="tm-no" aria-label="Cerrar">⟦i:cerrar⟧</button>
      </div>
      <div class="lt-grid">
        <div><div class="lt-lbl">Cuenta BCP de cargo (EBIM)</div>
          <div style="display:flex;gap:6px"><input id="lt_cta" value="${esc(liqBcp.cuenta||'')}" placeholder="13 o 14 dígitos" style="flex:1;padding:9px 10px;border:1px solid var(--border);border-radius:10px">
          <select id="lt_tipo" style="padding:9px;border:1px solid var(--border);border-radius:10px"><option value="C"${liqBcp.tipo==='C'?' selected':''}>Corriente</option><option value="A"${liqBcp.tipo==='A'?' selected':''}>Ahorros</option><option value="M"${liqBcp.tipo==='M'?' selected':''}>Maestra</option></select>
          <button class="liq-copy" id="lt_guardar_cta">Guardar</button></div></div>
        <div><div class="lt-lbl">Mínimo por dueño (se posterga lo menor)</div>
          <div id="lt_umbral" class="lt-chips"><button data-u="0" class="mp-chip">Sin mínimo</button><button data-u="20" class="mp-chip">S/ 20</button><button data-u="50" class="mp-chip">S/ 50</button><button data-u="100" class="mp-chip">S/ 100</button></div></div>
      </div>
      <div id="lt_body" style="margin-top:14px;color:var(--muted);font-size:13px">Preparando…</div>
      <div id="lt_acc" style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;margin-top:16px"></div>`, null, 760);
  let umbral = 50;
  const chips = ov.querySelectorAll('#lt_umbral .mp-chip');
  const pintarChips = ()=>chips.forEach(b=>{ b.classList.toggle('on', +b.dataset.u===umbral); b.setAttribute('aria-pressed', +b.dataset.u===umbral); });
  pintarChips();
  ov.querySelector('#lt_x').onclick = cerrar;
  ov.querySelector('#lt_guardar_cta').onclick = async ()=>{
    const r = await fetch('/pagos/liquidaciones/config-bcp',{method:'POST',headers:headers(),body:JSON.stringify({cuenta:ov.querySelector('#lt_cta').value, tipo:ov.querySelector('#lt_tipo').value})});
    if(r.ok){ liqBcp = await r.json(); toast('Cuenta de cargo guardada ✓'); } else { let m='No se pudo guardar.'; try{ m=(await r.json()).detail||m; }catch(e){} toast(m); }
  };
  const S = centimos => dinero(centimos/100, 'PEN');   // Telecrédito BCP: el lote es solo en soles
  async function preparar(){
    ov.querySelector('#lt_body').innerHTML = 'Preparando…';
    const r = await fetch('/pagos/liquidaciones/lote/preparar',{method:'POST',headers:headers(),body:JSON.stringify({moneda:'PEN', umbral_soles:umbral})});
    if(!r.ok){ ov.querySelector('#lt_body').innerHTML = 'No se pudo preparar el lote.'; return; }
    const j = await r.json(); loteActual = j.lote; liqBcp = j.bcp||liqBcp;
    const L = loteActual;
    const fila = f => `<div class="liq-lote"><span><b>${esc(f.dueno)}</b> · ${f.n} ${f.n===1?'pago':'pagos'}<br><small style="color:var(--muted)">${esc((f.cuenta||{}).etiqueta||'Sin cuenta de cobro')}</small></span><b>${S(f.neto_centimos)}</b></div>`;
    const grupo = (titulo, canal, nota) => { const fs = L.filas.filter(f=>f.canal===canal); if(!fs.length) return '';
      return `<div style="margin-top:12px"><div style="font-weight:800;font-size:13.5px">${titulo} <span style="color:var(--muted);font-weight:600">· ${fs.length} · ${S(fs.reduce((a,f)=>a+f.neto_centimos,0))}</span></div><div style="color:var(--muted);font-size:12px">${nota}</div>${fs.map(fila).join('')}</div>`; };
    ov.querySelector('#lt_body').innerHTML =
      (L.filas.length ? '' : '<div class="anf-vacio">No hay liquidaciones pendientes en soles.</div>') +
      grupo('⟦i:banco⟧ Entran al archivo BCP', 'archivo', 'Cuentas bancarias peruanas: una transferencia por dueño en la planilla.') +
      grupo('⟦i:celular⟧ Pagar a mano', 'manual', 'Yape / Plin u otro país: Telecrédito no los cubre. Págalos desde tu app y marca la casilla al confirmar.') +
      grupo('⟦i:reloj⟧ Bajo el mínimo', 'bajo_umbral', 'Se acumulan para el próximo lote.') +
      grupo('⟦i:alerta⟧ Sin cuenta de cobro', 'sin_cuenta', 'Pídele al dueño que la registre en su billetera (app o web). Mientras tanto no se puede pagar.');
    ov.querySelector('#lt_acc').innerHTML =
      `<button class="liq-copy" id="lt_csv">⟦i:descargar⟧ CSV del lote</button>
       <button class="liq-copy" id="lt_txt" ${L.n_archivo?'':'disabled'}>⟦i:descargar⟧ Planilla Telecrédito (.txt)</button>
       <label style="font-size:12.5px;display:flex;align-items:center;gap:6px"><input type="checkbox" id="lt_man"> Ya pagué también los de Yape/otro país</label>
       <input id="lt_ref" placeholder="N.º de planilla / referencia" style="padding:9px 10px;border:1px solid var(--border);border-radius:10px;min-width:200px">
       <button class="liq-btn" id="lt_ok" ${(L.n_archivo||L.filas.some(f=>f.canal==='manual'))?'':'disabled'}>⟦i:check⟧ Marcar lote pagado</button>`;
    ov.querySelector('#lt_csv').onclick = ()=>descargarLote(L.id,'csv');
    ov.querySelector('#lt_txt').onclick = ()=>{ if(!(liqBcp.cuenta||'').length){ toast('Guarda primero la cuenta BCP de cargo.'); return; } descargarLote(L.id,'txt'); };
    ov.querySelector('#lt_ok').onclick = async ()=>{
      const inc = ov.querySelector('#lt_man').checked, ref = ov.querySelector('#lt_ref').value.trim();
      const n = L.filas.filter(f=>f.canal==='archivo'||(inc&&f.canal==='manual')).length;
      if(!n){ toast('No hay nada que marcar en este lote.'); return; }
      if(!(await modalConfirmar('Marcar '+n+' dueño(s) como pagados', 'Solo hazlo si la planilla ya está firmada en Telecrédito'+(inc?' y pagaste a mano los de Yape/otro país':'')+'. Las liquidaciones quedarán como pagadas con la referencia '+(ref||L.id)+'.', 'Marcar pagados'))) return;
      const r = await fetch('/pagos/liquidaciones/lote/'+encodeURIComponent(L.id)+'/pagado',{method:'POST',headers:headers(),body:JSON.stringify({referencia:ref, incluir_manuales:inc})});
      if(r.ok){ const j = await r.json(); toast(j.marcadas+' liquidaciones marcadas como pagadas ✓'); cerrar(); await cargarLiquidaciones(); }
      else toast('No se pudo marcar el lote.');
    };
  }
  chips.forEach(b=>b.onclick=()=>{ umbral=+b.dataset.u; pintarChips(); preparar(); });
  preparar();
}
// Pregunta con qué medio se le pagó al dueño: {medio, ref} o null si canceló.
function modalPagoLiquidacion(resumen, moneda){
  const medios = [['yape','⟦i:celular⟧ Yape'], ['transferencia','⟦i:banco⟧ Transferencia'], ['efectivo','⟦i:billete⟧ Efectivo']]
    .filter(m=>m[0]!=='yape' || moneda==='PEN');
  let medio = medios[0][0];
  return new Promise(res=>{
    const m = abrirModal(`<h2>Marcar liquidación pagada</h2><div class="tm-msg">${esc(resumen)}</div>
      <div style="font-weight:700;font-size:13px;margin-top:14px">¿Cómo le pagaste al dueño?</div>
      <div class="lt-chips" style="margin-top:8px">${medios.map(([k,t])=>`<button type="button" data-m="${k}" class="mp-chip">${t}</button>`).join('')}</div>
      <label class="tm-campo">Referencia o número de operación (opcional)<input id="mp_ref" autocomplete="off"></label>
      <div class="tm-pie"><button type="button" class="tm-no">Cancelar</button><button type="button" class="tm-si">Confirmar pago</button></div>`, ()=>res(null));
    const chips = m.ov.querySelectorAll('.mp-chip');
    const pintar = ()=>chips.forEach(b=>{ b.classList.toggle('on', b.dataset.m===medio); b.setAttribute('aria-pressed', b.dataset.m===medio); });
    chips.forEach(b=>b.onclick=()=>{ medio = b.dataset.m; pintar(); });
    pintar();
    m.ov.querySelector('.tm-no').onclick = m.soltar;
    m.ov.querySelector('.tm-si').onclick = ()=>{ const ref = m.ov.querySelector('#mp_ref').value.trim(); m.cerrar(); res({medio, ref}); };
  });
}
async function pagarLiquidacion(rid, neto, moneda){
  const sel = await modalPagoLiquidacion('Neto al dueño: '+neto, moneda);
  if(!sel) return;
  const r = await fetch('/pagos/liquidaciones/'+encodeURIComponent(rid)+'/pagar',{
    method:'POST', headers:headers(),
    body:JSON.stringify({metodo:sel.medio, referencia:sel.ref})});
  if(r.ok){ toast('Liquidación marcada como pagada ✓'); await cargarLiquidaciones(); }
  else toast('No se pudo marcar como pagado. Revisa tu conexión/token.');
}

async function cargarUbicacion(){
  const r = await fetch('/admin/api/ubicacion',{headers:headers()});
  if(!r.ok) return;
  const j = await r.json();
  exigirUbic = !!j.exigir;
  ubicMaxM = j.max_m || 150;
  renderUbicacion();
  render();
}
function renderUbicacion(){
  document.getElementById('ubic').innerHTML =
    `<div class="card"><div class="top"><h3>Verificación de ubicación al reclamar</h3></div>
      <div class="row">Muestra en el mapa desde dónde se envió cada solicitud. Si lo
        activas, la web y el app <b>no dejan enviar</b> el reclamo si el celular no está
        dentro de ${ubicMaxM} m de la cancha, y sólo podrás <b>Aprobar</b> con esa
        ubicación (evita reclamos a distancia).</div>
      <label class="sw">
        <input type="checkbox" ${exigirUbic?'checked':''} onchange="setExigir(this.checked)">
        <span class="track"><span class="knob"></span></span>
        <span style="font-weight:800;font-size:14px">${exigirUbic?'Exigir ubicación coincidente':'No exigir (piloto)'}</span>
      </label></div>`;
}
async function setExigir(v){
  const r = await fetch('/admin/api/ubicacion',{method:'POST',headers:headers(),
    body:JSON.stringify({exigir:v})});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){
    exigirUbic = !!j.exigir_ubicacion_reclamo;
    toast(exigirUbic?'Ahora se exige ubicación coincidente':'Ya no se exige ubicación');
    renderUbicacion(); render();
  } else toast('No se pudo cambiar la configuración');
}

async function cargarFotosReclamo(){
  const r = await fetch('/admin/api/reclamo-fotos',{headers:headers()});
  if(!r.ok) return;
  const j = await r.json();
  fotosMin = Number(j.minimo||0);
  fotosMax = Number(j.maximo||5);
  renderFotosReclamo();
  render();
}
function renderFotosReclamo(){
  const ops=[0,1,2,3,4,5,6];
  document.getElementById('fotosRec').innerHTML =
    `<div class="card"><div class="top"><h3>Fotos propias al reclamar</h3></div>
      <div class="row">Los términos de Google no permiten guardar sus fotos: las que sube el
        dueño son las que quedan en la ficha y prueban que el local existe. Con un mínimo
        activo, la web y el app no dejan enviar el reclamo sin esas fotos y aquí sólo
        podrás <b>Aprobar</b> cuando la cancha tenga ese número de fotos <b>propias</b>
        (subidas a su carpeta; las de Google y la foto de evidencia no cuentan).</div>
      <div class="row" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
        ${ops.map(n=>`<button type="button" style="padding:8px 14px;border-radius:999px;border:1px solid ${n===fotosMin?'#3056ED':'#E5E9F5'};background:${n===fotosMin?'#E3E8FF':'#fff'};color:#1B2140;font-weight:800;cursor:pointer" onclick="setFotosMin(${n})">${n===0?'No exigir':n+' foto'+(n>1?'s':'')}</button>`).join('')}
      </div>
      <div class="row" style="margin-top:12px">Máximo de fotos en el formulario de reclamo
        (luego, en Editar cancha, el dueño puede llegar a 8). Al <b>Aprobar</b>, la cancha se
        queda solo con las fotos del dueño: las de Google se borran.</div>
      <div class="row" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
        ${[3,4,5,6,8].filter(n=>n>=Math.max(1,fotosMin)).map(n=>`<button type="button" style="padding:8px 14px;border-radius:999px;border:1px solid ${n===fotosMax?'#3056ED':'#E5E9F5'};background:${n===fotosMax?'#E3E8FF':'#fff'};color:#1B2140;font-weight:800;cursor:pointer" onclick="setFotosMax(${n})">Hasta ${n}</button>`).join('')}
      </div></div>`;
}
async function setFotosMax(n){
  const r = await fetch('/admin/api/reclamo-fotos',{method:'POST',headers:headers(),
    body:JSON.stringify({minimo:fotosMin, maximo:n})});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){ fotosMax = Number(j.maximo||n); toast('Máximo de fotos al reclamar: '+fotosMax); renderFotosReclamo(); }
  else toast('No se pudo cambiar la configuración');
}
async function setFotosMin(n){
  const r = await fetch('/admin/api/reclamo-fotos',{method:'POST',headers:headers(),
    body:JSON.stringify({minimo:n, maximo:Math.max(fotosMax, n||1)})});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){
    fotosMin = Number(j.minimo||0); fotosMax = Number(j.maximo||fotosMax);
    toast(fotosMin?('Ahora se exigen '+fotosMin+' foto(s) propia(s) para aprobar'):'Ya no se exigen fotos propias');
    renderFotosReclamo(); cargar();
  } else toast('No se pudo cambiar la configuración');
}

// ── FOTOS DE LOS LOCALES (campaña de fotos propias) ──
let fotosLoc = null;
const FL_ESTADO = {ok:['#EAF7EF','#16804A','✓ Con sus fotos'], pendiente:['#FFF4E5','#9A4F08','En plazo'],
  vencido:['#FEF0ED','#C13515','Vencido'], inactiva:['#F6F8FC','#5A6278','Sin campaña']};
async function cargarFotosLocales(){
  const box = document.getElementById('fotosLoc');
  if(box && !fotosLoc) box.innerHTML = '<div class="card"><div class="row">Cargando locales…</div></div>';
  const r = await fetch('/admin/api/fotos-locales',{headers:headers()});
  if(r.status===401){ salir(); return; }
  if(!r.ok){ if(box) box.innerHTML='<div class="card"><div class="row">No se pudo cargar.</div></div>'; return; }
  fotosLoc = await r.json();
  renderFotosLocales();
}
function flChip(txt, on, js){
  return `<button type="button" style="padding:8px 14px;border-radius:999px;border:1px solid ${on?'#3056ED':'#E5E9F5'};background:${on?'#E3E8FF':'#fff'};color:#1B2140;font-weight:800;cursor:pointer" onclick="${js}">${txt}</button>`;
}
function renderFotosLocales(){
  const box = document.getElementById('fotosLoc');
  if(!box || !fotosLoc) return;
  const c = fotosLoc.config, k = fotosLoc.kpis, L = fotosLoc.locales||[];
  const kp = (v,t,bg)=>`<div style="flex:1;min-width:110px;background:${bg};border-radius:14px;padding:12px 14px"><div style="font-size:22px;font-weight:800">${v}</div><div style="font-size:12px;color:#5A6278;font-weight:700">${t}</div></div>`;
  const estadoTxt = c.minimo===0 ? 'Campaña PAUSADA (mínimo 0): nada se exige ni se oculta.'
    : (c.lanzada ? `Lanzada el ${esc(c.inicio)} · plazo ${c.plazo_dias} días por local (desde el lanzamiento o desde que se aprobó el local).`
                 : 'Aún NO lanzada: los locales que ya tienen el mínimo dejan de usar Google; al resto todavía no se le exige.');
  const filas = L.map((x,i)=>{
    const [bg,fg,lab] = FL_ESTADO[x.estado]||FL_ESTADO.inactiva;
    const dias = x.estado==='pendiente' ? (x.dias_restantes===0?' · último día':` · ${x.dias_restantes} d`) : (x.estado==='vencido'?` · desde ${esc(x.vence)}`:'');
    const minis = (x.fotos||[]).slice(0,4).map(u=>`<img src="${esc(u)}" alt="" style="width:34px;height:34px;object-fit:cover;border-radius:8px;border:1px solid #E5E9F5">`).join('');
    const acc = (x.estado==='pendiente'||x.estado==='vencido') ?
      `<button class="btn-ap" style="padding:6px 12px;border-radius:999px;cursor:pointer;font-size:12px" onclick="flRecordar(${i})">⟦i:campana⟧ Recordar ahora</button>
       <button style="padding:6px 12px;border-radius:999px;border:1px solid #E5E9F5;background:#fff;cursor:pointer;font-size:12px;font-weight:700" onclick="flProrroga(${i})">⟦i:reloj⟧ Dar +${c.prorroga_dias} días</button>` : '';
    return `<tr style="border-top:1px solid #F6F8FC">
      <td style="padding:10px 8px"><b>${esc(x.local)}</b><div style="font-size:12px;color:#5A6278">${esc(x.dueno)} · ${esc(x.pais)} · ${x.canchas.length} cancha(s)</div></td>
      <td style="padding:10px 8px"><div style="display:flex;gap:4px;align-items:center;flex-wrap:wrap">${minis||'<span style="color:#5A6278;font-size:12px">sin fotos propias</span>'}<b style="margin-left:4px">${x.n}/${x.minimo}</b></div></td>
      <td style="padding:10px 8px"><span style="background:${bg};color:${fg};padding:4px 10px;border-radius:999px;font-weight:800;font-size:12px;white-space:nowrap">${lab}${dias}</span>
        ${x.prorroga_dias?`<div style="font-size:11px;color:#5A6278;margin-top:4px">+${x.prorroga_dias} d de prórroga</div>`:''}
        ${x.ultimo_aviso?`<div style="font-size:11px;color:#5A6278;margin-top:2px">Último aviso: ${esc(String(x.ultimo_aviso).slice(0,10))}</div>`:''}</td>
      <td style="padding:10px 8px"><div style="display:flex;gap:6px;flex-wrap:wrap">${acc}</div></td></tr>`;
  }).join('');
  box.innerHTML = `<div class="card"><div class="top"><h3>⟦i:camara⟧ Fotos de los locales</h3></div>
    <div class="row">Los locales verificados que aún muestran fotos de Google deben subir sus <b>fotos propias</b>
      (cuentan las de todas sus canchas). Un local que ya tiene el mínimo nunca vuelve a pedir fotos a Google;
      si vence el plazo sin subirlas deja de mostrar fotos (placeholder del deporte) pero <b>sigue recibiendo reservas</b>.
      Avisos al dueño por push y correo al lanzar, a 7 días, a 1 día y al vencer.</div>
    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px">
      ${kp(k.ok,'Con sus fotos','#EAF7EF')}${kp(k.pendiente,'En plazo','#FFF4E5')}${kp(k.vencido,'Vencidos','#FEF0ED')}${kp(k.pct+'%','Migrado ('+k.total+' locales)','#F6F8FC')}
    </div>
    <div class="row" style="margin-top:14px;font-weight:800">Fotos propias por local</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
      ${[2,3,4,5,6].map(n=>flChip(n+' fotos', n===c.minimo, `flConfig({minimo:${n}})`)).join('')}
    </div>
    <div class="row" style="margin-top:14px;font-weight:800">Plazo para subirlas</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
      ${(c.plazos||[15,30,45,60]).map(n=>flChip(n+' días', n===c.plazo_dias, `flConfig({plazo_dias:${n}})`)).join('')}
    </div>
    <div class="row" style="margin-top:12px;color:#5A6278">${estadoTxt}</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
      <button class="btn-ap" style="padding:9px 18px;border-radius:999px;cursor:pointer" onclick="flLanzar()">⟦i:enviar⟧ ${c.lanzada?'Relanzar campaña (nuevo plazo desde hoy)':'Lanzar campaña'}</button>
      ${c.minimo>0?`<button style="padding:9px 18px;border-radius:999px;border:1px solid #E5E9F5;background:#fff;font-weight:800;cursor:pointer" onclick="flPausar()">⟦i:pausa⟧ Pausar</button>`:''}
    </div></div>
    <div class="card" style="margin-top:14px;overflow-x:auto"><div class="top"><h3>Locales (${L.length})</h3></div>
      ${L.length?`<table style="width:100%;border-collapse:collapse;font-size:13px;min-width:620px"><thead><tr style="text-align:left;color:#5A6278;font-size:12px">
        <th style="padding:6px 8px">Local</th><th style="padding:6px 8px">Fotos propias</th><th style="padding:6px 8px">Estado</th><th style="padding:6px 8px">Acciones</th></tr></thead><tbody>${filas}</tbody></table>`
      :'<div class="row">Aún no hay locales verificados.</div>'}</div>`;
}
async function flPost(url, body){
  const r = await fetch(url,{method:'POST',headers:headers(),body:JSON.stringify(body||{})});
  if(r.status===401){ salir(); return null; }
  return r.json().catch(()=>null);
}
async function flConfig(body){
  const j = await flPost('/admin/api/fotos-locales/config', body);
  if(j && j.ok){ toast('Configuración guardada'); cargarFotosLocales(); } else toast('No se pudo guardar');
}
async function flLanzar(){
  const c = (fotosLoc||{}).config||{};
  const ok = await modalConfirmar(c.lanzada?'¿Relanzar la campaña?':'¿Lanzar la campaña de fotos?',
    `Cada local verificado tendrá ${c.plazo_dias} días desde hoy para subir ${c.minimo} fotos propias. Avisaremos a los dueños por push y correo.`);
  if(!ok) return;
  const j = await flPost('/admin/api/fotos-locales/lanzar');
  if(j && j.ok){ toast('Campaña lanzada · '+(j.avisos||0)+' aviso(s) enviado(s)'); cargarFotosLocales(); }
  else toast((j&&j.mensaje)||'No se pudo lanzar');
}
async function flPausar(){
  const ok = await modalConfirmar('¿Pausar la campaña?','Con el mínimo en 0 nada se exige ni se oculta. Puedes volver a lanzarla cuando quieras.');
  if(!ok) return;
  const j = await flPost('/admin/api/fotos-locales/pausar');
  if(j && j.ok){ toast('Campaña pausada'); cargarFotosLocales(); } else toast('No se pudo pausar');
}
async function flRecordar(i){
  const key = (((fotosLoc||{}).locales||[])[i]||{}).key; if(!key) return;
  const j = await flPost('/admin/api/fotos-locales/recordar',{key});
  if(j && j.ok){ toast('Recordatorio enviado'); cargarFotosLocales(); } else toast((j&&j.mensaje)||'No se pudo enviar');
}
async function flProrroga(i){
  const x = ((fotosLoc||{}).locales||[])[i]; if(!x) return;
  const key = x.key, local = x.local;
  const d = ((fotosLoc||{}).config||{}).prorroga_dias||15;
  const ok = await modalConfirmar('¿Dar '+d+' días más?', 'Se amplía el plazo de '+local+'.');
  if(!ok) return;
  const j = await flPost('/admin/api/fotos-locales/prorroga',{key, dias:d});
  if(j && j.ok){ toast('Plazo ampliado'); cargarFotosLocales(); } else toast('No se pudo ampliar');
}

const MODO_DESC = {
  marcha_blanca:'Aprobar ACTIVA la cancha al instante (modo de pruebas / piloto).',
  nuevo_flujo:'Tras aprobar, la cancha exige validación EN SITIO (código + GPS) antes de habilitar reservas.'
};
async function cargarModo(){
  const r = await fetch('/admin/api/modo',{headers:headers()});
  if(!r.ok) return;
  const j = await r.json();
  modoGlobal = j.global || 'marcha_blanca';
  overrides = j.overrides || {};
  renderModo(modoGlobal);
  render();
}
async function setModoCancha(canchaId, modo){
  const r = await fetch('/admin/api/modo/cancha',{method:'POST',headers:headers(),
    body:JSON.stringify({cancha_id:canchaId, modo:modo||null})});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){
    if(modo) overrides[canchaId]=modo; else delete overrides[canchaId];
    toast('Modo de la cancha actualizado');
  } else toast('No se pudo cambiar el modo de la cancha');
}
function modoNombre(m){ return m==='nuevo_flujo'?'Nuevo flujo':'Marcha blanca'; }
function renderModo(g){
  document.getElementById('modo').innerHTML =
    `<div class="card"><div class="top"><h3>Modo de aprobación de canchas</h3></div>
      <div class="row" id="modoDesc">${esc(MODO_DESC[g]||'')}</div>
      <div class="actions">
        <button class="seg ${g==='marcha_blanca'?'on':''}" onclick="setModo('marcha_blanca')">Marcha blanca</button>
        <button class="seg ${g==='nuevo_flujo'?'on':''}" onclick="setModo('nuevo_flujo')">Nuevo flujo</button>
      </div></div>`;
}
async function setModo(m){
  const r = await fetch('/admin/api/modo',{method:'POST',headers:headers(),body:JSON.stringify({modo:m})});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){ toast('Modo: '+(m==='marcha_blanca'?'Marcha blanca':'Nuevo flujo')); renderModo(m); }
  else toast('No se pudo cambiar el modo');
}
// --- Canal de comunicación (qué muestra el APK para contactar al profe) -----
const CANAL_DESC = {
  pcg_primero:'Chat ⟦MARCA⟧ como botón principal + WhatsApp visible como respaldo. Recomendado en el piloto.',
  solo_pcg:'Se OCULTA WhatsApp: todos escriben por el chat del app (máxima retención). Úsalo cuando el chat notifique bien al profe.',
  whatsapp_libre:'Chat y WhatsApp visibles por igual. Para nichos que exigen WhatsApp.'
};
const CANAL_NOMBRE = {pcg_primero:'PCG primero', solo_pcg:'Solo PCG', whatsapp_libre:'WhatsApp libre'};
async function cargarCanal(){
  const r = await fetch('/admin/api/canal',{headers:headers()});
  if(!r.ok) return;
  const j = await r.json();
  renderCanal(j.canal || 'pcg_primero');
}
function renderCanal(g){
  document.getElementById('canal').innerHTML =
    `<div class="card"><div class="top"><h3>Canal de comunicación (app)</h3></div>
      <div class="row" id="canalDesc">${esc(CANAL_DESC[g]||'')}</div>
      <div class="actions">
        <button class="seg ${g==='pcg_primero'?'on':''}" onclick="setCanal('pcg_primero')">PCG primero</button>
        <button class="seg ${g==='solo_pcg'?'on':''}" onclick="setCanal('solo_pcg')">Solo PCG</button>
        <button class="seg ${g==='whatsapp_libre'?'on':''}" onclick="setCanal('whatsapp_libre')">WhatsApp libre</button>
      </div></div>`;
}
async function setCanal(c){
  const r = await fetch('/admin/api/canal',{method:'POST',headers:headers(),body:JSON.stringify({canal:c})});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){ toast('Canal: '+(CANAL_NOMBRE[c]||c)); renderCanal(c); }
  else toast('No se pudo cambiar el canal');
}
// --- Pichangas: modo global de asignación de cupos (convocatorias) ---------
let pichangaModo = 'orden_llegada';
const PICHANGA_MODO_DESC = {
  orden_llegada:'El que se anota primero entra; confirma al instante (como el chat de WhatsApp, pero ordenado).',
  sorteo:'Ventana de inscripción; al cerrar se sortea de forma justa y reproducible.',
  equidad:'Al cerrar prioriza a quien más veces quedó fuera y mejor asiste; penaliza al no-show.'
};
const PICHANGA_MODO_NOMBRE = {
  orden_llegada:'Orden de llegada', sorteo:'Sorteo', equidad:'Equidad'
};
async function cargarPichangaModo(){
  const r = await fetch('/admin/api/pichangas/modo',{headers:headers()});
  if(!r.ok) return;
  const j = await r.json();
  pichangaModo = j.global || 'orden_llegada';
  renderPichangaModo(pichangaModo);
}
function renderPichangaModo(g){
  const modos = ['orden_llegada','sorteo','equidad'];
  document.getElementById('pichangaModo').innerHTML =
    `<div class="card"><div class="top"><h3>Modo de asignación de pichangas</h3></div>
      <div class="row">Cómo se reparten los cupos de las convocatorias cuando una no
        fija su propio modo. El dueño puede elegir uno distinto en cada pichanga.</div>
      <div class="row" id="pichangaModoDesc" style="font-weight:600">${esc(PICHANGA_MODO_DESC[g]||'')}</div>
      <div class="actions">
        ${modos.map(m=>`<button class="seg ${g===m?'on':''}" onclick="setPichangaModo('${m}')">${PICHANGA_MODO_NOMBRE[m]}</button>`).join('')}
      </div></div>`;
}
async function setPichangaModo(m){
  const r = await fetch('/admin/api/pichangas/modo',{method:'POST',headers:headers(),body:JSON.stringify({modo:m})});
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){ pichangaModo=m; toast('Pichangas: '+PICHANGA_MODO_NOMBRE[m]); renderPichangaModo(m); }
  else toast('No se pudo cambiar el modo de pichangas');
}

// La bandera llega del servidor como emoji (dato): en la torre se pinta su código de país.
function tiPais(b){
  const cp = Array.from(String(b||'')).map(ch=>ch.codePointAt(0)-0x1F1E6);
  return (cp.length===2 && cp.every(x=>x>=0&&x<26)) ? '<span class=ti-pais>'+String.fromCharCode(65+cp[0],65+cp[1])+'</span> ' : '';
}
(function pintarAmbiente(){
  const el = document.getElementById('side_amb');
  if(!el) return;
  const txt = "__AMBIENTE__";
  el.textContent = txt;
  if(/PRD|PROD/i.test(txt)) el.classList.add('prd');
})();
function renderTabs(){
  const counts = {};
  cache.forEach(r=>{counts[r.estado]=(counts[r.estado]||0)+1;});
  document.getElementById('tabs').innerHTML = FILTROS.map(([k,lbl])=>
    `<button type="button" class="tab ${filtro===k?'on':''}" aria-pressed="${filtro===k}" onclick="mostrarSeccion('reclamos','${SLUG_FILTRO[k]}')">${lbl}<span class="n">${k==='' ? cache.length : (counts[k]||0)}</span></button>`).join('');
}
function setFiltro(k){ if(k!==filtro && LISTAS.reclamos) LISTAS.reclamos.est.pag = 1; filtro=k; renderTabs(); render(); }

async function cargar(){
  const r = await fetch('/admin/api/reclamos',{headers:headers(), cache:'no-store'});
  if(r.status===401){ salir(); return; }
  if(!r.ok){ toast('No se pudieron cargar los reclamos'); return; }
  cache = await r.json();
  cache.reverse(); // más recientes primero
  kpi.activas = cache.filter(x=>x.estado==='activada').length;
  anotarCola('reclamosPend', cache.filter(x=>x.estado==='pendiente_triage').length, 'portapapeles',
    cache.slice(0,8).map(x=>({t:x.creado_en, texto:'Reclamo de '+(x.nombre_local||'un local')+' · '+(x.nombre_titular||x.solicitante_id||''), sec:'reclamos', sub:SLUG_FILTRO[x.estado]||'todas'})));
  renderTabs(); render();
}

// Celular en formato internacional: respeta el prefijo si ya lo trae; si es un número
// local, le pone el del país de la cancha.
const PREFIJOS = {PE:'51', EC:'593', BO:'591'};
function telInternacional(tel, pais){
  const crudo = String(tel||'').trim(), d = crudo.replace(/[^0-9]/g,'').replace(/^00/,'');
  if(!d || crudo.startsWith('+') || /^(51\d{9}|593\d{9}|591\d{8})$/.test(d)) return d;
  return (PREFIJOS[pais]||PREFIJOS.PE)+d.replace(/^0+/,'');
}
function waLink(tel, nombre, cod, pais){
  const msg=encodeURIComponent('Hola, te escribo de ⟦MARCA⟧ por el reclamo de "'+(nombre||'')+'". Tu código es '+(cod||'')+'. ¿Validamos que eres el dueño?');
  return 'https://wa.me/'+telInternacional(tel, pais)+'?text='+msg;
}

function mapaUbic(r){
  if(r.solicitante_lat==null || r.solicitante_lng==null){
    return `<div class="mapbox"><div class="nomap">⟦i:pin⟧ El reclamante no compartió su
      ubicación al enviar la solicitud (app antigua o permiso denegado).</div></div>`;
  }
  const la=r.solicitante_lat, ln=r.solicitante_lng;
  let badge;
  if(!r.tiene_ubicacion) badge='<span class="badge-ubi ubi-sd">sin ubicación de la cancha</span>';
  else if(r.coincide) badge=`<span class="badge-ubi ubi-ok">✓ coincide · ${r.distancia_m} m</span>`;
  else badge=`<span class="badge-ubi ubi-no">✕ lejos · ${r.distancia_m} m</span>`;
  const q = la.toFixed(6)+','+ln.toFixed(6);
  return `<div class="mapbox">
    <div class="maphead">⟦i:pin⟧ Solicitó desde aquí ${badge}
      <a class="lnk" href="https://www.google.com/maps?q=${q}" target="_blank" rel="noopener">Abrir en Maps ↗</a>
    </div>
    <iframe loading="lazy" referrerpolicy="no-referrer-when-downgrade"
      src="https://maps.google.com/maps?q=${q}&z=17&output=embed"></iframe>
  </div>`;
}

let reclamoSel = null; // id del reclamo abierto en el panel de detalle

function chipEstadoMini(e){
  const m = {pendiente_triage:['Por aprobar','e-pend'],
    activada:['Activada','e-act'], rechazada:['Rechazada','e-rech']};
  const par = m[e] || [String(e||'').replaceAll('_',' '), 'e-otro'];
  return `<span class="chip-est ${par[1]}">${esc(par[0])}</span>`;
}

function render(){
  const items = filtro==='' ? cache : cache.filter(r=>r.estado===filtro);
  const el = id => document.getElementById(id), md = el('reclamosMd'), det = el('reclamoDetalle');
  listaTorre('reclamos', {barra:el('reclamosBarra'), cuerpo:el('lista'), pie:el('reclamosPie'), items, unidad:['reclamo','reclamos'], porPagina:12,
    buscar:'Buscar por local, titular, correo, documento o código',
    texto:r=>[r.nombre_local, r.nombre_titular, r.solicitante_id, r.dni, r.ruc, r.razon_social, r.telefono_contacto, r.codigo].join(' '),
    filtros:[{id:'pais', etiqueta:'Todos los países', opciones:opcionesDe(items, r=>r.pais, PAISES), pasa:(r,v)=>r.pais===v}],
    vacio:'',
    pintar:(pag)=>{
      // Mantén la selección si sigue a la vista; si no, la primera de la página.
      if(!pag.some(r=>r.id===reclamoSel)) reclamoSel = pag[0].id;
      return pag.map(r=>`
    <button type="button" class="md-item ${r.id===reclamoSel?'on':''}"${r.id===reclamoSel?' aria-current="true"':''} onclick="verReclamo(${Number(r.id)})">
      <span class="md-ico">⟦i:cancha⟧</span>
      <span class="md-txt"><b>${esc(r.nombre_local||'Local')}</b>
        <small>${esc(r.nombre_titular||r.solicitante_id||'—')}</small></span>
      ${chipEstadoMini(r.estado)}
    </button>`).join('');
    },
    // Sin resultados no hay expediente que mostrar: la lista vacía ocupa todo el ancho.
    alPintar:vis=>{
      if(!vis.length) reclamoSel = null;
      md.classList.toggle('sin-detalle', !vis.length);
      const s = vis.find(r=>r.id===reclamoSel);
      det.innerHTML = s ? cardReclamo(s) : (items.length ? '' : `<div class="empty"><span class="t-vacio">⟦i:portapapeles⟧</span>
        <div style="font-weight:800;font-size:17px;margin-top:10px;color:var(--ink)">${filtro==='pendiente_triage'?'Nada por aprobar':'No hay reclamos en este estado'}</div>
        <div style="font-weight:500;font-size:13.5px;margin-top:4px">Los reclamos llegan cuando un dueño registra o reclama su local en la web o en el app.</div></div>`);
    }});
}
function verReclamo(id){
  reclamoSel = id; listaPinta('reclamos');
  const b = document.querySelector('#lista .md-item.on'); if(b) b.focus({preventScroll:true});
}

// Expediente completo del reclamo (tarjeta del panel derecho).
function cardReclamo(r){
    const pend = r.estado==='pendiente_triage';
    const titular = r.nombre_titular ? `<div class="row">⟦i:usuario⟧ <b>${esc(r.nombre_titular)}</b> · ${docDe(r.pais)} ${esc(r.dni||'—')}</div>`
      : (r.dni ? `<div class="row">${docDe(r.pais)} ${esc(r.dni)} <i>(sin datos)</i></div>` : '');
    const razon = r.razon_social ? `<div class="row">⟦i:edificio⟧ ${esc(r.razon_social)} · RUC ${esc(r.ruc||'')}</div>` : '';
    const rel = r.relacion ? `<div class="row">Relación: <b>${esc(r.relacion)}</b></div>` : '';
    const wa = r.telefono_contacto ? `<a class="wa" href="${waLink(r.telefono_contacto,r.nombre_local,r.codigo,r.pais)}" target="_blank" rel="noopener">⟦i:chat⟧ ${esc(r.telefono_contacto)} · Escribir</a>` : '';
    const bloqueaUbic = exigirUbic && !r.coincide;
    const bloqueaFotos = (r.fotos_faltan||0) > 0;
    const apDis = bloqueaUbic
      ? 'disabled title="El reclamante no estuvo en la cancha; no se puede aprobar con esta configuración."'
      : (bloqueaFotos ? 'disabled title="Faltan fotos propias del local."' : '');
    const aviso = (pend && bloqueaUbic)
      ? `<div class="row" style="color:#C13515;font-weight:700;margin-top:8px">⟦i:candado⟧ No se puede aprobar: ${r.solicitante_lat==null?'sin ubicación del reclamante':'la ubicación no coincide con la cancha'}.</div>`
      : ((pend && bloqueaFotos)
        ? `<div class="row" style="color:#9A4F08;background:#FFF4E5;border-radius:10px;padding:8px 10px;font-weight:700;margin-top:8px">⟦i:camara⟧ Faltan ${r.fotos_faltan} foto(s) propia(s) del local (se exigen ${r.fotos_minimo}). No se puede aprobar hasta que el dueño las suba en Editar cancha (web o app).</div>`
        : '');
    const fotosHtml = (r.fotos_propias==null) ? '' : `<div class="row" style="margin-top:8px">⟦i:camara⟧ <b>${r.fotos_propias} foto${r.fotos_propias===1?'':'s'} propia${r.fotos_propias===1?'':'s'}</b>${r.fotos_minimo?` · mínimo ${r.fotos_minimo}`:''}
        ${(r.fotos_urls||[]).length?`<div style="display:flex;gap:6px;margin-top:6px;flex-wrap:wrap">${r.fotos_urls.map(u=>`<a href="${esc(u)}" target="_blank" rel="noopener"><img src="${esc(u)}" alt="" style="width:72px;height:72px;object-fit:cover;border-radius:10px;border:1px solid #E5E9F5"></a>`).join('')}</div>`:''}</div>`;
    const acc = pend ? `${aviso}<div class="actions">
        <button class="btn-rc" onclick="decidir(${r.id},false,this)">Rechazar</button>
        <button class="btn-ap" onclick="decidir(${r.id},true,this)" ${apDis}>Aprobar y activar</button>
      </div>` : '';
    // "Liberar lugar": aparece cuando el reclamo AÚN ocupa el lugar (cualquier
    // estado bloqueante, incl. activada). Rechaza este y sus hermanos del mismo
    // lugar y revoca la cancha → la ficha vuelve a ser reclamable.
    const blk = ['pendiente_triage','aprobado_triage','pendiente_validacion',
      'validada_pendiente_admin','activada'].includes(r.estado);
    const lib = blk ? `<div class="row" style="margin-top:8px">
        <button class="btn-lib" onclick="liberar(${r.id},this)">⟦i:candado_abierto⟧ Liberar lugar (volver a reclamable)</button>
      </div>` : '';
    const ov = overrides[r.cancha_id];
    const sel = `<div class="row" style="margin-top:10px">Modo de esta cancha:
      <select class="modosel" onchange="setModoCancha(${jsa(r.cancha_id)}, this.value)">
        <option value="" ${ov?'':'selected'}>Usar global (${esc(modoNombre(modoGlobal))})</option>
        <option value="marcha_blanca" ${ov==='marcha_blanca'?'selected':''}>Marcha blanca</option>
        <option value="nuevo_flujo" ${ov==='nuevo_flujo'?'selected':''}>Nuevo flujo</option>
      </select></div>`;
    return `<div class="card">
      <div class="top">
        <h3>${esc(r.nombre_local||'Local')}</h3>
        <span class="cod">cód. ${esc(r.codigo||'------')}</span>
      </div>
      <div class="fecha">⟦i:reloj⟧ ${fmtFecha(r.creado_en)}</div>
      ${titular}${razon}${rel}
      <div class="row">Solicitante: ${esc(r.solicitante_id||'—')}</div>
      ${wa}
      ${mapaUbic(r)}
      ${fotosHtml}
      <div style="margin-top:8px">${chipEstadoMini(r.estado)}</div>
      ${sel}
      ${acc}
      ${lib}
    </div>`;
}

async function decidir(id, aprobado, btn){
  const card = btn.closest('.card');
  card.querySelectorAll('button').forEach(b=>b.disabled=true);
  const r = await fetch('/admin/api/reclamo/'+id+'/decidir',{
    method:'POST', headers:headers(),
    body: JSON.stringify({aprobado:aprobado, revisor:'panel'})
  });
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){
    toast(aprobado?'Cancha aprobada y activada':'Reclamo rechazado');
    cargar();
  } else {
    let msg;
    if(j.error==='ubicacion_no_coincide')
      msg='No se aprobó: el reclamante estuvo a '+(j.distancia_m||'?')+' m (máx '+(j.max_m||ubicMaxM)+' m).';
    else if(j.error==='sin_ubicacion_solicitante')
      msg='No se aprobó: no hay ubicación del reclamante para validar.';
    else if(j.error==='faltan_fotos_propias')
      msg='No se aprobó: el local tiene '+(j.fotos_propias||0)+' foto(s) propia(s) y se exigen '+(j.minimo||fotosMin)+'.';
    else if(j.mensaje) msg=j.mensaje;
    else msg='No se pudo: '+(j.error||'error');
    toast(msg);
    card.querySelectorAll('button').forEach(b=>b.disabled=false);
  }
}

async function liberar(id, btn){
  if(!await modalConfirmar('¿Liberar este lugar?', 'Se rechaza este reclamo y todos los del mismo lugar, y la cancha vuelve a ser reclamable por cualquiera.', 'Liberar lugar', {peligro:true})) return;
  const card = btn.closest('.card');
  card.querySelectorAll('button').forEach(b=>b.disabled=true);
  const r = await fetch('/admin/api/reclamo/'+id+'/liberar',{
    method:'POST', headers:headers(),
    body: JSON.stringify({revisor:'panel'})
  });
  if(r.status===401){ salir(); return; }
  const j = await r.json();
  if(j.ok){
    toast('Lugar liberado ('+(j.liberados||1)+' reclamo(s) cerrado(s))');
    cargar();
  } else {
    toast('No se pudo liberar: '+(j.error||'error'));
    card.querySelectorAll('button').forEach(b=>b.disabled=false);
  }
}

// --- Consultas (solo lectura): canchas y reservas. Busca y pagina el servidor. ---
const consulta = {canchas:{q:'', estado:'', pagina:1}, reservas:{q:'', estado:'', pagina:1}};
const CONSULTA = {
  canchas:{box:'canchasPanel', titulo:'Canchas registradas', buscar:'Buscar por local, cancha, dueño o zona', estados:[['verificada','Verificadas'],['por_verificar','Sin verificar'],['sin_dueno','Sin dueño']],
    cols:['Local','Dueño','Deporte','Precio por hora','Estado'],
    fila:c=>`<td><b>${esc(c.club||c.nombre)}</b><small>${esc(c.club?c.nombre:'')}${c.distrito?' · '+esc(c.distrito):''} · ${esc(PAISES[c.pais]||c.pais)}</small></td><td>${esc(c.dueno||'—')}</td><td>${esc(c.deporte||'—')}</td>
      <td class="num">${dinero(c.precio_hora, c.moneda)}</td><td><span class="cq-est">${c.verificada?'<span class="liq-tag ok">Verificada</span>':'<span class="liq-tag">Sin verificar</span>'}${c.dueno&&c.verificada?` <a href="/reservar/${encodeURIComponent(c.id)}" target="_blank" rel="noopener">Ver ficha</a>`:''}</span></td>`},
  reservas:{box:'reservasPanel', titulo:'Reservas', buscar:'Buscar por jugador, correo, local o código', estados:[['proximas','Próximas'],['pasadas','Pasadas'],['por_cobrar','Sin pagar']],
    cols:['Fecha','Local','Jugador','Monto','Pago'],
    fila:r=>`<td class="num"><b>${esc(r.fecha)}</b><small>${esc(r.hora_inicio)}–${esc(r.hora_fin)}</small></td><td><b>${esc(r.club||r.cancha)}</b><small>${esc(r.club?r.cancha:'')}</small></td>
      <td>${esc(r.jugador||'—')}<small>${esc(r.usuario||'')}</small></td><td class="num">${dinero(r.precio, r.moneda)}</td>
      <td>${r.pagado?'<span class="liq-tag ok">Pagada</span>':'<span class="liq-tag">Sin pagar</span>'}<small>${esc(String(r.medio_pago||r.estado||'').replaceAll('_',' '))}</small></td>`}};
let consultaT = null, consultaN = 0;
function cargarConsulta(k){
  const C = CONSULTA[k], e = consulta[k], box = document.getElementById(C.box);
  if(!document.getElementById('cq_'+k)) box.innerHTML = `<div class="card"><h3>${C.titulo}</h3>
    <div class="row">Solo lectura, para ubicar un caso al atender a un dueño o a un jugador.</div>
    <div class="lst-barra" style="margin-top:12px"><label class="lst-q">⟦i:lupa⟧<input type="search" id="cq_${k}" value="${esc(e.q)}" placeholder="${C.buscar}" aria-label="${C.buscar}" oninput="consultaPon('${k}','q',this.value)"></label>
      <select aria-label="Todos los estados" onchange="consultaPon('${k}','estado',this.value)"><option value="">Todos los estados</option>${C.estados.map(([v,t])=>`<option value="${v}">${t}</option>`).join('')}</select>
      <span class="lst-n" id="cn_${k}" role="status"></span></div>
    <div id="cc_${k}"></div><div class="lst-pie" id="cp_${k}"></div></div>`;
  consultar(k);
}
function consultaPon(k, campo, v){ consulta[k][campo] = v; consulta[k].pagina = 1; clearTimeout(consultaT); consultaT = setTimeout(()=>consultar(k), campo==='q'?300:0); }
function consultaPagina(k, n){ consulta[k].pagina = n; consultar(k); }
async function consultar(k){
  const C = CONSULTA[k], e = consulta[k], turno = ++consultaN, el = id => document.getElementById(id+k);
  try{
    const r = await fetch('/admin/api/consulta/'+k+'?'+new URLSearchParams(e),{headers:headers(), cache:'no-store'});
    if(r.status===401){ salir(); return; }
    if(turno!==consultaN) return;   // ya se pidió otra búsqueda: esta respuesta llegó tarde
    if(!r.ok) throw new Error(r.status);
    const j = await r.json(), pags = Math.max(1, Math.ceil(j.total/j.por_pagina));
    el('cn_').textContent = j.total+' '+(j.total===1?'resultado':'resultados');
    el('cc_').innerHTML = j.filas.length ? `<div class="tabla"><table><thead><tr>${C.cols.map(c=>`<th>${c}</th>`).join('')}</tr></thead><tbody>${j.filas.map(f=>`<tr>${C.fila(f)}</tr>`).join('')}</tbody></table></div>`
      : `<div class="empty">${e.q||e.estado?'Nada coincide con tu búsqueda.':'Aún no hay datos.'}</div>`;
    el('cp_').innerHTML = pags<2 ? '' : `<button type="button" class="btn-sec" ${e.pagina===1?'disabled':''} onclick="consultaPagina('${k}',${e.pagina-1})">Anterior</button>
      <span class="lst-pag">Página ${e.pagina} de ${pags}</span>
      <button type="button" class="btn-sec" ${e.pagina>=pags?'disabled':''} onclick="consultaPagina('${k}',${e.pagina+1})">Siguiente</button>`;
  }catch(err){ el('cc_').innerHTML = '<div class="empty">No se pudo consultar la base de datos.</div>'; el('cp_').innerHTML = ''; }
}

// auto-login si ya hay token guardado
if(tok()){
  fetch('/admin/api/sesion',{headers:headers()}).then(r=>r.ok ? r.json() : null).then(j=>{ if(j && j.ok) mostrarApp(); });
}
document.getElementById('pwd').addEventListener('keydown',e=>{ if(e.key==='Enter') entrar(); });
document.getElementById('usr').addEventListener('keydown',e=>{ if(e.key==='Enter') entrar(); });
</script>
</body>
</html>""").replace('⟦MARCA⟧', MARCA)).replace('⟦MARCA_DOMINIO⟧', MARCA_DOMINIO)
