"""APScheduler — automated daily data sync and signal generation."""

import logging
from datetime import date, datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)


class QuantScheduler:
    """Background scheduler for automated data sync and signal generation."""

    def __init__(
        self,
        pipeline=None,
        daily_sync_time: str = "15:30",
        signal_gen_time: str = "15:35",
    ):
        self.scheduler = BackgroundScheduler()
        self.pipeline = pipeline
        self.daily_sync_time = daily_sync_time
        self.signal_gen_time = signal_gen_time
        self._job_ids: list[str] = []
        self._last_results: dict = {}

    def configure(
        self,
        enable_daily_sync: bool = True,
        enable_signal_gen: bool = True,
        enable_weekly_full: bool = True,
    ):
        """Add all configured jobs. Call before start()."""

        if enable_daily_sync:
            hour, minute = self._parse_time(self.daily_sync_time)
            self._job_ids.append(
                self.scheduler.add_job(
                    self._daily_sync_job,
                    trigger=CronTrigger(day_of_week="mon-fri", hour=hour, minute=minute),
                    id="daily_sync",
                    name="Daily incremental data sync",
                    replace_existing=True,
                ).id
            )
            logger.info(f"Scheduled daily sync at {hour:02d}:{minute:02d} Mon-Fri")

        if enable_signal_gen and self.pipeline is not None:
            hour, minute = self._parse_time(self.signal_gen_time)
            self._job_ids.append(
                self.scheduler.add_job(
                    self._signal_gen_job,
                    trigger=CronTrigger(day_of_week="mon-fri", hour=hour, minute=minute),
                    id="signal_gen",
                    name="Generate trading signals",
                    replace_existing=True,
                ).id
            )
            logger.info(f"Scheduled signal generation at {hour:02d}:{minute:02d} Mon-Fri")

        if enable_weekly_full and self.pipeline is not None:
            self._job_ids.append(
                self.scheduler.add_job(
                    self._pipeline_full_sync,
                    trigger=CronTrigger(day_of_week="sat", hour=9, minute=0),
                    id="weekly_full_sync",
                    name="Weekly full data sync",
                    replace_existing=True,
                ).id
            )
            logger.info("Scheduled weekly full sync on Saturday 09:00")

    def start(self):
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("Scheduler started")

    def stop(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")

    @property
    def is_running(self) -> bool:
        return self.scheduler.running

    def get_jobs_status(self) -> list[dict]:
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": str(job.next_run_time) if job.next_run_time else "-",
                "trigger": str(job.trigger),
            })
        return jobs

    def get_last_results(self) -> dict:
        return self._last_results.copy()

    def run_now(self, job_type: str) -> dict:
        """Manually trigger a job."""
        if job_type == "sync":
            return self._daily_sync_job()
        elif job_type == "signals":
            return self._signal_gen_job()
        elif job_type == "full_sync":
            return self._pipeline_full_sync()
        else:
            return {"error": f"Unknown job type: {job_type}"}

    # ── Jobs ─────────────────────────────────────────────

    def _daily_sync_job(self) -> dict:
        logger.info("=== Scheduled: Daily incremental sync ===")
        if self.pipeline is None:
            self._init_pipeline()
        try:
            result = self.pipeline.incremental_sync()
            self._last_results["daily_sync"] = {
                "time": datetime.now().isoformat(),
                "status": "SUCCESS",
                **result,
            }
        except Exception as e:
            logger.error(f"Daily sync failed: {e}", exc_info=True)
            self._last_results["daily_sync"] = {
                "time": datetime.now().isoformat(),
                "status": "FAILED",
                "error": str(e),
            }
        return self._last_results["daily_sync"]

    def _signal_gen_job(self) -> dict:
        logger.info("=== Scheduled: Signal generation ===")
        try:
            from utils.config import load_config
            from strategies.registry import create_active_strategies, scan_all
            from data.storage.repository import SignalRepository

            config = load_config("config")
            strategies = create_active_strategies(config.active_strategies)
            signals = scan_all(strategies)

            repo = SignalRepository()
            repo.expire_old_pending(7)
            models = [s.to_db_model() for s in signals]
            count = repo.save(models)

            self._last_results["signal_gen"] = {
                "time": datetime.now().isoformat(),
                "status": "SUCCESS",
                "signals_generated": count,
                "strategies_used": [s.name for s in strategies],
            }
            logger.info(f"Signal generation: {count} signals from {len(strategies)} strategies")
        except Exception as e:
            logger.error(f"Signal generation failed: {e}", exc_info=True)
            self._last_results["signal_gen"] = {
                "time": datetime.now().isoformat(),
                "status": "FAILED",
                "error": str(e),
            }
        return self._last_results["signal_gen"]

    def _pipeline_full_sync(self) -> dict:
        logger.info("=== Scheduled: Weekly full sync ===")
        if self.pipeline is None:
            self._init_pipeline()
        try:
            result = self.pipeline.full_sync(max_stock_klines=500)
            self._last_results["full_sync"] = {
                "time": datetime.now().isoformat(),
                "status": "SUCCESS",
                **result,
            }
        except Exception as e:
            logger.error(f"Full sync failed: {e}", exc_info=True)
            self._last_results["full_sync"] = {
                "time": datetime.now().isoformat(),
                "status": "FAILED",
                "error": str(e),
            }
        return self._last_results["full_sync"]

    def _init_pipeline(self):
        from data.etl.pipeline import ETLPipeline
        self.pipeline = ETLPipeline()

    @staticmethod
    def _parse_time(t: str) -> tuple[int, int]:
        parts = t.split(":")
        return int(parts[0]), int(parts[1])
