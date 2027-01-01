#!/usr/bin/env python3
"""Build the folklore/*.html pages from tools/content/*.json and tools/glossary.json.

Usage:  python3 tools/build.py        (run from the site root, next to folklore/)

Add a page:  put tools/content/<id>.json next to the others (see c005_01.json for songs,
c003.json for prose), list it in its parent's "children", add glossary entries
(page = the id) to glossary.json, run the script.

Numbered song collections can set a localized "item_label" to replace "Вариант".
"""
import json, re, html, pathlib, string
import villages, sources

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT.parent / 'folklore'
BASE = 'https://bumbari.github.io/djambekov'
SITE = 'Нохчийн фольклор, Ш.А. Джамбеков'
SEARCH = ('<input type="search" class="search" placeholder="Поиск / Search" aria-label="Поиск">')
LANGS = [('ce', 'Нохчийн'), ('ru', 'Русский'), ('en', 'English')]
BRAND = 'ЛадувгӀа-ЛадогӀа'

def load(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))

def esc(s):
    return html.escape(s, quote=False)

def qa(s):
    return html.escape(s, quote=True)

def fmt(s):
    """Escape text, preserve line breaks, and keep letter+macron clusters in one (system) font."""
    s = s.replace('\r\n', '\n').replace('\r', '\n')
    escaped = esc(s).replace('\n', '<br>\n')
    return re.sub('([А-Яа-яЁё\u04c0])\u0304', lambda m: f'<span class="lv">{m.group(1)}\u0304</span>', escaped)

def mark(line, ents):
    """Wrap glossary words of a Chechen line. Returns (html, [entry ids in order])."""
    spans = []
    for e in ents:
        rx = re.compile(('' if e.get('anywhere') else r'(?<!\w)') + '(?:' + e['re'] + ')', re.I)
        spans += [(m.start(), m.end(), e['id']) for m in rx.finditer(line)]
    spans.sort(key=lambda t: (t[0], -(t[1] - t[0])))
    out, pos, ids = [], 0, []
    for s, e, i in spans:
        if s < pos:
            continue
        out += [fmt(line[pos:s]),
                f'<span class="w" data-g="{i}" role="button" tabindex="0">{fmt(line[s:e])}</span>']
        ids.append(i)
        pos = e
    out.append(fmt(line[pos:]))
    return ''.join(out), ids

def vocab(ids, G):
    seen, rows = set(), []
    for i in ids:
        if i in seen:
            continue
        seen.add(i)
        e = G[i]
        hw = ', '.join(f'<span class="hw">{fmt(h)}</span>' for h in e['hw'])
        gr = []
        if e.get('pl'):
            gr.append('мн. ' + fmt(e['pl']))
        if e.get('cls'):
            gr.append('кл. ' + esc(e['cls']))
        gr = f' <span class="gr">({"; ".join(gr)})</span>' if gr else ''
        rows.append(f'<div class="ent"><dt>{hw}{gr}</dt><dd><span lang="ru">{esc(e["ru"])}</span> '
                    f'<span lang="en" class="en">{esc(e["en"])}</span></dd></div>')
    if not rows:
        return ''
    return ('<details class="vocab"><summary>Слова / Words</summary><dl>' + ''.join(rows) + '</dl></details>')

def songs_panel(p, l, ents, G, used):
    out = []
    label = p.get('item_label', {}).get(l, 'Variant' if l == 'en' else 'Вариант')
    nums = [v['n'] for v in p['variants'] if v['n']]
    long = len(nums) > 5
    if long:
        links = ''.join(f'<a href="#{l}-v{n}">{n}</a>' for n in nums)
        out.append(f'<details class="jump"><summary>{esc(label)}: 1–{nums[-1]}</summary><nav>{links}</nav></details>')
    for v in p['variants']:
        n = v['n']
        out.append(f'<article class="song" id="{l}-v{n or 0}">')
        if n:
            title = v.get('title', {}).get(l)
            caption = f' <span class="variant-title" lang="{l}">{esc(title)}</span>' if title else ''
            out.append(f'<h2 class="vn">{esc(label)} {n}{caption}</h2>')
        ids = []
        for st in v[l]:
            lines = []
            for ln in st:
                if l == 'ce':
                    h, i = mark(ln, ents)
                    ids += i
                else:
                    h = fmt(ln)
                lines.append(f'<span class="l">{h}</span>')
            out.append('<p class="stz">' + ''.join(lines) + '</p>')
        if v.get('foot', {}).get(l):
            out.append(f'<p class="foot">{fmt(v["foot"][l])}</p>')
        if l == 'ce':
            out.append(vocab(ids, G))
            used.update(ids)
        out.append('</article>')
    if long:
        out.append('<a class="top" href="#main">↑ Наверх</a>')
    return ''.join(out)

