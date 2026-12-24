<!-- YOR REDLINE / README COVER V1 -->
<div align="center">

<picture><source media="(max-width: 600px)" srcset="docs/yor-redline-cover-mobile.svg"/><img src="docs/yor-redline-cover.svg" width="100%" alt="Portfolio-Ayush-Roy | YOR REDLINE"/></picture>

<sub><strong>YOR / PROJECT DOSSIER</strong> · <a href="https://github.com/yorayriniwnl">GitHub</a> · <a href="https://yorayriniwnl.in">Portfolio</a></sub>

</div>
<!-- END YOR REDLINE -->

# YOR — Ayush Roy Portfolio

An editorial engineering portfolio for Ayush Roy, balancing cinematic presentation with source-backed project evidence and an intentionally separate experimental Lab.

The portfolio deployment is served from `https://yorayriniwnl.in`. The six recruiter-facing project routes live inside that existing site under `/projects`; `NEXT_PUBLIC_SITE_URL` keeps generated metadata and sitemap URLs aligned with the custom domain.

<!-- YOR REDLINE / EXPERIENCE V2 -->

<a id="system-map"></a>
## System map

<div align="center"><picture><source media="(max-width: 600px)" srcset="docs/yor-redline-system-mobile.svg"/><img src="docs/yor-redline-system.svg" width="100%" alt="Portfolio product universe: Prepare content to Build interfaces to Present case studies to Validate experience"/></picture></div>

| Project signal | Documented scope |
| :--- | :--- |
| **Current maturity** | LIVE PORTFOLIO SOURCE |
| **Technical focus** | Next.js portfolio, React Three Fiber experience, project case studies, and validation tools. |
| **Evidence boundary** | Individual project readiness remains governed by evidence-backed case studies, not homepage visuals. |

