import contextlib
import csv
from fractions import Fraction as Fr
import io
import os
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from antikythera import sim


CHECKS_HEADER = f"{'Output':32} {'turns/yr':>14} {'target':>14}  ok  dir  period (d)   real (d)"

TABLE_HEADER = [
    'gear', 'teeth', 'arbor', 'mounted_on', 'driven_by', 'mesh', 'turns_per_year_exact', 'turns_per_year', 'period_days',
    'pitch_diameter_mm', 'center_distance_to_driver_mm', 'source', 'function'
]

ERRORS_HEADER = [
    'date', 'Sun_error_deg', 'Moon_error_deg', 'Mercury_error_deg', 'Venus_error_deg', 'Mars_error_deg', 'Jupiter_error_deg',
    'Saturn_error_deg'
]

PIN_REPORT = '''
=== Pin-and-slot geometry: published (Table S9) and at this tooth size (2.53x) ===
Mercury  follower on central axis: epicycle  36.0 mm from centre, pin at 14.04 mm (ratio 0.390) ->  90.9 and  35.5 mm
Venus    follower on central axis: epicycle  27.8 mm from centre, pin at 20.01 mm (ratio 0.720) ->  70.2 and  50.5 mm
Mars     eccentric gear pair:      axis offset  6.58 mm, pin at 10.00 mm (ratio 1.52) -> 16.62 and  25.3 mm
Jupiter  eccentric gear pair:      axis offset  1.58 mm, pin at  8.22 mm (ratio 5.20) ->  3.99 and  20.8 mm
Saturn   eccentric gear pair:      axis offset  1.50 mm, pin at 14.37 mm (ratio 9.58) ->  3.79 and  36.3 mm
Moon     eccentric gear pair k1/k2: offset about 1.1 mm originally -> 2.8 mm
'''

INSCRIPTION_REPORT = '''
=== Front-cover day counts: ideal gear model vs inscription ===
Venus    superior conjunction to greatest evening elongation  model  221.1 d   inscription 224
Venus    greatest elongation to inferior conjunction          model   70.8 d   inscription 68
Venus    morning station to greatest morning elongation       model   49.8 d   inscription 49
Mars     station to conjunction                               model  353.6 d   inscription 349
Mars     retrograde (station to station)                      model   72.7 d   inscription 82
Jupiter  station to conjunction                               model  139.1 d   inscription 139
Jupiter  retrograde (station to station)                      model  120.6 d   inscription 120
Saturn   station to conjunction                               model  120.3 d   inscription lost
Saturn   retrograde (station to station)                      model  137.6 d   inscription lost
Mercury  superior conjunction to greatest evening elongation  model   36.3 d   inscription lost
Mercury  greatest elongation to inferior conjunction          model   21.6 d   inscription lost
'''

# One year from the default start date, every five days
EPHEM_REPORT_1 = '''
=== Pointer error vs PyEphem, 2000/1/6 + 1.0 yr, every 5.0 d ===
Body         mean     RMS  max |err|  (degrees)
Sun          0.00    0.33       0.48
Moon         0.03    1.03       2.13
Mercury     -0.04    4.42      11.98
Venus       -0.01    0.66       0.97
Mars        -2.71    4.84       7.10
Jupiter     -3.56    3.80       5.56
Saturn       3.66    3.68       4.71

=== Eclipse possibilities at syzygy (latitude test) ===
solar: 4 real, model flags 4 of them, misses 0, false alarms 0 (|lat| < 1.55 deg)
lunar: 2 real, model flags 2 of them, misses 0, false alarms 0 (|lat| < 1.0 deg)
'''

# The default run: 36 years (two Saros) from the default start date, every two days
EPHEM_REPORT_36 = '''
=== Pointer error vs PyEphem, 2000/1/6 + 36.0 yr, every 2.0 d ===
Body         mean     RMS  max |err|  (degrees)
Sun          0.00    0.34       0.49
Moon         0.99    1.58       5.10
Mercury     -0.02    4.37      12.70
Venus        0.00    1.42       6.46
Mars         0.16    9.71      33.00
Jupiter     -0.28    3.96       7.25
Saturn      -0.25    3.98       6.88

=== Eclipse possibilities at syzygy (latitude test) ===
solar: 81 real, model flags 80 of them, misses 1, false alarms 5 (|lat| < 1.55 deg)
lunar: 54 real, model flags 46 of them, misses 8, false alarms 7 (|lat| < 1.0 deg)
'''

