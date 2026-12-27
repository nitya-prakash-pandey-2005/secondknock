"""The worker: everything that happens without a request.

    python -m secondknock.workers.main

    newest       every 2 minutes    the end of the courier's list of failed deliveries
    sweep        about 4 a minute   one page of the whole list; all of it in 10 minutes
    recover      every 10 seconds   courier writes that a request could not finish
    timers       every minute       reminders, calls, hand-overs, messages that were never answered
    simulated    every minute       the demo's scripted customers, if they are switched on
    old keys     every hour         forget the evaluators' courier keys after a day
    old sessions every hour         delete the desk's logins after a day
    old texts    every hour         delete what customers wrote, and their names and addresses,
                                    after KEEP_CUSTOMER_DATA_DAYS
    telegram     all the time       what customers write there, and what we have to say, if
                                    there is a bot
    whatsapp     every 4 seconds    one message to a customer there, if there is a Twilio account
    beat         every 10 seconds   the sign of life for Docker

One worker is enough. A second one by mistake only does the same work again: the engine starts
each conversation once, sends each reminder once and writes each decision once.

Every courier call from here has background priority. So the worker, and whatever else runs in
the background, makes at most 20 calls in any 62 seconds, however much there is to do.
"""

import asyncio
import logging
import signal
import uuid
from collections.abc import Callable, Coroutine
from contextlib import suppress
from datetime import timedelta
from enum import StrEnum
from typing import Any

import httpx
from pydantic import ValidationError
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.channels.telegram import Telegram
from secondknock.channels.telegram_bot import Bot, make_bot
from secondknock.channels.twilio import make_twilio
from secondknock.channels.whatsapp import SEND_EVERY_SECONDS, Outbox
from secondknock.config import Settings
from secondknock.conversation.couriers import Couriers, Times
from secondknock.conversation.engine import Engine
from secondknock.conversation.forget import forget_old
from secondknock.db.engine import create_engine, session_factory
from secondknock.db.models import Session
from secondknock.ingest.background import (
    SharedKey,
    background_engine,
    own_tenants,
    refuse_a_shared_key,
)
from secondknock.ingest.intake import Intake
from secondknock.ingest.poller import NEWEST_EVERY_SECONDS, Poller
from secondknock.safety.logging import configure_logging
from secondknock.tms.client import open_http
from secondknock.understanding.llm import LlmProvider, NoProvider, make_provider
from secondknock.voice.recogniser import has_key
from secondknock.workers import health
from secondknock.workers.jobs import Job, run_jobs
from secondknock.workers.simulated import SimulatedCustomers
from secondknock.workers.timers import Timers

# Docker waits 35 seconds before it kills us.
GRACE_SECONDS = 25.0
DATABASE_RETRY_SECONDS = 5.0
# A login lives 12 hours at most, so after a day nobody can use it any more.
SESSIONS_KEPT = timedelta(hours=24)

_log = logging.getLogger(__name__)


class WorkerEvent(StrEnum):
    STARTED = "worker_started"
    STOPPED = "worker_stopped"
    NO_DATABASE = "worker_no_database"
    TENANT_FAILED = "worker_tenant_failed"
    APPLY_FAILED = "worker_apply_failed"
    TEXTS_DELETED = "worker_texts_deleted"


class JobName(StrEnum):
    NEWEST = "newest"
    SWEEP = "sweep"
    RECOVER = "recover"
    TIMERS = "timers"
    SIMULATED = "simulated"
    OLD_KEYS = "old_keys"
    OLD_SESSIONS = "old_sessions"
    OLD_TEXTS = "old_texts"
    TELEGRAM_IN = "telegram_in"
    TELEGRAM_OUT = "telegram_out"
    OLD_TELEGRAM = "old_telegram"
    WHATSAPP_OUT = "whatsapp_out"
    OLD_WHATSAPP = "old_whatsapp"
    BEAT = "beat"


