#!/usr/bin/env python3
"""Build the folklore/*.html pages from tools/content/*.json and tools/glossary.json.

Usage:  python3 tools/build.py        (run from the site root, next to folklore/)

Add a page:  put tools/content/<id>.json next to the others (see c005_01.json for songs,
c003.json for prose), add its id to "order" in content/book.json, add glossary entries
(page = the id) to glossary.json, run the script.

Numbered song collections can set a localized "item_label" to replace "Вариант".
"""
import json, re, html, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT.parent / 'folklore'
BASE = 'https://bumbari.github.io/djambekov'
SITE = 'Нохчийн фольклор, Ш.А. Джамбеков'
LANGS = [('ce', 'Нохчийн'), ('ru', 'Русский'), ('en', 'English')]
BRAND = 'ЛадувгӀа-ЛадогӀа'.replace('Ӏ', '\u04c0')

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
    if l == 'en' and p.get('en_from_ru'):
        out.append('<p class="sub">English translation made from the Russian text.</p>')
    for v in p['variants']:
        n = v['n']
        out.append(f'<article class="song" id="{l}-v{n or 0}">')
        if n:
            title = v.get('title', {}).get(l)
            caption = f' <span class="variant-title" lang="{l}">{esc(title)}</span>' if title else ''
            label = p.get('item_label', {}).get(l, 'Вариант')
            out.append(f'<h2 class="vn"><span class="vh">{esc(label)} </span>{n}{caption}</h2>')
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
            nt = v.get('note')
            if nt:
                lab = f' (варианты {nt["range"]})' if nt.get('range') else ''
                out.append(f'<details class="note"><summary>Источник записи / Source{lab}</summary><p>{fmt(nt["text"])}</p></details>')
            out.append(vocab(ids, G))
            used.update(ids)
        out.append('</article>')
    return ''.join(out)

def prose_panel(p, l, ents, G, used):
    out, ids = [], []
    paras = p['paras'][l]
    source_note = None
    if l == 'ce' and p.get('parent') == 'c209':
        paras, source_note = paras[:-1], paras[-1]
    if l == 'en' and p.get('en_from_ru'):
        out.append('<p class="sub">English translation made from the Russian text.</p>')
    for para in paras:
        if l == 'ce':
            h, i = mark(para, ents)
            ids += i
        else:
            h = fmt(para)
        out.append(f'<p>{h}</p>')
    if source_note is not None:
        out.append(f'<details class="note"><summary>Источник записи / Source</summary><p>{fmt(source_note)}</p></details>')
    note = p.get('note')
    if l == 'ce' and note:
        lab = f' (варианты {note["range"]})' if note.get('range') else ''
        out.append(f'<details class="note"><summary>Источник записи / Source{lab}</summary><p>{fmt(note["text"])}</p></details>')
    elif p.get("sign", {}).get(l):
        out.append(f'<p class="sign">{fmt(p["sign"][l])}</p>')
    if l == 'ce':
        if p.get('summary_only'):
            ids.extend(e['id'] for e in ents)
        out.append(vocab(ids, G))
        used.update(ids)
    return ''.join(out)

def head(title, desc, path, depth_css='./styles/style.css', default_lang='ce'):
    url = f'{BASE}/folklore/{path}'
    return f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{esc(title)} | {SITE}</title>
