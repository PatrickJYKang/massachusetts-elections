"""Parse the Secretary of the Commonwealth "Enrollment Breakdown" PDFs.

Input : data/raw/registration_turnout/soc/enrollment_pdfs/*.pdf (text PDFs,
        2006-2025) and the two scanned 2004 PDFs (OCR with tesseract).
Output: a list of dict rows with level in {state, county, town}, used by
        fetch_registration_turnout.build().

Layouts handled
---------------
* 2006 ("Number Of Precincts" column, percentages, "County Totals:" row)
* 2008-2025 ("Aggregate Totals" pages with dot leaders; first data row of each
  page is the county aggregate; town rows omit the Political Designations
  column, which is published only at county/state level)
* 2004 scanned images (OCR; 2006-like layout incl. precincts + percentages)

Run standalone to print a parse summary:
    uv run python scripts/parse_registration_pdfs.py
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW  # noqa: E402

PDF_DIR = RAW / "registration_turnout" / "soc" / "enrollment_pdfs"
# OCR text of the scanned 2004 reports (derived; regenerated if absent)
OCR_CACHE = RAW.parent / "processed" / "registration_turnout" / "ocr_text"

# header keyword -> canonical column
KEYWORDS = [
    (r"^Precincts$", "precincts"),
    (r"^Voters$", "registered_total"),
    (r"^Democrat(ic)?$", "democratic"),
    (r"^Republican$", "republican"),
    (r"^Libertarian$", "libertarian"),
    (r"Rainbow$", "green_rainbow"),
    (r"^Independent$", "united_independent"),
    (r"^Families$", "working_families"),
    (r"^Unenrolled$", "unenrolled"),
    (r"^Designations$", "political_designations"),
]
NON_PARTY_WORDS = {
    "Total", "No", "No.", "Registered", "Number", "Of", "Percentage", "%", "of",
    "County", "Towns", "Aggregate", "Totals", "Green", "Green-", "United", "Party",
    "Working", "Political",
}
COUNTIES = ["BARNSTABLE", "BERKSHIRE", "BRISTOL", "DUKES", "ESSEX", "FRANKLIN",
            "HAMPDEN", "HAMPSHIRE", "MIDDLESEX", "NANTUCKET", "NORFOLK", "PLYMOUTH",
            "SUFFOLK", "WORCESTER"]

NUM = re.compile(r"^\d{1,3}(,\d{3})*$|^\d+$")
PCT = re.compile(r"^\d+(\.\d+)?%?$")


def _rows(page, strip_dots: bool, ytol: float = 4.0):
    """Group words into visual rows (list of word dicts sorted by x)."""
    if strip_dots:
        page = page.filter(lambda o: not (o.get("object_type") == "char" and o.get("text") == "."))
    words = page.extract_words(x_tolerance=2, y_tolerance=2, keep_blank_chars=False)
    words.sort(key=lambda w: (round(w["top"]), w["x0"]))
    rows: list[list[dict]] = []
    for w in words:
        if rows and abs(w["top"] - rows[-1][0]["top"]) <= ytol:
            rows[-1].append(w)
        else:
            rows.append([w])
    return [sorted(r, key=lambda w: w["x0"]) for r in rows]


def _is_num(t: str) -> bool:
    return bool(NUM.match(t))


def _header_columns(header_words: list[dict]) -> tuple[list[str], list[str]]:
    """Ordered canonical numeric columns from header words; also unknown words."""
    cols = []
    unknown = []
    for w in header_words:
        t = w["text"].strip(":")
        hit = None
        for pat, name in KEYWORDS:
            if re.search(pat, t):
                hit = name
                break
        if hit:
            cols.append(((w["x0"] + w["x1"]) / 2, hit))
        elif t not in NON_PARTY_WORDS and t not in COUNTIES and not re.match(r"^[%\d]", t):
            unknown.append(t)
    cols.sort()
    out = []
    for _, n in cols:
        if n not in out:
            out.append(n)
    return out, unknown


def _assign_by_x(row: list[dict], hdr_words: list[dict], cols: list[str]):
    centers = {}
    for w in hdr_words:
        for pat, name in KEYWORDS:
            if re.search(pat, w["text"].strip(":")) and name not in centers:
                centers[name] = (w["x0"] + w["x1"]) / 2
    rec = {}
    for w in row:
        if not _is_num(w["text"]):
            continue
        cx = (w["x0"] + w["x1"]) / 2
        best = min(cols, key=lambda c: abs(centers.get(c, 1e9) - cx))
        if best in rec:
            return None
        rec[best] = int(w["text"].replace(",", ""))
    return rec


def _parse_date(s: str) -> str:
    for fmt in ("%m/%d/%Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return ""


def parse_text_pdf(path: Path) -> tuple[list[dict], list[str]]:
    """Return (rows, problems)."""
    out: list[dict] = []
    problems: list[str] = []
    with pdfplumber.open(path) as pdf:
        full0 = pdf.pages[0].extract_text() or ""
        m = re.search(r"Enrollment Breakdown as of\s+(\d{1,2}/\d{1,2}/\d{4})", full0)
        as_of = _parse_date(m.group(1)) if m else ""
        county_ctx = None
        for pno, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            strip = "...." in text
            rows = _rows(page, strip_dots=strip)
            # find header: rows up to the first data row (name + numbers)
            hdr_words, data_rows, started = [], [], False
            for r in rows:
                toks = [w["text"] for w in r]
                if any(t.startswith("Page") for t in toks) or "Enrollment" in toks or "Commonwealth" in toks:
                    continue
                if re.match(r"^(Registered|State|Presidential|Special)", toks[0]) and "as" in toks and "of" in toks:
                    continue
                nnum = sum(_is_num(t) for t in toks)
                if not started and nnum >= 2 and not _is_num(toks[0]):
                    started = True
                if started:
                    data_rows.append(r)
                else:
                    hdr_words.extend(r)
            cols, unknown = _header_columns(hdr_words)
            if unknown:
                problems.append(f"{path.name} p{pno+1}: unknown header words {unknown}")
            m = re.search(r"\n?([A-Z]+) County\n", text)
            if m and m.group(1) in COUNTIES:
                county_ctx = m.group(1)
            summary_page = ("Statewide" in text and "Totals:" in text) or pno == 0
            first_data = True
            for r in data_rows:
                toks = [w["text"] for w in r]
                name_toks, nums = [], []
                for t in toks:
                    if _is_num(t):
                        nums.append(int(t.replace(",", "")))
                    elif PCT.match(t) or t.endswith("%"):
                        continue
                    elif not nums:
                        name_toks.append(t)
                name = " ".join(name_toks).strip().rstrip(":")
                if not name or not nums:
                    continue
                if len(nums) == len(cols):
                    rec = dict(zip(cols, nums))
                else:
                    # a blank cell (e.g. a party with no members in a county
                    # aggregate row): assign numbers to header columns by x
                    rec = _assign_by_x(r, hdr_words, cols)
                    if rec is None:
                        problems.append(f"{path.name} p{pno+1}: '{name}' has {len(nums)} numbers vs {len(cols)} cols {cols}")
                        continue
                    problems.append(f"{path.name} p{pno+1}: '{name}' blank cell(s); assigned by position -> {sorted(set(cols)-set(rec))} missing")
                if name in ("Totals", "Statewide Totals") and pno > 0:
                    continue          # statewide total repeated at end of document
                if summary_page and pno == 0:
                    level = "state" if name.startswith("Statewide") else "county"
                    rec.update(level=level, county=None if level == "state" else name.title(), name=name)
                elif name.startswith("County Totals"):
                    rec.update(level="county", county=(county_ctx or "").title(), name=county_ctx)
                elif "Aggregate" in " ".join(w["text"] for w in hdr_words) and first_data:
                    # 2008+ layout: first data row of each page = county aggregate
                    county_ctx = name
                    rec.update(level="county_page", county=name.title(), name=name)
                else:
                    rec.update(level="town", county=(county_ctx or "").title(), name=name)
                first_data = False
                rec.update(page=pno + 1, as_of_date=as_of, source_file=path.name)
                out.append(rec)
    return out, problems


# ---------------------------------------------------------------- OCR (2004)
def _ocr_page_text(img: Path) -> str:
    # pages are scanned landscape tables rotated 90 degrees; --psm 6 = uniform block
    r = subprocess.run(["tesseract", str(img), "-", "--psm", "6", "-c", "preserve_interword_spaces=1"],
                       capture_output=True, text=True, check=False)
    return r.stdout


def ocr_pdf(path: Path, cache_dir: Path) -> list[str]:
    """OCR every page (cached as .txt beside the raw file in a cache dir)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    stem = path.stem
    txts = sorted(cache_dir.glob(f"{stem}_p*.txt"))
    if txts:
        return [t.read_text() for t in txts]
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", str(path), f"{td}/pg"], check=True)
        pages = sorted(Path(td).glob("pg-*.png"))
        out = []
        for i, png in enumerate(pages, 1):
            rot = Path(td) / f"rot-{i:02d}.png"
            # detect orientation with tesseract OSD, rotate accordingly
            osd = subprocess.run(["tesseract", str(png), "-", "--psm", "0"], capture_output=True, text=True)
            m = re.search(r"Rotate: (\d+)", osd.stdout)
            angle = int(m.group(1)) if m else 0
            if angle:
                subprocess.run(["sips", "-r", str(angle), str(png), "--out", str(rot)],
                               capture_output=True, check=True)
            else:
                rot = png
            txt = _ocr_page_text(rot)
            (cache_dir / f"{stem}_p{i:02d}.txt").write_text(txt)
            out.append(txt)
    return out


