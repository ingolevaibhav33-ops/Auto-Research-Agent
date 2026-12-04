# Research Agent - Project Rules and Guidelines

## Project Overview

This is an Autonomous Deep Research Agent - a multi-agent system that conducts comprehensive research across multiple sources (web, academic, news, company data) and generates reports with citations and confidence scores.

## Development Commands

### Environment Setup
```bash
# Setup development environment (use skill: setup-dev-environment)
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys
docker-compose up -d  # Start PostgreSQL and Redis
python scripts/migrate.py  # Run database migrations
```

### Database Operations
```bash
# Run migrations (use skill: manage-database)
alembic upgrade head

# Rollback migration
alembic downgrade -1

# Reset database (development only)
alembic downgrade base
alembic upgrade head
python scripts/seed_db.py

# Check database integrity
python scripts/check_integrity.py
```

### MCP Servers
```bash
# Start all MCP servers (use skill: manage-mcp-servers)
docker-compose -f deployments/docker/docker-compose.mcp.yml up -d

# Check server health
curl http://localhost:8001/health  # web_server
curl http://localhost:8002/health  # database_server
# ... etc for each server

# View logs
docker logs mcp-web-server
```

### Running Tests
```bash
# Run all tests (use skill: run-tests)
pytest tests/

# Run specific test type
pytest tests/unit/
pytest tests/integration/
pytest tests/e2e/

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest tests/unit/agents/test_goal_analyzer.py -v
```

### Running Research Session
```bash
# Run a research session (use skill: run-research-session)
python -m api.app  # Start API server
# Then use API or run directly:
python scripts/run_research.py "Your research query here"
```

### Running Evaluation
```bash
# Run evaluation suite (use skill: run-evaluation)
python scripts/evaluate.py --sample-size 10 --time-range 7d
```

## Code Conventions

### Python Style
- Follow PEP 8 style guide
- Use type hints for all function signatures
- Maximum line length: 100 characters
- Use f-strings for string formatting
- Prefer dataclasses for data containers
- Use async/await for I/O operations

### File Organization
- Each agent in its own file in `agents/`
- Each tool in its own file in `tools/`
- Each MCP server in its own file in `mcp_servers/`
- Tests mirror the source structure in `tests/`

### Naming Conventions
- Classes: PascalCase (e.g., `GoalAnalyzer`)
- Functions: snake_case (e.g., `extract_entities`)
- Constants: UPPER_SNAKE_CASE (e.g., `MAX_RETRIES`)
- Private methods: leading underscore (e.g., `_validate_source`)

### Error Handling
- Use custom exceptions defined in appropriate modules
- Log errors with context (session_id, agent_type, etc.)
- Wrap external API calls in try-except with retry logic
- Never log sensitive data (API keys, PII)

### Logging
- Use structured logging (JSON format)
- Include correlation_id for request tracing
- Log levels: DEBUG (detailed flow), INFO (key events), WARN (recoverable issues), ERROR (failures)
- Use the monitoring module's configured logger

## Architecture Patterns

### Agent Pattern
All agents inherit from `BaseAgent` and implement:
- `__init__(config)`: Initialize with configuration
- `execute(input_data)`: Main execution method
- `validate_input(input_data)`: Input validation
- `get_capabilities()`: Return agent capabilities

### Tool Pattern
All tools inherit from `BaseTool` and implement:
- `__init__(config)`: Initialize with API keys and config
- `execute(params)`: Execute tool with parameters
- `validate_params(params)`: Parameter validation
- `get_metadata()`: Return tool metadata (rate limits, cost, etc.)

### MCP Server Pattern
All MCP servers implement:
- Standard MCP protocol endpoints
- Health check endpoints
- Metrics endpoints (Prometheus format)
- Proper error handling and logging

### Memory Pattern
Memory modules follow:
- Controller pattern for routing
- Specific implementations for each memory type
- Async operations for performance
- Proper TTL and cleanup

## Testing Guidelines

### Unit Tests
- Test individual functions and methods
- Mock external dependencies (API calls, database)
- Test edge cases and error conditions
- Aim for >80% code coverage

### Integration Tests
- Test component interactions
- Use test database (separate from development)
- Test API endpoints with realistic payloads
- Verify database state changes

### End-to-End Tests
- Test complete user flows
- Use realistic research queries
- Verify final output quality
- Test error recovery scenarios

### Test Data
- Use fixtures in `tests/fixtures/`
- Keep test data minimal but realistic
- Clean up test data after each test
- Use factory pattern for test objects

## Security Guidelines

