"""Content-only guard for client updates.

Passes only if the change touches index.html, and only the text inside
<!-- EDITABLE:name --> ... <!-- /EDITABLE:name --> markers, using tags and
classes the page already uses. Anything else counts as a layout change and needs Pete.

Usage (from the repo root):  python3 _updates/check.py [base]   (base defaults to main)
"""
import re
import subprocess
import sys

REGION = re.compile(r'(<!-- EDITABLE:([\w-]+) -->)(.*?)(<!-- /EDITABLE:\2 -->)', re.S)
FORBIDDEN = [
    (re.compile(r'<\s*(script|style|iframe|link|meta|object|embed|form|input)\b', re.I), 'adds a script, style, embed or form'),
    (re.compile(r'\sstyle\s*=', re.I), 'uses inline styling'),
    (re.compile(r'\son\w+\s*=', re.I), 'adds a script event handler'),
]
TAG = re.compile(r'<\s*([a-zA-Z][\w-]*)')
CLASS = re.compile(r'class\s*=\s*"([^"]*)"')
HREF = re.compile(r'(?:href|src)\s*=\s*"([^"]*)"', re.I)
CONTENT_FILES = {'index.html'}


def skeleton(html):
    return REGION.sub(lambda m: m.group(1) + m.group(4), html)


def check_html(base, new):
    problems = []
    if skeleton(base) != skeleton(new):
        problems.append('Something outside the editable areas changed (or a marker was moved/removed).')
    base_tags = {t.lower() for t in TAG.findall(base)}
    base_classes = {c for cs in CLASS.findall(base) for c in cs.split()}
    for m in REGION.finditer(new):
        name, inner = m.group(2), m.group(3)
        for pattern, why in FORBIDDEN:
            if pattern.search(inner):
                problems.append(f'"{name}" {why}.')
        new_tags = {t.lower() for t in TAG.findall(inner)} - base_tags
        if new_tags:
            problems.append(f'"{name}" uses new HTML elements: {", ".join(sorted(new_tags))}.')
        new_classes = {c for cs in CLASS.findall(inner) for c in cs.split()} - base_classes
        if new_classes:
            problems.append(f'"{name}" uses new style classes: {", ".join(sorted(new_classes))}.')
        for url in HREF.findall(inner):
            if not url.startswith(('https://', '#', 'mailto:', 'tel:', 'images/')):
                problems.append(f'"{name}" has a link that is not a secure https link: {url}')
    return problems


def check_files(changed):
    other = sorted(set(changed) - CONTENT_FILES)
    return [f'Files other than the page text changed: {", ".join(other)}.'] if other else []


def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True, check=True).stdout


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else 'main'
    changed = git('diff', '--name-only', base).split() + git('ls-files', '--others', '--exclude-standard').split()
    problems = check_files(changed)
    if 'index.html' in changed:
        problems += check_html(git('show', f'{base}:index.html'), open('index.html', encoding='utf-8').read())
    if problems:
        print('LAYOUT CHECK FAILED. Do not commit; ask Pete first:')
        print('\n'.join('- ' + p for p in problems))
        sys.exit(1)
    print('OK: content-only change.' if changed else 'OK: nothing changed.')


if __name__ == '__main__':
    main()
