param(
    [ValidateSet("on", "off")]
    [string]$Mode = "on"
)
if ($Mode -eq "on") {
    Write-Host "Activez scenariul controlat de defect (FAULT_MODE=error)..."
    helm upgrade popcorn ./helm/popcorn -n popcorn -f helm/popcorn/values-incident.yaml
} else {
    Write-Host "Dezactivez defectul si revin la configuratia normala..."
    helm upgrade popcorn ./helm/popcorn -n popcorn -f helm/popcorn/values-demo.yaml
}