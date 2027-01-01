"""Stage exact local Unity packages from a trusted directory. No downloads."""
import json
from pathlib import Path
import argparse
import shutil
import tempfile

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--upm',type=Path,required=True,help='Directory of extracted name@version Unity packages')
    args=cli.parse_args()
    source=args.upm.resolve(strict=True)
    unity=Path(__file__).resolve().parent/'Unity'
    root=unity/'Upm'
    if root.exists() or root.is_symlink():
        raise SystemExit('Unity/Upm already exists. Existing packages were not changed.')
    data=json.loads((unity/'Gilberta/Packages/manifest.json').read_text('utf8'))
    copies=[]
    for key, link in data['dependencies'].items():
        if not link.startswith('file:'):
            continue
        name=link.rsplit('/',1)[1]
        folder=source/name
        if not name.startswith(key+'@') or folder.resolve().parent!=source:
            raise ValueError(name)
        package=json.loads((folder/'package.json').read_text('utf-8-sig'))
        if package['name']+'@'+package['version']!=name:
            raise ValueError('Wrong dependency '+name)
        copies.append(folder)
    with tempfile.TemporaryDirectory(dir=unity) as tmp:
        stage=Path(tmp)/'Upm'
        for folder in copies:
            shutil.copytree(folder,stage/folder.name,ignore=shutil.ignore_patterns('.git','node_modules','Library','Temp'))
        stage.rename(root)
    print('Local Unity packages:',len(copies))

if __name__=='__main__':
    main()
