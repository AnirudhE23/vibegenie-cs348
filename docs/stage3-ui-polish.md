# Stage 3 landing page and interface polish

## Phase 6

The React landing page restores the original “Find your next obsession” headline, neural-network illustration, and explanations of AI-powered recommendations and personalized discovery. “How it works” shows the three steps a listener can follow in the app. The green Spotify action opens the existing OAuth flow. “Try the demo library” opens the shared library and shows its pending state while loading.

The landing page and workspace use the same margins, dark palette, and indigo focus indicators. My Library and Library Report describe their primary tasks in the headings. The report groups its applied filters more compactly on mobile and gives both actions full-size touch targets. Recommendations names its generate action explicitly and uses the same focus and primary-button styles as the rest of the workspace.

## Recording cues

1. Open the public signed-out page. Show the headline, then briefly explain Connect, Analyze, and Discover.
2. Use **Try the demo library** for the public walkthrough. Show the saved-track table and Library Report, then open Recommendations and choose **Generate recommendations**.
3. Use **Connect with Spotify** to demonstrate the signed-in flow and import when showing an authenticated session. The OAuth screen appears on Spotify before returning to VibeGenie.

Playwright checked the landing page and all three workspace views at desktop and mobile widths, including keyboard focus, auth errors, the pending demo state, and recommendation results. The Stage 2 browser regression used an in-memory library for add, edit, remove, filters, and report statistics. Build and lint passed, and the API suite passed all 26 tests using disposable Neon fixtures. Live OAuth, import, and generation can be checked on Cloud Run once the Phase 6 commit is deployed.
