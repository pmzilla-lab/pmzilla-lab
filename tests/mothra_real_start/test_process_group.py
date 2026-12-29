"""Developer unit test: Ctrl-C reaches the launcher alone, which forwards the stop (design: "forwards the stop and returns 0")."""
import os
import signal
import time
import unittest

from fixtures import Lab, listening


class ForegroundCtrlC(Lab):
    def test_ctrl_c_before_the_launcher_has_seen_the_server_listen_returns_0(self):
        """The launcher is suspended until the server listens: it has to learn it at the time of the signal."""
        run = self.start(["--vraie-base"])
        self.type_identifier(run, "lead-a")
        run.wait_for(lambda: (self.fake / "server.json").exists(), "the server started")
        os.kill(run.pid, signal.SIGSTOP)
        end = time.monotonic() + 20
        while not (self.fake / "listening").exists() and time.monotonic() < end:
            run.pump()
        self.assertTrue(listening(self.port), run.all)
        os.killpg(run.pid, signal.SIGINT)     # what the terminal sends on Ctrl-C: the whole foreground group
        time.sleep(1)                         # time for a server of that group to end
        os.kill(run.pid, signal.SIGCONT)
        self.assertEqual(run.wait(), 0, run.all)
        self.assertIn("Mothra est arrêté.", run.all)
        self.assertFalse(listening(self.port))


if __name__ == "__main__":
    unittest.main()
