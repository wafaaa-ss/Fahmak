# Optional Windows-only native Excel verification. No background server is kept.
$ErrorActionPreference = 'Stop'
$aiRoot = Split-Path $PSScriptRoot -Parent
$previewDirectory = Join-Path $env:LOCALAPPDATA 'Fahmak\phase1-verification'
New-Item -ItemType Directory -Force -Path $previewDirectory | Out-Null
$bookPath = Join-Path $aiRoot 'data\Fahmak_Dataset_Review.xlsx'
$aiPython = Join-Path $env:LOCALAPPDATA 'Fahmak\venvs\ai\Scripts\python.exe'
$preflightText = & $aiPython (Join-Path $aiRoot 'scripts\import_reviews.py') --workbook $bookPath --dry-run
if ($LASTEXITCODE -ne 0) { throw 'Review integrity preflight failed; Excel was not opened.' }
$preflight = ($preflightText -join "`n") | ConvertFrom-Json
if ($preflight.pending -ne 400 -or $preflight.human_or_expert_rows -ne 0) { throw 'Only a pristine pilot workbook may be checked.' }
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false
$book = $null
try {
    $book = $excel.Workbooks.Open($bookPath, 0, $false)
    $excel.CalculateFullRebuild()
    $stats = $book.Worksheets.Item('Statistics')
    if ($stats.Range('B2').Value2 -ne 400 -or $stats.Range('B6').Value2 -ne 400 -or $stats.Range('B3').Value2 -ne 0 -or $stats.Range('B8').Value2 -ne 0 -or $stats.Range('B11').Value2 -ne 0) {
        throw 'Expected pristine pilot workbook with 400 pending, zero human/expert examples; nothing saved.'
    }
    $review = $book.Worksheets.Item('Person_1_Review')
    $review.Range('G2').Value2 = 'TRUE'
    $review.Range('H2').Value2 = 'TEMP_TEST_REVIEWER'
    $review.Range('I2').Value2 = 'approved'
    $human = $book.Worksheets.Item('Human_Collection_1')
    $human.Range('B2').Value2 = 'سؤال مؤقت لاختبار الإحصاءات فقط؟'
    $human.Range('C2').Value2 = 'PAIN_PRESENCE'
    $human.Range('E2').Value2 = 'human'
    $excel.CalculateFullRebuild()
    if ($stats.Range('B3').Value2 -ne 1 -or $stats.Range('B6').Value2 -ne 399 -or [math]::Abs($stats.Range('B7').Value2 - 0.0025) -gt 0.0000001 -or $stats.Range('B8').Value2 -ne 1 -or [math]::Abs($stats.Range('B10').Value2 - 0.005) -gt 0.0000001 -or $stats.Range('B18').Value2 -ne 1 -or $stats.Range('C21').Value2 -ne 1) {
        throw 'Dynamic dashboard recalculation failed; temporary edits will not be saved.'
    }
    $review.Range('G2').Value2 = 'FALSE'
    $null = $review.Range('H2').ClearContents()
    $review.Range('I2').Value2 = 'pending'
    $null = $human.Range('B2:C2').ClearContents()
    $null = $human.Range('E2').ClearContents()
    $excel.CalculateFullRebuild()
    if ($stats.Range('B3').Value2 -ne 0 -or $stats.Range('B6').Value2 -ne 400 -or $stats.Range('B8').Value2 -ne 0 -or $stats.Range('B10').Value2 -ne 0) { throw 'Restored dashboard mismatch; nothing saved.' }
    foreach ($cell in $stats.UsedRange) {
        if ($cell.Text -match '^#(REF!|DIV/0!|VALUE!|NAME\?|N/A|NUM!|NULL!)') { throw "Excel formula error: $($cell.Address())" }
    }
    foreach ($sheet in $book.Worksheets) {
        $endColumn = [Math]::Min($sheet.UsedRange.Columns.Count,12)
        $area = $sheet.Range($sheet.Cells.Item(1,1), $sheet.Cells.Item([Math]::Min(5,$sheet.UsedRange.Rows.Count),$endColumn)).Address()
        $sheet.PageSetup.PrintArea = $area
        $sheet.PageSetup.Zoom = $false
        $sheet.PageSetup.FitToPagesWide = 1
        $sheet.PageSetup.FitToPagesTall = 1
    }
    $book.ExportAsFixedFormat(0, (Join-Path $previewDirectory 'workbook_preview.pdf'))
    foreach ($sheet in $book.Worksheets) { $sheet.PageSetup.PrintArea = ''; $sheet.PageSetup.FitToPagesTall = $false }
    $book.Save()
    Write-Output 'Native Excel baseline, dynamic review and collection formulas, restoration, error scan and PDF export: PASS'
} finally {
    if ($null -ne $book) { $book.Close($false) }
    $excel.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($excel) | Out-Null
}
Write-Output $previewDirectory
