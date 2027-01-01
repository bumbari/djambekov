"""Глобальный поиск слов из glossary.json.
На своей странице (page) и для длинных слов действует весь шаблон re. Короткая основа
(«зу\\w*», «йол\\w*») на других страницах захватывает чужие слова, поэтому там ищутся
только hw, pl, forms и формы, найденные на своей странице."""
import re, unicodedata

STOP = re.compile(r'(?:[двйб]ол(?:у|уш|чу|чун|ча|чуьнга|а|лу|лучу)?|[двйб]олчу\w*|нохч\w*|сайн|сайна|эр|бай|байна)$', re.I)

def plain(s):
    return unicodedata.normalize('NFD', s).replace('\u0304', '').replace('²', '').strip(' .')

def lines_of(p):
    return p.get('paras', {}).get('ce', []) + [x for v in p.get('variants', []) for st in v.get('ce', []) for x in st]

def compile_all(G, pages):
    """-> [(entry, шаблон для своей страницы, шаблон для остальных)]"""
    out = []
    for e in G:
        left = '' if e.get('anywhere') else r'(?<!\w)'
        full = re.compile(left + '(?:' + e['re'] + ')', re.I)
        other = full
        if e.get('local'):
            other = None
        elif min(len(unicodedata.normalize('NFC', plain(h))) for h in e['hw']) < 5:
            base = [plain(x) for x in e['hw'] + re.split(r'[,;]\s*', e.get('pl', ''))]
            forms = {x for x in base if x and full.search(x)} | {plain(x) for x in e.get('forms', [])}
            own = pages.get(e.get('page'))
            if own:
                forms |= {m.group() for x in lines_of(own) for m in full.finditer(x)}
            forms = sorted((f for f in forms if f and not STOP.match(f)), key=len, reverse=True)
            other = re.compile(left + '(?:' + '|'.join(map(re.escape, forms)) + r')(?!\w)', re.I) if forms else None
        out.append((e, full, other))
    return out

def for_page(compiled, pid, p):
    """Только те слова, что есть на странице: [(entry, шаблон)]."""
    text = '\n'.join(lines_of(p))
    res = []
    for e, full, other in compiled:
        rx = full if e.get('page') == pid else other
        if rx and rx.search(text):
            res.append((e, rx))
    return sorted(res, key=lambda r: r[0].get('page') != pid)  # свои статьи первыми
