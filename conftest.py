"""Позволяет запускать тесты из корня репозитория: `pytest backend/tests`.

Каталог backend/ добавляется в sys.path, чтобы импорты `from services import
...` и `from main import app` в backend/tests работали и при запуске pytest
из корня (при запуске из каталога backend это и так работает — cwd уже в
sys.path).
"""

import os
import sys

_BACKEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)