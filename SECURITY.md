# Security Guidelines

## 🔐 Environment Variables & Secrets Management

### Required Environment Variables

This project requires the following sensitive environment variables that should **NEVER** be committed to the repository:

- `FRED_API_KEY`: Your FRED API key for data ingestion
- `AWS_ACCESS_KEY_ID`: AWS access credentials
- `AWS_SECRET_ACCESS_KEY`: AWS secret credentials
- `SLACK_WEBHOOK_URL`: Slack webhook for notifications

### Setup Instructions

1. **Copy the example environment file:**
   ```bash
   cp .env.example .env
   ```

2. **Fill in your actual values in `.env`:**
   ```bash
   FRED_API_KEY=your_actual_fred_api_key_here
   AWS_REGION=us-east-1
   # ... other variables
   ```

3. **For production deployments:**
   - Use AWS Systems Manager Parameter Store
   - Use AWS Secrets Manager
   - Use environment variables in your CI/CD platform

### CI/CD Security

For GitHub Actions/CodeCatalyst:
- Store secrets in repository secrets/environment variables
- Never log sensitive values
- Use least-privilege IAM roles

### AWS Security Best Practices

- ✅ Use IAM roles instead of access keys when possible
- ✅ Enable CloudTrail logging
- ✅ Use VPC for network isolation
- ✅ Enable encryption at rest and in transit
- ✅ Implement least-privilege access policies

## 🚨 If Secrets Are Exposed

1. **Immediately revoke/rotate the exposed credentials**
2. **Remove from Git history using `git filter-branch` or BFG Repo-Cleaner**
3. **Update all affected systems with new credentials**
4. **Monitor for unauthorized usage**

## 📞 Reporting Security Issues

Please report security vulnerabilities responsibly by contacting the project maintainer directly rather than opening public issues.