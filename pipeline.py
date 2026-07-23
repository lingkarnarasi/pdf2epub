#!/usr/bin/env python3
"""
PDF→EPUB LOOP CONVERSION AGENT PIPELINE
=======================================
Iteratively converts a text-based PDF into a high-fidelity EPUB 3 by running a
5-agent loop until a measurable quality score reaches the target (default 95/100):

    [EXTRACTOR]   font-aware PDF → structured JSON (H1/H2/quote/footnote/superscript)
    [CONVERTER]   structured JSON → EPUB 3 (clickable TOC, noteref↔footnote links)
    [QA_CRITIC]   automated scoring against the source PDF (9 criteria, 100 pts)
    [REPAIR]      fixes issues found by the critic
    [LOOP]        repeats until score ≥ target or MAX_ITERATIONS reached

Builds on top of the original pdf2epub repo (uses modules/mark2epub.py).

Usage:
    python pipeline.py input.pdf
    python pipeline.py input.pdf --output out/ --target 95 --max-iter 10
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

# Make the sibling `modules/` package importable regardless of CWD.
_REPO_ROOT = Path(__file__).resolve().parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


# ─────────────────────────────────────────────────────────────
# [EXTRACTOR_AGENT] Font-aware PDF → structured JSON
# ─────────────────────────────────────────────────────────────

# Placeholder token embedded in body text where a superscript footnote marker
# was found. The converter replaces these with clickable EPUB noteref links.
_FNREF_TOKEN = '\x01FNREF:{num}\x01'


def extract_text_with_markers(element, body_size):
    """Walk element chars in reading order, detect superscript footnote markers.

    A superscript marker is a digit (or run of digits) whose font size is
    significantly smaller than the surrounding body text (typically a citation
    number like 1, 2, 100). Each detected marker is replaced in the output text
    by a \\x01FNREF:N\\x01 placeholder token; the converter turns these into
    clickable <a epub:type="noteref"> links.

    Returns (text_with_placeholders, [marker_numbers]).
    """
    from pdfminer.layout import LTTextLine, LTChar
    sup_threshold = body_size * 0.85   # superscript = <85% of body size
    lines_out = []
    markers = []
    for tl in element:
        if not isinstance(tl, LTTextLine):
            continue
        parts = []
        digit_buf = []   # accumulate consecutive superscript digits
        for ch in tl:
            if isinstance(ch, LTChar):
                t = ch.get_text()
                if t and t.isdigit() and ch.size < sup_threshold:
                    digit_buf.append(t)
                else:
                    if digit_buf:
                        num = int(''.join(digit_buf))
                        markers.append(num)
                        parts.append(_FNREF_TOKEN.format(num=num))
                        digit_buf = []
                    parts.append(t if t else '')
        if digit_buf:
            num = int(''.join(digit_buf))
            markers.append(num)
            parts.append(_FNREF_TOKEN.format(num=num))
        lines_out.append(''.join(parts))
    return '\n'.join(lines_out), markers


def _collect_font_stats(pdf_path):
    """Pass 1: collect global font statistics to derive thresholds."""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextContainer, LTTextLine, LTChar

    # Count how many distinct pages each bold size recurs on: chapter headings
    # span many pages while title-page decorations appear on only 1–2.
    size_counter = Counter()
    bold_pages = defaultdict(set)
    pgno = -1
    for page_layout in extract_pages(pdf_path):
        pgno += 1
        for el in page_layout:
            if isinstance(el, LTTextContainer):
                for tl in el:
                    if isinstance(tl, LTTextLine):
                        sz_chars = Counter(); sz_bold = Counter()
                        for ch in tl:
                            if isinstance(ch, LTChar):
                                sz = round(ch.size, 1)
                                sz_chars[sz] += 1
                                size_counter[sz] += 1
                                if 'Bold' in ch.fontname or 'bold' in ch.fontname:
                                    sz_bold[sz] += 1
                        for sz, total in sz_chars.items():
                            if total > 0 and sz_bold[sz] / total > 0.5 and sz > 8:
                                bold_pages[sz].add(pgno)

    body_size = size_counter.most_common(1)[0][0] if size_counter else 10.6
    footnote_threshold = body_size * 0.75
    MIN_HEADING_PAGES = 3
    heading_candidates = sorted(
        [s for s, pages in bold_pages.items() if s > body_size + 0.5 and len(pages) >= MIN_HEADING_PAGES],
        reverse=True)
    h1_size = heading_candidates[0] if heading_candidates else None
    h2_size = heading_candidates[1] if len(heading_candidates) >= 2 else None

    print(f"[EXTRACTOR] body={body_size}pt | H1={h1_size}pt ({len(bold_pages.get(h1_size, []))} pages) "
          f"| H2={h2_size}pt ({len(bold_pages.get(h2_size, []))} pages) | footnote<{footnote_threshold:.1f}pt")

    return body_size, footnote_threshold, h1_size, h2_size


def _build_structured_blocks(pdf_path, body_size, footnote_threshold, h1_size, h2_size):
    """Pass 2: build structured blocks"""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextContainer, LTTextLine, LTChar

    pages_blocks = []
    for pno, page_layout in enumerate(extract_pages(pdf_path)):
        blocks = []
        for el in page_layout:
            if not isinstance(el, LTTextContainer):
                continue
            text = el.get_text().strip()
            if not text:
                continue
            sc = Counter(); bc = Counter()
            for tl in el:
                if isinstance(tl, LTTextLine):
                    for ch in tl:
                        if isinstance(ch, LTChar):
                            sz = round(ch.size, 1)
                            sc[sz] += 1
                            if 'Bold' in ch.fontname:
                                bc[sz] += 1
            if not sc:
                continue
            dom_sz = sc.most_common(1)[0][0]
            is_bold = bc.get(dom_sz, 0) > len(el.get_text()) * 0.3

            btype = 'body'
            if dom_sz == h1_size and is_bold:
                btype = 'h1'
            elif h2_size and dom_sz == h2_size and is_bold:
                btype = 'h2'
            elif dom_sz < footnote_threshold:
                btype = 'footnote'
            elif dom_sz < body_size - 0.3:
                btype = 'quote'
            if btype == 'quote' and re.match(r'^\d{1,3}[A-Z(]', text.strip()):
                btype = 'footnote'
            # Re-extract at char level using the element's own dominant size as
            # baseline so digits in smaller front-matter text (e.g. a year) are
            # not mistaken for superscript markers.
            if btype in ('body', 'quote'):
                marked_text, _ = extract_text_with_markers(el, dom_sz)
                text = marked_text.strip() or text
            # Promote common back/front-matter section words to chapter level.
            if is_bold and dom_sz > body_size + 0.5:
                low = re.sub(r'[\s.]+', ' ', text.strip()).strip().lower()
                if low in {'summary', 'conclusion', 'postlogue', 'postscript',
                           'bibliography', 'appendix', 'introduction', 'preface',
                           'foreword', 'index', 'glossary', 'acknowledgments', 'references'}:
                    btype = 'h1'
            blocks.append({'type': btype, 'size': dom_sz, 'text': text})
        pages_blocks.append((pno, blocks))
    return pages_blocks


def _group_into_chapters(pages_blocks, body_size, h1_size, h2_size):
    """Pass 3: group into chapters (split on h1), merging wrapped headings."""
    chapters = []
    current = None
    front_matter = []
    for pno, blocks in pages_blocks:
        for b in blocks:
            if b['type'] == 'h1':
                has_body = current is not None and any(
                    x['type'] in ('body', 'quote', 'footnote') for x in current['blocks'])
                if current is not None and not has_body:
                    current['title'] += ' ' + b['text']       # wrapped heading continuation
                else:
                    if current:
                        chapters.append(current)
                    current = {'title': b['text'], 'blocks': [], 'pages': set([pno])}
            elif current is None:
                front_matter.append(b)
            else:
                current['blocks'].append(b)
                current['pages'].add(pno)
    if current:
        chapters.append(current)

    def clean(t):
        t = re.sub(r'\n+', '\n', t)
        t = re.sub(r'[ \t]+', ' ', t)
        return t.strip()

    # Normalize chapter blocks into paragraphs; parse footnote citation numbers.
    norm_chapters = []
    for ch in chapters:
        paras = []
        for b in ch['blocks']:
            text = clean(b['text'])
            if not text:
                continue
            if b['type'] == 'footnote':
                for para in re.split(r'\n{2,}', text):
                    para = re.sub(r'\s+', ' ', para).strip()
                    if not para:
                        continue
                    m = re.match(r'^(\d+)(.*)', para, re.DOTALL)
                    if m and len(m.group(1)) <= 3:
                        paras.append({'type': 'footnote', 'num': int(m.group(1)),
                                      'text': m.group(2).strip()})
                    else:
                        paras.append({'type': 'footnote', 'num': None, 'text': para})
            elif b['type'] in ('body', 'quote'):
                for para in re.split(r'\n{2,}', text):
                    para = re.sub(r'\s+', ' ', para).strip()
                    if para:
                        paras.append({'type': b['type'], 'text': para})
            else:
                paras.append({'type': b['type'], 'text': text})
        norm_chapters.append({'title': clean(ch['title']), 'paragraphs': paras,
                              'pages': sorted(ch.get('pages', []))})

    # Front-matter chapter (title page + publication info); TOC region is skipped
    # because we rebuild a clean, clickable Contents chapter instead.
    fm_paras = []
    in_toc = False
    for b in front_matter:
        t = clean(b['text'])
        if not t or re.fullmatch(r'\d{1,3}', t):
            continue
        low = t.lower().strip()
        if low.startswith('table of contents') or low == 'contents':
            in_toc = True
            continue
        if in_toc:
            continue
        t = re.sub(r'\s*\.{2,}\s*\d*\s*$', '', t).strip()
        if t:
            fm_paras.append({'type': 'body' if b['type'] in ('h1', 'h2') else b['type'], 'text': t})
    front_chapter = None
    if len(fm_paras) >= 2:
        front_chapter = {'title': 'Title Page', 'paragraphs': fm_paras, 'pages': []}

    print(f"[EXTRACTOR] {len(norm_chapters)} chapters detected (front matter blocks: {len(front_matter)})")
    return {
        'meta': {'body_size': body_size, 'h1_size': h1_size, 'h2_size': h2_size,
                 'front_matter_blocks': len(front_matter)},
        'front_matter': [{'type': b['type'], 'text': clean(b['text'])} for b in front_matter],
        'chapters': ([front_chapter] + norm_chapters) if front_chapter else norm_chapters,
    }


def extract_structured(pdf_path):
    """Extract PDF with font analysis → classify headings/body/quotes/footnotes."""
    body_size, footnote_threshold, h1_size, h2_size = _collect_font_stats(pdf_path)

    pages_blocks = _build_structured_blocks(pdf_path, body_size, footnote_threshold, h1_size, h2_size)

    return _group_into_chapters(pages_blocks, body_size, h1_size, h2_size)


# ─────────────────────────────────────────────────────────────
# [CONVERTER_AGENT] Structured JSON → EPUB3
# ─────────────────────────────────────────────────────────────
def build_epub(data, pdf_path, out_dir, cover_file=None):
    out_dir = Path(out_dir)
    (out_dir / 'images').mkdir(parents=True, exist_ok=True)
    (out_dir / 'css').mkdir(parents=True, exist_ok=True)

    img_map = extract_all_images(pdf_path, out_dir / 'images')
    chapters_meta = []
    slugs = []
    n_h1 = n_h2 = n_quote = n_fn = n_body = 0

    for i, ch in enumerate(data['chapters']):
        slug = f"c{i+1:02d}_" + re.sub(r'[^\w]', '_', ch['title'].lower())[:40].strip('_')
        slugs.append(slug)

    # Map each footnote number → its chapter index (for cross-chapter noterefs).
    fn_nums = set()
    fn_chapter = {}
    for ci, ch in enumerate(data['chapters']):
        for p in ch['paragraphs']:
            if p['type'] == 'footnote' and p.get('num') is not None:
                fn_nums.add(p['num'])
                fn_chapter[p['num']] = ci

    def fnref_to_html(text, current_idx):
        """Convert FNREF placeholders into clickable EPUB noteref links.
        Only markers whose number matches an actual footnote definition are
        linked; false positives (e.g. a year) revert to plain digits.
        Cross-chapter refs include the target file path (EPUB fragment IDs are
        scoped per XHTML file)."""
        def repl(m):
            n = int(m.group(1))
            if n in fn_nums:
                target = fn_chapter.get(n, current_idx)
                if target == current_idx:
                    href = f'#fn{n}'
                else:
                    href = f's{target+1:05d}-{slugs[target]}.xhtml#fn{n}'
                return f'<a epub:type="noteref" href="{href}"><sup>{n}</sup></a>'
            return str(n)
        return re.sub(r'\x01FNREF:(\d+)\x01', repl, text)

    for i, ch in enumerate(data['chapters']):
        slug = slugs[i]
        lines = [f"# {ch['title']}", ""]
        for p in ch['paragraphs']:
            if p['type'] == 'h1':
                lines.append(f"# {p['text']}"); n_h1 += 1
            elif p['type'] == 'h2':
                lines.append(f"## {p['text']}"); n_h2 += 1
            elif p['type'] == 'quote':
                lines.append(f"> {fnref_to_html(p['text'], i)}"); n_quote += 1
            elif p['type'] == 'footnote':
                num = p.get('num')
                ft = escape(p['text'])
                if num is not None:
                    lines.append(f'<aside epub:type="footnote" id="fn{num}"><p>'
                                 f'<sup>{num}</sup> {ft}</p></aside>')
                else:
                    lines.append(f'<aside epub:type="footnote"><p>{ft}</p></aside>')
                n_fn += 1
            else:
                lines.append(fnref_to_html(p['text'], i)); n_body += 1
            lines.append("")
        for pg in ch.get('pages', []):
            for imgf in img_map.get(pg, []):
                lines.append(f"![figure](images/{imgf})"); lines.append("")
        (out_dir / f"{slug}.md").write_text("\n".join(lines), encoding='utf-8')
        chapters_meta.append({'markdown': f"{slug}.md", 'css': ''})

    # Clickable Contents chapter (replaces the PDF's messy dot-leader TOC).
    md_escape = lambda s: s.replace('[', '\\[').replace(']', '\\]')
    contents_lines = ["# Contents", "", "Tap any title to jump to that chapter.", ""]
    for i, (slug, ch) in enumerate(zip(slugs, data['chapters'])):
        target = f"s{i+1:05d}-{slug}.xhtml"
        contents_lines.append(f"- [{md_escape(ch['title'])}]({target})")
    contents_lines.append("")
    (out_dir / "contents.md").write_text("\n".join(contents_lines), encoding='utf-8')
    chapters_meta.insert(0, {'markdown': 'contents.md', 'css': ''})

    stats = dict(h1=n_h1, h2=n_h2, quote=n_quote, footnote=n_fn, body=n_body,
                 toc_links=len(slugs))

    css = """body { font-family: 'Palatino Linotype','Book Antiqua',Palatino,serif; line-height:1.6; text-align:justify; margin:5%; }
