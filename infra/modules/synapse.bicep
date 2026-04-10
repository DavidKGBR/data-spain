// synapse.bicep — Azure Synapse Analytics workspace with dedicated SQL pool

@description('Azure region')
param location string

@description('Resource naming prefix')
param resourcePrefix string

@description('ADLS Gen2 storage account name for linked service')
param storageAccountName string

@description('ADLS Gen2 storage account resource ID')
param storageAccountId string

@secure()
@description('SQL administrator password')
param sqlAdminPassword string = 'ChangeMe!2024'   // Override via parameters.json or Key Vault

var synapseWorkspaceName = 'syn-${resourcePrefix}'
var sqlPoolName = 'sqlpool${resourcePrefix}'

resource synapseWorkspace 'Microsoft.Synapse/workspaces@2021-06-01' = {
  name: synapseWorkspaceName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    defaultDataLakeStorage: {
      accountUrl: 'https://${storageAccountName}.dfs.core.windows.net'
      filesystem: 'gold'
      resourceId: storageAccountId
    }
    sqlAdministratorLogin: 'sqladmin'
    sqlAdministratorLoginPassword: sqlAdminPassword
  }
}

// Dedicated SQL Pool — DW100c (smallest SKU to minimise cost on $200 credits)
resource sqlPool 'Microsoft.Synapse/workspaces/sqlPools@2021-06-01' = {
  parent: synapseWorkspace
  name: sqlPoolName
  location: location
  sku: {
    name: 'DW100c'
  }
  properties: {
    collation: 'SQL_Latin1_General_CP1_CI_AS'
  }
}

output synapseWorkspaceName string = synapseWorkspace.name
output synapseWorkspaceId string = synapseWorkspace.id
output sqlPoolName string = sqlPool.name
