# Speech with ground-truth word timings: the Windows synthesizer reports the audio position of
# every word it speaks (SpeakProgress). Used to measure word-timestamp accuracy of ASR engines.
# Writes <out>.wav and <out>.words.json ([{text, start}] in seconds).
param([string]$Out = ".cache/samples/tts_truth")
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$text = @"
Most people think editing a reel takes hours. It does not have to. Here is the workflow I use every week.
I film every line twice, and I keep the camera completely still. The software listens to every take and finds the cleanest one.
It removes the pauses, the breaths, and the false starts. I read the plan before anything is rendered.
If the hook is weak, I fix the plan, not the timeline. The captions appear one or two words at a time.
I add one small zoom when the idea changes. Finally, I check the first two seconds. That is the whole system.
"@
$dir = Split-Path -Parent $Out
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$full = (Resolve-Path -LiteralPath $dir).Path + "\" + (Split-Path -Leaf $Out)
$words = New-Object System.Collections.Generic.List[object]
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.add_SpeakProgress({ param($s, $e) $words.Add([pscustomobject]@{ text = $e.Text; start = $e.AudioPosition.TotalSeconds }) })
# AudioPosition is reported on a 16 kHz clock; write 16 kHz audio so the two time scales match
# (at the default 22.05 kHz every position comes out 22050/16000 too late).
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$synth.SetOutputToWaveFile("$full.wav", $fmt)
$synth.Speak($text)
$synth.Dispose()
$words | ConvertTo-Json | Set-Content -Encoding utf8 "$full.words.json"
Write-Output "Wrote $Out.wav with $($words.Count) word timings"
