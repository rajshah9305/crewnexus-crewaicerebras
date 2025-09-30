# 🚀 CrewNexus - Multi-Agent Orchestration Platform

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Node.js 18+](https://img.shields.io/badge/node.js-18+-green.svg)](https://nodejs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-teal.svg)](https://fastapi.tiangolo.com/)
[![Next.js 14](https://img.shields.io/badge/Next.js-14-black.svg)](https://nextjs.org/)

## 🌟 Overview

**CrewNexus** is a sophisticated, production-ready multi-agent orchestration platform that seamlessly integrates **CrewAI's** powerful agent coordination capabilities with **Cerebras AI's** lightning-fast inference models. Built with enterprise-grade architecture, it enables users to create, manage, and monitor complex AI agent workflows through an intuitive visual interface.

### ✨ Key Features

- **🧠 Cerebras AI Integration** - Lightning-fast inference with industry-leading AI models
- **🤖 Multi-Agent Orchestration** - Coordinate teams of specialized AI agents
- **📊 Real-Time Monitoring** - Live visualization and performance analytics
- **🎨 Visual Workflow Designer** - Drag-and-drop workflow creation
- **🔐 Enterprise Security** - Authentication, authorization, and API key management
- **📈 Comprehensive Monitoring** - Prometheus metrics and Grafana dashboards
- **🚀 Production Ready** - Docker containerization with horizontal scaling
- **⚡ High Performance** - Async/await patterns with WebSocket real-time updates

## 🛠️ Technology Stack

### Backend
- **FastAPI** - High-performance Python web framework
- **CrewAI** - Multi-agent orchestration framework
- **Cerebras Cloud SDK** - AI model integration
- **PostgreSQL** - Primary database
- **Redis** - Caching and session management
- **SQLAlchemy** - ORM and database management
- **Alembic** - Database migrations
- **Prometheus** - Metrics collection
- **Grafana** - Monitoring dashboards

### Frontend
- **Next.js 14** - React framework with App Router
- **React Flow** - Visual workflow designer
- **Framer Motion** - Animation library
- **Tailwind CSS** - Utility-first CSS framework
- **React Query** - Data fetching and caching
- **Zustand** - State management
- **Recharts** - Data visualization
- **TypeScript** - Type-safe development

### Infrastructure
- **Docker** - Containerization
- **Docker Compose** - Multi-container orchestration
- **NGINX** - Reverse proxy and load balancing
- **Prometheus** - Metrics collection
- **Grafana** - Monitoring dashboards

## 🚀 Quick Start

### Prerequisites

- **Docker** and **Docker Compose**
- **Python 3.11+** (for local development)
- **Node.js 18+** (for local development)
- **PostgreSQL 15+**
- **Redis 7+**

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/crewnexus.git
   cd crewnexus
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

3. **Start with Docker Compose (Recommended)**
   ```bash
   make docker-up
   ```

4. **Or start manually**
   ```bash
   make setup
   make dev
   ```

### Access Points

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Grafana Dashboard**: http://localhost:3001 (admin/admin)
- **Prometheus**: http://localhost:9090

## 📖 Usage Guide

### Creating Your First Agent

1. **Navigate to the Agents page**
2. **Click "Create Agent"**
3. **Configure your agent**:
   - Name: "Research Expert"
   - Role: Researcher
   - Goal: "Conduct thorough research and analysis"
   - Tools: web_search, data_analyzer
4. **Save and test execution**

### Building a Workflow

1. **Go to Workflows page**
2. **Create new workflow**
3. **Design your workflow**:
   - Add agents to crew
   - Configure execution order
   - Set up triggers and conditions
4. **Execute and monitor**

### API Usage

```python
import requests

# Create an agent
agent_data = {
    "name": "My Research Agent",
    "role": "researcher",
    "goal": "Research and analyze data",
    "tools": ["web_search", "data_analyzer"]
}

response = requests.post(
    "http://localhost:8000/api/agents/",
    json=agent_data,
    headers={"Authorization": "Bearer YOUR_TOKEN"}
)

# Execute agent
execution_data = {
    "task": "Research latest AI trends",
    "context": {"domain": "technology"}
}

response = requests.post(
    f"http://localhost:8000/api/agents/{agent_id}/execute",
    json=execution_data,
    headers={"Authorization": "Bearer YOUR_TOKEN"}
)
```

## 🏗️ Architecture

### System Architecture
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend      │    │   NGINX         │    │   Backend API   │
│   (Next.js)     │◄──►│   (Proxy)       │◄──►│   (FastAPI)     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                       │
                       ┌─────────────────┐            │
                       │   PostgreSQL    │◄───────────┤
                       │   (Database)    │            │
                       └─────────────────┘            │
                                                       │
                       ┌─────────────────┐            │
                       │     Redis       │◄───────────┤
                       │   (Cache/Queue) │            │
                       └─────────────────┘            │
                                                       │
                       ┌─────────────────┐            │
                       │   Cerebras AI   │◄───────────┘
                       │     (LLM)       │
                       └─────────────────┘
```

### Data Flow
1. **User Request** → Frontend (Next.js)
2. **API Call** → NGINX → FastAPI Backend
3. **Authentication** → JWT Token Validation
4. **Business Logic** → CrewAI + Cerebras Integration
5. **Data Storage** → PostgreSQL + Redis Cache
6. **Real-time Updates** → WebSocket Connections

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `ENVIRONMENT` | Application environment | `development` |
| `DEBUG` | Enable debug mode | `true` |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://...` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379` |
| `CEREBRAS_API_KEY` | Cerebras AI API key | Required |
| `SECRET_KEY` | JWT secret key | Generate secure key |

### Database Configuration

```bash
# Run migrations
make migrate

# Create new migration
make migrate-create message="add new table"

# Seed database
make seed

# Reset database
make reset-db
```

## 🧪 Testing

### Running Tests

```bash
# Run all tests
make test

# Run backend tests only
cd backend && pytest

# Run frontend tests only
cd frontend && npm test

# Run with coverage
pytest --cov=app tests/
```

### Load Testing

```bash
# Start load testing
make load-test

# Access Locust UI at http://localhost:8089
```

## 📊 Monitoring

### Metrics and Monitoring

- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3001
- **Application Metrics**: `/metrics` endpoint

### Key Metrics

- **System Health**: CPU, Memory, Disk usage
- **Application Performance**: Response times, Error rates
- **AI Model Usage**: Token consumption, API calls
- **Workflow Execution**: Success rates, Duration

### Alerting

Configure alerts in Grafana for:
- High error rates
- Slow response times
- System resource thresholds
- AI API quota limits

## 🔐 Security

### Authentication
- JWT-based authentication
- API key support
- Role-based access control
- Session management

### Security Best Practices
- Input validation and sanitization
- SQL injection prevention
- XSS protection
- Rate limiting
- CORS configuration

### API Security
```bash
# Generate API key
curl -X POST http://localhost:8000/api/auth/api-keys \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"key_name": "my-api-key"}'
```

## 🚀 Deployment

### Docker Deployment

```bash
# Production build
make build

# Start production services
make docker-up

# Deploy to staging
make deploy-staging

# Deploy to production
make deploy-production
```

### Cloud Deployment

#### AWS ECS
```bash
# Configure AWS CLI
aws configure

# Deploy to ECS
aws ecs update-service --cluster crewnexus --service backend --force-new-deployment
```

#### Kubernetes
```bash
# Apply Kubernetes manifests
kubectl apply -f k8s/

# Check deployment status
kubectl get pods -l app=crewnexus
```

## 📈 Performance Optimization

### Backend Optimization
- **Async/Await**: Non-blocking operations
- **Connection Pooling**: Database and Redis
- **Caching**: Redis for frequently accessed data
- **Query Optimization**: Efficient SQL queries

### Frontend Optimization
- **Code Splitting**: Lazy loading components
- **Image Optimization**: Next.js Image component
- **Caching**: React Query for data fetching
- **Bundle Analysis**: Webpack bundle analyzer

### Scaling Strategies
- **Horizontal Scaling**: Multiple container instances
- **Load Balancing**: NGINX reverse proxy
- **Database Sharding**: Partition large datasets
- **CDN**: Static asset delivery

## 🛠️ Development

### Code Style
- **Backend**: Black formatter, isort, mypy
- **Frontend**: ESLint, Prettier, TypeScript

### Git Hooks
```bash
# Install pre-commit hooks
pre-commit install

# Run hooks manually
pre-commit run --all-files
```

### Development Workflow
1. **Create feature branch**: `git checkout -b feature/new-feature`
2. **Make changes and test**: `make test`
3. **Commit changes**: `git commit -m "Add new feature"`
4. **Push and create PR**: `git push origin feature/new-feature`

## 📚 API Documentation

### Authentication Endpoints
- `POST /api/auth/register` - User registration
- `POST /api/auth/login` - User login
- `POST /api/auth/logout` - User logout
- `GET /api/auth/me` - Get current user

### Agent Endpoints
- `GET /api/agents/` - List agents
- `POST /api/agents/` - Create agent
- `GET /api/agents/{id}` - Get agent
- `PUT /api/agents/{id}` - Update agent
- `DELETE /api/agents/{id}` - Delete agent
- `POST /api/agents/{id}/execute` - Execute agent

### Workflow Endpoints
- `GET /api/workflows/` - List workflows
- `POST /api/workflows/` - Create workflow
- `GET /api/workflows/{id}` - Get workflow
- `PUT /api/workflows/{id}` - Update workflow
- `POST /api/workflows/{id}/execute` - Execute workflow

### Monitoring Endpoints
- `GET /api/monitoring/dashboard` - Dashboard metrics
- `GET /api/monitoring/health` - System health
- `GET /api/monitoring/metrics` - Performance metrics

## 🤝 Contributing

### Contributing Guidelines
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Run tests and linting
6. Submit a pull request

### Code of Conduct
Please read our [Code of Conduct](CODE_OF_CONDUCT.md) before contributing.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

### Getting Help
- **Documentation**: Check the `/docs` endpoint
- **Issues**: Create GitHub issue
- **Discussions**: GitHub Discussions
- **Email**: support@crewnexus.ai

### Troubleshooting

#### Common Issues

**Database Connection Failed**
```bash
# Check database status
make docker-shell-postgres
# Test connection
\c crewnexus
```

**Redis Connection Failed**
```bash
# Check Redis status
make docker-shell-redis
# Test connection
ping
```

**Cerebras API Issues**
```bash
# Check API key
export CEREBRAS_API_KEY=your-key-here
# Test connection
curl -H "Authorization: Bearer $CEREBRAS_API_KEY" https://api.cerebras.ai/v1/models
```

## 🙏 Acknowledgments

- **CrewAI Team** - For the amazing multi-agent framework
- **Cerebras Systems** - For the lightning-fast AI inference
- **FastAPI Community** - For the excellent web framework
- **Next.js Team** - For the React framework
- **Contributors** - Thank you to all contributors!

## 📈 Roadmap

### Q1 2025
- [ ] Advanced workflow templates
- [ ] Multi-tenant support
- [ ] Advanced analytics dashboard
- [ ] Mobile application

### Q2 2025
- [ ] Enterprise SSO integration
- [ ] Advanced security features
- [ ] Performance optimization
- [ ] Internationalization

### Q3 2025
- [ ] Machine learning model management
- [ ] Advanced workflow orchestration
- [ ] Enterprise integrations
- [ ] Cloud-native deployment

---

<div align="center">
  <p>Built with ❤️ by the CrewNexus Team</p>
  <p>
    <a href="https://github.com/yourusername/crewnexus">⭐ Star this repo</a> •
    <a href="https://github.com/yourusername/crewnexus/issues">🐛 Report bug</a> •
    <a href="https://github.com/yourusername/crewnexus/discussions">💬 Discuss</a>
  </p>
</div>