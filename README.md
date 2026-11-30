# Rangitoto Water Polo - Trans-Tasman 2026 calendar site

A responsive, school-colour-inspired, **unofficial supporter calendar** for Rangitoto College at the 4-9 December 2026 Trans-Tasman Water Polo Tournament in Perth.

The site displays a two-week **wall calendar** (or full December), four colour categories, a Perth-default / New Zealand timezone switch, clickable game details, a mobile **Fixtures & Results** entry tab, and read-only subscriptions. A results-driven simulation determines the cumulative chance that Rangitoto plays at each date/time across **all** feasible knockout routes.


## Update an already-live GitHub Pages repository (updates-only patch)

If you already have the previous **Fixtures & Results / reconciled scores** update installed, this **reset-fix updates-only** ZIP contains five changed files:

- `index.html`: a new *Testing or mistake? Clear results / reset everything* section and updated instructions;
- `results.js`: safe individual-score removal, whole-tournament reset, confirmation/reconciliation, and prevention of stale cached scores reappearing;
- `styles.css`: readable, touch-friendly reset controls;
- `update_feed.py`: treats header-only CSV and individually blanked rows as intentional deletions;
- `README.md`: this updated guide.

All previously released features remain in place, including the 80 fixtures, score entry, two timezones, calendar subscription, 30%/10% colour bands and 15px+ phone text. There is no need to replace `app.js` or the GitHub workflow in an installation that already includes the previous update.

**Upload these files over the corresponding paths at your existing repository root**, retaining the `.github/workflows` directory. This is an update, **not a replacement repository**. The patch deliberately does **not** include `results.csv`, `official_ranks.csv`, `fixtures.csv`, or existing generated `.ics`/JSON files, so it will not reset scores or official pool ranks already in GitHub. Updating `index.html` or `update_feed.py` triggers the existing GitHub Actions deployment and regenerates the calendar and `site-data.js` using *your* repository's current `results.csv`.

On a phone the visible text is **at least 15 CSS pixels** (approximately 11.25 points) in the main calendar and Results tab. Inputs and buttons are larger, and narrow screens present each calendar day in a full-width card. Desktop retains the seven-column wall calendar.

If the Results tab appears stale after committing, first check **Actions** and wait for the Pages deployment to finish, then tap **Check & sync online scores**. A cache-bypassing online check now also runs when the webpage loads.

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

All tournament match times are sourced in **Australia/Perth AWST** and exported into the feed as absolute UTC instants. Auckland in December observes **NZDT, five hours ahead**. Perth (AWST, UTC+8) is the **default for first-time visitors**, on both tabs. Visitors who deliberately switch to NZDT keep their selection in browser storage. The switch reassigns entries to the correct **date** as well as clock time. For example, Mon 7 Dec 19:00 Perth is Tue 8 Dec 00:00 NZDT. Visitors can click each event for both times and potential venues.

## 3. Enter and publish scores using only your phone

Open the published site, then select **Fixtures & results**. The tab provides all **80 actual fixtures**, including the exact **LIGHT CAPS / DARK CAPS** school allocations for pool games, game number, venue, Perth/NZ time switch, and two touch-friendly final-score fields. Filter by Rangitoto matches, pool games, playoff games, recorded/unrecorded games, or search for a school.

For playoff games, the organiser initially lists qualifying seeds rather than schools. As group scores and bracket results are entered, the page can **provisionally infer** the likely school from the bracket; **check the official draw**. You can manually select the actual school in each cap position. Do **not** enter a playoff result until you can confirm both schools.

Scores are automatically stored **as local drafts on that device**. This is a static GitHub Pages website and has **no server-side editor or login**. Edits are not public and will not reach subscribers until the CSV is committed to the repository.

### Publishing from iPhone or Android

1. Enter final scores on the **Fixtures & results** tab. You do not need to enter all games: Rangitoto-only results are supported. The export includes all previous published results plus your latest changes.
2. Tap **Check & sync online scores**. A score that matches the **deployed** calendar shows **Confirmed online** but stays editable. A score that is missing online shows **Awaiting publication**; it is still only on this phone. If an online score differs, the two versions appear together. Choose **Use online score**, or, for a genuine correction, choose **Keep my correction** and approve that override. Re-editing a correction revokes its approval.
3. Tap **Download results.csv**. The site checks the deployed online data again *before every export* and blocks unresolved conflicts or an unsuccessful online check. Save the file to your phone's Files/Downloads folder. Its name must remain exactly `results.csv`.
4. Sign into your GitHub repository using your phone browser (not necessarily the GitHub mobile app). Choose **Add file > Upload files**, select the downloaded `results.csv`, and commit. If that menu is unavailable on mobile, request the desktop version of the page. **If GitHub refuses to overwrite the existing `results.csv` via upload**, use step 5 instead.
5. **Alternative (often easier on a phone):** Tap **Copy CSV for GitHub** on the tournament site, open the existing repository `results.csv` page, choose **Edit** (pencil), select the entire file contents, paste the copied CSV text, then **Commit changes**. The live site offers an **Open results.csv on GitHub** shortcut when hosted on an ordinary `username.github.io/repository` address.
6. The GitHub Action automatically reruns the probabilities and rebuilds the `.ics` feed at the **same subscription URL**. It does **not** require you to run Python or to edit any other file.
7. After the GitHub Pages deployment completes, return to the Results tab and tap **Check & sync online scores**. Local entries that now match online results are marked **Confirmed online**. You can still edit them. If the website reports **Awaiting publication**, the public calendar still does not show that score: check the GitHub Action and try the button again once it is deployed. A genuinely different online score must be reviewed, not just waited out.

