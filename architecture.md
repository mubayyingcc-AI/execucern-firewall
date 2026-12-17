# Execucern Website Architecture

## Design direction

### Design movement

**Instrumented editorial control plane**: a dark, high-contrast operator console that combines terse system labels with spacious product storytelling.

### Core principles

- **Authority before action**: every important interaction makes the boundary and its decision visible.
- **Evidence over theater**: live API responses and signed receipts are shown as evidence, while the browser simulation is labeled as simulation.
- **Progressive disclosure**: product value comes first; implementation detail appears in the console and trust sections.
- **Quiet urgency**: cyan marks trusted state, orange marks human review, and red marks a blocked boundary crossing.

### Color philosophy

Near-black surfaces create an instrument-panel field. Cyan is reserved for an active trusted boundary, orange for a pending human decision, and red for a denied crossing. Violet identifies heuristic or experimental overlays.

### Layout paradigm

A left-to-right reading path moves from product promise to live product cards, then into the interactive console and finally to partnership intake. The navigation is an anchor rail rather than a centered marketing grid.

### Signature elements

1. A thin cyan status rail showing whether the backend is online.
2. Signed receipt blocks rendered as monospace evidence cards.
3. Product and partnership cards that use numbered section labels like an operations brief.

### Interaction philosophy

Every server-backed action returns an explicit state: loaded, signed, verified, queued, or rejected. Forms show validation errors inline and never imply a submission succeeded before the backend responds.

### Animation

Use short fades and vertical lifts only for state changes. Avoid decorative motion during security decisions; the decision trace should remain stable and readable.

### Typography system

Manrope carries product narrative and headings. DM Mono carries identifiers, endpoint labels, decisions, signatures, and audit evidence.

### Brand essence

Execucern is the practical execution boundary for teams shipping AI agents that need observable, reviewable authority. Personality: exact, candid, protective.

### Brand voice

- “Put a hard stop before the side effect.”
- “A model can propose. The boundary decides.”

### Wordmark and mark

The existing boxed `E` mark remains the compact control-plane marker. Product sections use the brand wordmark in monospace to preserve the engineering-tool identity.

### Signature brand color

Signal cyan `#65e4d4` is the ownable trusted-state color.

## Runtime architecture

- `server.js` is the Node HTTP application and serves static assets plus JSON API routes.
- `GET /api/products` returns the server-owned product catalog.
- `GET /api/health` reports service and signing readiness.
- `POST /api/console/sign` creates a bounded HMAC receipt for an operator, authority, scope, and expiry.
- `POST /api/console/verify` verifies a receipt without exposing the signing key.
- `POST /api/partnerships/brief` validates and stores a partnership design brief, then signs its intake receipt.
- `data/store.json` is an optional atomic JSON persistence target selected by `DATA_DIR`; without a writable data directory the process uses a bounded in-memory fallback and reports that limitation in the health response.
- The browser code calls the API using relative URLs and keeps the hostile-call simulation local and side-effect free.

## Trust and deployment boundaries

The Railway container receives `PORT` and may receive `CONSOLE_SIGNING_SECRET` and `DATA_DIR` as deployment configuration. The signing secret is server-only. A configured secret enables stable verification across restarts; the generated fallback is intentionally marked ephemeral. Durable production partnership records require a mounted persistent data directory or a future managed database adapter.

The existing `/health.txt` response remains a minimal unauthenticated readiness check for Railway. The richer `/api/health` endpoint is informational and does not expose credentials or stored briefs.
