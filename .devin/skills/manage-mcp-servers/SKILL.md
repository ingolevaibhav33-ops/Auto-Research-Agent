# Manage MCP Servers

Manages the lifecycle and health of all MCP servers in the system.

## What this skill does

1. **Start servers**: Launches MCP servers (web, database, filesystem, academic, browser, analytics, github, memory, notification)
2. **Stop servers**: Gracefully shuts down MCP servers
3. **Restart servers**: Restarts specific or all MCP servers
4. **Check health**: Verifies health status of all MCP servers
5. **View logs**: Shows logs from specific MCP servers
6. **Scale servers**: Adjusts the number of replicas for a server
7. **Update configuration**: Updates server configuration without restart (hot reload)

## When to use this skill

Use this skill when:
- Starting the development environment (start servers)
- After code changes to MCP servers (restart affected servers)
- When servers are unresponsive (check health, restart)
- When debugging MCP server issues (view logs)
- When load testing (scale servers)
- When configuration changes are needed (update configuration)

## Requirements

- Docker must be running (for containerized MCP servers)
- Docker Compose must be available
- Sufficient system resources (CPU, memory, disk)
- MCP server code must be built and available

## Input parameters

The skill will prompt for:
- **operation**: One of: start, stop, restart, health, logs, scale, config (required)
- **server**: Specific server name or "all" (default: all)
- **replicas**: Number of replicas (required for scale operation)
- **lines**: Number of log lines to show (required for logs operation, default: 100)
- **config_key**: Configuration key to update (required for config operation)
- **config_value**: New configuration value (required for config operation)

## Server list

Available MCP servers:
- web_server: Web search, URL fetch, news API
- database_server: SQL, NoSQL, vector DB queries
- filesystem_server: File operations, directory traversal
- academic_server: ArXiv, PubMed, Scholar
- browser_server: Headless browser, screenshots
- analytics_server: Calculator, data analysis
- github_server: Repo search, code search, issues
- memory_server: Vector store, key-value, graph DB
- notification_server: Email alerts, webhooks, push notifications

## Output

The skill will provide:
- Operation status (success/failure)
- Server health status
- Resource usage (CPU, memory)
- Recent logs (if requested)
- Configuration changes applied
- Any warnings or errors

## Verification steps

After running this skill, verify:
1. Servers are running (docker ps)
2. Health endpoints return 200
3. Servers can communicate with each other
4. Logs show no critical errors
5. Resource usage is within limits
6. Configuration changes are applied

## Health check endpoints

Each MCP server exposes:
- `/health` - Basic health check
- `/health/ready` - Readiness check
- `/metrics` - Prometheus metrics

## Troubleshooting

If servers fail to start:
- Check Docker is running
- Verify ports are not in use
- Check Docker logs for errors
- Verify configuration files
- Ensure sufficient resources

If servers are unhealthy:
- Check server logs
- Verify dependencies (database, Redis)
- Check resource limits
- Restart affected servers
