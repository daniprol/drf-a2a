"""Agent executor implementations."""

import asyncio
from typing import Any, Dict, AsyncIterator


class TravelAgentExecutor:
    """Example travel agent executor.

    Demonstrates a simple agent that provides travel recommendations.
    """

    async def execute(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Execute travel query."""
        # Extract text from message parts
        text_parts = [
            part.get("text", "") for part in message.get("parts", []) if part.get("type") == "text"
        ]
        query = " ".join(text_parts)

        # Simulate processing
        await asyncio.sleep(0.5)

        # Generate travel recommendations
        destinations = {
            "beach": ["Maldives", "Bora Bora", "Santorini"],
            "mountain": ["Swiss Alps", "Rocky Mountains", "Himalayas"],
            "city": ["Tokyo", "Paris", "New York"],
            "food": ["Italy", "Thailand", "Mexico"],
        }

        recommendations = []
        query_lower = query.lower()

        for keyword, places in destinations.items():
            if keyword in query_lower:
                recommendations.extend(places)

        if not recommendations:
            recommendations = ["Paris", "Tokyo", "New York", "Barcelona"]

        return {
            "recommendations": recommendations,
            "query": query,
            "message": f"Based on your interests, I recommend: {', '.join(recommendations[:3])}",
        }

    async def execute_streaming(self, message: Dict[str, Any]) -> AsyncIterator[Dict[str, Any]]:
        """Execute with streaming updates."""
        # Yield initial status
        yield {"type": "status", "state": "working", "message": "Analyzing your preferences..."}

        await asyncio.sleep(0.5)

        yield {
            "type": "status",
            "state": "working",
            "message": "Searching destinations...",
            "progress": 50,
        }

        await asyncio.sleep(0.5)

        # Get result
        result = await self.execute(message)

        yield {"type": "artifact", "name": "recommendations", "content": result}
        yield {"type": "status", "state": "completed", "progress": 100}

    async def cancel(self) -> None:
        """Cancel execution."""
        pass


class CodeAssistantExecutor:
    """Example code assistant executor.

    Demonstrates a coding helper agent.
    """

    async def execute(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Execute code-related query."""
        text_parts = [
            part.get("text", "") for part in message.get("parts", []) if part.get("type") == "text"
        ]
        query = " ".join(text_parts)

        await asyncio.sleep(0.3)

        # Simple code analysis
        if "error" in query.lower():
            return {
                "analysis": "error_help",
                "suggestions": [
                    "Check for syntax errors",
                    "Verify variable names",
                    "Review import statements",
                ],
                "message": "I can help you debug that error. Let's check the common causes.",
            }
        elif "refactor" in query.lower():
            return {
                "analysis": "refactoring",
                "suggestions": [
                    "Extract methods for repeated code",
                    "Use list comprehensions",
                    "Apply design patterns",
                ],
                "message": "Here are some refactoring suggestions for cleaner code.",
            }
        else:
            return {
                "analysis": "general",
                "suggestions": ["Write unit tests", "Add documentation", "Follow PEP 8 guidelines"],
                "message": "Here are some general coding best practices.",
            }

    async def cancel(self) -> None:
        """Cancel execution."""
        pass


class LongRunningExecutor:
    """Example long-running task executor.

    Demonstrates progress reporting and cancellation.
    """

    def __init__(self):
        self._cancelled = False

    async def execute(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Execute long-running task with progress."""
        text_parts = [
            part.get("text", "") for part in message.get("parts", []) if part.get("type") == "text"
        ]
        query = " ".join(text_parts)

        # Simulate long-running work
        total_steps = 10
        for i in range(total_steps):
            if self._cancelled:
                return {"status": "cancelled", "completed_steps": i}

            await asyncio.sleep(0.5)  # Simulate work

        return {
            "status": "completed",
            "query": query,
            "result": "Long-running task completed successfully",
            "steps": total_steps,
        }

    async def execute_streaming(self, message: Dict[str, Any]) -> AsyncIterator[Dict[str, Any]]:
        """Execute with streaming progress updates."""
        text_parts = [
            part.get("text", "") for part in message.get("parts", []) if part.get("type") == "text"
        ]
        query = " ".join(text_parts)

        total_steps = 10
        for i in range(total_steps):
            if self._cancelled:
                yield {"type": "status", "state": "canceled", "progress": (i / total_steps) * 100}
                return

            progress = ((i + 1) / total_steps) * 100
            yield {
                "type": "status",
                "state": "working",
                "progress": progress,
                "message": f"Processing step {i + 1} of {total_steps}",
            }

            await asyncio.sleep(0.5)

        yield {
            "type": "artifact",
            "name": "result",
            "content": {
                "status": "completed",
                "query": query,
                "result": "Long-running task completed successfully",
            },
        }
        yield {"type": "status", "state": "completed", "progress": 100}

    async def cancel(self) -> None:
        """Cancel execution."""
        self._cancelled = True
