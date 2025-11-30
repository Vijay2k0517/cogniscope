# CogniScope Contributing Guide

Thank you for your interest in contributing to CogniScope!

## Getting Started

1. Fork the repository
2. Clone your fork
3. Create a feature branch
4. Make your changes
5. Submit a pull request

## Development Setup

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Frontend
cd frontend
npm install

# Run tests
pytest  # Backend
npm test  # Frontend
```

## Code Style

- **Python**: Follow PEP 8, use Black formatter
- **TypeScript**: Follow Airbnb style guide, use ESLint
- **Commits**: Use conventional commit messages

## Testing

```bash
# Backend tests
pytest tests/ -v --cov=app

# Frontend tests
npm test -- --coverage

# E2E tests
npm run test:e2e
```

## Pull Request Process

1. Update documentation
2. Add tests for new features
3. Ensure all tests pass
4. Update CHANGELOG.md
5. Request review from maintainers

## Code of Conduct

Be respectful, inclusive, and professional.

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
