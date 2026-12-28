# Tuner website

Static Next.js site. Scores are read from `runs/hinglish-summary/SUMMARY.md` and
`docs/results.md` at build time; none are typed by hand.

Needs Node 22.18 or newer.

```bash
cd site
npm ci
npm run dev                      # local development
npm run build && npm start       # static export in out/, served on http://127.0.0.1:4173
npx playwright install chromium  # once
npm test                         # build, then browser and data tests
```

Set the site address with `SITE_URL`, or change the fallback in `site.config.ts`.

## Privacy

`npm run privacy` checks staged files. To run it on every commit, add two local hooks:

```bash
printf '#!/bin/sh\n[ -f site/scripts/privacy-check.ts ] || exit 0\nexec node site/scripts/privacy-check.ts\n' > ../.git/hooks/pre-commit
printf '#!/bin/sh\n[ -f site/scripts/privacy-check.ts ] || exit 0\nexec node site/scripts/privacy-check.ts --message "$1"\n' > ../.git/hooks/commit-msg
chmod +x ../.git/hooks/pre-commit ../.git/hooks/commit-msg
```

The rupee examples on the home page are in `content/wrong-amounts.json`. They come from the
private result cache, so CI can't re-check them. Run `npm run verify-amounts` on the
machine that has it.