GEAR_COUNTS = '69 gears (30 surviving, 7 lost but accepted, 32 from the 2021 Cosmos model)'


def call(function, *args):
    with contextlib.redirect_stdout(io.StringIO()) as stdout:
        result = function(*args)
    return result, stdout.getvalue()


def read_rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.reader(f))


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


@contextlib.contextmanager
def working_directory(path):
    before = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(before)


class TestGears(unittest.TestCase):

    def test_gears(self):
        self.assertEqual(len(sim.GEARS), 69)
        self.assertEqual([sum(1 for g in sim.GEARS if g[5] == source) for source in (sim.S, sim.H, sim.M)], [30, 7, 32])
        self.assertEqual(sim.S, 'surviving (Table S8)')
        self.assertEqual(sim.H, 'lost, accepted reconstruction')
        self.assertEqual(sim.M, 'Freeth et al. 2021 model')
        self.assertEqual(sim.GEARS[0], (
            'b1', 223, 'B', None, None, sim.S, 'Main wheel, 1 turn per year; carries Strap and Circular Plate'
        ))
        self.assertEqual([g[0] for g in sim.GEARS if g[5] == sim.H], ['m3', 'n1', 'n2', 'n3', 'p1', 'p2', 'q1'])
        self.assertEqual([g[0] for g in sim.GEARS if g[4] == 'pin'], ['k2', 'ma6', 'ju6', 'sa6'])

    def test_gears_by_id(self):
        self.assertEqual(list(sim.G), [g[0] for g in sim.GEARS])
        self.assertEqual(sim.G['a1'], {
            'id': 'a1', 'z': 48, 'arbor': 'A', 'by': 'b1', 'mesh': 'gear', 'src': sim.S, 'fn': 'Crank input (contrate gear)'
        })
        self.assertEqual(sim.G['r1']['z'], 63)

    def test_gears_dependency_order(self):
        # Every gear is on a known arbor, and its driver comes before it in the table
        seen = set()
        for gid, _, arbor, by, mesh, _, _ in sim.GEARS:
            self.assertIn(arbor, sim.ARBORS)
            self.assertIn(mesh, ('gear', 'pin', None))
            self.assertEqual(by is None, mesh is None)
            if by is not None:
                self.assertIn(by, seen)
            seen.add(gid)

    def test_arbors(self):
        self.assertEqual(len(sim.ARBORS), 45)
        self.assertIsNone(sim.ARBORS['B'])
        self.assertEqual(sim.ARBORS['K1'], 'E3')
        self.assertEqual(sim.ARBORS['PHB'], 'B3')
        self.assertEqual(sim.ARBORS['ME2'], 'B')
        self.assertEqual({carrier for carrier in sim.ARBORS.values() if carrier}, {'B', 'B3', 'E3'})
        self.assertEqual(set(sim.RATE), set(sim.ARBORS))

    def test_rate(self):
        self.assertEqual(sim.RATE['FIX'], 0)
        self.assertEqual(sim.RATE['B'], 1)
        self.assertEqual(sim.RATE['A'], Fr(-223, 48))
        self.assertEqual(abs(sim.RATE['A']), Fr(223, 48))
        self.assertEqual(sim.RATE['E'], Fr(-254, 19))
        self.assertEqual(sim.RATE['B3'], Fr(254, 19))
        self.assertEqual(sim.RATE['E3'], Fr(-477, 4237))
        self.assertEqual(sim.RATE['N'], Fr(-5, 19))
        self.assertEqual(sim.RATE['O'], Fr(1, 4))
        self.assertEqual(sim.RATE['Q'], Fr(-1, 76))
        self.assertEqual(sim.RATE['G'], Fr(-940, 4237))
        self.assertEqual(sim.RATE['I'], Fr(-235, 12711))
        self.assertEqual(sim.RATE['DRT'], Fr(-5, 93))
        self.assertEqual(sim.RATE['SUE'], 0)
        self.assertEqual(sim.RATE['MAO'], Fr(151, 284))
        self.assertEqual(sim.RATE['JUO'], Fr(29, 344))
        self.assertEqual(sim.RATE['SAO'], Fr(15, 442))

    def test_rate_pin_and_slot(self):
        # A slotted gear has the mean rate of the pin gear that drives it
        self.assertEqual(sim.RATE['K1'], Fr(55688, 4237))
        self.assertEqual(sim.RATE['K2'], sim.RATE['K1'])
        self.assertEqual(sim.RATE['MA6'], sim.RATE['MA5'])
        self.assertEqual(sim.RATE['JU6'], sim.RATE['JU5'])
        self.assertEqual(sim.RATE['SA6'], sim.RATE['SA5'])

    def test_rate_epicyclic(self):
        # me2 (72 teeth) is carried round the fixed gear f51 by b1: 1 + 51/72
        self.assertEqual(sim.RATE['ME1'], Fr(41, 24))
        self.assertEqual(sim.RATE['ME2'], Fr(1993, 480))
        self.assertEqual(sim.RATE['VE2'], Fr(751, 462))
        self.assertEqual(sim.RATE['PHB'], Fr(489, 19))

    def test_propagate(self):
        self.assertEqual(sim.propagate(), sim.RATE)

    def test_propagate_small(self):
        gears = [
            ('b1', 223, 'B', None, None, sim.S, ''),
            ('a1', 48, 'A', 'b1', 'gear', sim.S, ''),
            ('a2', 48, 'A', 'b1', 'gear', sim.S, 'a second mesh that agrees with the first'),
            ('f51', 51, 'FIX', None, None, sim.M, ''),
            ('me2', 72, 'ME1', 'f51', 'gear', sim.M, ''),
            ('ma6', 80, 'MA6', 'me2', 'pin', sim.M, '')
        ]
        with mock.patch.object(sim, 'GEARS', gears):
            self.assertEqual(sim.propagate(), {
                'FIX': Fr(0), 'B': Fr(1), 'A': Fr(-223, 48), 'ME1': Fr(41, 24), 'MA6': Fr(41, 24)
            })

    def test_propagate_no_rate(self):
        gears = [('x1', 10, 'A', None, None, sim.S, '')]
        with mock.patch.object(sim, 'GEARS', gears), self.assertRaises(ValueError) as raised:
            sim.propagate()
        self.assertEqual(str(raised.exception), 'x1: arbor A has no rate yet')

    def test_propagate_conflict(self):
        gears = [
            ('b1', 223, 'B', None, None, sim.S, ''),
            ('a1', 48, 'A', 'b1', 'gear', sim.S, ''),
            ('a2', 50, 'A', 'b1', 'gear', sim.S, '')
        ]
        with mock.patch.object(sim, 'GEARS', gears), self.assertRaises(ValueError) as raised:
            sim.propagate()
        self.assertEqual(str(raised.exception), 'a2: conflicting rate on A')

    def test_rel(self):
        self.assertEqual(sim.rel('A'), Fr(-223, 48))
        self.assertEqual(sim.rel('ME2'), Fr(1513, 480))
        self.assertEqual(sim.rel('VE2'), Fr(289, 462))
        self.assertEqual(sim.rel('PHB'), Fr(235, 19))
        self.assertEqual(sim.rel('K1'), sim.RATE['K1'] - sim.RATE['E3'])

    def test_checks(self):
        self.assertEqual(len(sim.CHECKS), 19)
        for name, measured, target, signed, note in sim.CHECKS:
            self.assertEqual(measured, target, name)
            self.assertIsInstance(signed, bool)
            self.assertTrue(note)
        self.assertEqual(sim.CHECKS[0][:4], ('Moon pointer', Fr(254, 19), Fr(254, 19), True))
        self.assertLessEqual(set(sim.REAL_DAYS), {check[0] for check in sim.CHECKS})


