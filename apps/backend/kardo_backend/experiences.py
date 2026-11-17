from __future__ import annotations

import re
import time
import uuid
from pathlib import Path

from .database import connect
from .security import redact_secrets


class ExperienceError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ExperienceService:
    CONFIDENCE = ("unverified", "observed", "tested", "successful_across_projects", "standard")
    EVIDENCE = {"observation", "test", "deployment", "user_review"}

    def __init__(self, database_path: Path, *, clock=time.time) -> None:
        self.database_path = database_path
        self.clock = clock

    def record(self, *, project_id: str, topic: str, summary: str, outcome: str,
               evidence_kind: str | None, evidence_ref: str | None, provenance: str) -> dict[str, object]:
        if not isinstance(project_id, str) or not 1 <= len(project_id) <= 512:
            raise ExperienceError("experience_project_invalid")
        if not isinstance(topic, str) or not 2 <= len(topic) <= 200:
            raise ExperienceError("experience_topic_invalid")
        if not isinstance(summary, str) or not summary.strip() or len(summary) > 3000:
            raise ExperienceError("experience_summary_invalid")
        if outcome not in {"success", "failure"}:
            raise ExperienceError("experience_outcome_invalid")
        if evidence_kind is not None and evidence_kind not in self.EVIDENCE:
            raise ExperienceError("experience_evidence_kind_invalid")
        if evidence_ref is not None and (not evidence_ref.strip() or len(evidence_ref) > 512):
            raise ExperienceError("experience_evidence_ref_invalid")
        if not isinstance(provenance, str) or not provenance.strip() or len(provenance) > 256:
            raise ExperienceError("experience_provenance_invalid")
        confidence = "unverified" if evidence_kind is None or evidence_ref is None else (
            "observed" if evidence_kind == "observation" else "tested"
        )
        now = int(self.clock())
        experience_id = str(uuid.uuid4())
        with connect(self.database_path) as connection:
            contradictions = connection.execute(
                "SELECT experience_id FROM experience_items WHERE topic=? AND outcome<>?",
                (topic.casefold(), outcome),
            ).fetchall()
            connection.execute(
                "UPDATE experience_items SET stale=1 WHERE project_id=? AND topic=? AND stale=0",
                (project_id, topic.casefold()),
            )
            if contradictions:
                connection.execute("UPDATE experience_items SET conflicted=1 WHERE topic=?", (topic.casefold(),))
            connection.execute(
                """INSERT INTO experience_items
                   (experience_id, project_id, topic, summary, outcome, confidence, evidence_kind,
                    evidence_ref, provenance, conflicted, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (experience_id, project_id, topic.casefold(), redact_secrets(summary.strip()), outcome,
                 confidence, evidence_kind, redact_secrets(evidence_ref) if evidence_ref else None,
                 redact_secrets(provenance),
                 1 if contradictions else 0, now),
            )
            connection.commit()
        return self.get(experience_id)

    def promote(self, topic: str, *, standard_approved: bool = False) -> int:
        if not isinstance(topic, str) or not 2 <= len(topic) <= 200:
            raise ExperienceError("experience_topic_invalid")
        key = topic.casefold()
        if not isinstance(standard_approved, bool):
            raise ExperienceError("experience_standard_approval_invalid")
        with connect(self.database_path) as connection:
            rows = connection.execute(
                """SELECT DISTINCT project_id FROM experience_items WHERE topic=? AND outcome='success'
                   AND confidence IN ('tested', 'successful_across_projects')
                   AND stale=0 AND conflicted=0 AND evidence_ref IS NOT NULL""",
                (key,),
            ).fetchall()
            if len(rows) < 2:
                raise ExperienceError("experience_cross_project_evidence_required")
            target = "standard" if standard_approved else "successful_across_projects"
            cursor = connection.execute(
                """UPDATE experience_items SET confidence=? WHERE topic=? AND outcome='success'
                   AND confidence IN ('tested', 'successful_across_projects')
                   AND stale=0 AND conflicted=0 AND evidence_ref IS NOT NULL""",
                (target, key),
            )
            connection.commit()
            return cursor.rowcount

    def get(self, experience_id: str) -> dict[str, object]:
        with connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT * FROM experience_items WHERE experience_id=?", (experience_id,)
            ).fetchone()
        if row is None:
            raise ExperienceError("experience_not_found")
        return dict(row)

    def search(self, query: str, *, project_id: str, include_shared: bool = False,
               limit: int = 10) -> list[dict[str, object]]:
        if not isinstance(query, str) or not query.strip() or len(query) > 2000:
            raise ExperienceError("experience_query_invalid")
        if not isinstance(project_id, str) or not 1 <= len(project_id) <= 512:
            raise ExperienceError("experience_project_invalid")
        if not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ExperienceError("experience_limit_invalid")
        with connect(self.database_path) as connection:
            rows = connection.execute(
                """SELECT * FROM experience_items WHERE project_id=?
                   OR (?=1 AND outcome='success' AND confidence IN ('successful_across_projects','standard')
                       AND stale=0 AND conflicted=0) ORDER BY created_at DESC""",
                (project_id, int(include_shared)),
            ).fetchall()
        terms = set(re.findall(r"[\w-]{2,}", query.casefold()))
        ranked = []
        for row in rows:
            item = dict(row)
            words = set(re.findall(r"[\w-]{2,}", f"{item['topic']} {item['summary']}".casefold()))
            overlap = terms & words
            if overlap:
                item["score"] = round(len(overlap) / max(1, len(terms)), 4)
                ranked.append(item)
        ranked.sort(key=lambda item: (item["score"], item["created_at"]), reverse=True)
        return ranked[:limit]
