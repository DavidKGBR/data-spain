// data_factory.bicep — Azure Data Factory instance

@description('Azure region')
param location string

@description('Resource naming prefix')
param resourcePrefix string

var dataFactoryName = 'adf-${resourcePrefix}'

resource dataFactory 'Microsoft.DataFactory/factories@2018-06-01' = {
  name: dataFactoryName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    publicNetworkAccess: 'Enabled'
  }
}

output dataFactoryName string = dataFactory.name
output dataFactoryId string = dataFactory.id
output principalId string = dataFactory.identity.principalId
