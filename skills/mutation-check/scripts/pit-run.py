#!/usr/bin/env python3
"""Run PIT on a copy of a Gradle project that does not configure PIT.

    pit-run.py --root <copy> [--project :service] \
        --mutate src/main/kotlin/com/example/bank/application/DepositMoney.kt ... \
        --tests com.example.bank.application.DepositMoneyTest 'com.example.bank.api.*' ... \
        --out pit-mutations.xml

Applies the PIT Gradle plugin through an init script written beside --out, so the
build files stay as they are, and runs `<project>:pitest` with the full mutation
matrix: every test run against every mutant it covers, so each mutant lists every
test that kills it, not only the first. Turn the report into a kill matrix with
pit-kills.py.

--mutate names the changed production files, relative to --root; the script turns
each into the classes it declares (`<package>.<Name>*`, file-level functions
included). --tests takes test class names or patterns, as Gradle's --tests does.
A test source set other than `test` (an `integrationTest` set) is added with
--source-sets.

It builds into --root, so point it at the copy, never the working tree.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

GRADLE_PLUGIN_VERSION = '1.19.0'
PIT_VERSION = '1.22.0'
JUNIT5_PLUGIN_VERSION = '1.2.3'
INIT_SCRIPT = 'pit.init.gradle.kts'

PACKAGE = re.compile(r'^\s*package\s+([\w.]+)', re.M)
# Top-level declarations only: a nested class compiles to Outer$Nested, which the
# outer class's pattern already covers.
DECLARATION = re.compile(
    r'^(?:(?:public|internal|private|abstract|open|sealed|final|data|enum|value|inner|annotation|fun|static)\s+)*'
    r'(?:class|object|interface|record|enum)\s+(\w+)', re.M)


def target_classes(source):
    """The PIT class patterns for one source file: each top-level type it declares, and
    the file's own name, which a Kotlin file's top-level functions compile into
    (`DepositFee.kt` -> `DepositFeeKt`)."""
    path, text = source
    package_match = PACKAGE.search(text)
    prefix = f'{package_match.group(1)}.' if package_match else ''
    stem = os.path.splitext(os.path.basename(path))[0]
    names = [stem, *DECLARATION.findall(text)]
    return sorted({f'{prefix}{name}*' for name in names})

def kotlin_string_list(values):
    return 'listOf(' + ', '.join('"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"' for value in values) + ')'

def init_script(project, classes, tests, source_sets, mutators, threads):
    """An init script that applies PIT to `project` alone.

    The plugin's own junit-platform-launcher is turned off: it is older than the
    JUnit 6 engine Spring Boot 4 brings, and a launcher older than the engine fails
    to discover any test. The project's own launcher runs them instead."""
    sets = ', '.join(f'sourceSets.getByName("{name}")' for name in source_sets)
    return f"""initscript {{
    repositories {{ gradlePluginPortal() }}
    dependencies {{ classpath("info.solidsoft.gradle.pitest:gradle-pitest-plugin:{GRADLE_PLUGIN_VERSION}") }}
}}

allprojects {{
    if (path == "{project}") {{
        pluginManager.withPlugin("java") {{
            apply<info.solidsoft.gradle.pitest.PitestPlugin>()
            val sourceSets = extensions.getByType<SourceSetContainer>()
            extensions.configure<info.solidsoft.gradle.pitest.PitestPluginExtension> {{
                pitestVersion.set("{PIT_VERSION}")
                junit5PluginVersion.set("{JUNIT5_PLUGIN_VERSION}")
                addJUnitPlatformLauncher.set(false)
                targetClasses.set({kotlin_string_list(classes)})
                targetTests.set({kotlin_string_list(tests)})
                testSourceSets.set(listOf({sets}))
                mutators.set({kotlin_string_list(mutators)})
                fullMutationMatrix.set(true)
                failWhenNoMutations.set(false)
                outputFormats.set(listOf("XML"))
                timestampedReports.set(false)
                threads.set({threads})
            }}
        }}
    }}
}}
"""

def project_dir(root, project):
    """Where a Gradle project path lives under the root, by the default layout."""
    return os.path.join(root, *[part for part in project.split(':') if part])

def report_path(root, project):
    return os.path.join(project_dir(root, project), 'build', 'reports', 'pitest', 'mutations.xml')

def gradle(root):
    wrapper = os.path.join(root, 'gradlew')
    return [wrapper] if os.path.exists(wrapper) else ['gradle']

def pitest_task(project):
    return f'{project}:pitest' if project != ':' else 'pitest'

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True)
    parser.add_argument('--project', default=':', help='Gradle project path, such as :service (default the root project)')
    parser.add_argument('--mutate', nargs='+', required=True, metavar='SOURCE_FILE')
    parser.add_argument('--tests', nargs='+', required=True, metavar='TEST_CLASS')
    parser.add_argument('--source-sets', nargs='+', default=['test'], metavar='SOURCE_SET')
    parser.add_argument('--mutators', nargs='+', default=['STRONGER'])
    parser.add_argument('--threads', type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument('--java', help='a JDK home to run Gradle and PIT with, when the default JDK cannot')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    if not os.path.exists(os.path.join(root, 'gradlew')) and not shutil.which('gradle'):
        sys.exit(f'no gradlew in {root} and no gradle on the PATH; write every mutant by hand')
    sources = []
    for path in args.mutate:
        full = os.path.join(root, path)
        if not os.path.isfile(full):
            sys.exit(f'--mutate {path}: not found under --root {root}')
        with open(full) as f:
            sources.append((path, f.read()))
    classes = sorted({pattern for source in sources for pattern in target_classes(source)})

    out = os.path.abspath(args.out)
    script = os.path.join(os.path.dirname(out), INIT_SCRIPT)
    with open(script, 'w') as f:
        f.write(init_script(args.project, classes, args.tests, args.source_sets, args.mutators, args.threads))
    report = report_path(root, args.project)
    if os.path.exists(report):
        os.remove(report)

    java = [f'-Dorg.gradle.java.home={args.java}'] if args.java else []
    command = [*gradle(root), pitest_task(args.project), '--init-script', script, '--console=plain', *java]
    print(f'target classes: {classes}', file=sys.stderr)
    result = subprocess.run(command, cwd=root, capture_output=True, text=True)
    if result.returncode != 0:
        tail = '\n'.join((result.stdout + result.stderr).strip().splitlines()[-30:])
        sys.exit(f'PIT failed (exit {result.returncode}); the last lines it printed:\n{tail}')
    if os.path.exists(report):
        shutil.copyfile(report, out)
    else:
        with open(out, 'w') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<mutations/>\n')

    statuses = {}
    for mutation in ET.parse(out).getroot():
        statuses[mutation.get('status')] = statuses.get(mutation.get('status'), 0) + 1
    print(f'{sum(statuses.values())} mutants: {statuses}', file=sys.stderr)

if __name__ == '__main__':
    main()
