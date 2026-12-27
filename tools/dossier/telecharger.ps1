# Télécharge ce qui manque chez Hugging Face, puis range chaque fichier à sa place. Relançable : rien n'est refait.
$base = Split-Path -Parent $PSScriptRoot
$tmp = Join-Path $PSScriptRoot "telechargements"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$files = @(
  @('Reconnaissance vocale\Parakeet v3 complet (recommandé)\encoder.onnx', 41838346, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3/resolve/main/encoder.onnx'),
  @('Reconnaissance vocale\Parakeet v3 complet (recommandé)\encoder.weights', 2435420160, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3/resolve/main/encoder.weights'),
  @('Reconnaissance vocale\Parakeet v3 complet (recommandé)\decoder.onnx', 47233744, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3/resolve/main/decoder.onnx'),
  @('Reconnaissance vocale\Parakeet v3 complet (recommandé)\joiner.onnx', 25286331, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3/resolve/main/joiner.onnx'),
  @('Reconnaissance vocale\Parakeet v3 complet (recommandé)\tokens.txt', 93939, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3/resolve/main/tokens.txt'),
  @('Reconnaissance vocale\Parakeet v3 allégé\encoder.int8.onnx', 652000000, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/resolve/main/encoder.int8.onnx'),
  @('Reconnaissance vocale\Parakeet v3 allégé\decoder.int8.onnx', 11800000, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/resolve/main/decoder.int8.onnx'),
  @('Reconnaissance vocale\Parakeet v3 allégé\joiner.int8.onnx', 6360000, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/resolve/main/joiner.int8.onnx'),
  @('Reconnaissance vocale\Parakeet v3 allégé\tokens.txt', 93900, 'https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/resolve/main/tokens.txt'),
  @('Reconnaissance vocale\Whisper small\small-encoder.int8.onnx', 112000000, 'https://huggingface.co/csukuangfj/sherpa-onnx-whisper-small/resolve/main/small-encoder.int8.onnx'),
  @('Reconnaissance vocale\Whisper small\small-decoder.int8.onnx', 262000000, 'https://huggingface.co/csukuangfj/sherpa-onnx-whisper-small/resolve/main/small-decoder.int8.onnx'),
  @('Reconnaissance vocale\Whisper small\small-tokens.txt', 817000, 'https://huggingface.co/csukuangfj/sherpa-onnx-whisper-small/resolve/main/small-tokens.txt'),
  @('Reconnaissance vocale\Whisper large-v3-turbo\turbo-encoder.int8.onnx', 674716297, 'https://huggingface.co/csukuangfj/sherpa-onnx-whisper-turbo/resolve/main/turbo-encoder.int8.onnx'),
  @('Reconnaissance vocale\Whisper large-v3-turbo\turbo-decoder.int8.onnx', 361080764, 'https://huggingface.co/csukuangfj/sherpa-onnx-whisper-turbo/resolve/main/turbo-decoder.int8.onnx'),
  @('Reconnaissance vocale\Whisper large-v3-turbo\turbo-tokens.txt', 816730, 'https://huggingface.co/csukuangfj/sherpa-onnx-whisper-turbo/resolve/main/turbo-tokens.txt'),
  @('Reconnaissance vocale\SenseVoice (chinois, japonais, coréen)\model.int8.onnx', 239233841, 'https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/model.int8.onnx'),
  @('Reconnaissance vocale\SenseVoice (chinois, japonais, coréen)\tokens.txt', 315894, 'https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/tokens.txt'),
  @('Reconnaissance vocale\Calage des paroles (anglais)\model_int8.onnx', 1303007, 'https://huggingface.co/onnx-community/parakeet-ctc-0.6b-ONNX/resolve/main/onnx/model_int8.onnx'),
  @('Reconnaissance vocale\Calage des paroles (anglais)\model_int8.onnx_data', 610974468, 'https://huggingface.co/onnx-community/parakeet-ctc-0.6b-ONNX/resolve/main/onnx/model_int8.onnx_data'),
  @('Reconnaissance vocale\Calage des paroles (anglais)\tokenizer.json', 412363, 'https://huggingface.co/onnx-community/parakeet-ctc-0.6b-ONNX/resolve/main/tokenizer.json'),
  @('Séparation voix-musique\MDX-NET (Ultimate Vocal Remover)\UVR-MDX-NET-Voc_FT.onnx', 66762795, 'https://huggingface.co/k2-fsa/sherpa-onnx-models/resolve/main/source-separation-models/UVR-MDX-NET-Voc_FT.onnx'),
  @('Rédaction des réponses\Qwen3.5 2B\Qwen3.5-2B-Q4_K_M.gguf', 1280835840, 'https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/resolve/f6d5376be1edb4d416d56da11e5397a961aca8ae/Qwen3.5-2B-Q4_K_M.gguf'),
  @('Rédaction des réponses\Qwen3.5 4B\Qwen3.5-4B-Q4_K_M.gguf', 2740937888, 'https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/Qwen3.5-4B-Q4_K_M.gguf'),
  @('Compréhension de l''image\Images des vidéos (avec Qwen3.5 4B)\mmproj-F16.gguf', 672423616, 'https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/mmproj-F16.gguf')
)
$k = 0; $missing = 0
foreach ($x in $files) {
  $k++; $dest = Join-Path $base $x[0]
  if (Test-Path -LiteralPath $dest) { continue }
  Write-Host ("[{0}/{1}] {2}" -f $k, $files.Count, $x[0])
  $part = Join-Path $tmp ("{0}.part" -f $k)
  & curl.exe -L --fail --retry 5 -C - -o $part $x[2]
  $ok = ($LASTEXITCODE -eq 0) -and (Test-Path -LiteralPath $part) -and ((Get-Item -LiteralPath $part).Length -ge $x[1] * 0.98)
  if ($ok) { New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null; Move-Item -LiteralPath $part -Destination $dest } else { $missing++; Write-Host "  pas fini : relance ce programme" }
}
if ($missing -eq 0) { Write-Host "Tout est là." } else { Write-Host ("Il manque encore {0} fichier(s) : relance ce programme." -f $missing) }
