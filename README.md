# CogniScope – AI Co-pilot for Literature Review

CogniScope is a production-ready, full-stack AI-powered literature review assistant that helps researchers analyze, synthesize, and generate insights from academic papers using advanced RAG (Retrieval-Augmented Generation) technology.

## 🚀 Features

### Core Capabilities

- **Intelligent Document Processing**: Upload PDFs, extract metadata, and automatically chunk documents for semantic search
- **AI-Powered Chat Interface**: Ask questions across multiple papers with citation-backed responses
- **Document Intelligence**: Auto-generated summaries, keyword extraction, concept mapping
- **Analytics Dashboard**: Trend analysis, bias detection, research gap identification
- **Literature Review Generator**: Automated report generation in multiple formats (PDF, DOCX, Markdown, LaTeX)
- **Collaboration Tools**: Multi-user projects, real-time presence, commenting system

### Technical Highlights

- **RAG Pipeline**: Sentence Transformers (all-mpnet-base-v2) + LLM (GPT-4/Claude)
- **Vector Database**: ChromaDB for semantic search
- **SQL Database**: PostgreSQL for structured data
- **Cache Layer**: Redis for performance optimization
- **Real-time Communication**: WebSocket support for chat
- **Authentication**: JWT-based with role-based access control
- **Scalable Architecture**: Microservice-based FastAPI backend

## 📋 Prerequisites

- **Docker** (v20.10+) and **Docker Compose** (v2.0+)
- **Node.js** (v18+) and **npm** (for local development)
- **Python** (v3.10+) (for local development)
- **Google Gemini API Key**

## 🛠️ Quick Start

### 1. Clone and Configure

```bash
# Navigate to project directory
cd cogniScope

# Copy environment template
cp .env.example .env

# Edit .env with your configuration
# IMPORTANT: Set GEMINI_API_KEY and update passwords
```

### 2. Launch with Docker

```bash
# Build and start all services
docker-compose up --build

# Or run in detached mode
docker-compose up -d
```

### 3. Access the Application

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **ChromaDB**: http://localhost:8001

### 4. Initialize Database

```bash
# Run database migrations
docker-compose exec backend alembic upgrade head

# Create initial admin user
docker-compose exec backend python scripts/create_admin.py
```

## 🏗️ Architecture

```
cogniScope/
├── backend/                    # FastAPI Backend
│   ├── app/
│   │   ├── main.py            # Application entry point
│   │   ├── api/               # API routes
│   │   │   ├── auth.py
│   │   │   ├── documents.py
│   │   │   ├── chat.py
│   │   │   ├── analytics.py
│   │   │   └── reports.py
│   │   ├── services/          # Business logic
│   │   │   ├── auth_service.py
│   │   │   ├── pdf_processor.py
│   │   │   ├── embedding_service.py
│   │   │   ├── rag_pipeline.py
│   │   │   ├── bias_detection.py
│   │   │   └── report_generator.py
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── database/          # Database configuration
│   │   ├── core/              # Configuration & security
│   │   └── workers/           # Celery tasks
│   ├── tests/                 # Backend tests
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/                   # React + TypeScript Frontend
│   ├── public/
│   ├── src/
│   │   ├── components/        # React components
│   │   │   ├── auth/
│   │   │   ├── documents/
│   │   │   ├── chat/
│   │   │   ├── analytics/
│   │   │   └── layout/
│   │   ├── features/          # Redux slices
│   │   ├── pages/             # Page components
│   │   ├── services/          # API services
│   │   ├── hooks/             # Custom hooks
│   │   ├── utils/             # Utilities
│   │   ├── types/             # TypeScript types
│   │   ├── App.tsx
│   │   └── index.tsx
│   ├── Dockerfile
│   ├── package.json
│   └── tsconfig.json
│
├── nginx/                      # Reverse proxy configuration
├── docker-compose.yml
├── .env.example
└── README.md
```

## 🔧 Development Setup

### Backend Development

```bash
cd backend

# Create virtual environment
python -m venv venv
.\venv\Scripts\activate  #for windows

# Install dependencies
pip install -r requirements.txt

# Run development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Development

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm start
```

## 📊 Database Schema

### Core Tables

- **users**: User accounts, roles, authentication
- **projects**: Research projects and workspaces
- **documents**: Uploaded papers and metadata
- **document_chunks**: Chunked text for RAG
- **conversations**: Chat history
- **messages**: Individual chat messages
- **comments**: Collaboration comments
- **citations**: Citation tracking
- **insights**: Extracted insights and analytics

## 🤖 AI Pipeline

### Document Processing Flow

