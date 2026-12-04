"""Safe calculator tool — arithmetic evaluation via AST whitelist."""
import ast
import operator
from typing import Any, Dict

from tools.base import BaseTool, ToolMetadata, ToolPermission, ToolResult, ToolErrorType

_ALLOWED_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
_MAX_ABS = 1e15


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPS:
        left, right = _eval(node.left), _eval(node.right)
        if type(node.op) is ast.Pow and abs(right) > 1000:
            raise ValueError("exponent too large")
        result = _ALLOWED_OPS[type(node.op)](left, right)
        if abs(result) > _MAX_ABS:
            raise ValueError("result too large")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPS:
        return _ALLOWED_OPS[type(node.op)](_eval(node.operand))
    raise ValueError(f"disallowed expression element: {type(node).__name__}")


class CalculatorTool(BaseTool):
    """Evaluate arithmetic expressions safely."""

    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="calculator",
            description="Evaluate a basic arithmetic expression.",
            input_schema={
                "type": "object",
                "properties": {
                    "expression": {"type": "string"},
                },
                "required": ["expression"],
            },
            output_schema={
                "type": "object",
                "properties": {"result": {"type": "number"}},
            },
            parameters={"expression": str},
            permissions={ToolPermission.READ_ONLY},
            timeout_seconds=5,
            max_retries=0,
        )

    def validate_params(self, params: Dict[str, Any]) -> bool:
        return isinstance(params.get("expression"), str) and bool(
            params["expression"].strip()
        )

    async def execute(self, params: Dict[str, Any]) -> ToolResult:
        expr = params["expression"].strip()
        try:
            tree = ast.parse(expr, mode="eval")
            result = _eval(tree)
        except (SyntaxError, ValueError, OverflowError) as e:
            return ToolResult(
                success=False,
                error=f"Invalid expression: {e}",
                error_type=ToolErrorType.VALIDATION,
                retryable=False,
            )
        return ToolResult(success=True, data={"result": result, "expression": expr})
