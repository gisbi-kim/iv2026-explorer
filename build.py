"""Build the IV 2026 metadata index from the public program and Crossref."""

import argparse
import html
import json
import re
import time
import unicodedata
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from bs4 import BeautifulSoup


BASE = "https://events.infovaya.com/event?id=170&actionMenu="
PROGRAM = BASE + "sessions"
CROSSREF = "https://api.crossref.org/works"
VOLUMES = {
    "m": ("2026 IEEE Intelligent Vehicles Symposium (IV)", "iv66570", 295),
    "w": ("2026 IEEE Intelligent Vehicles Symposium Workshops (IV Workshops)", "ivworkshops71735", 29),
}
TYPES = {
    "Regular Session": "Oral",
    "Poster Session": "Poster",
    "Journal Session": "Journal",
    "Video Session": "On demand",
}

# Manual links for small differences between program and published titles.
# Checked corresponding author lists. Never auto-merge based on fuzzy scores.
TITLE_VARIANTS = {
    179882: "10.1109/iv66570.2026.11623933",
    179879: "10.1109/iv66570.2026.11623940",
    180029: "10.1109/iv66570.2026.11624110",
    180356: "10.1109/iv66570.2026.11624066",
}

# Public calendar entries for journal sessions list the presenter only.
# Resolve each to the corresponding article to recover the full byline.
JOURNALS = {
    179717: "10.1109/tits.2024.3382507",
    179720: "10.1080/00423114.2025.2537409",
    179723: "10.1109/tiv.2024.3427310",
    179906: "10.1109/tits.2024.3487117",
    179909: "10.1109/tcst.2025.3536215",
    179912: "10.1109/tiv.2023.3281763",
    180095: "10.1109/tits.2024.3437177",
    180098: "10.1080/00423114.2025.2522391",
    180101: "10.1109/tfr.2024.3497925",
    180287: "10.1109/tits.2025.3615531",
    180290: "10.1109/tip.2025.3618378",
    180293: "10.1109/tiv.2024.3467287",
}

# Reconcile common spelling and acronym variants for the affiliation filter.
# Unlisted organizations and distinct campuses retain their source labels.
ALIASES = {
    "Chungbuk National University 1": "Chungbuk National University",
    "DLR": "German Aerospace Center (DLR)",
    "German Aerospace Center": "German Aerospace Center (DLR)",
    "Federal Institute of Technology Zurich": "ETH Zurich",
    "KAIST": "Korea Advanced Institute of Science and Technology (KAIST)",
    "Korea Advanced Institute of Science and Technology": "Korea Advanced Institute of Science and Technology (KAIST)",
    "Graduate School of Mobility, KAIST": "Korea Advanced Institute of Science and Technology (KAIST)",
    "Karlsruhe Institute of Technology": "Karlsruhe Institute of Technology (KIT)",
    "MIT": "Massachusetts Institute of Technology (MIT)",
    "MIT Laboratory for Information & Decision Systems": "Massachusetts Institute of Technology (MIT)",
    "Massachusetts Institute of Technology": "Massachusetts Institute of Technology (MIT)",
    "Technical Universität München": "Technical University of Munich (TUM)",
    "Technische Universität München": "Technical University of Munich (TUM)",
    "Technical University of Munich": "Technical University of Munich (TUM)",
    "TU Braunschweig": "Technische Universität Braunschweig",
    "TU Berlin": "Technische Universität Berlin",
    "TU Delft": "Delft University of Technology",
    "Technische Hochschule Ingolstadt (THI)": "Technische Hochschule Ingolstadt",
    "Technical University Ingolstadt of Applied Sciences": "Technische Hochschule Ingolstadt",
    "Human-Computer Interaction Group, Technische Hochschule Ingolstadt": "Technische Hochschule Ingolstadt",
    "University of California at Riverside": "University of California, Riverside",
    "University of Wisconsin, Madison": "University of Wisconsin-Madison",
    "University of Texas at Austin": "The University of Texas at Austin",
    "University of Michigan Transportation Research Institute University of Michigan": "University of Michigan",
    "Michigan State University College of Engineering": "Michigan State University",
    "NC State University": "North Carolina State University",
    "Penn State University": "Pennsylvania State University",
    "Pennylvania State University": "Pennsylvania State University",
    "The Pennsylvania State University": "Pennsylvania State University",
    "The Ohio State University": "Ohio State University",
    "Oak Ridge National Lab": "Oak Ridge National Laboratory",
    "The University of Hong Kong": "The University of Hong Kong (HKU)",
    "HKU": "The University of Hong Kong (HKU)",
    "The Heilbronn University of Applied Science": "Heilbronn University of Applied Science",
    "Development Engineer for Crash Functions and Calibration": "",
    "Michigan Tech. Univ. Ph. D Graduate General Motors R&D Intern (2024)": "",
}


