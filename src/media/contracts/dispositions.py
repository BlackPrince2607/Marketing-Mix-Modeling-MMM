"""Back-compat re-export — dispositions now live under ``media.quality``."""

from media.quality.dispositions import (  # noqa: F401
    DISPOSITION_RANK,
    QUARANTINE,
    VALID,
    WARNING,
    rollup_disposition,
)
