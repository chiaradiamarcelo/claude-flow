#!/usr/bin/env python3
"""Turn a PIT mutations.xml into the kill-matrix shape mutation-kill-matrix.py reads.

    pit-kills.py --report pit-mutations.xml --base <merge base> \
        [--root <the Gradle root PIT ran in>] --out pit-kills.json

Keeps the mutants on a line the change adds (`git diff -U0 <base>` from --root), so
PIT can mutate whole classes. The report must come from a run with
`fullMutationMatrix`, as pit-run.py configures, or `killingTests` names only the
first failing test.

Leaves out the mutants that no test could kill on purpose: Kotlin's generated null
checks (`Intrinsics.checkNotNull…`), default-argument bridges (`…$default`), the
methods a compiler writes (`equals`, `hashCode`, `toString`, `copy`, `componentN`),
and the returned value of a property getter, which a test of the code that reads the
property kills anyway. A condition inside a custom getter is kept. `--keep-generated` keeps them.

Mutants that timed out, ran out of memory, did not load or broke the run carry no
kill set; they are listed, not kept, so none of them reads as untested. A mutant
no test covers (NO_COVERAGE) is kept with an empty kill set: it is an untested line.

Tests are named `<test class> :: <method>`, as mutation-kill-matrix.py names them:
a nested class `Outer$Inner`, a parameterized invocation `<method>(<params>)[<n>]`.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HUNK = re.compile(r'^@@ -\S+ \+(\d+)(?:,(\d+))? @@')
SEGMENT = re.compile(r'\[([\w-]+):([^\]]*)\]')
PACKAGE = re.compile(r'^\s*package\s+([\w.]+)', re.M)
SOURCE_EXTENSIONS = ('.kt', '.java')
SKIPPED_DIRS = {'build', '.gradle', '.git', 'node_modules', 'out'}

UNSETTLED = {'TIMED_OUT', 'MEMORY_ERROR', 'RUN_ERROR', 'NON_VIABLE', 'STARTED', 'NOT_STARTED'}
GENERATED_METHODS = {'equals', 'hashCode', 'toString', 'copy'}
GENERATED_DESCRIPTIONS = ('Intrinsics', 'checkNotNull', 'checkNotNullParameter',
                          'checkNotNullExpressionValue', '$default')


def changed_lines(diff):
    """Added line numbers per file in a `git diff -U0` (paths as in the `+++ b/` header)."""
    lines, current = {}, None
    for row in diff.splitlines():
        if row.startswith('+++ '):
            current = None if row == '+++ /dev/null' else row[len('+++ b/'):]
            continue
        match = HUNK.match(row)
        if match and current:
            start, count = int(match.group(1)), int(match.group(2) or 1)
            lines.setdefault(current, set()).update(range(start, start + count))
    return lines

def test_name(pit_id):
    """`<class> :: <method>` from a PIT test id such as
    `com.x.FeeTest.[engine:junit-jupiter]/[class:com.x.FeeTest]/[nested-class:Edge]/[method:pays()]`."""
    segments = SEGMENT.findall(pit_id)
    classes = [value for kind, value in segments if kind == 'class']
    if not classes:
        return pit_id
    test_class = '$'.join([classes[0], *(value for kind, value in segments if kind == 'nested-class')])
    method = next((value for kind, value in segments if kind in ('method', 'test-template', 'test-factory')), '')
    invocation = next((value for kind, value in segments if kind.endswith('-invocation')), None)
    if invocation is not None:
        method += f"[{invocation.lstrip('#')}]"
    return f'{test_class} :: {method}'

def tests_of(mutation, tag):
    return [test_name(test) for test in (mutation.findtext(tag) or '').split('|') if test]

def is_generated(method, description):
    """A mutant in code the compiler wrote, which no test can be expected to kill."""
    if any(marker in description for marker in GENERATED_DESCRIPTIONS):
        return True
    accessor = (method.startswith('get') or method.startswith('set')) and len(method) > 3 and method[3].isupper()
    return (method in GENERATED_METHODS or method.startswith('component') or method.endswith('$default')
            or (accessor and 'return' in description))

def source_index(root):
    """`<package dir>/<file name>` -> the path under root, from each source file's
    package declaration: a Kotlin file need not sit in its package's folder."""
    index = {}
    for directory, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIPPED_DIRS and not d.startswith('.')]
        for name in files:
            if not name.endswith(SOURCE_EXTENSIONS):
                continue
            path = os.path.join(directory, name)
            with open(path, errors='replace') as f:
                match = PACKAGE.search(f.read(4096))
            package_dir = match.group(1).replace('.', '/') if match else ''
            index.setdefault(f'{package_dir}/{name}'.lstrip('/'), os.path.relpath(path, root))
    return index