OCR_FIX = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "S": "5", "B": "8", "|": "1"})


def _ocr_count_candidates(tok: str) -> list[int]:
    """Possible integer readings of an OCR'd count token. Unreadable glyphs
    (e.g. a 5/6/8 read as a section sign) become wildcards 0-9."""
    t = tok.translate(OCR_FIX).replace(",", "").strip(".:;'\"`")
    if t.isdigit():
        return [int(t)]
    pat = re.sub(r"[^0-9]", "?", t)
    if pat.count("?") > 2 or not pat:
        return []
    cands = [""]
    for ch in pat:
        cands = [c + d for c in cands for d in ("0123456789" if ch == "?" else ch)]
    # a stray trailing mark (e.g. "5°") may be noise rather than a digit
    if pat.endswith("?") and pat.rstrip("?"):
        cands.append(pat.rstrip("?"))
    return sorted({int(c) for c in cands if c and "?" not in c})


def _ocr_pct(tok: str):
    t = tok.translate(OCR_FIX).replace("%", "")
    t = re.sub(r"^(\d+),(\d\d)$", r"\1.\2", t)
    try:
        return float(t)
    except ValueError:
        return None


def _solve_row(tokens: list[str], parties: list[str]):
    """tokens = [precincts, total, (count, pct) * len(parties)] as OCR strings.
    Picks, for every unreadable count, the reading consistent with the printed
    percentage of the total (rounded to 2 decimals). Returns (rec, n_repaired)."""
    n = 2 + 2 * len(parties)
    if len(tokens) != n:
        return None, 0
    prec = _ocr_count_candidates(tokens[0])
    tot_c = _ocr_count_candidates(tokens[1])
    counts = [_ocr_count_candidates(tokens[2 + 2 * i]) for i in range(len(parties))]
    pcts = [_ocr_pct(tokens[3 + 2 * i]) for i in range(len(parties))]
    if len(prec) != 1 or not tot_c or any(not c for c in counts):
        return None, 0
    if len(tot_c) == 1 and all(len(c) == 1 for c in counts):
        # every cell read unambiguously: accept as printed (some printed
        # percentages, notably on "County Totals" rows, are themselves wrong)
        return {"precincts": prec[0], "registered_total": tot_c[0],
                **dict(zip(parties, [c[0] for c in counts]))}, 0
    repaired = 0
    best = None
    for tot in tot_c:
        chosen = []
        ok = True
        for cand, pct in zip(counts, pcts):
            if len(cand) == 1:
                chosen.append(cand[0])
                continue
            fit = [c for c in cand if pct is not None and tot and abs(round(100 * c / tot, 2) - pct) < 0.006]
            if len(fit) != 1:
                ok = False
                break
            chosen.append(fit[0])
        if not ok:
            continue
        # the total must be consistent with the printed percentages
        if all(p is None or abs(round(100 * c / tot, 2) - p) < 0.02 for c, p in zip(chosen, pcts)):
            if best is not None:
                return None, 0          # ambiguous total
            best = (tot, chosen)
    if best is None:
        return None, 0
    tot, chosen = best
    repaired = sum(len(c) > 1 for c in counts) + (len(tot_c) > 1)
    rec = {"precincts": prec[0], "registered_total": tot, **dict(zip(parties, chosen))}
    return rec, repaired


