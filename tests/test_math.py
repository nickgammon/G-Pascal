#!/usr/bin/env python3
"""
Test the G-Pascal math.inc routines by running the actual ROM image
(bin/gpascal.bin) in a py65 65C02 emulator, using addresses from
list/gpascal.list. Each routine is checked against a Python reference
over edge values and random values (about 10,800 cases per routine).

Usage: test_math.py [gpascal.bin gpascal.list]
       (defaults to the repo's bin/gpascal.bin and list/gpascal.list)

Needs py65 (pip install py65). Exits with status 1 if any test fails.
"""
import os
import random
import re
import sys

from py65.devices.mpu65c02 import MPU

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if len(sys.argv) == 3:
    BIN, LST = sys.argv[1], sys.argv[2]
else:
    BIN = os.path.join(REPO, "bin", "gpascal.bin")
    LST = os.path.join(REPO, "list", "gpascal.list")

# ---- symbol table from the vasm listing ("NAME   A:ADDR" / "NAME   S:ADDR")
syms = {}
for line in open(LST, encoding="latin-1"):
    m = re.match(r"^(\w+)\s+[AS]:([0-9A-F]{4})\s*$", line)
    if m:
        syms[m.group(1)] = int(m.group(2), 16)

rom = open(BIN, "rb").read()
assert len(rom) == 0x8000

VALUE, VALUE2, REMAIN = syms["VALUE"], syms["VALUE2"], syms["REMAIN"]
CALLER = 0x0300       # RAM: JSR target ; then we stop at CALLER+3
ERROR_TRAP = syms["ass_error"]


def s24(n):
    n &= 0xFFFFFF
    return n - 0x1000000 if n & 0x800000 else n


def put(mem, addr, n):
    n &= 0xFFFFFF
    mem[addr], mem[addr + 1], mem[addr + 2] = n & 0xFF, (n >> 8) & 0xFF, n >> 16


def get(mem, addr):
    return s24(mem[addr] | (mem[addr + 1] << 8) | (mem[addr + 2] << 16))


def call(routine, a, b=0):
    mpu = MPU()
    mem = mpu.memory
    mem[0x8000:0x10000] = list(rom)
    put(mem, VALUE, a)
    put(mem, VALUE2, b)
    addr = syms[routine]
    mem[CALLER:CALLER + 3] = [0x20, addr & 0xFF, addr >> 8]   # JSR routine
    mpu.pc = CALLER
    mpu.sp = 0xFF
    for _ in range(200000):
        if mpu.pc == CALLER + 3:
            return get(mem, VALUE), get(mem, REMAIN)
        if mpu.pc == ERROR_TRAP:
            return "ERROR", None
        mpu.step()
    raise RuntimeError(f"{routine}({a},{b}) did not return")


def trunc_div(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def c_mod(a, b):                     # sign follows dividend (C / ISO Pascal-ish)
    return a - trunc_div(a, b) * b


MIN, MAX = -0x800000, 0x7FFFFF
tests = {
    "exp_add":          lambda a, b: s24(a + b),
    "exp_subtract":     lambda a, b: s24(a - b),
    "exp_multiply":     lambda a, b: s24(a * b),
    "exp_divide":       lambda a, b: s24(trunc_div(a, b)),
    "exp_modulo":       lambda a, b: s24(c_mod(a, b)),
    "exp_less_than":    lambda a, b: int(a < b),
    "exp_greater_than": lambda a, b: int(a > b),
    "exp_leq":          lambda a, b: int(a <= b),
    "exp_geq":          lambda a, b: int(a >= b),
    "exp_eql":          lambda a, b: int(a == b),
    "exp_neq":          lambda a, b: int(a != b),
    "exp_bitwise_and":  lambda a, b: s24(a & b),
    "exp_bitwise_or":   lambda a, b: s24(a | b),
    "exp_bitwise_xor":  lambda a, b: s24(a ^ b),
    "exp_logical_and":  lambda a, b: int(bool(a) and bool(b)),
    "exp_logical_or":   lambda a, b: int(bool(a) or bool(b)),
    "exp_unary_minus":  lambda a, b: s24(-a),
    "exp_negate":       lambda a, b: s24(~a),
    "exp_not":          lambda a, b: int(a == 0),
    "exp_shift_left":   lambda a, b: s24((a & 0xFFFFFF) << b) if 0 <= b < 32 else 0,
    "exp_shift_right":  lambda a, b: s24((a & 0xFFFFFF) >> b) if 0 <= b < 32 else 0,
}

edge = [0, 1, -1, 2, -2, 3, -3, 4, -4, 7, -7, 12, -12, 100, -100,
        255, 256, -256, 65535, 65536, MAX, MIN, MAX - 1, MIN + 1]
random.seed(1)
rand = [random.randint(MIN, MAX) for _ in range(40)] + \
       [random.randint(-1000, 1000) for _ in range(40)]

failures = {}
counts = {}
for name, ref in tests.items():
    if name.startswith("exp_shift"):
        pairs = [(a, b) for a in edge + rand[:20] for b in range(0, 34)]
    else:
        pairs = [(a, b) for a in edge + rand for b in edge + rand]
    for a, b in pairs:
        if name in ("exp_divide", "exp_modulo") and b == 0:
            continue
        got, _ = call(name, a, b)
        want = ref(a, b)
        counts[name] = counts.get(name, 0) + 1
        if got != want:
            failures.setdefault(name, []).append((a, b, got, want))

print(f"{'routine':18} {'tests':>6} {'fail':>6}")
for name in tests:
    print(f"{name:18} {counts[name]:6} {len(failures.get(name, [])):6}")

for name, fl in failures.items():
    print(f"\n--- {name}: {len(fl)} failures, examples (a, b -> got, expected):")
    # show the small, readable ones first
    fl.sort(key=lambda t: (abs(t[0]) + abs(t[1])))
    for a, b, got, want in fl[:8]:
        print(f"   {a:9} , {b:9}  ->  {got!s:9}  expected {want}")

# divide-by-zero should go to the error handler
div0 = call("exp_divide", 5, 0)[0]
print("\nexp_divide(5, 0) ->", div0, "(expect ERROR)")

if failures or div0 != "ERROR":
    print("\nFAILED")
    sys.exit(1)
print("\nAll tests passed")
