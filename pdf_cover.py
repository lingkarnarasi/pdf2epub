#!/usr/bin/env python3
"""
Modul deteksi & ekstraksi cover PDF otomatis.

Logika: halaman depan PDF yang minim teks (indikasi halaman cover/gambar)
akan dideteksi dan gambar cover-nya diekstrak untuk dipakai sebagai
cover EPUB.

Dua strategi ekstraksi:
  1. Jika halaman cover punya gambar ditanam besar -> ekstrak gambar tsb (akurat, kecil)
  2. Jika tidak ada gambar -> render halaman penuh ke JPEG via pypdfium2
"""
import io
import re
from pathlib import Path
from pypdf import PdfReader
from PIL import Image


def page_text_length(reader: PdfReader, page_idx: int) -> int:
    """Jumlah karakter non-whitespace di sebuah halaman."""
    try:
        txt = reader.pages[page_idx].extract_text() or ""
        return len(re.sub(r'\s', '', txt))
    except Exception:
        return 0


def page_has_images(reader: PdfReader, page_idx: int) -> list:
    """Return list of (name, dict_object) untuk image yang ditanam di halaman."""
    images = []
    try:
        pg = reader.pages[page_idx]
        res = pg['/Resources']
        try:
            res = res.get_object()
        except Exception:
            pass
        xobj = res['/XObject']
        try:
            xo = xobj.get_object()
        except Exception:
            xo = xobj
        for name, obj in xo.items():
            try:
                o = obj.get_object()
                if o.get('/Subtype') == '/Image':
                    images.append((name, o))
            except Exception:
                continue
    except Exception:
        pass
    return images


def detect_cover_page(reader: PdfReader, max_front_pages: int = 5,
                      min_text_threshold: int = 50) -> int | None:
    """
    Deteksi halaman cover: halaman depan (1..max) dengan teks minim.
    Prioritas: halaman dengan teks < threshold DAN punya gambar.
    Return index 0-based halaman cover, atau None jika tidak ada.
    """
    candidates = []
    n = len(reader.pages)
    for i in range(min(max_front_pages, n)):
        tlen = page_text_length(reader, i)
        imgs = page_has_images(reader, i)
        if tlen < min_text_threshold:
            candidates.append((i, tlen, imgs))
    if not candidates:
        return None
    # Prioritaskan yang punya gambar, lalu teks paling sedikit
    candidates.sort(key=lambda c: (len(c[2]) == 0, c[1]))
    return candidates[0][0]


def extract_cover_image(reader: PdfReader, page_idx: int,
                        out_path: Path, max_dimension: int = 1600) -> str | None:
    """
    Ekstrak gambar cover dari halaman, simpan ke out_path.
    Return nama file cover, atau None jika gagal.
    """
    out_path.mkdir(parents=True, exist_ok=True)
    imgs = page_has_images(reader, page_idx)

    # Strategi 1: ekstrak gambar terbesar yang ditanam
    if imgs:
        # pilih gambar terbesar (pixel area)
        best = None
        best_area = 0
        for name, o in imgs:
            try:
                w, h = int(o['/Width']), int(o['/Height'])
                area = w * h
                if area > best_area:
                    best_area = area
                    best = (name, o, w, h)
            except Exception:
                continue
        if best and best_area > 50000:  # minimal 50k pixel agar bukan icon kecil
            name, o, w, h = best
            try:
                data = o.get_data()
                filt = str(o.get('/Filter', ''))
                if 'DCTDecode' in filt and len(data) < w * h * 3:
                    # raw JPEG bytes - simpan langsung
                    fname = 'cover.jpg'
                    (out_path / fname).write_bytes(data)
                    return fname
                else:
                    # decoded pixels -> convert
                    cs = str(o.get('/ColorSpace', '/DeviceRGB'))
                    if 'Gray' in cs:
                        img = Image.frombytes('L', (w, h), data)
                        img = img.convert('RGB')
                    elif 'CMYK' in cs:
                        img = Image.frombytes('CMYK', (w, h), data)
                        img = img.convert('RGB')
                    else:
                        img = Image.frombytes('RGB', (w, h), data)
                    fname = 'cover.png'
                    img.save(out_path / fname)
                    return fname
            except Exception as e:
                print(f"  Warning: gagal ekstrak image {name}: {e}")

    # Strategi 2: render halaman penuh ke JPEG
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(reader.stream.read() if hasattr(reader, 'stream') else None)
        # fallback: render dari file path tidak tersedia di sini, skip
    except Exception:
        pass
    return None


def extract_cover_from_pdf(pdf_path, images_dir: Path) -> str | None:
    """
    Fungsi utama: deteksi & ekstrak cover dari PDF.
    Return nama file cover (di images_dir), atau None jika tidak ada cover.
    """
    pdf_path = Path(pdf_path)
    reader = PdfReader(str(pdf_path))

    cover_idx = detect_cover_page(reader)
    if cover_idx is None:
        print("  Tidak ada halaman cover terdeteksi (semua halaman depan penuh teks)")
        return None

    print(f"  Halaman cover terdeteksi: halaman {cover_idx + 1}")
    tlen = page_text_length(reader, cover_idx)
    imgs = page_has_images(reader, cover_idx)
    print(f"    Teks: {tlen} chars | Gambar ditanam: {len(imgs)}")

    # Strategi ekstraksi
    fname = extract_cover_image(reader, cover_idx, images_dir)
    if fname is None:
        # Fallback: render full page via pypdfium2
        try:
            import pypdfium2 as pdfium
            pdf = pdfium.PdfDocument(str(pdf_path))
            page = pdf[cover_idx]
            bitmap = page.render(scale=2.5)
            pil = bitmap.to_pil()
            if pil.mode != 'RGB':
                pil = pil.convert('RGB')
            # optimasi ukuran
            ratio = min(1600 / max(pil.size), 1.0)
            if ratio < 1.0:
                pil = pil.resize(tuple(int(d * ratio) for d in pil.size), Image.LANCZOS)
            fname = 'cover.jpg'
            pil.save(images_dir / fname, 'JPEG', quality=88, optimize=True)
            print(f"    Cover via render halaman penuh -> {fname}")
            return fname
        except Exception as e:
            print(f"  Gagal render cover: {e}")
            return None

    print(f"    Cover diekstrak -> {fname}")
    return fname


if __name__ == '__main__':
    import sys
    pdf = sys.argv[1] if len(sys.argv) > 1 else 'sample.pdf'
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('./cover_test')
    out.mkdir(exist_ok=True)
    result = extract_cover_from_pdf(pdf, out)
    if result:
        size = (out / result).stat().st_size / 1024
        print(f"\n✅ Cover: {result} ({size:.1f} KB)")
    else:
        print("\n❌ Tidak ada cover")
