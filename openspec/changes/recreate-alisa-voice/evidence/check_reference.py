"""Сверка с локальной копией выбранного коммита. Используется только Python 3.10+."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

REVISION = 'a0850352a1ad289e318019927ffba51de6da6953'
FIXTURE = Path(__file__).with_name('reference.json')


def collect(root):
    revision = subprocess.check_output(
        ['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != REVISION:
        raise SystemExit(f'Нужен коммит {REVISION}, получен {revision}')
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(root), str(root / 'engines/bridge')]
    from alisa_cli import __version__, firmware, runtime, state, storage, network
    from alisa_cli.lighting import frame
    from browser_control import conversation_url

    def audit(folder, name):
        manifest = json.loads((folder / name).read_text(encoding='utf-8'))
        wrong = 0
        for path, digest in manifest['files'].items():
            file = folder / path
            if not file.resolve().is_relative_to(folder) or not file.is_file():
                raise SystemExit(f'Неожиданный файл манифеста {path}')
            wrong += hashlib.sha256(file.read_bytes()).hexdigest() != digest
        return {'entries': len(manifest['files']), 'mismatched': wrong,
                'revision': manifest.get('revision')}

    result = {
        'commit': revision, 'cli_version': __version__,
        'checked_in_manifests': {
            'native': audit(root/'assets/native', 'manifest.json'),
            'root': audit(root, 'package-manifest.json')},
        'defaults': {mode: state.defaults(mode) for mode in state.MODES},
        'native_voices': state.VOICES, 'styles': state.STYLES,
        'architectures': firmware.ARCHITECTURES,
        'boards': {name: {'markers': markers, 'known_pairs_maind_vqe': pairs}
                   for name, (markers, pairs) in firmware.BUILDS.items()},
        'default_commands_utf8': state.command_file(state.DEFAULT_PHRASES).decode(),
        'vectors': [],
    }

    def case(req, args, value):
        result['vectors'].append({'requirement': req, 'input': args, 'expected': value})

    unknown = ('a' * 64, 'b' * 64)
    for model, (markers, pairs) in firmware.BUILDS.items():
        for dt, pair in [(m, unknown) for m in markers] + [(markers[0], p) for p in pairs]:
            case('INS-2', [dt, pair], firmware.classify(dt, pair))
    for dt, pair in [('yandex,bergamot-evt10', unknown), ('yandex,mango', unknown),
                     ('yandex,plum', ('bad', None)), ('x\0YANDEX,PRUNE\0test', unknown)]:
        case('INS-2', [dt, pair], firmware.classify(dt, pair))
    for phrase in ['АЛИСА, открой   чат, пожалуйста!', 'Алиса, СЧЁТ 42',
                   'а' * 100, 'а' * 101, '!!!', 'Алиса']:
        try:
            value = state.normalize_phrase(phrase)
        except ValueError:
            value = {'error': 'ValueError'}
        case('CTL-1', phrase, value)
    for size, old_size, free in [(4097,4097,8396800), (4097,4097,8396799), (1,0,8388608)]:
        case('INS-3', {'new_size':size,'old_size':old_size,'free_bytes':free},
             storage.calculate([('file',bytes(size),False)],{'file':(old_size,'')},free))
    for style in ('red', 'rainbow', 'pulse-blue', 'off'):
        case('LED-1', [style, 0.0], frame(style, 0.0).decode())
    for status in [
        {'phase':'active','audio':{'microphone_frames':8,'microphone_nonzero':3,
          'sent':True,'channel_open':True,'ignored':'text'},'open_source':'control'},
        {'phase':'idle','last_call':{'muted_frames':5},'error':'unexpected'},
        {'phase':'invalid','audio':{},'last_call':{'sent':5},'error':'microphone_bind_failed'}]:
        case('DIA-2', status, runtime.capture_report(status))
    for country in ('RU','DE',None):
        case('NET-1', country, network.classify(country))
    for url in ('https://chatgpt.com/c/00000000-0000-4000-8000-000000000001?q=demo#top',
                'https://example.org/c/00000000-0000-4000-8000-000000000001',
                'https://chatgpt.com/c/wrong'):
        case('BRG-2', url, conversation_url(url))
    return json.loads(json.dumps(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repository', type=Path, help='Локальный каталог доверенного эталона')
    args = parser.parse_args()
    observed = collect(args.repository.resolve())
    saved = json.loads(FIXTURE.read_text(encoding='utf-8'))
    if observed != saved:
        diff = [k for k in sorted(set(saved) | set(observed)) if saved.get(k) != observed.get(k)]
        raise SystemExit('Расхождение с эталоном в разделах ' + ', '.join(diff))
    print(f"Проверено примеров — {len(observed['vectors'])}. Данные совпали с ревизией {REVISION[:8]}")
