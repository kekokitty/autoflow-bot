# AutoFlow Bot 🤖
[![CI/CD](https://github.com/kekokitty/autoflow-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/kekokitty/autoflow-bot/actions/workflows/ci.yml)

## Multi-Platform Automation & Monitoring System

A production-grade Python automation bot that monitors multiple sources (websites, APIs, RSS feeds), processes data, sends notifications across platforms, and provides an analytics dashboard.

```
╔══════════════════════════════════════════════════════════════════════════════╗
║                           AUTOFLOW BOT ARCHITECTURE                           ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐   ║
║  │   Telegram  │    │   Discord   │    │    Email    │    │  Dashboard  │   ║
║  │     Bot     │    │   Webhook   │    │   (SMTP)    │    │  (FastAPI)  │   ║
║  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘    └──────┬──────┘   ║
║         │                  │                  │                  │          ║
║         └──────────────────┼──────────────────┼──────────────────┘          ║
║                            │                  │                             ║
║                    ┌───────▼──────────────────▼───────┐                     ║
║                    │      NOTIFICATION ROUTER         │                     ║
║                    │   (Priority-based, Rate-limited) │                     ║
║                    └───────────────┬──────────────────┘                     ║
║                                    │                                        ║
║  ┌─────────────────────────────────┼─────────────────────────────────┐      ║
║  │                        CORE ENGINE                                │      ║
║  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐               │      ║
║  │  │  Scrapers   │  │ Processors  │  │  Analyzers  │               │      ║
║  │  │ (Playwright │  │   (Data     │  │  (Trends,   │               │      ║
║  │  │  + BS4)     │  │  Cleaning)  │  │  Anomalies) │               │      ║
║  │  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘               │      ║
║  └─────────┼────────────────┼────────────────┼───────────────────────┘      ║
║            │                │                │                              ║
║  ┌─────────▼────────────────▼────────────────▼───────────────────────┐      ║
║  │                     TASK SCHEDULER (Celery)                       │      ║
║  │              ┌─────────────────────────────────┐                  │      ║
║  │              │  Redis (Message Broker + Cache) │                  │      ║
║  │              └─────────────────────────────────┘                  │      ║
║  └───────────────────────────────┬───────────────────────────────────┘      ║
║                                  │                                          ║
║  ┌───────────────────────────────▼───────────────────────────────────┐      ║
║  │                     DATABASE LAYER                                │      ║
║  │  ┌─────────────────────────────────────────────────────────────┐  │      ║
║  │  │              PostgreSQL (SQLAlchemy ORM)                    │  │      ║
║  │  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐   │  │      ║
║  │  │  │  Users   │ │ Monitors │ │  Data    │ │ Notifications │   │  │      ║
║  │  │  │  Table   │ │  Table   │ │  Points  │ │     Log       │   │  │      ║
║  │  │  └──────────┘ └──────────┘ └──────────┘ └───────────────┘   │  │      ║
║  │  └─────────────────────────────────────────────────────────────┘  │      ║
║  └───────────────────────────────────────────────────────────────────┘      ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

## 🚀 Features

### Monitor Types
- **Price Tracker**: Monitor e-commerce product prices with threshold alerts
- **Job Alert**: Track job postings across multiple boards
- **News Tracker**: RSS feed monitoring with keyword filtering
- **Stock/Crypto Monitor**: Real-time price tracking via APIs
- **Website Change Detection**: Detect changes on any webpage

### Notification Channels
- Telegram (rich formatting, inline keyboards)
- Discord (webhooks with rich embeds)
- Email (HTML templates via SMTP/SendGrid)

### Analytics Dashboard
- Real-time statistics
- Historical data visualization
- Monitor management UI
- Data export (CSV/JSON)

## 📋 Requirements

- Python 3.11+
- PostgreSQL 14+
- Redis 7+
- Docker & Docker Compose (for deployment)

## 🛠️ Installation

### Local Development

1. **Clone the repository**
```bash
git clone https://github.com/kekokitty/autoflow-bot.git
cd autoflow-bot
```

2. **Create virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # Linux/macOS
venv\Scripts\activate     # Windows
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
playwright install chromium
```

4. **Configure environment**
```bash
cp .env.example .env
# Edit .env with your credentials
```

5. **Initialize database**
```bash
alembic upgrade head
```

6. **Run the application**
```bash
# Terminal 1: Start Redis (if not using Docker)
redis-server

# Terminal 2: Start Celery worker
celery -A tasks.celery_app worker --loglevel=info

# Terminal 3: Start Celery beat (scheduler)
celery -A tasks.celery_app beat --loglevel=info

# Terminal 4: Start API server
uvicorn api.main:app --reload --port 8000

# Terminal 5: Start Telegram bot
python main.py
```

### Docker Deployment

```bash
# Build and start all services
docker-compose up -d --build

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## 📁 Project Structure

```
autoflow-bot/
├── bot/                      # Telegram bot handlers
│   ├── __init__.py
│   ├── telegram_bot.py       # Main bot setup
│   ├── commands.py           # Command handlers
│   └── keyboards.py          # Inline keyboards
├── scrapers/                 # Web scraping engines
│   ├── __init__.py
│   ├── base_scraper.py       # Abstract base class
│   ├── ecommerce_scraper.py  # E-commerce scraping
│   ├── job_scraper.py        # Job board scraping
│   └── news_scraper.py       # RSS/news scraping
├── processors/               # Data processing
│   ├── __init__.py
│   ├── price_analyzer.py     # Price analysis
│   ├── trend_detector.py     # Trend detection
│   └── data_cleaner.py       # Data cleaning
├── notifications/            # Notification channels
│   ├── __init__.py
│   ├── base_notifier.py      # Abstract notifier
│   ├── telegram_notifier.py  # Telegram notifications
│   ├── discord_notifier.py   # Discord webhooks
│   └── email_notifier.py     # Email notifications
├── database/                 # Database layer
│   ├── __init__.py
│   ├── models.py             # SQLAlchemy models
│   ├── crud.py               # CRUD operations
│   ├── session.py            # DB session management
│   └── migrations/           # Alembic migrations
├── api/                      # REST API
│   ├── __init__.py
│   ├── main.py               # FastAPI app
│   ├── routes.py             # API endpoints
│   ├── schemas.py            # Pydantic models
│   └── dependencies.py       # Dependencies
├── tasks/                    # Async tasks
│   ├── __init__.py
│   ├── celery_app.py         # Celery configuration
│   └── scheduled_tasks.py    # Scheduled jobs
├── config/                   # Configuration
│   ├── __init__.py
│   └── settings.py           # Settings management
├── utils/                    # Utilities
│   ├── __init__.py
│   ├── logger.py             # Logging setup
│   └── helpers.py            # Helper functions
├── tests/                    # Test suite
│   ├── __init__.py
│   ├── conftest.py           # Test fixtures
│   ├── test_scrapers.py
│   ├── test_processors.py
│   └── test_api.py
├── docker/                   # Docker files
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── .dockerignore
├── .env.example              # Environment template
├── requirements.txt          # Dependencies
├── alembic.ini              # Alembic config
└── main.py                  # Entry point
```

## ⚙️ Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | `123456:ABC-DEF` |
| `TELEGRAM_ADMIN_IDS` | Admin user IDs (comma-separated) | `123456789,987654321` |
| `DISCORD_WEBHOOK_URL` | Discord webhook URL | `https://discord.com/api/webhooks/...` |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://user:pass@localhost/autoflow` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `SMTP_HOST` | SMTP server host | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP server port | `587` |
| `SMTP_USER` | SMTP username | `your-email@gmail.com` |
| `SMTP_PASSWORD` | SMTP password | `your-app-password` |
| `API_SECRET_KEY` | API authentication key | `your-secret-key` |
| `SENTRY_DSN` | Sentry error tracking DSN | `https://...@sentry.io/...` |

## 📡 API Documentation

Once the API is running, access the documentation at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Key Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/stats` | Overall statistics |
| `GET` | `/api/v1/monitors` | List all monitors |
| `POST` | `/api/v1/monitors` | Create new monitor |
| `GET` | `/api/v1/monitors/{id}` | Get monitor details |
| `DELETE` | `/api/v1/monitors/{id}` | Delete monitor |
| `GET` | `/api/v1/data/{monitor_id}` | Historical data |
| `GET` | `/api/v1/health` | Health check |

## 🤖 Bot Commands

### User Commands
- `/start` - Initialize bot and register user
- `/help` - Show available commands
- `/subscribe` - Subscribe to notifications
- `/unsubscribe` - Unsubscribe from notifications
- `/stats` - View your statistics
- `/report` - Generate personal report

### Admin Commands
- `/admin` - Admin panel
- `/add_monitor` - Add new monitor
- `/remove_monitor` - Remove monitor
- `/broadcast` - Send message to all users
- `/users` - List registered users

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest tests/test_scrapers.py -v
```

## 📊 Performance Benchmarks

| Operation | Average Time | Notes |
|-----------|--------------|-------|
| E-commerce scrape | 2-5s | Depends on page complexity |
| Price analysis | <100ms | For 1000 data points |
| Notification send | <500ms | All channels combined |
| API response | <50ms | Database queries |

## 🔧 Troubleshooting

### Common Issues

**Bot not responding**
- Check `TELEGRAM_BOT_TOKEN` is valid
- Ensure bot is not running elsewhere
- Check logs for errors

**Scraping fails**
- Verify Playwright browsers are installed
- Check if site blocks automation
- Review proxy settings

**Database connection errors**
- Verify PostgreSQL is running
- Check `DATABASE_URL` format
- Ensure database exists

**Celery tasks not running**
- Verify Redis is running
- Check Celery worker logs
- Ensure correct broker URL

## 🚀 Production Deployment

### Recommended Setup
- Use Docker Compose for orchestration
- Set up Nginx as reverse proxy
- Configure SSL with Let's Encrypt
- Use managed PostgreSQL (RDS, Cloud SQL)
- Use managed Redis (ElastiCache, Redis Cloud)
- Set up monitoring (Prometheus + Grafana)
- Configure log aggregation (ELK stack)

### Scaling
- Horizontal scaling with multiple Celery workers
- Database read replicas
- Redis cluster for high availability
- Load balancer for API instances

## 📄 License

MIT License - See [LICENSE](LICENSE) for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📞 Support

- GitHub Issues: [Report bugs](https://github.com/yourusername/autoflow-bot/issues)
- Discord: [Join community](https://discord.gg/autoflow)
- Email: support@autoflow.bot
