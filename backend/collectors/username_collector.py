import os
import json
import time
import random
import logging
import requests
from pathlib import Path
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed

from collectors.base_collector import BaseCollector, RawObservation

logger = logging.getLogger("looker.username_collector")

# Default fallback sites if we cannot load/download wmn-data.json
FALLBACK_SITES = [
    {
        "name": "GitHub",
        "uri_check": "https://github.com/{account}",
        "e_code": 200,
        "m_code": 404,
        "m_string": "Page not found",
        "category": "coding"
    },
    {
        "name": "Linktree",
        "uri_check": "https://linktr.ee/{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "social"
    },
    {
        "name": "GitLab",
        "uri_check": "https://gitlab.com/{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "coding"
    },
    {
        "name": "PyPI",
        "uri_check": "https://pypi.org/user/{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "coding"
    },
    {
        "name": "DockerHub",
        "uri_check": "https://hub.docker.com/u/{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "coding"
    },
    {
        "name": "Medium",
        "uri_check": "https://medium.com/@{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "writing"
    },
    {
        "name": "Dev.to",
        "uri_check": "https://dev.to/{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "coding"
    },
    {
        "name": "Pinterest",
        "uri_check": "https://www.pinterest.com/{account}/",
        "e_code": 200,
        "m_code": 404,
        "category": "social"
    },
    {
        "name": "Spotify",
        "uri_check": "https://open.spotify.com/user/{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "music"
    },
    {
        "name": "SlideShare",
        "uri_check": "https://www.slideshare.net/{account}",
        "e_code": 200,
        "m_code": 404,
        "category": "corporate"
    }
]

# We limit active checking to a selection of popular, fast, and high-reliability sites
# to prevent checks from taking too long.
TOP_SITES_FILTER = {
    "github", "gitlab", "linktree", "pypi", "dockerhub", "medium", "dev.to", 
    "pinterest", "spotify", "slideshare", "reddit", "twitter", "instagram",
    "behance", "dribbble", "flickr", "patreon", "vimeo", "roblox", "letterboxd",
    "npm", "disqus", "archive.org", "blogger"
}

