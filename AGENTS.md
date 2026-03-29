# Agent Guide for Tradier Algo Trading

Essential commands and style guidelines for agentic coding assistants.

## Project Overview

- **Language**: Python 3.10+
- **Package Manager**: Poetry
- **Project Structure**: `src/tradier/` (main package), `tests/` (tests), `config/`, `data/`, `logs/`
- **Entry Point**: `src/tradier/run_trader.py` (CLI)

## Build and Development Commands

### Dependency Management

```bash
poetry install                      # Install dependencies
poetry add <package>                # Add a dependency
poetry add --group dev <package>    # Add a dev dependency
```

### Running the Application

```bash
poetry run python src/tradier/run_trader.py config
poetry run python src/tradier/run_trader.py backtest --strategy rsi --symbol SPY --days 30
poetry run python src/tradier/run_trader.py paper --strategy combined --symbol SPY
poetry run python src/tradier/run_trader.py paper --strategy combined --symbol SPY --continuous --interval-seconds 300
poetry run python src/tradier/run_trader.py live --strategy combined --symbol SPY --continuous
poetry run python src/tradier/run_trader.py status
```

### Testing

```bash
poetry run pytest                              # Run all tests
poetry run pytest tests/test_file.py           # Run specific file
poetry run pytest tests/test_file.py::test_fn  # Run single test
poetry run pytest --cov=src/tradier            # With coverage
# Note: Currently no tests; `tests/` only contains __init__.py
```

### Linting and Formatting

No linting/formatting configured. Recommended:

```bash
poetry add --group dev black isort flake8 mypy ruff
poetry run black .    # Format
poetry run isort .    # Sort imports
poetry run flake8 src # Lint
poetry run mypy src   # Type check
poetry run ruff check src
```

### Type Checking

```bash
poetry run mypy src
```

## Code Style Guidelines

### Imports

1. **Grouping**: Standard library → third‑party → local imports.
2. **Order**: Alphabetical within groups.
3. **Format**: Use absolute imports; avoid relative imports.

Example:
```python
import json
import logging
from datetime import datetime
from typing import Optional, List

import pandas as pd
from lumiwealth_tradier import Tradier

from trading_engine import OrderSide
```

### Naming Conventions

- **Classes**: `CamelCase` (`TradingEngine`, `BacktestResult`)
- **Functions/Methods**: `snake_case` (`calculate_position_size`)
- **Variables**: `snake_case` (`tradier_acct`)
- **Constants**: `UPPER_SNAKE_CASE` (`MAX_POSITION_SIZE`)
- **Private members**: Prefix with underscore (`_load_config`)

### Type Annotations

- Use type hints for all arguments and returns.
- Use `Optional[X]` for nullable values.
- Use `List[X]`, `Dict[K, V]`, `Tuple[X, Y]`.
- Use `@dataclass` for data containers.
- Use `Enum` for enumerated values.

### Error Handling

- Catch specific exceptions, not generic `Exception`.
- Log errors with `logger.error()`/`logger.warning()`.
- Include relevant context (symbol, price, etc.).

### Logging

- Use `logger = logging.getLogger(__name__)`.
- Levels: `debug` (detailed), `info` (normal), `warning`, `error`.

### Docstrings

- Triple‑double quotes (`"""`).
- First line: brief summary.
- Include Args and Returns sections (Google style).

### Formatting

- **Indentation**: 4 spaces.
- **Line length**: < 100 characters.
- **Quotes**: Double quotes for strings.
- **Trailing commas**: Use in multi‑line collections.
- **Whitespace**: One blank line between top‑level definitions.

## Git Conventions

- **Branch naming**: `feature/description`, `bugfix/issue‑number`, `docs/topic`.
- **Commit messages**: Imperative mood, start with a verb (e.g., “Add RSI strategy”).
- **Scope**: Include affected module in parentheses (optional).
- **Review**: Ensure linting and type checking pass before committing.

## Cursor / Copilot Rules

No project‑specific Cursor rules (`.cursor/rules/`) or Copilot instructions (`.github/copilot‑instructions.md`). Follow guidelines above.

## Additional Notes

- Environment variables: `dotenv.load_dotenv()`; store secrets in `.env` (git‑ignored).
- Data files: `data/` (git‑ignored).
- Logs: `logs/` (git‑ignored).
- Configuration: `config/` (committed).
- Uses `pandas` for data and `lumiwealth‑tradier` for API.

## Agent Responsibilities

- Verify changes with `poetry run mypy src` and `poetry run pytest` (once tests exist).
- Maintain consistency with existing patterns.
- Add type hints and docstrings for new public functions/classes.
- Avoid committing secrets, temporary data, or log files.
- Use meaningful commit messages that explain the “why”.