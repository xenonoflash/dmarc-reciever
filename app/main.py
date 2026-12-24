"""Точка входа контейнера: init БД, фоновые потоки (poller, enrich), uvicorn."""
import threading

import uvicorn

from . import config, db, enrich, poller, web


def main():
    db.init_db()
    enrich.start()
    threading.Thread(target=poller.poll_loop, name='poller', daemon=True).start()
    uvicorn.run(web.app, host=config.LISTEN_HOST, port=config.LISTEN_PORT, log_level='warning')


if __name__ == '__main__':
    main()
