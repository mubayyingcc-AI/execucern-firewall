# Execucern Live Demo plan

## Direction

Build a browser-only security console that makes the execution-boundary problem legible in one interaction. The interface uses a dark instrument-panel aesthetic, cyan trusted-state signals, red/orange intervention states, mono labels, and a streamed event timeline.

## Implementation

The demo is a dependency-free static site served by a small Node HTTP server. `public/index.html` owns the accessible structure, `public/styles.css` owns the responsive visual system, and `public/app.js` owns the local simulation. The simulation mirrors LangChain-style tool inputs but never imports LangChain, contacts external services, or invokes real side effects.

The policy model covers unknown-tool denial, approval escalation, exact-argument mismatch, replay denial, and a separate DLP overlay. The DLP controls expose a custom regex and entropy threshold; the UI marks these as heuristics. `public/manus-routes.json` declares the single route for the platform.
