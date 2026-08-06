# Contributing to Spotify Agent Skill (`spotify-control`)

Thank you for your interest in contributing to the **Spotify Agent Skill**! We welcome contributions from the community to improve platform compatibility, AI agent integrations, and API feature coverage.

---

## Code Standards

- **PEP 8 & PEP 484**: All Python code must strictly follow PEP 8 formatting guidelines and include PEP 484 type annotations for function signatures.
- **Language Rules**:
  - All source code, docstrings, inline comments, commit messages, and variable names must be written in **Technical English**.
  - Document all public functions with Google-style docstrings (`Args:`, `Returns:`).
- **Cross-Platform Compatibility**: Avoid introducing OS-specific assumptions without fallback mechanisms for Linux, macOS, and Windows.

---

## Development Workflow

1. **Fork the Repository**: Create a personal fork on GitHub.
2. **Clone your Fork**:
   ```bash
   git clone https://github.com/YOUR_USERNAME/spotify-control-skill.git
   cd spotify-control-skill
   ```
3. **Create a Feature Branch**:
   ```bash
   git checkout -b feature/amazing-new-feature
   ```
4. **Test Your Changes**: Verify Python syntax and linting:
   ```bash
   python -m py_compile scripts/play_spotify.py
   python -m py_compile scripts/spotify_api_helper.py
   ```
5. **Submit a Pull Request**: Push your branch to GitHub and open a PR against the `main` branch with a clear description of your changes.

---

## Reporting Issues

If you encounter a bug or have a feature request, please open an issue on our [GitHub Issue Tracker](https://github.com/fbetancourt-dev/spotify-control-skill/issues) using the provided issue templates.
