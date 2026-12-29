"""Stamp every css and js link with a short fingerprint of the file, so a browser never pairs a new page with old
saved styles. Run from anywhere before each push: python tools/stamp-assets.py"""
import glob, hashlib, os, re
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(root)
changed = 0
for page in glob.glob('**/*.html', recursive=True):
    src = open(page, encoding='utf-8', newline='').read()
    base = '' if '<base ' in src else os.path.dirname(page)
    def stamp(m):
        f = os.path.normpath(os.path.join(base, m.group(2)))
        if not os.path.isfile(f):
            return m.group(0)
        data = open(f, 'rb').read().replace(b'\r\n', b'\n')
        return f'{m.group(1)}{m.group(2)}?v={hashlib.sha1(data).hexdigest()[:8]}"'
    out = re.sub(r'((?:href|src)=")((?!https?:|//)[^"?]+\.(?:css|js))(?:\?v=[0-9a-f]+)?"', stamp, src)
    if out != src:
        open(page, 'w', encoding='utf-8', newline='').write(out)
        changed += 1
print(changed, 'pages stamped')