**Navigate:** [Stack](#stack) · [Run](#run) · [Content and evidence](#content-and-evidence) · [Evidence policy](#evidence-policy)

<!-- END YOR REDLINE / EXPERIENCE V2 -->

## Stack

- Next.js 16.4.2 / React 19.2.8
- TypeScript
- React Three Fiber 9.7.0
- Three.js 0.185.1
- CSS modules, design tokens, and semantic HTML

## Design and interaction architecture

The signature homepage lives in `src/components/Home.tsx` and remains server rendered. `YorArtifact.tsx` is an isolated, accessible interactive SVG sculpture with pointer response, three keyboard-operable modes, a pause control, reduced-motion support and IntersectionObserver-based visibility throttling. The instrument requires no WebGL and leaves the project links and résumé immediately accessible.

`src/styles/tokens.css` defines midnight surfaces, a mineral-glass highlight, aged-champagne typography accents and common motion timings. `home.css` art-directs the signature homepage; `signature.css` carries the same identity into the projects index, case studies, résumé, Lab, loading and recovery states. Source artwork is shown at its authored ratio rather than cropped for convenience. Project facts still originate exclusively from the canonical six-case-study registry. The Lab retains its separately documented Three.js scene and fallbacks.

## Run

```bash
npm ci
npm run validate:content
npm run dev
```

For canonical metadata and sitemap generation, set `NEXT_PUBLIC_SITE_URL=https://yorayriniwnl.in` in deployment. Development falls back to `http://localhost:3000`; a non-Vercel production build requires an explicit origin.

Useful checks:

```bash
npm run lint
npm run typecheck
npm run validate
npm run build
npm run validate:full
```

GitHub Actions runs dependency auditing, tests, lint, content, asset, typecheck, production-build, and browser-QA checks on pushes and pull requests (`.github/workflows/ci.yml`) with a non-production placeholder origin. It retains the browser report and screenshots as a workflow artifact. Set `NEXT_PUBLIC_SITE_URL=https://yorayriniwnl.in` in the deployment environment.

`npm run qa:browser` requires a production build and Chrome, Chromium, or Edge; set `CHROMIUM_PATH` if the browser is not in a standard installation path. It checks eight recruiter routes at eleven viewport sizes (including 375 × 667), source/live resolvers, legacy redirects, accessibility, navigation, reduced motion, graphics fallback, and the custom cursor. Reports and screenshots are written to `artifacts/browser-qa/`.

The root layout owns one persistent machine scene for the project index and canonical case studies. The scene loads after browser idle time; reduced motion and graphics failures preserve static artwork and server-rendered content. The homepage and résumé never mount WebGL. The homepage sculpture is a lightweight SVG interaction, and the separate Lab scene remains an opt-in or lazy GPU experience. The Lab hosts the separate interactive 3D studio, which loads only as it approaches the viewport. The optional desktop cursor retains the native pointer on touch devices, text controls, reduced motion, or image-loading failure.

The Lab's After Hours scene is a real 3D masked operator, husky, and night study built as three local GLB assets. Drag or use arrow keys to orbit; scroll, pinch, or use plus/minus to zoom. Reset, lighting, animation pause and fullscreen controls sit outside the canvas. Scene clicks never open projects; the engineering-work link is separate. Rendering stops offscreen, in hidden tabs and when paused while retaining the loaded scene. Reduced motion shows the supplied reference artwork with an explicit Load 3D option; WebGL or loading failure keeps an explained image fallback.

The models can be rebuilt using Blender's background mode with `scripts/build-operator-model.py` and `scripts/build-night-study.py`. Their individual 2.5 MB budgets allow actual character, fur and furniture geometry; all other assets retain a 1 MB limit and the site retains its 8 MB total budget. Browser QA exercises mouse/touch rotation, wheel/pinch zoom, reset, inert clicks, fullscreen, pause/resume, viewport visibility and fallback behavior.

[`models/yor-operator`](models/yor-operator/README.md) holds a newer, standing version of the operator: a fully rigged Blender character with its own web `.glb` and build scripts. The site does not load it yet.

Routes:

- `/` : server-rendered signature experience with a contained interactive SVG island, three verified project highlights, engineering disciplines, about, and contact
- `/lab` : the interactive 3D studio plus explicitly experimental game-room and media concepts, separated from the recruiter path
- `/resume` : résumé and professional profile
- `/projects` : recruiter-facing index containing only the six CV projects
- `/projects/[slug]` : canonical engineering case study
- `/projects/[slug]/live` : verified deployment resolver, or an honest unavailable state
- `/projects/[slug]/source` : stable source-repository resolver
- `/work/[slug]` : legacy compatibility route; CV project slugs permanently redirect to `/projects/[slug]`

Canonical CV project URLs:

- `/projects/portfolio`
- `/projects/helios`
- `/projects/zenith`
- `/projects/ai-vs-real`
- `/projects/talks`
- `/projects/candidatex`

The portfolio, the bounded Helios frontend demo, Zenith, the bounded AI detector inference demo, and CandidateX have verified public live mappings. Yor Talks intentionally remains unavailable because its current full-stack runtime still needs long-lived Socket.IO infrastructure, database/Redis providers, secrets, and hosted acceptance checks.

Current public surfaces:

- Portfolio: `https://yorayriniwnl.in` — this repository's Next.js deployment and permanent public origin.
- Helios: `https://yor-helios-demo.vercel.app` — the repository's frontend demo only; the FastAPI/WebSocket backend is not hosted here.
- Zenith: `https://zenith-xi-snowy.vercel.app` — the existing reachable project deployment.
- AI vs. Real: `https://yor-ai-vs-real-detector.vercel.app` — the repository's Flask inference demo with checked-in model artifacts.
- Yor Talks: no live URL exposed; the source resolver remains available.
- CandidateX: `https://candidatex-smoky.vercel.app` — the public CandidateX application entry point; source resolves to `https://github.com/yorayriniwnl/CandidateX`.

Experimental game-room and media concepts live under `/lab` and are labelled as concepts rather than completed products. The primary homepage keeps those experiments behind a deliberate secondary path.

## Content and evidence

The four original project records in `src/content/projects.ts`, the canonical portfolio record in `src/content/portfolio-project.ts`, and CandidateX in `src/content/candidatex.ts` form the six-project public registry in `src/content/project-registry.ts`. Quantitative claims that need an evidence record live in `src/content/claims.ts`, where each item records its method, date, and evidence URL. Case studies render those claims beside the relevant boundary instead of repeating unsupported badges. External repositories remain the source of truth; this site does not claim a public deployment when one has not been verified. Project evidence and engineering claims remain independently scoped and sourced.

The Yor Talks case study also includes a keyboard-operable path explorer. Each boundary exposes its responsibility, failure mode, design decision, test surface, source location, and repository evidence link.

Case studies also show the strongest code-authored visuals from their public repositories: architecture diagrams, dashboard states, alert flows, mobile evidence, and model pipelines. Each image is copied locally, tied to a pinned source commit, captioned as visual explanation, and linked back to the exact GitHub asset. The portfolio does not copy ambiguous stock photos or raw dataset images.

The homepage keeps the recruiter path clear while making experimental work discoverable through the dedicated Lab.

### Release verification and dependency boundaries

Pull requests are validated with tests, lint, content and asset checks, TypeScript, a production Next.js build and a Chromium browser audit. The latter checks heading integrity, 11 responsive viewports across eight primary routes, link resolver behavior, keyboard and touch navigation, screenshot captures, reduced-motion fallbacks and 3D scene cleanup. It is not a substitute for real-user Core Web Vitals or independently calibrated Lighthouse scores. The Lab is graphics-heavy and has a separate interaction stress scenario; interpret its cumulative scripted layout-shift readings separately from initial navigation measurements.

Security audits remain release gates. The modern ESLint TypeScript parser's vulnerable `minimatch@10.2.6` path is overridden narrowly to patched `11.0.1`. A documented, exact-version development-only exception exists for `minimatch@3.1.5` because the 10.x-specific globparts amplifier described in GHSA-g3hv-75wg-m249 does not exist in the v3 source, and forcibly upgrading the legacy callable API would break pinned tooling. Other advisories remain fail-closed. Production dependencies must continue to pass `npm audit --omit=dev --audit-level=high`.


Every route shares one palette defined in `src/styles/tokens.css` (midnight surfaces, warm paper text, mineral-glass signal and a restrained champagne editorial accent); WebGL scenes read the same signal color from `src/experience/palette.ts`. Figures mirrored from other repositories keep their original colors so they match their pinned source.

## Evidence policy

Cinematic artwork introduces each project. Repository-grounded outcomes retain explicit evidence scopes and limitations.
