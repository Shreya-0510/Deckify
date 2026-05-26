from __future__ import annotations

import io
import re
from dataclasses import dataclass

import httpx
from pptx import Presentation
from sqlalchemy.orm import Session

from app.models.template import Template
from app.models.template_placeholder import TemplatePlaceholder
from app.models.template_slide import TemplateSlide


PLACEHOLDER_KEY_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_\-\.]+)\s*\}\}")

SLIDE_TYPE_PRIORITY = [
    "EXEC_SUMMARY",
    "PROJECT_STATUS",
    "KPI_METRICS",
    "RISKS_BLOCKERS",
    "ROADMAP",
    "TEAM_UPDATES",
    "TIMELINE",
    "FINANCIALS",
    "CUSTOM",
]

SLIDE_TYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "EXEC_SUMMARY": ("summary", "overview", "executive", "highlights", "snapshot"),
    "PROJECT_STATUS": ("status", "progress", "health", "on track", "at risk"),
    "KPI_METRICS": ("kpi", "metric", "metrics", "performance", "%", "rate"),
    "RISKS_BLOCKERS": ("risk", "risks", "blocker", "blockers", "issue", "issues", "dependency"),
    "ROADMAP": ("roadmap", "milestone", "milestones", "plan", "next phase"),
    "TEAM_UPDATES": ("team", "owner", "owners", "department", "updates", "people"),
    "TIMELINE": ("timeline", "q1", "q2", "q3", "q4", "week", "month", "date"),
    "FINANCIALS": ("financial", "finance", "revenue", "cost", "budget", "profit", "loss", "$"),
}


@dataclass
class InferenceStats:
    slide_count: int
    placeholder_count: int


class InferenceCancelled(Exception):
    pass


