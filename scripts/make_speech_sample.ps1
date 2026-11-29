# Makes a ~60 s English speech sample with the built-in Windows voice, for timing
# speech-to-text engines before real golden clips exist. Speed and GPU memory depend on
# audio length, not on who speaks, so this is valid for benchmarks. It is NOT valid for
# judging accuracy: use your own Telugu/English recordings for that.
param(
    [string]$Out = ".cache/samples/tts_english_60s.wav"
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech

$text = @"
Most people think editing a reel takes hours. It does not have to. Here is the workflow I use every week.
First, I film every line twice, sometimes three times, and I keep the camera completely still.
Second, the software listens to every take and finds the cleanest one. It removes the pauses, the breaths, and the false starts.
Third, I read the plan before anything is rendered. If the hook is weak, I fix the plan, not the timeline.
Fourth, the captions appear one or two words at a time, and the important word is highlighted.
Fifth, I add one small zoom when the idea changes, never just because a timer says so.
Finally, I check the first two seconds. If they do not make you stop scrolling, nothing else matters.
That is the whole system. Film carefully, let the machine do the boring part, and keep your judgement for the story.
If this was useful, follow for the next one, where I show the exact settings I use for Telugu captions.
"@

$dir = Split-Path -Parent $Out
if ($dir) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.Rate = 0
$synth.SetOutputToWaveFile((Resolve-Path -LiteralPath $dir).Path + "\" + (Split-Path -Leaf $Out))
$synth.Speak($text)
$synth.Dispose()
Write-Output "Wrote $Out"
