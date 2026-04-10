// main.bicep — Orchestrates all Azure resources for the data-spain pipeline

targetScope = 'resourceGroup'

@description('Azure region for all resources')
param location string = 'westeurope'

@description('Project name used as prefix for resource names')
param projectName string = 'dataspain'

@description('Environment: dev, staging, or prod')
@allowed(['dev', 'staging', 'prod'])
param environment string = 'dev'

// @secure()
// @description('SQL administrator password for Synapse')
// param sqlAdminPassword string

var resourcePrefix = '${projectName}${environment}'

// ---------------------------------------------------------------------------
// Storage — Azure Data Lake Storage Gen2 (bronze / silver / gold)
// ---------------------------------------------------------------------------
module storage 'modules/storage.bicep' = {
  name: 'storage-deployment'
  params: {
    location: location
    resourcePrefix: resourcePrefix
  }
}

// ---------------------------------------------------------------------------
// Databricks — Spark processing workspace
// ---------------------------------------------------------------------------
module databricks 'modules/databricks.bicep' = {
  name: 'databricks-deployment'
  params: {
    location: location
    resourcePrefix: resourcePrefix
  }
}

// ---------------------------------------------------------------------------
// Data Factory — Pipeline orchestration
// ---------------------------------------------------------------------------
module dataFactory 'modules/data_factory.bicep' = {
  name: 'data-factory-deployment'
  params: {
    location: location
    resourcePrefix: resourcePrefix
  }
}

// ---------------------------------------------------------------------------
// Synapse Analytics — SQL serving layer (commented out to avoid DW100c cost)
// Uncomment when ready to use — remember to pause the SQL pool after deploy
// ---------------------------------------------------------------------------
// module synapse 'modules/synapse.bicep' = {
//   name: 'synapse-deployment'
//   params: {
//     location: location
//     resourcePrefix: resourcePrefix
//     storageAccountName: storage.outputs.storageAccountName
//     storageAccountId: storage.outputs.storageAccountId
//     sqlAdminPassword: sqlAdminPassword
//   }
// }

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------
output storageAccountName string = storage.outputs.storageAccountName
output databricksWorkspaceUrl string = databricks.outputs.workspaceUrl
output dataFactoryName string = dataFactory.outputs.dataFactoryName
// output synapseWorkspaceName string = synapse.outputs.synapseWorkspaceName
