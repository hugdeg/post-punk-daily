from pathlib import Path
from PIL import Image
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.base = None
        self.icons = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'base': self.base = a.get('href')
        if tag == 'link' and a.get('rel') in ('icon', 'apple-touch-icon'):
            self.icons.append(a.get('href'))

root = Path('public')
for name, size in [('data/favicon.png',(192,192)), ('apple-touch-icon.png',(180,180))]:
    with Image.open(root/name) as im:
        assert im.size == size and im.format == 'PNG'
        assert im.getpixel((0,0)) == (0,0,0)
with Image.open(root/'favicon.ico') as im:
    assert im.ico.sizes() == {(16,16),(32,32),(48,48)}
for page in root.rglob('index.html'):
    h=Head(); h.feed(page.read_text(encoding='utf-8'))
    base='https://post-punk-daily.deghorain.com/'+str(page.relative_to(root))
    if h.base: base=urljoin(base,h.base)
    assert len(h.icons)==3, str(page)
    for href in h.icons:
        path=urlsplit(urljoin(base,href)).path.lstrip('/')
        assert (root/path).is_file(), (str(page),path)
print('PPD_FAVICON: valid formats, sizes and links on all pages')
