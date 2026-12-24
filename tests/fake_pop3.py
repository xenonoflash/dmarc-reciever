"""Эмулятор POP3-сервера для теста сборщика без реального ящика.
Минимальный диалект: USER/PASS/LIST/UIDL/RETR/DELE/RSET/NOOP/QUIT.
"""
import socketserver
import threading


class FakePOP3(threading.Thread):
    """messages: список bytes (письма); после QUIT применяется DELE -> self.deleted."""

    def __init__(self, messages, port=0):
        self.messages = list(messages)
        self.deleted = []

        outer = self

        class Handler(socketserver.StreamRequestHandler):
            def send(self, line):
                self.wfile.write(line + b'\r\n')

            def handle(self):
                self.send(b'+OK fake dmarc pop3 ready')
                marks = set()
                while True:
                    raw = self.rfile.readline()
                    if not raw:
                        break
                    cmd = raw.decode('latin1').strip()
                    up = cmd.upper()
                    if up.startswith('USER') or up.startswith('PASS'):
                        self.send(b'+OK')
                    elif up.startswith('LIST'):
                        self.send(b'+OK %d messages' % len(outer.messages))
                        for i, m in enumerate(outer.messages, 1):
                            if i not in marks:
                                self.send(('%d %d' % (i, len(m))).encode())
                        self.send(b'.')
                    elif up.startswith('UIDL'):
                        self.send(b'+OK')
                        for i, m in enumerate(outer.messages, 1):
                            if i not in marks:
                                self.send(('%d uid-%d' % (i, i)).encode())
                        self.send(b'.')
                    elif up.startswith('RETR'):
                        num = int(cmd.split()[1])
                        self.send(b'+OK')
                        self.wfile.write(outer.messages[num - 1] + b'\r\n')
                        self.send(b'.')
                    elif up.startswith('DELE'):
                        marks.add(int(cmd.split()[1]))
                        self.send(b'+OK')
                    elif up.startswith('RSET'):
                        marks.clear()
                        self.send(b'+OK')
                    elif up.startswith('NOOP'):
                        self.send(b'+OK')
                    elif up.startswith('QUIT'):
                        outer.deleted.extend(sorted(marks))
                        self.send(b'+OK bye')
                        break
                    else:
                        self.send(b'-ERR unknown')

        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        srv = Server(('127.0.0.1', port), Handler)
        self.port = srv.server_address[1]
        self._srv = srv
        super().__init__(target=srv.serve_forever, kwargs={'poll_interval': 0.1}, daemon=True)
        self.start()

    def stop(self):
        self._srv.shutdown()
        self._srv.server_close()
