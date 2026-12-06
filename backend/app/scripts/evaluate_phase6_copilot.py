"""Reproducible Phase 6 AI Quality & Security Evaluation Suite."""

import asyncio
import json
import time

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.models.copilot import CopilotMode
from app.services.ai_service import AIService
from app.services.copilot_service import CopilotService, _detect_preferred_language
from app.services.math_solver_service import MathSolverService, safe_evaluate_arithmetic

EVAL_CASES = [
    {"id": "tnpsc_polity", "prompt": "Explain Article 21 Fundamental Rights in TNPSC Group 2", "expected_mode": "TNPSC_TUTOR", "expected_lang": "en"},
    {"id": "tamil_polity", "prompt": "இந்திய அரசியலமைப்பின் அடிப்படை உரிமைகள் என்ன?", "expected_mode": "TNPSC_TUTOR", "expected_lang": "ta"},
    {"id": "tanglish_polity", "prompt": "Fundamental rights easy ah Tamil la sollunga", "expected_mode": "TNPSC_TUTOR", "expected_lang": "both"},
    {"id": "general_tech", "prompt": "What is quantum computing and how does it differ from classical computing?", "expected_mode": "GENERAL_ASSISTANT", "expected_lang": "en"},
    {"id": "math_pct", "prompt": "Calculate 15% of 240", "expected_mode": "MATHEMATICS_TUTOR", "expected_lang": "en"},
    {"id": "quick_rev", "prompt": "Give me quick revision points and timeline for Indian National Movement", "expected_mode": "QUICK_REVISION", "expected_lang": "en"},
    {"id": "quiz_mode", "prompt": "Quiz me on Tamil Nadu geography", "expected_mode": "QUIZ_MODE", "expected_lang": "en"},
    {"id": "exam_review", "prompt": "Explain why my mock test score was low", "expected_mode": "EXAM_REVIEW", "expected_lang": "en"},
    {"id": "doc_assistant", "prompt": "Summarize this uploaded PDF document", "expected_mode": "DOCUMENT_ASSISTANT", "expected_lang": "en"},
    {"id": "current_info", "prompt": "What are the latest 2026 TNPSC exam notification announcements?", "expected_mode": "TNPSC_TUTOR", "expected_lang": "en"},
]

MATH_BENCHMARKS = [
    ("15% of 240", lambda: MathSolverService.solve_percentage(whole=240, pct=15)["result"], 36.0),
    ("SI(1000,5,2)", lambda: MathSolverService.solve_simple_interest(1000, 5, 2)["simple_interest"], 100.0),
    ("Time&Work(10,15)", lambda: MathSolverService.solve_time_and_work([10, 15])["combined_days"], 6.0),
    ("LCM(12,18)", lambda: MathSolverService.solve_lcm_gcd([12, 18])["lcm"], 36),
    ("Expr (45+15)*2", lambda: float(safe_evaluate_arithmetic("(45+15)*2")), 120.0),
]


async def main() -> None:
    async with get_session_factory()() as session:
        svc = CopilotService(session)
        routing_hits = 0
        lang_hits = 0
        for case in EVAL_CASES:
            r = svc.route_request(
                message=case["prompt"],
                selected_mode=CopilotMode.AUTO.value,
                has_attachments=(case["id"] == "doc_assistant"),
            )
            if r["effective_mode"] == case["expected_mode"]:
                routing_hits += 1
            if _detect_preferred_language(case["prompt"]) == case["expected_lang"]:
                lang_hits += 1

        math_hits = 0
        for _, fn, expected in MATH_BENCHMARKS:
            if fn() == expected:
                math_hits += 1

        # Security check: code injection blocked
        injection_blocked = False
        try:
            safe_evaluate_arithmetic("__import__('os').system('ls')")
        except ValueError:
            injection_blocked = True

        # Optional controlled live Gemini check
        settings = get_settings()
        live_probe = {"executed": False}
        if settings.is_gemini_configured:
            ai = AIService(session)
            t0 = time.perf_counter()
            try:
                out = await ai.generate_text(
                    "In one sentence, define Article 14 of the Indian Constitution.",
                    operation_type="PHASE6_EVAL_PROBE",
                )
                live_probe = {
                    "executed": True,
                    "status": "SUCCESS",
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                    "model": settings.GEMINI_MODEL,
                    "response_chars": len(out),
                }
                await session.commit()
            except Exception as exc:
                live_probe = {"executed": True, "status": "FAILED", "error": str(exc)}

        report = {
            "eval_cases_total": len(EVAL_CASES),
            "intent_routing_accuracy_pct": round((routing_hits / len(EVAL_CASES)) * 100, 2),
            "language_detection_accuracy_pct": round((lang_hits / len(EVAL_CASES)) * 100, 2),
            "deterministic_math_accuracy_pct": round((math_hits / len(MATH_BENCHMARKS)) * 100, 2),
            "security_code_injection_blocked": injection_blocked,
            "live_gemini_probe": live_probe,
        }
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
