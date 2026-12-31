"""«Источник записи»: разбор content/c549.json.
Строка с id страницы начинает блок; несколько id подряд делят одни записи."""
import re

MARK = re.compile(r'\s*(c\d{3}(?:_\d+)?)\s*$')

def heading(s):
    a = [c for c in re.sub(r'[1I|ӏ]', 'Ӏ', s) if c.isalpha() and c != 'Ӏ']
    return len(a) > 1 and sum(c.isupper() for c in a) / len(a) > .8

def numbers(line):
    """Номера вариантов в начале записи: «3, 5-7. …» -> {3, 5, 6, 7}."""
    m = re.match(r'\d+(?:\s*[-–,.]\s*\d+)*(?=\.?\s*[^\d\s])', line)
    out = set()
    for a, b in re.findall(r'(\d+)(?:\s*[-–]\s*(\d+))?', m.group(0) if m else ''):
        out.update(range(int(a), int(b or a) + 1))
    return out

def parse(paras):
    """id страницы -> список строк источника."""
    out, ids, body, note = {}, [], False, False
    for line in paras:
        m = MARK.match(line)
        if m:
            if body:
                ids, body, note = [], False, False
            ids.append(m.group(1))
        elif line.startswith('___'):
            note = True
        elif not heading(line):
            body = True
            to = ids
            if note and line.startswith('*'):  # сноска: страницам раздела со знаком *
                to = [k for k, v in out.items() if ids and k[:4] == ids[0][:4]
                      and any('*' in x for x in v)] or ids
            for i in to:
                out.setdefault(i, []).append(line)
    return out
