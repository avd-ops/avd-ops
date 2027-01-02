// Community research project. Use at your own risk. No warranty. Not affiliated with the author's employer or Microsoft.
// Optional scale-to-zero ($0/mo idle) GitHub Actions self-hosted runner on Azure Container Apps Jobs (ADR 0032).
// Not required for default avd-ops operation; deploy only if you opt in to GitHub Actions with private runners.

targetScope = 'resourceGroup'

@description('Prefix for the Container Apps environment, job, Log Analytics workspace, and managed identity.')
param namePrefix string = 'avd-gh-runner'

@description('Azure region for all resources.')
param location string = resourceGroup().location

@description('GitHub username or organization that owns the target repository.')
param githubOwner string

@description('Private GitHub repository name (used when runnerScope is repo).')
param githubRepo string = 'avd-private'

@description('Private repositories to serve when runnerScope is repo: one job per repository, all in one environment. Defaults to githubRepo.')
param githubRepos array = [
  githubRepo
]

@description('GitHub Actions runner registration scope.')
@allowed([
  'repo'
  'org'
])
param runnerScope string = 'repo'

@description('Authentication mode for KEDA polling and ephemeral runner registration.')
@allowed([
  'pat'
  'githubApp'
])
param authMode string = 'pat'

@secure()
@description('GitHub Personal Access Token (fine-grained: Actions read-only, Administration read/write, and Metadata read-only) for KEDA polling and ephemeral runner registration. Leave empty when githubPatKeyVaultSecretUri is set or authMode is githubApp.')
param githubPat string = ''

@description('Key Vault secret URI (versionless recommended) holding the GitHub PAT (preferred over githubPat). The job reads it with its managed identity, so the token is never passed at deploy time.')
param githubPatKeyVaultSecretUri string = ''

@description('Numeric GitHub App ID (required when authMode is githubApp).')
param githubAppId string = ''

@description('Numeric GitHub App Installation ID (required when authMode is githubApp).')
param githubAppInstallationId string = ''

@description('Key Vault secret URI (versionless recommended) holding the raw multiline UTF-8 PEM private key for the GitHub App (preferred over githubAppPrivateKey).')
param githubAppKeyKeyVaultSecretUri string = ''

@secure()
@description('Inline GitHub App raw multiline UTF-8 PEM private key (leave empty when githubAppKeyKeyVaultSecretUri is set). Prefer Key Vault over inline CLI parameters.')
param githubAppPrivateKey string = ''

@description('Name of the Key Vault that holds the runner authentication secret, in this resource group. When set with a Key Vault secret URI, the managed identity gets Key Vault Secrets User scoped to that individual secret before the jobs are created.')
param keyVaultName string = ''

@description('Container image for the ephemeral runner. The job runs its own startup script (below), so the official image works as is; it needs bash, curl, jq, config.sh and run.sh, plus openssl when authMode is githubApp.')
param runnerImage string = 'ghcr.io/actions/actions-runner:latest'

@description('When false (default), omit AZURE_CLIENT_ID and unset managed-identity env vars before running workflow jobs so workflow steps use GitHub OIDC instead of the runner Key Vault identity.')
param exposeManagedIdentityToJobs bool = false

@description('KEDA polling interval in seconds.')
@minValue(15)
@maxValue(300)
param pollingIntervalSeconds int = 30

@description('Daily ingestion cap in GB for the Log Analytics workspace (default 0.5 GB/day).')
param logAnalyticsDailyQuotaGb string = '0.5'

@description('Comma-separated labels applied to the self-hosted runner.')
param runnerLabels string = 'self-hosted,linux,x64,avd-private'

@description('When true, ignore default runner labels (self-hosted, linux, x64) in KEDA scaling and config.sh so only explicit custom runnerLabels match.')
param noDefaultLabels bool = false

@description('Maximum concurrent runner job executions (set to 0 to pause new executions while troubleshooting).')
@minValue(0)
@maxValue(10)
param maxExecutions int = 4

@description('Maximum job execution duration in seconds before Azure terminates the replica.')
@minValue(300)
@maxValue(7200)
param replicaTimeoutSeconds int = 1800

@description('vCPU allocation per runner replica.')
param cpu string = '1.0'

@description('Memory allocation per runner replica.')
param memory string = '2Gi'

@description('Resource tags applied to all deployed resources.')
param tags object = {
  purpose: 'avd-ops-private-runner'
  'managed-by': 'bicep'
}

