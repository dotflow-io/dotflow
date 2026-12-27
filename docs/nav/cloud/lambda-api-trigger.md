# AWS Lambda + API Gateway

Trigger your dotflow pipeline via HTTP POST through API Gateway.

## Create project

```bash
dotflow init
# Select cloud: lambda-api-trigger
```

Or generate files for an existing project:

```bash
dotflow cloud generate --platform lambda-api-trigger
```

## Generated files

| File | Description |
|------|-------------|
| `Dockerfile` | Lambda container image |
| `handler.py` | Lambda entry point with JSON body parsing |
| `template.yaml` | SAM template with HTTP API event |
| `samconfig.toml` | Pre-configured deployment settings |

## Prerequisites

- `pip install dotflow[deploy-aws]`
- AWS CLI configured (`aws configure`)
- Docker

## Deploy

### Option 1: dotflow deploy

```bash
dotflow deploy --platform lambda-api-trigger --project my_pipeline
```

The endpoint URL is shown after deploy.

### Option 2: SAM CLI

```bash
aws ecr create-repository --repository-name my_pipeline --region us-east-1
sam build
sam deploy
```

## Invoke

Routes created by `dotflow deploy` require AWS IAM authorization. Sign the request with SigV4:

```bash
curl -X POST https://<api_id>.execute-api.us-east-1.amazonaws.com/workflow \
  --aws-sigv4 "aws:amz:us-east-1:execute-api" \
  --user "$AWS_ACCESS_KEY_ID:$AWS_SECRET_ACCESS_KEY"
```

With temporary credentials, also send `-H "x-amz-security-token: $AWS_SESSION_TOKEN"`.

## View logs

```bash
aws logs tail /aws/lambda/my_pipeline --region us-east-1 --since 5m
```

## Important

- The endpoint accepts POST requests at `/workflow`
- The request body is parsed as JSON and available in `handler.py`
- An API deployed by dotflow 1.0.5 or earlier keeps its open route. Set its authorization to `AWS_IAM` in API Gateway, or delete the API and deploy again
