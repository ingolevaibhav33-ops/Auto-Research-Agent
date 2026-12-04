# Run Research Session

Executes a complete research session through the agent system.

## What this skill does

1. Takes a research query as input
2. Initializes a research session
3. Runs through the complete agent pipeline:
   - Goal Analyzer: Parses query and extracts entities
   - Planner: Creates research plan
   - Researchers: Execute research across multiple sources
   - Source Verifier: Validates source credibility
   - Critic: Reviews findings for gaps and biases
   - Report Generator: Creates final report with citations
4. Returns the complete research report with confidence scores

## When to use this skill

Use this skill when:
- Testing the agent pipeline end-to-end
- Running actual research queries
- Debugging agent behavior
- Evaluating research quality

## Requirements

- Development environment must be set up (use setup-dev-environment skill first)
- All required API keys must be configured
- Database and Redis must be running
- MCP servers must be accessible

## Input parameters

The skill will prompt for:
- **query**: The research question or topic (required)
- **depth**: Research depth - quick, standard, or deep (default: standard)
- **sources**: Specific sources to use (optional, default: all)
- **output_format**: markdown, html, or json (default: markdown)

## Output

The skill will provide:
- Session ID for tracking
- Real-time progress updates
- Final research report
- Citations with source links
- Confidence scores for each finding
- List of sources used
- Any warnings or limitations encountered

## Example usage

Query: "Research the Indian robotics market and determine whether a startup should manufacture robotic actuators locally"
Depth: standard
Sources: [web, academic, news, company_data]

## Verification steps

After running this skill, verify:
1. Session exists in database
2. Findings are stored with embeddings
3. Report is generated with valid citations
4. Confidence scores are reasonable (0.5-1.0)
5. Sources have credibility scores
6. No critical errors in logs
