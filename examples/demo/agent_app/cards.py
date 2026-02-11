"""Agent card definitions."""

from typing import Any, Dict, List


class AgentCard:
    """Simple agent card representation."""

    def __init__(
        self,
        name: str,
        description: str,
        url: str,
        version: str,
        skills: List[Dict[str, Any]],
        capabilities: Dict[str, bool] = None,
    ):
        self.name = name
        self.description = description
        self.url = url
        self.version = version
        self.skills = skills
        self.capabilities = capabilities or {
            "streaming": True,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        }

    def model_dump(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "description": self.description,
            "url": self.url,
            "version": self.version,
            "capabilities": self.capabilities,
            "skills": self.skills,
            "defaultInputModes": ["text"],
            "defaultOutputModes": ["text"],
        }


# Travel Agent Card
travel_agent_card = AgentCard(
    name="Travel Assistant",
    description="An AI assistant that helps with travel planning and recommendations",
    url="http://localhost:8000/api/agents/travel/",
    version="1.0.0",
    skills=[
        {
            "id": "recommend_destinations",
            "name": "Recommend Destinations",
            "description": "Suggests travel destinations based on preferences",
            "tags": ["travel", "recommendations"],
            "examples": [
                "Recommend beach destinations",
                "Where should I go for food?",
                "Best cities to visit in Europe",
            ],
        },
        {
            "id": "travel_tips",
            "name": "Travel Tips",
            "description": "Provides travel advice and tips",
            "tags": ["travel", "tips"],
            "examples": [
                "What should I pack for Japan?",
                "Best time to visit Bali",
            ],
        },
    ],
)


# Code Assistant Card
code_assistant_card = AgentCard(
    name="Code Assistant",
    description="An AI assistant that helps with coding tasks and debugging",
    url="http://localhost:8000/api/agents/code/",
    version="1.0.0",
    skills=[
        {
            "id": "debug_code",
            "name": "Debug Code",
            "description": "Helps debug errors and issues in code",
            "tags": ["coding", "debugging", "error"],
            "examples": [
                "Fix this Python error",
                "Why is my code failing?",
                "Debug this JavaScript issue",
            ],
        },
        {
            "id": "refactor_code",
            "name": "Refactor Code",
            "description": "Suggests code improvements and refactoring",
            "tags": ["coding", "refactoring", "best-practices"],
            "examples": [
                "Refactor this function",
                "Make this code cleaner",
                "Apply best practices",
            ],
        },
        {
            "id": "code_review",
            "name": "Code Review",
            "description": "Reviews code for issues and improvements",
            "tags": ["coding", "review", "quality"],
            "examples": [
                "Review this code",
                "Is this good Python?",
                "What can be improved?",
            ],
        },
    ],
)


# Long Running Task Card
long_running_card = AgentCard(
    name="Long Running Tasks",
    description="Demonstrates progress reporting and task management",
    url="http://localhost:8000/api/agents/long-running/",
    version="1.0.0",
    capabilities={
        "streaming": True,
        "pushNotifications": False,
        "stateTransitionHistory": True,
    },
    skills=[
        {
            "id": "process_data",
            "name": "Process Data",
            "description": "Long-running data processing with progress updates",
            "tags": ["processing", "batch", "analytics"],
            "examples": [
                "Process this dataset",
                "Run analysis",
                "Generate report",
            ],
        },
    ],
)
