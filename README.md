# BOB Fruitlet API

Example enterprise API for VoiceBridge - a fruitlet/expense tracking API with OpenAPI specification.

## Overview
This is a sample enterprise API that demonstrates how VoiceBridge can ingest and dynamically expose APIs to AI agents. It includes:
- OpenAPI 3.0 specification (YAML)
- Python FastAPI implementation
- SQLite database with expense tracking
- Sample data (Excel export)

## Tech Stack
- Python 3.11+
- FastAPI
- SQLite / SQLAlchemy
- OpenAPI 3.0
- Cloudflare Workers (wrangler.toml)

## Development

### Prerequisites
- Python 3.11+
- pip

### Setup
`ash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Initialize database
python seed_db.py

# Start server
python server.py
`

### API Documentation
- Swagger UI: http://localhost:8000/docs (when running)
- OpenAPI Spec: openapi_contract.yaml

### Export Data to SQL
`ash
python export_to_sql.py
`

## Project Structure
`
â”œâ”€â”€ server.py              # FastAPI server
â”œâ”€â”€ entry.py               # Entry point
â”œâ”€â”€ seed_db.py             # Database seeding
â”œâ”€â”€ export_to_sql.py       # Export Excel to SQL
â”œâ”€â”€ schema.sql             # Database schema
â”œâ”€â”€ openapi_contract.yaml  # OpenAPI 3.0 spec
â”œâ”€â”€ soapui_project.xml     # SoapUI project
â”œâ”€â”€ requirements.txt       # Python dependencies
â”œâ”€â”€ pyproject.toml         # Project config
â”œâ”€â”€ wrangler.toml          # Cloudflare Workers config
â”œâ”€â”€ expenses.db            # SQLite database
â”œâ”€â”€ EXP. BOB+FRUITLET.xlsx # Sample data export
â””â”€â”€ python_modules/        # Additional modules
`

## Related Repositories
- [voicebridge-backend](https://github.com/akram-startup/voicebridge-backend) - Can ingest this API
- [voicebridge-frontend](https://github.com/akram-startup/voicebridge-frontend) - Can interact with this API
