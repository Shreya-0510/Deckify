from __future__ import annotations

import io
from datetime import datetime, timezone
import re

import httpx
from pptx import Presentation
from sqlalchemy.orm import Session

from app.models.template import Template
from app.models.template_placeholder import TemplatePlaceholder
from app.models.template_slide import TemplateSlide
from app.storage.presentation_storage import StoredPresentationAsset, get_presentation_storage


class DeckGenerationService:
    def __init__(self, db: Session):
        self.db = db

    def _load_template_bytes(self, template: Template) -> bytes:
        if template.file_path and template.storage_backend == "local":
            with open(template.file_path, "rb") as handle:
                return handle.read()

        if template.file_url:
            response = httpx.get(template.file_url, timeout=30)
            response.raise_for_status()
            return response.content

        raise RuntimeError("Template file is not accessible")

    @staticmethod
    def _summarize_email_context(email_context: dict) -> dict[str, str]:
        raw_text_blobs = email_context.get("raw_text_blobs") or []
        structured_tables = email_context.get("structured_tables") or []
        images = email_context.get("images") or []
        email_count = int(email_context.get("email_count") or 0)
        attachment_count = int(email_context.get("attachment_count") or 0)

        first_text = ""
        if raw_text_blobs:
            first_text = str(raw_text_blobs[0])[:1200]

        return {
            "email_count": str(email_count),
            "attachment_count": str(attachment_count),
            "summary": first_text or "No email summary available",
            "table_count": str(len(structured_tables)),
            "image_count": str(len(images)),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def _extract_numeric_facts(email_context: dict) -> list[str]:
        results: list[str] = []

        for table in email_context.get("structured_tables") or []:
            data = table.get("data") or {}
            rows = data.get("rows") if isinstance(data, dict) else []
            if isinstance(rows, list):
                for row in rows[:5]:
                    if isinstance(row, dict):
                        numeric_parts = []
                        for key, value in row.items():
                            if isinstance(value, (int, float)):
                                numeric_parts.append(f"{key}: {value}")
                        if numeric_parts:
                            results.append("; ".join(numeric_parts))

        for blob in email_context.get("raw_text_blobs") or []:
            text = str(blob)
            for match in re.findall(r"(?:\$\s*)?\d[\d,]*(?:\.\d+)?%?", text):
                if len(results) >= 8:
                    break
                results.append(match)
            if len(results) >= 8:
                break

        if not results:
            results.append("No numeric facts extracted")
        return results

    @staticmethod
    def _extract_risks(email_context: dict) -> list[str]:
        risks: list[str] = []
        keywords = ("risk", "blocker", "issue", "delay", "concern", "dependency")
        for blob in email_context.get("raw_text_blobs") or []:
            text = str(blob)
            sentences = re.split(r"[\n\.!?]", text)
            for sentence in sentences:
                normalized = sentence.strip().lower()
                if normalized and any(word in normalized for word in keywords):
                    risks.append(sentence.strip())
                    if len(risks) >= 5:
                        return risks
        return risks or ["No explicit blockers detected in ingested emails"]

    @staticmethod
    def _extract_timeline_items(email_context: dict) -> list[str]:
        timeline: list[str] = []
        pattern = re.compile(r"\b(Q[1-4]|\d{4}|\w+\s+\d{1,2},\s*\d{4}|\d{4}-\d{2}-\d{2})\b", re.IGNORECASE)
        for blob in email_context.get("raw_text_blobs") or []:
            text = str(blob)
            for match in pattern.findall(text):
                timeline.append(str(match))
                if len(timeline) >= 6:
                    return timeline
        return timeline or ["No timeline markers extracted"]

    @staticmethod
    def _extract_team_updates(projects_context: list[dict], email_context: dict) -> list[str]:
        updates: list[str] = []
        for project in projects_context[:5]:
            updates.append(f"{project.get('department') or 'Team'}: {project.get('name') or 'Project'}")

        for blob in email_context.get("raw_text_blobs") or []:
            text = str(blob)
            subject_match = re.search(r"Subject:\s*(.+)", text)
            sender_match = re.search(r"Sender:\s*(.+)", text)
            if subject_match:
                sender = sender_match.group(1).strip() if sender_match else "unknown"
                updates.append(f"{sender}: {subject_match.group(1).strip()}")
            if len(updates) >= 6:
                break

        return updates or ["No team updates found"]

    @staticmethod
    def _extract_financial_facts(email_context: dict) -> list[str]:
        facts: list[str] = []
        keywords = ("revenue", "cost", "budget", "profit", "loss", "margin", "expense")
        for blob in email_context.get("raw_text_blobs") or []:
            text = str(blob)
            lower = text.lower()
            if any(word in lower for word in keywords):
                lines = [line.strip() for line in text.splitlines() if line.strip()]
                for line in lines:
                    if any(word in line.lower() for word in keywords) or re.search(r"\$\s*\d", line):
                        facts.append(line)
                        if len(facts) >= 6:
                            return facts
        return facts or ["No financial facts extracted"]

    @staticmethod
    def _build_project_summary(projects_context: list[dict]) -> str:
        if not projects_context:
            return "No projects selected"
        names = [str(item.get("name") or "Unnamed") for item in projects_context[:5]]
        suffix = "" if len(projects_context) <= 5 else f" (+{len(projects_context) - 5} more)"
        return ", ".join(names) + suffix

    def _replacement_map(self, projects_context: list[dict], email_context: dict) -> dict[str, str]:
        summary = self._summarize_email_context(email_context)
        result = {
            "project_count": str(len(projects_context)),
            "project_names": self._build_project_summary(projects_context),
            **summary,
        }
        return result

    def _slide_payload(self, *, slide_type: str, projects_context: list[dict], email_context: dict) -> dict[str, str]:
        summary_map = self._replacement_map(projects_context, email_context)
        risks = self._extract_risks(email_context)
        numeric_facts = self._extract_numeric_facts(email_context)
        timeline_items = self._extract_timeline_items(email_context)
        team_updates = self._extract_team_updates(projects_context, email_context)
        financial_facts = self._extract_financial_facts(email_context)

        base = {
            "title": "Executive Summary",
            "body_text": summary_map["summary"],
            "metric_value": f"Emails: {summary_map['email_count']}",
            "chart_data": " | ".join(numeric_facts[:3]),
            "image": f"Images extracted: {summary_map['image_count']}",
            "table": f"Tables extracted: {summary_map['table_count']}",
            "project_risks": "\n".join(risks[:4]),
            "next_steps": "\n".join(f"- {item}" for item in timeline_items[:4]),
            "exec_summary_points": "\n".join(f"• {item}" for item in team_updates[:4]),
            "kpi_revenue": numeric_facts[0],
            "financial_summary_table": "\n".join(financial_facts[:4]),
        }

        routed = {
            "EXEC_SUMMARY": {
                **base,
                "title": "Executive Summary",
                "body_text": f"Projects: {summary_map['project_names']}\n{summary_map['summary']}",
            },
            "PROJECT_STATUS": {
                **base,
                "title": "Project Status",
                "body_text": "\n".join(self._extract_team_updates(projects_context, email_context)[:4]),
            },
            "KPI_METRICS": {
                **base,
                "title": "KPI Metrics",
                "metric_value": numeric_facts[0],
                "chart_data": " | ".join(numeric_facts[:5]),
            },
            "RISKS_BLOCKERS": {
                **base,
                "title": "Risks & Blockers",
                "body_text": "\n".join(risks[:5]),
                "project_risks": "\n".join(risks[:5]),
            },
            "ROADMAP": {
                **base,
                "title": "Roadmap",
                "body_text": "\n".join(f"Phase {index + 1}: {item}" for index, item in enumerate(timeline_items[:4])),
                "next_steps": "\n".join(f"Step {index + 1}: {item}" for index, item in enumerate(timeline_items[:4])),
            },
            "TEAM_UPDATES": {
                **base,
                "title": "Team Updates",
                "body_text": "\n".join(team_updates[:6]),
                "exec_summary_points": "\n".join(f"• {item}" for item in team_updates[:6]),
            },
            "TIMELINE": {
                **base,
                "title": "Timeline",
                "body_text": " -> ".join(timeline_items[:6]),
                "next_steps": " -> ".join(timeline_items[:6]),
            },
            "FINANCIALS": {
                **base,
                "title": "Financials",
                "metric_value": financial_facts[0],
                "table": "\n".join(financial_facts[:6]),
                "kpi_revenue": financial_facts[0],
                "financial_summary_table": "\n".join(financial_facts[:6]),
            },
            "CUSTOM": base,
        }
        return routed.get(slide_type, base)

    @staticmethod
    def _replace_text(original: str, replacement_values: dict[str, str]) -> str:
        updated = original
        for key, value in replacement_values.items():
            updated = updated.replace(f"{{{{{key}}}}}", value)
            updated = updated.replace(f"{{{{ {key} }}}}", value)
        return updated

    def _apply_placeholders(self, presentation: Presentation, template: Template, projects_context: list[dict], email_context: dict) -> None:
        slides = (
            self.db.query(TemplateSlide)
            .filter(TemplateSlide.template_id == template.id)
            .order_by(TemplateSlide.slide_index.asc())
            .all()
        )

        global_replacements = self._replacement_map(projects_context, email_context)

        for slide_row in slides:
            if slide_row.slide_index >= len(presentation.slides):
                continue
            slide = presentation.slides[slide_row.slide_index]
            slide_payload = self._slide_payload(
                slide_type=slide_row.slide_type or "CUSTOM",
                projects_context=projects_context,
                email_context=email_context,
            )
            placeholders = (
                self.db.query(TemplatePlaceholder)
                .filter(TemplatePlaceholder.template_slide_id == slide_row.id)
                .order_by(TemplatePlaceholder.shape_index.asc())
                .all()
            )

            for placeholder in placeholders:
                if placeholder.shape_index >= len(slide.shapes):
                    continue
                shape = slide.shapes[placeholder.shape_index]
                if not getattr(shape, "has_text_frame", False):
                    continue

                value = None
                if placeholder.semantic_role:
                    value = slide_payload.get(placeholder.semantic_role)
                if not value:
                    value = slide_payload.get(placeholder.placeholder_role)
                if not value:
                    value = global_replacements.get(placeholder.placeholder_key)
                if value is None:
                    if placeholder.placeholder_type == "text":
                        value = slide_payload.get("body_text")
                    elif placeholder.placeholder_type == "table":
                        value = slide_payload.get("table")
                    elif placeholder.placeholder_type == "chart":
                        value = slide_payload.get("chart_data")
                    else:
                        continue

                shape.text = self._replace_text(
                    shape.text or "",
                    {
                        placeholder.placeholder_key: value,
                        placeholder.semantic_role or "": value,
                        **slide_payload,
                        **global_replacements,
                    },
                )

    def generate(
        self,
        *,
        job_id: str,
        template: Template,
        projects_context: list[dict],
        email_context: dict,
    ) -> StoredPresentationAsset:
        template_bytes = self._load_template_bytes(template)
        presentation = Presentation(io.BytesIO(template_bytes))

        self._apply_placeholders(
            presentation,
            template,
            projects_context,
            email_context,
        )

        output = io.BytesIO()
        presentation.save(output)
        output_bytes = output.getvalue()

        storage = get_presentation_storage()
        return storage.upload_generated_deck(
            file_bytes=output_bytes,
            filename=f"deck_{job_id}.pptx",
            content_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        )