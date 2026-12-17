"""Évalue une formule arithmétique simple, sans exécuter de code arbitraire."""

import ast
import operator

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
FUNCTIONS = {"abs": abs, "min": min, "max": max}


def evaluate(expression: str, values: dict[str, float]) -> float:
    """Calcule `expression` avec les variables `values`. Lève ValueError si elle est invalide."""

    def run(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name) and node.id in values:
            return values[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](run(node.left), run(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](run(node.operand))
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in FUNCTIONS
            and node.args
            and not node.keywords
        ):
            return FUNCTIONS[node.func.id](*map(run, node.args))
        raise ValueError(f"élément non autorisé ou inconnu : {ast.unparse(node)}")

    try:
        return float(run(ast.parse(expression, mode="eval").body))
    except (
        SyntaxError,
        ZeroDivisionError,
        OverflowError,
        TypeError,
        RecursionError,
    ) as exc:
        raise ValueError(f"formule invalide « {expression} » : {exc}") from exc
