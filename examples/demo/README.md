# A2A-DRF Demo Application

This demo application shows how to use A2A-DRF to create multiple A2A agents in a Django project.

## Quick Start

1. **Install dependencies:**
```bash
cd /home/daniprol/Projects/a2a-drf
uv pip install -e ".[dev]"
```

2. **Run migrations:**
```bash
cd examples/demo
python manage.py migrate
```

3. **Start the server:**
```bash
python manage.py runserver
```

4. **Test the agents:**

### Agent Cards (Discovery)
```bash
# Travel Agent
curl http://localhost:8000/api/agents/travel/card/

# Code Assistant
curl http://localhost:8000/api/agents/code/card/

# Long Running Tasks
curl http://localhost:8000/api/agents/long-running/card/
```

### Send a Task (JSON-RPC)
```bash
# Travel Agent - Get recommendations
curl -X POST http://localhost:8000/api/agents/travel/rpc/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tasks/send",
    "params": {
      "id": "travel-001",
      "message": {
        "role": "user",
        "parts": [{"type": "text", "text": "Recommend beach destinations"}]
      }
    },
    "id": "req-1"
  }'

# Code Assistant - Debug help
curl -X POST http://localhost:8000/api/agents/code/rpc/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tasks/send",
    "params": {
      "id": "code-001",
      "message": {
        "role": "user",
        "parts": [{"type": "text", "text": "Help me debug this error"}]
      }
    },
    "id": "req-2"
  }'
```

### Get Task Status
```bash
curl -X POST http://localhost:8000/api/agents/travel/rpc/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tasks/get",
    "params": {"id": "travel-001"},
    "id": "req-3"
  }'
```

### Streaming (SSE)
```bash
# Watch task progress in real-time
curl http://localhost:8000/api/agents/long-running/travel-001/stream/
```

### Swagger UI
Open http://localhost:8000/api/docs/swagger/ to explore the API with interactive documentation.

## Project Structure

```
examples/demo/
├── demo/                   # Django project settings
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── agent_app/             # Agent implementations
│   ├── executors.py       # Agent logic
│   ├── cards.py          # Agent cards (capabilities)
│   └── urls.py           # URL routing
└── manage.py
```

## Creating Your Own Agent

1. **Create an executor** (`your_app/executors.py`):
```python
class MyAgentExecutor:
    async def execute(self, message: dict) -> dict:
        # Your agent logic here
        return {"result": "Hello from my agent!"}
    
    async def cancel(self) -> None:
        pass
```

2. **Create an agent card** (`your_app/cards.py`):
```python
from agent_app.cards import AgentCard

my_agent_card = AgentCard(
    name="My Agent",
    description="Does something awesome",
    url="http://localhost:8000/api/agents/my-agent/",
    version="1.0.0",
    skills=[{
        "id": "do_something",
        "name": "Do Something",
        "description": "Does the thing",
        "tags": ["utility"],
        "examples": ["Do the thing"],
    }],
)
```

3. **Add URL patterns** (`your_app/urls.py`):
```python
from a2a_drf.factories import create_a2a_viewset
from a2a_drf.urls import a2a_patterns

MyAgentViewSet = create_a2a_viewset(
    agent_card=my_agent_card,
    agent_executor=MyAgentExecutor,
)

urlpatterns = [
    path("my-agent/", include(a2a_patterns(MyAgentViewSet))),
]
```

## Advanced Configuration

### Using Celery Backend
```python
from celery import Celery
from a2a_drf.backend.celery import CeleryTaskBackend

celery_app = Celery('tasks')
celery_app.config_from_object({
    'broker_url': 'redis://localhost:6379/0',
    'result_backend': 'redis://localhost:6379/0',
})

MyAgentViewSet = create_a2a_viewset(
    agent_card=my_agent_card,
    agent_executor=MyAgentExecutor,
    backend=CeleryTaskBackend(celery_app),
)
```

### Using Redis Streams for Events
```python
import redis
from a2a_drf.queue.redis_streams import RedisEventQueue

redis_client = redis.Redis()

MyAgentViewSet = create_a2a_viewset(
    agent_card=my_agent_card,
    agent_executor=MyAgentExecutor,
    queue=RedisEventQueue(redis_client),
)
```

### Adding Authentication
```python
from rest_framework_simplejwt.authentication import JWTAuthentication
from a2a_drf.throttling import A2ARateThrottle

MyAgentViewSet = create_a2a_viewset(
    agent_card=my_agent_card,
    agent_executor=MyAgentExecutor,
    authentication_classes=[JWTAuthentication],
    throttle_classes=[A2ARateThrottle],
)
```

## Testing

Run the tests:
```bash
cd examples/demo
python manage.py test
```

## Learn More

- [A2A Protocol](https://github.com/google/A2A)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [A2A-DRF Documentation](../../README.md)
