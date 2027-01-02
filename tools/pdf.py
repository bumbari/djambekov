"""Две книги PDF из тех же JSON, что и сайт: чеченский + русский, чеченский + английский.
Запуск: python3 tools/pdf.py [ru] [en]   (нужны: pip install weasyprint, шрифт DejaVu Serif)."""
import sys, json, re, unicodedata
from weasyprint import HTML
import build as B, sources, words, villages

CSS = '''
@page { size: A4; margin: 16mm 14mm 18mm; @bottom-center { content: counter(page); font: 9pt "DejaVu Serif" } }
@page :first { @bottom-center { content: none } }
body { font: 9.5pt/1.38 "DejaVu Serif"; margin: 0 }
h1, h2, h3, h4 { break-after: avoid; line-height: 1.25 }
.part { break-before: page }
.cover { text-align: center; padding-top: 60mm }
.cover h1 { font-size: 26pt }
.imprint { break-before: page; font-size: 8.5pt }
.toc { break-before: page }
.toc a, .vil a { color: inherit; text-decoration: none }
.toc p { margin: 1pt 0 }
.toc a::after { content: leader(".") target-counter(attr(href), page) }
.d0 { font-weight: bold; margin-top: 5pt !important } .d1 { padding-left: 12pt } .d2 { padding-left: 24pt }
h2 { font-size: 13pt; margin: 14pt 0 6pt; border-bottom: .5pt solid #777 }
h3 { font-size: 9.5pt; margin: 8pt 0 3pt }
table { width: 100%; table-layout: fixed; border-collapse: collapse }
td, th { width: 50%; vertical-align: top; text-align: left; padding: 0 0 3pt 0 }
td + td, th + th { padding-left: 10pt }
h2 span, h2 small { display: inline-block; width: 49%; vertical-align: top; font-size: 13pt }
.foot, .src { font-size: 8pt; color: #333 }
.src { border-top: .5pt solid #aaa; margin-top: 5pt } .src p { margin: 1pt 0 }
.gl, .vil { columns: 2; column-gap: 10mm; font-size: 8.5pt }
.gl p, .vil p { margin: 0 0 2pt }
.vil h3 { margin: 6pt 0 2pt }
.vil a::after { content: ", " target-counter(attr(href), page) }
'''

def row(a, b, cls=''):
    return f'<tr class="{cls}"><td lang="ce">{a}</td><td>{b}</td></tr>'

def pairs(a, b):
    """Выравнивание по абзацам/строфам; при разном их числе — двумя сплошными колонками."""
    if len(a) == len(b):
        return list(zip(a, b))
    return [('<br>'.join(a), '<br>'.join(b))]

def text_page(p, l, odd):
    rows = []
    if p['kind'] == 'songs':
        label = p.get('item_label', {})
        for v in p['variants']:
            n = v['n']
            if n:
                head = [f'{B.esc(label.get(x, "Variant" if x == "en" else "Вариант"))} {n}' for x in ('ce', l)]
                for i, x in enumerate(('ce', l)):
                    if v.get('title', {}).get(x):
                        head[i] += '. ' + B.esc(v['title'][x])
                rows.append(f'<tr id="{p["id"]}-v{n}"><td><h3>{head[0]}</h3></td><td><h3>{head[1]}</h3></td></tr>')
            a, b = v['ce'], v.get(l, [])
            if len(a) != len(b):
                odd.add(p['id'])
            for s, t in pairs(['<br>'.join(map(B.fmt, x)) for x in a], ['<br>'.join(map(B.fmt, x)) for x in b]):
                rows.append(row(s, t))
            f = v.get('foot', {})
            if f:
                rows.append(row(B.fmt(f.get('ce', '')), B.fmt(f.get(l, '')), 'foot'))
    else:
        a, b = p['paras']['ce'], p['paras'].get(l, [])
        if len(a) != len(b):
            odd.add(p['id'])
        rows += [row(s, t) for s, t in pairs(list(map(B.fmt, a)), list(map(B.fmt, b)))]
        for key, cls in (('foot', 'foot'), ('sign', '')):
            f = p.get(key, {})
            if f:
                rows.append(row(B.fmt(f.get('ce', '')), B.fmt(f.get(l, '')), cls))
    return f'<table>{"".join(rows)}</table>'

