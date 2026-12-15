"""Private, read-only analysis subprocess; stdin handshake enables containment."""
import json
import os
from pathlib import Path
import pickle
import sys
import traceback


def main():
    directory = Path(sys.argv[1])
    if os.name != 'nt':
        os.setsid()
    print('ready', flush=True)
    if sys.stdin.buffer.readline().strip() != b'start':
        return 2
    try:
        from i18n import set_language
        from .ancestry_analysis import analyze_ancestry, analyze_circles, ancestor_paths
        from .kinship import KinshipIndex
        from .relative_search import search_relationship_paths, search_relatives
        from .person_groups import find_person_groups
        from .analysis_text import analysis_text
        with (directory / 'input.pickle').open('rb') as stream:
            request, language = pickle.load(stream)
        set_language(language)
        functions = {'summary': analyze_ancestry, 'circles': analyze_circles,
                     'paths': ancestor_paths,
                     'relationships': lambda doc, starts: KinshipIndex(doc).connection_catalog(starts),
                     'relative_paths': search_relationship_paths,
                     'relatives': search_relatives,
                     'person_groups': find_person_groups,
                     'analysis_text': analysis_text}
        result = functions[request['kind']](*request['args'])
        pending = directory / 'result.pending'
        with pending.open('wb') as stream:
            pickle.dump(result, stream, protocol=pickle.HIGHEST_PROTOCOL)
        pending.replace(directory / 'result.pickle')
        return 0
    except Exception as exc:
        (directory / 'error.json').write_text(json.dumps({
            'message': str(exc), 'traceback': traceback.format_exc(),
        }, ensure_ascii=False), encoding='utf-8')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
