# Self-Service Business Intelligence Platform

A comprehensive BI platform built on AWS that enables users to create custom dashboards and reports with automated FRED economic data ingestion.

## Quick Start

```bash
# Install dependencies
npm install

# Start development environment
npm run dev

# Deploy infrastructure
cd infrastructure && npm run deploy

# Run data pipeline
cd data-pipeline && python fred_ingestion.py
```

## Project Structure

```
├── infrastructure/          # AWS CDK infrastructure code
├── backend/                # API and Lambda functions
├── frontend/               # React application
├── data-pipeline/          # Glue jobs and ETL scripts
├── ci-cd/                  # Jenkins and GitHub Actions
├── docs/                   # Documentation
└── ProjectRequirementsDoc.md
```

## Architecture

- **Data Ingestion**: AWS Glue → S3 (FRED API data)
- **ETL Processing**: AWS Glue → Redshift
- **Frontend**: React dashboard builder
- **Backend**: Lambda + API Gateway
- **CI/CD**: Jenkins + GitHub Actions

## Features

- 📊 Drag-and-drop dashboard builder
- 🔗 Multiple data source connectors
- 📈 20+ visualization types
- 🤖 AI-powered chatbot
- 📱 PowerBI embedding support
- 🔄 Automated daily data refresh

## Getting Started

See [ProjectRequirementsDoc.md](./ProjectRequirementsDoc.md) for detailed requirements and implementation guide.