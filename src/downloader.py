import time
import json
from pathlib import Path
from typing import List, Dict, Any, Generator
import httpx

USER_AGENT = "ChessBrilliantCounter/1.0 (Linux x86_64; contact: whysooraj)"

class ChessComDownloader:
    def __init__(self, username: str = "whysooraj", cache_dir: str = "data/archives"):
        self.username = username.lower()
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.base_url = f"https://api.chess.com/pub/player/{self.username}/games"
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=30.0,
            follow_redirects=True
        )

    def _get_with_retry(self, url: str, max_retries: int = 5) -> httpx.Response:
        delay = 2.0
        for attempt in range(max_retries):
            try:
                resp = self.client.get(url)
                if resp.status_code == 200:
                    return resp
                elif resp.status_code == 429:
                    retry_after = resp.headers.get("Retry-After")
                    sleep_time = float(retry_after) if retry_after else delay
                    time.sleep(sleep_time)
                    delay *= 2
                elif resp.status_code == 404:
                    return resp
                else:
                    time.sleep(delay)
                    delay *= 1.5
            except (httpx.RequestError, httpx.TimeoutException) as e:
                if attempt == max_retries - 1:
                    raise
                time.sleep(delay)
                delay *= 2
        raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts.")

    def fetch_archives_list(self) -> List[str]:
        url = f"{self.base_url}/archives"
        resp = self._get_with_retry(url)
        if resp.status_code != 200:
            return []
        data = resp.json()
        return data.get("archives", [])

    def fetch_archive_month(self, archive_url: str, force_refresh: bool = False) -> Dict[str, Any]:
        parts = archive_url.strip("/").split("/")
        year, month = parts[-2], parts[-1]
        cache_file = self.cache_dir / f"{year}_{month}.json"

        # Check cache: don't re-download finished months unless forced
        if cache_file.exists() and not force_refresh:
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        resp = self._get_with_retry(archive_url)
        data = resp.json()
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        # Politeness delay between sequential requests
        time.sleep(0.5)
        return data

    def get_all_games(self, force_refresh_current: bool = True) -> Generator[Dict[str, Any], None, None]:
        archives = self.fetch_archives_list()
        for i, arch in enumerate(archives):
            is_last = (i == len(archives) - 1)
            # Only refresh the current active month if requested
            refresh = is_last and force_refresh_current
            data = self.fetch_archive_month(arch, force_refresh=refresh)
            games = data.get("games", [])
            for game in games:
                yield game
