# Security Policy

## ⚠️ Important Security Warning

Q-Pix is a local AI agent that gives a language model the ability to:

- Run **any PowerShell command** on your Windows computer
- **Read and write any file** on your system
- Control your **mouse and keyboard**
- Take **screenshots** of your desktop
- Browse the web and fetch pages

Because of this, Q-Pix can be dangerous if not configured properly.

## Authentication

Authentication is **disabled by default** (`QPIX_REQUIRE_AUTH=0`).

### To enable authentication:

1. Create a `.env` file in the project root (do not commit it to GitHub).
2. Add the following lines:

```
QPIX_REQUIRE_AUTH=1
QPIX_USERNAME=your-username
QPIX_PASSWORD=your-strong-password
```

3. Restart the agent.

If `QPIX_REQUIRE_AUTH=1` and no password is set, a one-time password will be printed at startup.

## Network Safety

- Q-Pix runs on `http://127.0.0.1:5000` (localhost only) by default.
- **Do not** expose port `5000` to the internet or your local network unless you have authentication enabled and you understand the risks.
- This tool is designed for **local, single-user use** on a trusted machine.

## Safe Usage Tips

- Do not run Q-Pix on a work or company computer without permission.
- Do not give the agent access to folders containing passwords, private keys, or personal documents.
- Review the PowerShell scripts in the `scripts/` folder before running them.
- Keep Ollama and all dependencies updated.

## Reporting Security Issues

If you find a security issue, please contact me at:
**aadityashahofficial2060@gmail.com>

Do not open a public GitHub issue for security vulnerabilities.
