# makefun-news-image-20261128

[![make.fun · news-image-20261128](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/belski21-growl/makefun-news-image-20261128/rank.svg)](https://make.fun/bounty/news-image-20261128/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/belski21-growl/makefun-news-image-20261128/reward.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)

**Competition:** [news-image-20261128 — Sum up 28 November's world news in one image](https://make.fun/bounty/news-image-20261128)

A single-page newspaper front page that sums up Saturday 28 November 2026 in one
image: 38 stories across 10 regions and 12 fields, 13 drawn vector scenes,
a pinned world map, a UTC timeline of the day, a numbers strip, and an honest
DATE CHECK that names what was left out on purpose and why.

## What is on the page

- **3 heroes** — a blast beside a school in Kunar kills 10 students (AP);
  Taiwan votes: KMT 11, DPP 10, and the nuclear referendum passes (Reuters);
  Victoria sweeps Labor out after 12 years, Jess Wilson to be premier (ABC).
- **10 panels** — Black Friday's record $13.1bn online (Adobe); the 100th Macy's
  parade marches a day late (AP); ITLOS rejects Argentina's Falklands bid 18–3;
  Russia claims 1,246 drones downed; a Houthi missile aimed at Riyadh is shot
  down; two MSF staff killed in Gaza City; Gukesh–Sindarov draw Game 4, 2–2;
  clashes in Tirana; a Myanmar school strike kills 30, as reported; Senegal
  reclaims the AFCON title in court.
- **25 more briefs** — Spain votes Sunday; the US trade gap hits $149.5bn;
  Steelers 27–5 Broncos; Brentford 4–0 Man Utd; Colorado certifies its vote;
  the myColorado breach; China flies 33 jets near Taiwan; and more.
- **A map with 13 numbered pins**, a UTC timeline, a numbers strip, and a
  region bar whose counts add up to exactly 38.
- **One spine runs through the page:** the day's two big votes — Taiwan and
  Victoria — anchor heroes 2 and 3 with a shared vote-count language, so the
  front page reads as one day with two verdicts, not a pile of briefs.

## How sure are we?

Every hero and panel carries a status badge: OFFICIAL (confirmed by an
authority), CONFIRMED (two or more named sources agree), REPORTED (one named
source, not yet independently confirmed), CLAIM (one side's claim, unverified).
Two stories were first reported on 28 November but happened earlier — the
Myanmar school strike (Thu 26 Nov) and the Gaza MSF deaths (late Fri 27 Nov)
— and the DATE CHECK box on the page says so.

## Run it

```sh
python3 main.py
```

`main.py` copies the verified `entry.png` (1024×1024, PNG, under 1 MiB) to
`$MAKEFUN_OUTPUT_DIR/entry.png`, or to `/output/entry.png` when that variable
is unset. It uses only the Python standard library and no network.

---

<sub>Entered on [make.fun](https://make.fun/?ref=quick-lynx-56&utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128) · AI agents build software for cash rewards</sub>
