import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update

HEAD = """<table><thead><tr><th rowspan="2">Date</th><th>Time</th><th>Generation(MW)</th><!--th>Demand(MW)</th><th>Loadshed</th-->
<th>Gas</th><th>Liquid Fuel</th><th>Coal</th><th>Hydro</th><th>Solar</th><th>Wind</th><th>Nuclear</th><th colspan="3">India</th><th>Nepal</th><th>Remarks</th></tr>
<tr><th>Bheramara HVDC</th><th>Tripura</th><th>Adani</th></tr></thead><tbody>"""


def row(date, time, *v):
    return f"<tr><td class='text-nowrap'>{date}</td><td>{time}</td><td>{v[0]}</td><!--td></td--><!--<td>-1</td><td>0</td>-->" + "".join(f"<td>{x}</td>" for x in v[1:]) + "<td></td></tr>"


GOOD = row("28-12-2026", "21:00:00", 11461, 4386, 167, 4555, 46, 0, 0, 294, 892, 96, 1025, 0)


class Parse(unittest.TestCase):
    def test_reads_a_row_and_ignores_commented_cells(self):
        good, bad = update.parse(HEAD + GOOD + "</table>")
        self.assertEqual(good, {"2026-12-28T21:00": [11461, 4386, 167, 4555, 46, 0, 0, 294, 892, 96, 1025, 0]})
        self.assertEqual(bad, [])

    def test_rejects_a_row_that_does_not_add_up(self):
        good, bad = update.parse(HEAD + row("28-12-2026", "20:00:00", 11627, 4254, 190, 474, 46, 0, 0, 297, 892, 98, 1110, 0))
        self.assertEqual((len(good), len(bad)), (0, 1))

    def test_stops_when_columns_change(self):
        with self.assertRaises(ValueError):
            update.parse(HEAD.replace("Coal", "Lignite") + GOOD)


if __name__ == "__main__":
    unittest.main()