class UsernameCollector(BaseCollector):
    def __init__(self, cache_dir: str | None = None):
        if cache_dir is None:
            # Resolves to the folder where this script is located: backend/collectors/
            self.cache_dir = Path(__file__).parent
        else:
            self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self.schema_path = self.cache_dir / "wmn-data.json"
        self.schema_url = "https://raw.githubusercontent.com/WebBreacher/WhatsMyName/main/wmn-data.json"
        self.sites = self._load_schema()

        self.user_agents_path = self.cache_dir / "user-agents.txt"
        self.user_agents_url = "https://gist.githubusercontent.com/pzb/b4b6f57144aea7827ae4/raw/cf847b76a142955b1410c8bcef3aabe221a63db1/user-agents.txt"
        self.user_agents = self._load_user_agents()

    def _load_schema(self) -> List[Dict[str, Any]]:
        # Try to download/refresh schema if missing or older than 1 day
        refresh_needed = True
        if self.schema_path.exists():
            age_seconds = time.time() - self.schema_path.stat().st_mtime
            if age_seconds < 86400: # 24 hours
                refresh_needed = False

        if refresh_needed:
            try:
                logger.info(f"Downloading latest WhatsMyName schema from {self.schema_url}...")
                resp = requests.get(self.schema_url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    self.schema_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                    logger.info("Successfully saved WhatsMyName schema.")
            except Exception as e:
                logger.warning(f"Could not download WhatsMyName schema ({e}). Using local cache or fallback.")

        # Load from path if possible
        if self.schema_path.exists():
            try:
                data = json.loads(self.schema_path.read_text(encoding="utf-8"))
                sites_list = data.get("sites", [])
                sites_list = [site for site in sites_list if site.get("name")!="thegatewaypundit" and site.get("name")!="247CTF"]
                if sites_list:
                    return sites_list
            except Exception as e:
                logger.error(f"Error reading local WhatsMyName schema: {e}")

        return FALLBACK_SITES

    def _load_user_agents(self) -> List[str]:
        # Try to download/refresh if missing or older than 7 days
        refresh_needed = True
        if self.user_agents_path.exists():
            age_seconds = time.time() - self.user_agents_path.stat().st_mtime
            if age_seconds < 604800: # 7 days
                refresh_needed = False

        if refresh_needed:
            try:
                logger.info(f"Downloading user agents from {self.user_agents_url}...")
                resp = requests.get(self.user_agents_url, timeout=10)
                if resp.status_code == 200:
                    self.user_agents_path.write_text(resp.text, encoding="utf-8")
                    logger.info("Successfully saved user agents.")
            except Exception as e:
                logger.warning(f"Could not download user agents ({e}). Using fallback list.")

        # Load from path if possible
        if self.user_agents_path.exists():
            try:
                lines = self.user_agents_path.read_text(encoding="utf-8").splitlines()
                # Filter out comments and empty lines
                agents = [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]
                if agents:
                    return agents
            except Exception as e:
                logger.error(f"Error reading local user agents file: {e}")

        return [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/119.0",
        ]

    def _check_site(self, site: Dict[str, Any], username: str) -> RawObservation | None:
        name = site.get("name", "Unknown")
        uri_check = site.get("uri_check", "")
        if not uri_check or "{account}" not in uri_check:
            return None

        url = uri_check.replace("{account}", username)
        uri_pretty = site.get("uri_pretty", "")
        pretty_url = uri_pretty.replace("{account}", username) if uri_pretty else url

        e_code = site.get("e_code")
        m_code = site.get("m_code")
        e_string = site.get("e_string")
        m_string = site.get("m_string")

        # Select random user-agent
        ua = random.choice(self.user_agents) if hasattr(self, "user_agents") and self.user_agents else "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

        headers = {
            "User-Agent": ua,
            "Accept-Language": "en-US,en;q=0.9",
        }
        if "headers" in site and isinstance(site["headers"], dict):
            headers.update(site["headers"])

        post_body = site.get("post_body")

        try:
            if post_body:
                # Format request body and send POST request
                data_payload = post_body.replace("{account}", username)
                resp = requests.post(url, headers=headers, data=data_payload, timeout=3, allow_redirects=True)
            else:
                resp = requests.get(url, headers=headers, timeout=3, allow_redirects=True)
            
            status = resp.status_code
            content = resp.text

            # Assertion checks:
            # 1. If missing status code matches, it doesn't exist
            if m_code is not None and status == int(m_code):
                return None

            # 2. If expected status code is set, it must match
            if e_code is not None and status != int(e_code):
                return None

            # 3. If missing string is present in body, it does not exist
            if m_string and m_string in content:
                return None

            # 4. If expected string is set, it MUST be in the body
            if e_string and e_string not in content:
                return None

            import re
            image_url = None
            real_name = None
            location = None

            # 1. Try to parse response as JSON for API endpoints (e.g. Figma, GitHub APIs)
            json_data = None
            try:
                if content.strip().startswith('{') or content.strip().startswith('['):
                    json_data = json.loads(content)
            except Exception:
                pass

            if json_data:
                def extract_from_json(data):
                    nonlocal image_url, real_name, location
                    if isinstance(data, dict):
                        # Find image url
                        for img_key in ["img_url", "image_url", "avatar_url", "avatar", "profile_image_url"]:
                            if img_key in data and isinstance(data[img_key], str) and data[img_key].startswith("http"):
                                image_url = data[img_key]
                                break
                        if not image_url and "img_urls" in data and isinstance(data["img_urls"], dict):
                            for k_size in ["500_500", "120_120", "original", "large"]:
                                if k_size in data["img_urls"] and isinstance(data["img_urls"][k_size], str) and data["img_urls"][k_size].startswith("http"):
                                    image_url = data["img_urls"][k_size]
                                    break
                        # Find name
                        for name_key in ["name", "display_name", "fullName", "full_name"]:
                            if name_key in data and isinstance(data[name_key], str) and data[name_key].strip():
                                real_name = data[name_key].strip()
                                break
                        # Find location
                        if "location" in data and isinstance(data["location"], str) and data["location"].strip():
                            location = data["location"].strip()

                        for val in data.values():
                            extract_from_json(val)
                    elif isinstance(data, list):
                        for item in data:
                            extract_from_json(item)

                extract_from_json(json_data)

            # 2. HTML fallback if no image/name extracted
            if not image_url:
                og_match = re.search(r'<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)["\']', content)
                if og_match:
                    image_url = og_match.group(1)
                else:
                    tw_match = re.search(r'<meta[^>]*name=["\']twitter:image["\'][^>]*content=["\']([^"\']+)["\']', content)
                    if tw_match:
                        image_url = tw_match.group(1)

            # 3. Extract secondary patterns from text body
            email_pattern = r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b"
            emails_found = sorted(list(set(re.findall(email_pattern, content))))

            raw_payload = {
                "site_name": name,
                "url": pretty_url,
                "uri_check": url,
                "status_code": status,
                "category": site.get("category", "social"),
            }
            if image_url:
                if image_url.startswith("//"):
                    image_url = "https:" + image_url
                raw_payload["image_url"] = image_url
            if real_name:
                raw_payload["real_name"] = real_name
            if location:
                raw_payload["location"] = location
            if emails_found:
                raw_payload["emails"] = emails_found

            evidence_parts = [f"Claimed profile found on {name}: {pretty_url}"]
            if real_name:
                evidence_parts.append(f"Name: {real_name}")
            if location:
                evidence_parts.append(f"Location: {location}")
            if emails_found:
                evidence_parts.append(f"Emails: {', '.join(emails_found)}")

            # If we passed all missing checks and hit success codes:
            return RawObservation(
                entity_type="username",
                value=username,
                source=f"whatsmyname::{name.lower()}",
                confidence=0.9,
                evidence_text=" · ".join(evidence_parts),
                raw_payload=raw_payload
            )

        except Exception:
            # Ignore network timeouts/SSL issues to avoid false positives
            return None

    def collect(self, username: str) -> List[RawObservation]:
        import asyncio
        import threading
        from user_scanner.core import engine

        # Clean the username
        username = username.strip().lstrip("@")
        if not username:
            return []

        # Start user_scanner checks concurrently in a separate thread/loop
        user_scanner_observations = []
        def run_user_scanner():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                # We scan the most useful OSINT categories
                categories = ["social", "community", "creator", "dev", "gaming", "music"]
                tasks = [engine.check_category(cat, username, is_email=False) for cat in categories]
                nested_results = loop.run_until_complete(asyncio.gather(*tasks))
                for sublist in nested_results:
                    for r in sublist:
                        data = r.to_dict()
                        if data.get("status") == "Found":
                            site_name = data.get("site_name", "Unknown")
                            profile_url = data.get("url", "")
                            extra = data.get("extra", {}) or {}
                            
                            image_url = extra.get("image") or extra.get("avatar") or None
                            real_name = extra.get("fullname") or extra.get("name") or extra.get("display_name") or extra.get("screenname") or None
                            loc = extra.get("location") or extra.get("country") or None
                            
                            raw_payload = {
                                "site_name": site_name,
                                "url": profile_url,
                                "uri_check": profile_url,
                                "status_code": 200,
                                "category": data.get("category", "social").lower(),
                            }
                            if image_url:
                                raw_payload["image_url"] = image_url
                            if real_name:
                                raw_payload["real_name"] = real_name
                            if loc:
                                raw_payload["location"] = loc
                            if extra:
                                raw_payload["extra_metadata"] = extra

                            evidence_parts = [f"Claimed profile found on {site_name}: {profile_url}"]
                            if real_name:
                                evidence_parts.append(f"Name: {real_name}")
                            if loc:
                                evidence_parts.append(f"Location: {loc}")
                            if "followers" in extra:
                                evidence_parts.append(f"Followers: {extra['followers']}")

                            user_scanner_observations.append(RawObservation(
                                entity_type="username",
                                value=username,
                                source=f"user_scanner::{site_name.lower()}",
                                confidence=0.95,
                                evidence_text=" · ".join(evidence_parts),
                                raw_payload=raw_payload
                            ))
            except Exception as ex:
                logger.error(f"Error running user_scanner: {ex}")
            finally:
                loop.close()

        scanner_thread = threading.Thread(target=run_user_scanner)
        scanner_thread.start()

        # Scan the entire WhatsMyName database of 500+ websites!
        filtered_sites = self.sites if self.sites else FALLBACK_SITES

        results = []
        # Query all sites concurrently using a large thread pool (80 workers)
        with ThreadPoolExecutor(max_workers=80) as executor:
            future_to_site = {
                executor.submit(self._check_site, site, username): site 
                for site in filtered_sites
            }
            for future in as_completed(future_to_site):
                try:
                    res = future.result()
                    if res:
                        results.append(res)
                except Exception:
                    pass

        # Wait for user_scanner thread to complete
        scanner_thread.join()

        # Merge observations (prioritize user_scanner findings for richer metadata)
        all_obs = user_scanner_observations + results
        seen_sites = set()
        final_results = []
        for obs in all_obs:
            site_key = obs.raw_payload.get("site_name", "").lower()
            if site_key and site_key not in seen_sites:
                seen_sites.add(site_key)
                final_results.append(obs)

        # Write successful links to a text file in the workspace root
        try:
            root_dir = Path(__file__).resolve().parents[2]
            success_file = root_dir / "successful_uris.txt"
            with open(success_file, "a", encoding="utf-8") as f:
                f.write(f"\n--- Scan for '{username}' at {time.strftime('%Y-%m-%d %H:%M:%S')} (username_checker pull ups) ---\n")
                for res in final_results:
                    uri_chk = res.raw_payload.get("uri_check")
                    if uri_chk:
                        f.write(f"{uri_chk}\n")
        except Exception as e:
            logger.error(f"Failed to write successful URIs to file: {e}")

        return final_results

# Keep compatibility with original file exports
def collect_username_hits(username: str, bundle_path: str | None = None) -> list[dict[str, Any]]:
    # Bridge to the new active collector class
    collector = UsernameCollector()
    obs = collector.collect(username)
    return [o.dict() for o in obs]

def normalize_username(value: str) -> str:
    return str(value or "").strip().lstrip("@").lower()

def stable_subject_id(username: str) -> str:
    import hashlib
    digest = hashlib.sha256(normalize_username(username).encode("utf-8")).hexdigest()[:12]
    return f"username::{digest}"
