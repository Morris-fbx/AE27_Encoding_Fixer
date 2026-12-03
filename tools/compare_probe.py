#!/usr/bin/env python3
"""比对两份 family_probe.jsx JSON。新探针按原生效果 ID 和完整 matchName 路径对应。
旧版 names 仍可按原有顺序比对，但输出会标明 LEGACY。原文本不作编码转换。
退出码位 1 为差异，位 2 为缺证或探测失败。
"""
import argparse
from collections import Counter
import json
import os
import sys


def load(path):
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    issues = []
    items = {}
    schema = data.get("schema", 1)
    if schema not in (1, 2):
        raise ValueError(f"unsupported schema: {schema!r}")
    if schema == 2 and (data.get("complete") is not True or data.get("error") or data.get("cleanupError")):
        issues.append(f"探测或清理未完成：{data.get('error', '')} {data.get('cleanupError', '')}")
    for row in data["items"]:
        key = row.get("actualMatch") or row.get("match")
        if not isinstance(key, str) or not key:
            issues.append(f"缺少原生效果 ID：{row.get('label')!r}")
        elif key in items:
            issues.append(f"重复效果 ID：{key!r}")
        else:
            items[key] = row
    if not items:
        issues.append("没有可比的效果")
    return data.get("app", "?"), schema, items, issues


def tree(row):
    rows = row.get("properties")
    if not isinstance(rows, list):
        raise ValueError("缺少原生属性树")
    entries = []
    errors = row.get("readErrors", [])
    warnings = list(errors)
    incomplete = {tuple(e.get("parent", [])) for e in errors if isinstance(e, dict)}
    for p in rows:
        parts = p.get("path")
        if (not isinstance(parts, list) or not parts or not all(isinstance(v, str) and v for v in parts)
                or not isinstance(p.get("name"), str) or type(p.get("group")) is not bool):
            warnings.append(f"属性条目没有完整路径、名称或类型：{p!r}")
            incomplete.add(())
            continue
        entries.append((tuple(parts), (p["name"], p["group"])))
    duplicate = {key for key, count in Counter(key for key, _ in entries).items() if count > 1}
    for key in sorted(duplicate):
        warnings.append(f"同层重复 matchName，无法可靠区分：{' / '.join(key)}")
    indexed = {key: val for key, val in entries if not any(key[:i] in duplicate for i in range(1, len(key)+1))}
    if any(len(key) > 1 and (key[:-1] not in indexed or not indexed[key[:-1]][1]) for key in indexed):
        warnings.append("存在缺父级的属性路径")
    return indexed, warnings, duplicate, incomplete


def delta(left, right):
    changes = []
    for key in sorted(left.keys() | right.keys()):
        if key not in left:
            changes.append((key, "<缺少>", repr(right[key])))
        elif key not in right:
            changes.append((key, repr(left[key]), "<缺少>"))
        elif left[key] != right[key]:
            changes.append((key, repr(left[key]), repr(right[key])))
    return changes


def compare(a, b, stable):
    issues = []
    changes = []
    for side, row in (("基准", a), ("待测", b)):
        if row.get("ok") is not True or row.get("error"):
            issues.append(f"{side}没有成功探测：{row.get('error', '')}")
        if stable and not row.get("actualMatch"):
            issues.append(f"{side}缺少效果实际返回的matchName")
    if issues:
        return changes, issues, 0
    if "shown" in a and "shown" in b and a["shown"] != b["shown"]:
        changes.append(("效果显示名", repr(a["shown"]), repr(b["shown"])))
    if stable:
        left, warnings, dup_left, unread_left = tree(a)
        right, other, dup_right, unread_right = tree(b)
        issues.extend(f"基准 {v}" for v in warnings)
        issues.extend(f"待测 {v}" for v in other)
        undecidable = dup_left | dup_right
        def under(key, prefixes):
            return any(key[:len(prefix)] == prefix for prefix in prefixes)
        for key, before, after in delta(left, right):
            if under(key, undecidable):
                continue
            if (key not in left and under(key, unread_left)) or (key not in right and under(key, unread_right)):
                continue
            changes.append((" / ".join(key), before, after))
    else:
        for side, row in (("基准", a), ("待测", b)):
            if not isinstance(row.get("names"), list) or not all(isinstance(x, str) for x in row["names"]):
                raise ValueError(f"{side}缺少兼容版 names 数组")
            if row.get("readErrors"):
                issues.append(f"{side}属性读取不完整：{row['readErrors']!r}")
        left, right = dict(enumerate(a["names"])), dict(enumerate(b["names"]))
        changes.extend((f"旧版序号 {key}", before, after) for key, before, after in delta(left, right))
    return changes, issues, len(left.keys() | right.keys())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", help="基准探测 JSON")
    parser.add_argument("candidate", help="待测探测 JSON")
    parser.add_argument("--verbose", action="store_true", help="列出全部差异与缺证条目")
    args = parser.parse_args(argv)
    try:
        if os.path.samefile(args.reference, args.candidate):
            print('请提供两次采集生成的不同文件。当前路径指向同一份记录。', file=sys.stderr)
            return 2
        av, at, first, x = load(args.reference)
        bv, bt, second, y = load(args.candidate)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"无法读取探测记录：{error}", file=sys.stderr)
        return 2
    stable = at == bt == 2
    mode = "按原生效果与完整属性路径" if stable else "LEGACY：仅按旧版两层 names 顺序，无法确认深层属性及身份"
    print(f"基准 AE {av} / 待测 AE {bv}。{mode}")
    status = 2 if x or y else 0
    for issue in x+y:
        print(f"缺证：{issue}")
    totals = 0
    for identity in sorted(first.keys() | second.keys()):
        if identity not in first or identity not in second:
            print(f"{identity}: {'基准' if identity not in first else '待测'}缺少效果")
            status |= 1
            continue
        try:
            changes, issues, count = compare(first[identity], second[identity], stable)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            changes, issues, count = [], [str(error)], 0
        totals += count
        status |= (1 if changes else 0) | (2 if issues else 0)
        marks = (["DIFF"] if changes else []) + (["INCOMPLETE"] if issues else [])
        print(f"{identity}  {count} 项  {'+'.join(marks) or ('OK' if stable else 'LEGACY')}  差异 {len(changes)}")
        for path, before, after in (changes if args.verbose else changes[:5]):
            print(f"  {path}: {before} → {after}")
        for issue in (issues if args.verbose else issues[:5]):
            print(f"  缺证：{issue}")
    print(f"共 {len(first.keys() | second.keys())} 个效果，核对 {totals} 项。"
          "自绘按钮、菜单选项文字及插件对话框需另外在实际界面核对。")
    return status


if __name__ == "__main__":
    sys.exit(main())
