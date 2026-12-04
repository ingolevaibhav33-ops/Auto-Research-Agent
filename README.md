# Autonomous Deep Research Agent

A production-grade multi-agent system for conducting comprehensive research across multiple sources (web, academic, news, company data) and generating reports with citations and confidence scores.

## Overview

The Research Agent is an autonomous system that:
- Accepts natural language research queries
- Plans and executes research across multiple sources
- Verifies source credibility and relevance
- Synthesizes findings into coherent insights
- Applies critical review to identify biases and gaps
- Generates structured reports with citations and confidence scores
- Learns from user preferences and previous research

## Architecture

The system consists of:
- **Specialized Agents**: Goal Analyzer, Planner, Researchers (web, academic, news, company), Source Verifier, Critic, Report Generator
- **MCP Servers**: Isolated servers for web, database, filesystem, academic, browser, analytics, GitHub, memory, and notifications
- **Memory System**: Working memory (Redis), Research memory (PostgreSQL + Vector DB), Source memory, User preferences
- **State Machine**: Explicit state management for research sessions with checkpoint and resume
- **Evaluation Framework**: Comprehensive metrics for accuracy, performance, and quality

See [Architecture.md](Architecture.md) for complete technical documentation.

## Quick Start

### Prerequisites
- Python 3.10+
- Docker and Docker Compose (for PostgreSQL and Redis - optional)
- NVIDIA API key (free) OR Ollama for local models

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd research-agent

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Configuration

#### LLM Provider Configuration

The Research Agent supports multiple LLM providers through a configurable architecture:

**Option 1: NVIDIA NIM (Free Open Models)**
```bash
# Get a free API key from https://build.nvidia.com/
LLM_PROVIDER=nvidia
NVIDIA_API_KEY=your-nvidia-api-key
NVIDIA_MODEL=meta/llama-3.1-405b-instruct
NVIDIA_EMBEDDING_MODEL=nvidia/nv-embedqa-e5-v5
```

**Option 2: Ollama (Local Models)**
```bash
# Install Ollama from https://ollama.com/
# Start Ollama: ollama serve
# Pull model: ollama pull llama3.1
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
```

#### Embedding Configuration

**Sentence Transformers (Local, Free)**
```bash
EMBEDDING_PROVIDER=sentence_transformers
SENTENCE_TRANSFORMERS_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

This uses local embeddings and requires no API key.

#### Vector Database Configuration

**ChromaDB (Local, Free)**
```bash
VECTOR_DB=chroma
CHROMA_PERSIST_DIRECTORY=./data/chroma
CHROMA_COLLECTION_NAME=research_findings
```

ChromaDB runs locally and requires no API key or paid service.

### Setup

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your configuration
# Choose LLM provider (nvidia or ollama)
# Set embedding provider
# Set vector database
# Configure database and Redis (if using Docker)

# Start PostgreSQL and Redis (optional, for full features)
docker-compose up -d

# Run database migrations
alembic upgrade head

# Start the API server
python -m api.app
```

### Running a Research Session

Use the run-research-session skill or call the API:

```bash
curl -X POST http://localhost:8000/api/v1/research \
  -H "Content-Type: application/json" \
  -d '{"query": "Research the Indian robotics market and determine whether a startup should manufacture robotic actuators locally"}'
```

## Skills

The project includes Devin skills for common operations:

- **setup-dev-environment**: Sets up the complete development environment
- **run-research-session**: Executes a complete research session
- **run-evaluation**: Runs the evaluation suite to measure quality and performance
- **manage-database**: Handles database operations (migrations, seeding, backups)
- **manage-mcp-servers**: Manages MCP server lifecycle and health
- **run-tests**: Executes the complete test suite (unit, integration, e2e, load, security)

See [AGENTS.md](AGENTS.md) for detailed usage instructions.

## Project Structure

