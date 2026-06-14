"""
Celery configuration and tasks
"""
import os
import asyncio
from datetime import datetime
from celery import Celery
from celery.signals import task_prerun, task_postrun

from backend.core.config import settings

# Configure Celery
celery_app = Celery(
    "crime_mapper",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["backend.workers.celery_app"]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=1800,
    worker_prefetch_multiplier=1,
    task_always_eager=True,  # Run tasks synchronously for local setup without Redis
    task_eager_propagates=True,
)


@task_prerun.connect
def task_started_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **extras):
    print(f"Starting task {task.name} [{task_id}]")


@task_postrun.connect
def task_completed_handler(sender=None, task_id=None, task=None, retval=None, state=None, **extras):
    print(f"Completed task {task.name} [{task_id}] with state {state}")


import logging

logger = logging.getLogger(__name__)

# ... (rest of the file is the same)

@celery_app.task(bind=True, max_retries=3)
def run_osint_investigation(self, job_id: str, target_type: str, target_value: str, tools: list = None, user_id: str = None):
    """
    Run OSINT investigation as background task
    """
    logger.info(f"Celery task 'run_osint_investigation' started for job_id: {job_id}")
    async def _run():
        from backend.core.database import async_session_maker
        from backend.models.case import OSINTJob
        from sqlalchemy import select
        
        async with async_session_maker() as db:
            try:
                logger.info(f"Looking up OSINTJob with id: {job_id}")
                result = await db.execute(select(OSINTJob).where(OSINTJob.id == job_id))
                job = result.scalar_one_or_none()
                
                if not job:
                    logger.error(f"OSINTJob with id: {job_id} not found in database.")
                    return {"error": "Job not found"}
                
                job.status = "running"
                job.started_at = datetime.utcnow()
                await db.commit()
                logger.info(f"Job {job_id} status updated to 'running'.")
                
                from backend.services.osint_engine import EntityProfiler
                
                profiler = EntityProfiler()
                logger.info(f"Profiling target '{target_value}' of type '{target_type}'")
                
                result_data = await profiler.profile_target(target_type, target_value)
                
                job.status = "completed"
                job.result_data = result_data
                job.completed_at = datetime.utcnow()
                await db.commit()
                logger.info(f"Job {job_id} completed successfully. Result data stored.")
                
                logger.info(f"Storing entities from job {job_id} into graph database.")
                await _store_entities(target_type, target_value, result_data)
                logger.info(f"Entities from job {job_id} stored successfully.")
                
                return result_data
                
            except Exception as e:
                logger.error(f"Celery task for job {job_id} failed: {e}", exc_info=True)
                # Ensure db is not None before trying to use it
                if 'db' in locals() and db:
                    # Reload job object in case of session issues
                    result = await db.execute(select(OSINTJob).where(OSINTJob.id == job_id))
                    job = result.scalar_one_or_none()
                    if job:
                        job.status = "failed"
                        job.error_message = str(e)
                        await db.commit()
                
                raise self.retry(exc=e, countdown=60)
    
    return asyncio.get_event_loop().run_until_complete(_run())


async def _store_entities(target_type: str, target_value: str, result_data: dict):
    """Store discovered entities in Neo4j"""
    from backend.services.graph_builder import CrimeGraphBuilder
    from backend.core.database import neo4j_conn
    from backend.models.graph import EntityNode, Relationship
    
    await neo4j_conn.connect()
    builder = CrimeGraphBuilder(neo4j_conn.driver)
    
    # Core target entity
    entity = EntityNode(
        node_type="DigitalIdentity",
        properties={
            target_type: target_value,
            "discovered_via": "osint_investigation"
        }
    )
    entity_id = await builder.create_entity(entity)
    
    extracted_entities = result_data.get("extracted_entities", {})
    
    for entity_type, values in extracted_entities.items():
        if not values or entity_type in ["modus_operandi", "active_hours"]:
            continue
            
        for value in values:
            if value == target_value:
                continue
                
            related = EntityNode(
                node_type="ExtractedEntity",
                properties={
                    "type": entity_type,
                    "value": value,
                }
            )
            related_id = await builder.create_entity(related)
            
            rel = Relationship(
                source_id=entity_id,
                target_id=related_id,
                rel_type="HAS_IDENTIFIER",
                properties={"confidence": 0.8}
            )
            await builder.create_relationship(rel)