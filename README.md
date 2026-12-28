# BidyutAtlas

A near-live map of Bangladesh's electricity system: supply by source, imports, solar, estimated running cost and simulated line flows.

## Put it online

1. Create a new **public** repository on GitHub, with `main` as its default branch.
2. Upload everything in this folder, including the hidden `.github` folder. With Git:

       git init -b main
       git add .
       git commit -m "BidyutAtlas"
       git remote add origin https://github.com/NoveraNasa/bidyutatlas.git
       git push -u origin main

3. In the repository, open **Settings > Pages** and set **Source** to **GitHub Actions**.
4. Open **Actions > Update and publish > Run workflow**.

The site appears at `https://NoveraNasa.github.io/bidyutatlas/`.

## Check the first run

Open the "Collect readings" step. `newest reading ... changed` means the collector works.
A warning that Power Grid Bangladesh could not be read means its site refused or missed GitHub's servers. The page then keeps the last good readings. If this happens every time, run `python3 scripts/update.py` on a computer that can open the source site, then commit `data/history.csv` and `site/readings.json` to `main` (and delete the `data` branch if there is one).

## How it works

- `.github/workflows/update.yml` runs at 17 and 47 minutes past each hour. GitHub may start scheduled runs late.
- `scripts/update.py` reads the source table, rejects rows whose sources do not add up to the total, and adds the rest to the history. It needs only Python 3.
- New readings are committed by GitHub's bot to a separate `data` branch, so `main` holds only your own commits. The copies on `main` are the starting data.
- GitHub pauses scheduled jobs after 60 days without repository activity. If it does, re-enable the job in the Actions tab.
- `site/` is the whole website. An open page checks for new readings every five minutes.
- If the source is down, the last good readings stay up and the page says how old they are. The job fails, and GitHub notifies you, only after 12 hours without data.
- If the source changes its columns, the collector stops rather than guess.

To see it locally: `python3 -m http.server -d site`, then open http://localhost:8000. Tests: `python3 -m unittest discover -s tests`.

## What is measured and what is not

- Reported: supply by source, from Power Grid Bangladesh. It runs about two hours late.
- Estimated: the hours since the last report, marked on the page.
- Simulated: line flows, from a simplified DC power flow with assumed regional demand shares.
- Fixed: lines, plants and cost per source. These do not update by themselves.

## Sources

Power Grid Bangladesh PLC, Bangladesh Power Development Board, World Nuclear Association, Open-Meteo (CC BY 4.0), Natural Earth, geoBoundaries (CC BY 4.0).
Lines and most plants: © OpenStreetMap contributors, available under the Open Database License. Keep the credit on the map.

## License

Code: see `LICENSE`. Data keeps the licenses of its sources, listed above.
