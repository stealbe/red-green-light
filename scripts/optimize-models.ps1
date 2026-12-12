# Prepares the 3D models for the landing page: takes the Blender exports WITH the exploded-view
# animation (design/blender/explode/out, made by export_explode.py from rlgl_explode.blend, which
# itself is built from the models in design/blender/web) and writes web-sized copies into
# apps/web/landing/public/models.
#
#   .\scripts\optimize-models.ps1
#   .\scripts\optimize-models.ps1 -Out C:\somewhere\else      # to look at the result first
#
# What it does (the scene graph, the node and material names and the animation stay as they are,
# the page finds parts by name): dedup, prune, textures to WebP, geometry quantised and
# meshopt-compressed. 4-8 MB become 1-2 MB. Needs Node.js and the internet on the first run: the
# tools (gltf-transform, sharp, meshoptimizer) are installed once into a cache folder in your temp
# directory.
# Afterwards:  npm run test   (in apps/web; checks the names and the animation the page relies on;
# RLGL_MODELS_DIR=<folder> points the test at a -Out folder before it replaces the shipped files)
param(
    [string]$Source = (Join-Path $PSScriptRoot "..\design\blender\explode\out"),
    [string]$Previews = (Join-Path $PSScriptRoot "..\design\blender\web\previews"),
    [string]$Out = (Join-Path $PSScriptRoot "..\apps\web\landing\public\models")
)

$ErrorActionPreference = "Stop"
$Source = (Resolve-Path $Source).Path
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path

# The tools live in a cache that survives between runs.
$Tools = Join-Path ([IO.Path]::GetTempPath()) "rlgl-gltf-transform"
$Cli = Join-Path $Tools "node_modules\@gltf-transform\cli\bin\cli.js"
if (-not (Test-Path $Cli)) {
    New-Item -ItemType Directory -Force $Tools | Out-Null
    npm install --prefix $Tools --no-audit --no-fund "@gltf-transform/cli@4" sharp meshoptimizer
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $Cli)) { throw "Could not install gltf-transform" }
}

function Invoke-GltfTransform {
    node $Cli $args
    if ($LASTEXITCODE -ne 0) { throw "gltf-transform $($args[0]) failed" }
}

$Work = Join-Path ([IO.Path]::GetTempPath()) ("rlgl-models-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force $Work | Out-Null

try {
    foreach ($name in "rx", "tx") {
        $in = Join-Path $Source "rlgl_$name.glb"
        if (-not (Test-Path $in)) { throw "Not found: $in" }
        $a = Join-Path $Work "$name.1.glb"
        $b = Join-Path $Work "$name.2.glb"
        $c = Join-Path $Work "$name.3.glb"
        $final = Join-Path $Out "rlgl_$name.glb"

        Invoke-GltfTransform dedup $in $a
        Invoke-GltfTransform prune $a $b
        Invoke-GltfTransform webp $b $c --quality 85
        Invoke-GltfTransform meshopt $c $final --level high

        "{0}: {1:N1} MB -> {2:N1} MB" -f "rlgl_$name.glb", ((Get-Item $in).Length / 1MB), ((Get-Item $final).Length / 1MB)
    }

    # The stand-in pictures (shown while the models load, or when 3D is off) are the Blender previews.
    $previews = $Previews
    $script = Join-Path $Work "posters.cjs"
    @'
const sharp = require(process.argv[2]);
const [src, out] = [process.argv[3], process.argv[4]];
(async () => {
  for (const name of ["rx_hero", "rx_inside", "tx_hero"]) {
    const input = require("path").join(src, name + ".png");
    if (!require("fs").existsSync(input)) { console.log(name + ": not found in " + src + ", kept as it was"); continue; }
    const target = require("path").join(out, name + ".webp");
    await sharp(input).resize({ width: 1400, height: 1400, fit: "inside", withoutEnlargement: true }).webp({ quality: 80 }).toFile(target);
    console.log(name + ".webp: " + (require("fs").statSync(target).size / 1024).toFixed(0) + " KB");
  }
})().catch((e) => { console.error(e); process.exit(1); });
'@ | Set-Content $script -Encoding utf8
    node $script (Join-Path $Tools "node_modules\sharp") $previews $Out
    if ($LASTEXITCODE -ne 0) { throw "Could not convert the preview pictures" }
}
finally {
    Remove-Item $Work -Recurse -Force -ErrorAction SilentlyContinue
}
