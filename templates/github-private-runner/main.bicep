// Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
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

@description('GitHub Actions runner registration scope.')
@allowed([
  'repo'
  'org'
])
param runnerScope string = 'repo'

@secure()
@description('GitHub Personal Access Token (fine-grained: Administration read/write) for KEDA polling and ephemeral runner registration.')
param githubPat string

@description('Container image for the ephemeral GitHub Actions runner (must register as --ephemeral and exit after one job).')
param runnerImage string = 'ghcr.io/actions/actions-runner:latest'

@description('Comma-separated labels applied to the self-hosted runner.')
param runnerLabels string = 'self-hosted,linux,x64,avd-private'

@description('Maximum concurrent runner job executions.')
@minValue(1)
@maxValue(10)
param maxExecutions int = 2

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

var scaleMetadata = runnerScope == 'repo'
  ? {
      githubAPIURL: 'https://api.github.com'
      owner: githubOwner
      repos: githubRepo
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
    }

resource runnerJob 'Microsoft.App/jobs@2024-03-01' = {
  name: jobName
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${runnerIdentity.id}': {}
    }
  }
  properties: {
    environmentId: managedEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Event'
      replicaTimeout: replicaTimeoutSeconds
      replicaRetryLimit: 0
      secrets: [
        {
          name: 'github-pat'
          value: githubPat
        }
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
              metadata: scaleMetadata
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
              value: runnerScope == 'repo' ? 'https://github.com/${githubOwner}/${githubRepo}' : 'https://github.com/${githubOwner}'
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
              name: 'AZURE_CLIENT_ID'
              value: runnerIdentity.properties.clientId
            }
          ]
        }
      ]
    }
  }
}

output jobId string = runnerJob.id
output jobName string = runnerJob.name
output managedIdentityPrincipalId string = runnerIdentity.properties.principalId
output managedIdentityClientId string = runnerIdentity.properties.clientId