def source_key(mutation):
    package = mutation.findtext('mutatedClass').rsplit('.', 1)[0] if '.' in mutation.findtext('mutatedClass') else ''
    return f"{package.replace('.', '/')}/{mutation.findtext('sourceFile')}".lstrip('/')

def mutant_id(path, mutation):
    mutator = mutation.findtext('mutator').rsplit('.', 1)[-1].replace('Mutator', '')
    index = ','.join(i.text for i in mutation.iter('index'))
    return (f"pit:{path}:{mutation.findtext('lineNumber')} {mutator}: "
            f"{mutation.findtext('description')} [{mutation.findtext('mutatedMethod')} #{index}]")

def kills_from_report(mutations, changed, sources, keep_generated=False):
    """({tests, kills} for mutants on a changed line, the unsettled ones, how many
    generated-code mutants were left out)."""
    kills, unsettled, generated, tests = {}, [], 0, set()
    for mutation in mutations:
        tests.update(tests_of(mutation, 'killingTests'))
        tests.update(tests_of(mutation, 'succeedingTests'))
        path = sources.get(source_key(mutation))
        if path is None or int(mutation.findtext('lineNumber')) not in changed.get(path, set()):
            continue
        if not keep_generated and is_generated(mutation.findtext('mutatedMethod'), mutation.findtext('description') or ''):
            generated += 1
            continue
        identifier = mutant_id(path, mutation)
        while identifier in kills or any(entry.startswith(identifier + ' (') for entry in unsettled):
            identifier += "'"
        if mutation.get('status') in UNSETTLED:
            unsettled.append(f"{identifier} ({mutation.get('status')})")
            continue
        kills[identifier] = sorted(set(tests_of(mutation, 'killingTests')))
    return {'tests': sorted(tests), 'kills': kills}, unsettled, generated

def relative_to(root, changed):
    prefix = subprocess.run(['git', 'rev-parse', '--show-prefix'], cwd=root,
                            capture_output=True, text=True, check=True).stdout.strip()
    return {path[len(prefix):]: lines for path, lines in changed.items() if path.startswith(prefix)}

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--report', required=True)
    parser.add_argument('--base', required=True)
    parser.add_argument('--root', default='.')
    parser.add_argument('--out', required=True)
    parser.add_argument('--keep-generated', action='store_true')
    args = parser.parse_args()
    diff = subprocess.run(['git', 'diff', '-U0', args.base, '--', '.'], cwd=args.root,
                          capture_output=True, text=True, check=True).stdout
    mutations = ET.parse(args.report).getroot().findall('mutation')
    matrix, unsettled, generated = kills_from_report(
        mutations, relative_to(args.root, changed_lines(diff)), source_index(args.root), args.keep_generated)
    with open(args.out, 'w') as f:
        json.dump(matrix, f, indent=1)
    print(f"{len(matrix['kills'])} mutants on changed lines, "
          f"{sum(1 for failed in matrix['kills'].values() if not failed)} unkilled, "
          f"{generated} in compiler-generated code left out", file=sys.stderr)
    for mutant in unsettled:
        print(f'  no kill set (TIMED_OUT: rerun it by hand; an error: write it by hand instead): {mutant}',
              file=sys.stderr)

if __name__ == '__main__':
    main()
