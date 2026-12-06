"""Deterministic Mathematics & TNPSC Aptitude Verification Service (no arbitrary eval)."""

import ast
from decimal import Decimal, ROUND_HALF_UP
import math
import operator
import re
from typing import Any


_ALLOWED_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_ALLOWED_UNARY = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
        left = _eval_ast(node.left)
        right = _eval_ast(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 20:
            raise ValueError("Exponent out of safe bounds.")
        return float(_ALLOWED_BINOPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY:
        return float(_ALLOWED_UNARY[type(node.op)](_eval_ast(node.operand)))
    raise ValueError("Unsupported mathematical expression.")


def safe_evaluate_arithmetic(expr: str) -> Decimal:
    """Safely evaluate a purely numeric arithmetic expression using AST whitelisting."""
    cleaned = expr.strip().replace("^", "**").replace("×", "*").replace("÷", "/")
    if not re.fullmatch(r"[0-9+\-*/().%\s]+", cleaned):
        raise ValueError("Expression contains disallowed characters.")
    tree = ast.parse(cleaned, mode="eval")
    val = _eval_ast(tree)
    return Decimal(str(val)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


class MathSolverService:
    """Typed deterministic aptitude calculators for TNPSC verification."""

    @staticmethod
    def solve_percentage(part: float | None = None, whole: float | None = None, pct: float | None = None) -> dict[str, Any]:
        if pct is not None and whole is not None:
            val = (Decimal(str(pct)) / Decimal("100")) * Decimal(str(whole))
            return {
                "formula": "Value = (Percentage / 100) × Whole",
                "result": float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            }
        if part is not None and whole is not None and whole != 0:
            val = (Decimal(str(part)) / Decimal(str(whole))) * Decimal("100")
            return {
                "formula": "Percentage = (Part / Whole) × 100",
                "result": float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            }
        raise ValueError("Provide either (pct, whole) or (part, whole with whole != 0).")

    @staticmethod
    def solve_simple_interest(principal: float, rate: float, years: float) -> dict[str, Any]:
        p, r, t = Decimal(str(principal)), Decimal(str(rate)), Decimal(str(years))
        si = (p * r * t / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total = (p + si).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "formula": "SI = (P × R × T) / 100",
            "simple_interest": float(si),
            "total_amount": float(total),
        }

    @staticmethod
    def solve_compound_interest(
        principal: float, rate: float, years: float, compounds_per_year: int = 1
    ) -> dict[str, Any]:
        p, r, t = float(principal), float(rate), float(years)
        n = max(1, int(compounds_per_year))
        amount = Decimal(str(p * ((1 + (r / (100.0 * n))) ** (n * t)))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        ci = (amount - Decimal(str(p))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "formula": "A = P(1 + r/(100n))^(nt), CI = A - P",
            "compound_interest": float(ci),
            "total_amount": float(amount),
        }

    @staticmethod
    def solve_profit_loss(cost_price: float, selling_price: float) -> dict[str, Any]:
        cp, sp = Decimal(str(cost_price)), Decimal(str(selling_price))
        if cp <= 0:
            raise ValueError("Cost price must be positive.")
        diff = sp - cp
        pct = ((abs(diff) / cp) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "type": "PROFIT" if diff >= 0 else "LOSS",
            "amount": float(abs(diff).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "percentage": float(pct),
        }

    @staticmethod
    def solve_time_and_work(days_list: list[float]) -> dict[str, Any]:
        if not days_list or any(d <= 0 for d in days_list):
            raise ValueError("All individual completion days must be positive.")
        rate_sum = sum(Decimal("1") / Decimal(str(d)) for d in days_list)
        combined_days = (Decimal("1") / rate_sum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "formula": "1/T = sum(1/d_i)",
            "combined_days": float(combined_days),
        }

    @staticmethod
    def solve_lcm_gcd(numbers: list[int]) -> dict[str, Any]:
        if not numbers or any(n <= 0 for n in numbers):
            raise ValueError("Provide positive integers.")
        g = numbers[0]
        l = numbers[0]
        for n in numbers[1:]:
            g = math.gcd(g, n)
            l = math.lcm(l, n)
        return {"gcd": g, "lcm": l}

    @staticmethod
    def try_extract_and_verify(question_text: str) -> dict[str, Any] | None:
        """Best-effort deterministic verification for inline math expressions or aptitude cues."""
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%\s*of\s*([0-9]+(?:\.[0-9]+)?)", question_text, re.I)
        if m:
            pct, whole = float(m.group(1)), float(m.group(2))
            return MathSolverService.solve_percentage(whole=whole, pct=pct)
        expr_m = re.search(r"(?:calculate|evaluate|solve|what is)\s+([0-9+\-*/().\s]{3,40})", question_text, re.I)
        if expr_m:
            try:
                res = safe_evaluate_arithmetic(expr_m.group(1))
                return {"expression": expr_m.group(1).strip(), "verified_result": float(res)}
            except ValueError:
                return None
        return None
