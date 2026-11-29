# Loaded inside the test process. Never capture desktop or another process.
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
function Save-TestFailureEvidence {
 param($Failure)
 if(!$env:NONGDUOC_EVIDENCE_DIR){return}
 try {
  $folder=$env:NONGDUOC_EVIDENCE_DIR
  [void][IO.Directory]::CreateDirectory($folder)
  $key=[Runtime.CompilerServices.RuntimeHelpers]::GetHashCode($Failure.Exception.GetBaseException()).ToString('x')
  if($env:NONGDUOC_EVIDENCE_TERMINAL -eq '1') {
   [IO.File]::WriteAllText((Join-Path $folder 'terminal-error.id'),$key)
  }
  $prefix=$key+'_'+[DateTime]::UtcNow.ToString('HHmmss_fffffff')+'_'+[Guid]::NewGuid().ToString('N').Substring(0,6)
  $details="ERROR: $Failure`r`n$($Failure.InvocationInfo.PositionMessage)`r`n$($Failure.ScriptStackTrace)"
  $forms=New-Object Collections.ArrayList
  for($level=0;$level -lt 12;$level++) {
   try {$variables=Get-Variable -Scope $level -ErrorAction Stop} catch {break}
   foreach($variable in $variables) {
    if($variable.Value -is [Windows.Forms.Form]) {
     $form=$variable.Value
     if(!$form.IsDisposed -and !$form.Disposing -and $form.GetType().FullName.StartsWith('CuahangNongduoc.') -and !$forms.Contains($form)) {
      [void]$forms.Add($form)
     }
    }
   }
  }
  if($forms.Count -eq 0){$details+="`r`nNO_FORM: no live application form; no screenshot captured."}
  foreach($form in $forms) {
   $bitmap=$null
   try {
    if($form.Width -le 0 -or $form.Height -le 0){continue}
    $bitmap=New-Object Drawing.Bitmap($form.Width,$form.Height)
    $rectangle=New-Object Drawing.Rectangle(0,0,$form.Width,$form.Height)
    # Preserve failing state: no Show, Activate, resize or message-pump calls.
    $form.DrawToBitmap($bitmap,$rectangle)
    $name=$form.GetType().Name -replace '[^A-Za-z0-9_-]','_'
    $path=Join-Path $folder ($prefix+'_'+$name+'.png')
    $bitmap.Save($path,[Drawing.Imaging.ImageFormat]::Png)
    $details+="`r`nFORM: $name | Title=$($form.Text) | Size=$($form.Size) | Visible=$($form.Visible) | Image=$path"
   } catch {$details+="`r`nFORM_CAPTURE_ERROR: $($_.Exception.Message)"}
   finally {if($bitmap){$bitmap.Dispose()}}
  }
  [IO.File]::WriteAllText((Join-Path $folder ($prefix+'.txt')),$details,[Text.Encoding]::UTF8)
 } catch {Write-Warning ('Cannot record failure evidence: '+$_.Exception.Message)}
}
