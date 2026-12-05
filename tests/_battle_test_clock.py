"""Pin only the curfew clock in an isolated battle integration test process."""
from datetime import datetime
from unittest.mock import patch

from changying.services import minor_protection
from changying.utils.datetime_tools import SCHOOL_TZ


def pin_curfew_clock(hour):
    fixed = datetime(2026, 1, 1, hour, tzinfo=SCHOOL_TZ)
    state_at = minor_protection.battle_curfew_state

    def state(now_utc=None):
        return state_at(fixed if now_utc is None else now_utc)

    # Each scenario runs in its own subprocess so the patch dies with it.
    patch.object(minor_protection, "battle_curfew_state", state).start()


DAYTIME = "\nfrom tests._battle_test_clock import pin_curfew_clock\npin_curfew_clock(12)\n"
