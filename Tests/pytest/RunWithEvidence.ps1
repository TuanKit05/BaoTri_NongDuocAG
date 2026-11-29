param([string]$TestScript,[string]$ProjectRoot,[string]$AssemblyPath='',[string]$EvidenceDirectory='')
$ErrorActionPreference='Stop'
$env:NONGDUOC_EVIDENCE_DIR=$EvidenceDirectory
$env:NONGDUOC_EVIDENCE_TERMINAL='0'
. (Join-Path $PSScriptRoot 'CaptureFailure.ps1')
# Instrument only scripts in the disposable project. Capture before finally disposes forms.
$testRoot=[IO.Path]::GetFullPath((Join-Path $ProjectRoot 'Tests'))
$originalRoot=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if([IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\') -eq [IO.Path]::GetFullPath($originalRoot).TrimEnd('\')) {throw 'Never instrument the original project. Use a disposable copy.'}
$scriptPath=[IO.Path]::GetFullPath($TestScript)
if(!$scriptPath.StartsWith($testRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {throw 'Test script must be inside the isolated project.'}
foreach($file in Get-ChildItem -LiteralPath $testRoot -Filter '*.ps1') {
 $tokens=$null;$parseErrors=$null
 $ast=[Management.Automation.Language.Parser]::ParseFile($file.FullName,[ref]$tokens,[ref]$parseErrors)
 if($parseErrors.Count){throw ('Cannot instrument '+$file.Name+': '+$parseErrors[0].Message)}
 $source=[IO.File]::ReadAllText($file.FullName)
 $insertions=@()
 foreach($node in $ast.FindAll({param($n) $n -is [Management.Automation.Language.TryStatementAst]},$true)) {
  if($null -eq $node.Finally){continue}
  if(@($node.CatchClauses | Where-Object {$_.IsCatchAll}).Count){continue}
  $end=if($node.CatchClauses.Count){$node.CatchClauses[-1].Extent.EndOffset}else{$node.Body.Extent.EndOffset}
  $insertions+=@{Offset=$end;Text=' catch { Save-TestFailureEvidence $_; throw } '}
 }
 foreach($insertion in $insertions | Sort-Object {$_.Offset} -Descending) {
  $source=$source.Insert($insertion.Offset,$insertion.Text)
 }
 [IO.File]::WriteAllText($file.FullName,$source,(New-Object Text.UTF8Encoding($true)))
}
try {
 $parameters=@{ProjectRoot=$ProjectRoot}
 if($AssemblyPath){$parameters.AssemblyPath=$AssemblyPath}
 & $scriptPath @parameters
} catch {
 $env:NONGDUOC_EVIDENCE_TERMINAL='1'
 Save-TestFailureEvidence $_
 throw
}