<meta name="description" content="{qa(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" type="image/svg+xml" href="../favicon.svg">
<link rel="icon" type="image/x-icon" href="../favicon.ico">
<link rel="apple-touch-icon" href="../apple-touch-icon.png">
<meta property="og:title" content="{qa(title)}">
<meta property="og:description" content="{qa(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:type" content="image/png">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{BASE}/og-image.png">
<script>(function(){{var d=document.documentElement,l=location.hash.slice(1);d.classList.add('js');if(!/^(ce|ru|en)$/.test(l))l='{default_lang}';d.dataset.lang=l}})()</script>
<link rel="stylesheet" href="{depth_css}">
<script src="./scripts/main.js" defer></script>
</head>
'''

def chrome(pid, crumbs, body, pager, gl_json=''):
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
        return f'<a rel="{rel}" href="./{pid}.html" title="{qa(titles[pid])}">{label}</a>'
    return (f'<nav class="pager" aria-label="Страницы">{a(prev, "prev", "‹ Пред.")}'
            f'<a href="./index.html">Содержание</a>{a(nxt, "next", "След. ›")}</nav>')

def main():
    book, G = load('content/book.json'), load('glossary.json')
    GI = {e['id']: e for e in G}
    pages = {f.stem: json.loads(f.read_text(encoding='utf-8')) for f in (ROOT / 'content').glob('c*.json')}
    order = book['order']
    titles = {k: v['title']['ce'] for k, v in pages.items()}
    OUT.mkdir(exist_ok=True)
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
        if p.get('ru_full') and p.get('en_full'):
            desc = (f'{p["title"]["ru"]}. Чеченский фольклор из сборника Ш.А. Джамбекова: оригинал, '
                    f'переводы на русский и английский, слова для запоминания.')
        elif p.get('ru_full'):
            desc = (f'{p["title"]["ru"]}. Чеченский фольклор из сборника Ш.А. Джамбекова: оригинал, '
                    f'русский перевод, краткое содержание на английском языке.')
        elif p.get('summary_only'):
            desc = f'{p["title"]["ru"]}. Краткое содержание на русском и английском языках.'
        else:
            desc = (f'{p["title"]["ru"]}. Чеченский фольклор из сборника Ш.А. Джамбекова: оригинал, '
                    f'переводы на русский и английский, слова для запоминания.')
        if p['kind'] == 'toc':
            lis = []
            for c in p['children']:
                t = pages[c]['title']
                lis.append(f'<li><a href="./{c}.html"><span class="t-ce" lang="ce">{esc(t["ce"])}</span>'
                           f'<span class="t-tr"><span lang="ru">{esc(t["ru"])}</span><span lang="en">{esc(t["en"])}</span></span></a></li>')
            t = p['title']
            notes = []
            for l, n in LANGS:
                paragraphs = p.get('notes', {}).get(l, [])
                if paragraphs:
                    notes.append(f'<div class="toc-notes" lang="{l}"><p class="lang-tag">{n}</p>'
                                 + ''.join(f'<p>{fmt(para)}</p>' for para in paragraphs) + '</div>')
            body = (f'<h1 class="title" lang="ce">{esc(t["ce"])}</h1><p class="sub" lang="ru">{esc(t["ru"])}</p>'
                    f'<p class="sub" lang="en">{esc(t["en"])}</p>{"".join(notes)}<ol class="toc">{"".join(lis)}</ol>')
        else:
            tabs = ''.join(f'<button type="button" role="tab" id="t-{l}" data-l="{l}" aria-controls="p-{l}" lang="{l}">{n}</button>'
                           for l, n in LANGS)
            panels = []
            for l, n in LANGS:
                inner = (songs_panel if p['kind'] == 'songs' else prose_panel)(p, l, ents, GI, used)
                panels.append(f'<section class="panel" id="p-{l}" role="tabpanel" aria-labelledby="t-{l}" lang="{l}">'
                              f'<p class="lang-tag">{n}</p><h1 class="title">{esc(p["title"][l])}</h1>{inner}</section>')
            body = f'<div class="tabs" role="tablist" aria-label="Язык текста">{tabs}</div>{"".join(panels)}'
            miss = [e['hw'][0] for e in ents if e['id'] not in used]
            if miss:
                print(f'WARNING {pid}: glossary words not found in the text: {miss}')
        gl = ''
        if used:
            data = {i: {k: GI[i][k] for k in ('hw', 'pl', 'cls', 'ru', 'en') if k in GI[i]} for i in sorted(used)}
            gl = f'<script type="application/json" id="gl">{json.dumps(data, ensure_ascii=False)}</script>'
        (OUT / f'{pid}.html').write_text(
            head(p['title']['ce'], desc, pid, default_lang='ce')
            + chrome(pid, crumbs, body, pg, gl), encoding='utf-8')
        print('built', pid, f'({len(used)} glossary words)')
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
        if it['id'] in pages:
            return f'<a lang="ce" href="./{it["id"]}.html">{esc(it["title"])}</a>'
        return f'<span class="soon" lang="ce" title="Появится позже">{esc(it["title"])}</span>'
    lis = []
    for it in top:
        kids = ''
        if it['kids']:
            kids = '<ul>' + ''.join(f'<li>{entry(k)}</li>' for k in it['kids']) + '</ul>'
        lis.append(f'<li>{entry(it)}{kids}</li>')
    col = ''.join(f'<p>{fmt(x)}</p>' for x in book['colophon'])
    body = ('<h1 class="title" lang="ce">Нохчийн фольклор</h1>'
            '<p class="sub">Сборник Ш.А. Джамбекова. Оригинал, переводы на русский и английский, слова для запоминания.</p>'
            f'<ul class="toc book">{"".join(lis)}</ul>'
            f'<details class="note"><summary>Выходные данные книги</summary><div class="colophon">{col}</div></details>')
    desc = ('Чеченский фольклор: сборник Ш.А. Джамбекова (Грозный, 1990). '
            'Оригинал, переводы на русский и английский, слова для запоминания.')
    (OUT / 'index.html').write_text(head('Нохчийн фольклор', desc, '') + chrome('index', [], body, '', ''), encoding='utf-8')
    print('built index')

if __name__ == '__main__':
    main()