def parse_ocr_pdf(path: Path, cache_dir: Path, parties: list[str]) -> tuple[list[dict], list[str]]:
    """Parse OCR text of the 2004 scanned reports (layout: name, precincts,
    registered, then count + percent for each party)."""
    pages = ocr_pdf(path, cache_dir)
    out, problems = [], []
    as_of = ""
    county_ctx = None
    for pno, txt in enumerate(pages, 1):
        m = re.search(r"as of\s+(\d{1,2}/\d{1,2}/\d{4})", txt)
        if m and not as_of:
            as_of = _parse_date(m.group(1))
        m = re.search(r"\b([A-Z]{4,})\s+County", txt)
        if m and m.group(1) in COUNTIES:
            county_ctx = m.group(1)
        for line in txt.splitlines():
            toks = line.split()
            # name = leading tokens that contain no digit
            k = 0
            while k < len(toks) and not re.search(r"\d", toks[k]):
                k += 1
            # drop OCR specks (lower-case fragments such as "ss") from the name
            name = " ".join(t for t in toks[:k]
                            if re.search(r"[A-Za-z]", t) and not re.fullmatch(r"[a-z]{1,3}", t)).strip(" :")
            rest = [t for t in toks[k:] if t not in {"-", "~", "«", "»", "—", "–", "_", "°"}]
            if not name or len(rest) < 6 or not re.match(r"^[A-Z][A-Za-z .'\-]+$", name):
                continue
            if name.upper() in {"PAGE", "ENROLLMENT BREAKDOWN AS OF", "ENROLIMENT BREAKDOWN AS OF"}:
                continue
            rec, nrep = _solve_row(rest, parties)
            if rec is None:
                problems.append(f"{path.name} p{pno}: OCR row not resolved: {name} | {' '.join(rest)}")
                continue
            up = name.upper()
            if up.startswith("STATEWIDE"):
                rec.update(level="state", county=None, name=name)
            elif up.startswith("COUNTY TOTAL"):
                rec.update(level="county", county=(county_ctx or "").title(), name=county_ctx)
            elif pno == 1:
                rec.update(level="county", county=name.title(), name=name)
            else:
                rec.update(level="town", county=(county_ctx or "").title(), name=up)
            rec.update(page=pno, as_of_date=as_of, source_file=path.name, ocr=True,
                       ocr_repaired_cells=nrep)
            out.append(rec)
    _reconcile_ocr_counties(out, problems, path.name, ["registered_total", "precincts", *parties])
    return out, problems


