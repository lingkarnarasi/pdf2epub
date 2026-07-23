import re
import time
import zipfile
import io

def create_dummy_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for i in range(5000):
            z.writestr(f"OPS/s0_contents_{i}.xhtml", b'<a href="s12345-test.xhtml">test</a>' * 20)
    buf.seek(0)
    return buf

def unoptimized(z):
    toc_click = 0
    try:
        for n in z.namelist():
            if n.startswith('OPS/s0') and 'contents' in n.lower():
                toc_click += len(re.findall(r'<a\s+href="s\d{5}-[^"]+\.xhtml"', z.read(n).decode()))
    except Exception:
        pass
    return toc_click

def optimized(z):
    toc_click = 0
    try:
        href_pattern = re.compile(r'<a\s+href="s\d{5}-[^"]+\.xhtml"')
        for n in z.namelist():
            if n.startswith('OPS/s0') and 'contents' in n.lower():
                toc_click += len(href_pattern.findall(z.read(n).decode()))
    except Exception:
        pass
    return toc_click

buf = create_dummy_zip()

# Clear regex cache to be fair
re.purge()

start = time.time()
with zipfile.ZipFile(buf, 'r') as z:
    for _ in range(5):
        unoptimized(z)
end = time.time()
unopt_time = end - start
print(f"Unoptimized: {unopt_time:.4f}s")

re.purge()

start = time.time()
with zipfile.ZipFile(buf, 'r') as z:
    for _ in range(5):
        optimized(z)
end = time.time()
opt_time = end - start
print(f"Optimized: {opt_time:.4f}s")
print(f"Improvement: {(unopt_time - opt_time) / unopt_time * 100:.2f}%")
