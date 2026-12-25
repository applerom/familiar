"""Build the fictional public desk through the installed engine commands."""
import argparse
import html
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def language_link(out, href, label):
    """Keep language navigation outside the accepted reader's data and shell."""
    for path in out.rglob('*.html'):
        text = path.read_text(encoding='utf-8')
        link = ('<a class="demo-language" href="' + html.escape(href, quote=True)
                + '" style="display:inline-flex;align-items:center;min-height:44px;'
                + 'font-size:13px;color:var(--act);white-space:nowrap">'
                + html.escape(label) + '</a>')
        text = text.replace('<span id="desk-feedback-entry"></span>',
                            '<span id="desk-feedback-entry">' + link + '</span>')
        # A phone's lower row holds only its places: the same link opens the quieter list there.
        text = text.replace('<nav id="desk-more" hidden>', '<nav id="desk-more" hidden><a href="'
                            + html.escape(href, quote=True) + '"><span>' + html.escape(label) + '</span></a>')
        path.write_text(text, encoding='utf-8', newline='')


def build_family(root, family, out, environment, *, teaching_copy=False):
    # Run the engine installed alongside this interpreter, even if scripts are off PATH.
    command = [sys.executable, '-m', 'familiar.cli', '--root', str(family)]
    # The English authoring example is labelled even before independent reading.
    subprocess.run(command + ['desk', 'export-demo', '--output', str(out)]
                   + (['--teaching-copy'] if teaching_copy else []), cwd=root,
                   check=True, timeout=600, env=environment)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path, help='Empty site destination')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    environment = dict(os.environ, PYTHONUTF8='1')
    # Build disposable copies, leaving the independently read source families alone.
    with tempfile.TemporaryDirectory(prefix='familiar-demo-families-') as directory:
        temporary = Path(directory)
        for name, source, destination in (
                ('en', root / 'demo', out),
                ('ru', root / 'demo-russian' / 'family', out / 'ru')):
            family = temporary / name
            shutil.copytree(source, family, ignore=shutil.ignore_patterns(
                '.secrets', '.build', 'build-cache', 'snapshots', 'export', '__pycache__'))
            build_family(root, family, destination, environment, teaching_copy=name == 'en')
            language_link(destination, 'ru/' if name == 'en' else '../', 'По-русски' if name == 'en' else 'English')


if __name__ == '__main__':
    main()
