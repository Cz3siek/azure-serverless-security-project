<#
.SYNOPSIS
    Deletes the entire project resource group to prevent ongoing Azure costs after demo/grading.
#>
param(
    [string]$ResourceGroup = "rg-wsb-serverless-azure"
)

$ErrorActionPreference = "Stop"
Write-Host "Deleting resource group '$ResourceGroup' (async)..." -ForegroundColor Yellow
az group delete --name $ResourceGroup --yes --no-wait
Write-Host "Deletion initiated. Verify in Azure Portal after 2-3 minutes." -ForegroundColor Green
