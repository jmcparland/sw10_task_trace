"""aio_trace package initialization and shared logger setup."""

import logging

# Configure and create a shared logger
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Shared logger for the entire package
package_logger = logging.getLogger("aio_trace")

# __all__ = ["initialize", "cleanup", "fetch", "package_logger"]
