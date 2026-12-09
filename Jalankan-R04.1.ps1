[CmdletBinding()]
param(
    [ValidateRange(1024, 65535)]
    [int]$Port = 8508,
    [switch]$Install,
    [switch]$Test
)

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath 'app.py' -PathType Leaf)) {
        throw 'Ekstrak seluruh ZIP terlebih dahulu. app.py harus berada satu folder dengan skrip ini.'
    }

    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    $installDependencies = $Install.IsPresent
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
            throw 'Python Launcher belum ditemukan. Pasang Python 3.13, lalu jalankan skrip lagi.'
        }
        & py -3.13 -m venv .venv
        if ($LASTEXITCODE -ne 0) {
            throw 'Lingkungan Python 3.13 gagal dibuat. Periksa versi yang terpasang dengan py --list.'
        }
        $installDependencies = $true
    }

    if ($installDependencies) {
        & $python -m pip install -r requirements.txt
        if ($LASTEXITCODE -ne 0) {
            throw 'Instalasi gagal. Periksa pesan pip, lalu coba lagi dengan opsi -Install.'
        }
    }

    if ($Test) {
        & $python -m unittest discover -s tests -v
        if ($LASTEXITCODE -ne 0) {
            throw 'Ada pengujian yang gagal. Periksa hasil di atas.'
        }
        return
    }

    Write-Host "Dashboard R04.1 Final akan tersedia di http://127.0.0.1:$Port"
    & $python -m streamlit run app.py --server.address 127.0.0.1 --server.port $Port
    if ($LASTEXITCODE -ne 0) {
        throw 'Streamlit berhenti dengan kesalahan. Gunakan -Install jika dependensi belum lengkap.'
    }
}
finally {
    Pop-Location
}