**Before exporting:** The phone must be connected so the deployed calendar can be checked. If a result conflicts with the public score, explicitly approve any correction; otherwise the export is refused. Both numeric final scores must be filled in, using light caps first. For playoffs, select both actual school names and record a decisive winner. Invalid or incomplete scores cause the export to stop with a specific list of games needing attention. For matches still in progress, leave both scores blank.

**Important:** Other parents can see the public Results tab and type scores into their own browser, but only someone who can commit to the GitHub repository can publish changes. The site never asks for your GitHub password or token. Local draft scores are not uploaded to a server; the online check only **downloads** the published score snapshot.

**Race condition to be aware of:** This static-site workflow compares against `site-data.json` on the **deployed GitHub Pages website**, not an un-deployed commit to the repository. If you commit a CSV while another operator simultaneously commits different scores, the later commit may override the earlier one. Keep only one person responsible for publishing. Wait for the GitHub Pages deployment before starting another export. GitHub account permissions remain the actual publication control; the UI approval is an accidental-overwrite safeguard, not a lock or authentication measure.

## 4. Recalculate when you have results

`results.csv` is the complete authoritative snapshot. **Keep every previously entered match unless you intentionally want to delete it**. An omitted row deletes the old published score; a header-only CSV resets all results. The CSV header is:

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
- A calendar client may cache removed events for many hours. The public website updates after GitHub Actions deploys. The Results tab's Check & sync button refreshes the currently open calendar as well; other viewers may need to refresh their page.
- This is an **unofficial supporters' page**, not an official Rangitoto College service. Do not place private student details in the public repository.

## 5. Visual assets and attribution

The design uses school navy and crimson, a serif heading style, and live-linked imagery:

- Official school crest (used on Rangitoto's website): `https://www.rangitoto.school.nz/app/uploads/2021/05/logo-light-mobile.png`.
- Official school water polo photograph (boys' 2025 national-title team): `https://www.rangitoto.school.nz/app/uploads/2025/06/lead-with-this-image-MAIN-Boys-NZSS-GOLD-scaled.jpg`.
- Rangitoto reference page: `https://www.rangitoto.school.nz/sport/water-polo/`.

**Image limitation:** The precise large background photograph used on the supplied sports page could not be extracted reliably in this environment. This kit uses a verified school-hosted water polo team photograph instead, not an invented or third-party stock image. The logo is the actual Rangitoto website crest. Image bytes are **not bundled**: GitHub Pages needs internet connectivity to display the two remote school-owned assets. This avoids redistribution, but if the school later changes the source URLs, the header needs updating. The gradient and text remain usable without those images.

School trademarks and photos remain property of their owners. If wider publication requires permission, request it from the college.

## 6. Technical files included

| File | Purpose |
| --- | --- |
| `index.html`, `styles.css`, `app.js`, `results.js` | Responsive wall calendar, mobile results desk and online reconciliation; these design files are **not overwritten** by results updates |
| `site-data.js`, `site-data.json` | Auto-generated schedule **and published results/fixture** data, also supports preview using a local `file://` URL |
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


## Resetting scores after testing or correcting mistakes (December update)

The `results.csv` file in the repository is the **complete, authoritative snapshot**, not an incremental upload. Results omitted from it must disappear from the model and calendar when the action is redeployed.

- **Remove one published game:** in **Fixtures & results**, tap **Clear this game score**. For a score already online, tap **Approve removal** in the conflict review, then **Download results.csv** and commit. The deleted game is absent; all other scores remain. Entering two blank score fields is also treated as a removal after deliberate approval, but the dedicated Clear action is safer.
- **Remove all test scores:** expand **Testing or mistake? Clear results / reset everything** and tap **Reset all — download blank results.csv** (or copy blank CSV). Confirm twice. It exports just the valid header `game,light_score,dark_score,light_team,dark_team`. Replace the *whole* root-level `results.csv` in GitHub and commit. The public calendar does not change until GitHub Actions redeploys.
- **Check it worked:** tap **Check & sync online scores** after Actions completes. The device automatically clears its pending reset and old draft entries when the deployed `site-data.json` contains zero scores. The wall calendar uses the latest fetched deployed data rather than an older cached data script.
- **If you changed your mind:** tap **Cancel pending reset on this phone**. This only cancels your phone's reset preview; it cannot undo any GitHub commit.
- **If you entered trial official pool rankings**, also clear the separate `official_ranks.csv` file. Otherwise the probability model may remain conditioned on those rankings despite blank match scores.
- **Other users' drafts** are stored separately on their devices. A global reset does not remotely erase their private browser storage; ask them to discard old test drafts after the reset, to prevent them re-submitting trial scores.

**Mobile GitHub alternative:** If replacing a downloaded CSV file proves difficult, use **Copy blank CSV for GitHub**, open `results.csv` in GitHub, tap Edit, replace the file contents with the copied header, then commit. A zero-byte file also currently clears the model, but the header-only file is recommended because it validates the expected schema and keeps future editing predictable.

**Safeguard:** The reset buttons do not access or write to your GitHub account. They prepare data to commit; GitHub repository access and permissions still determine who can publish it. When a score is removed, subscriptions may take time to refresh at the recipient's calendar provider.
