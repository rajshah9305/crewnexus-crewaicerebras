#!/bin/bash

# CrewNexus Deployment Script
# This script handles the deployment of CrewNexus to various environments

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
ENVIRONMENT="development"
BRANCH="main"
SKIP_TESTS=false
SKIP_BUILD=false
SKIP_MIGRATIONS=false
VERBOSE=false

# Functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Help function
show_help() {
    cat << EOF
CrewNexus Deployment Script

Usage: $0 [OPTIONS]

Options:
    -e, --environment ENV    Set deployment environment (development, staging, production)
    -b, --branch BRANCH      Set git branch to deploy (default: main)
    -s, --skip-tests         Skip running tests
    -B, --skip-build         Skip building Docker images
    -m, --skip-migrations    Skip database migrations
    -v, --verbose            Enable verbose output
    -h, --help               Show this help message

Examples:
    $0 --environment production --branch main
    $0 -e staging -s -m
    $0 --verbose

EOF
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -e|--environment)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -b|--branch)
            BRANCH="$2"
            shift 2
            ;;
        -s|--skip-tests)
            SKIP_TESTS=true
            shift
            ;;
        -B|--skip-build)
            SKIP_BUILD=true
            shift
            ;;
        -m|--skip-migrations)
            SKIP_MIGRATIONS=true
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            set -x
            shift
            ;;
        -h|--help)
            show_help
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            show_help
            exit 1
            ;;
    esac
done

# Validate environment
if [[ ! "$ENVIRONMENT" =~ ^(development|staging|production)$ ]]; then
    log_error "Invalid environment: $ENVIRONMENT"
    log_error "Valid environments: development, staging, production"
    exit 1
fi

log_info "Starting deployment to $ENVIRONMENT environment..."

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi
    
    # Check Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi
    
    # Check environment file
    if [[ ! -f ".env" ]]; then
        log_warning ".env file not found, copying from .env.example"
        cp .env.example .env
    fi
    
    # Check required environment variables
    if [[ "$ENVIRONMENT" == "production" ]]; then
        if [[ -z "$CEREBRAS_API_KEY" ]]; then
            log_error "CEREBRAS_API_KEY is required for production deployment"
            exit 1
        fi
        
        if [[ -z "$SECRET_KEY" ]]; then
            log_error "SECRET_KEY is required for production deployment"
            exit 1
        fi
    fi
    
    log_success "Prerequisites check passed"
}

# Pull latest code
pull_latest_code() {
    log_info "Pulling latest code from branch $BRANCH..."
    
    if [[ -d ".git" ]]; then
        git fetch origin
        git checkout "$BRANCH"
        git pull origin "$BRANCH"
    else
        log_warning "Not a git repository, skipping git operations"
    fi
    
    log_success "Code updated"
}

# Run tests
run_tests() {
    if [[ "$SKIP_TESTS" == "true" ]]; then
        log_warning "Skipping tests"
        return
    fi
    
    log_info "Running tests..."
    
    # Backend tests
    if [[ -d "backend" ]]; then
        log_info "Running backend tests..."
        cd backend
        if [[ -f "requirements.txt" ]]; then
            pip install -r requirements.txt
        fi
        pytest tests/ -v
        cd ..
    fi
    
    # Frontend tests
    if [[ -d "frontend" ]]; then
        log_info "Running frontend tests..."
        cd frontend
        if [[ -f "package.json" ]]; then
            npm install
            npm test
        fi
        cd ..
    fi
    
    log_success "All tests passed"
}

# Build Docker images
build_images() {
    if [[ "$SKIP_BUILD" == "true" ]]; then
        log_warning "Skipping Docker build"
        return
    fi
    
    log_info "Building Docker images..."
    
    # Build backend
    if [[ -d "backend" ]]; then
        log_info "Building backend image..."
        docker build -f backend/Dockerfile -t crewnexus-backend:latest .
    fi
    
    # Build frontend
    if [[ -d "frontend" ]]; then
        log_info "Building frontend image..."
        docker build -f frontend/Dockerfile -t crewnexus-frontend:latest .
    fi
    
    log_success "Docker images built successfully"
}

# Run database migrations
run_migrations() {
    if [[ "$SKIP_MIGRATIONS" == "true" ]]; then
        log_warning "Skipping database migrations"
        return
    fi
    
    log_info "Running database migrations..."
    
    # Start database if not running
    if ! docker-compose ps postgres | grep -q "Up"; then
        log_info "Starting database..."
        docker-compose up -d postgres
        sleep 10
    fi
    
    # Run migrations
    docker-compose run --rm backend alembic upgrade head
    
    log_success "Database migrations completed"
}

# Deploy services
deploy_services() {
    log_info "Deploying services..."
    
    # Stop existing services
    docker-compose down
    
    # Start services based on environment
    case $ENVIRONMENT in
        "development")
            docker-compose up -d
            ;;
        "staging")
            docker-compose -f docker-compose.yml -f docker-compose.staging.yml up -d
            ;;
        "production")
            docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
            ;;
    esac
    
    log_success "Services deployed successfully"
}

# Health check
health_check() {
    log_info "Performing health check..."
    
    # Wait for services to start
    sleep 30
    
    # Check backend health
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        log_success "Backend is healthy"
    else
        log_error "Backend health check failed"
        return 1
    fi
    
    # Check frontend health
    if curl -f http://localhost:3000 > /dev/null 2>&1; then
        log_success "Frontend is healthy"
    else
        log_error "Frontend health check failed"
        return 1
    fi
    
    log_success "Health check passed"
}

# Post-deployment tasks
post_deployment() {
    log_info "Running post-deployment tasks..."
    
    # Seed database for development
    if [[ "$ENVIRONMENT" == "development" ]]; then
        log_info "Seeding database with sample data..."
        docker-compose exec backend python scripts/seed_database.py
    fi
    
    # Clear cache
    docker-compose exec redis redis-cli FLUSHALL
    
    # Restart monitoring services
    if [[ "$ENVIRONMENT" != "development" ]]; then
        docker-compose restart prometheus grafana
    fi
    
    log_success "Post-deployment tasks completed"
}

# Cleanup old resources
cleanup() {
    log_info "Cleaning up old resources..."
    
    # Remove unused Docker images
    docker image prune -f
    
    # Remove unused volumes (optional)
    # docker volume prune -f
    
    # Remove unused networks
    docker network prune -f
    
    log_success "Cleanup completed"
}

# Main deployment flow
main() {
    log_info "Starting CrewNexus deployment to $ENVIRONMENT environment"
    
    # Execute deployment steps
    check_prerequisites
    pull_latest_code
    run_tests
    build_images
    run_migrations
    deploy_services
    health_check
    post_deployment
    cleanup
    
    log_success "Deployment completed successfully!"
    
    # Show access URLs
    echo ""
    echo "🚀 CrewNexus is now deployed!"
    echo "=============================="
    echo "Frontend: http://localhost:3000"
    echo "API: http://localhost:8000"
    echo "API Docs: http://localhost:8000/docs"
    echo "Grafana: http://localhost:3001"
    echo "Prometheus: http://localhost:9090"
    echo "=============================="
    
    # Show logs command
    echo ""
    echo "To view logs, run:"
    echo "  docker-compose logs -f"
    echo ""
    echo "To stop services, run:"
    echo "  docker-compose down"
}

# Error handling
trap 'log_error "Deployment failed!"; exit 1' ERR

# Run main function
main "$@"