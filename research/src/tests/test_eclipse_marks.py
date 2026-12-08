import contextlib
import io
import math
import unittest

from antikythera import eclipse_marks


# The table of marks and the five groups of index letters of the lunar paragraphs, as static/paper/inscriptions.md has them
MARKS = '''\
| Cell | Mark | Letter |
|---|---|---|
| 2 | \\[Moon\\] | \\[Α\\] |
| 8 | Moon, hour 2 of the day; Sun, hour 1 | Β |
| 13 | Sun, hour 1 | Γ |
| 14 | \\[Moon\\] | \\[Δ\\] |
| 20 | Moon, hour 6 | Ε |
| 25 | Sun, hour 6 | Ζ |
| 26 | Moon, hour 7 of the day | Η |
| 31 | \\[Sun\\] | \\[Θ\\] |
| 32 | \\[Moon\\] | \\[Ι\\] |
| 37 | \\[Moon; Sun\\] | \\[Κ\\] |
| 43 | \\[Moon; Sun\\] | \\[Λ\\] |
| 49 | \\[Moon\\] | \\[Μ\\] |
| 55 | \\[Moon; Sun\\] | \\[Ν\\] |
| 60 | \\[Sun\\] | \\[Ξ\\] |
| 61 | Moon, \\[hour lost\\] | \\[Ο\\] |
| 67 | Moon, hour 8 of the night | Π |
| 72 | Sun, hour 2 of the night | Ρ |
| 73 | \\[Moon\\] | \\[Σ\\] |
| 78 | Sun, hour 1 | Τ |
| 79 | Moon, hour 10 of the day | Υ |
| 84 | \\[Moon; Sun\\] | \\[Φ\\] |
| 90 | \\[Moon; Sun\\] | \\[Χ\\] |
| 96 | \\[Moon\\] | \\[Ψ\\] |
| 102 | \\[Moon; Sun\\] | \\[Ω\\] |
| 107 | \\[Sun\\] | \\[Α̅\\] |
| 108 | \\[Moon\\] | \\[Β̅\\] |
| 114 | Moon, hour 12 of the day | Γ̅ |
| 119 | Sun, hour 12 of the night | Δ̅ |
| 120 | Moon, hour 12(?) of the day | Ε̅ |
| 125 | Moon, hour 8 of the day; Sun, hour 3 | Ζ̅ |
| 131 | Moon, hour 2; Sun, hour 9 of the night | Η̅ |
| 137 | Moon, hour 5 of the day; Sun, hour 12 | Θ̅ |
| 143 | \\[Moon\\] | \\[Ι̅\\] |
| 149 | \\[Moon; Sun\\] | \\[Κ̅\\] |
| 154 | \\[Sun\\] | \\[Λ̅\\] |
| 155 | \\[Moon\\] | \\[Μ̅\\] |
| 161 | \\[Moon\\] | \\[Ν̅\\] |
| 166 | \\[Sun\\] | \\[Ξ̅\\] |
| 167 | \\[Moon\\] | \\[Ο̅\\] |
| 172 | Moon, hour 6; Sun, hour 12 | Π̅ |
| 178 | Moon, hour 9; Sun, hour 9 | Ρ̅ |
| 184 | Moon, hour 4 of the day; Sun, hour 1 | Σ̅ |
| 190 | Moon, hour 9 of the day | Τ̅ |
| 196 | \\[Moon; Sun?\\] | \\[Υ̅\\] |
| 201 | \\[Sun\\] | \\[Φ̅\\] |
| 202 | \\[Moon\\] | \\[Χ̅\\] |
| 208 | \\[Moon\\] | \\[Ψ̅\\] |
| 213 | \\[Moon; Sun\\] | \\[Ω̅\\] |
| 219 | \\[Moon; Sun\\] | \\[Â\\] |

*Ζ̅ Π̅ Â Ο̅ Λ Ε̅*
*Χ Σ Θ̅ Η Σ̅ Χ̅ Β Μ̅*
*Ν Β̅ Ω Ο Κ̅ Δ Υ̅ Τ̅ Ε*
*Ι̅ Π Ψ Γ̅ Μ Ν̅ Α Ψ̅*
*Ρ̅ Ι Η̅ Υ Φ Κ Ω̅*
'''

