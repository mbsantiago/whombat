"""Commands for managing Whombat datasets."""

import asyncio
import json

from cyclopts import App

from whombat import api
from whombat.cli.common import Common

app = App(name="datasets", help="Manage Whombat datasets.")


@app.command
def rotate_storage_secrets(*, common: Common | None = None) -> None:
    """Re-encrypt stored dataset credentials with the primary key.

    The operation reports row-level failures without displaying credentials.
    Successful rotations are committed even when another row fails.
    """
    settings = (common or Common()).settings

    async def rotate():
        async with api.create_session(settings=settings) as session:
            report = await api.datasets.rotate_storage_secrets(session)
            await session.commit()
            return report

    report = asyncio.run(rotate())
    print(json.dumps(report.to_dict(), indent=2))
    if report.failed:
        raise SystemExit(1)