def book(l):
    b, G = B.load('content/book.json'), B.load('glossary.json')
    pages = {f.stem: B.load(f'content/{f.name}') for f in (B.ROOT / 'content').glob('c*.json')}
    roots = [t['id'] for t in b['toc'] if t['id'] in set(b['toc_ids'])]
    order = [x for x in dict.fromkeys(x for r in roots for x in B.walk(r, pages)) if x != 'c549']
    src = sources.parse(pages['c549']['paras']['ce'])
    compiled = words.compile_all(G, pages)
    depth = lambda k: 0 if pages[k].get('parent') in (None, '') else 1 + depth(pages[k]['parent'])
    toc, body, used, odd = [], [], set(), set()
    for k in order:
        p, d = pages[k], min(depth(k), 2)
        ce, tr = B.esc(p['title']['ce']), B.esc(p['title'].get(l, ''))
        toc.append(f'<p class="d{d}"><a href="#{k}">{ce} / {tr}</a></p>')
        body.append(f'<h2 id="{k}" class="{"part" if d == 0 else ""}"><span lang="ce">{ce}</span> <small>{tr}</small></h2>')
        if p['kind'] != 'toc':
            body.append(text_page(p, l, odd))
            for e, rx in words.for_page(compiled, k, p):
                if any(rx.search(x) for x in words.lines_of(p)):
                    used.add(e['id'])
        if (p['kind'] != 'toc' or k == 'c215') and src.get(k):
            body.append('<div class="src" lang="ce">' + ''.join(f'<p>{B.fmt(x)}</p>' for x in src[k]) + '</div>')
    gl = []
    for e in sorted((e for e in G if e['id'] in used), key=lambda e: e['hw'][0].lower()):
        gl.append(f'<p><b lang="ce">{B.fmt(", ".join(e["hw"]))}</b> — {B.esc(e[l])}</p>')
    vil = []
    found = villages.collect(pages)
    for name in sorted(found, key=str.lower):
        links = []
        for k, ns in sorted(found[name].items()):
            if k not in order:
                continue
            nums = sorted(n for n in ns if n)
            anchor = f'{k}-v{nums[0]}' if nums else k
            label = f' ({", ".join(map(str, nums))})' if nums else ''
            links.append(f'<a href="#{anchor}">{B.esc(pages[k]["title"]["ce"])}{label}</a>')
        vil.append(f'<h3 lang="ce">{B.esc(name)}</h3><p>{"; ".join(links)}</p>')
    t = {'ru': ('Чеченский фольклор', 'Содержание', 'Слова', 'Сёла'),
         'en': ('Chechen Folklore', 'Contents', 'Glossary', 'Villages')}[l]
    extra = [('gl', t[2], gl), ('vil', t[3], vil)]
    toc += [f'<p class="d0"><a href="#x-{c}">{n}</a></p>' for c, n, _ in extra]
    html = (f'<html lang="{l}"><head><meta charset="utf-8"><title>Нохчийн фольклор / {t[0]}</title></head><body>'
            f'<div class="cover"><h1 lang="ce">Нохчийн фольклор</h1><h1>{t[0]}</h1></div>'
            '<div class="imprint">' + ''.join(f'<p>{B.fmt(x)}</p>' for x in b['colophon']) + '</div>'
            f'<div class="toc"><h2>Чулацам / {t[1]}</h2>{"".join(toc)}</div>' + ''.join(body)
            + ''.join(f'<h2 class="part" id="x-{c}">{n}</h2><div class="{c}">{"".join(x)}</div>' for c, n, x in extra)
            + '</body></html>')
    return html, odd

if __name__ == '__main__':
    import time
    from weasyprint import CSS as Style
    for l in sys.argv[1:] or ['ru', 'en']:
        t0 = time.time()
        html, odd = book(l)
        doc = HTML(string=html).render(stylesheets=[Style(string=CSS)])
        out = B.ROOT.parent / f'folklore_ce_{l}.pdf'
        doc.write_pdf(out)
        print(out.name, len(doc.pages), 'pages', round(time.time() - t0), 's')
        print('разное число строф/абзацев:', len(odd), ' '.join(sorted(odd)))
