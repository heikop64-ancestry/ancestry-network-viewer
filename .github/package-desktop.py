"""Package the public desktop checkout with its platform launchers."""
from pathlib import Path, PurePosixPath
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile


ROOT_FILES = {
    'BUILD_INFO.txt', 'CONTRIBUTING.md', 'LICENSE', 'README.md', 'SECURITY.md',
    'THIRD_PARTY_NOTICES.md', 'VERSION.txt', 'legal_metadata.json',
    'requirements.txt', 'translations_en.json',
}
EXAMPLES = {
    'examples/README.md', 'examples/demo.ged', 'examples/source_testdaten.ged',
    'examples/synthetic-placeholder.txt',
}
LAUNCHERS = {
    'Windows': {'start_windows.bat', 'install_windows.bat', 'install_windows.ps1'},
    'Linux': {'start_linux.sh', 'install_linux.sh', 'install_linux_dependencies.sh', 'LINUX.md'},
}


def included(name, platform):
    path = PurePosixPath(name)
    if name in ROOT_FILES | EXAMPLES | LAUNCHERS[platform]:
        return True
    if len(path.parts) == 1:
        return path.suffix == '.py'
    if path.parts[0] in ('gedcom', 'genealogy', 'project'):
        return path.suffix == '.py'
    return path.parts[0] == 'docs' and path.suffix == '.md'


def windows_wrapper(filename):
    return (
        '@echo off\r\nsetlocal\r\n'
        f'if not exist "%~dp0Programm\\{filename}" (\r\n'
        '  echo Der Unterordner Programm fehlt. Bitte zuerst die gesamte ZIP-Datei entpacken.\r\n'
        '  pause\r\n  exit /b 1\r\n)\r\n'
        f'call "%~dp0Programm\\{filename}"\r\nexit /b %errorlevel%\r\n'
    )


def package(source, output, revision, commit, names):
    output.mkdir(parents=True, exist_ok=True)
    root = 'Ahnen-Netz/'
    for platform, launchers in LAUNCHERS.items():
        prefix = root + 'Programm/' if platform == 'Windows' else root
        filename = output / f'Ahnen-Netz-{platform}.zip'
        with ZipFile(filename, 'x', ZIP_DEFLATED) as archive:
            for name in sorted(name for name in names if included(name, platform)):
                if name == 'VERSION.txt':
                    archive.writestr(prefix + name, revision + '\n')
                elif name == 'BUILD_INFO.txt':
                    contents = (source / name).read_bytes().rstrip()
                    archive.writestr(prefix + name, contents + f'\nRelease {revision} from commit {commit}.\n'.encode())
                else:
                    archive.write(source / name, prefix + name)
            if platform == 'Windows':
                for launcher in ('install_windows.bat', 'start_windows.bat'):
                    archive.writestr(root + launcher, windows_wrapper(launcher))
                readme = (
                    f'Ahnen-Netz-Betrachter {revision} – Windows\r\n\r\n'
                    '1. Die gesamte ZIP-Datei entpacken.\r\n'
                    '2. install_windows.bat einmal doppelklicken. Die Einrichtung benötigt Internet.\r\n'
                    '3. start_windows.bat zum Starten doppelklicken.\r\n\r\n'
                    'Zum Ausprobieren: Programm\\examples\\demo.ged öffnen.\r\n'
                )
                archive.writestr(root + 'README.txt', readme.encode('utf-8-sig'))
        with ZipFile(filename) as archive:
            assert archive.testzip() is None
            assert {prefix + item for item in launchers | {'main.py', 'examples/demo.ged'}} <= set(archive.namelist())
            print(f'{filename}: {len(archive.namelist())} files')


if __name__ == '__main__':
    source, output, tag, commit = sys.argv[1:]
    current = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip()
    if current != commit:
        raise SystemExit('Unexpected source commit')
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=source).decode('utf-8').split('\0')
    package(Path(source), Path(output), tag.removeprefix('v'), current, set(filter(None, names)))
