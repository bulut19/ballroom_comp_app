"""Source adapter interface. Real O2CM/BCE adapters would implement this from an authorized
export or partnership feed (scraping is out of scope). Pages never read source data: they
call core.db, which reads the canonical tables these adapters fill."""
from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod


class DataSource(ABC):
    name = "base"
    # What this source can provide. The UI labels anything it cannot provide as simulated.
    capabilities = {"results": False, "callback_marks": False, "final_marks": False, "judge_names": False,
                    "live_timing": False, "registrations": False}

    @abstractmethod
    def import_results(self, conn: sqlite3.Connection, comp_id: int) -> dict:
        """Map newly posted source results for one comp into the canonical tables. Idempotent."""
