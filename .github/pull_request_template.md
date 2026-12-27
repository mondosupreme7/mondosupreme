## Summary

- What changed and why:

**Algorithm:** question the requirement, delete, simplify, speed up, automate.
- [ ] Questioned each requirement
- [ ] Deleted anything not needed
- [ ] Simplified what remains
- [ ] Sped up the cycle if it was slow
- [ ] Automated only what is left

## Approval

- [ ] Labelled `needs-director`, OR `tiny-self-merge`
- [ ] about 60 changed lines or fewer (including /cruises/), plus finished Strategy Tester study records. Excludes JS logic, stocks/trading/paper files and workflows.
- [ ] ops/bump_asset_version.py handles the sw.js CACHE and ?v= bumps for SHELL files; non-SHELL assets like stocks.css/stocks.js don't need a CACHE bump (check_asset_versions.py decides).
- [ ] Sent Director the PR link as soon as CI is green

## Phone checks

- [ ] WebKit iPhone 13, dark, 390px, plus a 320px check
- [ ] Before and after screenshots, each labelled with the viewport actually used (e.g. "WebKit iPhone 13, 390×664, dark")
- [ ] Dock: content may scroll under the opaque dock; last content and the Privacy link scroll fully clear (shared --dock-clear); no primary control needed on first load sits mostly under the dock.
- [ ] No mid-word breaks at 320px (`overflow-wrap` is a fallback only)
- [ ] Tap targets at least 44px, text at least 12px
- [ ] WCAG AA contrast in all 5 themes, and 3:1 for focus and selection states
- [ ] `prefers-reduced-motion` respected: any new animation sits under `@media (prefers-reduced-motion: no-preference)`
- [ ] Console checked for errors before taking screenshots

## Code rules

- [ ] Cache-version `?v=` bumped on every page that loads a changed CSS/JS file
- [ ] Used `python3 ops/bump_asset_version.py <asset> --exclude cruises/` to bump cache versions
- [ ] Ran `python3 ops/check_asset_versions.py`
- [ ] Checked any third-party API redirects against CSP connect-src in WebKit
- [ ] `/cruises/` left on its pinned versions
- [ ] No new `dvh`, `svh`, `lvh`, `visualViewport`, or scroll/resize listeners on content pages
- [ ] Toasts use `window.mondoToast`
- [ ] Titles and `aria-label`s kept, with full-word `aria-label`s on abbreviated buttons

## Safety

- [ ] No owner name or email on the site
- [ ] No secrets
- [ ] No `.github/workflows` changes without the owner's OK
- [ ] Trading changes are paper-only, backtested by Strategy Tester, and never loosen the swing gates
