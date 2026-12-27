# Security Policy

## Local Key Storage & Privacy

- **Encrypted Vault**: API keys added via CLI or the Keys tab are encrypted locally at `~/.freellmrouter/vault.json` using PBKDF2-HMAC-SHA256, SHA256-CTR, and HMAC-SHA256 integrity verification.
- **Local-First**: FreeLLMRouter runs on `127.0.0.1` by default and never sends your API keys or chat history to any third-party analytics server.
- **Browser Storage**: Playground chat history is stored only in your browser's `localStorage`.

## Reporting a Vulnerability

If you discover a security vulnerability (for example, in the key vault, HTTP server, or auto-updater):

1. **Do not** open a public GitHub issue with exploit details or leaked keys.
2. Report it privately using GitHub's **Security Advisories** tab on `parjapatuishant-lgtm/freellmrouter` or contact `@parjapatuishant-lgtm`.
3. Include steps to reproduce and the affected file/component so we can patch it quickly.
