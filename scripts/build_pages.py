"""Stage only the public interactives and their linked CSVs for GitHub Pages."""
from bisect import bisect_right
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
from shutil import copyfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'output/pages'
REPO = 'https://github.com/PatrickJYKang/massachusetts-elections/blob/main/'
ICON = 'https://raw.githubusercontent.com/PatrickJYKang/sports-event-rarity/main/assets/favicon.png'


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.local = set()

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            link = urlsplit(dict(attrs).get('href', ''))
            if link.path and not link.scheme and not link.netloc:
                self.local.add(link.path)


def preview(atlas):
    """Use the atlas's own geometry and point changes, without loading its JS on phones."""
    payload = json.loads(atlas.split('const D=', 1)[1].splitlines()[0].rstrip(';'))
    colors = ['#a44025', '#d77850', '#ecc3a4', '#a5d1bf', '#50a797', '#06655f']
    paths = []
    for shape, change in zip(payload['shape'], payload['values']['markey_change'], strict=True):
        color = colors[bisect_right([-10, 0, 8, 16, 24], change)]
        paths.append(f'<path d="{escape(shape["d"])}" fill="{color}"/>')
    assert len(paths) == 351
    return (f'<svg viewBox="0 0 1000 {payload["h"]}" aria-hidden="true" '
            'stroke="#fffefa" stroke-width="1.35" stroke-linejoin="round">'
            + ''.join(paths) + '</svg>')


def stage(route, folder):
    # Add navigation to the hosted copies only. Preserve the standalone offline HTML.
    src = ROOT / 'analysis' / folder
    dest = OUTPUT / route
    dest.mkdir(parents=True, exist_ok=True)
    html = (src / 'index.html').read_text(encoding='utf-8')
    html = html.replace('href="data:,"', f'href="{ICON}"', 1)
    methods = (src / 'README.md').relative_to(ROOT).as_posix()
    html = html.replace('href="README.md"', f'href="{REPO}{methods}"')
    html = html.replace('href="atlas/index.html"', 'href="../atlas/"')
    html = html.replace('href="../index.html"', 'href="../study/"')
    back = '<a href="../">← All atlases</a>'
    if route == 'atlas':
        html = html.replace('<nav><span>', f'<nav><span>{back} &nbsp; / &nbsp; ', 1)
    elif route == 'study':
        html = html.replace('<nav><b>', f'<nav><b>{back} &nbsp; / &nbsp; ', 1)
    else:
        html = html.replace('<main>', f'<main>{back}<br><br>', 1)
    assert back in html and ICON in html
    (dest / 'index.html').write_text(html, encoding='utf-8')
    links = Links()
    links.feed(html)
    for href in links.local:
        if href.endswith('.csv'):
            source = (src / href).resolve()
            if not source.is_relative_to(src) or not (dest / href).resolve().is_relative_to(dest):
                raise ValueError(href)
            (dest / href).parent.mkdir(parents=True, exist_ok=True)
            copyfile(source, dest / href)
    return html


def build():
    atlas = stage('atlas', 'atlas')
    stage('study', '')
    stage('dimensions', 'dimensions')
    landing = (ROOT / 'pages/index.html').read_text(encoding='utf-8')
    landing = landing.replace('<!--MAP-->', preview(atlas)).replace('__FAVICON__', ICON)
    (OUTPUT / 'index.html').write_text(landing, encoding='utf-8')
    for page in OUTPUT.rglob('index.html'):
        links = Links()
        links.feed(page.read_text(encoding='utf-8'))
        for href in links.local:
            path = (page.parent / href).resolve()
            if path.is_dir():
                path /= 'index.html'
            if not path.is_relative_to(OUTPUT) or not path.is_file():
                raise ValueError(f'Broken link in {page}: {href}')


if __name__ == '__main__':
    build()
