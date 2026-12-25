# Friday Night Torah

A weekly Parashat Hashavua website for kids. Each week has an illustrated slideshow you can
present full screen on a laptop or TV, plus a printable storybook for the Shabbat table.

## Adding this week's parasha

You need the two PDFs: the **Projector** slideshow (landscape) and the **Storybook** (portrait).

```bash
python tools/add_parasha.py "C:/Users/eli/Downloads/parasha/Shemot-Projector.pdf" "C:/Users/eli/Downloads/parasha/Shemot-Storybook.pdf"
```

Or point it at a folder and it imports every PDF in it:

```bash
python tools/add_parasha.py C:/Users/eli/Downloads/parasha
```

The script:

1. Reads the parasha name, story title and verses from the PDFs.
2. Turns every slide into a sharp, small web image (about 120 KB each) and makes thumbnails.
3. Shrinks the storybook PDF to about half its size. The text stays crisp for printing.
4. Looks up the Shabbat date on hebcal.com.
5. Uses last week's "Next Friday" slide as this week's summary, if there is one.
6. Rebuilds the site into `dist/`.

Then preview and publish:

```bash
python tools/build.py --serve     # opens a preview at http://localhost:8000
git add -A
git commit -m "Add Parashat Shemot"
git push                          # the site updates a minute later
```

### Options

| Option | What it does |
| --- | --- |
| `--summary "..."` | One or two sentences shown on the website |
| `--date 2027-01-02` | Set the Shabbat date yourself |
| `--title "..."` | Change the story title read from the PDF |
| `--replace` | Overwrite a parasha that's already on the site (for example, after fixing a typo in the PDF) |
| `--slug shemot-2027` | Keep a second version of the same parasha next to the first |

To fix a summary or title later without re-importing, edit `parashot/<name>/parasha.json`
and run `python tools/build.py`.

The home page features the story for the coming Shabbat. You can upload next week's story
early: it appears in the library right away and moves to the front of the home page the
day after Shabbat (the site rebuilds itself once a day). To check which story the home page
will show on a given day, run `python tools/build.py --today 2027-01-03 --serve`.

## Presenting

Press **Present full screen**. Then:

| Key | Action |
| --- | --- |
| `→` `Space` `PageDown` | Next slide (presentation clickers work too) |
| `←` `PageUp` | Back |
| `F` | Full screen on/off |
| `G` | Grid of all slides |
| `B` or `.` | Black screen, for pausing to talk |
| `4` `5` `Enter` | Jump to slide 45 |
| `Esc` | Leave full screen, then close |

On a tablet or phone, swipe or tap the left and right edges. The site remembers where you
stopped, and the screen stays awake while presenting. A link like `/vayechi/#slide=12`
opens straight to slide 12.

## Setup (once)

```bash
pip install -r tools/requirements.txt    # PyMuPDF + Pillow, only needed for add_parasha.py
```

The site lives at **https://hebrew.elimarudi.com/**. Every push to `main` runs
`.github/workflows/deploy.yml`, which builds the site and publishes it to GitHub Pages
(`https://elimarudi.github.io/friday-night-torah/`). The DigitalOcean droplet's nginx
(`/etc/nginx/sites-available/friday-night-torah.conf`) passes hebrew.elimarudi.com through to
GitHub Pages, so nothing needs deploying to the server.

To move hosting entirely to GitHub later: in Cloudflare DNS, point `hebrew` to
`elimarudi.github.io` (CNAME, DNS only), set the custom domain under the repo's
**Settings → Pages**, and remove the nginx site from the droplet.

Site name, tagline and description live in `site.json`. Set `"israel": true` there to use the
Israeli reading schedule for dates.

## How it's organized

```
parashot/<name>/        one folder per parasha (slides, thumbnails, storybook, parasha.json)
assets/                 styles.css, app.js (the presenter), favicon
tools/add_parasha.py    PDF → slides + metadata
tools/build.py          builds the static site into dist/ (standard library only)
tools/torah.py          all 54 parashot with Hebrew names, books and spellings
site.json               site name and settings
```

Each week adds about 15–30 MB, mostly the storybook PDF. GitHub Pages allows about 1 GB,
which is roughly 40 weeks of parashot at that rate.
