# Contributing to RAILSETU

Thank you for your interest in contributing to **RAILSETU** — Connecting Journeys. Predicting Tomorrow. 🚆

This document provides guidelines and instructions for contributing to the project. Whether you're fixing bugs, adding features, improving documentation, or reporting issues, your contributions are welcome!

## 🌟 How to Contribute

### Reporting Bugs

Before creating a bug report, please:

1. **Search existing issues** to avoid duplicates
2. **Check the [FAQ](docs/FAQ.md)** for common problems
3. **Reproduce the issue** with the latest code

When filing a bug report, please include:

- A clear and descriptive title
- Steps to reproduce the issue
- Expected vs. actual behavior
- Environment details (OS, Python/Node version, browser)
- Screenshots or logs if applicable
- The issue template provided by GitHub

### Suggesting Enhancements

We welcome feature suggestions! When proposing an enhancement:

1. Search existing issues/PRs for similar requests
2. Provide a clear description of the feature
3. Explain the use case and why it's needed
4. Include examples or mockups if possible

### Pull Requests

1. **Fork** the repository
2. **Create a branch** from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   # or
   git checkout -b fix/issue-description
   ```
3. **Make your changes** following the project's coding standards
4. **Write/update tests** for new functionality
5. **Update documentation** as needed
6. **Commit** with clear, descriptive messages
7. **Push** to your fork and submit a Pull Request

### Pull Request Guidelines

- Fill out the PR template completely
- Reference any related issues (`Closes #123`, `Fixes #456`)
- Keep PRs focused and small when possible
- Ensure all tests pass before requesting review
- Add screenshots for UI changes

## 🧪 Development Setup

### Prerequisites

- Python 3.12+
- Node.js 20+
- SQLite (dev) or PostgreSQL (prod)

### Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your configuration
uvicorn app.main:app --reload
```

### Frontend Setup

```bash
cd frontend
npm install
cp .env.local.example .env.local  # if applicable
npm run dev
```

## 📝 Coding Standards

### Backend (Python/FastAPI)

- Follow [PEP 8](https://peps.python.org/pep-0008/) style guidelines
- Use type hints for all function signatures
- Write docstrings for public functions and classes
- Keep functions focused and under 50 lines where possible
- Use `pytest` for testing; aim for high coverage

### Frontend (TypeScript/Next.js)

- Use TypeScript for all new code
- Follow the existing component patterns
- Use Tailwind CSS classes for styling
- Keep components small and reusable
- Use functional components with hooks

### Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add train delay prediction endpoint
fix: correct PNR status parsing for special trains
docs: update API documentation
test: add unit tests for authentication
refactor: simplify database connection pooling
chore: update dependencies
```

## 🧹 Running Tests

### Backend

```bash
cd backend
pytest
pytest --cov=app  # with coverage
pytest -v         # verbose output
```

### Frontend

```bash
cd frontend
npm run lint
npm run type-check
npm run build
```

## 🔒 Security

- **Never commit secrets, API keys, or credentials**
- Use environment variables for sensitive configuration
- Report security vulnerabilities privately (see [SECURITY.md](SECURITY.md))
- Follow the principle of least privilege

## 📚 Documentation

- Update the README.md for user-facing changes
- Add inline comments for complex logic
- Keep the [docs/](docs/) folder up to date
- Document new API endpoints in the OpenAPI spec

## 🤝 Code Review

- Be respectful and constructive in reviews
- Provide specific, actionable feedback
- Explain the reasoning behind your suggestions
- Welcome feedback on your own contributions

## 🎯 Areas Needing Help

Check the [Feature Roadmap](README.md#-feature-roadmap) and open [issues](../../issues) for areas where help is needed. Common needs include:

- Additional test coverage
- Documentation improvements
- UI/UX enhancements
- Performance optimizations
- New integration providers

## 💬 Getting Help

- Open a [discussion](../../discussions) for questions
- Check existing [issues](../../issues)
- Review the [documentation](docs/)

## 📜 License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).

---

Thank you for helping make RAILSETU better for millions of railway travelers! 🙏
