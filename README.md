# veyra-channel-data

The channel data that [Veyra](https://github.com/zw8rdzmzv6-ctrl/veyra), a Mac and iPad IPTV
player, reads to match channels to TV guides. Veyra downloads it at most once a day and
uses its own built-in copy until a download passes its checks.

## Files

| File | What it holds |
| --- | --- |
| `manifest.json` | The format (`schema`), the version (the day it was built, `yyyymmdd`) and each file's size and SHA-256. |
| `guides.json` | The built-in public TV guides Veyra can add to a provider's guide list, in their default order, with the country each was made for and when Veyra turns it on by itself. |
| `names.json` | Channel names and alternative names for the US, the UK, Canada, Australia, Ireland and New Zealand, used to match a provider's channel to a guide entry. |
| `logos.json` | Where each channel logo lives in two GitHub logo collections, at a pinned commit: folder, file name, country, and call signs for local stations. File names only: no images are copied here. |
| `lineups.json` | A city's cable channel numbers as a template for Veyra's Lineup: each number with a plain name and what finds the channel (iptv-org ids, call signs, other names, language). Two fields are for the Android TV app only: `key`, a permanent name for the slot, and `more`, other names for its channel. For now one lineup: Spectrum Los Angeles. |

Two more files are used only to build these, and Veyra never downloads them:

- `scripts/names-extra.json`: channel names iptv-org lacks, edited by hand. `rebuild.py` adds them to
  `names.json`.
- `scripts/lineup-keys.json`: every permanent `key` ever given to a lineup's slot and the station it
  stands for. `build-lineup.py` keeps it. Never remove or reuse a key: the Android app stores its
  owner's changes to the Lineup under them.

Nothing here is about any provider or person: no provider addresses, logins or channel lists.

## Changing it

1. Edit `guides.json` or `scripts/names-extra.json` by hand, refresh the names from iptv-org (step 2), move the logo
   collections to newer commits with `python3 -I scripts/build-logos.py` (it prints the commits used),
   or rebuild a lineup with `python3 -I scripts/build-lineup.py` (see the script for its input).
2. Run `python3 -I scripts/rebuild.py` (add `--channels <path to channels.csv>` to rebuild
   `names.json` from a downloaded copy of iptv-org's `data/channels.csv`).
   It adds `scripts/names-extra.json` to `names.json`, checks `guides.json` and writes `manifest.json` with today's version.
   After a change to the names, build the lineup again and then run `rebuild.py` once more: the
   lineup's ids and `more` names come from `names.json`.
3. Commit and push. Every copy of Veyra picks the change up within a day.

A copy of Veyra built before a change keeps working: a manifest with a newer `schema` is ignored,
and a download that fails its checks falls back to the built-in copy.

## Where it comes from (attribution)

- **Channel names:** [iptv-org/database](https://github.com/iptv-org/database), `data/channels.csv`,
  released under [CC0-1.0](https://creativecommons.org/publicdomain/zero/1.0/) (public domain
  dedication). No attribution is required; it is given anyway, with thanks. A few names it lacks
  are added by hand from `scripts/names-extra.json`.
- **Guide addresses:** the guides themselves are published by their own projects and are not copied
  here, only their public addresses:
  - [EPGShare01](https://epgshare01.online) (United States, US local stations, US sports,
    United Kingdom, Canada);
  - [i.mjh.nz](https://github.com/matthuisman/i.mjh.nz) by Matt Huisman (Pluto TV, Samsung TV Plus,
    Plex);
  - EPGenius, from [ferteque/Curated-M3U-Repository](https://github.com/ferteque/Curated-M3U-Repository),
    a guide made for one service's channel names; Veyra uses it only for a provider whose channel
    names it lists.

- **Lineup numbers:** channel numbers, call signs and channel names (facts) of Spectrum's
  Brentwood / Eagle Rock / West LA lineup as a public channel listing (TV Passport) showed it on
  2026-12-18, checked against Spectrum's own channel sheet for the same area (August 2023). No
  listing text or layout is copied.
- **Channel logos:** only the locations of files in two collections are listed; the images stay
  in those repositories and Veyra downloads each one from there when it is needed:
  - [tv-logo/tv-logos](https://github.com/tv-logo/tv-logos);
  - [K-yzu/Logos](https://github.com/K-yzu/Logos).

  Both collections are offered for personal use; the logos are the trademarks of their owners.
  Veyra uses them for its owner's personal viewing only.

## License

The files here (lists of names, addresses and file locations, not the logos themselves) are released under [CC0-1.0](https://creativecommons.org/publicdomain/zero/1.0/).
