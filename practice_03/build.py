import os, re, json

BASE = os.path.dirname(os.path.abspath(__file__))
OCR = os.path.join(BASE, 'ocr_clean')

STARTS = {1:12,2:22,3:32,4:44,5:54,6:64,7:76,8:87,9:98,10:110,11:120,12:130,13:142,
          14:152,15:162,16:174,17:184,18:194,19:206,20:216,21:226,22:238,23:250,
          24:261,25:273,26:285,27:296,28:308,29:318,30:330}
TITLES = {1:('Office Matters','办公室事宜'),2:('Personnel & Management','人事及管理'),
 3:('Business Development','业务拓展'),4:('Finance & Investment','财务及投资'),
 5:('Commerce','贸易'),6:('Business Meeting & Negotiation','商务会议及谈判'),
 7:('Technology & Equipment','科技及设备'),8:('Computer','电脑'),
 9:('Business Correspondence & Advertisement','商业书信及广告'),10:('Travel','旅游'),
 11:('Transportation (Air, Ocean, Land)','交通运输（空、海、陆）'),12:('Shopping','购物'),
 13:('Dining Out','在外用餐'),14:('Social Contact','社交'),
 15:('Entertainment & Mass Media','娱乐及大众传播媒体'),
 16:('Sports & Recreational Activities','运动及休闲活动'),17:('Medicine & Insurance','医疗及保险'),
 18:('Housing','住房'),19:('Product Research and Development','产品调研与开发'),
 20:('Quality Control','质量管理'),21:('Marketing and Customer Service','市场营销及客户服务'),
 22:('Job Application & Interview','工作申请与面试'),23:('Pay & Promotion','薪酬与晋升'),
 24:('Welfare Benefits','员工福利待遇'),25:('Rules & Regulations','公司规章制度'),
 26:('Signing a Contract','商务合约和签订'),27:('Telephone Calls','接打电话'),
 28:('Feelings, Emotions, Attitudes & Sensations','感觉、情绪、态度与知觉'),
 29:('Other Important Nouns & Verbs','其他重要名词与动词'),
 30:('Other Important Adjectives & Adverbs','其他重要形容词与副词')}

POS = re.compile(r"(?<![A-Za-z])((?:n|v|vt|vi|ut|ui|adj|adv|ad|prep|conj|pron|num|interj|a|t|w|u)[.:])\s*(?:/\s*(?:n|v|vt|vi|ut|ui|adj|adv|ad|prep|conj|pron)[.:]\s*)?")
ENTRY = re.compile(r"(?m)^\s*(\d{1,3})\s*[.．、]?\s*(?=[A-Za-z][A-Za-z'\- ]{1,40}\s*[／/])")
ENTRY2 = re.compile(r"(?m)^\s*(\d{1,3})\s*[.．、]?\s*(?=[A-Za-z])")
STOP = re.compile(r"^\s*(Drills?|Cross\s*Word|Crossword|Answers?|Exercise\b|Unit\s*\w+|Vocabulary)\s*$", re.I)
PART = re.compile(r"Part\s*([AB])", re.I)
CN = re.compile(r"[\u4e00-\u9fff][\u4e00-\u9fff，、；：（）()·—0-9 ]*")

def read_range(a, b):
    out = []
    for p in range(a, b + 1):
        fn = os.path.join(OCR, f"page_{p:03d}.txt")
        if os.path.exists(fn):
            out.append(open(fn, encoding="utf-8", errors="ignore").read())
    return out

def clean_ph(s):
    s = s.strip(" /／()（）0123456789.")
    s = re.sub(r"^[（(]\s*\d+\s*[)）]\s*", "", s)
    return re.sub(r"\s+", " ", s).strip()

