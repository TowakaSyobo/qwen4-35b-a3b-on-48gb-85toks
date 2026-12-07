# 复现命令（对应 README §10）

 > 🌐 **中文** | [English](REPRODUCE-EN.md)

全部命令在 **Windows 11 IoT LTSC + PowerShell** 下执行；本机路径如下，复现时改成自己的路径：

```
<LLAMA_DIR> = C:\softwares\llama.cpp        # llama-server.exe 与 api.key 所在目录
<MODEL_DIR> = D:\ModelsData\text_encoders\Qwen4   # 3 个 .gguf 所在目录
<WORK_DIR>  = 本仓库根目录                  # .py / data\ 所在目录
```

引擎版本必须是 **llama.cpp b13033**（旧版不支持 Qwen4）。

---

## Step 1 · 校验模型文件（3 个 .gguf 不在本仓库内，需自行下载）

从 HuggingFace `synthetic0x/Qwen4-35B-A3B-Heretic-GGUF` 下载后执行：

```powershell
Get-ChildItem D:\ModelsData\text_encoders\Qwen4 -Filter *.gguf |
  ForEach-Object { "{0} | {1} | {2}" -f $_.Name, $_.Length, (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
```

期望输出（大小 / SHA256）：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `Qwen4-35B-A3B-Heretic-Q6_K.gguf` | 51,009,597,152 | `9d289449d1b341f4863915445f3bc568593beefb156f49e8134e2a6f84e94812` |
| `mmproj-Qwen4-35B-A3B-Heretic-BF16.gguf` | 902,822,464 | `52b5772e3d014de618001015fda403c6ce68738bf244c4ee2f6bee2c2b2ac4d1` |
| `mtp-Qwen4-35B-A3B-Heretic-Q8_0.gguf` | 2,006,806,080 | `86145b2fcc580c25b504e6da054ad5386073eae89009dfbaf2a7be61d60e3ff6` |

> 第三个 MTP 头**实测净亏损，已禁用**，仅为对照保留，可以不下载。

## Step 2 · 配置鉴权

把 `api.key.example` 复制成 `api.key`，内容换成自己的随机密钥（**不要提交到 Git**，见 `.gitignore`）：

```powershell
Copy-Item api.key.example <LLAMA_DIR>\api.key
```

## Step 3 · 启动服务

把 `启动-Qwen4-35B-A3B-余量版.bat`（★ 日常推荐）复制到 `<LLAMA_DIR>`，按本机实际路径修改脚本开头的 `EXE` / `DIR` / `KEY` 变量，然后双击或：

```cmd
cmd /c "C:\softwares\llama.cpp\启动-Qwen4-35B-A3B-余量版.bat"
```

成功标志（日志）：

```
srv  server_run_i: model loaded
srv  server_on_li: listening on http://0.0.0.0:8080
```

首次加载 51GB 权重约 13–60 s；余量版冷启动 TTFT 6–15 s 属正常（PLE 表首次读盘）。

> ⚠️ 三个 `.bat` 必须保持原编码与 CRLF 行尾：余量版 = 纯 ASCII，另两版 = GBK(936)。**不要为了 GitHub 网页显示而转成 UTF-8 / LF**，会导致 cmd 双击闪退（README §5-A）。

## Step 4 · 健康检查

```bash
curl -H "Authorization: Bearer $(cat api.key)" http://127.0.0.1:8080/health
# 期望 200
```

## Step 5 · 速度基准

```bash
python llama-bench.py run "Qwen4-余量版"
python llama-bench.py compare data/bench_Qwen4-35B-A3B_20261207_075427.json data/bench_Qwen4-余量版_20261207_083912.json
```

`llama-bench.py` 仅用 Python 标准库，无第三方依赖；依赖 `nvidia-smi` 采峰值显存，连本机 8080 端口。

## Step 6 ·（可选）题库评测

```bash
python eval_bench.py smoke     # 单题冒烟
python eval_bench.py math      # G1-G6 数学逻辑
python eval_bench.py hard      # B 系列硬核
python eval_code.py all        # K1-K4 编程 + 本地 assert
```

两个脚本的 `max_tokens` 默认已是 **65536**，避免慢思考被 32k 截断（README §5-F1）。服务端 `-np 1` 单槽，题目串行执行，全套约 76 分钟。

---

## 校验本仓库文件

```bash
sha256sum -c SHA256SUMS.txt
```

Windows 无 `sha256sum` 时：

```powershell
Get-Content SHA256SUMS.txt | ForEach-Object {
  $expected, $path = $_ -split '\s+', 2
  $actual = (Get-FileHash $path.TrimStart('*') -Algorithm SHA256).Hash.ToLower()
  "{0}  {1}" -f $(if ($actual -eq $expected) { 'OK  ' } else { 'FAIL' }), $path
}
```
