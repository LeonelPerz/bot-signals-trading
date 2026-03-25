# Bot Signals Trading

Bot automatizado que escucha señales de trading en grupos de Telegram, las clasifica con IA (DeepSeek) y ejecuta operaciones en Quotex con soporte para programación de entrada y estrategia de martingala.

## Arquitectura

```
Telegram Groups ──► Listener ──► Classifier (LLM) ──► Orchestrator ──► Broker (Quotex/Sim)
                                                            │
                                                            ▼
                                                        SQLite DB
                                                            ▲
                                                            │
                                                     Dashboard API ──► React SPA
```

El sistema se compone de **3 servicios Docker**:

| Servicio | Puerto | Descripción |
|---|---|---|
| `classifier` | 8000 | Clasifica mensajes de Telegram en señales de trading usando DeepSeek |
| `bot` | — | Escucha Telegram, orquesta operaciones, escribe resultados en SQLite |
| `api` | 8001 | API REST + dashboard React para monitoreo y estadísticas |

Los tres servicios comparten un volumen Docker (`bot-data`) donde reside la base de datos SQLite y la sesión de Telegram.

## Flujo de una señal

1. **Recepción** — El listener de Telegram (Telethon, userbot) captura mensajes de los grupos configurados y resuelve el nombre del grupo.
2. **Clasificación** — El mensaje se envía al servicio clasificador que usa DeepSeek para extraer: `asset`, `direction` (call/put), `expiry_seconds`, `confidence`, `entry_time`, `utc_offset`, `max_martingale`.
3. **Validación** — El orquestador valida confianza mínima, balance disponible y vigencia de la señal.
4. **Ejecución** — Si `entry_time` es futuro, se programa una orden pendiente en Quotex (`open_pending`). Si no, se ejecuta inmediatamente (`buy`).
5. **Martingala** — Si la operación pierde y hay niveles de martingala disponibles, se ejecuta otra operación con el doble del monto, inmediatamente después.
6. **Persistencia** — Cada señal, trade y operación pendiente se guarda en SQLite. El balance se captura antes y después de cada operación.
7. **Dashboard** — La API lee la base de datos y expone endpoints REST que el frontend consulta cada 3-5 segundos.

## Requisitos

