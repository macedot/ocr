from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field


@dataclass
class Job:
    job_id: str
    created_at: float = field(default_factory=time.time)
    finished: bool = False


class JobRegistry:
    def __init__(self, max_concurrent: int) -> None:
        self._sem = asyncio.Semaphore(max_concurrent)
        self._jobs: dict[str, Job] = {}

    def register(self) -> Job:
        job = Job(job_id=uuid.uuid4().hex[:12])
        self._jobs[job.job_id] = job
        return job

    def finish(self, job_id: str) -> None:
        if job := self._jobs.get(job_id):
            job.finished = True

    def active_count(self) -> int:
        return sum(1 for j in self._jobs.values() if not j.finished)

    @property
    def semaphore(self) -> asyncio.Semaphore:
        return self._sem
