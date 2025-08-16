# LinkedIn Agent - Production Deployment Guide

This guide walks you through deploying the LinkedIn Agent to production using Docker and best practices.

## 🚀 Quick Start

For a quick deployment with Docker Compose:

```bash
git clone <your-repo>
cd linkedin_agent
chmod +x deploy.sh
./deploy.sh
```

## 📋 Prerequisites

### Required Software
- Docker & Docker Compose
- Git
- Text editor for configuration

### Required Accounts & API Keys
- Google Cloud Account (for Gemini API)
- NewsAPI Account (optional)
- Domain name and SSL certificate (for production)

## 🔧 Configuration

### 1. Environment Setup

Copy the environment template:
```bash
cp .env.production .env
```

Edit `.env` with your actual values:

```bash
# CRITICAL - Change these in production
SECRET_KEY=your-super-secret-key-minimum-32-characters
JWT_SECRET=your-jwt-secret-different-from-secret-key

# API Keys
GOOGLE_API_KEY=your-google-gemini-api-key
NEWS_API_KEY=your-newsapi-key

# Domain configuration
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com

# Database (for production, use PostgreSQL)
DATABASE_URL=postgresql://user:password@db:5432/linkedin_agent
```

### 2. Security Configuration

#### Strong Secrets
Generate strong secrets:
```bash
# Generate SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# Generate JWT_SECRET  
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

#### SSL/TLS Setup
For production, configure SSL:
1. Obtain SSL certificates (Let's Encrypt recommended)
2. Update nginx configuration
3. Configure domain DNS

## 🐋 Docker Deployment

### Standard Deployment

Deploy all services:
```bash
docker-compose up -d
```

### With Monitoring

Deploy with Prometheus and Grafana:
```bash
docker-compose --profile monitoring up -d
```

## 🔍 Monitoring & Health Checks

### Health Endpoints
- **Basic Health**: `GET /health`
- **Detailed Health**: `GET /health/detailed`
- **Metrics**: `GET /metrics`

### Service URLs
- **Frontend**: http://localhost:8080
- **Backend API**: http://localhost:5000
- **Database**: postgresql://localhost:5432
- **Prometheus**: http://localhost:9090 (if monitoring enabled)
- **Grafana**: http://localhost:3000 (admin/admin)

## 📊 Database Management

### Initial Setup
Tables are created automatically on first run.

### Backup
```bash
# Backup database
docker-compose exec db pg_dump -U linkedin_agent linkedin_agent > backup.sql

# Restore database
docker-compose exec -T db psql -U linkedin_agent linkedin_agent < backup.sql
```

### Migrations
```bash
# Run migrations (future feature)
docker-compose exec app python migrate.py
```

## 📈 Scaling

### Horizontal Scaling
Scale the application:
```bash
docker-compose up -d --scale app=3
```

### Resource Limits
Update `docker-compose.yml` with resource limits:
```yaml
services:
  app:
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M
        reservations:
          cpus: '0.25'
          memory: 256M
```

## 🔒 Security Best Practices

### Application Security
- [ ] Use strong, unique secrets
- [ ] Enable HTTPS in production
- [ ] Configure firewall rules
- [ ] Regular security updates
- [ ] Monitor logs for suspicious activity

### Network Security
- [ ] Use private networks for services
- [ ] Restrict database access
- [ ] Configure rate limiting
- [ ] Enable CORS only for trusted domains

### Data Security
- [ ] Regular database backups
- [ ] Encrypt sensitive data
- [ ] Implement data retention policies
- [ ] Monitor data access

## 🚨 Troubleshooting

### Common Issues

#### Services Won't Start
```bash
# Check logs
docker-compose logs app
docker-compose logs db

# Check service status
docker-compose ps
```

#### Database Connection Issues
```bash
# Test database connection
docker-compose exec db psql -U linkedin_agent -d linkedin_agent -c "SELECT 1;"

# Reset database
docker-compose down -v
docker-compose up -d
```

#### API Authentication Issues
- Verify JWT_SECRET is set correctly
- Check token expiration
- Ensure CORS_ORIGINS includes your frontend domain

### Performance Issues

#### High Memory Usage
- Reduce worker processes in gunicorn
- Implement caching with Redis
- Optimize database queries

#### Slow Response Times
- Enable database connection pooling
- Add caching layer
- Scale horizontally

## 📝 Maintenance

### Regular Tasks

#### Weekly
- [ ] Review application logs
- [ ] Check system resource usage
- [ ] Verify backup integrity

#### Monthly  
- [ ] Update dependencies
- [ ] Review security settings
- [ ] Analyze performance metrics

#### Quarterly
- [ ] Security audit
- [ ] Performance optimization
- [ ] Documentation updates

### Log Management

```bash
# View recent logs
docker-compose logs --tail=100 app

# Follow logs in real-time
docker-compose logs -f app

# Export logs
docker-compose logs app > app-logs.txt
```

### Updates

```bash
# Update application
git pull origin main
docker-compose build
docker-compose up -d

# Update specific service
docker-compose build app
docker-compose up -d app
```

## 🌐 Production Deployment Options

### Option 1: VPS/Cloud Server
- DigitalOcean Droplet
- AWS EC2
- Google Cloud VM
- Azure Virtual Machine

### Option 2: Container Platforms
- AWS ECS/Fargate
- Google Cloud Run
- Azure Container Instances
- Heroku

### Option 3: Kubernetes
- Use provided Kubernetes manifests
- Configure ingress for SSL
- Set up persistent volumes

## 📞 Support

### Getting Help
1. Check this documentation
2. Review application logs
3. Check GitHub issues
4. Contact support team

### Reporting Issues
Include:
- Environment details
- Error messages
- Steps to reproduce
- Log excerpts

## 🔐 API Documentation

### Authentication
All API endpoints (except `/health` and `/auth/login`) require authentication.

Include JWT token in requests:
```
Authorization: Bearer <your-jwt-token>
```

### Key Endpoints
- `POST /api/auth/login` - User authentication
- `POST /api/generate` - Generate content
- `POST /api/posts` - Create post
- `GET /api/analytics` - Get analytics

### Rate Limits
- Login: 10 requests/minute
- Content generation: 20 requests/hour
- A/B testing: 10 requests/hour
- General API: 100 requests/hour

---

## 🎯 Production Checklist

Before going live:

### Configuration
- [ ] Strong secrets configured
- [ ] API keys set
- [ ] CORS origins configured
- [ ] Database URL updated
- [ ] SSL certificates installed

### Security
- [ ] HTTPS enabled
- [ ] Firewall configured
- [ ] Rate limiting enabled
- [ ] Security headers configured
- [ ] Regular backup schedule

### Monitoring
- [ ] Health checks configured
- [ ] Log aggregation setup
- [ ] Monitoring dashboards
- [ ] Alert notifications
- [ ] Performance metrics

### Documentation
- [ ] Environment documented
- [ ] Runbook created
- [ ] Emergency contacts
- [ ] Backup procedures
- [ ] Recovery procedures

---

**🎉 Congratulations!** Your LinkedIn Agent is now production-ready!
