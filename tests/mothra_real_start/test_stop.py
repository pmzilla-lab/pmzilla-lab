"""Ctrl-C, termination signal and closed terminal leave no process and no listening port (task 1.1)."""
import os
import signal
import time
import unittest

from fixtures import Lab, listening


class Stop(Lab):
    def assert_nothing_left(self):
        pid = self.record("server.json")["pid"]
        end = time.monotonic() + 10
        while (self.alive(pid) or listening(self.port)) and time.monotonic() < end:
            time.sleep(0.1)
        self.assertFalse(self.alive(pid), "the server still runs")
        self.assertFalse(listening(self.port))

    def test_ctrl_c_returns_0_and_frees_the_port(self):
        run = self.serve()
        self.assertEqual(self.stop(run), 0, run.all)
        self.assertIn("Mothra est arrêté.", run.all)
        self.assert_nothing_left()

    def test_termination_signal_stops_the_server(self):
        run = self.serve()
        os.kill(run.pid, signal.SIGTERM)
        self.assertEqual(run.wait(), 0, run.all)
        self.assert_nothing_left()

    def test_closed_terminal_stops_the_server(self):
        run = self.serve()
        run.close_terminal()
        run.wait()
        self.assert_nothing_left()

    def test_server_that_does_not_stop_is_killed(self):
        self.behave(stubborn=True)
        run = self.serve()
        self.assertEqual(self.stop(run), 0, run.all)
        self.assert_nothing_left()

    def test_ctrl_c_before_the_server_listens(self):
        self.behave(npm_sleep=30)
        run = self.start(["--vraie-base"])
        self.type_identifier(run, "admin-a")
        run.wait_for(lambda: (self.fake / "npm.json").exists(), "the build running")
        self.assertEqual(self.stop(run), 130, run.all)
        self.assertIn("arrêté avant le démarrage", run.all)
        self.assert_nothing_opened()


if __name__ == "__main__":
    unittest.main()