var suffix = uniqueString(resourceGroup().id, namePrefix)
var workspaceName = take('${namePrefix}-law-${suffix}', 63)
var envName = take('${namePrefix}-cae-${suffix}', 32)
var identityName = take('${namePrefix}-id-${suffix}', 128)
var jobName = take('${namePrefix}-job', 32)

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: workspaceName
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
    workspaceCapping: {
      dailyQuotaGb: json(logAnalyticsDailyQuotaGb)
    }
  }
}

resource managedEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: envName
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
    workloadProfiles: [
      {
        name: 'Consumption'
        workloadProfileType: 'Consumption'
      }
    ]
  }
}

resource runnerIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
  tags: tags
}

var activeKeyVaultSecretUri = authMode == 'githubApp' ? githubAppKeyKeyVaultSecretUri : githubPatKeyVaultSecretUri
var activeInlineSecret = authMode == 'githubApp' ? githubAppPrivateKey : githubPat
var useKeyVault = !empty(activeKeyVaultSecretUri)
var secretUriSegments = split(activeKeyVaultSecretUri, '/')
var keyVaultSecretName = useKeyVault && length(secretUriSegments) >= 5 && secretUriSegments[3] == 'secrets' ? secretUriSegments[4] : ''
var authSecret = useKeyVault
  ? {
      name: 'github-auth'
      keyVaultUrl: activeKeyVaultSecretUri
      identity: runnerIdentity.id
    }
  : {
      name: 'github-auth'
      value: activeInlineSecret
    }

// Key Vault Secrets User (built-in role).
var keyVaultSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = if (useKeyVault && !empty(keyVaultName)) {
  name: empty(keyVaultName) ? 'unused' : keyVaultName
}

resource keyVaultSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' existing = if (useKeyVault && !empty(keyVaultName) && !empty(keyVaultSecretName)) {
  parent: keyVault
  name: empty(keyVaultSecretName) ? 'unused' : keyVaultSecretName
}

