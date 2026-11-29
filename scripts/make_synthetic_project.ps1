# Builds projects/demo-synthetic: two 2160x3840 30 fps "takes" with Windows TTS speech over a
# moving test pattern (with a frame counter, so cuts are visible). For pipeline tests only:
# there is no face, so face detection is expected to find nothing and crops fall back to centre.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$root = "projects/demo-synthetic"
New-Item -ItemType Directory -Force -Path "$root/raw", ".cache/samples" | Out-Null
if (-not (Test-Path "$root/brief.yaml")) { Copy-Item projects/_template/brief.yaml "$root/brief.yaml" }
(Get-Content "$root/brief.yaml") -replace '^speech_language: te.*', 'speech_language: en' `
    -replace '^caption_mode: te-script.*', 'caption_mode: english' | Set-Content -Encoding utf8 "$root/brief.yaml"

if (-not (Test-Path .cache/samples/tts_english_60s.wav)) { & powershell -NoProfile -File scripts/make_speech_sample.ps1 }

Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SetOutputToWaveFile((Resolve-Path .cache/samples).Path + "\retake.wav")
$synth.Speak("Most people think editing a reel takes hours. Um, sorry. Most people think editing a reel takes hours. It does not have to.")
$synth.Dispose()

$takes = @(
    @{ wav = ".cache/samples/retake.wav"; out = "$root/raw/take1.mp4"; pattern = "testsrc2" },
    @{ wav = ".cache/samples/tts_english_60s.wav"; out = "$root/raw/take2.mp4"; pattern = "smptehdbars" }
)
foreach ($t in $takes) {
    ffmpeg -y -v error -f lavfi -i "$($t.pattern)=s=2160x3840:r=30" -i $t.wav -shortest `
        -c:v libx264 -preset ultrafast -crf 32 -pix_fmt yuv420p -c:a aac -b:a 128k $t.out
    Write-Output "made $($t.out)"
}
