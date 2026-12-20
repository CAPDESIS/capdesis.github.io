<!-- fleet-develop:start -->
## Integración de cambios

Comprueba `gh variable get FLEET_DEVELOP --repo CAPDESIS/capdesis.github.io` y las ramas remotas.
En modo `active`, crea tu rama desde `origin/develop` y dirige allí cada PR ordinario.
Prueba localmente el cambio y la regresión. Adjunta comandos y resultados al PR.
Espera el job `Verify integration diff` correcto para la base y cabecera vigentes.
Usa `safe-merge.sh` con squash para entrar a develop. Nunca despliegues desde esa rama.

El supervisor forma un lote diario o al reunir diez cambios. Reserva
`fleet-release/` para el supervisor. La promoción requiere la suite completa sobre
el candidato, merge con historial, CI del push exacto y comprobación de la entrega.
Corrige en develop con una regresión. Ante un fallo persistente detén la promoción.
No relajes pruebas, no compres capacidad y no publiques en tiendas por este flujo.

Durante el piloto conserva la ruta de entrega anterior para el trabajo ordinario.
Si el estado es desconocido o contradictorio, consulta al supervisor antes de integrar.
<!-- fleet-develop:end -->

# AGENTS.md

<!-- capdesis-modulos:inicio -->
## Módulos compartidos CAPDESIS - no reimplementar
Fuente única: `CAPDESIS/capdesis-fleet-modularization` `docs/fleet-modularization/MODULOS-COMPARTIDOS.md` (ADR 212). Si una capacidad no está aquí, no existe módulo: no inventes bloque. Este bloque lo regenera `scripts/modulos/sync_bloque_modulos.py`; no lo edites a mano.
- **Pagos** `CAPDESIS/capdesis-billing` (`v0.18.0` («v0.18.0 - adoptable»; un solo tag para los cuatro ejes)): Go `github.com/CAPDESIS/capdesis-billing` (`billing`, `billing/stripe`, `billing/iap`, `billing/pricecheck`, `billing/webhookledger`); Dart `capdesis_billing` (`flutter/`); TS `@capdesis/billing-ts` (`ts/`); PHP `capdesis/capdesis-billing` (Composer VCS, raíz). Prohibido: Cliente HTTP propio contra Stripe, verificación de webhook propia, IAP propio, cálculo de precio en cliente. G2: `api.stripe.com`/`stripe-go`/`stripe-php` fuera de `capdesis-billing` falla en `enforce`.
- **Correo** `CAPDESIS/capdesis-email` (`go/v0.1.0`; TS `ts-v0.1.1`): Go `github.com/CAPDESIS/capdesis-email/go` (`resend`, `emailx`, `svix`); TS `@capdesis/email` (`ts/`); PHP: sin eje (sin consumidor medido, D9). Prohibido: Cliente Resend propio, SMTP cliente en producción, verificador Svix propio, envío sin `Idempotency-Key`. G2: `api.resend.com`/`net/smtp`/`gomail`/`PHPMailer`/`nodemailer` fuera de `capdesis-email` falla en `enforce`.
- **Almacenamiento** `CAPDESIS/capdesis-storage` (Go `go/v0.7.0`; Dart `v0.0.8` (tag sin prefijo `dart-`, medido así)): Go `github.com/CAPDESIS/capdesis-storage/go` (`r2`); Dart `capdesis_storage` (raíz, `lib/`). Prohibido: SDK S3/MinIO crudo, presign/firma SigV4 propios, archivos de usuario en disco local del contenedor. G2: `aws-sdk-go-v2/service/s3`/`minio-go`/`@aws-sdk/client-s3`/`aws-sdk-php` fuera de `capdesis-storage` falla en `enforce`.
- **Autenticación** `CAPDESIS/capdesis-auth` (Go `go/v0.1.0`; Dart `dart-v0.0.3`; TS `ts-v0.1.1`): Go `github.com/CAPDESIS/capdesis-auth/go` (`jwt`, `lockout`, `socialauth`); Dart `capdesis_auth` (`dart/`); TS `@capdesis/auth` (`ts/`). Prohibido: Emisor/verificador JWT propio, lockout propio, social login propio, almacén de tokens Flutter propio (el de `capdesis-storage/lib` quedó deprecado). G2 no vigila auth por host de proveedor; la vigencia es `CONSUMERS.md` + revisión de PR (§7 doc 213).
- **IA** `CAPDESIS/capdesis-ai` (Go `go/v0.2.0`; TS `ts-v0.1.1`): Go `github.com/CAPDESIS/capdesis-ai/go` (`openrouter`, `costguard`); TS `@capdesis/ai` (`ts/`). Prohibido: Cliente OpenRouter propio, cadena de modelos o `costguard` propios; la política (retención ZDR, fail-fast) se inyecta, no se codifica en la app. G2: `openrouter.ai` fuera de `capdesis-ai` falla en `enforce`.
- **Red saliente** `CAPDESIS/capdesis-net` (Go `go/v0.1.0`; Dart `dart-v0.2.0`): Go `github.com/CAPDESIS/capdesis-net/go` (`httpx`); Dart `capdesis_net` (`dart/`). Prohibido: Pila HTTP saliente propia (timeouts, reintento, refresh 401 con cola, errores tipados) en Go o Dart. G2 no vigila red por host; vigencia por `CONSUMERS.md` + revisión de PR.
- **Borde de servidor** `CAPDESIS/capdesis-go-kit` (`v0.14.0`): Go `github.com/CAPDESIS/capdesis-go-kit` (`envconfig`, `clientip`, `ratelimit`, `corsx`, `secheaders`, `turnstile`, `internalonly`, `csvsafe`); los paquetes `resend`/`emailx`/`svix`/`socialauth`/`lockout` son reenvíos `Deprecated` hacia `capdesis-email`/`capdesis-auth`. Prohibido: Reimplementar config por entorno, IP de cliente, rate limit, CORS, cabeceras de seguridad o Turnstile; importar los reenvíos deprecados en código nuevo. G2 no vigila el borde; vigencia por `CONSUMERS.md` + revisión de PR. Un solo PR abierto a la vez en este repo (doc 213 §4.0).
- **TS edge** `CAPDESIS/capdesis-kit-ts` (`v1.0.0`): TS `@capdesis/kit` (`src/clientip`, `src/ratelimit`, `src/turnstile`). Prohibido: Reimplementar IP de cliente, rate limit o Turnstile en TS; correo/auth/IA en TS van a su repo de capacidad, no aquí. G2 no vigila TS edge; vigencia por `CONSUMERS.md` + revisión de PR.
- **UI** `CAPDESIS/capdesis-ui` (Dart `flutter-v0.12.3` (sin release adoptable: solo tag, el eje Dart no publica GitHub Release); TS `v0.4.0` (ejes separados: una adoptable Dart no mueve el eje TS)): Dart `capdesis_ui` (`packages/ui-flutter`); TS `@capdesis/ui-astro` (`packages/ui-astro`), `@capdesis/ui-react` (`packages/ui-react`) y tokens (`packages/tokens-*`). Prohibido: Fork local de widgets/tokens de la flota; la UI de producto se queda en cada app, los primitivos compartidos no. G2 no vigila UI; vigencia por `CONSUMERS.md`/`CONSUMPTION.md` del repo + revisión de PR.
- **Observabilidad** `CAPDESIS/capdesis-observability` (`v0.2.1` (sin release adoptable: solo tag; el repo no publica GitHub Releases)): Dart `capdesis_observability` (raíz, `lib/`). Prohibido: Bootstrap propio de Crashlytics/errores por app cuando existe el compartido. G2 no vigila observabilidad; vigencia por `CONSUMERS.md` + revisión de PR.
Nunca pinnear `main`, SHA suelto ni `file:`/`path:` en producción: release adoptable del eje de cada lenguaje (constitución X). Un tag sin release adoptable nunca se fija como si lo fuera.
Adopción por app: ver el `CONSUMERS.md` de cada módulo, no este bloque.
<!-- capdesis-modulos:fin -->
