# chalice-snap

Wraps a Chalice project into **`chalice package` → template patch → `sam deploy`**, forcing API Gateway to call a Lambda **alias** (e.g., `live`) and embedding SnapStart settings directly into the SAM/CFN template.

## Features
- Automatically patches Chalice-generated SAM/CFN templates:
  - SnapStart: `SnapStart: {ApplyOn: PublishedVersions}`
  - Auto publish alias: `AutoPublishAlias: <alias>` (when missing on Serverless Functions)
  - API Gateway integration URI rewritten to call `:alias`
  - Lambda Permission updated with `Qualifier: <alias>` (best effort)
- Run the patched template via `sam deploy`, or use `--no-sam-deploy` to patch only.

## Requirements
- Python 3.12+
- Chalice CLI and SAM CLI available on PATH
- `.chalice/config.json` must contain `app_name` (used to derive default stack name `app_name-<stage>-snap`)
- AWS credentials are consumed by `sam deploy`; pass extra SAM args after `--`

## Install
```bash
uv pip install .
```

## Usage
```bash
chalice-snap deploy \
  --stage dev \
  --alias live \
  --template-format yaml \
  --stack-name myapp-dev-snap \
  --keep-artifacts \
  -- --region ap-northeast-2
```
- `--stage`: Chalice stage (default `dev`)
- `--alias`: Lambda alias (default `live`)
- `--template-format`: `yaml` or `json` (default `yaml`)
- `--output-dir`: where `chalice package` artifacts are written (temp dir if omitted)
- `--stack-name`: SAM/CFN stack name (default `app_name-<stage>-snap`)
- `--no-sam-deploy`: patch only; skip `sam deploy`
- `--keep-artifacts`: do not delete temp dir when one is auto-created
- `-- ...`: forwarded to `sam deploy` (e.g., `--profile`, `--region`, `--parameter-overrides`)

## Flow
1) Run `chalice package --stage <stage> --template-format <format>`  
2) Patch generated `sam.yaml`/`sam.json` (SnapStart/alias/APIGW/Permission)  
3) Run `sam deploy --template-file ... --stack-name ... --capabilities CAPABILITY_IAM ...` (unless `--no-sam-deploy`)

## Testing
```bash
# SAM CLI is required because integration tests run `sam validate`
uv run pytest
```