class TestReports(unittest.TestCase):

    def test_report_checks(self):
        bad, text = call(sim.report_checks)
        self.assertEqual(bad, 0)
        lines = text.split('\n')
        self.assertEqual(len(lines), 27)
        self.assertEqual(lines[:3], [
            '',
            "=== Output checks (exact gear ratios; 'dir' = direction also tested) ===",
            CHECKS_HEADER
        ])
        self.assertEqual(
            lines[3],
            'Moon pointer                             254/19         254/19  yes yes     27.321     27.322   '
            '254 sidereal months in 19 years, same sense as the Sun'
        )
        self.assertEqual(
            lines[4],
            'Moon anomaly (pin vs platform)       56165/4237     56165/4237  yes  -      27.553     27.555   anomalistic month'
        )
        self.assertEqual(
            lines[5],
            'Apsides platform sense                477/56642      477/56642  yes yes          -          -   '
            'same sense as the Moon on axis e'
        )
        self.assertEqual(
            lines[7],
            'Metonic pointer                            5/19           5/19  yes  -    1387.920          -   '
            '5-turn spiral, 235 cells in 19 years'
        )
        self.assertEqual(
            lines[15],
            'True Sun epicycle (absolute)                  0              0  yes yes          -          -   '
            'holds a fixed direction'
        )
        self.assertEqual(
            lines[21],
            'Saturn anomaly (ring vs b1)            -427/442       -427/442  yes yes    378.073    378.092   '
            'reversed by the 86~86 pair'
        )
        self.assertEqual(lines[22:], [
            '',
            'Lunar apsides (e3 platform): one turn in 8.8826 yr (real 8.8504 yr, +0.36%)',
            'Crank: 223/48 = 4.646 turns per year',
            '19 of 19 checks pass',
            ''
        ])

    def test_report_checks_failed(self):
        checks = [
            ('Moon pointer', Fr(1, 2), Fr(1, 3), False, 'wrong rate'),
            ('Zero', Fr(0), Fr(0), True, 'right rate'),
            ('Nodes (dragon hand)', Fr(5, 93), Fr(-5, 93), True, 'wrong direction')
        ]
        with mock.patch.object(sim, 'CHECKS', checks):
            bad, text = call(sim.report_checks)
        self.assertEqual(bad, 2)
        self.assertEqual(text.split('\n'), [
            '',
            "=== Output checks (exact gear ratios; 'dir' = direction also tested) ===",
            CHECKS_HEADER,
            'Moon pointer                                1/2            1/3  NO   -     730.484     27.322   wrong rate',
            'Zero                                          0              0  yes yes          -          -   right rate',
            'Nodes (dragon hand)                        5/93          -5/93  NO  yes   6793.505   6798.380   wrong direction',
            '',
            'Lunar apsides (e3 platform): one turn in 8.8826 yr (real 8.8504 yr, +0.36%)',
            'Crank: 223/48 = 4.646 turns per year',
            '1 of 3 checks pass',
            ''
        ])

    def test_write_table(self):
        with TemporaryDirectory() as out:
            path = os.path.join(out, 'table.csv')
            result, text = call(sim.write_table, path, 1.25)
            rows = read_rows(path)
            data = read_bytes(path)
        self.assertIsNone(result)
        self.assertEqual(text, (
            f'\nWrote {path}: {GEAR_COUNTS}, module 1.25 mm\n'
            'Tooth size against the original (mean module 0.495 mm): 2.53x; b1 pitch diameter 279 mm (original 128.8 mm)\n'
        ))

        # The file has a header and a row for each gear, in the order of the gear table, with CRLF line ends
        self.assertEqual(data.count(b'\r\n'), 70)
        self.assertEqual(data.count(b'\n'), 70)
        self.assertTrue(data.startswith(b'gear,teeth,arbor,mounted_on,driven_by,mesh,turns_per_year_exact,'))
        self.assertEqual(rows[0], TABLE_HEADER)
        self.assertEqual([row[0] for row in rows[1:]], [g[0] for g in sim.GEARS])
        by_gear = {row[0]: row for row in rows[1:]}

        # A gear on an arbor whose rate is already known
        self.assertEqual(by_gear['b1'], [
            'b1', '223', 'B', 'frame', '', 'same arbor', '1', '1.00000000', '365.2422', '278.75', '', 'surviving (Table S8)',
            'Main wheel, 1 turn per year; carries Strap and Circular Plate'
        ])

        # An ordinary mesh: the center distance is half the sum of the pitch diameters
        self.assertEqual(by_gear['a1'], [
            'a1', '48', 'A', 'frame', 'b1', 'gear', '-223/48', '-4.64583333', '78.6172', '60.00', '169.38', 'surviving (Table S8)',
            'Crank input (contrate gear)'
        ])

        # A pin-and-slot pair on the e3 platform
        self.assertEqual(by_gear['k2'], [
            'k2', '50', 'K2', 'e3 platform', 'k1', 'pin', '55688/4237', '13.14326174', '27.7893', '62.50',
            'eccentric (see pin-and-slot report)', 'surviving (Table S8)', 'Slotted gear, eccentric to k1'
        ])

        # A fixed gear
        self.assertEqual(by_gear['f51'], [
            'f51', '51', 'FIX', 'frame (does not turn)', '', 'same arbor', '0', '0.00000000', 'fixed', '63.75', '',
            'Freeth et al. 2021 model', 'Fixed gear shared by Mercury and Venus; on a tube through b1 fixed to the Main Plate'
        ])

        # A gear that does not turn, on an arbor that is carried round by b1
        self.assertEqual(by_gear['su3'][:11], [
            'su3', '56', 'SUE', 'b1 / Strap / Circular Plate', 'x52', 'gear', '0', '0.00000000', 'fixed', '70.00', '67.50'
        ])

        # The other carriers
        self.assertEqual(by_gear['me5'][:11], [
            'me5', '20', 'ME2', 'b1 / Strap / Circular Plate', 'me4', 'gear', '1993/480', '4.15208333', '87.9660', '25.00', '37.50'
        ])
        self.assertEqual(by_gear['mp1'][:11], [
            'mp1', '20', 'PHB', 'Moon pointer', 'b0', 'gear', '489/19', '25.73684211', '14.1914', '25.00', '25.00'
        ])
        self.assertEqual(
            {row[3] for row in rows[1:]},
            {'frame', 'frame (does not turn)', 'b1 / Strap / Circular Plate', 'e3 platform', 'Moon pointer'}
        )

    def test_write_table_module(self):
        with TemporaryDirectory() as out:
            path = os.path.join(out, 'table.csv')
            _, text = call(sim.write_table, path, 0.92)
            rows = read_rows(path)
        self.assertEqual(text, (
            f'\nWrote {path}: {GEAR_COUNTS}, module 0.92 mm\n'
            'Tooth size against the original (mean module 0.495 mm): 1.86x; b1 pitch diameter 205 mm (original 128.8 mm)\n'
        ))
        self.assertEqual(len(rows), 70)
        self.assertEqual(rows[3], [
            'a1', '48', 'A', 'frame', 'b1', 'gear', '-223/48', '-4.64583333', '78.6172', '44.16', '124.66', 'surviving (Table S8)',
            'Crank input (contrate gear)'
        ])

    def test_pin_report(self):
        result, text = call(sim.pin_report, 1.25)
        self.assertIsNone(result)
        self.assertEqual(text, PIN_REPORT)

    def test_pin_report_original_size(self):
        _, text = call(sim.pin_report, 0.495)
        lines = text.split('\n')
        self.assertEqual(lines[1], '=== Pin-and-slot geometry: published (Table S9) and at this tooth size (1.00x) ===')
        self.assertEqual(
            lines[4],
            'Mars     eccentric gear pair:      axis offset  6.58 mm, pin at 10.00 mm (ratio 1.52) ->  6.58 and  10.0 mm'
        )
        self.assertEqual(lines[7], 'Moon     eccentric gear pair k1/k2: offset about 1.1 mm originally -> 1.1 mm')

    def test_pin_geometry(self):
        self.assertEqual(sim.S9_INNER, {'Mercury': (36.0, 14.04), 'Venus': (27.8, 20.01)})
        self.assertEqual(sim.S9_OUTER, {'Mars': (6.58, 10.00), 'Jupiter': (1.58, 8.22), 'Saturn': (1.50, 14.37)})
        self.assertEqual(sim.MOON_OFFSET, 1.1)
        self.assertEqual(sim.E_SUN, 1 / 24)
        self.assertEqual(sim.E_MOON, 0.11)

    def test_inscription_test(self):
        result, text = call(sim.inscription_test)
        self.assertIsNone(result)
        self.assertEqual(text, INSCRIPTION_REPORT)