class Worker:
    def __init__(
        self,
        settings: Settings,
        db: AsyncEngine,
        http: httpx.AsyncClient,
        provider: LlmProvider,
        times: Times | None = None,
        bot: Bot | None = None,
        whatsapp: Outbox | None = None,
    ) -> None:
        self._db = db
        self._texts_kept = timedelta(days=settings.keep_customer_data_days)
        self.engine = background_engine(settings, db, http, provider, times)
        self.intake = Intake(db, self.engine, timedelta(hours=settings.new_failure_hours))
        self.timers = Timers(
            db,
            self.engine,
            timedelta(minutes=settings.reminder_after_minutes),
            timedelta(minutes=settings.handover_after_minutes),
            calls_on=has_key(settings),
        )
        self.simulated: SimulatedCustomers | None = None
        if settings.simulate_customers:
            self.simulated = SimulatedCustomers(
                db,
                # Without a language model: they must not use up the budget of real customers.
                background_engine(settings, db, http, NoProvider(), times),
                settings.simulated_per_day,
                settings.simulated_fresh_per_day,
            )
        self.telegram: Telegram | None = None
        if bot:
            # Somebody waits for these answers, so its courier calls do not go to the back.
            engine = Engine(db, Couriers(settings, db, http, times), provider)
            self.telegram = Telegram(db, engine, bot)
        self.whatsapp = whatsapp
        self._pollers: dict[uuid.UUID, Poller] = {}

    def jobs(self) -> list[Job]:
        jobs = [
            Job(JobName.NEWEST, self.newest, every=NEWEST_EVERY_SECONDS, longest=600),
            Job(JobName.SWEEP, self.sweep, every=60, longest=600),
            Job(JobName.RECOVER, self.recover, every=10, longest=900),
            Job(JobName.TIMERS, self.timers.run, every=60, longest=600),
            Job(JobName.OLD_KEYS, self.forget_old_keys, every=3600, longest=60),
            Job(JobName.OLD_SESSIONS, self.delete_old_sessions, every=3600, longest=60),
            Job(JobName.OLD_TEXTS, self.delete_old_texts, every=3600, longest=600),
            Job(JobName.BEAT, self.beat, every=health.BEAT_SECONDS, longest=5),
        ]
        if self.simulated:
            jobs.append(Job(JobName.SIMULATED, self.simulated.run, every=60, longest=600))
        if self.telegram:
            jobs += [
                Job(JobName.TELEGRAM_IN, self.telegram.receive, every=0, longest=120),
                Job(JobName.TELEGRAM_OUT, self.telegram.deliver, every=2, longest=120),
                Job(
                    JobName.OLD_TELEGRAM, self.telegram.forget_unused_codes, every=3600, longest=60
                ),
            ]
        if self.whatsapp:
            forget = self.whatsapp.forget_unused_codes
            jobs += [
                Job(
                    JobName.WHATSAPP_OUT,
                    self.whatsapp.deliver,
                    every=SEND_EVERY_SECONDS,
                    longest=60,
                ),
                Job(JobName.OLD_WHATSAPP, forget, every=3600, longest=60),
            ]
        return jobs

    async def newest(self) -> None:
        await self._each_poller(Poller.newest)

    async def sweep(self) -> float | None:
        pauses = await self._each_poller(Poller.sweep)
        return max(pauses, default=None)

    async def _each_poller[T](self, step: Callable[[Poller], Coroutine[Any, Any, T]]) -> list[T]:
        """One step for each of our tenants. A tenant in trouble does not stop the others."""
        results = []
        for tenant_id in await own_tenants(self._db):
            if tenant_id not in self._pollers:
                self._pollers[tenant_id] = Poller(tenant_id, self.engine, self.intake)
            try:
                results.append(await step(self._pollers[tenant_id]))
            except Exception:
                _log.exception(WorkerEvent.TENANT_FAILED, extra={"tenant_id": tenant_id})
        return results

    async def recover(self) -> None:
        async for report in self.engine.outbox.recover(self.engine.background_client):
            try:
                await self.engine.apply(report)
            except Exception:
                # It comes again in the next pass.
                extra = {
                    "tenant_id": report.tenant_id,
                    "conversation_id": report.conversation_id,
                }
                _log.exception(WorkerEvent.APPLY_FAILED, extra=extra)

    async def forget_old_keys(self) -> None:
        await self.engine.couriers.delete_old_keys()

    async def delete_old_sessions(self) -> None:
        before = self.engine.couriers.times.clock.now() - SESSIONS_KEPT
        async with session_factory(self._db).begin() as session:
            await session.execute(delete(Session).where(Session.created_at < before))

    async def delete_old_texts(self) -> None:
        now = self.engine.couriers.times.clock.now()
        if count := await forget_old(session_factory(self._db), now - self._texts_kept, now):
            _log.info(WorkerEvent.TEXTS_DELETED, extra={"count": count})

    async def beat(self) -> None:
        health.beat()


async def _check_tenants(settings: Settings, db: AsyncEngine, stop: asyncio.Event) -> None:
    """Raises SharedKey. After a restart of the server the database may need a moment."""
    while not stop.is_set():
        health.beat()
        try:
            async with asyncio.timeout(10):
                return await refuse_a_shared_key(settings, db)
        except SharedKey:
            raise
        except Exception:
            _log.exception(WorkerEvent.NO_DATABASE)
        with suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), DATABASE_RETRY_SECONDS)


async def work(settings: Settings, stop: asyncio.Event) -> None:
    db = create_engine(settings.database_url.get_secret_value())
    try:
        await _check_tenants(settings, db, stop)
        # Without the proxy settings of the environment: they could send the text elsewhere.
        async with open_http(settings) as http, httpx.AsyncClient(trust_env=False) as others:
            provider, bot = make_provider(settings, others), make_bot(settings, others)
            twilio, whatsapp = make_twilio(settings), None
            if twilio:
                whatsapp = Outbox(db, Couriers(settings, db, http), twilio, others)
            worker = Worker(settings, db, http, provider, bot=bot, whatsapp=whatsapp)
            await run_jobs(worker.jobs(), stop, grace=GRACE_SECONDS)
    finally:
        await db.dispose()
        health.FILE.unlink(missing_ok=True)


async def _run(settings: Settings) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for name in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(name, stop.set)
    _log.info(WorkerEvent.STARTED)
    await work(settings, stop)
    _log.info(WorkerEvent.STOPPED)


def main() -> None:
    configure_logging()
    try:
        settings = Settings()
    except ValidationError as error:
        names = sorted({str(problem["loc"][0]).upper() for problem in error.errors()})
        raise SystemExit(f"Missing or invalid settings: {', '.join(names)}") from None
    try:
        asyncio.run(_run(settings))
    except SharedKey as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
