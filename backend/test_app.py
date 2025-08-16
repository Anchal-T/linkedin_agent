"""
Basic tests for LinkedIn Agent
"""
import pytest
import json
from datetime import datetime
from flask import Flask
from unittest.mock import patch, MagicMock

from backend.app import create_app
from backend.models import create_tables, drop_tables, User, Post
from backend.config import config

@pytest.fixture
def app():
    """Create test app"""
    # Override config for testing
    config.testing = True
    config.database.url = "sqlite:///:memory:"
    
    app = create_app()
    
    with app.app_context():
        create_tables()
        yield app
        drop_tables()

@pytest.fixture
def client(app):
    """Create test client"""
    return app.test_client()

@pytest.fixture
def auth_headers(client):
    """Get authentication headers"""
    # Mock login to get token
    response = client.post('/api/auth/login', 
                          json={"email": "test@example.com", "name": "Test User"},
                          content_type='application/json')
    
    assert response.status_code == 200
    data = json.loads(response.data)
    token = data['token']
    
    return {"Authorization": f"Bearer {token}"}

class TestHealthChecks:
    """Test health check endpoints"""
    
    def test_health_check(self, client):
        """Test basic health check"""
        response = client.get('/health')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['status'] == 'healthy'
        assert 'timestamp' in data

    def test_detailed_health_check(self, client):
        """Test detailed health check"""
        response = client.get('/health/detailed')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'dependencies' in data
        assert 'database' in data['dependencies']

class TestAuthentication:
    """Test authentication endpoints"""
    
    def test_login_success(self, client):
        """Test successful login"""
        response = client.post('/api/auth/login',
                              json={"email": "test@example.com", "name": "Test User"},
                              content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'token' in data
        assert 'user' in data
        assert data['user']['email'] == "test@example.com"
    
    def test_login_validation(self, client):
        """Test login validation"""
        response = client.post('/api/auth/login',
                              json={"email": "invalid-email"},
                              content_type='application/json')
        
        assert response.status_code == 400

class TestContentGeneration:
    """Test content generation endpoints"""
    
    @patch('backend.services.LLMService.generate_content')
    def test_generate_content(self, mock_generate, client, auth_headers):
        """Test content generation"""
        mock_generate.return_value = "Test generated content"
        
        response = client.post('/api/generate',
                              json={
                                  "topic": "AI in marketing",
                                  "tone": "professional",
                                  "length": "short",
                                  "includeResearch": False
                              },
                              headers=auth_headers,
                              content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'content' in data
        assert 'hashtags' in data
        assert 'metadata' in data
    
    def test_generate_content_unauthorized(self, client):
        """Test content generation without auth"""
        response = client.post('/api/generate',
                              json={
                                  "topic": "AI in marketing",
                                  "tone": "professional", 
                                  "length": "short"
                              },
                              content_type='application/json')
        
        assert response.status_code == 401
    
    def test_generate_content_validation(self, client, auth_headers):
        """Test content generation validation"""
        response = client.post('/api/generate',
                              json={"topic": ""},  # Invalid topic
                              headers=auth_headers,
                              content_type='application/json')
        
        assert response.status_code == 400

class TestPostManagement:
    """Test post management endpoints"""
    
    def test_create_post(self, client, auth_headers):
        """Test post creation"""
        response = client.post('/api/posts',
                              json={
                                  "content": "Test post content",
                                  "hashtags": ["#test", "#linkedin"]
                              },
                              headers=auth_headers,
                              content_type='application/json')
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'postId' in data
        assert data['status'] == 'draft'
    
    def test_get_posts(self, client, auth_headers):
        """Test getting user posts"""
        # First create a post
        client.post('/api/posts',
                   json={"content": "Test post content"},
                   headers=auth_headers,
                   content_type='application/json')
        
        # Then get posts
        response = client.get('/api/posts', headers=auth_headers)
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'posts' in data
        assert len(data['posts']) > 0
    
    def test_update_post(self, client, auth_headers):
        """Test post update"""
        # Create a post first
        create_response = client.post('/api/posts',
                                     json={"content": "Original content"},
                                     headers=auth_headers,
                                     content_type='application/json')
        
        post_id = json.loads(create_response.data)['postId']
        
        # Update the post
        response = client.put(f'/api/posts/{post_id}',
                             json={"content": "Updated content"},
                             headers=auth_headers,
                             content_type='application/json')
        
        assert response.status_code == 200

class TestAnalytics:
    """Test analytics endpoints"""
    
    def test_get_analytics(self, client, auth_headers):
        """Test analytics retrieval"""
        response = client.get('/api/analytics', headers=auth_headers)
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'summary' in data
        assert 'posts' in data

class TestRateLimiting:
    """Test rate limiting"""
    
    @patch('backend.security.check_rate_limit')
    def test_rate_limit_exceeded(self, mock_rate_limit, client, auth_headers):
        """Test rate limit enforcement"""
        mock_rate_limit.return_value = False
        
        response = client.post('/api/generate',
                              json={
                                  "topic": "test",
                                  "tone": "professional",
                                  "length": "short"
                              },
                              headers=auth_headers,
                              content_type='application/json')
        
        assert response.status_code == 429

class TestSecurity:
    """Test security features"""
    
    def test_security_headers(self, client):
        """Test security headers are present"""
        response = client.get('/health')
        
        assert 'X-Content-Type-Options' in response.headers
        assert 'X-Frame-Options' in response.headers
        assert 'X-XSS-Protection' in response.headers
        assert 'Content-Security-Policy' in response.headers
    
    def test_cors_headers(self, client):
        """Test CORS headers"""
        response = client.options('/api/generate')
        
        assert 'Access-Control-Allow-Origin' in response.headers

if __name__ == '__main__':
    pytest.main([__file__])
