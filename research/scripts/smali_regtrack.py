#!/usr/bin/env python3
"""smali_regtrack.py — backtrack integer constants passed to a call site.

Usage:
    python3 smali_regtrack.py <smali_root> \
        --call 'MessageEvent;-><init>(II[B)V' --args 1,2
    python3 smali_regtrack.py <smali_root> \
        --call 'MsgProcessor$MsgType;->create(II)' --args 0,1

For every matching invoke in the tree, the script walks backwards inside the
method body to the nearest definition of each argument register and prints
the constant it resolves to (hex), or ? when it cannot be resolved.

What it resolves:
  * const/4, const/16, const/high16, const
  * move / move/from16 / move/16
  * move-result after an invoke when the callee simply returns a constant
    (getters of one or two hops)
  * sget when the field has an inline value (`= 0x..`) in its declaration

Anything else -> `?`.
"""
import os
import re
import sys

REG = r'(?:v\d+|p\d+)'

CONST_RE = re.compile(r'^const(?:/4|/16|/high16)?\s+(' + REG + r'),\s*(-?0x[0-9a-fA-F]+|-?\d+)\s*$')
MOVE_RE = re.compile(r'^move(?:/from16|/16)?\s+(' + REG + r'),\s*(' + REG + r')\s*$')
MOVERES_RE = re.compile(r'^move-result(?:-object|-wide)?\s+(' + REG + r')\s*$')
SGET_RE = re.compile(r'^sget(?:-object|-wide)?\s+(' + REG + r'),\s*(L[^;]+;)->([^:]+):(\S+)\s*$')
INVOKE_RE = re.compile(
    r'^invoke-(?:direct|static|virtual|interface|super)(?:/\S+)?\s+\{([^}]*)\},\s*(L[^;]+;)->([^(]+)\(([^)]*)\)(\S+)\s*$')
FIELD_VAL_RE = re.compile(r'^#?\s*\.field\s+.*\b%s\s*=\s*(-?0x[0-9a-fA-F]+|-?\d+)')


def expand_regs(spec):
    """Expand `{v0 .. v8}` style register lists."""
    spec = spec.strip()
    if '..' in spec:
        a, b = [x.strip() for x in spec.split('..', 1)]
        pa, na = a[0], int(a[1:])
        return ['%s%d' % (pa, i) for i in range(na, int(b[1:]) + 1)]
    return [x.strip() for x in spec.split(',') if x.strip()]


def split_methods(lines):
    """Yield (signature_line, start_index, end_index) for each .method block."""
    start = None
    sig = None
    for i, line in enumerate(lines):
        if line.startswith('.method '):
            start = i
            sig = line.strip()
        elif line.startswith('.end method') and start is not None:
            yield sig, start, i
            start = None


def find_method_body(lines, method_name, param_sig):
    """Locate a method by name and parameter list in a smali file."""
    want = method_name + '(' + param_sig + ')'
    for i, line in enumerate(lines):
        if line.startswith('.method ') and want in line:
            for j in range(i, len(lines)):
                if lines[j].startswith('.end method'):
                    return lines[i:j + 1]
    return None


def lookup_class_file(root, cls_desc):
    rel = cls_desc[1:-1] + '.smali'
    path = os.path.join(root, rel)
    return path if os.path.isfile(path) else None


def parse_params(param_sig):
    """Split a smali parameter list like 'II[B' or 'II'."""
    out = []
    i = 0
    while i < len(param_sig):
        c = param_sig[i]
        if c in 'ZBCSIJFDV':
            out.append(c)
            i += 1
        elif c == 'L':
            j = param_sig.index(';', i)
            out.append(param_sig[i:j + 1])
            i = j + 1
        elif c == '[':
            j = i
            while param_sig[j] == '[':
                j += 1
            if param_sig[j] == 'L':
                j = param_sig.index(';', j)
            out.append(param_sig[i:j + 1])
            i = j + 1
        else:
            i += 1
    return out


NO_WRITE_PREFIXES = (
    'invoke', 'return', 'throw', 'if-', 'goto', 'packed-switch', 'sparse-switch',
    'fill-array-data', 'nop', 'monitor', 'check-cast', 'sput', 'iput',
)


