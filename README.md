# willtoforge.com

Home page for WillToForge, served by GitHub Pages from `main` at https://willtoforge.com/

- `index.html`: the home page, with one card per app
- `404.html`: shown for any address that doesn't exist (its Apps cards are filled in by `build.py` too)
- `CNAME`: sets the custom domain. Because this is the account's user site, every other Pages site on the account is served under the same domain, for example `eisenhower-matrix` at https://willtoforge.com/eisenhower-matrix/
- `robots.txt`, `sitemap.xml`: for search engines (`sitemap.xml` is written by `_projects/build.py`; after editing a page by hand, change its `lastmod` in `projects.json`, or `home_lastmod` for the home page)

To add an app: copy the `.app` card in `index.html` and add the app's sitemap to `robots.txt`. An app whose page comes from a showcase repo (Burnpage at `/burnpage/`) is instead listed in `_projects/projects.json` with `"section": "apps"`; `build.py` writes its card between the `apps:start` and `apps:end` markers.

## Projects

The Projects section lists bigger experiments that aren't apps to download. Each has a page at `/<slug>/` (for example https://willtoforge.com/skill-engine/) built from its public showcase repo (`DougieWilDaBeast/<name>-public`, whose README is written by a publish step from the private repo).

- `_projects/projects.json`: the list: slug, showcase repo, title, one-line tagline, status, and which picture and crop make the card
- `_projects/build.py`: turns each showcase README into `/<slug>/index.html`, puts light copies of its pictures in `/<slug>/img/` (stills as WebP, GIFs as short silent MP4s), makes `card.png` and the link-preview picture `share.jpg`, and rewrites the cards between the `projects:start` and `projects:end` markers in `index.html` and the whole `sitemap.xml`
- `strips` in an entry: cuts a wide picture of several phones into single screens with captions, which swipe on a phone (the wide picture is too small to read there). Every other picture opens at full size when tapped
- `_projects/project.css`: the project pages' styles

To add or refresh one: change `projects.json` if needed, then

```
pip install markdown pillow   # and ffmpeg
python3 _projects/build.py
```

A repo that lives in an organisation needs an `owner` in its entry. `/brick/` is a small redirect to `/bollard/`, the app's name since December 2026.

The words come from the showcase repos, so change them there and rebuild. The project pages never link to private sites.

Contact: hello@willtoforge.com

## Look

Stone and sandstone, with the mark written in Ogham: `᚛ᚃᚑᚏᚌᚓ᚜` (FORGE, upright, read bottom to top) and `᚛ᚃᚔᚂᚂᚈᚑᚃᚑᚏᚌᚓ᚜` (WILLTOFORGE). Fonts are self-hosted in `fonts/` (Instrument Serif, Sora, Noto Sans Ogham; SIL Open Font License), so the page makes no requests to other sites. Icons and the share image are in `img/`.