CHECKS = '''\
table 2 worst difference 0.0402
solar order matches formula 4: True
Υ̅ Γ Κ̅ Ξ Ω Α̅ Ν Λ̅ Β Φ̅ Σ̅ Ζ Θ̅ Ρ Χ Δ̅ Λ Ξ̅ Â Ω̅ Π̅ Κ Ζ̅ Φ Τ Η̅ Θ Ρ̅
counts 38 lunar 28 solar
lunar latitude range -1.465 1.398
nearest unmarked full moon 1.175 farthest marked 1.465
lunar group sizes [6, 8, 9, 8, 7]
'''

MACRON = '\u0305'


class TestEclipseMarks(unittest.TestCase):

    def test_cells(self):
        cells = eclipse_marks.cells
        self.assertEqual(len(cells), 49)
        self.assertEqual(cells[0], (2, 'm', '-'))
        self.assertEqual(cells[1], (8, 'M', 'S'))
        self.assertEqual(cells[2], (13, '-', 'S'))
        self.assertEqual(cells[43], (196, 'm', 's?'))
        self.assertEqual(cells[48], (219, 'm', 's'))

        # The cells are months of the 223-month dial, in order, and each has a lunar mark, a solar mark or both
        months = [cell for cell, _, _ in cells]
        self.assertEqual(months, sorted(set(months)))
        self.assertGreaterEqual(months[0], 1)
        self.assertLessEqual(months[-1], 223)
        self.assertEqual({moon for _, moon, _ in cells}, {'M', 'm', '-'})
        self.assertEqual({sun for _, _, sun in cells}, {'S', 's', 's?', '-'})
        self.assertEqual(sum(moon != '-' for _, moon, _ in cells), 38)
        self.assertEqual(sum(sun != '-' for _, _, sun in cells), 28)
        self.assertEqual(sum(moon != '-' and sun != '-' for _, moon, sun in cells), 17)
        self.assertEqual(sum(moon == '-' and sun == '-' for _, moon, sun in cells), 0)

    def test_letters(self):
        letters = eclipse_marks.letters
        self.assertEqual(len(letters), 49)
        self.assertEqual(len(set(letters)), 49)

        # The alphabet, the alphabet again with a bar over each letter, and one more
        self.assertEqual(''.join(letters[:24]), eclipse_marks.GREEK)
        self.assertEqual(letters[24:48], [greek + MACRON for greek in eclipse_marks.GREEK])
        self.assertEqual(letters[48], '\u00c2')

    def test_letter(self):
        letter = eclipse_marks.letter
        self.assertEqual(list(letter), [cell for cell, _, _ in eclipse_marks.cells])
        self.assertEqual(list(letter.values()), eclipse_marks.letters)
        self.assertEqual(letter[2], '\u0391')
        self.assertEqual(letter[8], '\u0392')
        self.assertEqual(letter[102], '\u03a9')
        self.assertEqual(letter[107], '\u0391' + MACRON)
        self.assertEqual(letter[213], '\u03a9' + MACRON)
        self.assertEqual(letter[219], '\u00c2')

    def test_tables(self):
        months = {cell for cell, _, _ in eclipse_marks.cells}
        attested = {cell for cell, moon, sun in eclipse_marks.cells if 'M' in moon or 'S' in sun}

        # The surviving text is of marks the table has as attested, and an attested letter is beside surviving text
        self.assertEqual(set(eclipse_marks.TEXT), attested)
        self.assertEqual(attested - eclipse_marks.ATTESTED_LETTERS, {61})
        self.assertLess(eclipse_marks.ATTESTED_LETTERS, attested)
        self.assertLess(attested, months)

        # The letters of formula 4 are those of the 28 solar marks
        solar = [eclipse_marks.letter[cell] for cell, _, sun in eclipse_marks.cells if sun != '-']
        self.assertEqual(sorted(' '.join(eclipse_marks.SOLAR_GROUPS).split()), sorted(solar))
        self.assertEqual([len(group.split()) for group in eclipse_marks.SOLAR_GROUPS], [5, 5, 8, 6, 4])

    def test_latitude(self):
        sin5 = math.sin(math.radians(5))
        self.assertAlmostEqual(eclipse_marks.latitude(0), math.degrees(math.asin(sin5 * math.sin(math.radians(125)))), places=12)
        self.assertAlmostEqual(eclipse_marks.latitude(0), 4.094046680932532, places=12)
        self.assertAlmostEqual(eclipse_marks.latitude(2), -0.5519073623822325, places=12)
        self.assertAlmostEqual(eclipse_marks.latitude(13), 1.397977618279342, places=12)
        self.assertAlmostEqual(eclipse_marks.latitude(195.5), -eclipse_marks.latitude(84), places=12)

        # The latitude repeats after the 223 months of the dial and never passes 5 degrees
        for month in range(224):
            self.assertAlmostEqual(eclipse_marks.latitude(month + 223), eclipse_marks.latitude(month), places=9)
            self.assertLess(abs(eclipse_marks.latitude(month)), 5)

    def test_latitude_table2(self):
        # Formula 3 gives the latitudes of the paper's Table 2 to within 0.05 degrees
        self.assertEqual(len(eclipse_marks.TABLE2), 40)
        for month, value in eclipse_marks.TABLE2.items():
            self.assertAlmostEqual(eclipse_marks.latitude(month), value, delta=0.05, msg=month)
        worst = max(abs(eclipse_marks.latitude(month) - value) for month, value in eclipse_marks.TABLE2.items())
        self.assertEqual(round(worst, 4), 0.0402)

    def test_main(self):
        with contextlib.redirect_stdout(io.StringIO()) as stdout, contextlib.redirect_stderr(io.StringIO()) as stderr:
            eclipse_marks.main()
        self.assertEqual(stdout.getvalue(), MARKS)
        self.assertEqual(stderr.getvalue(), CHECKS)

    def test_main_table(self):
        with contextlib.redirect_stdout(io.StringIO()) as stdout, contextlib.redirect_stderr(io.StringIO()):
            eclipse_marks.main()
        lines = stdout.getvalue().split('\n')
        self.assertEqual(len(lines), 58)
        self.assertEqual(lines[:2], ['| Cell | Mark | Letter |', '|---|---|---|'])
        rows = [line.split(' | ') for line in lines[2:51]]
        self.assertEqual([int(row[0].removeprefix('| ')) for row in rows], [cell for cell, _, _ in eclipse_marks.cells])

        # Surviving text is plain and so is an attested letter; a restoration is in brackets
        self.assertEqual(lines[2], '| 2 | \\[Moon\\] | \\[\u0391\\] |')
        self.assertEqual(lines[3], '| 8 | Moon, hour 2 of the day; Sun, hour 1 | \u0392 |')
        self.assertEqual(lines[9], '| 31 | \\[Sun\\] | \\[\u0398\\] |')
        self.assertEqual(lines[11], '| 37 | \\[Moon; Sun\\] | \\[\u039a\\] |')
        self.assertEqual(lines[16], '| 61 | Moon, \\[hour lost\\] | \\[\u039f\\] |')
        self.assertEqual(lines[45], '| 196 | \\[Moon; Sun?\\] | \\[\u03a5' + MACRON + '\\] |')
        self.assertEqual(lines[50], '| 219 | \\[Moon; Sun\\] | \\[\u00c2\\] |')
        self.assertEqual(sum(row[1].startswith('\\[') for row in rows), 29)
        self.assertEqual(sum(row[2].startswith('\\[') for row in rows), 30)

        # The lunar paragraphs: five groups in italics that share out the 38 lunar marks
        self.assertEqual(lines[51], '')
        groups = [line.strip('*').split() for line in lines[52:57]]
        self.assertTrue(all(line.startswith('*') and line.endswith('*') for line in lines[52:57]))
        self.assertEqual([len(group) for group in groups], [6, 8, 9, 8, 7])
        lunar = [eclipse_marks.letter[cell] for cell, moon, _ in eclipse_marks.cells if moon != '-']
        self.assertEqual(sorted(sum(groups, [])), sorted(lunar))
        self.assertEqual(lines[57], '')
