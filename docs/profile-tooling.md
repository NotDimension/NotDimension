# Profile tooling

This repository includes a small set of standard library Python tools that maintain the profile artwork without a hosted application.

## Local asset validation

`scripts/check_profile.py` checks Markdown and HTML image references, resolves repository-local and matching raw GitHub URLs, rejects path traversal, parses SVG documents and validates embedded base64 image data. It does not verify external URLs, browser rendering or the visual quality of an SVG.

Run with Python 3.10 or newer:

```bash
python scripts/check_profile.py
python -m unittest discover -s tests -v
```

To check another local README at a repository root:

```bash
python scripts/check_profile.py --root /path/to/repo --repository owner/repo --branch main
```

## Contribution dashboard

The refresh script requests the public 365 day contribution calendar, validates its dates and counts, calculates total and streak statistics, and renders matching light and dark SVG heatmaps. Incomplete data is rejected rather than filling absent dates with fabricated zero counts. The previous dashboard is retained on failure. The initial snapshot remains labelled until a successful refresh.

## Discord avatars

The avatar refresh script requests public images using the configured user IDs, checks the response size and image signature, embeds the image into a local SVG and keeps the last cached image or placeholder when requests fail.

## Automation

The validation workflow runs the unit tests and checks README image references. The refresh workflow runs on a schedule, on relevant script changes and by manual dispatch. It updates only the dashboard, cached avatars and their README references. The workflow uses repository-scoped write permissions to commit generated assets.

## Licence

The original Python code in `scripts/` and `tests/` is available under the [MIT licence](../LICENSE-TOOLS). Artwork, avatars, branding, personal information and other third-party material are excluded. Review the configured account names and user IDs before adapting the tools for another profile.


## Portfolio theme synchronisation

The public main portfolio stylesheet at `NotDimension/NotDimension.github.io/src/index.css` is the colour source for this profile. The refresh workflow checks it every hour, and also runs after changes to the synchronisation script. Native GitHub page colours remain controlled by GitHub.

The synchroniser reads the light and dark theme tokens, converts supported CSS colour values to hex, updates tagged SVG colour attributes, adjusts social badge and streak image colours, and refreshes the contribution heatmap palette. All project card accents, legacy diagram highlights and icons now follow the same palette; embedded avatar data is preserved. Diagram categories use related shades of the same accent. Light-mode overrides in the portfolio stylesheet are respected. The managed palette is recorded in `assets/portfolio-theme.json` and the workflow publishes SVGs using immutable commit-specific URLs. When generated assets change, it creates an asset commit, pins the README to that commit, validates the references and pushes both commits together. This avoids stale branch-based image caches while preserving historic image links.

To preview a theme locally, run `python scripts/sync_portfolio_theme.py --css /path/to/index.css`. The command updates profile assets in the current checkout. Unsupported or invalid theme declarations abort before changing the theme assets. No private token or write access to the portfolio repository is required.