class TemplateInferenceService:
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
    def _extract_key(text: str | None, fallback: str) -> str:
        if text:
            match = PLACEHOLDER_KEY_PATTERN.search(text)
            if match:
                return match.group(1)
        return fallback

    @staticmethod
    def _clean(text: str | None) -> str:
        return (text or "").strip().lower()

    @staticmethod
    def _contains_any(text: str, words: tuple[str, ...]) -> bool:
        return any(word in text for word in words)

    @staticmethod
    def _looks_numeric(text: str) -> bool:
        compact = text.replace(",", "").replace(" ", "")
        return bool(re.search(r"\d", compact)) and bool(re.search(r"[%$€£]|\d", compact))

    def _assert_not_deleted(self, template_id: int) -> None:
        template = self.db.get(Template, template_id)
        if not template or template.deleted_at is not None:
            raise InferenceCancelled(f"Template {template_id} deleted during inference")

    def _cleanup_template_rows(self, template_id: int) -> None:
        existing_slides = self.db.query(TemplateSlide).filter(TemplateSlide.template_id == template_id).all()
        if existing_slides:
            slide_ids = [item.id for item in existing_slides]
            self.db.query(TemplatePlaceholder).filter(TemplatePlaceholder.template_slide_id.in_(slide_ids)).delete(synchronize_session=False)
            self.db.query(TemplateSlide).filter(TemplateSlide.template_id == template_id).delete(synchronize_session=False)
            self.db.flush()

    @staticmethod
    def _extract_title_candidate(slide) -> tuple[str | None, float, int | None]:
        candidates: list[tuple[float, str, int]] = []

        for shape_index, shape in enumerate(slide.shapes):
            if not getattr(shape, "has_text_frame", False):
                continue

            raw_text = (shape.text or "").strip()
            if not raw_text:
                continue

            top = int(getattr(shape, "top", 0))
            height = max(int(getattr(shape, "height", 1)), 1)
            vertical_score = max(0.0, 1.0 - (top / 3_000_000))

            font_sizes = []
            if getattr(shape, "text_frame", None):
                for paragraph in shape.text_frame.paragraphs:
                    for run in paragraph.runs:
                        if run.font and run.font.size:
                            font_sizes.append(float(run.font.size.pt))
            avg_font_size = (sum(font_sizes) / len(font_sizes)) if font_sizes else 18.0
            font_score = min(1.0, avg_font_size / 32.0)

            line_count = len([line for line in raw_text.splitlines() if line.strip()])
            line_penalty = 0.12 * max(0, line_count - 1)
            long_penalty = 0.1 if len(raw_text) > 120 else 0.0
            role_bonus = 0.25 if "title" in (getattr(shape, "name", "") or "").lower() else 0.0
            shape_bonus = 0.12 if height < 900_000 else 0.0

            placeholder_bonus = 0.0
            if getattr(shape, "is_placeholder", False):
                try:
                    placeholder_kind = str(shape.placeholder_format.type).upper()
                    if "TITLE" in placeholder_kind:
                        placeholder_bonus = 0.35
                    elif "SUBTITLE" in placeholder_kind:
                        placeholder_bonus = 0.18
                    else:
                        placeholder_bonus = 0.04
                except Exception:
                    placeholder_bonus = 0.0

            score = max(
                0.0,
                min(
                    1.0,
                    (0.48 * vertical_score)
                    + (0.33 * font_score)
                    + role_bonus
                    + shape_bonus
                    + placeholder_bonus
                    - line_penalty
                    - long_penalty,
                ),
            )
            candidates.append((score, raw_text, shape_index))

        if not candidates:
            return None, 0.0, None

        candidates.sort(key=lambda item: item[0], reverse=True)
        best = candidates[0]
        return best[1], round(best[0], 4), best[2]

    @staticmethod
    def _infer_intent(title: str | None) -> str:
        text = (title or "").lower()
        if any(word in text for word in ["overview", "summary", "intro"]):
            return "overview"
        if any(word in text for word in ["metric", "kpi", "performance"]):
            return "metrics"
        if any(word in text for word in ["risk", "issue", "concern"]):
            return "risks"
        if any(word in text for word in ["roadmap", "timeline", "milestone"]):
            return "roadmap"
        if any(word in text for word in ["blocker", "dependency"]):
            return "blockers"
        if "next" in text:
            return "next_steps"
        return "summary"

    @staticmethod
    def _detect_shape_type(shape) -> str | None:
        if getattr(shape, "has_chart", False):
            return "chart"
        if getattr(shape, "has_table", False):
            return "table"
        shape_name = (getattr(shape, "name", "") or "").lower()
        if "picture" in shape_name or "image" in shape_name:
            return "image"
        if getattr(shape, "has_text_frame", False):
            return "text"
        return None

    def _infer_placeholder_role(
        self,
        *,
        placeholder_type: str,
        shape_name: str,
        text_value: str,
        is_title_shape: bool,
    ) -> str:
        normalized_name = self._clean(shape_name)
        normalized_text = self._clean(text_value)

        if placeholder_type == "image":
            return "image"
        if placeholder_type == "table":
            return "table"
        if placeholder_type == "chart":
            return "chart_data"

        if is_title_shape or "title" in normalized_name:
            return "title"

        if self._contains_any(normalized_text, ("kpi", "metric", "target", "actual", "revenue", "budget")):
            return "metric_value"
        if self._looks_numeric(normalized_text):
            return "metric_value"
        if self._contains_any(normalized_text, ("table", "rows", "columns")):
            return "table"

        return "body_text"

    def _infer_slide_type(
        self,
        *,
        title: str | None,
        label_texts: list[str],
        placeholder_roles: list[str],
        placeholder_types: list[str],
    ) -> tuple[str, float, list[dict]]:
        full_text = " ".join([self._clean(title), *[self._clean(item) for item in label_texts]]).strip()
        scores = {item: 0.0 for item in SLIDE_TYPE_PRIORITY}

        for slide_type, keywords in SLIDE_TYPE_KEYWORDS.items():
            if self._contains_any(full_text, keywords):
                scores[slide_type] += 2.2

        body_count = sum(1 for role in placeholder_roles if role == "body_text")
        metric_count = sum(1 for role in placeholder_roles if role == "metric_value")
        chart_count = sum(1 for kind in placeholder_types if kind == "chart")
        table_count = sum(1 for kind in placeholder_types if kind == "table")

        if body_count >= 3:
            scores["PROJECT_STATUS"] += 1.9
        if metric_count >= 2:
            scores["KPI_METRICS"] += 2.1
        if chart_count > 0:
            scores["KPI_METRICS"] += 2
        if table_count > 0:
            scores["FINANCIALS"] += 1

        if self._contains_any(full_text, ("risk", "blocker", "issue", "dependency")):
            scores["RISKS_BLOCKERS"] += 2
        if self._contains_any(full_text, ("timeline", "milestone", "q1", "q2", "q3", "q4")):
            scores["TIMELINE"] += 2
        if self._contains_any(full_text, ("roadmap", "next step", "phase")):
            scores["ROADMAP"] += 2

        if self._contains_any(full_text, ("financial", "revenue", "budget", "expense", "profit")):
            scores["FINANCIALS"] += 2
        if self._contains_any(full_text, ("team", "owner", "department", "headcount")):
            scores["TEAM_UPDATES"] += 1.6
        if self._contains_any(full_text, ("executive", "leadership", "key takeaway")):
            scores["EXEC_SUMMARY"] += 1.8

        best = "CUSTOM"
        best_score = -1.0
        for slide_type in SLIDE_TYPE_PRIORITY:
            score = scores.get(slide_type, 0)
            if score > best_score:
                best = slide_type
                best_score = score

        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        top_three = ranked[:3]
        total = sum(max(item[1], 0.0) for item in top_three)
        candidates = []
        for label, score in top_three:
            confidence = (score / total) if total > 0 else 0.0
            candidates.append({"type": label, "score": round(score, 4), "confidence": round(confidence, 4)})

        if best_score <= 0.55:
            return "CUSTOM", round(max(best_score, 0.0), 4), candidates
        return best, round(best_score, 4), candidates

    def _infer_semantic_role(
        self,
        *,
        slide_type: str,
        placeholder_role: str,
        text_value: str,
        previous_text: str,
    ) -> tuple[str | None, float, str | None]:
        text = self._clean(text_value)
        prev = self._clean(previous_text)
        merged = f"{prev} {text}".strip()

        if slide_type == "RISKS_BLOCKERS" and self._contains_any(merged, ("risk", "blocker", "issue", "dependency", "mitigation")):
            return "project_risks", 0.9, "slide_type+keywords"

        if self._contains_any(merged, ("next steps", "action items", "todo", "next action")):
            return "next_steps", 0.88, "keywords"

        if slide_type == "EXEC_SUMMARY" and (placeholder_role in {"body_text", "title"} or "•" in text_value or "-" in text_value):
            return "exec_summary_points", 0.83, "slide_type+bullet_pattern"

        if slide_type in {"KPI_METRICS", "FINANCIALS"} and self._contains_any(merged, ("revenue", "arr", "mrr", "sales")):
            return "kpi_revenue", 0.9, "slide_type+keywords"

        if slide_type == "FINANCIALS" and placeholder_role in {"table", "body_text"}:
            return "financial_summary_table", 0.8, "slide_type+layout"

        return None, 0.0, None

    @staticmethod
    def _extract_chart_metadata(shape) -> tuple[str | None, int | None, str | None]:
        if not getattr(shape, "has_chart", False):
            return None, None, None
        try:
            chart = shape.chart
            chart_type = str(chart.chart_type).split(".")[-1] if getattr(chart, "chart_type", None) is not None else "UNKNOWN"
            series_count = len(chart.series) if getattr(chart, "series", None) is not None else None
            axes_expectation = "x_y" if getattr(chart, "has_legend", False) or series_count else "categorical"
            return chart_type, series_count, axes_expectation
        except Exception:
            return "UNKNOWN", None, None

    @staticmethod
    def _extract_table_metadata(shape) -> tuple[int | None, int | None, bool | None]:
        if not getattr(shape, "has_table", False):
            return None, None, None
        try:
            table = shape.table
            rows = len(table.rows)
            cols = len(table.columns)
            has_header = False
            if rows > 0:
                first_row_text = " ".join((cell.text or "") for cell in table.rows[0].cells).strip()
                has_header = bool(first_row_text)
            return rows, cols, has_header
        except Exception:
            return None, None, None

    def infer(self, template: Template) -> InferenceStats:
        self._assert_not_deleted(template.id)
        file_bytes = self._load_template_bytes(template)
        presentation = Presentation(io.BytesIO(file_bytes))

        self._cleanup_template_rows(template.id)

        placeholder_count = 0

        for slide_index, slide in enumerate(presentation.slides):
            self._assert_not_deleted(template.id)

            inferred_title, title_confidence, title_shape_index = self._extract_title_candidate(slide)

            inferred_intent = self._infer_intent(inferred_title)

            pending_placeholders: list[dict] = []
            collected_roles: list[str] = []
            collected_types: list[str] = []
            collected_texts: list[str] = []

            type_counters: dict[str, int] = {"text": 0, "image": 0, "chart": 0, "table": 0}

            previous_text = ""
            for shape_index, shape in enumerate(slide.shapes):
                placeholder_type = self._detect_shape_type(shape)
                if not placeholder_type:
                    continue

                type_counters[placeholder_type] = type_counters.get(placeholder_type, 0) + 1
                shape_name = getattr(shape, "name", None) or ""
                text_value = ""
                if getattr(shape, "has_text_frame", False):
                    text_value = shape.text or ""

                is_title_shape = title_shape_index is not None and shape_index == title_shape_index
                placeholder_role = self._infer_placeholder_role(
                    placeholder_type=placeholder_type,
                    shape_name=shape_name,
                    text_value=text_value,
                    is_title_shape=is_title_shape,
                )

                chart_type, series_count, axes_expectation = self._extract_chart_metadata(shape)
                table_rows, table_columns, table_has_header = self._extract_table_metadata(shape)

                key = self._extract_key(
                    text_value,
                    fallback=f"slide_{slide_index}_{placeholder_role}_{type_counters[placeholder_type]}",
                )

                pending_placeholders.append(
                    {
                        "shape_name": shape_name or None,
                        "shape_index": shape_index,
                        "placeholder_key": key,
                        "placeholder_type": placeholder_type,
                        "placeholder_role": placeholder_role,
                        "chart_type": chart_type,
                        "series_count": series_count,
                        "axes_expectation": axes_expectation,
                        "table_rows": table_rows,
                        "table_columns": table_columns,
                        "table_has_header": table_has_header,
                        "x": int(getattr(shape, "left", 0)),
                        "y": int(getattr(shape, "top", 0)),
                        "width": int(getattr(shape, "width", 0)),
                        "height": int(getattr(shape, "height", 0)),
                        "raw_text": text_value or None,
                    }
                )

                collected_roles.append(placeholder_role)
                collected_types.append(placeholder_type)
                if text_value:
                    collected_texts.append(text_value)
                previous_text = text_value

            slide_type, type_confidence, type_candidates = self._infer_slide_type(
                title=inferred_title,
                label_texts=collected_texts,
                placeholder_roles=collected_roles,
                placeholder_types=collected_types,
            )

            slide_row = TemplateSlide(
                template_id=template.id,
                slide_index=slide_index,
                title=inferred_title,
                title_confidence=title_confidence,
                slide_type=slide_type,
                type_confidence=type_confidence,
                type_candidates=type_candidates,
                intent=inferred_intent,
            )
            self.db.add(slide_row)
            self.db.flush()

            previous_text_for_role = ""
            for record in pending_placeholders:
                semantic_role, role_confidence, source_hint = self._infer_semantic_role(
                    slide_type=slide_type,
                    placeholder_role=record["placeholder_role"],
                    text_value=record["raw_text"] or "",
                    previous_text=previous_text_for_role,
                )

                placeholder = TemplatePlaceholder(
                    template_slide_id=slide_row.id,
                    shape_name=record["shape_name"],
                    shape_index=record["shape_index"],
                    placeholder_key=record["placeholder_key"],
                    placeholder_type=record["placeholder_type"],
                    placeholder_role=record["placeholder_role"],
                    semantic_role=semantic_role,
                    role_confidence=role_confidence,
                    source_hint=source_hint,
                    chart_type=record["chart_type"],
                    series_count=record["series_count"],
                    axes_expectation=record["axes_expectation"],
                    table_rows=record["table_rows"],
                    table_columns=record["table_columns"],
                    table_has_header=record["table_has_header"],
                    x=record["x"],
                    y=record["y"],
                    width=record["width"],
                    height=record["height"],
                    raw_text=record["raw_text"],
                )
                self.db.add(placeholder)
                placeholder_count += 1
                previous_text_for_role = record["raw_text"] or previous_text_for_role

        self.db.commit()
        return InferenceStats(slide_count=len(presentation.slides), placeholder_count=placeholder_count)