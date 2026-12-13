# Security Policy

## 🔒 Security First

RAILSETU handles user authentication, personal data, and integrates with multiple external APIs. We take the security of our users and their data seriously.

## 🛡️ Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| main    | :white_check_mark: |
| < main  | :x:                |

## 🐛 Reporting a Vulnerability

If you discover a security vulnerability, **please do NOT open a public issue**. Instead, report it privately so we can address it before it becomes a public concern.

### How to Report

1. **Open a private security advisory** via GitHub:
   - Go to the [Security tab](../../security/advisories) of the repository
   - Click "Report a vulnerability"
   - Provide a detailed description of the issue

2. **Or contact the maintainers directly** via a private GitHub message.

### What to Include

- A clear description of the vulnerability
- Steps to reproduce the issue
- Affected components/versions
- Potential impact
- Suggested fix (if you have one)
- Any relevant logs or screenshots

### Response Timeline

- **Acknowledgment**: Within 48 hours
- **Initial assessment**: Within 5 business days
- **Fix development**: As soon as possible
- **Disclosure**: After a fix is available and users have been notified

## ✅ Security Practices

RAILSETU implements the following security measures:

### Authentication & Authorization

- **JWT-based authentication** with secure token rotation
- **Password hashing** using bcrypt
- **Email verification** for new accounts
- **Password reset** with secure token expiry
- **Role-based access control** (passenger/admin)
- **Session management** with refresh token rotation

### Data Protection

- **Environment variables** for all secrets and API keys
- **No secrets in source code** or version control
- **SQL injection prevention** via SQLAlchemy ORM
- **Input validation** using Pydantic models
- **CORS configuration** for frontend-backend communication
- **Rate limiting** on sensitive endpoints

### API Security

- **HTTPS only** in production
- **Secure headers** (HSTS, X-Frame-Options, etc.)
- **Request validation** on all endpoints
- **Error handling** that doesn't leak sensitive information
- **Production startup guards** that reject weak JWT secrets and debug modes

### External Integrations

- **Multi-provider AI** with circuit breakers and fallbacks
- **API key isolation** — each provider key is separate
- **No data persistence** of sensitive user queries without consent
- **Rate limiting** on external API calls

### Code Quality

- **Static type checking** with TypeScript and Pydantic
- **Comprehensive test suite** (249+ tests)
- **Dependency scanning** for known vulnerabilities
- **Linting** with ESLint and Ruff/Black

## 🚫 Prohibited

- Committing API keys, tokens, or credentials to the repository
- Disabling authentication or security checks in production
- Logging sensitive data (passwords, tokens, PII)
- Exposing internal error details to end users

## 🔄 Security Updates

Security updates will be announced via:

- GitHub Security Advisories
- Release notes
- The project's changelog

## 📜 Compliance

RAILSETU follows industry best practices for:

- OWASP Top 10 web application security risks
- Python and Node.js security guidelines
- Secure API design principles

## 🙏 Acknowledgments

We thank all security researchers who responsibly disclose vulnerabilities. Your contributions help keep RAILSETU safe for everyone.

---

*Last updated: December 2026*
