import os, re, json, csv

BASE = os.path.dirname(os.path.abspath(__file__))
OCR = os.path.join(BASE, 'ocr_clean')

units = []
with open(os.path.join(BASE, 'units_pages.csv'), encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        units.append(row)

POS = re.compile(r'(?<![A-Za-z])((?:n|v|vt|vi|ut|ui|adj|adv|ad|prep|conj|pron|num|interj|a|t|w|u)[.:])\s*(?:/\s*(?:n|v|vt|vi|ut|ui|adj|adv|ad|prep|conj|pron)[.:]\s*)?')
ENTRY = re.compile(r'(?m)^\s*(\d{1,3})\s*[.．、]?\s*(?=[A-Za-z][A-Za-z\'\- ]{1,40}\s*[／/])')
STOP = re.compile(r'^\s*(Drills?|Cross\s*Word|Crossword|Answers?|Exercise\b|Unit\s+\d+|Vocabulary)\s*$', re.I)
PART = re.compile(r'^\s*Part\s*([AB])\s*$', re.I)
CN = re.compile(r'[\u4e00-\u9fff][\u4e00-\u9fff，、；：（）()·—0-9]*')

def read_pages(a, b):
    out = []
    for p in range(max(1, int(a) - 1), int(b) + 1):
        fn = os.path.join(OCR, f'page_{p:03d}.txt')
        if os.path.exists(fn):
            out.append(open(fn, encoding='utf-8', errors='ignore').read())
    return out

def clean_ph(s):
    s = s.strip(' /／()（）0123456789.')
    s = re.sub(r'^[（(]\s*\d+\s*[)）]\s*', '', s)
    return re.sub(r'\s+', ' ', s).strip()

def extract_block(text):
    s = re.sub(r'\s+', ' ', text).strip()
    s = re.sub(r'^[\d\s.．、]+', '', s)
    m = re.search(r'[／/]', s)
    if m:
        word, rest = s[:m.start()].strip(' .:;'), s[m.start():]
    else:
        wm = re.match(r"([A-Za-z][A-Za-z'\- ]{0,40})", s)
        word = (wm.group(1) if wm else s.split(' ')[0]).strip()
        rest = s[wm.end():] if wm else ''
    word = re.sub(r'\s+', ' ', word)
    word = re.sub(r'^[（(]?\d+[)）]?\s*', '', word).strip(' .,:;')
    pm = POS.search(rest[:100])
    pos = pm.group(1) if pm else ''
    head = rest[:pm.start()] if pm else rest
    slashes = [i for i, c in enumerate(head) if c in '/／']
    if len(slashes) >= 2:
        phonetic = head[slashes[0]+1:slashes[1]]
    elif slashes:
        phonetic = head[slashes[0]+1:]
    else:
        phonetic = head
    tail = rest[pm.end():] if pm else ''
    cn = [re.sub(r'\s+', '', c.strip()) for c in CN.findall(tail) if c.strip()]
    if len(cn) >= 2:
        meaning = '；'.join(cn[:-1])
    elif cn:
        meaning = cn[0]
    else:
        meaning = ''
    return word, clean_ph(phonetic), pos, meaning.strip('；;，, ：: ')

def parse_unit(text):
    lines = text.splitlines()
    entries, cur, part = [], None, 'A'
    for line in lines:
        pm = PART.match(line)
        if pm:
            if cur:
                entries.append(cur); cur = None
            part = pm.group(1).upper(); continue
        m = ENTRY.match(line)
        if m:
            if cur:
                entries.append(cur)
            cur = {'num': int(m.group(1)), 'text': line[m.end():], 'part': part}
            continue
        if cur is not None:
            if STOP.match(line):
                entries.append(cur); cur = None; continue
            cur['text'] += ' ' + line
    if cur:
        entries.append(cur)
    res = []
    for e in entries:
        w, ph, pos, mean = extract_block(e['text'])
        if not w or not re.match(r'[A-Za-z]', w) or len(w) > 45:
            continue
        if not pos and not mean:
            continue
        res.append({'num': e['num'], 'part': e['part'], 'word': w, 'phonetic': ph, 'pos': pos, 'meaning': mean})
    return res

all_data = {}
for u in units:
    n = int(u['Unit'])
    text = '\n'.join(read_pages(u['PDF起始页'], u['PDF结束页']))
    ents = parse_unit(text)
    seen, ded = set(), []
    for e in ents:
        k = (e['part'], e['num'], e['word'].lower().strip())
        if k in seen:
            continue
        seen.add(k); ded.append(e)
    ded.sort(key=lambda x: (x['part'], x['num']))
    all_data[n] = ded
    print(n, sum(1 for e in ded if e['part'] == 'A'), sum(1 for e in ded if e['part'] == 'B'), flush=True)

json.dump(all_data, open(os.path.join(BASE, 'parsed.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE')
