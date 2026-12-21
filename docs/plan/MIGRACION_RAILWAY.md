# Plan de migración: Railway → Render

Fecha: 21-dic-2026. Estado: **propuesta, nada ejecutado**. Producción (rama `prd`, PCG-PRD, dominios)
solo se toca con autorización explícita del director.

## 1. Situación comprobada hoy

| Dirección | Respuesta |
|---|---|
| `www.pichangol.app`, `www.canchalibre.pe` (producción) | 404 del borde de Railway |
| `pg-backend-production-c176.up.railway.app` (QAS) | 404 del borde de Railway |
| `pg.ebim.pe` (QAS) | no conecta |
| `eexpense-production.up.railway.app` (verificación de existencia) | 404 del borde de Railway |

Es decir: **producción también está caída**, no solo QAS.

## 2. Recomendación

1. **Hoy: pagar Railway.** Es lo más rápido para recuperar producción y para poder **copiar las variables**.
   Los datos están en Supabase, pero las llaves viven en Railway.
2. **Después, si se confirma el cambio: Render**, primero QAS y luego PRD.
   El backend ya es un contenedor Docker estándar con `/health` y toma el puerto de `PORT`.

**El ahorro no es motivo para migrar.** Railway cobra por uso; Render, por tamaño fijo:

| Opción (precio por mes, leído el 21-dic-2026) | QAS + PRD |
|---|---|
| Railway: Hobby US$ 5 / Pro US$ 20, con ese monto de uso incluido; RAM US$ 10/GB, CPU US$ 20/vCPU | depende del uso |
| Render: QAS Starter (512 MB) US$ 7 + PRD Standard (2 GB) US$ 25 | **US$ 32** |
| + servicio de verificación de existencia en Starter | US$ 39 |
| + dominios sobre los 2 incluidos (US$ 0.25 c/u) y 1 GB de disco por servicio | centavos; confirmar el precio del disco |
| Fly.io 1 GB, Virginia | ≈ US$ 6.70 por servicio |
| Google Cloud Run, 1 vCPU / 1 GB siempre encendido | ≈ US$ 52 por servicio (cálculo) |

Migrar sí tiene sentido por facturación previsible, panel o continuidad. Fly.io es la alternativa más barata y
tiene São Paulo, junto a la base de PRD, pero se opera por línea de comandos. Render no tiene región en
Sudamérica: usar **Virginia** (la región actual; ~115 ms a la base de PRD, igual que hoy).

PRD en Standard y no en Starter: en local el proceso usa ~110 MB sirviendo páginas, pero generar videos
(FFmpeg) y afiches sube mucho más. **Falta medir** ese pico; con el dato se confirma o se baja.

## 3. Riesgos y cómo se evitan

| Riesgo | Por qué | Medida |
|---|---|---|
| **Perder pagos o saldos al desplegar** | Saldos y pagos viven en memoria y se guardan enteros en `growth_state`; gana la última escritura. Render, por defecto, deja la instancia vieja viva ~60 s junto a la nueva, y la vieja guarda al apagarse. | **Adjuntar un disco de 1 GB** (aunque no se use): Render apaga la vieja antes de levantar la nueva y no permite 2 réplicas. Costo: un corte corto en cada despliegue. |
| **Cobros duplicados** | Las renovaciones, avisos y vencimientos corren dentro del proceso. | Nunca Railway y Render encendidos contra la misma base. Antes de prender uno, detener el otro. **También al pagar Railway** si Render ya estuviera activo. |
| **Perder llaves** | `PAGOS_ENC_KEY` descifra las llaves Culqi de los clubes; `META_TOKEN_KEY`, los tokens de Facebook y el 2.º paso de la torre; `WEB_SESION_SECRETO`, las sesiones. | Copiar los valores **resueltos** (en PRD varias son referencias `${{pg-backend.X}}`) a un gestor de contraseñas. Nunca al chat ni al repo. |
| **La app instalada deja de funcionar** | El APK lleva la dirección del backend grabada (`GROWTH_API_URL`, `VERIF_API_URL`). Si es `*.up.railway.app`, no se puede redirigir. | Crear `api.canchalibre.pe`, publicar un APK con esa dirección y **mantener Railway encendido como puente** hasta que los usuarios actualicen (ver 4.4). |
| **Bloqueos a usuarios inocentes** | Los límites por IP leen el **último** valor de `X-Forwarded-For`, que es lo que hace Railway. Render no documenta su orden. | Probarlo en QAS con dos redes antes del corte. Corregir de paso `web/entrar.py`, que lee el primero. |
| **Pagos que no vuelven** | Las pasarelas regresan al dominio registrado. | Se conservan los dominios: PayPhone, Libélula, Google y Culqi no cambian si usan `www.…`. Revisar los que apunten a `*.up.railway.app` (Twilio, webhooks de Culqi, `PUSH_APROBACION_URL`). |

