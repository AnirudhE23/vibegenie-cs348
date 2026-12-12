# AI Usage

## Tools used and tasks they assisted with

- **Cursor with Claude Fable 5.2** assisted with the Stage 3 implementation plan and code audits, including the order of the database, application, and deployment work.
- **OpenAI Codex with gpt 6.2 sol** assisted with the React and FastAPI implementation, SQL parameter binding, the index migration, transactional Spotify imports, regression tests, and project documentation.
- **Impeccable**, used through Codex, helped refine the layout, responsive behavior, and keyboard focus of the landing page and library screens.
- **Playwright MCP**, used through Codex, automated browser checks on the local and Cloud Run versions. These included the demo library, report filters, recommendations, CSV export, and error states.

## How I verified or changed the output

I chose to keep Spotify's own sign-in screen. I directed the app to send users from the landing page to Spotify for consent and back to My Library. I tested that flow with my existing account on Cloud Run and personally checked the live pages and navigation after deployment.

I kept deployment and account configuration under my control. I configured the Cloud Run secrets and Spotify callback, and I chose when and what to commit, push, and deploy after each phase after verifying independently. I directed tests to use disposable fixtures so the automated checks would leave my library and the shared demo library intact.

Codex ran the automated checks. The 26-test API suite used disposable Neon fixtures to exercise SQL input handling, library operations, import rollback, and concurrent writes. Playwright helped the agent to catch flaws and check report rows and averages against the returned data and compare the exported CSV track order with the recommendation results. The automated cloud checks covered the public demo. Local tests used simulated Spotify responses for authenticated import and playlist operations. 