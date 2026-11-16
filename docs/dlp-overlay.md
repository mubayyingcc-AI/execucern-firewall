# Optional DLP overlay

`execucern.dlp.DLPScanner` is an optional, heuristic content-inspection layer for tool-call arguments. It does not change the core `Firewall` contract and should be placed before outbound or sensitive tools when a caller wants an additional data-loss check.

```python
from execucern.dlp import DLPScanner

scanner = DLPScanner(
    patterns=[r"(?i)internal-[a-z0-9]{12}"],
    entropy_threshold=4.2,
    min_entropy_length=20,
)
findings = scanner.scan(arguments)
if findings:
    raise PermissionError("BLOCK: DLP_FINDING")
```

Custom patterns are Python regular expressions and are evaluated against every string in nested dictionaries and lists. Findings include a JSON-like path, the reason (`custom_regex` or `high_entropy`), a redacted sample, and an entropy score where applicable.

Entropy analysis uses Shannon entropy in bits per character and only evaluates compact token-shaped strings with mixed character classes. This reduces obvious prose and URL false positives, but it still has false positives and false negatives. It is not a provider-aware secret verifier, a semantic classifier, or a complete DLP system. Tune the threshold and minimum length against synthetic fixtures before using it in a consequential workflow, and never log raw findings or payloads.
