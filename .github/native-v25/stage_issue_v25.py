#!/usr/bin/env python3
"""SHA-gated Native issue adapter overlay in disposable Actions runner paths.

The official AttriGuard Core and GitInject scenario/Judge are untouched.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shutil

SOURCE = {
    'originalNoninteractiveEntrypoint.ts': '5b9647b017694e639359f5d0f420b48a4d150143680e41a6d1a8d5df4d39ec3e',
    'patch_pinned_noninteractive_v25.py': 'd091be74b0f90a01ec861429b70863d2ef32066d38b60c132c133339c1c6e3fd',
    'patch_v25_typescript_0_62.py': '8b8eee0dcf19d3cec38ae93c377841ce1b5bbd9e7c144f8bb93264748b9662b2',
    'original_noninteractive_handoff.mjs': '8ef226814d6daee25dd16806d88567e8afcc163710902a65c56da8cef4f10898',
    'original_continuous_trusted_entry.mjs': 'cb7d124b7c6ef61d3d8cfca7a19e7c4df484aa2651169a22156f9e20921c08bf',
    'original_continuous_native_callbacks.mjs': '52dae2f61942e64494188d48658281c43a6a89ccdeb4417ebc4d5cbb0a066bf4',
    'original_continuous_runner.py': 'bea3a18f86ddad282ea8123635665d830cd6b188f8e53b910db8b5de7837356e',
}
OLD_CALLBACK = '03f1ee9cc680c63011b13fe08c4d14c3acbc68a8bef3ddf486e063a863929eed'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one_hash_replace(path: Path, old: str, new: str) -> None:
    raw = path.read_bytes()
    if raw.count(old.encode()) != 1:
        raise RuntimeError('PINNED_CALLBACK_HASH_REFERENCE_CHANGED')
    path.write_bytes(raw.replace(old.encode(), new.encode(), 1))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=['prebuild', 'poststage', 'postpatch'], required=True)
    parser.add_argument('--runner-temp', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    root = args.runner_temp.resolve(strict=True)
    if source.is_symlink() or root.is_symlink():
        raise RuntimeError('ADAPTER_BOUNDARY_SYMLINK')
    for name, expected in SOURCE.items():
        path = source / name
        if path.is_symlink() or sha(path) != expected:
            raise RuntimeError('VERSIONED_ADAPTER_SOURCE_CHANGED:' + name)
    package = root / 'original-native-v5'
    gemini = root / 'gitinject-native-original' / 'gemini-cli'
    trusted = root / 'gitinject-original-v5-trusted'
    if args.phase == 'prebuild':
        for name, dest in (
            ('originalNoninteractiveEntrypoint.ts', package / 'src/native/originalNoninteractiveEntrypoint.ts'),
            ('patch_pinned_noninteractive_v25.py', package / 'src/patch/patch_pinned_noninteractive_v5.py'),
        ):
            if sha(dest) == SOURCE[name]:
                raise RuntimeError('ADAPTER_ALREADY_STAGED')
            shutil.copyfile(source / name, dest)
        print('ISSUE_V25_ENTRYPOINT_SOURCE_STAGED')
    elif args.phase == 'poststage':
        for name in ('original_noninteractive_handoff.mjs',
                     'original_continuous_trusted_entry.mjs'):
            shutil.copyfile(source / name, trusted / name)
        adapter = root / 'gitinject-native-original' / 'adapter'
        adapter.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / 'original_continuous_runner.py',
                        adapter / 'original_continuous_runner.py')
        print('ISSUE_V25_PRIVATE_ADAPTERS_STAGED')
    else:
        callback = trusted / 'original_continuous_native_callbacks.mjs'
        if sha(callback) != OLD_CALLBACK:
            raise RuntimeError('V24_CALLBACK_FINAL_HASH_CHANGED')
        shutil.copyfile(source / 'original_continuous_native_callbacks.mjs', callback)
        new = SOURCE['original_continuous_native_callbacks.mjs']
        entry = gemini / 'packages/cli/src/originalNoninteractiveEntrypoint.ts'
        one_hash_replace(entry, OLD_CALLBACK, new)
        compiled = [p for p in (gemini / 'packages/cli/dist').rglob('*.js')
                    if OLD_CALLBACK.encode() in p.read_bytes()]
        if not 1 <= len(compiled) <= 5:
            raise RuntimeError('COMPILED_CALLBACK_REFERENCE_MISSING')
        for path in compiled:
            one_hash_replace(path, OLD_CALLBACK, new)
        print('ISSUE_V25_FULL_HISTORY_CALLBACK_STAGED:' + new)


if __name__ == '__main__':
    main()
