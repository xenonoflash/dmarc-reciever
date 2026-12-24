"""Обслуживание: ротация raw-кеша (лимит по объёму, старые первыми)."""
import os
import time

from . import config


def cleanup_raw(limit_mb: int = None) -> int:
    """Удаляем самые старые .gz из RAW_DIR, пока суммарный объём <= лимита."""
    limit_mb = limit_mb or config.RAW_CACHE_LIMIT_MB
    files = []
    total = 0
    for name in os.listdir(config.RAW_DIR):
        p = os.path.join(config.RAW_DIR, name)
        if os.path.isfile(p):
            st = os.stat(p)
            files.append((st.st_mtime, st.st_size, p))
            total += st.st_size
    limit = limit_mb * 1024 * 1024
    removed = 0
    for mtime, size, p in sorted(files):  # старые первыми
        if total <= limit:
            break
        try:
            os.remove(p)
            removed += 1
            total -= size
        except OSError:
            pass
    return removed
