param([Parameter(Mandatory=$true)][string]$InputDeck,[Parameter(Mandatory=$true)][string]$OutputDir)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$app=$null; $deck=$null; $owned=$false
try {
    try { $app=[Runtime.InteropServices.Marshal]::GetActiveObject('PowerPoint.Application') }
    catch { $app=New-Object -ComObject PowerPoint.Application; $owned=$true }
    $resolved=[IO.Path]::GetFullPath($InputDeck)
    $target=[IO.Path]::GetFullPath($OutputDir)
    [IO.Directory]::CreateDirectory($target)|Out-Null
    $deck=$app.Presentations.Open($resolved,-1,0,0)
    $pdf=Join-Path $target ([IO.Path]::GetFileNameWithoutExtension($resolved)+'.pdf')
    $deck.SaveAs($pdf,32)
    $images=@(); $overflow=@(); $fonts=@()
    foreach ($slide in $deck.Slides) {
        $path=Join-Path $target ('slide_{0:D2}.png' -f $slide.SlideIndex)
        $slide.Export($path,'PNG',1920,[int](1920*$deck.PageSetup.SlideHeight/$deck.PageSetup.SlideWidth))
        $images+=$path
        foreach ($shape in $slide.Shapes) {
            if ($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1) {
                $range=$shape.TextFrame2.TextRange
                $fonts+=[string]$range.Font.Name
                if ($range.BoundTop -lt $shape.Top-2 -or $range.BoundLeft -lt $shape.Left-2 -or $range.BoundTop+$range.BoundHeight -gt $shape.Top+$shape.Height+2 -or $range.BoundLeft+$range.BoundWidth -gt $shape.Left+$shape.Width+2) {
                    $overflow+=@{slide=$slide.SlideIndex;shape=$shape.Name}
                }
            }
        }
    }
    @{renderer='powerpoint';native_export=$true;pdf=$pdf;preview_png=$images;slide_count=$deck.Slides.Count;text_overflow=$overflow;fonts=@($fonts|Sort-Object -Unique)}|ConvertTo-Json -Depth 6 -Compress
} finally {
    if ($null -ne $deck) { $deck.Close(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($deck) }
    if ($null -ne $app) { if ($owned) {$app.Quit()}; [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app) }
}
