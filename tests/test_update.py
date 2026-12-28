import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update


def raw(day, step, drop=0):
    begin = int(datetime(day.year, day.month, day.day, tzinfo=update.TZ).timestamp())
    n = day + timedelta(days=1)
    end = int(datetime(n.year, n.month, n.day, tzinfo=update.TZ).timestamp())
    ts = list(range(begin, end, step))[: None if not drop else -drop]
    return {"unix_seconds": ts, "price": [float(i) for i in range(len(ts))]}


class Update(unittest.TestCase):
    def test_tageslaengen(self):
        for day, step, n in [
            (date(2026, 11, 18), 900, 96),
            (date(2025, 1, 15), 3600, 24),
            (date(2026, 3, 29), 900, 92),
            (date(2026, 10, 25), 900, 100),
        ]:
            self.assertEqual(len(update.by_day(raw(day, step))[day]), n)

    def test_unvollstaendig_wird_verworfen(self):
        self.assertEqual(update.by_day(raw(date(2026, 11, 18), 900, drop=4)), {})
        r = raw(date(2026, 11, 18), 900)
        r["price"][5] = None
        self.assertEqual(update.by_day(r), {})

    def test_abfragen_hoechstens_92_tage(self):
        days = [date(2025, 1, 1) + timedelta(days=i) for i in range(400)]
        r = update.ranges(days)
        self.assertTrue(all((b - a).days < 92 for a, b in r))
        self.assertEqual((r[0][0], r[-1][1]), (days[0], days[-1]))


if __name__ == "__main__":
    unittest.main()
