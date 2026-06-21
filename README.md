# 📚 PDF→EPUB Loop Conversion Agent Pipeline

Convert **text-based PDFs** into high-fidelity **EPUB 3** books through an iterative,
self-evaluating agent loop that keeps refining the output until a measurable quality
score reaches the target (default **≥ 95/100**).

> Fork of [overcuriousity/pdf2epub](https://github.com/overcuriousity/pdf2epub).
> This repo adds an autonomous **loop conversion pipeline** (font-aware extraction,
> clickable TOC, clickable footnote cross-references, automated QA scoring) on top
> of the original converter's `mark2epub` module. Big thanks to the upstream author. 🙏

---

## ✨ Why this exists

Most PDF→EPUB converters produce flat, unstructured output. This pipeline reads the
PDF's **typography** (font sizes, bold weights, superscripts) to reconstruct a real
document structure — chapters, sub-sections, block quotes, footnotes — and then
**scores its own output against the source PDF** and repairs the gaps.

| Feature | How it's achieved |
|---|---|
| 🧠 **Font-aware heading hierarchy** | Body/H1/H2 sizes derived by counting how many *distinct pages* each bold size recurs on (filters out title-page noise) |
| 🔗 **Clickable Table of Contents** | Rebuilt from detected chapters; dot-leaders & page numbers stripped |
| 🔢 **Clickable footnote cross-refs** | Superscript citation numbers → `<a epub:type="noteref">` linking to `<aside epub:type="footnote">`, even across chapters |
| 🖼️ **Cover + image extraction** | Auto-detects cover pages (low-text front page) and places every embedded image in the right chapter by page range |
| 📊 **Automated QA scoring** | 9 measurable criteria (text completeness via `difflib`, TOC resolution, epubcheck, …) totaling 100 pts |
| 📱 **Multi-device CSS** | Justified body, responsive `@media` rules, semantic `<aside>`/`<blockquote>` |
| ✅ **EpubCheck 0-error** | Every iteration validates with EpubCheck 5.x |

---

## 🚀 Quick start

```bash
git clone https://github.com/<your-user>/pdf2epub.git
cd pdf2epub
pip install -r requirements.txt

# Java is needed for EpubCheck validation:
sudo apt install default-jre      # Debian/Ubuntu
# brew install openjdk              # macOS

# Convert a text-based PDF (the loop runs until score ≥ 95):
python pipeline.py mybook.pdf
```

Output appears in `output/<book-name>/`, including the `.epub`, per-chapter
Markdown, extracted images, and a QA score report.

### Options

```bash
python pipeline.py mybook.pdf --output out/ --target 95 --max-iter 10
```

---

## 🤖 The 5-agent loop

```
EXTRACTOR  →  CONVERTER  →  QA_CRITIC  →  REPAIR  →  LOOP_CONTROLLER
   │             │              │            │             │
   │             │              │            │      score ≥ 95? ──► done ✅
   │             │              │            │      else ──► repeat
   ▼             ▼              ▼            ▼
 font-aware   builds EPUB    scores vs      fixes the
 structured    (clickable     source PDF     gaps found
 JSON          TOC, footnote  (9 criteria)   by the critic
               links)
```

### QA scoring matrix (100 pts)

| Criterion | Pts | Measured by |
|---|---|---|
| Text completeness | 25 | `difflib` ratio of PDF text vs EPUB text (TOC excluded) |
| Heading structure | 15 | H1/H2 presence & consistency |
| Images & tables | 20 | cover extracted + images placed + tables handled |
| Hyperlink & TOC | 10 | nav links resolve + clickable chapter links |
| Styling | 10 | key CSS features present |
| Footnotes | 5 | noteref links resolve to footnote definitions |
| Metadata | 5 | all 7 Dublin Core fields |
| EPUB validation | 5 | EpubCheck 0 errors |
| Multi-device | 5 | responsive CSS |

---

## 📦 Optional: send the EPUB to Telegram

```bash
# 1. Create a bot via @BotFather, /start it, then:
export TELEGRAM_BOT_TOKEN="123456:ABC..."
export TELEGRAM_CHAT_ID="186911388"

# 2. Send the result:
python send_telegram.py output/mybook/mybook.epub --caption "Here's your book!"
```

See `config.example.env`. **Never commit your real token** — it's gitignored.

---

## ⚖️ Relationship to upstream `pdf2epub`

This is a **fork** that **adds** to the original repo rather than replacing it:

| Component | Source | Purpose |
|---|---|---|
| `pipeline.py` | **new (this fork)** | the autonomous loop agent |
| `pdf_cover.py` | **new (this fork)** | cover detection & extraction |
| `send_telegram.py` | **new (this fork)** | optional delivery |
| `modules/mark2epub.py` | upstream | Markdown→EPUB builder (used by the pipeline) |
| `modules/pdf2md.py`, `main.py` | upstream | AI-based PDF extractor (needs GPU + marker-pdf) |

The loop pipeline uses **direct text extraction** (no GPU/AI), so it works on any
text-based PDF on modest hardware. For scanned PDFs you'd fall back to the
upstream `main.py` which runs `marker-pdf` (OCR) — that benefits from a GPU.

---

## ⚠️ Limitations

- **Text-based PDFs only.** Scanned/image PDFs need OCR — use the upstream
  `main.py` + `marker-pdf` (GPU recommended).
- **"Visual similarity" is proxied, not pixel-compared** (no vision capability).
  The 95+ score reflects *measurable* structural & textual fidelity.
- **Tables**: detected heuristically; simple grid tables reconstruct, complex
  merged-cell layouts may need manual touch-up in Sigil/Calibre.
- **Footnotes** are rendered as EPUB semantic footnotes (`<aside>`); some older
  readers render them inline rather than as pop-ups.

---

## 📄 License

MIT — see [LICENSE](LICENSE). Original `modules/*` retain the upstream MIT notice.

---

## 🙏 Acknowledgements

- [overcuriousity/pdf2epub](https://github.com/overcuriousity/pdf2epub) — the Markdown↔EPUB foundation
- [marker-pdf](https://github.com/VikParuchuri/marker) — AI PDF processing (upstream)
- [pdfminer.six](https://github.com/pdfminer/pdfminer.six) — font/layout analysis
- [EpubCheck](https://github.com/w3c/epubcheck) — EPUB validation
