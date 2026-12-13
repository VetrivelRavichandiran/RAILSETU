# 🔐 RAILSETU — Security Policy

**Security is a fundamental part of RAILSETU.**

RAILSETU is an open-source railway intelligence platform that integrates user authentication, application data, and external services. We recognize the importance of protecting user information, maintaining service integrity, and addressing security vulnerabilities responsibly.

We appreciate the security research community and welcome responsible vulnerability disclosures.

---

## 🛡️ Supported Versions

Security fixes are prioritized for the latest actively maintained version.

| Version | Security Support |
|:---|:---:|
| `main` | ✅ Supported |
| Older versions | ❌ Not actively supported |

Users are encouraged to run the latest available version.

---

## 🚨 Reporting a Security Vulnerability

**Please do not disclose security vulnerabilities through public GitHub issues, discussions, or pull requests.**

Public disclosure before a vulnerability is addressed could expose users and infrastructure to unnecessary risks.

We encourage responsible disclosure through GitHub's private vulnerability reporting mechanism.

### How to Report

1. Visit the [RAILSETU Security Advisories](https://github.com/VetrivelRavichandiran/RAILSETU/security/advisories) page.
2. Select **Report a vulnerability**, if private vulnerability reporting is enabled.
3. Provide a clear description of the issue and its potential impact.
4. Include reproduction steps and supporting technical evidence.

If private vulnerability reporting is unavailable, contact a repository maintainer through an appropriate private GitHub communication channel.

### Information to Include

Please provide as much of the following information as possible:

- Description of the vulnerability.
- Steps required to reproduce the issue.
- Affected components, endpoints, or versions.
- Potential security impact and attack scenario.
- Proof of concept, if available.
- Suggested mitigation or remediation.
- Relevant logs, screenshots, or technical evidence.

Please avoid including real passwords, API keys, access tokens, or other sensitive user information in your report.

---

## ⏱️ Vulnerability Response Process

We aim to handle responsible disclosures promptly and transparently.

| Stage | Target Timeline |
|:---|:---|
| Initial acknowledgment | Within 48 hours |
| Preliminary assessment | Within 5 business days |
| Remediation | Based on severity and complexity |
| Security disclosure | After an appropriate fix or mitigation is available |

These are response targets, not guaranteed resolution deadlines. Critical vulnerabilities will receive priority.

---

## 🔒 Security Practices

RAILSETU follows secure development principles across its application, backend services, database integrations, and external API connections.

The following are the security controls identified for the project.

### 1. Authentication & Authorization

- JWT-based authentication.
- Password hashing using bcrypt.
- Email verification for new accounts.
- Secure password reset token expiry.
- Role-based access control for passenger and administrator roles.
- Refresh-token and session management.

### 2. Data Protection

- Environment variables for sensitive configuration and API credentials.
- No intentional storage of secrets in source code.
- SQLAlchemy ORM-based database interactions.
- Input validation using Pydantic models.
- Configured Cross-Origin Resource Sharing (CORS).
- Protection of sensitive information in application logs.

### 3. API & Infrastructure Security

- HTTPS for production communication.
- Request validation across API endpoints.
- Controlled error responses to avoid exposing internal implementation details.
- Secure production configuration.
- Protection against common injection and unauthorized access risks.
- Appropriate security headers and rate limiting where configured.

### 4. External Integrations

RAILSETU integrates with external railway data services and AI providers.

Our security approach includes:

- Separate configuration for external API credentials.
- Environment-based API key management.
- Provider fallback and failure-handling mechanisms.
- Controlled external API communication.
- Careful handling of user-provided queries and application data.

Sensitive information should not be transmitted to external services unnecessarily.

### 5. Code Quality & Testing

The project uses modern development tools and validation practices, including:

- TypeScript for frontend type safety.
- Pydantic for backend data validation.
- Automated application testing.
- ESLint for frontend code quality.
- Ruff and Black for Python code quality and formatting.

---

## 🚫 Security Restrictions

The following practices are prohibited in the RAILSETU development environment:

- Committing API keys, passwords, tokens, or private credentials.
- Exposing environment configuration files containing secrets.
- Disabling authentication or authorization checks in production.
- Logging passwords, access tokens, or sensitive personal information.
- Exposing internal stack traces or confidential implementation details to users.
- Using production credentials in public examples or demonstrations.
- Introducing intentionally vulnerable dependencies or code.

Contributors should review their changes for security implications before submitting pull requests.

---

## 🔄 Security Updates & Disclosure

Security-related updates and important vulnerability announcements may be published through:

- [GitHub Security Advisories](https://github.com/VetrivelRavichandiran/RAILSETU/security/advisories)
- GitHub release announcements.
- Project changelog and release documentation.

Users are encouraged to monitor the repository for important security updates.

---

## 📋 Security Standards & References

RAILSETU uses established security guidance as a reference for secure application development:

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/)
- [Python Security Documentation](https://docs.python.org/3/library/security_warnings.html)
- [Node.js Security Best Practices](https://nodejs.org/en/learn/getting-started/security-best-practices)
- [GitHub Security Advisories](https://docs.github.com/en/code-security/security-advisories)

These references guide development practices and do not constitute a claim of formal security certification or compliance.

---

## 🙏 Security Acknowledgments

We sincerely appreciate security researchers, developers, and responsible contributors who help identify potential vulnerabilities.

Responsible disclosure helps us strengthen RAILSETU and build a safer, more reliable platform for its users.

**Thank you for helping keep RAILSETU secure.**

---

<sub>Maintained by the RAILSETU development team.</sub>

<sub>Last updated: December 2026</sub>
