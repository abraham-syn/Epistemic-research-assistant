# Epistemic Research Assistant

> An AI system that maps scientific knowledge and proposes falsifiable research hypotheses at domain intersections.

## Overview

This is a multi-agent epistemic system designed to:

- **Map existing scientific knowledge** into structured claims, methods, and citations
- **Surface structural tensions, gaps, and adjacencies** across domains
- **Generate falsifiable hypotheses** with explicit assumptions and test designs
- **Learn from failure** as rigorously as from success

The system is explicitly **not** a scientist, oracle, or paper writer. It is an epistemic instrument.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Orchestrator                          │
├─────────────────────────────────────────────────────────────┤
│  Literature    Intersection   Hypothesis   Red Team   Gatekeeper │
│  Cartographer     Agent       Constructor   Agent                │
├─────────────────────────────────────────────────────────────┤
│  Knowledge Graph  │  Hypothesis Ledger  │  Feedback Memory  │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# Clone and setup
git clone <repository-url>
cd Epistemic-research-assistant

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Copy environment template and add your API key
copy .env.example .env
# Edit .env with your GROQ_API_KEY

# Run tests
pytest tests/ -v
```

## Configuration

Copy `.env.example` to `.env` and configure:

| Variable | Description |
|----------|-------------|
| `GROQ_API_KEY` | Your Groq API key |
| `GROQ_MODEL` | Model to use (default: `llama-3.1-70b-versatile`) |
| `RISK_*_PERCENT` | Risk allocation ratios |
| `DECAY_*_DAYS` | Knowledge decay half-lives |

## System Constitution

This system operates under a strict epistemic constitution:

1. **Falsifiability Over Fluency** - No hypothesis advances unless falsifiable
2. **Uncertainty as First-Class Data** - All artifacts encode uncertainty explicitly
3. **Learning > Correctness** - Insight yield matters more than being right
4. **Temporal Humility** - All knowledge decays unless reaffirmed
5. **Human Authority Is Real but Accountable** - Overrides are logged

## License

MIT
