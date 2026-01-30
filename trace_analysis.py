"""Analyze Swimlane Tasks to determine conditions to run and effects."""

import asyncio
import json
import argparse
import os
from aio_trace.core import get_session, configure, close_session
from aio_trace.tasks import process_tasks
from aio_trace.apps import app_initialize, process_apps
from aio_trace.views import simplify


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Analyze Swimlane Tasks")
    parser.add_argument(
        "--url",
        default=os.getenv("SWIMLANE_URL"),
        help="Swimlane API URL (or set SWIMLANE_URL env var)",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("SWIMLANE_TOKEN"),
        help="Swimlane API token (or set SWIMLANE_TOKEN env var)",
    )
    return parser.parse_args()


async def main():
    """Main program."""
    args = parse_args()

    if not args.url:
        raise ValueError(
            "URL is required. Use --url or set SWIMLANE_URL environment variable."
        )
    if not args.token:
        raise ValueError(
            "Token is required. Use --token or set SWIMLANE_TOKEN environment variable."
        )

    configure(args.url, args.token)

    async with get_session() as session:
        # STEP ONE: We need some App names & ids prior to Task analysis
        await app_initialize(session)

        # STEP TWO: Create the basic Task reports
        task_data = await process_tasks(session)

        # STEP THREE: Augment Task reports with App details (workflow, widgets, buttons)
        await process_apps(session)

        # Optionally, make the machine-readable output more human-friendly
        simplified = [simplify(tr) for tr in task_data]
        print(json.dumps(simplified, indent=2))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    finally:
        asyncio.run(close_session())
