# Security policy

This application binds only to loopback and rejects LAN/public bind addresses. It is not a public hosting server and has no multi-user authentication. Keep the operating-system account trusted; other local software may access the same records. Do not forward its port or deploy it to a public host. Speech is disabled: this candidate sends no text to an online speech service. Any future online adapter needs a separate authorization and privacy review.

No private reporting channel is currently advertised. The maintainer should configure GitHub private vulnerability reporting before accepting confidential reports. **Do not post credentials, personal databases, raw logs or private drafts in public issues.** For now, keep a local confidential report until the maintainer supplies a private channel.

Use the release audit script and inspect the staged diff. If a real secret ever enters Git, merely adding it to `.gitignore` is insufficient: revoke/rotate the credential, audit all refs/objects and coordinate any history cleanup. Do not rewrite an existing history without the maintainer's approval.

This v0.1.0 source preview is intended for local use; no security-support guarantee or hardened public-hosting claim is made.
