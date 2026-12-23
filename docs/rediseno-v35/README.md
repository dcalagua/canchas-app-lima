# Mejoras web v3.5 (dic-2026)

Plan: `docs/plan/PLAN_MEJORAS_FASE2_V35.md`. Rama `feat/web-mejoras-v35`. Solo web + correos.

## Resultado

| Chequeo | Resultado |
|---|---|
| `pytest` (backend/growth) | 1127 pasan · 16 saltados (integración con Postgres) · 0 fallan |
| Barrido Playwright (`tests/e2e/barrido.mjs`, 390 y 1440 px, CSP en bloqueo) | 206 pantallas · 0 fallas (detalle en `barrido.md`) |
| CSS del sitio (`ui.CSS`) | 307 461 → 288 407 caracteres (−19 054, −6,2 %): 257 reglas sin uso y 3 bloques `@media` vacíos |
| Tests nuevos | `backend/growth/tests/test_mejoras_v35.py` (15) |

## Capturas

`docs/rediseno-v35/capturas/` (no se versionan; se regeneran con el barrido).
`*_pc.png` = 1440 px · `*_mov.png` = 390 px.

- `ficha_pc`, `ficha_visor_pc`, `ficha_turno_pc`, `ficha_mov`: Compartir / Guardar, visor de fotos, "Siguiente turno libre hoy".
- `academia_pc`, `academia_mov`: redes en pastillas, galería con el deporte real.
- `marketplace_pc`, `marketplace_mov`: "Vender" en la cabecera (escritorio) y botón flotante (celular).
- `portada_pc`, `portada_mov`: conteo de resultados, orden y selector de radio compacto.
- `mensajes_pc`, `mensajes_abierto_pc`, `mensajes_mov`: bandeja de dos columnas.
- `anf_hoy_pc`, `anf_cobro_dialogo_pc`, `anf_hoy_mov`: filtros con contador y cobro en un clic.
- `anf_cal_menu_pc`, `anf_cal_pc`: calendario que se actualiza sin recargar.

## Qué queda fuera

- "Dividir pago con amigos" en el comprobante aparece cuando la reserva nació dividida. Una reserva ya pagada
  completa no se puede dividir después (el dinero ya fue directo al club).
- La CSP sigue con `'unsafe-inline'` (pasar a nonces es un trabajo aparte).
- Emojis que son dato se conservan: catálogo de servicios extra, reacciones de canales, textos de WhatsApp y push.
