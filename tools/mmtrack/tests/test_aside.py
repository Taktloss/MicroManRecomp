"""Work in a process of its own."""
import multiprocessing
import os
import sys
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]

from mmtrack.aside import Aside, Gone  # noqa: E402


def work(what, *args):
    if what == "die":
        os._exit(3)
    if what == "die once":
        if not os.path.exists(args[0]):
            open(args[0], "w").close()
            os._exit(3)
    if what == "wrong":
        raise ValueError("so nicht")
    if what == "slow":
        time.sleep(30)
    return what, os.getpid()


class AsideTest(unittest.TestCase):
    def setUp(self):
        self.aside = Aside(work)
        self.addCleanup(self.aside.close)

    def test_one_process_for_all(self):
        self.assertEqual(multiprocessing.active_children(), [])         # not before it is needed
        a, b = self.aside.ask("a"), self.aside.ask("b")
        self.assertEqual((a[0], b[0]), ("a", "b"))
        self.assertEqual(a[1], b[1])
        self.assertNotEqual(a[1], os.getpid())

    def test_mistake(self):
        with self.assertRaisesRegex(RuntimeError, "ValueError: so nicht"):
            self.aside.ask("wrong")
        self.assertEqual(self.aside.ask("a")[0], "a")

    def test_dies(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.aside.ask("die once", os.path.join(d, "x"))[0], "die once")
        with self.assertRaises(Gone):
            self.aside.ask("die")
        self.assertEqual(self.aside.ask("a")[0], "a")

    def test_close_while_it_works(self):
        got = []

        def ask():
            try:
                self.aside.ask("slow")
            except Gone:
                got.append("gone")
        t = threading.Thread(target=ask)
        t.start()
        while not multiprocessing.active_children():
            time.sleep(.01)
        time.sleep(.3)
        self.aside.close()
        t.join(5)
        self.assertEqual((got, multiprocessing.active_children()), (["gone"], []))
        with self.assertRaises(Gone):
            self.aside.ask("a")


if __name__ == "__main__":
    unittest.main()