class TestSimulation(unittest.TestCase):

    def test_anomaly_rate(self):
        # The inner planets go round their epicycles forwards, the outer planets' rings fall behind the Sun
        self.assertEqual(sim.anomaly_rate('Mercury'), float(Fr(1513, 480)))
        self.assertEqual(sim.anomaly_rate('Venus'), float(Fr(289, 462)))
        self.assertEqual(sim.anomaly_rate('Mars'), float(Fr(-133, 284)))
        self.assertEqual(sim.anomaly_rate('Jupiter'), float(Fr(-315, 344)))
        self.assertEqual(sim.anomaly_rate('Saturn'), float(Fr(-427, 442)))

    def test_mech(self):
        pointers = sim.mech(0)
        self.assertEqual(list(pointers), ['Sun', 'Moon', 'Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn', 'Node'])
        self.assertEqual(pointers['Node'], 125.0446)
        self.assertAlmostEqual(pointers['Sun'], 280.3589526674558, places=9)
        self.assertAlmostEqual(pointers['Moon'], 222.44713384395405, places=9)
        self.assertAlmostEqual(pointers['Mercury'], 272.6954481684051, places=9)
        self.assertAlmostEqual(pointers['Venus'], 241.77504590170216, places=9)
        self.assertAlmostEqual(pointers['Mars'], 326.9913465212916, places=9)
        self.assertAlmostEqual(pointers['Jupiter'], 383.5612945466444, places=9)
        self.assertAlmostEqual(pointers['Saturn'], 405.13973234091657, places=9)

    def test_mech_later(self):
        pointers = sim.mech(1.5)
        self.assertAlmostEqual(pointers['Sun'], 820.5653744570201, places=9)
        self.assertAlmostEqual(pointers['Moon'], 7443.494973760912, places=9)
        self.assertAlmostEqual(pointers['Mars'], 646.5039055473796, places=9)
        self.assertAlmostEqual(pointers['Node'], 96.01234193548387, places=9)

    def test_mech_periods(self):
        start = sim.mech(0)

        # The Sun comes round in a year, and the nodes go back round in 93/5 years
        self.assertAlmostEqual(sim.mech(1)['Sun'] - start['Sun'], 360, places=9)
        self.assertAlmostEqual(sim.mech(93 / 5)['Node'] - start['Node'], -360, places=9)

        # Mars is back in the same place against the Sun after 284 years and 133 returns
        self.assertAlmostEqual(sim.mech(284)['Mars'] - start['Mars'], 284 * 360, places=6)

        # Without its anomaly the Moon goes round 254 times in 19 years
        with mock.patch.object(sim, 'E_MOON', 0):
            self.assertEqual(sim.mech(0)['Moon'], sim.MOON_L0)
            self.assertAlmostEqual(sim.mech(19)['Moon'] - sim.MOON_L0, 254 * 360, places=6)

        # Without its anomaly the Sun is at its mean longitude
        with mock.patch.object(sim, 'E_SUN', 0):
            self.assertEqual(sim.mech(0)['Sun'], sim.SUN_L0)

    def test_wrap(self):
        self.assertEqual(sim.wrap(0), 0)
        self.assertEqual(sim.wrap(190), -170)
        self.assertEqual(sim.wrap(-190), 170)
        self.assertEqual(sim.wrap(180), -180)
        self.assertEqual(sim.wrap(-180), -180)
        self.assertEqual(sim.wrap(725.5), 5.5)

    def test_run_ephem(self):
        with TemporaryDirectory() as out:
            path = os.path.join(out, 'errors.csv')
            result, text = call(sim.run_ephem, '2000/1/6', 1.0, 5.0, path)
            rows = read_rows(path)
            data = read_bytes(path)
        self.assertIsNone(result)
        self.assertEqual(text, EPHEM_REPORT_1)
        self.assertEqual(data.count(b'\r\n'), 74)
        self.assertEqual(data.count(b'\n'), 74)
        self.assertEqual(rows[0], ERRORS_HEADER)
        self.assertEqual(len(rows), 74)
        self.assertEqual(rows[1], ['2000/1/6', '0.021', '-0.459', '1.984', '0.080', '-1.403', '-1.695', '4.709'])
        self.assertEqual(rows[2], ['2000/1/11', '0.065', '0.179', '3.244', '-0.048', '-1.862', '-1.703', '4.666'])
        self.assertEqual(rows[-1], ['2000/12/31', '-0.029', '0.941', '3.769', '-0.586', '6.341', '-5.104', '3.663'])


