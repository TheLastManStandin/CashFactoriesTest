import asyncio
import json
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import httpx

from ..db import connect
from .importer import failure, parse, replace

root = Path(__file__).parents[1]
sources = json.loads((root / "content/sources.json").read_text())


def seed(db):
    with db:
        db.executemany(
            """INSERT INTO source(id,name,feed_url) VALUES(:id,:name,:feed_url)
            ON CONFLICT(id) DO UPDATE SET feed_url=excluded.feed_url, name=excluded.name""",
            sources,
        )


def refresh_one(settings, source, download):
    try:
        articles = parse(download(source["feed_url"]))
        code = None
    except httpx.TimeoutException:
        code = "timeout"
    except httpx.HTTPStatusError:
        code = "http"
    except (httpx.RequestError, OSError):
        code = "network"
    except (ValueError, LookupError, OverflowError):
        code = "parse"
    stamp = (settings.now or datetime.now(UTC)).astimezone(UTC).isoformat()
    with closing(connect(settings)) as db:
        if code:
            failure(db, source["id"], code, stamp)
        else:
            replace(db, source["id"], articles, stamp)


class Refresh:
    def __init__(self, settings):
        self.settings = settings
        self.active = None
        self.timer = None

    @property
    def busy(self):
        return self.active is not None and not self.active.done()

    async def fetch(self, source):
        if self.settings.mode == "demo":
            path = root.parent / "fixtures/demo" / (source["id"] + ".xml")
            return await asyncio.to_thread(
                refresh_one, self.settings, source, lambda _: path.read_bytes()
            )
        try:
            async with (
                asyncio.timeout(5),
                httpx.AsyncClient(follow_redirects=True, timeout=5) as client,
            ):
                response = await client.get(source["feed_url"])
                response.raise_for_status()
                content = response.content
        except (httpx.HTTPError, TimeoutError) as error:

            def failed(_, exc=error):
                if isinstance(exc, TimeoutError):
                    raise httpx.ReadTimeout("timeout")
                raise exc

            return await asyncio.to_thread(refresh_one, self.settings, source, failed)
        await asyncio.to_thread(refresh_one, self.settings, source, lambda _: content)

    async def cycle(self):
        await asyncio.gather(*(self.fetch(source) for source in sources))

    def start(self):
        if not self.busy:
            self.active = asyncio.create_task(self.cycle())

    async def periodic(self):
        while True:
            await asyncio.sleep(900)
            self.start()

    async def close(self):
        tasks = [task for task in (self.timer, self.active) if task]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