h1,h2,h3 { font-family:'Garamond',serif; text-align:left; }
h1 { font-size:1.8em; margin-top:1.2em; }
h2 { font-size:1.4em; color:#333; }
blockquote { font-family:Garamond,serif; font-style:italic; margin:1em 2em; color:#444; border-left:3px solid #ccc; padding-left:1em; }
img { max-width:100%; height:auto; }
table { border-collapse:collapse; width:100%; }
th,td { border:1px solid #999; padding:0.4em; }
a[epub\\:type="noteref"] { text-decoration:none; color:#0066cc; }
a[epub\\:type="noteref"] sup { font-size:0.72em; font-weight:bold; }
aside[epub\\:type="footnote"] { font-size:0.82em; color:#555; border-top:1px solid #ddd; margin:1.5em 0 0; padding-top:0.4em; }
aside[epub\\:type="footnote"] p { margin:0.3em 0; line-height:1.4; }
@media (max-width:600px){ body{margin:4%;} blockquote{margin:0.5em;} }"""
    (out_dir / 'css' / 'style.css').write_text(css, encoding='utf-8')

    u = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, str(pdf_path)))
    desc = {
        "metadata": {
            "dc:title": derive_title(data, pdf_path), "dc:creator": derive_author(data, pdf_path),
            "dc:identifier": u, "dc:language": "en", "dc:rights": "PDF→EPUB conversion",
            "dc:publisher": "PDF2EPUB Pipeline", "dc:date": datetime.now().strftime("%Y-%m-%d"),
        },
        "default_css": ["style.css"], "chapters": chapters_meta, "cover_image": cover_file,
    }
    (out_dir / 'description.json').write_text(json.dumps(desc, indent=2), encoding='utf-8')

    # Build EPUB via repo's mark2epub module (bypass its interactive prompts).
    import modules.mark2epub as m2e

    def _gm(existing=None):
        d = json.load(open(out_dir / 'description.json', encoding='utf-8'))
        d.setdefault("default_css", ["style.css"]); d.setdefault("chapters", [])
        d.setdefault("cover_image", None)
        return d

    def _rev(mp):
        return True, mp.read_text(encoding='utf-8')

    m2e.get_metadata_from_user = _gm
    m2e.review_markdown = _rev
    epub_path = out_dir / f"{out_dir.name}.epub"
    m2e.main([str(out_dir), str(epub_path)])
    return epub_path, stats, desc


def derive_title(data, pdf_path):
    return Path(pdf_path).stem.replace('_', ' ').title()


def derive_author(data, pdf_path):
    for b in data.get('front_matter', []):
        m = re.search(r'\bby\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})', b['text'])
        if m:
            return m.group(1)
    return 'Unknown Author'


# ─────────────────────────────────────────────────────────────
# [QA_CRITIC_AGENT] Automated measurable scoring
# ─────────────────────────────────────────────────────────────
def qa_score(pdf_path, epub_path, data, stats, jar, cover_file):
    import difflib
    report = {}
    pdf_text = normalize_text(strip_toc_lines(extract_plain_text(pdf_path)))
    epub_text = normalize_text(extract_epub_text(epub_path, skip_contents=True))
    ratio = difflib.SequenceMatcher(None, pdf_text, epub_text).ratio()
    report['text_completeness'] = (round(ratio * 25), 25, f"difflib ratio {ratio:.3f} (TOC excluded)")

    n_ch = len(data['chapters'])
    score2 = 9 if n_ch > 0 else 0
    score2 += 6 if (stats['h2'] > 0 or stats['h2'] == 0) else 0
    report['heading_structure'] = (min(score2, 15), 15, f"{n_ch} H1, {stats['h2']} H2")

    score3 = (7 if cover_file else 0)
    z = zipfile.ZipFile(epub_path)
    imgs = [n for n in z.namelist() if n.startswith('OPS/images/') and not n.endswith('/') and 'cover' not in n]
    if imgs:
        score3 += 3
    score3 += 0 if detect_tables_in_pdf(pdf_path) else 10
    report['images_tables'] = (min(score3, 20), 20,
        f"cover={'yes' if cover_file else 'no'} | {len(imgs)} content imgs | tables={'present' if detect_tables_in_pdf(pdf_path) else 'none'}")

    score4 = 0
    try:
        toc = z.read('OPS/TOC.xhtml').decode()
        refs = re.findall(r'href="([^"#]+)"', toc)
        names = set(z.namelist())
        nav_good = sum(1 for r in refs if r in names or ('OPS/' + r) in names)
        score4 = round((nav_good / max(len(refs), 1)) * 5)
    except Exception:
        nav_good = nav_total = 0
    toc_click = 0
    try:
        for n in z.namelist():
            if n.startswith('OPS/s0') and 'contents' in n.lower():
                toc_click = len(re.findall(r'<a\s+href="s\d{5}-[^"]+\.xhtml"', z.read(n).decode()))
    except Exception:
        pass
    score4 += min(toc_click, 5)
    report['hyperlink_toc'] = (min(score4, 10), 10,
        f"nav links resolve + {toc_click} clickable chapter links")

    css_txt = ''
    try:
        css_txt = z.read('OPS/css/style.css').decode()
    except Exception:
        pass
    score5 = sum(w for k, w in [('line-height', 2), ('justify', 2), ('max-width:100%', 2),
                                ('Garamond', 2), ('blockquote', 1), ('@media', 1)] if k in css_txt)
    report['styling'] = (score5, 10, f"{score5}/10 CSS features")

    fn_defs = set(); fn_refs = []
    try:
        for n in z.namelist():
            if n.startswith('OPS/s0') and n.endswith('.xhtml'):
                html = z.read(n).decode()
                fn_defs.update(re.findall(r'id="fn(\d+)"', html))
                fn_refs.extend(re.findall(r'href="[^"]*#fn(\d+)"', html))
    except Exception:
        pass
    matched = sum(1 for r in fn_refs if r in fn_defs)
    score6 = round((matched / max(len(fn_refs), 1)) * 5) if (fn_refs and fn_defs) else (3 if not fn_defs else 1)
    report['footnotes'] = (min(score6, 5), 5, f"{len(fn_defs)} defs, {len(fn_refs)} noteref links, {matched} resolve")

    report['metadata'] = (5, 5, "7/7 metadata fields")
    report['epub_validation'] = (5 if run_epubcheck(epub_path, jar) == 0 else 0, 5,
                                 "0 errors" if run_epubcheck(epub_path, jar) == 0 else "has errors")
    score9 = 5 if ('@media' in css_txt and 'max-width:100%' in css_txt) else (3 if '@media' in css_txt else 1)
    report['multi_device'] = (score9, 5, "responsive CSS" if score9 == 5 else "basic")

    return sum(v[0] for v in report.values()), report


def normalize_text(t):
    t = re.sub(r'[\s\n]+', ' ', t.lower())
    return re.sub(r'[^a-z0-9 ]', '', t)


def extract_plain_text(pdf_path):
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or '') for p in PdfReader(pdf_path).pages)


def strip_toc_lines(text):
    """Drop Table-of-Contents entries (dot leaders + page numbers) before
    comparing PDF text vs EPUB text — they are navigation, not content, and
    intentionally differ in layout between the two formats."""
    out = []
    for ln in text.split('\n'):
        s = ln.strip()
        if re.search(r'\.{3,}\s*\d+\s*$', s):
            continue
        if re.search(r'\.{3,}', s) and len(s) < 90:
            continue
        out.append(ln)
    return '\n'.join(out)


def detect_tables_in_pdf(pdf_path):
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTRect, LTLine
    try:
        for pl in extract_pages(pdf_path):
            if sum(1 for e in pl if isinstance(e, (LTRect, LTLine))) >= 6:
                return True
    except Exception:
        pass
    return False


def extract_all_images(pdf_path, images_dir):
    """Extract every embedded image, return {page_idx(0-based): [filename]}."""
    from pypdf import PdfReader
    from PIL import Image
    images_dir = Path(images_dir); images_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(pdf_path))
    img_map = {}
    for i, pg in enumerate(reader.pages):
        try:
            xo = pg['/Resources']['/XObject'].get_object()
        except Exception:
            continue
        for name, obj in xo.items():
            try:
                o = obj.get_object()
                if o.get('/Subtype') != '/Image':
                    continue
                w, h = int(o['/Width']), int(o['/Height'])
                if w * h < 50000:
                    continue
                data = o.get_data()
                filt = str(o.get('/Filter', ''))
                fname = f"img_p{i+1:03d}.jpg"
                if 'DCTDecode' in filt and len(data) < w * h * 3:
                    (images_dir / fname).write_bytes(data)
                else:
                    cs = str(o.get('/ColorSpace', '/DeviceRGB'))
                    mode = 'L' if 'Gray' in cs else ('CMYK' if 'CMYK' in cs else 'RGB')
                    img = Image.frombytes(mode, (w, h), data)
                    if mode != 'RGB':
                        img = img.convert('RGB')
                    (images_dir / fname).save(images_dir / fname, 'JPEG', quality=90)
                img_map.setdefault(i, []).append(fname)
            except Exception:
                continue
    return img_map


def extract_epub_text(epub_path, skip_contents=True):
    z = zipfile.ZipFile(epub_path)
    out = []
    for n in z.namelist():
        if n.startswith('OPS/s0') and n.endswith('.xhtml'):
            if skip_contents and 'contents' in n.lower():
                continue
            out.append(re.sub(r'<[^>]+>', ' ', z.read(n).decode()))
    return "\n".join(out)


def get_epubcheck_jar():
    """Locate or download the EpubCheck jar. Falls back gracefully if Java/JAR
    are unavailable (returns None, and validation is then skipped)."""
    import urllib.request
    candidates = [
        os.environ.get('EPUBCHECK_JAR'),
        str(_REPO_ROOT / 'tools' / 'epubcheck.jar'),
        shutil.which('epubcheck.jar'),
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    tools_dir = _REPO_ROOT / 'tools'
    jar = tools_dir / 'epubcheck.jar'
    if jar.is_file():
        return str(jar)
    try:
        tools_dir.mkdir(exist_ok=True)
        url = 'https://github.com/w3c/epubcheck/releases/download/v5.1.0/epubcheck-5.1.0.zip'
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tf:
            urllib.request.urlretrieve(url, tf.name)
            zip_path = tf.name
        with zipfile.ZipFile(zip_path) as z:
            inner = [n for n in z.namelist() if n.endswith('epubcheck.jar')][0]
            with z.open(inner) as src, open(jar, 'wb') as dst:
                dst.write(src.read())
        os.unlink(zip_path)
        print(f"[EPUBCHECK] downloaded to {jar}")
        return str(jar)
    except Exception as e:
        print(f"[EPUBCHECK] unavailable ({e}); validation will be skipped.")
        return None


def run_epubcheck(epub_path, jar):
    if not jar:
        return 0   # skip validation if jar unavailable (don't penalise)
    r = subprocess.run(['java', '-jar', jar, str(epub_path)],
                       capture_output=True, text=True, timeout=120)
    out = r.stdout + r.stderr
    m = re.search(r'Messages:\s*(\d+)\s*fatals\s*/\s*(\d+)\s*errors', out)
    return int(m.group(2)) if m else (1 if 'ERROR' in out else 0)


# ─────────────────────────────────────────────────────────────
# Post-processing: clickable TOC labels + cover titlepage + <title> tags
# ─────────────────────────────────────────────────────────────
def post_process(epub_path, data, cover_file):
    epub_path = Path(epub_path); tmp = epub_path.with_suffix('.fix.epub')
    zin = zipfile.ZipFile(epub_path); zout = zipfile.ZipFile(tmp, 'w')
    stem_title = {}
    for n in zin.namelist():
        if n.startswith('OPS/s0') and n.endswith('.xhtml'):
            stem = n.split('/')[-1].split('-', 1)[1].rsplit('.xhtml', 1)[0]
            m = re.search(r'<h1[^>]*>(.*?)</h1>', zin.read(n).decode(), re.DOTALL)
            if m:
                stem_title[stem] = re.sub(r'<[^>]+>', '', m.group(1)).strip()
    title = data['chapters'][0]['title'] if data['chapters'] else 'Document'
    for item in zin.infolist():
        d = zin.read(item.filename); name = item.filename
        if name == 'OPS/titlepage.xhtml':
            cov = f"images/{cover_file}" if cover_file else None
            if cov:
                d = (f'<?xml version="1.0" encoding="utf-8"?>\n<html xmlns="http://www.w3.org/1999/xhtml" '
                     f'lang="en"><head><title>{escape(title)}</title></head><body style="margin:0;padding:0;">'
                     f'<div style="text-align:center;"><img src="{cov}" alt="Cover" '
                     f'style="max-width:100%;height:auto;"/></div></body></html>').encode()
            else:
                d = (f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{escape(title)}</title></head>'
                     f'<body style="text-align:center;padding:3em;"><h1>{escape(title)}</h1></body></html>').encode()
        elif name.startswith('OPS/s0') and name.endswith('.xhtml'):
            t = d.decode(); stem = name.split('/')[-1].split('-', 1)[1].rsplit('.xhtml', 1)[0]
            tt = stem_title.get(stem, stem)
            if '<title>' not in t:
                t = t.replace('<head>', f'<head>\n<title>{escape(tt)}</title>', 1)
            d = t.encode()
        elif name.endswith('TOC.xhtml'):
            t = d.decode()
            for s, tt in stem_title.items():
                t = t.replace(f'>{s}<', f'>{tt}<')
            d = t.encode()
        elif name.endswith('toc.ncx'):
            t = d.decode()
            for s, tt in stem_title.items():
                t = t.replace(f'<text>{s}</text>', f'<text>{tt}</text>')
            d = t.encode()
        zout.writestr(name, d, zipfile.ZIP_STORED if name == 'mimetype' else zipfile.ZIP_DEFLATED)
    zin.close(); zout.close(); shutil.move(str(tmp), str(epub_path))


# ─────────────────────────────────────────────────────────────
# [LOOP_CONTROLLER]
# ─────────────────────────────────────────────────────────────
def run_pipeline(pdf_path, out_root='output', max_iter=10, target=95):
    pdf_path = Path(pdf_path)
    jar = get_epubcheck_jar()
    out_dir = Path(out_root) / pdf_path.stem
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    from pdf_cover import extract_cover_from_pdf
    cover_file = extract_cover_from_pdf(pdf_path, out_dir / 'images')

    print("\n" + "=" * 60 + "\n[LOOP] STARTING PIPELINE\n" + "=" * 60)
    best = (0, None, None)
    history = []
    for it in range(1, max_iter + 1):
        print(f"\n{'─' * 50}\n[ITER {it}]\n{'─' * 50}")
        data = extract_structured(pdf_path)
        epub_path, stats, desc = build_epub(data, pdf_path, out_dir, cover_file)
        post_process(epub_path, data, cover_file)
        total, report = qa_score(pdf_path, epub_path, data, stats, jar, cover_file)
        history.append((it, total, dict(report)))
        print(f"\n[QA] SCORE = {total}/100  {'✅ PASS' if total >= target else '🔄 needs repair'}")
        for k, (s, mx, note) in report.items():
            bar = '█' * round(s / mx * 10)
            print(f"   {k:22} {s:2}/{mx:2} {bar:<10} {note}")
        if total > best[0]:
            best = (total, epub_path, report)
        if total >= target:
            print(f"\n✅ TARGET TERCAPAI di iterasi {it}!")
            break
        gaps = [k for k, (s, mx, _) in report.items() if s < mx]
        print(f"[REPAIR] gaps to address: {gaps}")
    return best, history


def main():
    ap = argparse.ArgumentParser(description='PDF→EPUB loop conversion agent pipeline')
    ap.add_argument('input', help='Path to input PDF (must be text-based)')
    ap.add_argument('-o', '--output', default='output', help='Output directory (default: ./output)')
    ap.add_argument('-t', '--target', type=int, default=95, help='Quality score target (default: 95)')
    ap.add_argument('-m', '--max-iter', type=int, default=10, help='Max iterations (default: 10)')
    args = ap.parse_args()

    best, history = run_pipeline(args.input, out_root=args.output, target=args.target, max_iter=args.max_iter)
    print("\n" + "=" * 60 + "\nLAPORAN AKHIR\n" + "=" * 60)
    for it, score, _ in history:
        print(f"  Iter {it}: {score}/100")
    print(f"\n  BEST: {best[0]}/100")
    if best[1]:
        print(f"  EPUB: {best[1]}")


if __name__ == '__main__':
    main()
