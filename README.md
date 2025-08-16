## LinkedIn Agent (Appwrite Edition)

Implements Phase 1 and 2 from `.github/prompts/plan.prompt.md` using Appwrite for auth, database, and functions, plus a minimal static frontend.

What’s included
- Appwrite Functions (Python): `functions/sync_profile`, `functions/generate_post`, `functions/publish_post`
- Static frontend: `frontend/` with login, generate, edit, and publish (stub)
- Setup script: `scripts/setup_appwrite.py` to create collections/attributes
- `.env.example` updated with Appwrite and Google Gemini variables

Quick start
- Configure LinkedIn OAuth provider in Appwrite Console (callback to your frontend URL)
- Fill Appwrite IDs and keys in `.env` (or in Function env vars) and `frontend/config.js`
- Create collections via Console or run `scripts/setup_appwrite.py`
- Deploy each function from its folder (Python runtime). Then set the function IDs in `frontend/config.js`.
- Open `frontend/index.html`, login, generate a post, edit, and publish (stubbed)

Notes
- `publish_post` currently only marks the document as posted. Integrate the LinkedIn API to actually post and record the URN.
- `generate_post` uses Google Gemini via LangChain if a GOOGLE_API_KEY is provided, otherwise returns a template.

Phase coverage
- Phase 1: Appwrite project setup, collections, auth via Appwrite, profile sync function, AI generate function
- Phase 2: Frontend auth state, generate/edit flow, and publish flow