def institution_label(affiliation, journal):
    name = clean(affiliation["name"])
    city = (affiliation.get("place") or [""])[0].split(",")[0]
    if name == "University of California" and city in {"Berkeley", "Merced", "Riverside"}:
        return f"University of California, {city}"
    if name == "Technische Universität" and city == "München":
        return "Technical University of Munich (TUM)"
    if journal:
        # Older article deposits mix department, institution and city in one string.
        for parent in (
            "Tongji University", "University of Michigan", "Clemson University",
            "California Institute of Technology", "Wichita State University",
            "Aristotle University of Thessaloniki", "University of Padova",
            "Stanford University", "Bilkent University", "KTH Royal Institute of Technology",
            "Eindhoven University of Technology", "Toyota Research Institute",
            "Netherlands Organisation for Applied Scientific Research",
            "Toyota Motor North America R&D", "General Motors", "ROKETSAN",
            "Nodein Autonomy Corporation", "Parallax Advanced Research",
            "Air Force Research Laboratory", "PlusAI, Inc.",
        ):
            if parent in name:
                return parent
    return ALIASES.get(name, name)


def clean(text):
    return " ".join(html.unescape(text or "").replace("\x96", "–").split())


def title(text):
    text = re.sub(r"</?(?:sub|sup|i|b)>", "", text)
    return clean(text).rstrip("* ").replace("ℋ ∞", "ℋ∞")


def key(text):
    text = unicodedata.normalize("NFKD", title(text)).casefold()
    return re.sub(r"[^0-9a-z]", "", text)


def cached(path, fetch):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    value = fetch()
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return value


