"""The eclipse marks of static/paper/inscriptions.md, from Iversen and Jones 2019 (Table 5, section 2.4, formula 3).

Prints the table of 49 marks and the letter groups of the conjectured lunar paragraphs to stdout, and checks to
stderr: formula 3 reproduces the paper's Table 2, and sorting the solar marks by latitude reproduces the order
of index letters in its formula 4.

    python3 -m antikythera.eclipse_marks
"""
import math
import sys

GREEK = 'ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ'
# Table 5: cell, lunar, solar. Upper case = attested, lower case = deduced (brackets in the table), '-' = none
TABLE5 = """2 m -|8 M S|13 - S|14 m -|20 M -|25 - S|26 M -|31 - s|32 m -|37 m s|43 m s|49 m -|55 m s
60 - s|61 M -|67 M -|72 - S|73 m -|78 - S|79 M -|84 m s|90 m s|96 m -|102 m s|107 - s|108 m -
114 M -|119 - S|120 M -|125 M S|131 M S|137 M S|143 m -|149 m s|154 - s|155 m -|161 m -|166 - s|167 m -
172 M S|178 M S|184 M S|190 M -|196 m s?|201 - s|202 m -|208 m -|213 m s|219 m s"""
# Letters attested on the dial (Table 5 without brackets)
ATTESTED_LETTERS = {8, 13, 20, 25, 26, 67, 72, 78, 79, 114, 119, 120, 125, 131, 137, 172, 178, 184, 190}
# Section 2.4, the edition of the surviving marks
TEXT = {
    8: 'Moon, hour 2 of the day; Sun, hour 1', 13: 'Sun, hour 1', 20: 'Moon, hour 6', 25: 'Sun, hour 6',
    26: 'Moon, hour 7 of the day', 61: 'Moon, \\[hour lost\\]', 67: 'Moon, hour 8 of the night', 72: 'Sun, hour 2 of the night',
    78: 'Sun, hour 1', 79: 'Moon, hour 10 of the day', 114: 'Moon, hour 12 of the day', 119: 'Sun, hour 12 of the night',
    120: 'Moon, hour 12(?) of the day', 125: 'Moon, hour 8 of the day; Sun, hour 3', 131: 'Moon, hour 2; Sun, hour 9 of the night',
    137: 'Moon, hour 5 of the day; Sun, hour 12', 172: 'Moon, hour 6; Sun, hour 12', 178: 'Moon, hour 9; Sun, hour 9',
    184: 'Moon, hour 4 of the day; Sun, hour 1', 190: 'Moon, hour 9 of the day'
}
TABLE2 = {2: -0.552, 8: 0.900, 13: 1.402, 19: -1.062, 25: 0.716, 31: -0.367, 37: 0.017, 43: 0.334, 49: -0.683, 55: 1.029, 60: 1.274,
          66: -0.932, 72: 0.585, 78: -0.235, 84: -0.116, 90: 0.466, 96: -0.814, 102: 1.158, 107: 1.146, 113: -0.802, 119: 0.454,
          125: -0.103, 131: -0.248, 137: 0.598, 143: -0.944, 148: -1.358, 149: 1.287, 154: 1.017, 160: -0.671, 166: 0.322, 172: 0.029,
          178: -0.380, 184: 0.729, 190: -1.074, 195: -1.230, 196: 1.414, 201: 0.887, 207: -0.540, 213: 0.190, 219: 0.161}
SOLAR_GROUPS = ['Υ̅ Γ Κ̅ Ξ Ω', 'Α̅ Ν Λ̅ Β Φ̅', 'Σ̅ Ζ Θ̅ Ρ Χ Δ̅ Λ Ξ̅', 'Â Ω̅ Π̅ Κ Ζ̅ Φ', 'Τ Η̅ Θ Ρ̅']


def latitude(i):
    return math.degrees(math.asin(math.sin(math.radians(5)) * math.sin(math.radians(360 * 19 / 223 * i + 125.0))))


cells = [(int(cell), moon, sun) for cell, moon, sun in (item.split() for item in TABLE5.replace('\n', '|').split('|'))]
letters = list(GREEK) + [l + '̅' for l in GREEK] + ['Â']
assert len(cells) == 49 == len(letters)
letter = {cell: letters[k] for k, (cell, _, _) in enumerate(cells)}


def main():
    # Checks: formula 3 reproduces Table 2; the solar marks sorted by latitude reproduce formula 4
    worst = max(abs(latitude(i) - value) for i, value in TABLE2.items())
    solar = sorted((c for c, _, s in cells if s != '-'), key=lambda c: -latitude(c))
    flat = ' '.join(SOLAR_GROUPS).split()
    print('table 2 worst difference', round(worst, 4), file=sys.stderr)
    print('solar order matches formula 4:', [letter[c] for c in solar] == flat, file=sys.stderr)
    print(' '.join(letter[c] for c in solar), file=sys.stderr)
    print('counts', sum(m != '-' for _, m, _ in cells), 'lunar', len(solar), 'solar', file=sys.stderr)

    # Lunar marks: latitude at full moon, half a month before the conjunction that ends the cell
    # (at full moon the Moon is half a turn round from the Sun)
    lunar = sorted(((-latitude(c - 0.5), c) for c, m, _ in cells if m != '-'), reverse=True)
    print('lunar latitude range', round(lunar[-1][0], 3), round(lunar[0][0], 3), file=sys.stderr)
    others = [abs(latitude(c - 0.5)) for c in range(1, 224) if c not in {x for _, x in lunar}]
    print('nearest unmarked full moon', round(min(others), 3), 'farthest marked', round(max(abs(b) for b, _ in lunar), 3), file=sys.stderr)
    limit = max(abs(b) for b, _ in lunar) + 1e-9
    width = 2 * limit / 5
    groups = [[] for _ in range(5)]
    for beta, cell in lunar:
        groups[min(4, int((limit - beta) / width))].append(cell)
    print('lunar group sizes', [len(g) for g in groups], file=sys.stderr)

    print('| Cell | Mark | Letter |\n|---|---|---|')
    for cell, moon, sun in cells:
        restored = '\\[' + '; '.join(p for p in ('Moon' if moon != '-' else '', ('Sun' + sun[1:]) if sun != '-' else '') if p) + '\\]'
        mark = TEXT.get(cell, restored)
        shown = letter[cell] if cell in ATTESTED_LETTERS else f'\\[{letter[cell]}\\]'
        print(f'| {cell} | {mark} | {shown} |')
    print()
    for group in groups:
        print('*' + ' '.join(letter[c] for c in group) + '*')


if __name__ == "__main__":  # pragma: no cover
    main()
