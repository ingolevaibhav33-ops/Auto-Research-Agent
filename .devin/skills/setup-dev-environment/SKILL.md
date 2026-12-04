# Setup Development Environment

Sets up the complete development environment for the Research Agent project.

## What this skill does

1. Creates a Python virtual environment
2. Installs all dependencies from requirements.txt
3. Sets up environment variables from .env.example
4. Initializes PostgreSQL database (if Docker is available)
5. Initializes Redis (if Docker is available)
6. Runs database migrations
7. Verifies the setup by running health checks

## When to use this skill

Use this skill when:
- First setting up the project on a new machine
- After pulling changes that add new dependencies
- When database schema changes require migration
- When environment configuration needs to be refreshed

## Requirements

- Python 3.10 or higher
- pip
- Docker (optional, for PostgreSQL and Redis)
- Docker Compose (optional)

## Environment variables needed

The skill will prompt for the following if not set:
- DATABASE_URL (or use local Docker setup)
- REDIS_URL (or use local Docker setup)
- OPENAI_API_KEY (for embeddings)
- GOOGLE_SEARCH_API_KEY (for web search)
- NEWSAPI_KEY (for news aggregation)

## What will be created

- `.venv/` - Python virtual environment
- `.env` - Environment configuration file
- Local PostgreSQL database (via Docker)
- Local Redis instance (via Docker)
- Migrated database schema

## Verification steps

After running this skill, verify:
1. `python --version` shows Python 3.10+
2. `pip list` shows all required packages
3. `pytest tests/` passes
4. Database tables exist (check with `psql` or similar)
5. Redis is accessible (check with `redis-cli ping`)