resource secretReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (useKeyVault && !empty(keyVaultName) && !empty(keyVaultSecretName)) {
  name: guid(resourceGroup().id, keyVaultName, keyVaultSecretName, runnerIdentity.id, keyVaultSecretsUserRoleId)
  scope: keyVaultSecret
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', keyVaultSecretsUserRoleId)
    principalId: runnerIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// The official runner image has no entrypoint that registers a runner, so the job brings its own:
// exchange the PAT or GitHub App JWT for a one-hour registration token, drop all auth secrets
// (and, by default, managed-identity env vars) before starting the runner, register as ephemeral
// (one job, then exit), and run.
var startupScript = '''
set -euo pipefail
key_file=""
trap 'rm -f "${key_file:-}"' EXIT INT TERM

b64url() {
  openssl base64 -e -A | tr '+/' '-_' | tr -d '='
}

validate_header_token() {
  local tok="$1"
  local label="$2"
  if [ -z "$tok" ] || [ "$tok" = "null" ]; then
    echo "Missing or empty ${label}." >&2
    exit 1
  fi
  case "$tok" in
    *'"'*|*'\\'*|*$'\n'*|*$'\r'*|*' '*|*$'\t'*)
      echo "Invalid ${label} format." >&2
      exit 1
      ;;
  esac
}

case "${AUTH_MODE:-pat}" in
  pat)
    validate_header_token "${GITHUB_PAT:-}" "GITHUB_PAT"
    token="$(printf 'header = "Authorization: Bearer %s"\n' "${GITHUB_PAT}" | curl -fsS --proto '=https' --tlsv1.2 -X POST -K - \
      -H 'Accept: application/vnd.github+json' \
      -H 'X-GitHub-Api-Version: 2022-11-28' \
      "${REGISTRATION_TOKEN_API_URL}" | jq -r '.token')"
    unset GITHUB_PAT
    ;;
  githubApp)
    if ! [[ "${GITHUB_APP_ID:-}" =~ ^[1-9][0-9]*$ ]]; then
      echo 'GITHUB_APP_ID must be a positive integer.' >&2
      exit 1
    fi
    if ! [[ "${GITHUB_APP_INSTALLATION_ID:-}" =~ ^[1-9][0-9]*$ ]]; then
      echo 'GITHUB_APP_INSTALLATION_ID must be a positive integer.' >&2
      exit 1
    fi
    if [ -z "${GITHUB_APP_PRIVATE_KEY:-}" ]; then
      echo 'GITHUB_APP_PRIVATE_KEY is empty.' >&2
      exit 1
    fi
    case "${GITHUB_APP_PRIVATE_KEY}" in
      *$'\n'*) ;;
      *)
        echo 'GITHUB_APP_PRIVATE_KEY must be a raw multiline UTF-8 PEM key (no single-line literal \n).' >&2
        exit 1
        ;;
    esac
    case "${GITHUB_APP_PRIVATE_KEY}" in
      *'ENCRYPTED PRIVATE KEY'*)
        echo 'GITHUB_APP_PRIVATE_KEY must not be encrypted with a passphrase.' >&2
        exit 1
        ;;
      *'-----BEGIN '*'PRIVATE KEY-----'*'-----END '*'PRIVATE KEY-----'*) ;;
      *)
        echo 'GITHUB_APP_PRIVATE_KEY does not contain valid PEM private key markers.' >&2
        exit 1
        ;;
    esac

    case "${RUNNER_SCOPE:-repo}" in
      repo)
        if ! [[ "${GH_REPO:-}" =~ ^[A-Za-z0-9._-]+$ ]]; then
          echo 'GH_REPO is missing or contains invalid characters for repo scope.' >&2
          exit 1
        fi
        inst_body="$(jq -nc --arg repo "${GH_REPO}" '{repositories:[$repo],permissions:{administration:"write"}}')"
        ;;
      org)
        inst_body="$(jq -nc '{permissions:{organization_self_hosted_runners:"write"}}')"
        ;;
      *)
        echo "Unsupported RUNNER_SCOPE: ${RUNNER_SCOPE:-}" >&2
        exit 1
        ;;
    esac

    key_file="$(umask 077 && mktemp)"
    printf '%s\n' "${GITHUB_APP_PRIVATE_KEY}" > "$key_file"
    unset GITHUB_APP_PRIVATE_KEY

    now="$(date +%s)"
    iat=$((now - 30))
    exp=$((now + 120))
    hdr="$(jq -nc '{alg:"RS256",typ:"JWT"}' | b64url)"
    pay="$(jq -nc --arg iss "${GITHUB_APP_ID}" --argjson iat "$iat" --argjson exp "$exp" '{iat:$iat,exp:$exp,iss:$iss}' | b64url)"
    sig="$(printf '%s.%s' "$hdr" "$pay" | openssl dgst -binary -sha256 -sign "$key_file" | b64url)"
    rm -f "$key_file"
    key_file=""
    jwt="${hdr}.${pay}.${sig}"
    unset hdr pay sig

    inst_token="$(printf 'header = "Authorization: Bearer %s"\n' "$jwt" | curl -fsS --proto '=https' --tlsv1.2 -X POST -K - \
      -H 'Accept: application/vnd.github+json' \
      -H 'X-GitHub-Api-Version: 2022-11-28' \
      -H 'Content-Type: application/json' \
      -d "$inst_body" \
      "https://api.github.com/app/installations/${GITHUB_APP_INSTALLATION_ID}/access_tokens" | jq -r '.token')"
    unset jwt inst_body
    validate_header_token "$inst_token" "GitHub App installation token"

    token="$(printf 'header = "Authorization: Bearer %s"\n' "$inst_token" | curl -fsS --proto '=https' --tlsv1.2 -X POST -K - \
      -H 'Accept: application/vnd.github+json' \
      -H 'X-GitHub-Api-Version: 2022-11-28' \
      "${REGISTRATION_TOKEN_API_URL}" | jq -r '.token')"
    unset inst_token
    ;;
  *)
    echo "Unsupported AUTH_MODE: ${AUTH_MODE:-}" >&2
    exit 1
    ;;
esac

if [ -z "$token" ] || [ "$token" = "null" ]; then
  echo 'Could not get a runner registration token. Check PAT or GitHub App permissions (Administration read/write for repo scope, or Self-hosted runners read/write for org scope) and repository installation scope.' >&2
  exit 1
fi

if [ "${EXPOSE_MANAGED_IDENTITY:-false}" != "true" ]; then
  unset IDENTITY_ENDPOINT IDENTITY_HEADER MSI_ENDPOINT MSI_SECRET AZURE_CLIENT_ID
fi

# self-hosted, Linux and X64 are added by the runner itself; pass only the other labels.
extra="$(printf '%s' "${RUNNER_LABELS}" | tr ',' '\n' | grep -viE '^(self-hosted|linux|x64)$' | paste -sd, - || true)"
set -- --url "${GH_URL}" --unattended --ephemeral --disableupdate --name "aca-$(hostname)"
if [ "${NO_DEFAULT_LABELS:-false}" = "true" ]; then set -- "$@" --no-default-labels; fi
if [ -n "$extra" ]; then set -- "$@" --labels "$extra"; fi
ACTIONS_RUNNER_INPUT_TOKEN="$token" ./config.sh "$@"
unset token
exec ./run.sh
'''

var jobTargets = runnerScope == 'repo'
  ? map(githubRepos, repo => {
      jobName: take('${namePrefix}-${replace(replace(toLower(repo), '_', '-'), '.', '-')}', 32)
      repos: repo
      url: 'https://github.com/${githubOwner}/${repo}'
      tokenApi: 'https://api.github.com/repos/${githubOwner}/${repo}/actions/runners/registration-token'
    })
  : [
      {
        jobName: jobName
        repos: ''
        url: 'https://github.com/${githubOwner}'
        tokenApi: 'https://api.github.com/orgs/${githubOwner}/actions/runners/registration-token'
      }
    ]

resource runnerJobs 'Microsoft.App/jobs@2024-03-01' = [
  for target in jobTargets: {
    name: target.jobName
    location: location
    tags: tags
    identity: {
      type: 'UserAssigned'
      userAssignedIdentities: {
        '${runnerIdentity.id}': {}
      }
    }
    dependsOn: [
      secretReader
    ]
    properties: {
      environmentId: managedEnvironment.id
      workloadProfileName: 'Consumption'
      configuration: {
        triggerType: 'Event'
        replicaTimeout: replicaTimeoutSeconds
        replicaRetryLimit: 0
        secrets: [
          authSecret
        ]
        eventTriggerConfig: {
          parallelism: 1
          replicaCompletionCount: 1
          scale: {
            minExecutions: 0
            maxExecutions: maxExecutions
            pollingInterval: pollingIntervalSeconds
            rules: [
              {
                name: 'github-runner'
                type: 'github-runner'
                metadata: union(
                  runnerScope == 'repo'
                    ? {
                        githubApiURL: 'https://api.github.com'
                        owner: githubOwner
                        repos: target.repos
                        runnerScope: 'repo'
                        targetWorkflowQueueLength: '1'
                        labels: runnerLabels
                      }
                    : {
                        githubApiURL: 'https://api.github.com'
                        owner: githubOwner
                        runnerScope: 'org'
                        targetWorkflowQueueLength: '1'
                        labels: runnerLabels
                      },
                  noDefaultLabels ? { noDefaultLabels: 'true' } : {},
                  authMode == 'githubApp'
                    ? {
                        applicationID: githubAppId
                        installationID: githubAppInstallationId
                      }
                    : {}
                )
                auth: [
                  {
                    secretRef: 'github-auth'
                    triggerParameter: authMode == 'githubApp' ? 'appKey' : 'personalAccessToken'
                  }
                ]
              }
            ]
          }
        }
      }
      template: {
        containers: [
          {
            name: 'github-runner'
            image: runnerImage
            command: [
              '/bin/bash'
              '-c'
            ]
            args: [
              startupScript
            ]
            resources: {
              cpu: json(cpu)
              memory: memory
            }
            env: concat(
              [
                authMode == 'githubApp'
                  ? {
                      name: 'GITHUB_APP_PRIVATE_KEY'
                      secretRef: 'github-auth'
                    }
                  : {
                      name: 'GITHUB_PAT'
                      secretRef: 'github-auth'
                    }
                {
                  name: 'AUTH_MODE'
                  value: authMode
                }
                {
                  name: 'GH_URL'
                  value: target.url
                }
                {
                  name: 'GH_REPO'
                  value: target.repos
                }
                {
                  name: 'REGISTRATION_TOKEN_API_URL'
                  value: target.tokenApi
                }
                {
                  name: 'RUNNER_SCOPE'
                  value: runnerScope
                }
                {
                  name: 'RUNNER_LABELS'
                  value: runnerLabels
                }
                {
                  name: 'NO_DEFAULT_LABELS'
                  value: noDefaultLabels ? 'true' : 'false'
                }
                {
                  name: 'EXPOSE_MANAGED_IDENTITY'
                  value: exposeManagedIdentityToJobs ? 'true' : 'false'
                }
              ],
              authMode == 'githubApp'
                ? [
                    {
                      name: 'GITHUB_APP_ID'
                      value: githubAppId
                    }
                    {
                      name: 'GITHUB_APP_INSTALLATION_ID'
                      value: githubAppInstallationId
                    }
                  ]
                : [],
              exposeManagedIdentityToJobs
                ? [
                    {
                      name: 'AZURE_CLIENT_ID'
                      value: runnerIdentity.properties.clientId
                    }
                  ]
                : []
            )
          }
        ]
      }
    }
  }
]

output jobNames array = [for (target, i) in jobTargets: runnerJobs[i].name]
output managedIdentityPrincipalId string = runnerIdentity.properties.principalId
output managedIdentityClientId string = runnerIdentity.properties.clientId