def prose_panel(p, l, ents, G, used):
    out, ids = [], []
    paras = p['paras'][l]
    for para in paras:
        if l == 'ce':
            h, i = mark(para, ents)
            ids += i
        else:
            h = fmt(para)
        out.append(f'<p>{h}</p>')
    if p.get('foot', {}).get(l):
        out.append(f'<p class="foot">{fmt(p["foot"][l])}</p>')
    if p.get('sign', {}).get(l):
        out.append(f'<p class="sign">{fmt(p["sign"][l])}</p>')
    if l == 'ce':
        out.append(vocab(ids, G))
        used.update(ids)
    return ''.join(out)

def head(title, desc, path):
    tpl = string.Template((ROOT / 'head.html').read_text(encoding='utf-8'))
    return tpl.substitute(title=esc(title), qtitle=qa(title), desc=qa(desc), site=SITE,
                          base=BASE, url=f'{BASE}/folklore/{path}')

def note_html(lines):
    if not lines:
        return ''
    body = ''.join(f'<p>{fmt(x)}</p>' for x in lines)
    return f'<details class="note" lang="ce"><summary>Источник записи / Source</summary>{body}</details>'

def index_panel(p, pages):
    """Страница c549: вместо id страниц ставит ссылки на них и на их варианты."""
    out, links = [], []
    for line in p['paras']['ce'] + ['']:
        m = sources.MARK.match(line)
        if m:
            k = m.group(1)
            t = pages[k]
            v = ''.join(f' <a href="./{k}.html#ce-v{x["n"]}">{x["n"]}</a>' for x in t.get('variants', []) if x['n'])
            links.append(f'<a href="./{k}.html">→ {esc(t["title"]["ce"])}</a>' + (f' <small>варианты:{v}</small>' if v else ''))
            continue
        if links:
            out.append('<p>' + '<br>'.join(links) + '</p>')
            links = []
        if line:
            out.append(f'<p>{fmt(line)}</p>')
    return ''.join(out)

def chrome(crumbs, body, pager, gl_json=''):
    cr = ''
    if crumbs:
        items = ''.join(f'<li>{c}</li>' for c in crumbs)
        cr = f'<nav class="crumbs" aria-label="Где вы"><ol>{items}</ol></nav>'
    return f'''<body>
<a class="skip" href="#main">К тексту</a>
<header class="site">
<a class="brand" href="./index.html"><img src="../favicon.svg" alt="" width="36" height="36"><span>{BRAND}</span></a>
{cr}
</header>
<main id="main">
{pager}
{body}
{pager}
</main>
<footer class="site">
<p class="chan">@LADUGA_LADOGA</p>
<p class="cite">Ш.А. Джамбеков. Нохчийн фольклор. Грозный: Книга, 1990.</p>
</footer>
{gl_json}
</body>
</html>
'''

def pager(prev, nxt, titles):
    def a(pid, rel, label):
        if not pid:
            return '<span></span>'
        return f'<a rel="{rel}" href="./{pid}.html" >{label}<small lang="ce">{esc(titles[pid])}</small></a>'
    return (f'<nav class="pager" aria-label="Страницы">{a(prev, "prev", "‹ Пред.")}'
            f'<a href="./index.html">Содержание</a>{a(nxt, "next", "След. ›")}</nav>')

