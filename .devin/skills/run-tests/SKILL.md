# Run Test Suite

Executes the complete test suite including unit, integration, and end-to-end tests.

## What this skill does

1. **Unit tests**: Tests individual components (agents, tools, memory modules) in isolation
2. **Integration tests**: Tests interactions between components (API with database, agents with tools)
3. **End-to-end tests**: Tests complete user flows (research session from start to finish)
4. **Load tests**: Tests system performance under load (using k6)
5. **Security tests**: Runs security scanning (OWASP ZAP, dependency scanning)
6. **Coverage report**: Generates code coverage report

## When to use this skill

Use this skill when:
- Before committing code changes
- Before deploying to staging/production
- After making significant changes
- During CI/CD pipeline
- When investigating regressions
- For periodic quality checks

## Requirements

- Development environment must be set up
- All dependencies must be installed
- Database and Redis must be running
- MCP servers must be accessible
- Test fixtures and sample data must be available

## Input parameters

The skill will prompt for:
- **test_type**: One of: unit, integration, e2e, load, security, all (default: all)
- **coverage**: Generate coverage report (default: true)
- **verbose**: Show detailed test output (default: false)
- **parallel**: Run tests in parallel (default: true)
- **fail_fast**: Stop on first failure (default: false)

## Test categories

### Unit tests
Located in: `tests/unit/`
- Agent logic tests
- Tool execution tests
- Memory operations tests
- Database model tests
- Utility function tests

### Integration tests
Located in: `tests/integration/`
- API endpoint tests
- Database integration tests
- MCP server communication tests
- Agent orchestration tests

### End-to-end tests
Located in: `tests/e2e/`
- Complete research session flow
- Multi-step research with refinement
- Report generation and export
- User preference learning

### Load tests
Located in: `tests/load/`
- Concurrent research sessions
- API rate limiting
- Database query performance
- MCP server throughput

### Security tests
- Dependency vulnerability scanning (using Safety)
- Container security scanning (using Trivy)
- API security testing (using OWASP ZAP)
- Secrets detection (using gitleaks)

## Output

The skill will provide:
- Test execution summary
- Number of tests passed/failed/skipped
- Execution time
- Coverage percentage (if enabled)
- Detailed failure reports (if any)
- Performance metrics (for load tests)
- Security vulnerabilities found (if any)

## Verification steps

After running this skill, verify:
1. All tests pass (or only expected failures)
2. Coverage is above threshold (target: 80%)
3. No new security vulnerabilities introduced
4. Performance metrics are within acceptable range
5. No flaky tests (tests that sometimes fail)
6. Test execution time is reasonable

## CI/CD integration

This skill is designed to be integrated into CI/CD pipeline:
- Run on every pull request
- Run on every commit to main branch
- Block deployment if tests fail
- Generate test reports for review

## Troubleshooting

If tests fail:
1. Check test logs for specific failure
2. Verify test fixtures are up to date
3. Check database schema matches expected
4. Verify MCP servers are running
5. Check environment variables
6. Run with verbose output for debugging

If coverage is low:
1. Identify untested code paths
2. Add tests for uncovered code
3. Remove dead code if not needed
4. Review test strategy

If load tests fail:
1. Check resource limits
2. Verify database connection pooling
3. Check MCP server scaling
4. Review caching strategy
5. Optimize slow queries