```
research-agent/
├── agents/           # Agent implementations
├── api/              # FastAPI application
├── tools/            # Tool implementations
├── mcp_servers/      # MCP server implementations
├── memory/           # Memory layer
├── database/         # Database models and repositories
├── vector_db/        # Vector database layer
├── graph_db/         # Graph database layer
├── state_machine/    # State machine implementation
├── orchestration/    # Agent orchestration
├── evaluation/       # Evaluation framework
├── security/         # Security layer
├── monitoring/       # Observability
├── config/           # Configuration
├── providers/        # Provider abstraction (LLM, embeddings, vector store)
│   ├── llm/          # LLM providers (NVIDIA, Ollama)
│   ├── embeddings/   # Embedding providers (Sentence Transformers)
│   └── vectorstore/  # Vector store providers (ChromaDB)
├── tests/            # Test suite
├── scripts/          # Utility scripts
├── deployments/      # Deployment configurations
└── docs/             # Documentation
```

## Quality Metrics

The system targets:
- Citation accuracy: >95%
- Factual correctness: >90%
- Source quality: >0.7
- Research completeness: >85%
- Hallucination rate: <2%
- Initial response: <5s
- Complete research: <5min
- Cost per task: <$2

## Troubleshooting

### NVIDIA Provider Issues

**Error: "NVIDIA_API_KEY is required"**
- Solution: Get a free API key from https://build.nvidia.com/ and set NVIDIA_API_KEY in .env

**Error: "NVIDIA API error: 401"**
- Solution: Check your NVIDIA API key is valid and not expired

**Error: "NVIDIA API error: 429"**
- Solution: Rate limit reached. Wait a few minutes or upgrade your NVIDIA plan

### Ollama Provider Issues

**Error: "Cannot connect to Ollama"**
- Solution: Make sure Ollama is running: `ollama serve`
- Solution: Check OLLAMA_BASE_URL matches your Ollama instance

**Error: "Ollama API error: 404"**
- Solution: The specified model is not installed. Pull it with: `ollama pull <model-name>`

### ChromaDB Issues

**Error: "Failed to add documents to ChromaDB"**
- Solution: Ensure CHROMA_PERSIST_DIRECTORY exists and is writable
- Solution: Check disk space

### General Issues

**Error: "Unknown LLM provider"**
- Solution: Check LLM_PROVIDER is set to "nvidia" or "ollama" in .env

**Error: "Unknown vector store"**
- Solution: Check VECTOR_DB is set to "chroma" in .env

**Error: Database connection failed**
- Solution: Ensure PostgreSQL is running and DATABASE_URL is correct
- Solution: If using Docker, run `docker-compose up -d`


## Evaluation

The project includes a rigorous evaluation framework under `evaluation/`:

- **Golden dataset**: `tests/fixtures/golden_dataset/*.json` � general, factual,
  tool-use, adversarial, and prompt-injection cases.
- **Evaluators**: accuracy, tool-use, citation quality, hallucination,
  task-completion, adversarial robustness, injection defense, regression.
- **Metrics**: accuracy, task success, tool accuracy, citation quality,
  completeness, hallucination rate, latency, cost, failure rate.
- **Quality gate**: `evaluation/thresholds.py` + `tests/evaluation/test_quality_gate_ci.py`
  fail CI when metrics drop below thresholds (env-overridable via `EVAL_THRESHOLD_*`).

Run the suite:

```bash
python scripts/run_evaluation.py            # full golden dataset
pytest tests/evaluation -m quality_gate     # CI gate only
```

Thresholds live in `evaluation/thresholds.py`; regression checks compare against
a baseline report via `--baseline reports/evaluation_latest.json`.

## Development

See [AGENTS.md](AGENTS.md) for:
- Development commands
- Code conventions
- Testing guidelines
- Security guidelines
- Performance guidelines
- Deployment guidelines
- Troubleshooting

## License

[Your License Here]

## Contributing

[Your Contributing Guidelines Here]
