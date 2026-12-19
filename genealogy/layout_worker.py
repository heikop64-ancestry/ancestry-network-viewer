"""Private subprocess entry point for cancellable GUI layout calculations.

Only files created by the parent in its private temporary directory are loaded.
No project or GEDCOM file is written. The start handshake lets the parent contain
the worker before it can launch Graphviz.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import pickle
import sys
import traceback


def _report_progress(attempt, message):
    print(json.dumps({'attempt': attempt, 'message': message}), flush=True)


def main():
    directory = Path(sys.argv[1])
    if os.name != 'nt':
        os.setsid()
    print('ready', flush=True)
    if sys.stdin.buffer.readline().strip() != b'start':
        return 2
    try:
        from i18n import set_language, tr
        from .layout_engine import layout_graph
        with (directory / 'input.pickle').open('rb') as stream:
            layout, language = pickle.load(stream)
        set_language(language)
        geometry = layout_graph(layout, progress=_report_progress)
        _report_progress(None, tr('Layoutergebnis wird übertragen…'))
        pending = directory / 'result.pending'
        with pending.open('wb') as stream:
            pickle.dump(geometry, stream, protocol=pickle.HIGHEST_PROTOCOL)
        pending.replace(directory / 'result.pickle')
        return 0
    except Exception as exc:
        (directory / 'error.json').write_text(json.dumps({
            'message': str(exc), 'traceback': traceback.format_exc(),
        }, ensure_ascii=False), encoding='utf-8')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