def build_toc_page(p, pages):
    lis = []
    for c in p['children']:
        t = pages[c]['title']
        lis.append(f'<li><a href="./{c}.html"><span class="t-ce" lang="ce">{esc(t["ce"])}</span>'
                   f'<span class="t-tr"><span lang="ru">{esc(t["ru"])}</span><span lang="en">{esc(t["en"])}</span></span></a></li>')
    t = p['title']
    body = (f'<h1 class="title" lang="ce">{esc(t["ce"])}</h1><p class="sub" lang="ru">{esc(t["ru"])}</p>'
            f'<p class="sub" lang="en">{esc(t["en"])}</p><ol class="toc">{"".join(lis)}</ol>')
    return body

def build_text_page(pid, p, ents, GI, used, pages):
    langs = LANGS[:1] if p.get('ce_only') else LANGS
    tabs = ''.join(f'<button type="button" role="tab" id="t-{l}" data-l="{l}" aria-controls="p-{l}" lang="{l}">{n}</button>'
                   for l, n in langs)
    panels = []
    for l, n in langs:
        if pid == 'c549' and l == 'ce':
            inner = index_panel(p, pages)
        else:
            inner = (songs_panel if p['kind'] == 'songs' else prose_panel)(p, l, ents, GI, used)
        panels.append(f'<section class="panel" id="p-{l}" role="tabpanel" aria-labelledby="t-{l}" lang="{l}">'
                      f'<p class="lang-tag">{n}</p><h1 class="title">{esc(p["title"][l])}</h1>{inner}</section>')
    bar = f'<div class="tabs" role="tablist" aria-label="Язык текста">{tabs}</div>' if len(langs) > 1 else ''
    body = bar + ''.join(panels)
    miss = [e['hw'][0] for e in ents if e['id'] not in used]
    if miss:
        print(f'WARNING {pid}: glossary words not found in the text: {miss}')
    return body

def build_words(G, titles):
    rows = []
    for e in sorted(G, key=lambda e: e['hw'][0].lower()):
        hw = ', '.join(f'<span class="hw">{fmt(h)}</span>' for h in e['hw'])
        rows.append(f'<div class="ent"><dt lang="ce">{hw}</dt><dd>{esc(e["ru"])} <span class="en" lang="en">{esc(e["en"])}</span>'
                    f'<a lang="ce" href="./{e["page"]}.html#ce">{esc(titles[e["page"]])}</a></dd></div>')
    body = f'<h1 class="title">Слова / Words</h1><div class="vocab"><dl data-filter>{"".join(rows)}</dl></div>'
    body = SEARCH + body
    (OUT / 'words.html').write_text(head('Слова', 'Чеченские слова из сборника с переводом.', 'words.html')
                                    + chrome([], body, ''), encoding='utf-8')

def build_index(book, pages):
    # book index
    top, last = [], None
    visible_toc = set(book['toc_ids'])
    for it in book['toc']:
        if it['id'] not in visible_toc:
            continue
        if it['child'] and last is not None:
            last['kids'].append(it)
        else:
            last = dict(it, kids=[])
            top.append(last)
    def entry(it):
        t = pages[it['id']]['title'] if it['id'] in pages else {}
        tr = ''.join(f'<span lang="{l}">{esc(t[l])}</span>' for l in ('ru', 'en') if t.get(l))
        inner = f'<span class="t-ce" lang="ce">{esc(it["title"])}</span><span class="t-tr">{tr}</span>'
        if t:
            return f'<a href="./{it["id"]}.html">{inner}</a>'
        return f'<span class="soon" title="Появится позже">{inner}</span>'
    lis = []
    for it in top:
        kids = ''
        if it['kids']:
            kids = '<ul>' + ''.join(f'<li>{entry(k)}</li>' for k in it['kids']) + '</ul>'
        lis.append(f'<li>{entry(it)}{kids}</li>')
    col = ''.join(f'<p>{fmt(x)}</p>' for x in book['colophon'])
    found = ''.join(f'<li hidden><a href="./{k}.html"><span class="t-ce" lang="ce">{esc(p["title"]["ce"])}</span>'
                    f'<span class="t-tr">{esc(p["title"]["ru"])} / {esc(p["title"]["en"])}</span></a></li>' for k, p in pages.items())
    body = ('<h1 class="title" lang="ce">Нохчийн фольклор</h1>'
            '<p class="sub" lang="ru">Чеченский фольклор</p><p class="sub" lang="en">Chechen Folklore</p>'
            '<p class="sub">Сборник Ш.А. Джамбекова. Оригинал, переводы на русский и английский, слова для запоминания.</p>'
            f'{SEARCH}<ol class="toc found" data-filter>{found}</ol>'
            f'<ul class="toc book">{"".join(lis)}</ul>'
            f'<details class="note"><summary>Выходные данные книги</summary><div class="colophon">{col}</div></details>'
            '<p><a href="./villages.html">Что записано в вашем селе / Ярташ</a></p>'
            '<p><a href="./words.html">Редкие и диалектные слова / Rare and dialect words</a></p>'
            )
    desc = ('Чеченский фольклор: сборник Ш.А. Джамбекова (Грозный, 1990). '
            'Оригинал, переводы на русский и английский, слова для запоминания.')
    (OUT / 'index.html').write_text(head('Нохчийн фольклор', desc, '') + chrome([], body, ''), encoding='utf-8')
    print('built index')

