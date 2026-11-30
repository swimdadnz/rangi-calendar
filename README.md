# Rangitoto Water Polo - Trans-Tasman 2026 calendar site

A responsive, school-colour-inspired, **unofficial supporter calendar** for Rangitoto College at the 4-9 December 2026 Trans-Tasman Water Polo Tournament in Perth.

The site displays a two-week **wall calendar** (or full December), four colour categories, a New Zealand / Perth timezone switch, clickable game details, and read-only subscriptions. A results-driven simulation determines the cumulative chance that Rangitoto plays at each date/time across **all** feasible knockout routes.

## 1. Publish to GitHub Pages (one-time setup)

1. Create a **public GitHub repository** called `rangi-waterpolo-calendar` (or choose a different repo name). Keep the default branch named `main`.
2. Unzip this kit. Upload **the contents of the `rangi-waterpolo-calendar` folder**, not the outer folder itself, to the repository root. Preserve the `.github/workflows/update-calendar.yml` path and `.nojekyll` file. Use GitHub Desktop, Git, or the GitHub browser upload. Do not exclude hidden folders.
3. In the repository **Settings > Pages > Build and deployment**, select **GitHub Actions**.
4. In **Actions**, find `Publish updated Rangitoto calendar`. If necessary click **Run workflow**. This rebuilds `rangi.ics`, the individual coloured feeds, `stats.json` and the data powering the wall calendar, then deploys the site.
5. Your public home page will be `https://YOUR-USERNAME.github.io/rangi-waterpolo-calendar/` and your subscription feed will be `https://YOUR-USERNAME.github.io/rangi-waterpolo-calendar/rangi.ics`. Replace `YOUR-USERNAME` with your GitHub username and adjust the repository name if needed.
6. **Open the published home page and test both NZ and Perth controls.** The start times must differ by five hours; 19:00 Monday Perth displays as 00:00 Tuesday NZ. Check that the crest and water polo photograph load in the hero. Keep the public URL stable; people subscribe once.

**Important:** No public subscription link is active until GitHub Pages deploys. Files downloaded or previewed locally are not a public calendar subscription.

## 2. Sharing with parents

Share the **home page URL**. It shows the wall calendar and a Subscribe section.

- iPhone: tap **Subscribe on iPhone / Apple** on the home page, or open Apple Calendar > Calendars > Add Calendar > Add Subscription Calendar, then paste the full `.ics` URL.
- Google Calendar: using a desktop browser, Other calendars > + > From URL, paste the full `.ics` URL. It will then appear on the phone.
- Outlook: Calendar > Add calendar > Subscribe from web (not Import, which is one-off).

Calendar applications control update frequency, which can be delayed; the home page is the better same-day reference.

### Colour meanings

| Colour | Description | Rule |
| --- | --- | --- |
| Dark blue | Confirmed / completed | Fixed match or 100% confirmed playoff kickoff |
| Green | Likely | >=30% chance of playing at the start time |
| Orange | Possible | >=10% and <30% |
| Red | Unlikely | <10% |

The hosted page has accurate backgrounds. Apple, Outlook and Google may **ignore per-event colour fields** in one feed; subscribing separately to `confirmed.ics`, `green.ics`, `orange.ics`, and `red.ics` can help if assigning each calendar its own colour. Fixed pool matches are not classified as green simply because they are 100% likely: they are dark blue.

### Perth / New Zealand time convention

All tournament match times are sourced in **Australia/Perth AWST** and exported into the feed as absolute UTC instants. Auckland in December observes **NZDT, five hours ahead**. The wall calendar switch reassigns entries to the correct **date** as well as clock time. For example, Mon 7 Dec 19:00 Perth is Tue 8 Dec 00:00 NZDT. Visitors can click each event for both times and potential venues.

## 3. Recalculate when you have results

`results.csv` contains the cumulative results. **Keep every previously entered match**, and only add or edit new ones. The CSV header is:

```csv
game,light_score,dark_score,light_team,dark_team
```

Example (illustrative, not actual match outcomes):

```csv
game,light_score,dark_score,light_team,dark_team
8,2,8,Kristin School,Rangitoto College
20,9,7,Rangitoto College,Hale School
```

