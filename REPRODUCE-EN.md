# Reproduction Commands (matching README §10)

> 🌐 **English** | [中文版](REPRODUCE.md)

All commands run under **Windows 11 IoT LTSC + PowerShell**; the machine paths below are from the test machine — replace them with your own when reproducing:

```
<LLAMA_DIR> = C:\softwares\llama.cpp        # directory holding llama-server.exe and api.key
<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4   # directory holding the 3 .gguf files
<WORK_DIR>  = this repository's root          # directory holding the .py files and data\
```

The engine must be **llama.cpp b13033** (older builds don't support Qwen4).

---

## Step 1 · Verify the model files (the 3 .gguf files are not in this repo; download them yourself)

Download from HuggingFace `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF`, then run:

```powershell
Get-ChildItem D:\ModelsData\text_encoders\Qwen4 -Filter *.gguf |
  ForEach-Object { "{0} | {1} | {2}" -f $_.Name, $_.Length, (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
```

Expected output (size / SHA256):

| File | Bytes | SHA256 |
|---|---:|---|
| `Qwen4-35B-A3B-Heretic-Q6_K.gguf` | 51,009,597,152 | `9d289449d1b341f4863915445f3bc568593beefb156f49e8134e2a6f84e94812` |
| `mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf` | 902,822,464 | `52b5772e3d014de618001015fda403c6ce68738bf244c4ee2f6bee2c2b2ac4d1` |
| `mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf` | 2,006,806,080 | `86145b2fcc580c25b504e6da054ad5386073eae89009dfbaf2a7be61d60e3ff6` |

> The third file, the MTP head, is a **measured net loss and is disabled**; it's kept only as a control and doesn't need to be downloaded.

## Step 2 · Configure auth

Copy `api.key.example` to `api.key` and replace its content with your own random key (**do not commit it to Git**; see `.gitignore`):

```powershell
Copy-Item api.key.example <LLAMA_DIR>\api.key
```

## Step 3 · Launch the service

Copy `启动-Qwen4-35B-A3B-余量版.bat` (★ daily recommendation) into `<LLAMA_DIR>`, edit the `EXE` / `DIR` / `KEY` variables at the top of the script to match your actual paths, then double-click it, or:

```cmd
cmd /c "C:\softwares\llama.cpp\启动-Qwen4-35B-A3B-余量版.bat"
```

Success markers (log):

```
srv  server_run_i: model loaded
srv  server_on_li: listening on http://0.0.0.0:8080
```

First load of the 51 GB weights takes ~13–60 s; a 6–15 s cold-start TTFT on the headroom build is normal (first PLE table disk read).

> ⚠️ The three `.bat` files must keep their original encoding and CRLF line endings: headroom = pure ASCII, the other two = GBK(936). **Do not convert them to UTF-8 / LF just for GitHub web display** — that causes double-click flash-crashes under cmd (README §5-A).

## Step 4 · Health check

```bash
curl -H "Authorization: Bearer $(cat api.key)" http://127.0.0.1:8080/health
# expect 200
```

## Step 5 · Speed benchmarks

```bash
python llama-bench.py run "Qwen4-余量版"
python llama-bench.py compare data/bench_Qwen4-35B-A3B_20261207_075427.json data/bench_Qwen4-余量版_20261207_083912.json
```

`llama-bench.py` uses only the Python standard library, no third-party dependencies; it relies on `nvidia-smi` for peak VRAM and connects to local port 8080.

## Step 6 · (Optional) Question-set evaluation

```bash
python eval_bench.py smoke     # single-problem smoke test
python eval_bench.py math      # G1-G6 math & logic
python eval_bench.py hard      # B-series hardcore
python eval_code.py all        # K1-K4 coding + local asserts
```

Both scripts default `max_tokens` to **65536** to avoid slow thinking being truncated at 32k (README §5-F1). The server is `-np 1` single-slot, problems run serially; the full suite takes ~76 minutes.

---

## Verify this repository's files

```bash
sha256sum -c SHA256SUMS.txt
```

On Windows without `sha256sum`:

```powershell
Get-Content SHA256SUMS.txt | ForEach-Object {
  $expected, $path = $_ -split '\s+', 2
  $actual = (Get-FileHash $path.TrimStart('*') -Algorithm SHA256).Hash.ToLower()
  "{0}  {1}" -f $(if ($actual -eq $expected) { 'OK  ' } else { 'FAIL' }), $path
}
```
