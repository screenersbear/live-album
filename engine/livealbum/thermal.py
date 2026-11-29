"""Wait while the Mac is running hot (his house rule: tests pause under heavy thermal pressure).

macOS reports a CPU speed limit under heat (`pmset -g therm`). Below 70% counts as heavy pressure.
Anywhere else this never waits.
"""
import platform
import re
import subprocess
import time

HEAVY_BELOW = 70


def speed_limit():
    """The CPU speed limit in percent (100 = no limit), or None when it can't be read."""
    if platform.system() != "Darwin":
        return None
    try:
        out = subprocess.run(["pmset", "-g", "therm"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.search(r"CPU_Speed_Limit\s*=\s*(\d+)", out)
    return int(match.group(1)) if match else 100


def heavy():
    limit = speed_limit()
    return limit is not None and limit < HEAVY_BELOW


def wait_until_cool(say=print, most=900, check=10):
    """Block while the Mac is hot, for up to `most` seconds. Returns seconds waited."""
    waited = 0
    while heavy() and waited < most:
        if waited == 0:
            say("The Mac is running hot. Pausing until it cools down.")
        time.sleep(check)
        waited += check
    return waited
