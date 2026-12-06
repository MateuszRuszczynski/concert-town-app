from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections


class ConcurrentActionsMixin:
    def run_concurrently(self, *actions):
        barrier = Barrier(len(actions))

        def worker(action):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return action()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            futures = [pool.submit(worker, action) for action in actions]
            return [future.result(timeout=30) for future in futures]
