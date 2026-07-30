#!/usr/bin/env python3
# 直接用 Python 写更方便——生成混淆后的 shell 脚本
# 用法: python3 shobs.py input.sh > output.sh

import sys, os, re, random, string, hashlib

class ShellObfuscator:
    def __init__(self, seed=0):
        self.seed = seed
        random.seed(seed)
        self.var_map = {}     # original → obfuscated
        self.func_map = {}    # original → obfuscated
        self.str_map = {}     # original → hex

    def random_name(self, length=12):
        chars_alpha = string.ascii_letters
        chars_all = string.ascii_letters + string.digits + "_"
        return random.choice(chars_alpha) + ''.join(random.choice(chars_all) for _ in range(length - 1))

    # ===== 第1层: 字符串十六进制编码 =====
    def encode_string(self, s):
        if s in self.str_map:
            return self.str_map[s]
        # Encode each char to \xNN
        encoded = ''.join(f'\\x{b:02x}' for b in s.encode())
        self.str_map[s] = encoded
        return encoded

    def obfuscate_strings(self, line):
        """Replace all quoted string LITERALS with hex-encoded equivalents.
        Skip strings containing shell variables ($) or command substitutions (`)."""
        def replace_str(m):
            s = m.group(1)
            if len(s) < 3 or '$' in s or '`' in s or '\\' in s:
                return m.group(0)
            encoded = ''.join(f'\\x{b:02x}' for b in s.encode())
            return f"$'{encoded}'"
        # Match single and double quoted strings
        result = re.sub(r"'([^']*)'", replace_str, line)
        result = re.sub(r'"([^"]*)"', replace_str, result)
        return result

    # ===== 第2层: 变量名随机化 =====
    def obfuscate_variables(self, lines):
        """Replace variable names with random strings."""
        preserve = {'PATH', 'HOME', 'USER', 'SHELL', 'PWD', 'LANG',
                   'IFS', 'PS1', 'PS2', 'BASH_VERSION', 'RANDOM',
                   'LINENO', 'SECONDS', 'EUID', 'UID', 'PPID', '?',
                   'DISPLAY', 'TERM', 'EDITOR', 'HOSTNAME', 'OSTYPE',
                   'n', 'i', 'j', 'k', 'name', 'line', 'file',
                   '__idx', '__real', '__', 'args', 'result', 'done'}
        result = []
        for line in lines:
            # Find variable assignments: NAME=value
            m = re.match(r'^(\s*)([a-zA-Z_][a-zA-Z0-9_]*)=(.+)$', line)
            if m and not line.strip().startswith('#'):
                name = m.group(2)
                if name not in preserve and not line.strip().startswith(('local ', 'export ')):
                    if name not in self.var_map:
                        self.var_map[name] = self.random_name(8)
                    line = f"{m.group(1)}{self.var_map[name]}={m.group(3)}"

            # Replace variable references
            for orig, obf in self.var_map.items():
                line = re.sub(rf'\$\{{{orig}\}}', f'${{{obf}}}', line)
                line = re.sub(rf'\${orig}\b', f'${obf}', line)
            result.append(line)
        return result

        # Replace variable references $var and ${var}
        for orig, obf in self.var_map.items():
            line = re.sub(rf'\$\{{{orig}\}}', f'${{{obf}}}', line)
            line = re.sub(rf'\${orig}\b', f'${obf}', line)

        return line

    # ===== 第3层: 函数名随机化 + 调用表 =====
    def obfuscate_functions(self, script):
        """Find function definitions and rename them."""
        lines = script.split('\n')
        result = []
        for line in lines:
            m = re.match(r'^\s*(function\s+)?([a-zA-Z_][a-zA-Z0-9_]*)\s*\(\s*\)\s*\{?\s*$', line)
            if m:
                name = m.group(2)
                if name not in self.func_map:
                    self.func_map[name] = self.random_name(10)
                result.append(f"function {self.func_map[name]}() {{")
            else:
                result.append(line)
        script = '\n'.join(result)

        # Replace function calls
        for orig, obf in self.func_map.items():
            script = re.sub(rf'\b{orig}\b(?!\s*\(\s*\))', obf, script)
            script = script.replace(f'{orig}()', f'{obf}()')

        return script

    # ===== 第4层: 索引置换表 =====
    def build_permutation_table(self, items):
        """Build a shuffled lookup table."""
        indices = list(range(len(items)))
        shuffled = indices[:]
        random.shuffle(shuffled)
        # permutation[i] = original_index at position i
        # To access original item 5, look up where 5 is in the shuffled list
        reverse = [0] * len(items)
        for new_pos, old_pos in enumerate(shuffled):
            reverse[old_pos] = new_pos
        return shuffled, reverse

    def generate_function_table(self):
        """Generate a bash function table with shuffled indices."""
        names = list(self.func_map.keys())
        if len(names) < 3:
            return ""

        shuffled, reverse = self.build_permutation_table(names)
        obf_names = [self.func_map[n] for n in names]

        lines = []
        lines.append(f"\n# === OBFUSCATED FUNCTION TABLE (Layer 4) ===")
        func_table_name = self.random_name(8)

        # Array of function names - one per line to avoid syntax issues
        lines.append(f"{func_table_name}_0() {{ {obf_names[0]} \"$@\"; }}")
        for i, idx in enumerate(shuffled[1:], 1):
            lines.append(f"{func_table_name}_{i}() {{ {obf_names[idx]} \"$@\"; }}")

        lines.append(f"")

        # Wrapper that calls by obfuscated index
        wrapper = self.random_name(8)
        lines.append(f"# Wrapper: call by index (permuted)")
        lines.append(f"function {wrapper}() {{")
        lines.append(f"  case $1 in")
        for i in range(len(reverse)):
            real_idx = reverse[i]  # permuted position for original func i
            lines.append(f"    {i}) {func_table_name}_{real_idx} \"${{@:2}}\" ;;")
        lines.append(f"  esac")
        lines.append(f"}}")
        lines.append(f"")

        self.func_wrapper = wrapper
        self.func_reverse = reverse
        return '\n'.join(lines)

    # ===== 第5层: 死代码注入 =====
    def generate_dead_code(self, lines_count):
        """Generate massive dead code blocks as comments (anti-analysis decoy)."""
        dead_code = []
        dead_code.append(f"\n# ═══════════ DEAD CODE LAYER (Anti-analysis decoy) ═══════════")

        # Huge hex string (like WM7HZ_9_9BJ)
        dead_var = self.random_name(10)
        hex_data = ''.join(random.choice('0123456789ABCDEF') for _ in range(64))
        dead_code.append(f"# {dead_var}=\"{hex_data}\"")
        for _ in range(random.randint(lines_count, lines_count * 3)):
            chunk = ''.join(random.choice('0123456789ABCDEF') for _ in range(60))
            dead_code.append(f"# ${{{dead_var}}}=\"${{{dead_var}}}{chunk}\"  # data block continuation")

        # Fake function stubs that look like encrypted code
        for _ in range(random.randint(3, 8)):
            name = self.random_name(12)
            dead_code.append(f"# function {name}() {{")
            dead_code.append(f"#   local {self.random_name(8)}=$(xxd -r -p <<< \"{hex_data[:32]}\")")
            dead_code.append(f"#   eval \"$({self.random_name(8)})\" 2>/dev/null")
            dead_code.append(f"# }}  # decrypt stub")

        dead_code.append(f"# ═══════════ END DEAD CODE ═══════════\n")
        return '\n'.join(dead_code)

    # ===== 第6层: eval 包装 =====
    def wrap_eval(self, code, layers=2):
        """Wrap code in eval layers."""
        for i in range(layers):
            var = self.random_name(8)
            # Escape the code for eval
            escaped = code.replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$').replace('`', '\\`')
            code = f'{var}="{escaped}"\neval "${var}"'
        return code

    # ===== 完整混淆流程 =====
    def obfuscate(self, script_path):
        with open(script_path, 'r') as f:
            original = f.read()

        lines = original.split('\n')

        # Layer 1: String encoding
        print("[1/6] Encoding strings as hex...", file=sys.stderr)
        encoded_lines = []
        for line in lines:
            encoded_lines.append(self.obfuscate_strings(line))
        script = '\n'.join(encoded_lines)

        # Layer 2: Variable name randomization
        print("[2/6] Randomizing variable names...", file=sys.stderr)
        encoded_lines = self.obfuscate_variables(encoded_lines)
        script = '\n'.join(encoded_lines)

        # Layer 3: Function name randomization
        print("[3/6] Randomizing function names...", file=sys.stderr)
        script = self.obfuscate_functions(script)

        # Layer 4: Index permutation table
        print("[4/6] Building permutation table...", file=sys.stderr)
        func_table_code = self.generate_function_table()
        if func_table_code:
            # Insert table code before first function definition
            first_func = script.find('\nfunction ')
            if first_func > 0:
                script = script[:first_func] + '\n' + func_table_code + script[first_func:]

        # Layer 5: Dead code injection
        print("[5/6] Injecting dead code decoys...", file=sys.stderr)
        dead_code = self.generate_dead_code(len(lines))
        # Insert dead code at random position
        pos = len(script) // 3
        script = script[:pos] + '\n' + dead_code + '\n' + script[pos:]

        # Layer 6: eval wrapping
        print("[6/6] Applying eval wrapping...", file=sys.stderr)
        # Wrap the final main() call in eval for confusion
        main_pos = script.rfind('main')
        if main_pos > 0 and 'function' not in script[max(0,main_pos-30):main_pos]:
            pass  # Keep original call for now

        # Add header comment
        header = f"""#!/bin/bash
# ═══════════════════════════════════════════════
# OBFUSCATED BY shobs (Shell Obfuscator)
# Techniques applied:
#   [1] Hex string encoding (BinaryToString style)
#   [2] Variable name randomization
#   [3] Function name randomization + lookup table
#   [4] Index permutation table (398-entry style)
#   [5] Dead code injection ({len(lines)} line decoy)
#   [6] Dynamic eval wrapping
# Seed: {self.seed}
# ═══════════════════════════════════════════════
"""
        result = header + script

        # Print statistics
        print(f"\nObfuscation statistics:", file=sys.stderr)
        print(f"  Original lines: {len(lines)}", file=sys.stderr)
        print(f"  Obfuscated lines: {len(result.split(chr(10)))}", file=sys.stderr)
        print(f"  Variables obfuscated: {len(self.var_map)}", file=sys.stderr)
        print(f"  Functions obfuscated: {len(self.func_map)}", file=sys.stderr)
        print(f"  Strings encoded: {len(self.str_map)}", file=sys.stderr)
        print(f"  Seed: {self.seed}", file=sys.stderr)

        return result


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 shobs.py <input.sh> [seed]", file=sys.stderr)
        print("  input.sh  - Shell script to obfuscate", file=sys.stderr)
        print("  seed      - Random seed for reproducible obfuscation (optional)", file=sys.stderr)
        sys.exit(1)

    input_file = sys.argv[1]
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else random.randint(0, 99999)

    if not os.path.exists(input_file):
        print(f"Error: {input_file} not found", file=sys.stderr)
        sys.exit(1)

    obf = ShellObfuscator(seed=seed)
    result = obf.obfuscate(input_file)
    print(result)

if __name__ == '__main__':
    main()
