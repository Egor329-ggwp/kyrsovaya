import json, subprocess, re, sys
pdf = sys.argv[1]
n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
pages = []
for k in range(1, n + 1):
    t = subprocess.run(["pdftotext", "-f", str(k), "-l", str(k), "-layout", pdf, "-"], capture_output=True, text=True).stdout
    pages.append([re.sub(r"\s+", " ", l).strip() for l in t.splitlines()])
heads = json.load(open("headings.json"))
start = next(i for i, ls in enumerate(pages) if "ВВЕДЕНИЕ" in ls)
res = {}
for h in heads:
    txt = re.sub(r"\s+", " ", h["text"]).strip()
    if h["level"] == 1:
        key = txt.upper()
        found = next((i for i, ls in enumerate(pages) if (i >= start or txt.startswith("Задание")) and any(l == key or key.startswith(l) and len(l) > 15 and l == key[:len(l)] for l in ls) and not any(re.search(r"\.{5,}", l) for l in ls[:0])), None)
        if txt.startswith("Задание"):
            found = next(i for i, ls in enumerate(pages) if "ЗАДАНИЕ НА КУРСОВУЮ РАБОТУ" in ls and i < start)
    else:
        key = txt[:30]
        found = next((i for i, ls in enumerate(pages) if i >= start and any(l.startswith(key) for l in ls)), None)
    res[h["text"]] = (found + 1) if found is not None else None
missing = [k for k, v in res.items() if v is None]
print("missing:", missing)
json.dump({k: v for k, v in res.items() if v}, open("pages.json", "w"), ensure_ascii=False)
print("start page (intro):", start + 1, "total pages:", n)
for k, v in res.items():
    if k[0].isdigit() and k.count(".") == 0 or k.startswith(("Введение", "Заключение", "Список", "Приложение")): print(v, k)
