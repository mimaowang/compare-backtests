"""Print the synthetic CSV shipped with the example. No downloads or file writes."""

import csv
import math
import sys
from datetime import date, timedelta


def main():
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["date", "id", "daily_pnl"])
    day = date(2024, 1, 2)
    for t in range(144):
        while day.weekday() >= 5:
            day += timedelta(days=1)
        slow = math.sin(math.tau * t / 24)
        fast = math.cos(math.tau * t / 12)
        offset = math.sin(math.tau * t / 12)
        observations = {"ridge": 0.18 + slow,
                        "ridge-copy": 0.15 + 0.94 * slow + 0.16 * fast,
                        "pulse": 0.10 + fast,
                        "drift": 0.08 + offset + 0.18 * fast}
        for key, val in observations.items():
            writer.writerow([day.isoformat(), key, f"{val:.6f}"])
        day += timedelta(days=1)


if __name__ == "__main__":
    main()