def walk(pid, pages):
    yield pid
    for c in pages[pid].get('children', []):
        yield from walk(c, pages)

def main():
    book, G = load('content/book.json'), load('glossary.json')
    GI = {e['id']: e for e in G}
    pages = {f.stem: json.loads(f.read_text(encoding='utf-8')) for f in (ROOT / 'content').glob('c*.json')}
    roots = [t['id'] for t in book['toc'] if t['id'] in set(book['toc_ids'])]
    order = list(dict.fromkeys(x for r in roots for x in walk(r, pages)))
    titles = {k: v['title']['ce'] for k, v in pages.items()}
    OUT.mkdir(exist_ok=True)
    src = sources.parse(pages['c549']['paras']['ce'])
    src.pop('c549', None)
    root_crumb = '<a lang="ce" href="./index.html">Нохчийн фольклор</a>'
    for pid, p in pages.items():
        i = order.index(pid)
        pg = pager(order[i - 1] if i else None, order[i + 1] if i + 1 < len(order) else None, titles)
        crumbs = [root_crumb]
        if p.get('parent'):
            crumbs.append(f'<a lang="ce" href="./{p["parent"]}.html">{esc(titles[p["parent"]])}</a>')
        crumbs.append(f'<span lang="ce" aria-current="page">{esc(p["title"]["ce"])}</span>')
        ents = [e for e in G if e['page'] == pid]
        used = set()
        desc = (f'{p["title"]["ru"]}. Чеченский фольклор из сборника Ш.А. Джамбекова: '
                'оригинал, переводы на русский и английский, слова для запоминания.')
        if p.get('ce_only'):
            desc = 'Источники записи текстов сборника Ш.А. Джамбекова (на чеченском языке).'
        body = (build_toc_page(p, pages) if p['kind'] == 'toc'
                else build_text_page(pid, p, ents, GI, used, pages))
        if p['kind'] != 'toc' or pid == 'c215':
            body += note_html(src.get(pid))
        gl = ''
        if used:
            data = {i: {k: GI[i][k] for k in ('hw', 'pl', 'cls', 'ru', 'en') if k in GI[i]} for i in sorted(used)}
            gl = f'<script type="application/json" id="gl">{json.dumps(data, ensure_ascii=False)}</script>'
        (OUT / f'{pid}.html').write_text(
            head(p['title']['ce'], desc, pid)
            + chrome(crumbs, body, pg, gl), encoding='utf-8')
        print('built', pid, f'({len(used)} glossary words)')
    build_index(book, pages)
    build_words(G, titles)
    (OUT / 'villages.html').write_text(head('Ярташ', 'Чеченский фольклор по сёлам, где он записан.', 'villages.html')
                                       + chrome([root_crumb], villages.body(pages, esc), ''), encoding='utf-8')

if __name__ == '__main__':
    main()
