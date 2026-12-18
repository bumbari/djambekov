#!/usr/bin/env python3
"""Replace Latin look-alike letters inside Chechen/Russian words with the Cyrillic ones.
Usage: python3 fix_homoglyphs.py <folder-or-file> [...]     (add --dry to only report)
Works on .html/.json/.txt. Words made only of Latin letters, and roman numerals, are left alone.
Words that still contain Latin letters or digits after the fix are printed for manual checking."""
import sys, re, pathlib, unicodedata
M = dict(zip('aceopxyABCEHKMOPTXYk', 'асеорхуАВСЕНКМОРТХУк'))
def sc(c):
    n = unicodedata.name(c, ''); return 'L' if 'LATIN' in n else 'C' if 'CYRILLIC' in n else None
def fix(w):
    o = ''
    for c in w:
        if c in M: o += M[c]
        elif c == 'I' and not re.fullmatch(r'[ХXIV]+', w): o += '\u04c0'
        else: o += c
    return o
def run(p, dry):
    s = p.read_text(encoding='utf-8'); n = 0
    def rep(m):
        nonlocal n; w = m.group(0)
        if {sc(c) for c in w if sc(c)} != {'L', 'C'} or re.fullmatch(r'Х[IVХ]+', w): return w
        f = fix(w); n += 1
        if re.search('[A-Za-z]', f): print('  manual check:', p.name, w, '->', f)
        return f
    t = re.sub(r"[A-Za-zА-Яа-яЁё\u04c0\u04cf]+", rep, s)
    if n and not dry: p.write_text(t, encoding='utf-8')
    if n: print(p.name, n, 'word(s)', '(dry run)' if dry else 'fixed')
if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x != '--dry']; dry = '--dry' in sys.argv
    for x in a:
        x = pathlib.Path(x)
        for p in ([x] if x.is_file() else sorted(x.rglob('*'))):
            if p.suffix in ('.html', '.json', '.txt') and p.is_file(): run(p, dry)
