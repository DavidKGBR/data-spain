// databricks.bicep — Azure Databricks workspace

@description('Azure region')
param location string

@description('Resource naming prefix')
param resourcePrefix string

var workspaceName = 'dbw-${resourcePrefix}'
var managedResourceGroupName = 'rg-${resourcePrefix}-dbw-managed'

resource databricksWorkspace 'Microsoft.Databricks/workspaces@2023-02-01' = {
  name: workspaceName
  location: location
  sku: {
    name: 'standard'   // Standard tier — sufficient for dev and DP-203 labs
  }
  properties: {
    managedResourceGroupId: subscriptionResourceId('Microsoft.Resources/resourceGroups', managedResourceGroupName)
    parameters: {
      enableNoPublicIp: {
        value: false    // Allow public IP for dev simplicity
      }
    }
  }
}

output workspaceUrl string = 'https://${databricksWorkspace.properties.workspaceUrl}'
output workspaceId string = databricksWorkspace.id