def _reconcile_ocr_counties(out, problems, fname, cols):
    """Each county total is printed twice (summary page 1 and the "County
    Totals" row of the county's own page). Where the two OCR readings differ,
    keep the reading equal to the sum of the county's town rows."""
    from common import load_towns, norm_town
    cw = load_towns()
    t2c = dict(zip(cw["town_name"].map(norm_town), cw["county_name"].str.upper()))
    towns = [r for r in out if r["level"] == "town"]
    p1 = {r["name"].upper(): r for r in out if r["level"] == "county" and r["page"] == 1}
    later = {}
    for r in out:
        if r["level"] == "county" and r["page"] > 1 and r.get("name"):
            later[str(r["name"]).upper()] = r
    for cn, r1 in p1.items():
        sums = {c: sum(t.get(c, 0) for t in towns if t2c.get(norm_town(t["name"])) == cn) for c in cols}
        r2 = later.get(cn)
        for c in cols:
            if r1.get(c) != sums[c] and r2 is not None and r2.get(c) == sums[c]:
                problems.append(f"{fname}: {cn} {c} page-1 OCR {r1.get(c)} replaced by County Totals row {r2.get(c)} (= sum of towns)")
                r1[c] = r2[c]
                r1["ocr_repaired_cells"] = r1.get("ocr_repaired_cells", 0) + 1


def parse_all(ocr_cache: Path | None = None):
    rows, problems = [], []
    for pdf in sorted(PDF_DIR.glob("*.pdf")):
        with pdfplumber.open(pdf) as p:
            has_text = bool((p.pages[0].extract_text() or "").strip())
        if has_text:
            r, pr = parse_text_pdf(pdf)
        else:
            cols = OCR_COLUMNS.get(pdf.name)
            if not cols or ocr_cache is None:
                problems.append(f"{pdf.name}: image-only PDF, no OCR column spec")
                continue
            r, pr = parse_ocr_pdf(pdf, ocr_cache, cols)
        rows += r
        problems += pr
    return rows, problems


# 2004 scanned reports (State Election as of 10/13/2004; Presidential Primary)
OCR_COLUMNS = {
    # parties in printed order (each followed by a percentage column); the
    # rows also carry "Number Of Precincts" and "Registered Voters" first.
    "stparty.pdf": ["democratic", "republican", "libertarian", "green_rainbow", "unenrolled"],
    "partyenrollstat.pdf": ["democratic", "republican", "libertarian", "green_rainbow", "unenrolled"],
}


if __name__ == "__main__":
    import collections
    rows, problems = parse_all(OCR_CACHE)
    c = collections.Counter((r["source_file"], r["level"]) for r in rows)
    for k in sorted(c):
        print(k, c[k])
    print(len(problems), "problems")
    for p in problems[:80]:
        print("  ", p)
