"""Приймання даних від вузлів."""

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidDataError
from app.models.journal import JournalEntry
from app.models.measurement import MeasurementStatus
from app.models.metric import Metric
from app.models.node import Node
from app.repositories.journal import JournalRepository
from app.repositories.measurement import MeasurementRepository
from app.repositories.metric import MetricRepository
from app.schemas.ingest import IngestResult, MeasurementBatch, NodeJournalEvent, RejectedRecord
from app.services.ingest_records import (
    MAX_CLOCK_SKEW,
    ParsedRecord,
    RecordRejectedError,
    parse_record,
)
from app.services.integrity import translate_conflicts


class IngestService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.metrics = MetricRepository(session)
        self.measurements = MeasurementRepository(session)
        self.journal = JournalRepository(session)

    async def ingest_measurements(
        self, node: Node, batch: MeasurementBatch, now: datetime
    ) -> IngestResult:
        records, rejected = self._parse_batch(batch.records, now)
        accepted = await self._store(node, records)
        node.last_seen_at = now
        node.firmware_version = batch.firmware or node.firmware_version
        await self.session.commit()
        return IngestResult(
            accepted=accepted, duplicates=len(records) - accepted, rejected=rejected
        )

    async def ingest_journal(
        self, node: Node, event: NodeJournalEvent, now: datetime
    ) -> tuple[JournalEntry, bool]:
        """Створює запис або завершує наявний; другий елемент означає, що запис новий."""
        latest_time = event.ended_at or event.started_at
        if latest_time > now + MAX_CLOCK_SKEW:
            raise InvalidDataError("time_in_future", "Час дії в майбутньому")
        entry = await self.journal.find_by_node_start(node.id, event.kind, event.started_at)
        is_new = entry is None
        if entry is None:
            entry = await self._create_entry(node, event)
        elif event.ended_at is not None:
            entry.ended_at = event.ended_at
        node.last_seen_at = now
        await self.session.commit()
        return entry, is_new

    async def _create_entry(self, node: Node, event: NodeJournalEvent) -> JournalEntry:
        entry = JournalEntry(**event.model_dump(), room_id=node.room_id, node_id=node.id)
        with translate_conflicts():
            return await self.journal.add(entry)

    def _parse_batch(
        self, raw_records: list, now: datetime
    ) -> tuple[list[ParsedRecord], list[RejectedRecord]]:
        records, rejected = [], []
        for index, raw in enumerate(raw_records):
            try:
                records.append(parse_record(raw, now))
            except RecordRejectedError as error:
                rejected.append(RejectedRecord(index=index, reason=error.reason))
        return records, rejected

    async def _store(self, node: Node, records: list[ParsedRecord]) -> int:
        """Зберігає записи й повертає, скільки з них додали хоча б один новий рядок."""
        metrics = await self.metrics.map_by_code()
        rows, owners = {}, {}
        for number, record in enumerate(records):
            for metric_code, value in record.values.items():
                key = (metric_code, record.measured_at)
                if key not in rows:
                    rows[key] = self._build_row(
                        node, record.measured_at, metrics[metric_code], value
                    )
                    owners[key] = number
        inserted = await self.measurements.insert_new(list(rows.values()))
        return len({owners[key] for key in inserted})

    def _build_row(self, node: Node, measured_at: datetime, metric: Metric, value: float) -> dict:
        in_range = metric.is_in_range(value)
        return {
            "node_id": node.id,
            "room_id": node.room_id,
            "metric_code": metric.code,
            "measured_at": measured_at,
            "value": value,
            "status": MeasurementStatus.VALID if in_range else MeasurementStatus.FAULTY,
        }
