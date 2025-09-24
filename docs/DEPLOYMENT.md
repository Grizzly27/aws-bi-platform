# Deployment Guide

## Prerequisites

1. **AWS Account** with appropriate permissions
2. **Node.js 18+** and npm
3. **Python 3.9+**
4. **AWS CLI** configured
5. **AWS CDK** installed globally: `npm install -g aws-cdk`

## Initial Setup

### 1. Configure Environment Variables

Create `.env` files in each component:

**Frontend (.env)**
```
REACT_APP_AWS_REGION=us-east-1
REACT_APP_USER_POOL_ID=<from CDK output>
REACT_APP_USER_POOL_CLIENT_ID=<from CDK output>
REACT_APP_API_ENDPOINT=<from CDK output>
```

**Backend (.env)**
```
NODE_ENV=production
AWS_REGION=us-east-1
USER_POOL_ID=<from CDK output>
USER_POOL_CLIENT_ID=<from CDK output>
RAW_DATA_BUCKET=bi-platform-raw-data
PROCESSED_DATA_BUCKET=bi-platform-processed-data
```

### 2. Deploy Infrastructure

```bash
# Install dependencies
npm install

# Bootstrap CDK (first time only)
cd infrastructure
npx cdk bootstrap

# Deploy infrastructure
npm run deploy
```

### 3. Deploy Data Pipeline

```bash
cd data-pipeline
pip install -r requirements.txt
python deploy_glue_jobs.py
```

### 4. Deploy Applications

```bash
# Build and deploy frontend
cd frontend
npm install
npm run build
aws s3 sync build/ s3://bi-platform-frontend-main/ --delete

# Build and deploy backend
cd ../backend
npm install
npm run build
zip -r deployment.zip dist/ node_modules/
aws lambda update-function-code --function-name bi-platform-api --zip-file fileb://deployment.zip
```

## CI/CD Setup

### Jenkins Configuration

1. Install required plugins:
   - AWS Pipeline Plugin
   - NodeJS Plugin
   - Python Plugin
   - Slack Notification Plugin

2. Configure credentials:
   - AWS credentials
   - Slack webhook URL

3. Create pipeline job pointing to `ci-cd/Jenkinsfile`

### GitHub Actions Configuration

1. Set repository secrets:
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
   - `SLACK_WEBHOOK_URL`

2. Copy `ci-cd/github-actions.yml` to `.github/workflows/`

## Daily Data Pipeline

The pipeline runs automatically at 6 AM UTC via:
- GitHub Actions (scheduled workflow)
- EventBridge rule (configured in CDK)

Manual execution:
```bash
aws glue start-job-run --job-name fred-data-ingestion
```

## Monitoring

- **CloudWatch Logs**: Monitor Glue jobs and Lambda functions
- **CloudWatch Metrics**: Track API performance and data pipeline success
- **X-Ray**: Distributed tracing for API requests

## Troubleshooting

### Common Issues

1. **Glue Job Failures**
   - Check CloudWatch logs for detailed error messages
   - Verify FRED API key is valid
   - Ensure S3 bucket permissions are correct

2. **Frontend Build Errors**
   - Verify all environment variables are set
   - Check Node.js version compatibility

3. **API Gateway Errors**
   - Verify Cognito configuration
   - Check Lambda function logs
   - Validate CORS settings

### Health Checks

```bash
# API health check
curl https://your-api-endpoint/health

# Frontend availability
curl https://your-frontend-url

# Data pipeline status
aws glue get-job-runs --job-name fred-data-ingestion --max-items 1
```