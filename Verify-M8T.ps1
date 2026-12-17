# Windows PowerShell 5.1 or PowerShell 7 on Windows. No extraction or device access.
[CmdletBinding()]
param([Parameter(Position=0)][string]$Zip)

$ErrorActionPreference = 'Stop'
# Project measurement of the international download, not a vendor attestation.
$ExpectedBytes = [long]1269452465
$ExpectedHash = '035008eab39666a3c26843aee2fa1dc339ec9df5d9246a89d6a6525f81f53df2'
$Title = 'M8T V1.76 - Offline verification'
$ChooseFile = -not $PSBoundParameters.ContainsKey('Zip')
$Code = 2

try {
    if ($ChooseFile) {
        Add-Type -AssemblyName System.Windows.Forms
        $Picker = [System.Windows.Forms.OpenFileDialog]::new()
        try {
            $Picker.Title = 'Select the original Shanling M8T V1.76 international firmware ZIP'
            $Picker.Filter = 'Firmware ZIP (*.zip)|*.zip'
            $Picker.RestoreDirectory = $true
            if ($Picker.ShowDialog() -ne 'OK') { exit 2 }
            $Zip = $Picker.FileName
        } finally {
            $Picker.Dispose()
        }
    }

    $Full = [IO.Path]::GetFullPath([IO.Path]::Combine((Get-Location).ProviderPath, $Zip))
    if ([IO.Path]::GetExtension($Full) -ne '.zip' -or [IO.Path]::GetFileName($Full) -like 'M8T-Toolkit*') {
        $Message = 'Select the original M8T V1.76 firmware ZIP. Exclude toolkit files.'
    } elseif ($Full.StartsWith('\\') -or [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Full)).DriveType -eq 'Network') {
        $Message = 'Choose a local file.'
    } else {
        $Stream = [IO.File]::Open($Full, 'Open', 'Read', 'Read')
        try {
            $Size = $Stream.Length
            if ($Size -ne $ExpectedBytes) {
                $Message = "MISMATCH  $Size bytes (expected $ExpectedBytes)."
                $Code = 1
            } else {
                $SHA = [Security.Cryptography.SHA256]::Create()
                try {
                    $Hash = [BitConverter]::ToString($SHA.ComputeHash($Stream)).Replace('-', '').ToLowerInvariant()
                } finally {
                    $SHA.Dispose()
                }
                if ($Stream.Position -ne $ExpectedBytes -or $Stream.Length -ne $ExpectedBytes) {
                    $Message = 'Read interrupted. Check the completed download again.'
                } elseif ($Hash -ne $ExpectedHash) {
                    $Message = "MISMATCH  SHA-256 $Hash"
                    $Code = 1
                } else {
                    $Message = "MATCH  M8T V1.76 international reference`n$Size bytes`nSHA-256 $Hash`nProject measurement only. This does not verify a vendor signature."
                    $Code = 0
                }
            }
        } finally {
            $Stream.Dispose()
        }
    }
} catch {
    $Message = 'Unable to verify. Check the local ZIP path and read permissions.'
    $Code = 2
}
Write-Output $Message
if ($ChooseFile) {
    [void][System.Windows.Forms.MessageBox]::Show($Message, $Title)
}
exit $Code