The draw fixes the light and dark teams for Games 1-40, so these two team fields can be blank for pool fixtures. For Games 41-80, provide the **two school names as displayed in the draw** to pin their exact bracket positions; this is especially important when reporting a Rangitoto playoff match.

- **Option A: message ChatGPT:** Share Rangitoto-only game results or all 80 results; request an updated cumulative `results.csv`. Upload the replacement CSV to your repository and commit.
- **Option B: edit results.csv directly in GitHub:** click the pencil, add results, commit. The included GitHub Action recalculates the model and deploys to the same URL.

An official, confirmed pool position can be entered in `official_ranks.csv` even when not all scores are available:

```csv
group,rank,team
A,3,Rangitoto College
```

If a five-team group order is confirmed, all five ranks may be entered for that group.

**Don't fabricate results.** Enter complete cap-position score details; if shoot-out winner was decided after a tied regular-time score in knockout, the playoff CSV currently requires a decisive numeric result. Use final scored/shootout-confirmed winner in the correctly ordered columns.

The updater does the following:
1. Fits updated team ratings to reported match results, with an uncertain pre-tournament prior.
2. Re-simulates all remaining pool matches and knockout paths.
3. Calculates *unconditional* probabilities of playing each **unique kickoff time** (merging alternative game numbers at the same time).
4. Removes impossible future times; retains completed matches; marks certainty dark blue.
5. Exports `rangi.ics`, the four colour feeds and `site-data.js` for the website.

### Model and refresh limitations

- Strength ratings, eligibility and pool tie-breaking rules are uncertain. Team strengths are subjective and this is not a statistically validated prediction.
- The tournament may update or change fixtures; any draw amendments must be applied to `fixture_and_ratings.py` as well.
- A calendar client may cache removed events for many hours. The public website updates after GitHub Actions deploys and a page refresh.
- This is an **unofficial supporters' page**, not an official Rangitoto College service. Do not place private student details in the public repository.

## 4. Visual assets and attribution

The design uses school navy and crimson, a serif heading style, and live-linked imagery:

- Official school crest (used on Rangitoto's website): `https://www.rangitoto.school.nz/app/uploads/2021/05/logo-light-mobile.png`.
- Official school water polo photograph (boys' 2025 national-title team): `https://www.rangitoto.school.nz/app/uploads/2025/06/lead-with-this-image-MAIN-Boys-NZSS-GOLD-scaled.jpg`.
- Rangitoto reference page: `https://www.rangitoto.school.nz/sport/water-polo/`.

**Image limitation:** The precise large background photograph used on the supplied sports page could not be extracted reliably in this environment. This kit uses a verified school-hosted water polo team photograph instead, not an invented or third-party stock image. The logo is the actual Rangitoto website crest. Image bytes are **not bundled**: GitHub Pages needs internet connectivity to display the two remote school-owned assets. This avoids redistribution, but if the school later changes the source URLs, the header needs updating. The gradient and text remain usable without those images.

School trademarks and photos remain property of their owners. If wider publication requires permission, request it from the college.

## 5. Technical files included

| File | Purpose |
| --- | --- |
| `index.html`, `styles.css`, `app.js` | Responsive wall calendar; these are hand-authored design files and are **not overwritten** by updates |
| `site-data.js`, `site-data.json` | Auto-generated schedule data, also supports preview using a local `file://` URL |
| `update_feed.py`, `fixture_and_ratings.py` | Probabilistic model and ICS generator |
| `fixtures.csv` | All 80 official match times and venues |
| `results.csv`, `official_ranks.csv` | Editable user inputs |
| `rangi.ics` | Main subscriptions feed |
| `confirmed.ics`, `green.ics`, `orange.ics`, `red.ics` | Optional colour-separated subscriptions |
| `stats.json` | Full simulation outputs and reconciliation data |
| `.github/workflows/update-calendar.yml` | Regeneration and Pages deployment |
| `.nojekyll`, `requirements.txt` | Hosting and Python dependencies |

Local regeneration (Python 3.11 recommended):

```sh
pip install -r requirements.txt
python update_feed.py --runs 300000
```

This updates *data files only*. It does not replace the designed HTML or stylesheet.
