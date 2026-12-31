# Security policy

This repository is a compact educational and portfolio API, not a hosted marketplace or a production-ready service.

- Use a fresh random `DJANGO_SECRET_KEY` per environment. Never commit secrets, local databases, sessions or user uploads.
- Debugging is off by default; allowed hosts must be explicitly configured for deployment.
- The API enforces authenticated role and ownership checks, validates input, limits duplicate proposals and protects accepted states with database constraints.
- Run the local tests and dependency audit before deployment. HTTPS, production database, shared throttling cache, monitoring, server configuration and an independent review remain necessary.
- Do not report secrets or personal data in public issues. If private vulnerability reporting is available, use it; otherwise ask the maintainer for a private reporting channel before sharing details.
