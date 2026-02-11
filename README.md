# A2A-DRF

Production-ready A2A protocol implementation for Django REST Framework.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Django 4.2+](https://img.shields.io/badge/django-4.2+-green.svg)](https://www.djangoproject.com/)
[![DRF 3.14+](https://img.shields.io/badge/drf-3.14+-orange.svg)](https://www.django-rest-framework.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview

A2A-DRF combines the **simplicity of FastA2A** with the **completeness of the official A2A Python SDK**, providing a clean, DRF-native implementation for building A2A (Agent-to-Agent) agents.

### Features

- **Full A2A Protocol Support**: All A2A methods (tasks/send, tasks/get, tasks/cancel, streaming, push notifications)
- **DRF-Native**: Proper ViewSets, Serializers, and Routers
- **Multiple Backends**: Choose your storage (Django ORM, Celery, TemporalIO), queue (In-Memory, Redis, django-eventstream), and execution backend (Asyncio, Celery, Temporal)
- **Production-Ready**: Rate limiting, authentication (JWT, API Key, OAuth2), OpenAPI/Swagger docs
- **Developer-Friendly**: Factory pattern for easy setup, comprehensive examples
- **Type-Safe**: Full type hints and mypy support

## Quick Start

### Installation

```bash
pip install a2a-drf
```

### Basic Usage

```python
# agents.py
from a2a_drf.factories import create_a2a_viewset

class TravelAgent:
    async def execute(self, message):
        return {"destination": "Paris", "recommendations": [...]}

travel_card = {
    "name": "Travel Assistant",
    "description": "Helps with travel planning",
    "url": "http://localhost:8000/agents/travel/",
    "version": "1.0.0",
    "capabilities": {"streaming": True},
    "skills": [...]
}

TravelViewSet = create_a2a_viewset(
    agent_card=travel_card,
    agent_executor=TravelAgent,
)

# urls.py
from django.urls import path, include
from a2a_drf.urls import a2a_patterns

urlpatterns = [
    path('agents/travel/', include(a2a_patterns(TravelViewSet))),
]
```

### Test Your Agent

```bash
# Get agent card
curl http://localhost:8000/agents/travel/card/

# Send a task
curl -X POST http://localhost:8000/agents/travel/rpc/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tasks/send",
    "params": {
      "id": "task-001",
      "message": {"role": "user", "parts": [{"type": "text", "text": "Recommend destinations"}]}
    },
    "id": "req-1"
  }'
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Your Django App                        │
├─────────────────────────────────────────────────────────────┤
│  Agent Executor (Your Logic)                                │
│       ↓                                                     │
│  A2AViewSet ← Factory Pattern                               │
│       ↓                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   Storage    │  │    Queue     │  │   Backend    │      │
│  │  (Django,    │  │ (In-Memory,  │  │ (Asyncio,    │      │
│  │   Celery,    │  │  Redis,      │  │  Celery,     │      │
│  │  Temporal)   │  │  EventStream)│  │  Temporal)   │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
```

## Advanced Configuration

### Production Setup with Celery + Redis

```python
from a2a_drf.factories import create_a2a_viewset
from a2a_drf.backend.celery import CeleryTaskBackend
from a2a_drf.queue.redis_streams import RedisEventQueue
from a2a_drf.throttling import A2ARateThrottle
from rest_framework_simplejwt.authentication import JWTAuthentication
import redis

# Setup
redis_client = redis.Redis()
celery_app = Celery('tasks', broker='redis://localhost:6379/0')

# Create production agent
ProductionTravelViewSet = create_a2a_viewset(
    agent_card=travel_card,
    agent_executor=TravelAgent,
    storage=DjangoTaskStorage(),
    queue=RedisEventQueue(redis_client),
    backend=CeleryTaskBackend(celery_app),
    authentication_classes=[JWTAuthentication],
    throttle_classes=[A2ARateThrottle],
)
```

### Multiple Agents

```python
# Create multiple agents
router = create_a2a_router({
    "travel": TravelViewSet,
    "code": CodeAssistantViewSet,
    "support": SupportAgentViewSet,
})

urlpatterns = [
    path('api/agents/', include(router.urls)),
]
```

## Project Structure

```
a2a-drf/
├── src/a2a_drf/              # Main library
│   ├── viewsets.py           # A2AViewSet implementation
│   ├── factories.py          # Factory functions
│   ├── urls.py              # URL routing
│   ├── serializers/         # Request/response serializers
│   ├── storage/             # Storage backends
│   ├── queue/               # Event queue backends
│   ├── backend/             # Task execution backends
│   ├── authentication/      # Auth classes
│   └── schema/              # OpenAPI extensions
├── examples/demo/           # Complete demo app
│   ├── agent_app/           # Example agents
│   └── demo/                # Django project
└── tests/                   # Test suite
```

## Examples

See the [examples/demo](examples/demo/) directory for a complete working example with multiple agents:

- **Travel Agent**: Provides travel recommendations
- **Code Assistant**: Helps with coding tasks
- **Long Running Tasks**: Demonstrates progress reporting

```bash
cd examples/demo
pip install -e ../..
python manage.py migrate
python manage.py runserver
```

Visit http://localhost:8000/api/docs/swagger/ to explore the API.

## Supported Backends

### Storage
- **Django ORM** (default): Uses Django models, good for simple deployments
- **Celery Result Backend**: Uses Celery's result storage
- **TemporalIO**: Durable workflow storage

### Queue (Event Streaming)
- **In-Memory** (default): Simple, single-node
- **Redis Streams**: Distributed, production-ready
- **django-eventstream**: Django-native SSE

### Task Execution
- **Asyncio** (default): In-process, good for development
- **Celery**: Distributed task queue
- **TemporalIO**: Durable workflows with retries and observability

## Authentication

```python
from a2a_drf.authentication import (
    JWTAuthentication,
    APIKeyAuthentication,
    OAuth2Authentication,
    MultiA2AAuthentication,
)

# Single auth method
TravelViewSet = create_a2a_viewset(
    ...,
    authentication_classes=[JWTAuthentication],
)

# Multiple auth methods (fallback)
TravelViewSet = create_a2a_viewset(
    ...,
    authentication_classes=[MultiA2AAuthentication(
        JWTAuthentication(),
        APIKeyAuthentication(),
    )],
)
```

## API Reference

### JSON-RPC Methods

All agents support these methods:

- `tasks/send` - Submit a new task
- `tasks/sendSubscribe` - Submit and stream results (via SSE endpoint)
- `tasks/get` - Get task status and results
- `tasks/cancel` - Cancel a running task
- `tasks/resubscribe` - Reconnect to task stream
- `tasks/pushNotification/*` - Manage push notifications

### Endpoints

Each agent provides:

- `POST /<agent>/rpc/` - JSON-RPC endpoint
- `GET /<agent>/<task_id>/stream/` - SSE streaming
- `GET /<agent>/card/` - Agent card
- `GET /.well-known/<agent>/agent.json` - Discovery endpoint

## Documentation

- [A2A Protocol Specification](https://github.com/google/A2A)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [API Documentation](https://a2a-drf.readthedocs.io) (Swagger/OpenAPI)

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Clone repo
git clone https://github.com/yourusername/a2a-drf.git
cd a2a-drf

# Install with dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest

# Run linting
ruff check .
mypy src/a2a_drf
```

## License

MIT License - see [LICENSE](LICENSE) file for details.

## Acknowledgments

- [Google A2A Protocol](https://github.com/google/A2A) - The A2A protocol specification
- [FastA2A](https://github.com/themanojdesai/fastA2A) - Inspiration for simplicity
- [A2A Python SDK](https://github.com/google/A2A/tree/main/samples/python) - Reference implementation
- [Django REST Framework](https://www.django-rest-framework.org/) - The foundation

---

Built with ❤️ for the A2A community. Questions? Open an issue or discussion!
