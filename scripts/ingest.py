"""Read this edition's EPUB2 NCX and XHTML spine without extracting archive paths."""
import hashlib
from io import BytesIO
import json
import posixpath
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile


def resolve(base, link):
    uri = urlsplit(link)
    path = unquote(uri.path)
    name = posixpath.normpath(posixpath.join(posixpath.dirname(base), path)) if path else base
    if uri.scheme or uri.netloc or name.startswith(('/', '../')) or name == '..' or '\\' in name:
        raise ValueError('Unsafe EPUB link: ' + link)
    return name, unquote(uri.fragment)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    raw = path.read_bytes()
    with ZipFile(BytesIO(raw)) as z:
        if len(set(z.namelist())) != len(z.namelist()):
            raise ValueError('Duplicate archive names')
        def xml(name):
            if z.getinfo(name).file_size > 20_000_000:
                raise ValueError('Oversize XML')
            return ET.fromstring(z.read(name))
        opf = resolve('', xml('META-INF/container.xml').find('.//{*}rootfile').get('full-path'))[0]
        root = xml(opf)
        info = root.find('{*}metadata')
        metadata = {key: info.findtext('{*}'+key) for key in ('title', 'creator', 'language', 'date')}
        items = {x.get('id'): resolve(opf, x.get('href'))[0] for x in root.findall('.//{*}item')}
        spine = root.find('{*}spine')
        ncx = items[spine.get('toc')]
        toc = {}
        def walk(node, parents):
            for child in node.findall('{*}navPoint'):
                key = resolve(ncx, child.find('{*}content').get('src'))
                if key in toc:
                    raise ValueError('Duplicate NCX target ' + str(key))
                toc[key] = parents + [child.find('.//{*}text').text.strip()]
                walk(child, toc[key])
        walk(xml(ncx).find('{*}navMap'), [])
        sections, images, tables, links = [], [], [], []
        link_map = []
        anchors, seen = set(), set()
        files = [items[x.get('idref')] for x in spine.findall('{*}itemref')]
        for file in files:
            body = xml(file).find('{*}body')
            heading = toc.get((file, ''), [file])
            match = re.match(r'第(\d+)章', heading[-1])
            chapter = int(match[1]) if match else 0
            def start(anchor, title):
                seen.add((file, anchor))
                locator = file + '#' + anchor
                sections.append(dict(id='s'+digest(locator.encode())[:12], chapter=chapter,
                                     title=' / '.join(title), locator=locator, text='', eligible=False))
            start('', heading)
            anchors.add((file, ''))
            for block in body:
                for el in block.iter():
                    key = (file, el.get('id'))
                    if key[1]:
                        anchors.add(key)
                        if key in toc:
                            start(key[1], toc[key])
                    tag = el.tag.split('}')[-1]
                    if tag in ('img', 'image'):
                        src = el.get('src') or el.get('{http://www.w3.org/1999/xlink}href')
                        target = resolve(file, src)[0]
                        images.append(dict(section=sections[-1]['id'], file=target,
                                           present=target in z.NameToInfo, visual_review='pending'))
                    if tag == 'table':
                        tables.append(dict(section=sections[-1]['id'], rows=[
                            [''.join(c.itertext()).strip() for c in row]
                            for row in el.findall('.//{*}tr')]))
                    if tag == 'a' and el.get('href') and not urlsplit(el.get('href')).scheme:
                        links.append(resolve(file, el.get('href')))
                        link_map.append(dict(section=sections[-1]['id'], target='#'.join(links[-1])))
                text = ''.join(block.itertext()).strip()
                if text:
                    sections[-1]['text'] += text+'\n'
            original = ''.join(''.join(body.itertext()).split())
            extracted = ''.join(''.join(s['text'] for s in sections if s['locator'].startswith(file+'#')).split())
            if original != extracted:
                raise ValueError('Text reconciliation failed: '+file)
        if len({s['id'] for s in sections}) != len(sections):
            raise ValueError('Duplicate section')
        for s in sections:
            s['text'] = s['text'].strip()
            if not s['chapter'] and s['title'] not in ('引言 最好的礼物','附录','第二部分','致读者') and not s['title'].startswith('引言 '):
                s['reason'] = 'front matter or navigation'
            elif not s['text'] or ''.join(s['text'].split()) == ''.join(s['title'].split(' / ')[-1].split()):
                s['reason'] = 'heading only'
            else:
                s['eligible'] = True
        meta = dict(sha256=digest(raw), source_id='aap7', metadata=metadata, parser='ncx-v1',
                    spine=files, toc_count=len(toc), internal_links=link_map,
                    missing_toc=sorted(set(toc)-seen), unresolved_links=sorted(set(links)-anchors),
                    images=images, tables=tables, text_reconciled=True,
                    entries=[dict(id=s['id'], locator=s['locator'], title=s['title'], chapter=s['chapter'], chars=len(s['text']),
                                  digest=digest(s['text'].encode()), status='pending' if s['eligible'] else 'excluded',
                                  reason=s.get('reason'), batch=s['id'] if s['eligible'] else None) for s in sections])
        return sections, meta


def ingest(path, output):
    sections, meta = read(path)
    if meta['missing_toc']:
        raise ValueError('Unresolved NCX targets: '+str(meta['missing_toc']))
    output.mkdir(parents=True, exist_ok=True)
    for name, data in [('sections', sections), ('manifest', meta)]:
        target = output/(name+'.json')
        tmp = target.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        tmp.replace(target)
    print(len(sections), sum(s['eligible'] for s in sections), len(meta['images']), len(meta['tables']),
          len(meta['missing_toc']), len(meta['unresolved_links']))


if __name__ == '__main__':
    base = Path(__file__).resolve().parents[1]
    book, = base.glob('*.epub')
    ingest(book, base/'local')
