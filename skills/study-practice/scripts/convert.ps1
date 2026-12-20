param([string]$Source,[string]$Target,[string]$Engine)
$ErrorActionPreference='Stop'
$app=New-Object -ComObject $Engine
$pres=$null
$previous=$null
try {
  $previous=$app.AutomationSecurity
  $app.AutomationSecurity=3
  $pres=$app.Presentations.Open($Source,-1,0,0)
  $pres.SaveAs($Target,32)
} finally {
  if ($null -ne $pres){$pres.Close()}
  if ($null -ne $previous){$app.AutomationSecurity=$previous}
  [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