class TestMain(unittest.TestCase):

    def test_main(self):
        with TemporaryDirectory() as out:
            table = os.path.join(out, 'gear_table.csv')
            errors = os.path.join(out, 'errors.csv')
            result, text = call(sim.main, ['--table', table, '--errors', errors])
            table_rows = read_rows(table)
            errors_rows = read_rows(errors)
        self.assertIsNone(result)

        # The report: the checks, the gear table, the pin-and-slot geometry, the inscription and the ephemeris
        checks, text = text.split('\nWrote ', 1)
        self.assertEqual(checks, call(sim.report_checks)[1])
        self.assertIn('\n19 of 19 checks pass\n', checks)
        self.assertEqual(text, (
            f'{table}: {GEAR_COUNTS}, module 0.92 mm\n'
            'Tooth size against the original (mean module 0.495 mm): 1.86x; b1 pitch diameter 205 mm (original 128.8 mm)\n' +
            call(sim.pin_report, 0.92)[1] + INSCRIPTION_REPORT + EPHEM_REPORT_36
        ))

        # The gear table
        self.assertEqual(table_rows[0], TABLE_HEADER)
        self.assertEqual(len(table_rows), 70)
        self.assertEqual(table_rows[3], [
            'a1', '48', 'A', 'frame', 'b1', 'gear', '-223/48', '-4.64583333', '78.6172', '44.16', '124.66', 'surviving (Table S8)',
            'Crank input (contrate gear)'
        ])

        # The pointer errors, every two days for 36 years
        self.assertEqual(errors_rows[0], ERRORS_HEADER)
        self.assertEqual(len(errors_rows), 6575)
        self.assertEqual(errors_rows[1], ['2000/1/6', '0.021', '-0.459', '1.984', '0.080', '-1.403', '-1.695', '4.709'])
        self.assertEqual(errors_rows[2], ['2000/1/8', '0.038', '-0.323', '2.503', '0.028', '-1.588', '-1.697', '4.693'])
        self.assertEqual(errors_rows[3287], ['2018/1/3', '0.006', '1.029', '-0.150', '-0.010', '6.829', '2.356', '-0.395'])
        self.assertEqual(errors_rows[-1], ['2036/1/3', '0.017', '2.036', '2.466', '-0.061', '-10.152', '-3.706', '-5.209'])

    def test_main_arguments(self):
        with TemporaryDirectory() as out:
            table = os.path.join(out, 'table.csv')
            errors = os.path.join(out, 'errors.csv')
            argv = ['--module', '0.92', '--start', '2000/1/6', '--years', '1', '--step', '5', '--table', table, '--errors', errors]
            _, text = call(sim.main, argv)
            table_rows = read_rows(table)
            errors_rows = read_rows(errors)
        self.assertIn('\n19 of 19 checks pass\n', text)
        self.assertIn(f'\nWrote {table}: {GEAR_COUNTS}, module 0.92 mm\n', text)
        self.assertIn('\n=== Pin-and-slot geometry: published (Table S9) and at this tooth size (1.86x) ===\n', text)
        self.assertIn('\nMoon     eccentric gear pair k1/k2: offset about 1.1 mm originally -> 2.0 mm\n', text)
        self.assertIn(INSCRIPTION_REPORT, text)
        self.assertTrue(text.endswith(EPHEM_REPORT_1))
        self.assertEqual(table_rows[1][9], '205.16')
        self.assertEqual(table_rows[3][9:11], ['44.16', '124.66'])
        self.assertEqual(len(errors_rows), 74)
        self.assertEqual(errors_rows[-1], ['2000/12/31', '-0.029', '0.941', '3.769', '-0.586', '6.341', '-5.104', '3.663'])

    def test_main_start(self):
        with TemporaryDirectory() as out:
            table = os.path.join(out, 'table.csv')
            errors = os.path.join(out, 'errors.csv')
            _, text = call(sim.main, ['--start', '2018/1/3', '--years', '0.5', '--step', '2', '--table', table, '--errors', errors])
            errors_rows = read_rows(errors)
        self.assertIn('\n=== Pointer error vs PyEphem, 2018/1/3 + 0.5 yr, every 2.0 d ===\n', text)

        # The same day as in the default run, which starts 18 years earlier
        self.assertEqual(len(errors_rows), 92)
        self.assertEqual(errors_rows[1], ['2018/1/3', '0.006', '1.029', '-0.150', '-0.010', '6.829', '2.356', '-0.395'])
        self.assertEqual(errors_rows[2], ['2018/1/5', '0.025', '0.128', '-0.417', '-0.037', '6.931', '2.381', '-0.385'])

    def test_main_default_paths(self):
        with TemporaryDirectory() as out:
            with working_directory(out):
                _, text = call(sim.main, ['--years', '1', '--step', '5'])
            self.assertEqual(sorted(os.listdir(out)), ['errors.csv', 'gear_table.csv'])
            table_rows = read_rows(os.path.join(out, 'gear_table.csv'))
            errors_rows = read_rows(os.path.join(out, 'errors.csv'))
        self.assertIn(f'\nWrote gear_table.csv: {GEAR_COUNTS}, module 0.92 mm\n', text)
        self.assertEqual(len(table_rows), 70)
        self.assertEqual(len(errors_rows), 74)

    def test_main_failed(self):
        checks = sim.CHECKS[:18] + [('Saturn anomaly (ring vs b1)', Fr(427, 442), Fr(-427, 442), True, 'wrong direction')]
        with TemporaryDirectory() as out:
            table = os.path.join(out, 'table.csv')
            errors = os.path.join(out, 'errors.csv')
            argv = ['--years', '1', '--step', '5', '--table', table, '--errors', errors]
            with mock.patch.object(sim, 'CHECKS', checks), \
                    contextlib.redirect_stdout(io.StringIO()) as stdout, \
                    self.assertRaises(SystemExit) as raised:
                sim.main(argv)

            # The rest of the report and both files are written before the run fails
            self.assertEqual(len(read_rows(table)), 70)
            self.assertEqual(len(read_rows(errors)), 74)
        self.assertEqual(raised.exception.code, '1 gear-train checks failed')
        text = stdout.getvalue()
        self.assertIn(
            '\nSaturn anomaly (ring vs b1)             427/442       -427/442  NO  yes    378.073    378.092   wrong direction\n',
            text
        )
        self.assertIn('\n18 of 19 checks pass\n', text)
        self.assertTrue(text.endswith(EPHEM_REPORT_1))

    def test_main_span_too_short(self):
        # A span shorter than one step is refused before anything is written
        with TemporaryDirectory() as out:
            with working_directory(out), contextlib.redirect_stderr(io.StringIO()) as stderr, \
                    self.assertRaises(SystemExit) as raised:
                sim.main(['--years', '0.001'])
            self.assertEqual(os.listdir(out), [])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn('error: --years must cover at least one --step\n', stderr.getvalue())

    def test_run_ephem_span_too_short(self):
        with TemporaryDirectory() as out, self.assertRaises(ValueError) as raised:
            sim.run_ephem('2000/1/6', 0.001, 2.0, os.path.join(out, 'errors.csv'))
        self.assertEqual(str(raised.exception), 'the test span is shorter than one step')

    def test_main_help(self):
        with contextlib.redirect_stdout(io.StringIO()) as stdout, self.assertRaises(SystemExit) as raised:
            sim.main(['--help'])
        self.assertEqual(raised.exception.code, 0)
        text = stdout.getvalue()
        self.assertIn('Antikythera mechanism: master gear table and kinematic simulator.', text)
        self.assertIn('--module MODULE', text)
        self.assertIn('gear module in mm (default 0.92)', text)
