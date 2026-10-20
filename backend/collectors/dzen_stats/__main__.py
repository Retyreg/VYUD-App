"""`python -m collectors.dzen_stats` — точка входа сборщика (см. collector.py)."""

import sys

from dotenv import load_dotenv

load_dotenv()  # backend/.env относительно WorkingDirectory, как у tg_stats

from collectors.dzen_stats.collector import main  # noqa: E402 — env раньше импорта

sys.exit(main())
