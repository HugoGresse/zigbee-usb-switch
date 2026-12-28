# SPDX-License-Identifier: MIT
"""Optional machine-readable progress: set FLASH_PROGRESS_FILE to a path to get a JSON file
rewritten during the flash (tool, phase, done, total, startedAt, updatedAt, message)."""

import json
import os
import time


class Progress:
    def __init__(self, tool):
        self.tool = tool
        self.path = os.environ.get("FLASH_PROGRESS_FILE")
        self.started_at = time.time() * 1000

    def report(self, phase, done, total, message=""):
        if not self.path:
            return
        state = {"tool": self.tool, "phase": phase, "done": done, "total": total,
                 "startedAt": self.started_at, "updatedAt": time.time() * 1000, "message": message}
        temporary = f"{self.path}.tmp"
        try:
            with open(temporary, "w") as handle:
                json.dump(state, handle)
            os.replace(temporary, self.path)
        except OSError:
            pass
