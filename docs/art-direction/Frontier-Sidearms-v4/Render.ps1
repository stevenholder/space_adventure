$ErrorActionPreference='Stop'
Add-Type -TypeDefinition (Get-Content -Raw "$PSScriptRoot/Studio.cs")
Add-Type -AssemblyName PresentationCore
Set-Location $PSScriptRoot
[xml]$svg=Get-Content -Raw Sidearms.svg
$colors=@{}
foreach($g in $svg.svg.defs.linearGradient){
$b=[Windows.Media.LinearGradientBrush]::new()
$b.EndPoint=[Windows.Point]::new(0,1)
foreach($st in $g.stop){$b.GradientStops.Add([Windows.Media.GradientStop]::new([Windows.Media.ColorConverter]::ConvertFromString($st.'stop-color'),[double]$st.offset))}
$colors["url(#$($g.id))"]=$b}
function Get-ArtBrush($c){if($colors[$c]){return $colors[$c]};if($c -ne 'none'){return [Windows.Media.BrushConverter]::new().ConvertFromString($c)}}
function Write-ArtShapes($parent){foreach($e in $parent.ChildNodes){
switch($e.LocalName){
'path' {$pen=$null;if($e.stroke -ne 'none'){$pen=[Windows.Media.Pen]::new((Get-ArtBrush $e.stroke),[double]$e.'stroke-width')};$brush=Get-ArtBrush $e.fill
if($mask){
if($parent.LocalName -ne 'g'){continue}
if($e.d -match '^M(171 71|307 95|310 60|85 96|362 308|103 85|312 113|339 67|342 71|345 75|94 73|147 105|82 64|72 57|289 119|54 74|38 81|74 91|337 299|347 17|360 19|367 21|372 23|376 25|380 27|382 29)'){continue}
$script:id++
$mat=1+@('url(#dark)','url(#metal)','url(#gold)','url(#pearl)','url(#teal)','url(#red)','url(#wrap)','url(#blue)').IndexOf($e.fill)
if($mat -eq 0){$mat=9}
$mb=[Windows.Media.SolidColorBrush]::new([Windows.Media.Color]::FromRgb($mat,0,$script:id))
if($brush){$brush=$mb}
if($pen){$pen.Brush=$mb}
}
$dc.DrawGeometry($brush,$pen,[Windows.Media.Geometry]::Parse($e.d))}
'g' {$null=$e.transform -match 'translate\((\d+) (\d+)';$dc.PushTransform([Windows.Media.TranslateTransform]::new($Matches[1],$Matches[2]));Write-ArtShapes $e;$dc.Pop()}
'text' {if($mask){continue};$ft=[Windows.Media.FormattedText]::new($e.InnerText,[cultureinfo]::InvariantCulture,[Windows.FlowDirection]::LeftToRight,[Windows.Media.Typeface]::new('Arial Bold'),[double]$e.'font-size',(Get-ArtBrush $e.fill),1.0);$dc.DrawText($ft,[Windows.Point]::new([double]$e.x,([double]$e.y-$ft.Baseline)))}
}}}

$scale=3
$w=1500*$scale
$h=610*$scale
foreach($mask in @($false,$true)){
$id=0
$v=[Windows.Media.DrawingVisual]::new()
if($mask){[Windows.Media.RenderOptions]::SetEdgeMode($v,[Windows.Media.EdgeMode]::Aliased)}
$dc=$v.RenderOpen()
$dc.PushTransform([Windows.Media.ScaleTransform]::new($scale,$scale))
Write-ArtShapes $svg.svg
$dc.Pop()
$dc.Close()
$rt=[Windows.Media.Imaging.RenderTargetBitmap]::new($w,$h,96,96,[Windows.Media.PixelFormats]::Pbgra32)
$rt.Render($v)
$buf=[byte[]]::new($w*$h*4)
$rt.CopyPixels($buf,$w*4,0)
if(!$mask){$color=$buf}
}
[Studio]::Render($color,$buf,$w,$h,$scale)
$src=[Windows.Media.Imaging.BitmapSource]::Create($w,$h,96,96,[Windows.Media.PixelFormats]::Pbgra32,$null,$color,$w*4)
foreach($factor in @(1,0.33333333,0.12)){
$enc=[Windows.Media.Imaging.PngBitmapEncoder]::new()
$img=[Windows.Media.Imaging.TransformedBitmap]::new($src,[Windows.Media.ScaleTransform]::new($factor,$factor))
$enc.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($img))
$name=if($factor -eq 1){'Material-study'}elseif($factor -gt .2){'Compare'}else{'Thumbnail'}
$file=[IO.File]::Create("$PWD/$name.png")
try{$enc.Save($file)}finally{$file.Close()}
}
