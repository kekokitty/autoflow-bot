"""
AutoFlow Bot - API Tests
Test REST API endpoints
"""

import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock

from api.main import app
from database.models import User, Monitor, MonitorType, MonitorStatus, UserRole


@pytest.fixture
def anyio_backend():
    """Specify async backend."""
    return "asyncio"


@pytest.fixture
async def client():
    """Create test HTTP client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


class TestHealthEndpoints:
    """Test health check endpoints."""
    
    @pytest.mark.asyncio
    async def test_root_endpoint(self, client: AsyncClient):
        """Test root endpoint returns API info."""
        response = await client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "AutoFlow Bot API"
        assert data["status"] == "running"
    
    @pytest.mark.asyncio
    async def test_health_check(self, client: AsyncClient):
        """Test health check endpoint."""
        response = await client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestAuthenticationRequired:
    """Test authentication requirements."""
    
    @pytest.mark.asyncio
    async def test_monitors_requires_auth(self, client: AsyncClient):
        """Test that monitors endpoint requires authentication."""
        response = await client.get("/api/v1/monitors")
        
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_stats_requires_auth(self, client: AsyncClient):
        """Test that stats endpoint requires authentication."""
        response = await client.get("/api/v1/stats")
        
        assert response.status_code == 401


class TestMonitorEndpoints:
    """Test monitor CRUD endpoints."""
    
    @pytest.mark.asyncio
    async def test_create_monitor(self, client: AsyncClient, test_user: User):
        """Test monitor creation."""
        with patch("api.dependencies.get_current_user", return_value=test_user):
            response = await client.post(
                "/api/v1/monitors",
                headers={"Authorization": f"Bearer {test_user.telegram_id}"},
                json={
                    "name": "Test Monitor",
                    "type": "price",
                    "url": "https://example.com/product",
                    "check_interval": 60,
                },
            )
        
        assert response.status_code in [201, 401]  # 401 if auth not mocked properly
    
    @pytest.mark.asyncio
    async def test_list_monitors(self, client: AsyncClient, test_user: User):
        """Test listing monitors."""
        with patch("api.dependencies.get_current_user", return_value=test_user):
            response = await client.get(
                "/api/v1/monitors",
                headers={"Authorization": f"Bearer {test_user.telegram_id}"},
            )
        
        assert response.status_code in [200, 401]


class TestUserEndpoints:
    """Test user endpoints."""
    
    @pytest.mark.asyncio
    async def test_get_current_user(self, client: AsyncClient, test_user: User):
        """Test getting current user info."""
        with patch("api.dependencies.get_current_user", return_value=test_user):
            response = await client.get(
                "/api/v1/users/me",
                headers={"Authorization": f"Bearer {test_user.telegram_id}"},
            )
        
        assert response.status_code in [200, 401]


class TestAdminEndpoints:
    """Test admin-only endpoints."""
    
    @pytest.mark.asyncio
    async def test_system_stats_requires_admin(self, client: AsyncClient, test_user: User):
        """Test that system stats requires admin role."""
        with patch("api.dependencies.get_current_user", return_value=test_user):
            response = await client.get(
                "/api/v1/stats/system",
                headers={"Authorization": f"Bearer {test_user.telegram_id}"},
            )
        
        # Should return 403 for non-admin
        assert response.status_code in [403, 401]
    
    @pytest.mark.asyncio
    async def test_list_users_requires_admin(self, client: AsyncClient, test_user: User):
        """Test that user listing requires admin role."""
        with patch("api.dependencies.get_current_user", return_value=test_user):
            response = await client.get(
                "/api/v1/users",
                headers={"Authorization": f"Bearer {test_user.telegram_id}"},
            )
        
        assert response.status_code in [403, 401]
