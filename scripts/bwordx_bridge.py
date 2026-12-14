# -*- coding: utf-8 -*-
"""BWordX (braille_ffi.dll) FFI 桥接与 NABCC BRF 编解码工具。"""

import ctypes
import json
import os
import re
import struct

# 标准 64 格 Unicode 盲文 (U+2800..U+283F) -> NABCC ASCII BRF 映射表 (en-us-brf.dis)
NABCC = " A1B'K2L@CIF/MSP\"E3H9O6R^DJG>NTQ,*5<-U8V.%[$+X!&;:4\\0Z7(_?W]#Y)="
NABCC_TO_UNI = {ch: chr(0x2800 + i) for i, ch in enumerate(NABCC)}


def uni_to_brf(text):
    out = []
    for ch in text:
        cp = ord(ch)
        if 0x2800 <= cp <= 0x283F:
            out.append(NABCC[cp - 0x2800])
        else:
            out.append(ch)
    return "".join(out)


def brf_to_uni(text):
    out = []
    for ch in text:
        if ch in NABCC_TO_UNI:
            out.append(NABCC_TO_UNI[ch])
        else:
            out.append(ch)
    return "".join(out)


def wrap_brf(line, max_width=0):
    """按词组空方或标点边界折行；max_width <= 0 时不折行。"""
    if not max_width or max_width <= 0 or len(line) <= max_width:
        return [line] if line else []
    lines = []
    rest = line
    while len(rest) > max_width:
        cut = rest.rfind(" ", 0, max_width + 1)
        if cut > 0:
            lines.append(rest[:cut])
            rest = rest[cut + 1:].lstrip(" ")
            continue
        best = -1
        for mark in ('"2', ';1', "'\""):
            idx = rest.rfind(mark, 0, max_width + 1)
            if idx != -1 and idx + len(mark) > best:
                best = idx + len(mark)
        if best > 0:
            lines.append(rest[:best])
            rest = rest[best:].lstrip(" ")
        else:
            lines.append(rest[:max_width])
            rest = rest[max_width:]
    if rest:
        lines.append(rest)
    return lines


def resolve_engine_paths(engine_dir=None):
    """定位本地 BWordX 引擎目录（含 lib/x64|x86/braille_ffi.dll 与 lib/data）。"""
    base = engine_dir or os.environ.get("BWORDX_DIR", "")
    if not base:
        raise FileNotFoundError(
            "未指定盲文引擎目录。请通过 --engine-dir 或环境变量 BWORDX_DIR 指向引擎根目录。"
        )
    arch = "x64" if struct.calcsize("P") * 8 == 64 else "x86"
    dll_path = os.path.join(base, "lib", arch, "braille_ffi.dll")
    data_dir = os.path.join(base, "lib", "data")
    if not os.path.isfile(dll_path):
        raise FileNotFoundError(f"未找到动态库: {dll_path}")
    if not os.path.isdir(data_dir):
        raise FileNotFoundError(f"未找到数据目录: {data_dir}")
    return dll_path, data_dir


class BWordXEngine:
    def __init__(self, engine_dir=None, scheme="tongyong"):
        dll_path, data_dir = resolve_engine_paths(engine_dir)
        lib = ctypes.CDLL(dll_path)
        lib.bw_new.restype = ctypes.c_void_p
        lib.bw_translate.restype = ctypes.c_void_p
        lib.bw_translate.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
        lib.bw_string_free.argtypes = [ctypes.c_void_p]
        lib.bw_set_scheme.restype = ctypes.c_void_p
        lib.bw_set_scheme.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        lib.bw_set_layout.argtypes = [ctypes.c_void_p] + [ctypes.c_uint32] * 5
        lib.bw_set_data_dir.restype = ctypes.c_void_p
        lib.bw_set_data_dir.argtypes = [ctypes.c_char_p]

        res = lib.bw_set_data_dir(data_dir.encode("utf-8"))
        if res:
            lib.bw_string_free(res)
        eng = lib.bw_new()
        if not eng:
            raise RuntimeError("bw_new 初始化失败")
        res2 = lib.bw_set_scheme(eng, scheme.encode("utf-8"))
        if res2:
            lib.bw_string_free(res2)
        lib.bw_set_layout(eng, 0, 0, 0, 0, 1)

        self.lib = lib
        self.eng = eng

    def translate(self, text, overrides=None):
        """调用引擎转写。overrides 为 {str(0_based_pos): numbered_pinyin}。"""
        ov_bytes = json.dumps([overrides], ensure_ascii=False).encode("utf-8") if overrides else b""
        ptr = self.lib.bw_translate(self.eng, text.encode("utf-8"), ov_bytes)
        try:
            data = json.loads(ctypes.string_at(ptr).decode("utf-8"))
        finally:
            self.lib.bw_string_free(ptr)
        if "error" in data:
            raise RuntimeError(f"引擎报错: {data['error']} (text={text!r})")
        return data

    def encode_brf(self, text, overrides=None):
        data = self.translate(text, overrides=overrides)
        brf = uni_to_brf(data["braille"])
        brf = re.sub(r" {2,}", " ", brf).strip()
        return brf, data
