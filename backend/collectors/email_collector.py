import asyncio
import logging
from typing import List
from concurrent.futures import ThreadPoolExecutor

from collectors.base_collector import BaseCollector, RawObservation
from user_scanner.core import engine

logger = logging.getLogger("looker.email_collector")

class EmailCollector(BaseCollector):
    def collect(self, email: str) -> List[RawObservation]:
        email = email.strip().lower()
        if not email or "@" not in email:
            return []

        observations = []

        # Gravatar check
        import hashlib
        import requests
        try:
            email_hash = hashlib.md5(email.strip().lower().encode('utf-8')).hexdigest()
            gravatar_url = f"https://www.gravatar.com/avatar/{email_hash}?d=404"
            resp = requests.head(gravatar_url, timeout=3)
            if resp.status_code == 200:
                observations.append(RawObservation(
                    entity_type="email",
                    value=email,
                    source="gravatar",
                    confidence=0.95,
                    evidence_text=f"Gravatar profile picture resolved: {gravatar_url}",
                    raw_payload={
                        "image_url": gravatar_url,
                        "url": f"https://www.gravatar.com/{email_hash}"
                    }
                ))
        except Exception as e:
            logger.warning(f"Gravatar lookup failed: {e}")

        try:
            # Run the asynchronous check_all function inside a new event loop in a worker thread
            # to prevent runtime errors and blocking in the FastAPI/Uvicorn event loop.
            def run_scanner():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(engine.check_all(email, is_email=True))
                finally:
                    loop.close()

            with ThreadPoolExecutor(max_workers=1) as executor:
                scanner_results = executor.submit(run_scanner).result()

            # Process all matching results
            for r in scanner_results:
                if r.status.name == "TAKEN":
                    observations.append(RawObservation(
                        entity_type="email",
                        value=email,
                        source=f"user_scanner::{r.site_name.lower()}",
                        confidence=0.85,
                        evidence_text=f"Email registered on {r.site_name}: {r.url}",
                        raw_payload={
                            "site_name": r.site_name,
                            "url": r.url,
                            "category": r.category,
                            "status": "Registered",
                            "reason": r.reason
                        }
                    ))

            
        except Exception as e:
            logger.error(f"user-scanner email lookup failed: {e}")
        print(observations)
        return observations