def request(client, url, *, form=None, params=None):
    """Read public metadata sequentially, respecting throttling."""
    for wait in (2, 20, 45, 90, 120):
        time.sleep(wait)
        try:
            if form is None:
                r = client.get(url, params=params, timeout=60)
            else:
                r = client.post(url, data=form, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                retry = r.headers.get("Retry-After", "")
                if retry.isdigit():
                    time.sleep(int(retry))
                continue
            r.raise_for_status()
            return r
        except (requests.Timeout, requests.ConnectionError):
            continue
    raise RuntimeError(f"Could not retrieve {url}")


def get_day(client, day):
    date = f"2026-06-{day}"
    response = request(client, PROGRAM, form={"doFilter": "1", "dateLimit": date})
    page = BeautifulSoup(response.content, "html.parser")
    assert page.select_one("#dateLimit option[selected]")["value"] == date
    rows = {}
    for a in page.select("a[data-sessionid]"):
        _, room, code = map(str.strip, a.p.get_text(" ", strip=True).split("|"))
        group = a.find_parent("div", class_="panel-group")
        rows[a["data-sessionid"]] = {
            "code": code, "room": room, "title": clean(a.h5.get_text()),
            "kind": clean(group.h2.get_text()).split(" | ")[1],
        }
    return rows


def get_session(client, session_id, session):
    endpoint = BASE + "calendarList&sessionId=" + session_id
    data = request(client, endpoint, form={}).json()
    assert str(data["id"]) == session_id and data["scheduleCode"] == session["code"]
    fields = ("title", "users", "startDateTime", "schedule", "scheduleCode")
    return [
        {k: clean(p[k]) for k in fields} | {"id": p["id"]}
        for p in data["presentations"] if not p["isActivity"]
    ]


def get_volume(client, name):
    params = {
        "filter": "type:proceedings-article,container-title:" + name,
        "select": "DOI,author,title,page,container-title",
        "rows": 1000,
    }
    return request(client, CROSSREF, params=params).json()


def get_journal(client, doi):
    record = request(client, f"{CROSSREF}/{doi}").json()["message"]
    return {k: record[k] for k in ("DOI", "title", "author", "container-title")}


def bibliography(record):
    authors = []
    affiliations = []
    for author in record["author"]:
        name = clean(author.get("given", "") + " " + author["family"])
        authors.append(name)
        for affiliation in author.get("affiliation", []):
            institution = institution_label(affiliation, record["DOI"].lower() in JOURNALS.values())
            if institution and institution not in affiliations:
                affiliations.append(institution)
    metadata = {
        "title": title(record["title"][0]),
        "authors": authors,
        "url": "https://doi.org/" + record["DOI"].lower(),
    }
    if affiliations:
        metadata["affiliations"] = affiliations
    return metadata


def build(cache):
    client = requests.Session()
    client.headers["User-Agent"] = "IV2026-Explorer/1.0 (+https://github.com/gisbi-kim/iv2026-explorer)"
    papers = {}
    by_title = {}
    for volume, (name, prefix, expected) in VOLUMES.items():
        path = cache / f"direct_{volume}.json"
        data = cached(path, lambda: get_volume(client, name))["message"]
        assert data["total-results"] == len(data["items"]) == expected + 1
        for record in data["items"]:
            assert record["container-title"] == [name]
            if not record.get("author"):
                assert record["title"][0].endswith("Breaker Page")
                continue
            doi = record["DOI"].lower()
            assert re.fullmatch(r"10\.1109/" + prefix + r"\.2026\.\d+", doi)
            item = bibliography(record)
            assert doi not in papers and key(item["title"]) not in by_title
            by_title[key(item["title"])] = doi
            item["id"] = "IV-" + doi.split(".")[-1]
            item["type"] = "Workshop" if volume == "w" else "Symposium"
            if volume == "w":
                item["date"] = "2026-06-22"
            papers[doi] = item

    matched = set()
    for day in (23, 24, 25):
        rows = cached(cache / f"day{day}.json", lambda: get_day(client, day))
        for sid, session in rows.items():
            if session["kind"] not in TYPES:
                continue
            entries = cached(cache / f"{sid}.json", lambda: get_session(client, sid, session))
            for p in entries:
                uid = p["id"]
                if session["kind"] == "Journal Session":
                    doi = JOURNALS[uid]
                    article = cached(cache / f"article{uid}.json", lambda: get_journal(client, doi))
                    assert doi == article["DOI"].lower()
                    assert key(p["title"]) == key(article["title"][0])
                    papers[doi] = bibliography(article) | {"id": f"IV-J{uid}"}
                else:
                    doi = TITLE_VARIANTS.get(uid) or by_title.get(key(p["title"]))
                    if not doi:
                        doi = f"IV-P{uid}"
                        papers[doi] = {
                            "id": doi, "title": title(p["title"]), "url": PROGRAM,
                            "authors": [clean(a) for a in p["users"].split("•")],
                        }
                assert doi not in matched
                matched.add(doi)
                assert p["startDateTime"].startswith(f"2026-06-{day}")
                papers[doi].update({
                    "session": session["title"].split(" >> ")[-1],
                    "code": session["code"],
                    "room": session["room"],
                    "date": p["startDateTime"].split(" ")[0],
                    "time": p["schedule"].replace(" - ", "–"),
                    "type": TYPES[session["kind"]],
                })
    return sorted(papers.values(), key=lambda p: (
        p.get("date", "9999"), p.get("time", ""), p.get("code", ""),
        p["title"].casefold(), p["id"],
    ))


def validate(papers):
    counts = Counter(p["type"] for p in papers)
    print(counts)
    assert counts == {"Poster": 228, "On demand": 56, "Workshop": 29, "Oral": 25, "Journal": 12}
    assert len({p["code"] for p in papers if "code" in p}) == 48
    assert sum(p["url"] == PROGRAM for p in papers) == 14
    assert sum("/iv66570." in p["url"] for p in papers) == 295
    assert sum("/ivworkshops71735." in p["url"] for p in papers) == 29
    assert len({p["url"] for p in papers if p["url"] != PROGRAM}) == 336
    assert len(papers) == len({p["id"] for p in papers}) == len({key(p["title"]) for p in papers})
    for p in papers:
        assert p["authors"] and all(p["authors"]) and p["title"]
        assert p["url"] == PROGRAM or re.fullmatch(r"https://doi\.org/10\.\d+/[a-z0-9.]+", p["url"])
        if "time" in p:
            assert re.fullmatch(r"\d\d:\d\d–\d\d:\d\d", p["time"])
        assert not re.search(r"@|\.pdf|<[^>]*>|[\x7f-\x9f\ufffd]", json.dumps(p, ensure_ascii=False), re.I)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional metadata cache outside the website")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        directory = args.cache or Path(tmp)
        directory.mkdir(parents=True, exist_ok=True)
        result = build(directory)
        validate(result)
        output = Path(__file__).with_name("data.json")
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {len(result)} records to {output}")
