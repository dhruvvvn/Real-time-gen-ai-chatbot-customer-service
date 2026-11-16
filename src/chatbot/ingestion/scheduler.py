import logging
from apscheduler.schedulers.background import BackgroundScheduler
from chatbot.db.engine import get_session
from chatbot.db.models import Source
from chatbot.ingestion.pipeline import IngestionPipeline

logger = logging.getLogger(__name__)

class IngestionScheduler:
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.jobs = {}

    @property
    def running(self) -> bool:
        return bool(getattr(self.scheduler, "running", False))

    def start(self):
        self._schedule_active_sources()
        self.scheduler.start()
        logger.info("Ingestion scheduler started.")

    def stop(self):
        if self.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Ingestion scheduler stopped.")

    def _schedule_active_sources(self):
        db = next(get_session())
        try:
            sources = db.query(Source).filter(Source.enabled == True).all()
            for source in sources:
                self._add_job(source)
        except Exception as e:
            logger.error(f"Failed to load sources for scheduling: {e}")
        finally:
            db.close()

    def _add_job(self, source: Source):
        job_id = f"source_{source.id}"
        
        def run_pipeline():
            pipeline = IngestionPipeline(source.id)
            pipeline.run()

        job = self.scheduler.add_job(
            run_pipeline,
            'interval',
            minutes=source.poll_interval_minutes,
            id=job_id,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.jobs[source.id] = job
        logger.info(f"Scheduled ingestion for source {source.id} ('{source.name}') every {source.poll_interval_minutes} minutes.")

scheduler = IngestionScheduler()
