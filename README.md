# shobs — Shell Script Obfuscator

基于 WTDR.exe 逆向分析中发现的 6 种混淆技术，用 Python 实现的 Shell 脚本混淆器。

## 混淆技术

| 层 | 技术 | 来源 | 效果 |
|----|------|------|------|
| 1 | **Hex String Encoding** | `BinaryToString("0x...", 4)` | 所有字符串文字 → `$'\xNN...'` |
| 2 | **Variable Randomization** | WTDR 随机变量名 | `$COUNT` → `$VgRV5IfL` |
| 3 | **Function Rename + Lookup Table** | WTDR 119 函数混淆 | 函数名随机化 + case 分发 |
| 4 | **Index Permutation** | 398 项排列表 | 函数调用通过置换索引 |
| 5 | **Dead Code Injection** | `$WM7HZ_9_9BJ` (557 KB) | 大量注释/假数据膨胀 |
| 6 | **Eval Wrapping** | `Execute(BinaryToString(...))` | 最终调用包装 |

## 用法

```bash
# 基本使用
python3 shobs.py input.sh > output.sh

# 指定随机种子（可复现）
python3 shobs.py input.sh 42 > output.sh

# 运行测试
chmod +x test_output.sh
./test_output.sh
```

## 示例

**输入** (31 行):
```bash
#!/bin/bash
COUNT=5
say_hello() { echo "Hello, $1!"; }
```

**输出** (146 行):
```bash
#!/bin/bash
# ═══════════════════════════════════════════════
# OBFUSCATED BY shobs (Shell Obfuscator)
# ...
VgRV5IfL=5
LrZ3aWZkSB() { echo $'\x48\x65\x6c\x6c\x6f\x2c\x20' "$1$'\x21'; }

# ═══════════ DEAD CODE LAYER ═══════════
# ON43xKmTec="79273C8EB5BB6825..."
# ${ON43xKmTec}="..."  # data block continuation
# ... (94 lines of decoy)
```

## 测试

```bash
python3 shobs.py test_input.sh 42 > test_output.sh
bash test_output.sh
# 输出同原始脚本，退出码 0
```

## 文件

- `shobs.py` — 主混淆器（单文件）
- `test_input.sh` — 测试输入
- `test_output.sh` — 混淆输出
- `README.md` — 本文件
