"""Check source-only installs or run all tests with local resources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
UNITY = ROOT / 'Unity'
VOICE = UNITY / 'Tools' / 'Voice'
ASSETS = UNITY / 'Gilberta' / 'Assets'
BRIDGE = ROOT / 'pet-demo'
# The standard source release never bundles recordings, classifier weights or BGE.
EXTERNAL = {
    'test_reaction_timing.Timing.test_every_recorded_variant': 'cue_audio',
    'test_cue_context.Context.test_performed_anchor': 'cue_audio',
    'test_cue_context.Context.test_voice_agrees_with_gesture': 'cue_audio',
    'test_voice46.Voice46.test_cold': 'cue_audio',
    'test_recall_local.RecallTests.test_encoder': 'local/bge-ms',
    'test_speech_scenes.Tests.test_prior': 'acting.json',
}

def missing_resources():
    files = json.loads((ROOT / 'config/resources.json').read_text('utf8'))
    for name in files:
        p = ASSETS / name
        if not p.is_file() or not p.stat().st_size:
            yield 'Assets/' + name
    manifest = json.loads((UNITY/'Gilberta/Packages/manifest.json').read_text('utf8'))
    for key, ref in manifest['dependencies'].items():
        if not ref.startswith('file:'):
            continue
        package = UNITY/'Gilberta/Packages'/ref[5:]/'package.json'
        if not package.is_file():
            yield key
            continue
        data = json.loads(package.read_text('utf-8-sig'))
        if key != data.get('name') or data.get('version') != ref.rsplit('@',1)[1]:
            yield 'wrong package version: ' + key

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item

def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--full', action='store_true', help='Require local recordings and ML models. Run every test.')
    cli.add_argument('--assets', action='store_true', help='Check the local Unity files and packages, without starting Unity.')
    args = cli.parse_args()
    if args.assets:
        missing = list(missing_resources())
        print('Missing or invalid local files:',len(missing))
        for item in missing[:20]:
            print(' -',item)
        return int(bool(missing))
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_DATASETS_OFFLINE='1')
    sys.path[:0] = [str(VOICE),str(BRIDGE)]
    sys.dont_write_bytecode = True
    os.chdir(VOICE)
    for root in (VOICE,BRIDGE):
        for f in root.glob('*.py'):
            compile(f.read_text('utf-8-sig'),str(f),'exec')
    tests = unittest.defaultTestLoader.loadTestsFromNames([p.stem for p in sorted(VOICE.glob('test_*.py'))])
    suite = unittest.TestSuite()
    for case in flatten(tests):
        required = EXTERNAL.get(case.id())
        if required and not args.full and not (VOICE/required).exists():
            print('Local fixture absent:', required, case.id())
            continue
        suite.addTest(case)
    if not suite.countTestCases():
        raise RuntimeError('No project tests found')
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return int(not result.wasSuccessful())

if __name__ == '__main__':
    sys.exit(main())
