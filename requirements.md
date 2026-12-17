# Execucern Website Requirements

## Product direction

The website is the public product surface for Execucern: a live execution-boundary product, not only a static security demo. It must explain the product, expose real backend-backed product data, accept partnership design briefs, and provide a verifiable console-signing flow while preserving the browser-safe security simulation.

## Required capabilities

1. **Product navigation**: persistent navigation to Product, Console, Partnerships, and Trust sections with responsive behavior.
2. **Live product catalog**: the homepage loads product cards from `GET /api/products`; product data is served by the Node backend rather than duplicated in browser-only markup.
3. **Security console**: the existing hostile tool-call simulation remains browser-safe and must continue to make no external side effects.
4. **Console signing**: an operator can submit a bounded authority request to `POST /api/console/sign`; the backend returns a signed receipt bound to operator, authority, scope, and expiry. `POST /api/console/verify` verifies the receipt.
5. **Partnership designer**: a partner can submit a design brief to `POST /api/partnerships/brief`; the backend validates required fields, creates a review identifier, and returns a signed intake receipt.
6. **Backend health**: `GET /api/health` reports backend status and signing mode without exposing secrets.
7. **Validation and abuse limits**: JSON request bodies are size-limited; inputs are normalized and length-bounded; unsupported methods and unknown API routes fail closed.
8. **State handling**: product data is curated server-side. Partnership intake records use an atomic JSON store under `DATA_DIR` when configured; the service remains functional with process-local fallback when no writable data directory exists.
9. **Trust language**: the site must clearly distinguish live backend functionality from the browser simulation and must not claim complete security, compliance, or durable identity when those controls are not configured.

## Delivery constraints

- Keep the runtime dependency-free Node.js where practical.
- Preserve Korako-native terminology in architecture and authority-boundary documentation.
- Do not expose signing secrets to the browser.
- Add endpoint tests and retain the existing Python security test suite.
- Keep Railway health endpoint `/health.txt` unchanged.
