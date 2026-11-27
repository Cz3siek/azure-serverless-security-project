<#
.SYNOPSIS
    Deploys the Azure Serverless Security project (Topic 6) via Bicep and seeds Key Vault secrets.
.DESCRIPTION
    Prerequisites:
      1. Azure CLI installed (winget install Microsoft.AzureCLI)
      2. Azure Functions Core Tools v4 (winget install Microsoft.Azure.FunctionsCoreTools)
      3. Logged in via: az login (with MFA satisfied for management.core.windows.net)
#>
param(
    [string]$ResourceGroup = "rg-wsb-serverless-azure",
    [string]$Location = "germanywestcentral",
    [string]$ProjectPrefix = "wsbsec",
    [string]$EntraClientId = ""
)

$ErrorActionPreference = "Stop"
$env:PATH = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;C:\Program Files\Microsoft\Azure Functions Core Tools;" + $env:PATH

function Assert-LastExitCode([string]$StepName) {
    if ($LASTEXITCODE -ne 0) {
        throw "Step '$StepName' failed with exit code $LASTEXITCODE."
    }
}

function Get-CurrentUserOidFromArmToken {
    $token = az account get-access-token --resource https://management.core.windows.net --query accessToken -o tsv
    Assert-LastExitCode "get-access-token"
    $payloadB64 = $token.Split('.')[1].Replace('-', '+').Replace('_', '/')
    switch ($payloadB64.Length % 4) {
        2 { $payloadB64 += '==' }
        3 { $payloadB64 += '=' }
    }
    $json = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($payloadB64)) | ConvertFrom-Json
    return $json.oid
}

Write-Host "[1/5] Creating resource group '$ResourceGroup' in '$Location'..." -ForegroundColor Cyan
az group create --name $ResourceGroup --location $Location --output none
Assert-LastExitCode "az group create"

Write-Host "[2/5] Deploying hardened Azure infrastructure via Bicep..." -ForegroundColor Cyan
$deploymentJson = az deployment group create `
    --resource-group $ResourceGroup `
    --template-file "$PSScriptRoot\main.bicep" `
    --parameters location=$Location projectPrefix=$ProjectPrefix entraClientId=$EntraClientId `
    --query "properties.outputs" `
    --output json
Assert-LastExitCode "az deployment group create"
$deployment = $deploymentJson | ConvertFrom-Json

$funcName = $deployment.functionAppName.value
$funcUrl = $deployment.functionAppUrl.value
$kvName = $deployment.keyVaultName.value
$storageName = $deployment.storageAccountName.value
$appInsightsName = $deployment.appInsightsName.value

Write-Host "[3/5] Granting temporary Key Vault Secrets Officer role to current user for seeding..." -ForegroundColor Cyan
$currentUserOid = Get-CurrentUserOidFromArmToken
$kvId = az keyvault show --name $kvName --resource-group $ResourceGroup --query id -o tsv
Assert-LastExitCode "az keyvault show"
az role assignment create `
    --assignee-object-id $currentUserOid `
    --assignee-principal-type User `
    --role "Key Vault Secrets Officer" `
    --scope $kvId `
    --output none
Assert-LastExitCode "az role assignment create"

Write-Host "Waiting 25s for Azure RBAC propagation..." -ForegroundColor Yellow
Start-Sleep -Seconds 25

Write-Host "[4/5] Generating cryptographically random secrets directly inside Key Vault..." -ForegroundColor Cyan
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$bytes1 = New-Object byte[] 32; $rng.GetBytes($bytes1)
$bytes2 = New-Object byte[] 32; $rng.GetBytes($bytes2)
$hmacKey = [BitConverter]::ToString($bytes1).Replace("-", "").ToLower()
$apiClientKey = [BitConverter]::ToString($bytes2).Replace("-", "").ToLower()

az keyvault secret set --vault-name $kvName --name "document-signing-key" --value $hmacKey --output none
Assert-LastExitCode "set document-signing-key"
az keyvault secret set --vault-name $kvName --name "api-client-key" --value $apiClientKey --output none
Assert-LastExitCode "set api-client-key"

Write-Host "[5/5] Publishing Azure Functions Python code (Oryx remote build)..." -ForegroundColor Cyan
$zipPath = Join-Path $env:TEMP "$funcName-src.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
Compress-Archive -Path "$PSScriptRoot\..\src\*" -DestinationPath $zipPath -Force
az functionapp deployment source config-zip `
    --resource-group $ResourceGroup `
    --name $funcName `
    --src $zipPath `
    --build-remote true `
    --timeout 300
Assert-LastExitCode "az functionapp deployment source config-zip"

Write-Host "`nDeployment complete!" -ForegroundColor Green
Write-Host "  Function App     : $funcName"
Write-Host "  Function App URL : $funcUrl"
Write-Host "  Key Vault        : $kvName"
Write-Host "  Storage Account  : $storageName"
Write-Host "  App Insights     : $appInsightsName"
