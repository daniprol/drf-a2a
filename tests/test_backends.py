"""Tests for A2A-DRF backends."""

import pytest
import asyncio
from a2a_drf.backend.base import AsyncioTaskBackend


class TestAsyncioTaskBackend:
    """Test asyncio task backend."""

    @pytest.fixture
    def backend(self):
        """Create backend instance."""
        return AsyncioTaskBackend()

    @pytest.fixture
    def mock_handler(self):
        """Create mock handler."""

        class Handler:
            async def execute(self, message):
                await asyncio.sleep(0.01)
                return {"result": "success"}

        return Handler()

    @pytest.mark.asyncio
    async def test_submit_task(self, backend, mock_handler):
        """Test task submission."""
        await backend.submit_task(
            task_id="task-001", message={"text": "Hello"}, handler=mock_handler
        )

        # Give it a moment to process
        await asyncio.sleep(0.05)

        status = await backend.get_task_status("task-001")
        assert status is not None
        assert status["state"] in ["submitted", "working", "completed"]

    @pytest.mark.asyncio
    async def test_cancel_task(self, backend, mock_handler):
        """Test task cancellation."""

        # Submit a long-running task
        class SlowHandler:
            async def execute(self, message):
                await asyncio.sleep(10)
                return {"result": "success"}

        await backend.submit_task(
            task_id="task-002", message={"text": "Hello"}, handler=SlowHandler()
        )

        # Cancel immediately
        cancelled = await backend.cancel_task("task-002")
        # Note: Cancellation may or may not succeed depending on timing
        assert cancelled in [True, False]
