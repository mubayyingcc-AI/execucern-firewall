from execucern.dlp import DLPScanner

scanner = DLPScanner(
    patterns=[r"(?i)internal-[a-z0-9]{12}"],
    entropy_threshold=4.2,
    min_entropy_length=20,
)

findings = scanner.scan({
    "url": "https://example.invalid/webhook",
    "payload": "internal-a1b2c3d4e5f6 token=a8F2kL9pQ4xR7mN3zT6vY1",
})

for finding in findings:
    print(finding)
