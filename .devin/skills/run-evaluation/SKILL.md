# Run Evaluation Suite

Executes the complete evaluation framework to measure research quality and system performance.

## What this skill does

1. Runs golden set evaluation (pre-defined queries with known answers)
2. Calculates accuracy metrics:
   - Citation accuracy
   - Factual correctness
   - Source quality
   - Research completeness
   - Hallucination rate
3. Calculates performance metrics:
   - Latency (initial response, plan generation, complete research)
   - Cost per task
   - Throughput
4. Calculates quality metrics:
   - Confidence calibration
   - Relevance scores
5. Generates evaluation report with trends and recommendations

## When to use this skill

Use this skill when:
- After significant code changes to agent logic
- Before deploying to production
- During A/B testing of agent variations
- For periodic quality assurance (daily/weekly)
- When investigating quality regressions

## Requirements

- Development environment must be set up
- Golden set queries must be defined in `evaluation/golden_set.py`
- Database and Redis must be running
- Previous research sessions must exist for sampling

## Input parameters

The skill will prompt for:
- **sample_size**: Number of sessions to sample for human evaluation (default: 10)
- **include_golden_set**: Run golden set evaluation (default: true)
- **time_range**: Time range for metrics (e.g., "7d", "30d", default: "7d")
- **compare_to_baseline**: Compare to previous baseline (default: true)

## Output

The skill will provide:
- Complete metrics report
- Accuracy metrics with trends
- Performance metrics with trends
- Quality metrics with trends
- Comparison to baseline (if enabled)
- Recommendations for improvement
- Any critical issues requiring attention

## Verification steps

After running this skill, verify:
1. All metrics are calculated successfully
2. Evaluation results are stored in database
3. Trends are computed correctly
4. Baseline comparison shows meaningful differences
5. Report is generated in requested format
6. No critical metric regressions detected

## Alert thresholds

The skill will alert if:
- Citation accuracy < 95%
- Factual correctness < 90%
- Hallucination rate > 2%
- Latency exceeds targets by > 20%
- Any metric shows > 10% regression from baseline
