# CogniScope Deployment Guide

## Prerequisites

Before deploying CogniScope, ensure you have:

- **Docker** (v20.10+) and **Docker Compose** (v2.0+)
- At least 8GB RAM (16GB recommended for production)
- 50GB disk space minimum
- Google Gemini API key

## Quick Start (Development)

### 1. Clone and Setup

```bash
cd cogniScope

# Copy and configure environment
cp .env.example .env

# Edit .env with your settings
# IMPORTANT: Set these variables:
# - GEMINI_API_KEY=your_key_here
# - SECRET_KEY=your_secure_secret_key
# - Update all passwords
```

### 2. Start Services

```bash
# Build and start all services
docker-compose up --build

# Or run in background
docker-compose up -d --build
```

### 3. Initialize Database

```bash
# Wait for services to be healthy, then:
docker-compose exec backend python scripts/create_admin.py
```

### 4. Access Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Admin Credentials**:
  - Username: `admin`
  - Password: `admin123` (change immediately!)

## Production Deployment

### AWS EC2 Deployment

#### 1. Launch EC2 Instance

```bash
# Recommended: t3.large or larger
# OS: Ubuntu 22.04 LTS
# Storage: 100GB SSD
# Security Groups: Open ports 80, 443, 22
```

#### 2. Install Docker

```bash
# SSH into instance
ssh -i your-key.pem ubuntu@your-instance-ip

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker ubuntu

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

#### 3. Deploy Application

```bash
# Clone repository
git clone <your-repo-url>
cd cogniScope

# Setup environment
cp .env.example .env
nano .env  # Edit configuration

# Deploy
docker-compose -f docker-compose.yml up -d --build

# Initialize database
docker-compose exec backend python scripts/create_admin.py
```

#### 4. Setup SSL (Let's Encrypt)

```bash
# Install Certbot
sudo apt update
sudo apt install certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot --nginx -d yourdomain.com

# Auto-renewal
sudo systemctl enable certbot.timer
```

### Azure Deployment

#### Using Azure Container Instances

```bash
# Login to Azure
az login

# Create resource group
az group create --name cogniscope-rg --location eastus

# Create container registry
az acr create --resource-group cogniscope-rg --name cogniscopecr --sku Basic

# Build and push images
az acr build --registry cogniscopecr --image cogniscope-backend:latest ./backend
az acr build --registry cogniscopecr --image cogniscope-frontend:latest ./frontend

# Deploy with Container Instances
az container create \
  --resource-group cogniscope-rg \
  --name cogniscope-app \
  --image cogniscopecr.azurecr.io/cogniscope-backend:latest \
  --dns-name-label cogniscope \
  --ports 8000
```

### Docker Swarm (Multi-Node)

```bash
# Initialize swarm
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.yml cogniscope

# Scale services
docker service scale cogniscope_backend=3
docker service scale cogniscope_celery_worker=5
```

## Kubernetes Deployment

### Using kubectl

```bash
# Create namespace
kubectl create namespace cogniscope

# Create secrets
kubectl create secret generic cogniscope-secrets \
  --from-literal=SECRET_KEY=your_secret_key \
  --from-literal=GEMINI_API_KEY=your_gemini_key \
  -n cogniscope

# Apply configurations
kubectl apply -f k8s/ -n cogniscope

# Expose service
kubectl expose deployment cogniscope-backend \
  --type=LoadBalancer \
  --name=cogniscope-service \
  -n cogniscope
```

## Environment Variables

### Required Variables

```bash
# Application
APP_ENV=production
DEBUG=false

# Database
POSTGRES_PASSWORD=strong_password_here
DATABASE_URL=postgresql://user:pass@host:5432/db

# Redis
REDIS_PASSWORD=strong_redis_password

# Security
SECRET_KEY=generate_a_secure_random_key_here

# AI/ML
GEMINI_API_KEY=your_gemini_api_key
LLM_MODEL=gemini-1.5-pro

# Domain
CORS_ORIGINS=https://yourdomain.com
```

### Generate Secure Keys

```bash
# Generate SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Generate passwords
openssl rand -base64 32
```

## Database Management

### Backup

```bash
# Backup PostgreSQL
docker-compose exec postgres pg_dump -U cogniscope_user cogniscope_db > backup.sql

# Backup ChromaDB
docker-compose exec backend tar -czf /tmp/chroma_backup.tar.gz /chroma_data
docker cp cogniscope_backend:/tmp/chroma_backup.tar.gz ./chroma_backup.tar.gz
```

### Restore

```bash
# Restore PostgreSQL
cat backup.sql | docker-compose exec -T postgres psql -U cogniscope_user cogniscope_db

# Restore ChromaDB
docker cp ./chroma_backup.tar.gz cogniscope_backend:/tmp/
docker-compose exec backend tar -xzf /tmp/chroma_backup.tar.gz -C /
```

### Migrations

```bash
# Create migration
docker-compose exec backend alembic revision --autogenerate -m "description"

# Apply migrations
docker-compose exec backend alembic upgrade head

# Rollback
docker-compose exec backend alembic downgrade -1
```

## Monitoring

### Health Checks

```bash
# Backend health
curl http://localhost:8000/health

# Database connection
docker-compose exec postgres pg_isready

# Redis connection
docker-compose exec redis redis-cli ping
```

### Logs

```bash
# View all logs
docker-compose logs -f

# View specific service
docker-compose logs -f backend

# Last 100 lines
docker-compose logs --tail=100 backend
```

### Performance Monitoring

```bash
# Container stats
docker stats

# Disk usage
docker system df

# Clean up unused resources
docker system prune -a
```

## Scaling

### Horizontal Scaling

```bash
# Scale backend workers
docker-compose up -d --scale backend=3 --scale celery_worker=5

# Load balancer configuration
# Update nginx.conf with upstream servers
```

### Vertical Scaling

```bash
# Edit docker-compose.yml
services:
  backend:
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 4G
```

## Troubleshooting

### Common Issues

**Backend won't start:**

```bash
# Check logs
docker-compose logs backend

# Verify environment variables
docker-compose config

# Restart service
docker-compose restart backend
```

**Database connection errors:**

```bash
# Check PostgreSQL logs
docker-compose logs postgres

# Verify network
docker-compose exec backend ping postgres

# Reset database
docker-compose down -v
docker-compose up -d
```

**ChromaDB issues:**

```bash
# Check ChromaDB logs
docker-compose logs chromadb

# Clear and reinitialize
docker-compose exec chromadb rm -rf /chroma/chroma/*
# Re-process documents
```

## Security Hardening

### Production Checklist

- [ ] Change all default passwords
- [ ] Generate strong SECRET_KEY
- [ ] Enable HTTPS (SSL/TLS)
- [ ] Configure firewall rules
- [ ] Set up rate limiting
- [ ] Enable audit logging
- [ ] Regular security updates
- [ ] Backup automation
- [ ] Implement monitoring alerts

### Firewall Configuration

```bash
# UFW (Ubuntu)
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

## Maintenance

### Updates

```bash
# Pull latest images
docker-compose pull

# Restart with new images
docker-compose up -d

# Clean old images
docker image prune -a
```

### Regular Tasks

```bash
# Weekly: Database backup
# Daily: Log rotation
# Monthly: Security updates
# Quarterly: Performance review
```

## Support

For issues and support:

- Check logs: `docker-compose logs -f`
- Review documentation: `/docs`
- GitHub Issues: [Create Issue](https://github.com/yourusername/cogniscope/issues)

---

**Last Updated**: November 2025
