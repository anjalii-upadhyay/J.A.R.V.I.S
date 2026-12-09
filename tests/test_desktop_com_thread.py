"""D150: window tools run on one long-lived COM thread, whichever thread calls them."""

import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from jarvis.tools import desktop


class ComThreadTests(unittest.TestCase):
    def test_window_helpers_run_on_the_one_windows_thread(self):
        seen = []

        @desktop._on_com_thread
        def where():
            seen.append(threading.current_thread().name)
            return inner()

        @desktop._on_com_thread
        def inner():  # nested: already on the thread, runs in place (no deadlock)
            return threading.current_thread().name

        with ThreadPoolExecutor(3) as pool:
            names = [pool.submit(where).result() for _ in range(3)]
        self.assertEqual(len(set(names)), 1)
        self.assertTrue(names[0].startswith("Jarvis windows"))
        self.assertEqual(seen, names)

    def test_the_window_tools_are_wrapped(self):
        for function in (desktop.list_windows, desktop.find_window, desktop._with_window, desktop.youtube_key):
            self.assertTrue(hasattr(function, "__wrapped__"), function)


if __name__ == "__main__":
    unittest.main()
