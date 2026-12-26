"""Private, read-only analysis subprocess; stdin handshake enables containment."""
import json
import os
from pathlib import Path
import pickle
import sys
import traceback


def relationship_catalog(doc, starts, representatives_only=False):
    from .kinship import KinshipIndex
    from i18n import tr
    index = KinshipIndex(doc)
    if not representatives_only and index.estimate_catalog_work(starts, 500001) > 500000:
        raise ValueError(tr('Der Suchraum der vollständigen Verbindungsmatrix ist zu groß. Bitte „Vollständige Verbindungsmatrix“ ausschalten; die reduzierte Ansicht ermittelt die kürzesten unabhängigen Verbindungen direkt.'))
    return index.connection_catalog(starts, representatives_only=representatives_only)


def main():
    directory = Path(sys.argv[1])
    if os.name != 'nt':
        os.setsid()
    print('ready', flush=True)
    if sys.stdin.buffer.readline().strip() != b'start':
        return 2
    try:
        from i18n import set_language
        from .ancestry_analysis import analyze_ancestry, ancestor_paths, marriage_loop_details
        from .kinship import KinshipIndex
        from .relative_search import (search_relationship_paths, search_relative_partners,
                                      search_relatives, with_pedigree_relatedness)
        from .person_groups import find_person_groups
        from .pedigree_relatedness import pedigree_inbreeding
        from .analysis_text import analysis_text
        with (directory / 'input.pickle').open('rb') as stream:
            request, language = pickle.load(stream)
        set_language(language)
        functions = {'summary': analyze_ancestry, 'circles': marriage_loop_details,
                     'paths': ancestor_paths,
                     'relationships': relationship_catalog,
                     'relative_paths': search_relationship_paths,
                     'relatives': search_relatives,
                     'relative_dna': with_pedigree_relatedness,
                     'relative_partners': search_relative_partners,
                     'inbreeding': pedigree_inbreeding,
                     'person_groups': find_person_groups,
                     'analysis_text': analysis_text}
        result = functions[request['kind']](*request['args'])
        pending = directory / 'result.pending'
        with pending.open('wb') as stream:
            pickle.dump(result, stream, protocol=pickle.HIGHEST_PROTOCOL)
        pending.replace(directory / 'result.pickle')
        return 0
    except Exception as exc:
        # Publish only a complete error record, including low-memory failures.
        try:
            message = str(exc) or type(exc).__name__
            data = json.dumps({'message': message, 'traceback': traceback.format_exc()}, ensure_ascii=False)
        except MemoryError:
            data = '{"message":"MemoryError"}'
        pending = directory / 'error.pending'
        pending.write_text(data, encoding='utf-8')
        pending.replace(directory / 'error.json')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