- Docker y Docker Compose
- Cuenta de Telegram (API ID + API Hash de [my.telegram.org](https://my.telegram.org))
- Cuenta de Quotex (email + contraseña)
- API Key de DeepSeek

## Instalación

```bash
git clone <repo-url>
cd bot-signals-trading
cp .env.example .env
```

Edita `.env` con tus credenciales (ver sección de configuración).

### Levantar con Docker

```bash
docker compose up -d --build
```

Esto levanta los 3 servicios. El dashboard estará disponible en `http://localhost:8001`.

### Desarrollo local (sin Docker)

```bash
pip install -e ".[dev]"

# Servicio clasificador
uvicorn classifier.app:app --port 8000

# Bot (en otra terminal)
python src/main.py

# Dashboard API (en otra terminal)
uvicorn api.app:app --port 8001

# Frontend (en otra terminal)
cd frontend && npm install && npm run dev
```

## Configuración

Todas las variables se configuran en `.env`:

### Telegram

| Variable | Descripción | Ejemplo |
|---|---|---|
| `TELEGRAM_API_ID` | API ID de my.telegram.org | `12345678` |
| `TELEGRAM_API_HASH` | API Hash | `abcdef0123456789` |
| `TELEGRAM_PHONE` | Teléfono con código de país | `+5491155551234` |
| `TELEGRAM_SOURCE_IDS` | IDs de chats/grupos a escuchar (separados por coma) | `-100123456,-100789012` |

### Clasificador IA

| Variable | Descripción | Default |
|---|---|---|
| `IA_API_URL` | URL del servicio clasificador | `http://localhost:8000/classify` |
| `IA_API_KEY` | API key (opcional) | — |
| `DEEPSEEK_API_KEY` | API key de DeepSeek | — |
| `DEEPSEEK_BASE_URL` | Base URL de la API | `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | Modelo a usar | `deepseek-chat` |

### Trading

| Variable | Descripción | Default |
|---|---|---|
| `CONFIDENCE_THRESHOLD` | Confianza mínima para ejecutar (0-1) | `0.7` |
| `TRADE_AMOUNT` | Monto base por operación (USD) | `10.0` |
| `DEMO_ONLY` | Solo operar en cuenta demo | `true` |
| `EXECUTION_ENABLED` | Habilitar ejecución real en Quotex (false = simulación) | `false` |

### Quotex

| Variable | Descripción |
|---|---|
| `QUOTEX_EMAIL` | Email de tu cuenta Quotex |
| `QUOTEX_PASSWORD` | Contraseña |
| `QUOTEX_HEADLESS` | Modo headless del navegador (default: `true`) |
| `QUOTEX_OTC_FALLBACK` | Intentar mercado OTC si el principal está cerrado (default: `true`) |

### Persistencia

| Variable | Descripción | Default |
|---|---|---|
| `DB_PATH` | Ruta de la base de datos SQLite | `signals.db` |
| `SESSION_PATH` | Ruta del archivo de sesión Telegram | `bot_signals_session` |
| `CORS_ORIGINS` | Orígenes permitidos para CORS | `http://localhost:5173,http://localhost:3000` |

## Estructura del proyecto

```
bot-signals-trading/
├── docker-compose.yml          # Orquestación de servicios
├── Dockerfile                  # Multi-stage: classifier, bot, api
├── pyproject.toml              # Dependencias Python
├── .env.example                # Template de configuración
│
├── src/
│   ├── main.py                 # Entry point del bot
│   ├── orchestrator.py         # Lógica central: clasificar → validar → ejecutar → martingala
│   │
│   ├── telegram/
│   │   ├── listener.py         # Telethon userbot, escucha mensajes, resuelve nombres de grupo
│   │   └── types.py            # IncomingMessage (con chat_name)
│   │
│   ├── classifier/
│   │   ├── app.py              # FastAPI service (POST /classify)
│   │   └── prompt.py           # Prompt de DeepSeek para extracción de señales
│   │
│   ├── ia_signals/
│   │   ├── client.py           # HTTP client para el clasificador
│   │   ├── types.py            # SignalPayload dataclass
│   │   └── validator.py        # Validación de señales
│   │
│   ├── broker/
│   │   ├── adapter.py          # Interfaz abstracta IBrokerAdapter
│   │   ├── quotex_impl.py      # Implementación real con PyQuotex
│   │   └── sim_adapter.py      # Simulador para desarrollo/testing
│   │
│   ├── persistence/
│   │   ├── models.py           # Dataclasses: Signal, Trade, Session, PendingOp, BalanceSnapshot
│   │   ├── store.py            # CRUD async sobre SQLite (aiosqlite)
│   │   └── queries.py          # Consultas de lectura y estadísticas
│   │
│   ├── api/
│   │   ├── app.py              # FastAPI dashboard API + frontend estático
│   │   ├── schemas.py          # Pydantic response models
│   │   └── routes/
│   │       ├── signals.py      # GET /api/signals, /api/signals/:id
│   │       ├── trades.py       # GET /api/trades
│   │       ├── stats.py        # GET /api/stats/summary, /daily, /assets, /groups
│   │       └── live.py         # GET /api/live/pending, /api/live/balance
│   │
│   ├── config/
│   │   └── schema.py           # Config dataclass + validación de env vars
│   │
│   └── visibility/
│       ├── logger.py           # Logging helpers
│       └── metrics.py          # Métricas en memoria (resumen de sesión)
│
├── frontend/                   # React SPA (dashboard)
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   └── src/
│       ├── App.tsx             # Router: /, /signals, /signals/:id, /assets, /groups
│       ├── types.ts            # TypeScript interfaces
│       ├── lib/api.ts          # HTTP client para la API
│       ├── hooks/
│       │   ├── useDateRange.ts # Context global de filtro de fechas
│       │   ├── useSignals.ts   # React Query: señales
│       │   ├── useStats.ts     # React Query: stats (summary, daily, assets, groups)
│       │   ├── useTrades.ts    # React Query: trades
│       │   └── useLive.ts      # React Query: pending ops (3s), balance (5s)
│       ├── components/
│       │   ├── LiveOps.tsx     # Tarjetas de operaciones en curso
│       │   ├── BalanceDisplay.tsx # Badge de balance en header
│       │   ├── KPICard.tsx     # Tarjeta de KPI individual
│       │   ├── PLChart.tsx     # Gráfico Profit/Loss diario
│       │   ├── ROIChart.tsx    # Gráfico ROI acumulado
│       │   ├── SignalsTable.tsx # Tabla de señales (con columna Grupo)
│       │   ├── StatusBadge.tsx # Badge de estado
│       │   ├── DateRangeFilter.tsx # Filtro de rango de fechas
│       │   ├── ThemeToggle.tsx # Toggle dark/light
│       │   ├── TradesTable.tsx # Tabla de trades
│       │   └── layout/
│       │       ├── Header.tsx  # Header con balance + pending count
│       │       └── Sidebar.tsx # Navegación lateral
│       └── pages/
│           ├── Dashboard.tsx   # KPIs + Live Ops + gráficos + señales recientes
│           ├── Signals.tsx     # Listado filtrable paginado
│           ├── SignalDetail.tsx # Detalle de señal + trades
│           ├── Assets.tsx      # Rendimiento por activo
│           └── Groups.tsx      # Rendimiento por grupo de Telegram
│
└── tests/                      # 97 tests (pytest + pytest-asyncio)
    ├── test_api_signals.py
    ├── test_api_stats.py
    ├── test_classifier.py
    ├── test_config.py
    ├── test_metrics.py
    ├── test_orchestrator_async.py
    ├── test_queries.py
    ├── test_quotex_adapter.py
    ├── test_resilience.py
    ├── test_store.py
    └── test_validator.py
```

## API Endpoints

### Señales y Trades

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/signals` | Lista señales paginada con filtros (asset, direction, status, fecha) |
| `GET` | `/api/signals/:id` | Detalle de señal + trades asociados |
| `GET` | `/api/trades` | Lista trades paginada con filtros |

### Estadísticas

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/stats/summary` | Win rate, ROI, profit total, rachas, señales por estado |
| `GET` | `/api/stats/daily` | Estadísticas agrupadas por día |
| `GET` | `/api/stats/assets` | Rendimiento por activo (par de divisas) |
| `GET` | `/api/stats/groups` | Rendimiento por grupo de Telegram |

### Live

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/live/pending` | Operaciones pendientes/en curso (se actualiza en tiempo real) |
| `GET` | `/api/live/balance` | Último balance capturado (demo/real) |

### Health

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/health` | Estado del servicio |

## Dashboard

El dashboard es una SPA React accesible en `http://localhost:8001` que muestra:

- **Operaciones en curso** — Tarjetas con estado en tiempo real (esperando, ejecutando, martingala), barra de progreso, monto, grupo de origen
- **Balance** — En el header (siempre visible) y como KPI en el dashboard
- **KPIs** — Win rate, ROI, profit, señales ejecutadas, trades totales, mejor racha
- **Gráficos** — ROI acumulado (línea) y Profit/Loss diario (barras)
- **Señales recientes** — Tabla con grupo, asset, dirección, confianza, estado, resultado, profit
- **Rendimiento por activo** — Gráfico y tabla por par de divisas
- **Rendimiento por grupo** — Gráfico y tabla por grupo de Telegram

El frontend usa React Query con polling automático (3-5 segundos) para mantener los datos actualizados.

### PIN interactivo de Quotex

Cuando Quotex solicita un código PIN por email (verificación de dispositivo), el dashboard muestra automáticamente un modal para ingresarlo sin necesidad de reiniciar el contenedor.

**Flujo:**
1. El bot detecta que Quotex requiere PIN durante la autenticación
2. El estado se comunica al API vía archivo JSON compartido (`/data/pin_request.json`)
3. El dashboard muestra un modal con input numérico y countdown de 5 minutos
4. Al ingresar el PIN, se envía al bot que completa la autenticación

**Endpoints:**
- `GET /api/auth/status` — Estado actual (`idle`, `waiting_for_pin`, `submitted`, `expired`)
- `POST /api/auth/pin` — Enviar el código PIN (`{"code": "123456"}`)

## Base de datos

SQLite con 5 tablas:

| Tabla | Descripción |
|---|---|
| `sessions` | Sesiones del bot (inicio, fin, balance inicial) |
| `signals` | Señales clasificadas (asset, dirección, confianza, estado, grupo) |
| `trades` | Operaciones ejecutadas (monto, nivel martingala, resultado, profit) |
| `pending_ops` | Operaciones en curso (estado live, se limpia al completar) |
| `balance_snapshots` | Snapshots del balance para el dashboard |

## Testing

```bash
pip install -e ".[dev]"
python -m pytest -v
```

97 tests cubriendo:
- Endpoints de la API (señales, stats, paginación, filtros)
- Clasificador IA (parsing, validación, edge cases)
- Configuración (variables requeridas, defaults)
- Orquestador (flujo completo, martingala, señales programadas, pending orders)
- Persistencia (store CRUD, queries, estadísticas)
- Broker Quotex (conexión, órdenes, fallback OTC, timeouts)
- Resiliencia (reconexión, timeouts, cola de mensajes, cleanup)

## Seguridad

- **No versionar `.env`** — Contiene credenciales de Telegram, Quotex y DeepSeek
- La sesión de Telegram (`.session`) es sensible; se almacena en el volumen Docker
- La API no tiene autenticación — asegúrate de no exponerla públicamente
- `EXECUTION_ENABLED=false` por defecto — Solo ejecuta en modo simulación
- `DEMO_ONLY=true` por defecto — Opera solo en cuenta demo de Quotex

## Licencia

Uso privado.