### API Keys
- Never commit API keys to repository
- Use environment variables for all secrets
- Rotate API keys regularly
- Use different keys for development/staging/production

### Input Validation
- Validate all user inputs
- Sanitize data before database queries
- Use parameterized queries (no SQL injection)
- Validate file uploads (type, size, content)

### Output Filtering
- Filter sensitive data from logs
- Redact PII from reports
- Sanitize HTML output (prevent XSS)
- Validate and sanitize all external content

### Tool Sandboxing
- All tool execution in Docker containers
- Network restrictions (whitelist domains)
- Resource limits (CPU, memory)
- File system isolation

## Performance Guidelines

### Database
- Use connection pooling
- Add indexes for frequently queried columns
- Use read replicas for read-heavy operations
- Batch database operations when possible

### Caching
- Cache frequently accessed data in Redis
- Use appropriate TTL for cache entries
- Implement cache invalidation strategy
- Monitor cache hit rates

### Async Operations
- Use async/await for I/O-bound operations
- Run independent operations in parallel
- Use connection pools for external services
- Implement proper timeout handling

### Vector Database
- Batch embedding generation
- Use appropriate index parameters
- Monitor query latency
- Implement query result caching

## Deployment Guidelines

### Environment Variables
Required environment variables:
- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_URL`: Redis connection string
- `OPENAI_API_KEY`: For embeddings
- `GOOGLE_SEARCH_API_KEY`: For web search
- `NEWSAPI_KEY`: For news aggregation
- `CRUNCHBASE_API_KEY`: For company data
- `GITHUB_TOKEN`: For GitHub search

### Docker
- Use multi-stage builds for smaller images
- Tag images with version numbers
- Scan images for vulnerabilities
- Use non-root user in containers

### Kubernetes
- Use ConfigMaps for configuration
- Use Secrets for sensitive data
- Set resource limits and requests
- Use liveness and readiness probes
- Implement HPA for auto-scaling

### CI/CD
- Run tests on every commit
- Run security scans before deployment
- Use blue-green deployment for zero downtime
- Rollback automatically on failure detection

## Monitoring

### Metrics to Track
- Agent execution time (by agent type)
- Tool success rate (by tool)
- Research session duration
- API error rates
- Database query latency
- Cache hit rates
- Resource utilization (CPU, memory)

### Logging
- Use correlation IDs for request tracing
- Log all state transitions
- Log all external API calls
- Log all errors with stack traces
- Monitor log volume and anomaly detection

### Alerts
- Alert on agent failure rate > 5%
- Alert on tool failure rate > 10%
- Alert on API error rate > 1%
- Alert on database latency > 500ms
- Alert on memory usage > 80%

## Evaluation

### Quality Metrics
- Citation accuracy: >95%
- Factual correctness: >90%
- Source quality: >0.7
- Research completeness: >85%
- Hallucination rate: <2%

### Performance Metrics
- Initial response: <5s
- Plan generation: <10s
- Complete research: <5min
- Report generation: <30s
- Cost per task: <$2

### Evaluation Schedule
- Golden set: Daily
- Human evaluation: Weekly (10% sample)
- Performance metrics: Continuous
- Full evaluation: Before major releases

## Common Issues and Solutions

### Database Connection Issues
- Check DATABASE_URL is correct
- Verify PostgreSQL is running
- Check connection pool settings
- Verify network connectivity

### MCP Server Issues
- Check Docker is running
- Verify ports are not in use
- Check server logs for errors
- Verify configuration files

### API Rate Limiting
- Implement exponential backoff
- Use multiple API keys with rotation
- Cache results when possible
- Monitor usage and alert on limits

### Memory Issues
- Check Redis is running
- Verify memory TTL settings
- Monitor memory usage
- Implement cleanup jobs

### Vector Database Issues
- Verify Pinecone API key
- Check index configuration
- Monitor embedding generation
- Implement retry logic for failed upserts

## Resources

### Documentation
- Architecture.md: Complete system architecture
- docs/api.md: API documentation
- docs/deployment.md: Deployment guide
- docs/evaluation.md: Evaluation guide

### External Services
- Pinecone: https://docs.pinecone.io
- Neo4j: https://neo4j.com/docs
- PostgreSQL: https://www.postgresql.org/docs
- Redis: https://redis.io/documentation
- FastAPI: https://fastapi.tiangolo.com

### Tools and Libraries
- OpenTelemetry: https://opentelemetry.io
- Prometheus: https://prometheus.io
- Grafana: https://grafana.com
- Docker: https://docs.docker.com
- Kubernetes: https://kubernetes.io/docs
