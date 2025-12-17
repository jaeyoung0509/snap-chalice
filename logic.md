# chalice-snap 로직 설명

이 문서는 Chalice 프로젝트를 SnapStart + alias 기반 배포 흐름으로 래핑하는 코드를 설명합니다.

## 개요
- 목표: API Gateway가 Lambda alias(예: `live`)를 호출하도록 강제하고, SnapStart 설정을 배포 전 템플릿에 미리 반영합니다.
- 흐름: `chalice package` → 템플릿 패치(SnapStart + alias + APIGW URI + Permission Qualifier) → 필요 시 `sam deploy`.

## 모듈 요약
### `src/chalice_snap/cli.py`
- Click CLI의 `deploy` 명령으로 전체 플로우를 조합.
- stage/alias/template-format/output-dir/stack-name 등을 옵션으로 받고, `--` 이후 인자는 `sam deploy`로 그대로 전달.
- 단순 로깅(이모지 없음).

### `src/chalice_snap/pipeline.py`
- `load_app_name`: `.chalice/config.json`에서 `app_name`을 읽어옴. 누락 시 `ConfigError`.
- `chalice_package`: `chalice package <out> --stage <stage> --template-format <fmt>` 실행.
- `find_template_file`: `sam.{fmt}`, `template.{fmt}`, `template.json`, `template.yaml` 순으로 탐색.
- `patch_template`: SnapStart/alias 패치 적용(별도 모듈).
- `sam_deploy`: `sam deploy --template-file ... --stack-name ... --capabilities CAPABILITY_IAM ...` + 전달 인자 실행.
- `deploy`: 패키징→패치→(선택적으로) 배포→임시 디렉토리 정리(`keep_artifacts`나 명시적 output이면 보존).

### `src/chalice_snap/template_patch.py`
- YAML 템플릿 로드/저장.
- `patch_template` 주요 처리:
  1) Functions: `SnapStart: {ApplyOn: PublishedVersions}` 보장, `AWS::Serverless::Function`에 `AutoPublishAlias` 미설정 시 추가.
  2) Permissions: `AWS::Lambda::Permission`에 `Qualifier: <alias>`가 없으면 추가(베스트에포트).
  3) API Gateway URI 패치(핵심):
     - Chalice가 생성하는 URI 형태는 `arn:aws:apigateway:{region}:lambda:path/2015-03-31/functions/{FunctionArn}/invocations`.
     - 여기서 `/invocations` 직전의 FunctionArn이 `$LATEST`를 가리키는 unqualified ARN인 경우 alias가 적용되지 않으므로,
       `:<alias>/invocations`로 덧붙여 alias 호출을 강제합니다.
     - 이미 `:<alias>/invocations`가 붙어있으면 그대로 두고, `:<alias>:<alias>/...` 같은 중복을 피합니다(idempotent).
- 결과로 `PatchResult`를 반환(어떤 리소스에 적용했는지 메타데이터 포함).

## CLI 동작 요약
1) 대상 프로젝트에서 `chalice package` 실행  
2) 생성된 템플릿을 찾아 패치  
3) `--no-sam-deploy`가 아니면 `sam deploy` 실행  
4) 임시 출력 사용 시 `--keep-artifacts`가 아니면 삭제

## 테스트 전략
- 단위 테스트:
  - `tests/test_template_patch.py`: SnapStart/alias/URI/Qualifier 적용 및 idempotent 확인
  - `tests/test_pipeline.py`: `chalice package`/`sam deploy` 모킹, 인자/패치 결과 검증
- 통합 성격 테스트:
  - `tests/test_cli_e2e_chalice_package.py`: 샘플 Chalice 앱 패키징/패치, alias/SnapStart/URI/Permission 검증 후 `sam validate` 실행(SAM CLI 없으면 실패)

## 전제/제한
- Chalice 기본 산출물(REST API, `AWS::Serverless::Api` + `${Fn.Arn}` URI)을 기대함.
- SnapStart 지원 여부(런타임/아키텍처)는 별도 검증하지 않음(미지원이면 배포 시 실패).
- API 타입은 REST/SAM 중심; HTTP API v2는 별도 처리 없음.
- `sam validate`가 통합 테스트에 필요하므로 CI/로컬에 SAM CLI가 설치되어 있어야 함.
