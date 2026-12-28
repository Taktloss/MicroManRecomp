"""One process beside the server for work that takes seconds, so that the page still gets its answers meanwhile."""
import multiprocessing
import os
import signal
import threading

from .sprache import T


class Gone(Exception):
    """The process ended before it had an answer, twice, or was closed."""


def _run(work, pipe):
    signal.signal(signal.SIGINT, signal.SIG_IGN)            # Ctrl+C is for the server, which then ends this one
    if hasattr(os, "nice"):
        os.nice(5)
    while True:
        try:
            args = pipe.recv()
        except (EOFError, OSError):
            return
        try:
            answer = True, work(*args)
        except Exception as e:
            answer = False, "%s: %s" % (type(e).__name__, e)
        pipe.send(answer)


class Aside:
    def __init__(self, work):
        """work: a function that another process can import."""
        self._work, self._process, self._pipe, self._closed = work, None, None, False
        self._one, self._state = threading.Lock(), threading.Lock()

    def ask(self, *args):
        """work(*args), computed there; one after the other. RuntimeError for what went wrong in it, Gone."""
        with self._one:
            for _ in range(2):
                try:
                    pipe = self._started()
                    pipe.send(args)
                    fine, answer = pipe.recv()
                except (EOFError, OSError):
                    self._end()
                    continue
                if not fine:
                    raise RuntimeError(answer)
                return answer
        raise Gone(T("Der Rechenprozess ist abgebrochen."))

    def _started(self):
        with self._state:
            if self._closed:
                raise Gone(T("Der Editor ist zu."))
            if self._process is None:
                spawn = multiprocessing.get_context("spawn")
                self._pipe, there = spawn.Pipe()
                self._process = spawn.Process(target=_run, args=(self._work, there), daemon=True)
                self._process.start()
                there.close()
            return self._pipe

    def _end(self):
        with self._state:
            if self._process is not None:
                self._process.terminate()
                self._process.join()
                self._process = None

    def close(self):
        self._closed = True
        self._end()
