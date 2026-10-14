# Dota 2 External Vision AI

An early-stage external AI prototype that observes Dota 2 through screen capture and explores gameplay decisions inspired by mature Lua bot strategies.

> [!IMPORTANT]
> This is a research prototype, not a complete autonomous player. It is intended for local bot matches, replays, and offline testing. The default `dry_run` backend never controls the keyboard or mouse.

## Inspiration

Traditional Dota 2 bots use Valve's Bot Scripting API to access exact information about heroes, abilities, items, and the game world. This project investigates a harder question: can an agent understand Dota 2 using only information visible on screen, closer to the interface available to a human player?

Existing Lua bot strategies are used as decision-making references. Their farming, combat, ability, item, and team-strategy rules cannot be copied directly because a visual agent receives incomplete and uncertain observations.

## Current Stage

The repository currently provides the technical foundation for a future perception-to-action system:

- Dota 2 window discovery and screen capture
- HUD calibration and region-of-interest extraction
- OCR and object-detector adapter interfaces
- Detection tracking and confidence-aware state fusion
- Conservative policy rules and replaceable input backends
- Observation recording and annotation preparation
- Offline evaluation, validation tools, and automated tests

The intended pipeline is:

```text
Screen Capture -> Visual Perception -> State Estimation -> Policy -> Action Output
```

Reliable perception and data collection are the current priorities. Full gameplay automation has not been implemented.

## Built With

- Python 3.11+
- Pillow and MSS for image capture
- Pydantic for configuration validation
- Pluggable OCR and object-detection adapters
- Pytest and Ruff for testing and code quality
- Lua Dota 2 bot strategies as decision references

## How Codex and GPT-5.6 Were Used

Codex and GPT-5.6 were used as development collaborators during the prototype's early construction. They helped us:

- Turn the initial idea into a modular perception, state-fusion, policy, and input architecture
- Scaffold typed Python modules, configuration schemas, command-line tools, and adapter interfaces
- Design safety boundaries including `dry_run`, active-window checks, action-rate limits, and confidence gates
- Create automated tests, validation scripts, offline evaluation workflows, and annotation utilities
- Analyze Lua bot strategies and identify how API-based rules could be reformulated for uncertain visual observations
- Improve technical documentation and reproducible setup instructions

AI-generated suggestions were reviewed and tested against the project's safety constraints. Codex and GPT-5.6 accelerated implementation and exploration, while human judgment defined the goals, selected the architecture, reviewed changes, and determined which results were acceptable.

## Quick Start

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python calibrate.py
python run.py --config config.local.json --frames 300 --verbose
```

See [README_zh_CN.md](README_zh_CN.md) for detailed calibration, recording, evaluation, and testing instructions.

## Safety and Scope

This prototype does not read Dota 2 process memory, inject DLLs, hook the game, decrypt traffic, or bypass anti-cheat systems. Development and demonstrations should remain in local lobbies, bot practice, replays, or offline environments.

## Project Structure

- `vision_ai/`: perception, state fusion, policy, and action modules
- `tests/`: automated test suite
- `tools/`: calibration, dataset, evaluation, and validation utilities
- `dataset/`: early OCR evaluation and annotation samples
- `docs/`: architecture decisions and project plans

## Acknowledgements and License

Strategy research for this prototype references the GPL-licensed [Ranked Matchmaking AI](https://github.com/adamqqqplay/dota2ai) project. This standalone repository does not include its Lua source files.

Review the dependency and dataset licensing records before redistributing trained models or third-party assets.

## Development and project status

See [project status](PROJECT_STATUS.md) for unfinished acceptance work and [contribution guidelines](CONTRIBUTING.md) for changes. Run offline tests with `python -m pytest -q` after installing the documented development dependencies.

No repository-wide open-source license has been selected for the original code. Third-party software, models and datasets retain their own terms.
