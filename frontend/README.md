# Document mock-test frontend

The app opens the upload workflow directly. Extraction review, the timed test runner, results, and the recent-tests switcher use the focused API at `/api/v1`.

Run `npm ci` and `npm run dev`. If the API runs elsewhere, set `VITE_BACKEND_ORIGIN` for the development proxy. `VITE_API_BASE_URL` defaults to `/api/v1`.

Verify with `npm run typecheck`, `npm test -- --run`, and `npm run build`. See the [root README](../README.md) for the full stack.
