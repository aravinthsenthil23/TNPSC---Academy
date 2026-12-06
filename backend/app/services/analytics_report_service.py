"""Phase 7 Student & Administrator PDF and Excel Learning Report Generator."""

from datetime import date, datetime, timedelta, timezone
import io
import uuid

from openpyxl import Workbook
import pymupdf
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.analytics import GeneratedLearningReport
from app.models.audit_log import AuditLog
from app.models.user import User
from app.services.analytics_service import AnalyticsService
from app.services.question_bank_service import sanitize_csv_cell


class AnalyticsReportService:
    """Generates consistent, formula-safe Excel and PDF learning reports from AnalyticsService."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.analytics = AnalyticsService(session)

    async def generate_student_report(
        self,
        *,
        student: User,
        report_type: str = "STUDENT_MONTHLY",
        report_format: str = "pdf",
        period_days: int = 30,
    ) -> tuple[GeneratedLearningReport, bytes, str]:
        now = datetime.now(timezone.utc)
        end_d = now.date()
        start_d = end_d - timedelta(days=max(1, period_days))
        dash = await self.analytics.get_student_dashboard(user=student)

        rec = GeneratedLearningReport(
            student_id=student.id,
            generated_by=student.id,
            report_type=report_type,
            report_format=report_format.lower(),
            reporting_period_start=start_d,
            reporting_period_end=end_d,
            metric_version="v1.0",
            data_snapshot={
                "kpis": dash["kpis"],
                "readiness": dash["readiness"],
                "subjects": dash["subjects"],
            },
            report_status="COMPLETED",
        )
        self.session.add(rec)
        await self.session.commit()
        await self.session.refresh(rec)

        if report_format.lower() == "xlsx":
            content = self._build_student_xlsx(student=student, dash=dash, start_d=start_d, end_d=end_d)
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            content = self._build_student_pdf(student=student, dash=dash, start_d=start_d, end_d=end_d)
            mime = "application/pdf"
        return rec, content, mime

    def _build_student_xlsx(
        self, *, student: User, dash: dict, start_d: date, end_d: date
    ) -> bytes:
        wb = Workbook()
        ws_sum = wb.active
        ws_sum.title = "Performance Summary"
        ws_sum.append(["TNPSC AI Academy — Student Learning Report"])
        ws_sum.append(["Student", sanitize_csv_cell(student.full_name)])
        ws_sum.append(["Period", f"{start_d.isoformat()} to {end_d.isoformat()}"])
        ws_sum.append(["Metric Version", "v1.0"])
        ws_sum.append([])
        ws_sum.append(["Metric", "Value"])
        for k, v in dash["kpis"].items():
            ws_sum.append([sanitize_csv_cell(k), v])

        ws_exam = wb.create_sheet("Examination History")
        ws_exam.append(["Test Title", "Type", "Attempt #", "Result Version", "Marks", "Max Marks", "Percentage", "Accuracy %"])
        for ex in dash["performance"]["examination_history"]:
            ws_exam.append([
                sanitize_csv_cell(ex["test_title"]),
                sanitize_csv_cell(ex["test_type"]),
                ex["attempt_number"],
                ex["result_version"],
                ex["total_marks"],
                ex["maximum_marks"],
                ex["percentage"],
                ex["accuracy"],
            ])

        ws_subj = wb.create_sheet("Subject Analytics")
        ws_subj.append(["Subject", "Attempted", "Correct", "Incorrect", "Accuracy %", "Status"])
        for s in dash["subjects"]:
            ws_subj.append([
                sanitize_csv_cell(s["subject_name_en"]),
                s["attempted_question_count"],
                s["correct_count"],
                s["incorrect_count"],
                s["accuracy"],
                sanitize_csv_cell(s["performance_status"]),
            ])

        ws_rec = wb.create_sheet("Recommendations")
        ws_rec.append(["Priority", "Title", "Reason", "Status"])
        for r in dash["recommendations"]:
            ws_rec.append([
                r["priority"],
                sanitize_csv_cell(r["title"]),
                sanitize_csv_cell(r["reason"]),
                sanitize_csv_cell(r["status"]),
            ])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def _build_student_pdf(
        self, *, student: User, dash: dict, start_d: date, end_d: date
    ) -> bytes:
        doc = pymupdf.open()
        page = doc.new_page()
        y = 50
        lines = [
            "TNPSC AI Academy — Performance Analytics Report",
            f"Student: {student.full_name} ({student.application_reference or '-'})",
            f"Reporting Period: {start_d.isoformat()} to {end_d.isoformat()} | Metric Version: v1.0",
            f"Generated: {datetime.now(timezone.utc).isoformat()}",
            "----------------------------------------------------------------------",
            f"Tests Completed: {dash['kpis']['tests_completed']}",
            f"Average Score: {dash['kpis']['average_score']}%  |  Highest Score: {dash['kpis']['highest_score']}%",
            f"Overall Objective Accuracy: {dash['kpis']['overall_accuracy']}%",
            f"Syllabus Completion: {dash['kpis']['syllabus_completion']}%  |  Current Streak: {dash['kpis']['current_streak']} day(s)",
            f"Educational Readiness: {dash['readiness']['readiness_level']} ({dash['readiness']['readiness_score']})",
            "Note: Readiness is educational guidance only, not a TNPSC selection prediction.",
            "----------------------------------------------------------------------",
            "Subject Analytics:",
        ]
        for s in dash["subjects"][:12]:
            lines.append(
                f" - {s['subject_name_en']}: {s['accuracy']}% ({s['attempted_question_count']} Qs) [{s['performance_status']}]"
            )
        lines.append("----------------------------------------------------------------------")
        lines.append("Top Recommendations:")
        for r in dash["recommendations"][:6]:
            lines.append(f" {r['priority']}. {r['title']} — {r['reason']}")

        for line in lines:
            if y > 780:
                page = doc.new_page()
                y = 50
            page.insert_text((45, y), line, fontsize=10)
            y += 16

        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes

    async def generate_admin_report(
        self, *, actor_id: uuid.UUID, report_type: str = "ADMIN_EXECUTIVE"
    ) -> tuple[GeneratedLearningReport, bytes]:
        dash = await self.analytics.get_admin_analytics_dashboard()
        cohorts = await self.analytics.get_admin_cohorts()
        dq = await self.analytics.get_data_quality_report()
        now = datetime.now(timezone.utc)

        rec = GeneratedLearningReport(
            student_id=None,
            generated_by=actor_id,
            report_type=report_type,
            report_format="xlsx",
            reporting_period_start=now.date() - timedelta(days=30),
            reporting_period_end=now.date(),
            metric_version="v1.0",
            data_snapshot=dash,
            report_status="COMPLETED",
        )
        self.session.add(rec)
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="ADMIN_ANALYTICS_REPORT_EXPORTED",
                resource_type="generated_learning_report",
                resource_id=str(rec.id),
                sanitized_metadata={"report_type": report_type},
            )
        )
        await self.session.commit()

        wb = Workbook()
        ws = wb.active
        ws.title = "Executive KPIs"
        ws.append(["Metric", "Value"])
        for k, v in dash["kpis"].items():
            ws.append([sanitize_csv_cell(k), v])

        ws_c = wb.create_sheet("Cohorts")
        ws_c.append(["Exam Category ID", "Student Count", "Privacy Threshold Met (>=3)"])
        for c in cohorts:
            ws_c.append([sanitize_csv_cell(c["exam_category_id"]), c["student_count"], str(c["privacy_threshold_met"])])

        ws_dq = wb.create_sheet("Data Quality")
        ws_dq.append(["Check", "Count", "Status"])
        for ch in dq["checks"]:
            ws_dq.append([sanitize_csv_cell(ch["check"]), ch["count"], sanitize_csv_cell(ch["status"])])

        buf = io.BytesIO()
        wb.save(buf)
        return rec, buf.getvalue()
