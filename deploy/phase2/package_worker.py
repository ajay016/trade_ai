"""Build the Windows worker zip from an allowlist. No server configuration is copied."""
from pathlib import Path
import json
from zipfile import ZipFile,ZIP_DEFLATED

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OPS=('__init__','remote_agent','transfer_agent','transfer_files','terminal_process','terminal_profile','windows_secrets','provisioning_files','enrollment_probe','mt5_permissions',
     'terminal_start_file','terminal_desktop','mt5_directory','mt5_components','trading_terminal_probe','terminal_update_recovery',
     'worker_diagnostics','terminal_worker','runtime_observation')
def main(directory_seed=None, *, output=None, support=None):
    out=output or HERE/'private'/'windows-worker.zip'
    out.parent.mkdir(exist_ok=True)
    with ZipFile(out,'w',compression=ZIP_DEFLATED) as z:
        for path in sorted((ROOT/'src'/'trading_app').rglob('*.py')):
            z.write(path,path.relative_to(ROOT/'src'))
        tiers=ROOT/'src/trading_app/p2/demo/equity_tiers.json'
        z.write(tiers,tiers.relative_to(ROOT/'src'))
        for package,modules in [('operations',OPS),('reporting',('__init__','mt5_source','history_clock'))]:
            for module in modules:
                name=f'{package}/{module}.py'
                z.write(ROOT/'web'/name,name)
        z.write(HERE/'install.ps1','install.ps1')
        # The host update kit only contains this inner archive. Seed new
        # terminals on upgraded workers as well as on clean installations.
        if directory_seed is not None:
            build, directory = directory_seed
            z.write(directory, f'operations/directories/{build}/servers.dat')
        if support is not None:
            from operations.mt5_components import MANIFEST, PRODUCTS
            folder, manifest = support
            base = 'operations/mt5_support/'
            z.writestr(base + MANIFEST, json.dumps(manifest, sort_keys=True))
            for name in PRODUCTS:
                z.write(folder / name, base + name)
    print(out)
if __name__=='__main__':
    main()
