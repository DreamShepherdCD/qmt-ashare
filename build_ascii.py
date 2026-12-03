# -*- coding: utf-8 -*-
"""把 UTF-8 源码打包成 QMT 可直接粘贴的纯 ASCII 交付件

为什么是纯 ASCII：
  QMT 编辑器按 GBK 保存，而文件头常带 coding: utf-8 —— 一旦出现中文，
  保存后编码与声明不一致，解析到第一个中文行就 SyntaxError。
  纯 ASCII 时 GBK 与 UTF-8 字节相同，无论 QMT 怎么存都不会坏。
  中文统一转成 \\uXXXX（只出现在字符串/注释里，效果一致）。

用法：
  python3 build_ascii.py cp588000_buy_options_v1.py
产物：
  deliver/<name>.py   纯 ASCII + CRLF，粘进 QMT 的就是这一份
  deliver/<name>.utf8.py   UTF-8 阅读版（VS Code 看注释用，不要粘进 QMT）
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, 'deliver')


def to_ascii(text):
    out = []
    for ch in text:
        o = ord(ch)
        if o < 128:
            out.append(ch)
        elif o <= 0xFFFF:
            out.append('\\u%04x' % o)
        else:
            out.append('\\U%08x' % o)
    return ''.join(out)


def check(path):
    """交付件自检：ASCII / 无裸 LF / compile 通过"""
    raw = open(path, 'rb').read()
    assert b'\\u' in raw or True
    try:
        raw.decode('ascii')
    except UnicodeDecodeError as e:
        raise SystemExit('FAIL 非 ASCII 字节：%s' % e)
    assert b'\r\n' in raw and raw.count(b'\n') == raw.count(b'\r\n'), \
        'FAIL 存在裸 LF（应为 CRLF）'
    src = raw.decode('ascii')
    compile(src, path, 'exec')
    print('  OK  ascii / crlf / compile  %s  (%d 字节)' % (
        os.path.basename(path), len(raw)))


def main():
    if len(sys.argv) < 2:
        raise SystemExit('用法: python3 build_ascii.py <source.py> [more.py]')
    if not os.path.isdir(OUT_DIR):
        os.makedirs(OUT_DIR)
    for name in sys.argv[1:]:
        src = os.path.join(HERE, name)
        if not os.path.isfile(src):
            src = name
        text = open(src, 'r', encoding='utf-8').read()
        base = os.path.basename(src)
        stem = os.path.splitext(base)[0]
        ascii_text = to_ascii(text)
        ascii_text = ascii_text.replace('\r\n', '\n').replace('\n', '\r\n')
        dst = os.path.join(OUT_DIR, stem + '.py')
        with open(dst, 'wb') as f:
            f.write(ascii_text.encode('ascii'))
        u8 = os.path.join(OUT_DIR, stem + '.utf8.py')
        with open(u8, 'wb') as f:
            f.write(text.encode('utf-8'))
        print('[build] %s -> %s / %s' % (base, os.path.basename(dst),
                                         os.path.basename(u8)))
        check(dst)
    print('[build] done')


if __name__ == '__main__':
    main()
