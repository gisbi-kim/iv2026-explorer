# IEEE IV 2026 Paper Explorer

[Open the explorer](https://gisbi-kim.github.io/iv2026-explorer/) · [Conference Explorers](https://gisbi-kim.github.io/conference-explorers/) · [Public program](https://events.infovaya.com/event?id=170&actionMenu=sessions)

Explore 350 works from the 37th IEEE Intelligent Vehicles Symposium, held in Detroit, Michigan, June 22–25, 2026. The [IEEE Intelligent Transportation Systems Society](https://ieee-itss.org/conf/iv/) and [event organizer's calendar](https://events.infovaya.com/event?id=170) identify Detroit as the host city. Session times are local to Detroit.

## Coverage

The December 27, 2026 snapshot includes 321 entries from 48 public paper sessions on June 23–25, plus the 29 papers in the June 22 workshop volume.

| Program category | Entries | Source |
| --- | ---: | --- |
| Oral | 25 | Five technical sessions |
| Poster | 228 | 38 poster sessions, including 14 program-only records |
| On demand | 56 | Prerecorded presentations |
| Journal | 12 | Four sessions featuring previously published articles |
| Workshop | 29 | IEEE IV Workshops proceedings metadata |

The organizer's program includes 295 works from the [main IEEE volume](https://dblp.org/db/conf/ivs/iv2026.html), 14 additional posters, and 12 journal presentations. The [workshop volume](https://dblp.org/db/conf/ivs/iv2026w.html) is indexed separately. Workshop slots on the public calendar have no per-paper breakdown, so workshop records show the workshop date without a room, time or session assignment. Plenaries, tutorials and social events are excluded. These counts describe program and bibliographic coverage. They cannot establish an acceptance rate or confirm attendance.

## Sources and matching

- [InfoVaya's public calendar](https://events.infovaya.com/event?id=170&actionMenu=sessions) provides the session codes, topics, rooms, times and public program names. The 14 posters without a corresponding IV volume record use the contributor names listed by the organizers. These can be presenter lists and may omit coauthors.
- [Crossref's public metadata](https://api.crossref.org/works) supplies titles, bylines, affiliation labels and DOI links for 295 main papers, 29 workshop papers and 12 journal articles. The two IEEE front-matter records are excluded. The build queries the exact volume titles and checks the IEEE DOI series. The journal articles are matched by individual DOI and normalized title.
- Of the 295 matches in the main volume, 291 use normalized titles and four resolve title variants after checking contributor names. Published titles and bylines take precedence when a match exists. Every resulting record has a distinct ID and normalized title.
- Affiliation labels are deduplicated per work and available for 335 records. The build merges common spelling variants and abbreviations, distinguishes California campuses where the source includes a city and omits two job descriptions. Institutional labels can still refer to units or groups. Author names are not disambiguated person identifiers.
- The site distributes bibliographic metadata only. It contains no paper text, abstracts, email addresses, proceedings files, slides or videos. Links lead to public metadata or the organizer's program. Publishers may restrict full-text access.

## Rebuild and preview

Use Python 3.10 or later. From this directory, run the following commands.

```sh
python -m pip install requests beautifulsoup4
python build.py --cache ../iv2026-cache
python -m http.server 8000
```

Open [localhost on port 8000](http://localhost:8000/). The checked-in `data.json` works without rebuilding. The optional cache is stored outside the site and makes interrupted builds resumable. Use a new cache directory to refresh from live sources. The script verifies session counts, unique works and source URLs before replacing the published data. If upstream records change, inspect the differences before updating the snapshot checks.

## Using the explorer

[Open the explorer](https://gisbi-kim.github.io/iv2026-explorer/) · [All conferences](https://gisbi-kim.github.io/conference-explorers/) · [Trends](https://gisbi-kim.github.io/iv2026-explorer/#trends)

Use the search box to match every entered word across the public metadata. Choose a filter or select a name, session or chart bar to narrow the list. Copy link preserves the view and filters. Bookmarks are kept in this browser only. CSV exports all matching rows across pages.

The charts count distinct records per exact label. Names can have variants or refer to different people. Title terms are lowercased words with a common-word exclusion list. Counts reflect the indexed snapshot. They do not estimate acceptance rates.

The static frontend uses `index.html`, `style.css`, `app.js`, the APRL theme and mascot, and `data.json`. GitHub Pages serves the root of `main`. To verify a refresh, compare the total and session filters with the source, test search and bookmarks, and check that the row count of a filtered CSV matches the displayed total.
