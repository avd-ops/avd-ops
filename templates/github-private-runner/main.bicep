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

@secure()
@description('GitHub Personal Access Token (fine-grained: Actions read-only, Administration read/write, and Metadata read-only) for KEDA polling and ephemeral runner registration. Leave empty when githubPatKeyVaultSecretUri is set.')
param githubPat string = ''

@description('Key Vault secret URI holding the GitHub PAT (preferred over githubPat). The job reads it with its managed identity, so the token is never passed at deploy time.')
param githubPatKeyVaultSecretUri string = ''

@description('Name of the Key Vault that holds the PAT, in this resource group. When set, the managed identity gets Key Vault Secrets User on it before the jobs are created.')
param keyVaultName string = ''

@description('Container image for the ephemeral runner. The job runs its own startup script (below), so the official image works as is; it needs bash, curl, jq, config.sh and run.sh.')
param runnerImage string = 'ghcr.io/actions/actions-runner:latest'

@description('Comma-separated labels applied to the self-hosted runner.')
param runnerLabels string = 'self-hosted,linux,x64,avd-private'

@description('When true, ignore default runner labels (self-hosted, linux, x64) in KEDA scaling and config.sh so only explicit custom runnerLabels match.')
param noDefaultLabels bool = false

@description('Maximum concurrent runner job executions.')
@minValue(1)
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

var useKeyVault = !empty(githubPatKeyVaultSecretUri)
var patSecret = useKeyVault
  ? {
      name: 'github-pat'
      keyVaultUrl: githubPatKeyVaultSecretUri
      identity: runnerIdentity.id
    }
  : {
      name: 'github-pat'
      value: githubPat
    }

// Key Vault Secrets User (built-in role).
var keyVaultSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = if (!empty(keyVaultName)) {
  name: empty(keyVaultName) ? 'unused' : keyVaultName
}

resource patReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(keyVaultName)) {
  name: guid(resourceGroup().id, keyVaultName, runnerIdentity.id, keyVaultSecretsUserRoleId)
  scope: keyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', keyVaultSecretsUserRoleId)
    principalId: runnerIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// The official runner image has no entrypoint that registers a runner, so the job brings its own:
// fetch a one-hour registration token with the PAT, drop the PAT from the environment so job steps
// can't read it, register as ephemeral (one job, then exit) and run.
var startupScript = '''
set -eu
token="$(curl -fsSL -X POST \
  -H "Authorization: Bearer ${GITHUB_PAT}" \
  -H 'Accept: application/vnd.github+json' \
  -H 'X-GitHub-Api-Version: 2022-11-28' \
  "${REGISTRATION_TOKEN_API_URL}" | jq -r '.token')"
unset GITHUB_PAT
if [ -z "$token" ] || [ "$token" = "null" ]; then
  echo 'Could not get a runner registration token. Check the PAT has Administration (read and write) on the repository.' >&2
  exit 1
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
      patReader
    ]
    properties: {
      environmentId: managedEnvironment.id
      workloadProfileName: 'Consumption'
      configuration: {
        triggerType: 'Event'
        replicaTimeout: replicaTimeoutSeconds
        replicaRetryLimit: 0
        secrets: [
          patSecret
        ]
        eventTriggerConfig: {
          parallelism: 1
          replicaCompletionCount: 1
          scale: {
            minExecutions: 0
            maxExecutions: maxExecutions
            pollingInterval: 30
            rules: [
              {
                name: 'github-runner'
                type: 'github-runner'
                metadata: union(
                  runnerScope == 'repo'
                    ? {
                        githubAPIURL: 'https://api.github.com'
                        owner: githubOwner
                        repos: target.repos
                        runnerScope: 'repo'
                        targetWorkflowQueueLength: '1'
                        labels: runnerLabels
                      }
                    : {
                        githubAPIURL: 'https://api.github.com'
                        owner: githubOwner
                        runnerScope: 'org'
                        targetWorkflowQueueLength: '1'
                        labels: runnerLabels
                      },
                  noDefaultLabels ? { noDefaultLabels: 'true' } : {}
                )
                auth: [
                  {
                    secretRef: 'github-pat'
                    triggerParameter: 'personalAccessToken'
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
            env: [
              {
                name: 'GITHUB_PAT'
                secretRef: 'github-pat'
              }
              {
                name: 'GH_URL'
                value: target.url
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
                name: 'AZURE_CLIENT_ID'
                value: runnerIdentity.properties.clientId
              }
            ]
          }
        ]
      }
    }
  }
]

output jobNames array = [for (target, i) in jobTargets: runnerJobs[i].name]
output managedIdentityPrincipalId string = runnerIdentity.properties.principalId
output managedIdentityClientId string = runnerIdentity.properties.clientId