## 4. Pasos

### 4.1 Preparación (requiere Railway reactivado)
- [ ] Exportar las variables de `pg-backend`, `pg-backend-prd`, el servicio de existencia y `pg-places`.
- [ ] Anotar ramas, dominios y el valor real de los secrets `GROWTH_API_URL` y `VERIF_API_URL` de GitHub.
- [ ] Respaldar las dos bases de Supabase y confirmar que ninguno de los proyectos esté pausado.
- [ ] Bajar a 300 s el TTL del DNS de `canchalibre.pe`, `pichangol.app` y `pg.ebim.pe`.

### 4.2 QAS en Render
- [ ] Crear el servicio (sección 5), con disco, **sin despliegue automático** y las variables de QAS.
- [ ] Detener `pg-backend` en Railway y desplegar en Render.
- [ ] Probar: `/health`; login con Google; reserva con Culqi de prueba y su cancelación; torre con 2 pasos; subida de foto; push; correo; un video con IA mirando la memoria; IP real.
- [ ] Desplegar dos veces seguidas con un saldo de prueba y comprobar que no se pierde.
- [ ] Mover `pg.ebim.pe` y observar unos días.

### 4.3 PRD (solo con "pasa a PRD")
- [ ] Crear el servicio con la rama `prd` y las variables de PRD, **sin arrancarlo**.
- [ ] Ventana de baja demanda: detener `pg-backend-prd`, respaldar `growth_state` y desplegar en Render.
- [ ] Verificar con la dirección `*.onrender.com`: saldos y pagos iguales a los de antes del corte.
- [ ] Cambiar DNS: `www` por CNAME a `<servicio>.onrender.com`; raíz por ALIAS o registro A `216.24.57.1`. Orden: `www.canchalibre.pe`, `canchalibre.pe`, `www.pichangol.app`, `pichangol.app`.
- [ ] Una reserva real de monto bajo y su devolución.

### 4.4 App y cierre
- [ ] Crear `api.canchalibre.pe` y `verif.canchalibre.pe`; actualizar los secrets de GitHub y publicar el APK.
- [ ] Para los APK viejos: dejar en `*.up.railway.app` un proxy mínimo que reenvíe a `api.canchalibre.pe` (no el backend: duplicaría cobros).
- [ ] Apagar Railway cuando el proxy ya no reciba tráfico relevante. Actualizar la política de privacidad, que nombra a Railway como proveedor.

### Vuelta atrás
Detener Render → encender Railway → regresar el DNS. La base es la misma, así que no se pierden datos **si nunca
estuvieron ambos encendidos**. Conservar Railway al menos dos semanas.

## 5. Configuración propuesta (no aplicada)

```yaml
services:
  - type: web
    name: canchalibre-qas
    runtime: docker
    rootDir: backend/growth
    dockerfilePath: Dockerfile
    region: virginia
    plan: starter              # PRD: standard. Confirmar el nombre vigente del plan
    branch: <rama de QAS>      # PRD: prd
    healthCheckPath: /health
    numInstances: 1
    autoDeployTrigger: "off"
    maxShutdownDelaySeconds: 60  # tiempo para guardar el estado al apagar
    disk: { name: candado, mountPath: /var/candado, sizeGB: 1 }  # evita dos instancias a la vez
    envVars:
      - { key: PICHANGOL_ENTORNO, value: QAS }
      - { key: DATABASE_URL, sync: false }   # el resto, igual: se cargan en el panel
```

## 6. Sin confirmar
- Qué hace Railway con las variables si la cuenta sigue impaga: su documentación solo da plazos para volúmenes.
- Orden de `X-Forwarded-For` y tiempo máximo por petición en Render.
- Pico de memoria al generar video y consumo actual en Railway.

## Fuentes
[Render: precios](https://render.com/pricing.md) · [planes](https://render.com/docs/compute-plans.md) ·
[regiones](https://render.com/docs/regions.md) · [despliegues](https://render.com/docs/deploys.md) ·
[discos](https://render.com/docs/disks.md) · [dominios](https://render.com/docs/custom-domains.md) ·
[DNS](https://render.com/docs/configure-other-dns.md) · [blueprint](https://render.com/docs/blueprint-spec.md) ·
[Railway: precios](https://railway.com/pricing.md) · [planes](https://docs.railway.com/pricing/plans.md) ·
[Fly.io](https://docs.fly.io/about/pricing) · [Cloud Run](https://cloud.google.com/run/pricing)
