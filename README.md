# The Pan African Dating Show website

A small, fast, mobile first website for The Pan African Dating Show. It has five pages: Home, About, Episodes, Join the Show and Contact, plus a 404 page.

It is plain HTML, CSS and a little vanilla JavaScript. There is no framework and no build step, so the files in this folder are the site. It is served by GitHub Pages at https://subishop.github.io/pan-african-dating-show/ and every link is relative.

## Updating the episode list

Edit `data/episodes.json` (newest first: id, title, date, short, and optionally headline and line for the Watch hero), then run:

    python tools/build-episodes.py

This rewrites the episode cards in `index.html` (first 8) and `episodes/index.html` (all), using Python's standard library only. Commit the changed files.

## Forms

The newsletter, Join and Contact forms are not connected to a backend yet. They validate in the browser and then show a message saying the details were not sent. When a form endpoint exists, set `window.PDS_FORM_ENDPOINT` to its URL (for example in a small script tag before `js/site.js`) and the forms will POST their fields as JSON to it.

## Preview locally

    python -m http.server 8765