def extract_block(text):
    s = re.sub(r"\s+", " ", text).strip()
    s = re.sub(r"^[\d\s.．、]+", "", s)
    m = re.search(r"[／/]", s)
    if m:
        word, rest = s[:m.start()].strip(" .:;"), s[m.start():]
    else:
        wm = re.match(r"([A-Za-z][A-Za-z'\- ]{0,40})", s)
        word = (wm.group(1) if wm else s.split(" ")[0]).strip()
        rest = s[wm.end():] if wm else ""
    word = re.sub(r"\s+", " ", word)
    word = re.sub(r"^[（(]?\d+[)）]?\s*", "", word).strip(" .,:;")
    m2 = re.search(r"['\"ːəʃʒθðŋˈˌ]", word)
    if m2 and m2.start() > 0:
        word = word[:m2.start()].strip()
    pm = POS.search(rest[:100])
    pos = pm.group(1) if pm else ""
    head = rest[:pm.start()] if pm else rest
    slashes = [i for i, c in enumerate(head) if c in "/／"]
    if len(slashes) >= 2:
        phonetic = head[slashes[0]+1:slashes[1]]
    elif slashes:
        phonetic = head[slashes[0]+1:]
    else:
        phonetic = head
    tail = rest[pm.end():] if pm else ""
    cn = [re.sub(r"\s+", "", c.strip()) for c in CN.findall(tail) if c.strip()]
    meaning = (cn[0] if cn else "").strip("；;，, ：: ")
    return word, clean_ph(phonetic), pos, meaning

def scan(pages, strict):
    entries, cur, part = [], None, "A"
    pat = ENTRY if strict else ENTRY2
    for text in pages:
        for line in text.splitlines():
            pm = PART.search(line)
            if pm and len(line.strip()) < 20:
                if cur: entries.append(cur); cur = None
                part = pm.group(1).upper(); continue
            m = pat.match(line)
            if m:
                if cur: entries.append(cur)
                cur = {"num": int(m.group(1)), "text": line[m.end():], "part": part}
                continue
            if cur is not None:
                if STOP.match(line):
                    entries.append(cur); cur = None; continue
                cur["text"] += " " + line
    if cur: entries.append(cur)
    out = []
    for e in entries:
        w, ph, pos, mean = extract_block(e["text"])
        if not w or len(w) > 45 or len(w) < 2: continue
        if not pos and not mean: continue
        out.append({"num": e["num"], "part": e["part"], "word": w, "phonetic": ph, "pos": pos, "meaning": mean})
    return out

data = {}
for n in range(1, 31):
    a = STARTS[n]
    b = STARTS[n+1] - 1 if n < 30 else 351
    pages = read_range(a, b)
    ded, seen = [], set()
    for e in scan(pages, True):
        k = (e["part"], e["num"], e["word"].lower())
        if k not in seen:
            seen.add(k); ded.append(e)
    have = {(e["part"], e["num"]) for e in ded}
    for e in scan(pages, False):
        k2 = (e["part"], e["num"])
        if k2 in have or e["part"] not in "AB": continue
        if not re.match(r"[a-z]", e["word"]) or not e["pos"]: continue
        ded.append(e); have.add(k2)
    ded.sort(key=lambda x: (x["part"], x["num"]))
    data[n] = ded
    print(n, sum(1 for e in ded if e["part"]=="A"), sum(1 for e in ded if e["part"]=="B"), flush=True)

json.dump(data, open(os.path.join(BASE, "parsed.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

lines = ["# 新托业词汇本领书（第3版）30 单元词汇表", "",
         "> 依据 OCR 文本与单元页码对照提取；音标以 OCR 结果为准，可能与原书符号略有差异。", ""]
for n in range(1, 31):
    en, cn = TITLES[n]
    lines += [f"## Unit {n} {en} {cn}", ""]
    for part, label in (("A", "Part A"), ("B", "Part B")):
        rows = [e for e in data[n] if e["part"] == part]
        if not rows: continue
        lines += [f"### {label}", "", "| 英语单词 | 发音 | 词性 | 中文含义 |", "|---|---|---|---|"]
        for e in rows:
            lines.append("| {} | /{}/ | {} | {} |".format(
                e["word"].replace("|","\\|"), e["phonetic"].replace("|","\\|"),
                e["pos"].replace("|","\\|"), e["meaning"].replace("|","\\|")))
        lines.append("")

open(os.path.join(BASE, "新托业词汇本领书-30单元词汇表.md"), "w", encoding="utf-8").write("\n".join(lines))
print("DONE")