1. **Upload** → PDF received via API
2. **Extraction** → Text, metadata, references extracted
3. **Chunking** → Document split into semantic chunks (500-1500 tokens)
4. **Embedding** → Chunks embedded using Sentence Transformers
5. **Storage** → Embeddings stored in ChromaDB, metadata in PostgreSQL

### RAG Query Flow

1. **User Query** → Question received via chat
2. **Embedding** → Query embedded using same model
3. **Retrieval** → Top-K similar chunks retrieved from ChromaDB
4. **Context Building** → Relevant chunks assembled with citations
5. **Generation** → LLM generates answer with context
6. **Response** → Citation-backed answer returned to user

## 🔐 Authentication & Authorization

### Roles

- **Viewer**: Read-only access to projects
- **Contributor**: Can upload documents, chat, generate reports
- **Admin**: Full access including user management

### API Authentication

All protected endpoints require JWT token in Authorization header:

```
Authorization: Bearer <your_jwt_token>
```

## 🌐 API Endpoints

### Authentication

- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login and get JWT token
- `POST /api/auth/refresh` - Refresh access token
- `POST /api/auth/logout` - Logout user

### Projects

- `GET /api/projects` - List user projects
- `POST /api/projects` - Create new project
- `GET /api/projects/{id}` - Get project details
- `PUT /api/projects/{id}` - Update project
- `DELETE /api/projects/{id}` - Delete project

### Documents

- `POST /api/documents/upload` - Upload PDF(s)
- `POST /api/documents/import` - Import via DOI/arXiv/PubMed
- `GET /api/documents` - List documents in project
- `GET /api/documents/{id}` - Get document details
- `DELETE /api/documents/{id}` - Delete document

### Chat (WebSocket)

- `WS /api/chat/ws/{project_id}` - Real-time chat connection

### Analytics

- `GET /api/analytics/concepts` - Get concept map data
- `GET /api/analytics/trends` - Get trend timeline
- `GET /api/analytics/bias` - Get bias detection results
- `GET /api/analytics/gaps` - Identify research gaps

### Reports

- `POST /api/reports/generate` - Generate literature review
- `GET /api/reports/{id}` - Download generated report

## 📦 Deployment

### Production Deployment (AWS/Azure)

1. **Set up infrastructure**:

   - EC2/VM instance (t3.large or larger recommended)
   - RDS PostgreSQL instance
   - ElastiCache Redis instance
   - S3/Blob Storage for document uploads
   - Load Balancer

2. **Configure environment**:

   ```bash
   # Copy production environment
   cp .env.example .env.production

   # Update with production values
   # - Use strong passwords
   # - Set production database URLs
   # - Configure SSL certificates
   ```

3. **Deploy with Docker**:

   ```bash
   # Build production images
   docker-compose -f docker-compose.prod.yml build

   # Start services
   docker-compose -f docker-compose.prod.yml up -d
   ```

4. **Set up SSL/TLS**:
   ```bash
   # Use Let's Encrypt with Certbot
   certbot --nginx -d yourdomain.com
   ```

### Scaling Considerations

- Use managed PostgreSQL (RDS/Azure Database)
- Redis cluster for high availability
- Multiple Celery workers for processing
- CDN for frontend assets
- Load balancer for backend instances

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest tests/ -v --cov=app

# Frontend tests
cd frontend
npm test

# E2E tests
npm run test:e2e
```

## 📈 Monitoring

### Health Checks

- Backend: `GET /health`
- Database: Automatic health checks in docker-compose
- Redis: Health check via ping
- ChromaDB: Heartbeat endpoint

### Logging

Logs are written to stdout and can be viewed with:

```bash
docker-compose logs -f [service_name]
```

## 🛡️ Security Best Practices

1. **Change default passwords** in `.env`
2. **Use strong SECRET_KEY** for JWT
3. **Enable HTTPS** in production
4. **Set up CORS** properly
5. **Regular security updates** for dependencies
6. **Implement rate limiting** on API endpoints
7. **Sanitize user inputs** to prevent injection attacks

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License.

## 🙏 Acknowledgments

- Sentence Transformers for embedding models
- ChromaDB for vector database
- FastAPI for backend framework
- React for frontend framework

## 📧 Support

For issues and questions:

- GitHub Issues: [Create an issue](https://github.com/yourusername/cogniscope/issues)
- Documentation: See `/docs` folder
- Email: support@cogniscope.ai

## 🗺️ Roadmap

- [ ] Support for more document formats (DOCX, HTML, XML)
- [ ] Integration with more reference managers (EndNote, RefWorks)
- [ ] Advanced citation network visualization
- [ ] Multi-language support
- [ ] Mobile app (iOS/Android)
- [ ] Advanced collaboration features (real-time editing)
- [ ] Integration with institutional repositories

---

**Built with ❤️ for researchers, by researchers**