def writes_reg(line, reg):
    """True if `line` writes `reg` as its destination operand."""
    parts = line.split(None, 1)
    if len(parts) < 2:
        return False
    op, rest = parts
    if op.startswith(NO_WRITE_PREFIXES):
        return False
    first = rest.split(',')[0].strip()
    return first == reg


def resolve_reg(lines, at, reg, depth):
    """Walk backwards from line index `at` (exclusive) to find reg's value."""
    for j in range(at - 1, -1, -1):
        line = lines[j].strip()
        if not line or line.startswith('.') or line.startswith('#'):
            continue
        m = CONST_RE.match(line)
        if m and m.group(1) == reg:
            return int(m.group(2), 16) if m.group(2).lower().startswith('0x') else int(m.group(2))
        m = MOVE_RE.match(line)
        if m and m.group(1) == reg:
            return resolve_reg(lines, j, m.group(2), depth)
        m = MOVERES_RE.match(line)
        if m and m.group(1) == reg:
            return resolve_from_result(lines, j, depth)
        m = SGET_RE.match(line)
        if m and m.group(1) == reg:
            val = field_inline_value(lines, j, m.group(3), m.group(4))
            if val is not None:
                return val
            return None
        # the register was (re)assigned by something we cannot follow
        if writes_reg(line, reg):
            return None
    return None


def field_inline_value(lines, at, field_name, field_type):
    """Look for `.field ... NAME:T = 0x..` in the same class file."""
    pat = re.compile(re.escape(field_name) + r'\s*=\s*(-?0x[0-9a-fA-F]+|-?\d+)')
    for j in range(len(lines)):
        if lines[j].lstrip().startswith('.field'):
            m = pat.search(lines[j])
            if m:
                s = m.group(1)
                return int(s, 16) if s.lower().startswith('0x') else int(s)
    return None


def resolve_from_result(lines, at, depth):
    """`move-result` at index `at`: look at the invoke right before it."""
    if depth <= 0:
        return None
    for j in range(at - 1, -1, -1):
        line = lines[j].strip()
        if not line or line.startswith('.'):
            continue
        m = INVOKE_RE.match(line)
        if not m:
            return None
        cls, name, params, ret = m.group(2), m.group(3), m.group(4), m.group(5)
        if ret not in ('I', 'B', 'S', 'C') or name == '<init>':
            return None
        path = lookup_class_file(ROOT, cls)
        if not path:
            return None
        try:
            target_lines = open(path, encoding='utf-8', errors='ignore').read().splitlines()
        except OSError:
            return None
        body = find_method_body(target_lines, name, params)
        if not body or len(body) > 60:
            return None
        for k, ln in enumerate(body):
            if ln.strip().startswith('return ') or ln.strip().startswith('return-') :
                r = ln.strip().split()[-1]
                return resolve_reg(body, k, r, depth - 1)
        return None
    return None


def main():
    global ROOT
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        return 1
    ROOT = args[0].rstrip('/')
    call = None
    targets = [1, 2]
    if '--call' in args:
        call = args[args.index('--call') + 1]
    if '--args' in args:
        targets = [int(x) for x in args[args.index('--args') + 1].split(',')]
    if call is None:
        print(__doc__)
        return 1

    hits = 0
    for dirpath, _dirs, names in os.walk(ROOT):
        for name in names:
            if not name.endswith('.smali'):
                continue
            path = os.path.join(dirpath, name)
            try:
                lines = open(path, encoding='utf-8', errors='ignore').read().splitlines()
            except OSError:
                continue
            for sig, s, e in split_methods(lines):
                body = lines[s:e + 1]
                for k, ln in enumerate(body):
                    if call not in ln:
                        continue
                    m = INVOKE_RE.match(ln.strip())
                    if not m:
                        continue
                    regs = expand_regs(m.group(1))
                    vals = []
                    for idx in targets:
                        if idx >= len(regs):
                            vals.append('?')
                            continue
                        v = resolve_reg(body, k, regs[idx], 3)
                        vals.append('0x%x' % v if v is not None else '?')
                    method = sig.replace('.method ', '').strip()
                    print('%s:%d\t%s\t%s' % (os.path.relpath(path, ROOT), s + k + 1, method, '\t'.join(vals)))
                    hits += 1
    print('# %d matches' % hits, file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
