"""Build the three-file update protocol supported by installed V48 launchers."""
import hashlib
import base64
import json
from pathlib import Path
import sys
import zipfile

from telecom_updater import atomic_json, validate_package, version_info


ROOT = Path(__file__).resolve().parents[1]


def build_release(source, output):
    source, output = Path(source), Path(output)
    meta = version_info(source)
    version = meta['version']
    names = ['telecom_core_app.pyw', f'workflow_v{version}.py', 'version.json']
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f'telecom_core_update_v{version}.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in names:
            item = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            z.writestr(item, (source / name).read_bytes())
    payload = archive.read_bytes()
    manifest = dict(meta, package=archive.name, size=len(payload), sha256=hashlib.sha256(payload).hexdigest())
    validate_package(payload, manifest)
    atomic_json(output / 'latest.json', manifest)
    return manifest


def prepare_payload():
    version = version_info(ROOT / 'app')['version']
    if version >= 50:
        workflow = ROOT / 'app' / f'workflow_v{version}.py'
        marker = '\n\n# BEGIN TELECOM CLOUD CLIENT\n'
        baseline = workflow.read_text(encoding='utf-8').split(marker)[0]
        planning_marker = '\n\n# BEGIN TELECOM AFTER PLANNER\n'
        baseline = baseline.split(planning_marker)[0]
        field_marker = '\n\n# BEGIN TELECOM FIELD SURVEY\n'
        baseline = baseline.split(field_marker)[0]
        route_marker = '\n\n# BEGIN TELECOM CONNECTION ROUTES\n'
        baseline = baseline.split(route_marker)[0]
        completion_marker = '\n\n# BEGIN TELECOM COMPLETION\n'
        baseline = baseline.split(completion_marker)[0]
        sort_marker = '\n\n# BEGIN TELECOM TABLE SORT\n'
        baseline = baseline.split(sort_marker)[0]
        if version >= 63:
            baseline += sort_marker + (ROOT / 'planning' / 'table_sort.py').read_text(encoding='utf-8')
        if version >= 61:
            baseline += completion_marker + (ROOT / 'planning' / 'completion.py').read_text(encoding='utf-8')
        if version >= 60:
            baseline += route_marker + (ROOT / 'planning' / 'connection_routes.py').read_text(encoding='utf-8')
            baseline += '\n\n' + (ROOT / 'planning' / 'navigation.py').read_text(encoding='utf-8')
        if version >= 58:
            baseline += field_marker + (ROOT / 'planning' / 'field_survey.py').read_text(encoding='utf-8')
        if version >= 62:
            baseline += '\n\n# BEGIN TELECOM FIELD COMPARISON\n' + (ROOT / 'planning' / 'field_compare.py').read_text(encoding='utf-8')
        if version >= 67:
            baseline += '\n\n# BEGIN TELECOM FIELD OVERLAY\n' + (ROOT / 'planning' / 'field_overlay.py').read_text(encoding='utf-8')
        if version >= 52:
            baseline += planning_marker + (ROOT / 'planning' / 'after_plan.py').read_text(encoding='utf-8')
        if version >= 66:
            baseline += '\n\n# BEGIN TELECOM AFTER ROUTES\n' + (ROOT / 'planning' / 'after_routes.py').read_text(encoding='utf-8')
        if version >= 72:
            baseline += '\n\n# BEGIN TELECOM FIELD SLOTS\n' + (ROOT / 'planning' / 'field_slots.py').read_text(encoding='utf-8')
        if version >= 151:
            baseline += '\n\n# BEGIN TELECOM SURVEY STATUS\n' + (ROOT / 'planning' / 'survey_status.py').read_text(encoding='utf-8')
        if version >= 129:
            baseline += '\n\n# BEGIN TELECOM RN IDENTITY\n' + (ROOT / 'planning' / 'rn_identity.py').read_text(encoding='utf-8')
        if version >= 75:
            baseline += '\n\n# BEGIN TELECOM CORE TRACE\n' + (ROOT / 'planning' / 'core_trace.py').read_text(encoding='utf-8')
        if version >= 76:
            baseline += '\n\n# BEGIN TELECOM FIELD GIS\n' + (ROOT / 'planning' / 'field_gis.py').read_text(encoding='utf-8')
        if version >= 80:
            baseline += '\n\n# BEGIN TELECOM NODE DIAGRAM\n' + (ROOT / 'planning' / 'node_diagram.py').read_text(encoding='utf-8')
        if version >= 82:
            baseline += '\n\n# BEGIN TELECOM CONNECTION HIGHLIGHT\n' + (ROOT / 'planning' / 'connection_highlight.py').read_text(encoding='utf-8')
        if version >= 89:
            baseline += '\n\n# BEGIN TELECOM DESKTOP THEME\n' + (ROOT / 'planning' / 'desktop_theme.py').read_text(encoding='utf-8')
        if version >= 111:
            baseline += '\n\n# BEGIN TELECOM DRAWING TOOLS\n' + (ROOT / 'planning' / 'drawing_tools.py').read_text(encoding='utf-8')
        if version >= 90:
            baseline += '\n\n# BEGIN TELECOM AUTO ALLOCATION\n' + (ROOT / 'planning' / 'auto_allocation.py').read_text(encoding='utf-8')
        if version >= 183:
            baseline += '\n\n# BEGIN TELECOM CORE AUTO ASSIGN\n' + (ROOT / 'planning' / 'core_auto_assign.py').read_text(encoding='utf-8')
        if version >= 92:
            baseline += '\n\n# BEGIN TELECOM MANUAL ALLOCATION\n' + (ROOT / 'planning' / 'manual_allocation.py').read_text(encoding='utf-8')
        if version >= 93:
            baseline += '\n\n# BEGIN TELECOM AFTER IDENTITY\n' + (ROOT / 'planning' / 'after_identity.py').read_text(encoding='utf-8')
        if version >= 95:
            baseline += '\n\n# BEGIN TELECOM AFTER AUTO CONNECT\n' + (ROOT / 'planning' / 'after_autoconnect.py').read_text(encoding='utf-8')
        if version >= 176:
            baseline += '\n\n# BEGIN TELECOM FIELD SAME ID JOIN\n' + (ROOT / 'planning' / 'field_same_id_join.py').read_text(encoding='utf-8')
        if version >= 104:
            baseline += '\n\n# BEGIN TELECOM CORE WORKLIST\n' + (ROOT / 'planning' / 'core_worklist.py').read_text(encoding='utf-8')
        if version >= 114:
            baseline += '\n\n# BEGIN TELECOM CORE LAYOUT\n' + (ROOT / 'planning' / 'core_layout.py').read_text(encoding='utf-8')
        if version >= 122:
            baseline += '\n\n# BEGIN TELECOM CORE LAYOUT MAP\n' + (ROOT / 'planning' / 'core_layout_map.py').read_text(encoding='utf-8')
        if version >= 105:
            baseline += '\n\n# BEGIN TELECOM POPUP MONITOR\n' + (ROOT / 'planning' / 'popup_monitor.py').read_text(encoding='utf-8')
        if version >= 138:
            baseline += '\n\n# BEGIN TELECOM WINDOW NAVIGATION\n' + (ROOT / 'planning' / 'window_navigation.py').read_text(encoding='utf-8')
        if version >= 105:
            baseline += '\n\n# BEGIN TELECOM SAVE DIALOG\n' + (ROOT / 'planning' / 'save_dialog.py').read_text(encoding='utf-8')
        if version >= 117:
            baseline += '\n\n# BEGIN TELECOM STAGE DELETE\n' + (ROOT / 'planning' / 'stage_delete.py').read_text(encoding='utf-8')
        if version >= 119:
            baseline += '\n\n# BEGIN TELECOM REFERENCE DETAILS\n' + (ROOT / 'planning' / 'reference_details.py').read_text(encoding='utf-8')
        if version >= 118:
            baseline += '\n\n# BEGIN TELECOM REFERENCE DRAWING\n' + (ROOT / 'planning' / 'reference_drawing.py').read_text(encoding='utf-8')
        if version >= 187:
            baseline += '\n\n# BEGIN TELECOM OFFMAP LINKS\n' + (ROOT / 'planning' / 'offmap_links.py').read_text(encoding='utf-8')
        if version >= 199:
            baseline += '\n\n# BEGIN TELECOM CABLE ROUTE OVERVIEW\n' + (ROOT / 'planning' / 'cable_route_overview.py').read_text(encoding='utf-8')
        if version >= 203:
            baseline += '\n\n# BEGIN TELECOM CABLE COMMON CORES\n' + (ROOT / 'planning' / 'cable_common_cores.py').read_text(encoding='utf-8')
        if version >= 206:
            baseline += '\n\n# BEGIN TELECOM WORK PHASE\n' + (ROOT / 'planning' / 'work_phase.py').read_text(encoding='utf-8')
        if version >= 207:
            baseline += '\n\n# BEGIN TELECOM HTML VIEW\n' + (ROOT / 'planning' / 'html_view.py').read_text(encoding='utf-8')
        if version >= 208:
            baseline += '\n\n# BEGIN TELECOM WORK VIEWS\n' + (ROOT / 'planning' / 'work_views.py').read_text(encoding='utf-8')
        if version >= 209:
            baseline += '\n\n# BEGIN TELECOM WORK SERVER\n' + (ROOT / 'planning' / 'work_server.py').read_text(encoding='utf-8')
        if version >= 216:
            baseline += '\n\n# BEGIN TELECOM LOGIN VIEW\n' + (ROOT / 'planning' / 'login_view.py').read_text(encoding='utf-8')
        if version >= 229:
            baseline += '\n\n# BEGIN TELECOM TEST DRAWING\n' + (ROOT / 'planning' / 'test_drawing.py').read_text(encoding='utf-8')
        if version >= 327:
            baseline += '\n\n# BEGIN TELECOM SHARE VIEW\n' + (ROOT / 'planning' / 'share_view.py').read_text(encoding='utf-8')
        if version >= 232:
            baseline += '\n\n# BEGIN TELECOM DRAWING PICKER\n' + (ROOT / 'planning' / 'drawing_picker.py').read_text(encoding='utf-8')
        if version >= 239:
            baseline += '\n\n# BEGIN TELECOM DESKTOP SHORTCUT\n' + (ROOT / 'planning' / 'desktop_shortcut.py').read_text(encoding='utf-8')
        if version >= 252:
            baseline += '\n\n# BEGIN TELECOM NEW CABLE AUTO\n' + (ROOT / 'planning' / 'new_cable_auto.py').read_text(encoding='utf-8')
        if version >= 331:
            baseline += '\n\n# BEGIN TELECOM MID SPLICE\n' + (ROOT / 'planning' / 'mid_splice.py').read_text(encoding='utf-8')
        if version >= 365:
            baseline += '\n\n# BEGIN TELECOM RN PORTS\n' + (ROOT / 'planning' / 'rn_ports.py').read_text(encoding='utf-8')
        if version >= 367:
            baseline += '\n\n# BEGIN TELECOM CUT PLAN\n' + (ROOT / 'planning' / 'cut_plan.py').read_text(encoding='utf-8')
        if version >= 374:
            baseline += '\n\n# BEGIN TELECOM RN SWAP\n' + (ROOT / 'planning' / 'rn_swap.py').read_text(encoding='utf-8')
        if version >= 375:
            baseline += '\n\n# BEGIN TELECOM WORK TALLY\n' + (ROOT / 'planning' / 'work_tally.py').read_text(encoding='utf-8')
        if version >= 384:
            baseline += '\n\n# BEGIN TELECOM XLSX DRAWING\n' + (ROOT / 'planning' / 'xlsx_drawing.py').read_text(encoding='utf-8')
        if version >= 386:
            baseline += '\n\n# BEGIN TELECOM DETAIL BULK\n' + (ROOT / 'planning' / 'detail_bulk.py').read_text(encoding='utf-8')
        if version >= 464:
            baseline += '\n\n# BEGIN TELECOM RN IMPACT\n' + (ROOT / 'planning' / 'rn_impact.py').read_text(encoding='utf-8')
        if version >= 465:
            baseline += '\n\n# BEGIN TELECOM LIVE WORK\n' + (ROOT / 'planning' / 'live_work.py').read_text(encoding='utf-8')
        if version >= 486:
            baseline += '\n\n# BEGIN TELECOM CORE MOVE\n' + (ROOT / 'planning' / 'core_move.py').read_text(encoding='utf-8')
        if version >= 552:
            baseline += '\n\n# BEGIN TELECOM AFTER SAME ID\n' + (ROOT / 'planning' / 'after_same_id.py').read_text(encoding='utf-8')
        if version >= 570:
            baseline += '\n\n# BEGIN TELECOM TEST CHANNEL\n' + (ROOT / 'planning' / 'test_channel.py').read_text(encoding='utf-8')
        if version >= 571:
            baseline += '\n\n# BEGIN TELECOM WORK STAGES\n' + (ROOT / 'planning' / 'work_stages.py').read_text(encoding='utf-8')
        workflow.write_text(baseline + marker + (ROOT / 'cloud' / 'client.py').read_text(encoding='utf-8'), encoding='utf-8')
    manifest = build_release(ROOT / 'app', ROOT / 'dist')
    payload = (ROOT / 'dist' / manifest['package']).read_bytes()
    text = base64.b64encode(payload).decode('ascii')
    folder = ROOT / 'release_payload'
    folder.mkdir(exist_ok=True)
    names = []
    for i, offset in enumerate(range(0, len(text), 16384), 1):
        name = f'part-{i:04d}.b64'
        names.append(name)
        (folder / name).write_text(text[offset:offset+16384], encoding='ascii')
    for stale in folder.glob('part-*.b64'):
        if stale.name not in names:
            stale.unlink()
    (folder / 'parts.json').write_text(json.dumps(names, indent=2) + '\n', encoding='utf-8')
    (folder / 'latest.json').write_bytes((ROOT / 'dist' / 'latest.json').read_bytes())
    print(f"Prepared V{manifest['version']} as {len(names)} small transport files.")


def export_verified_payload():
    from materialize_release import read_payload
    manifest, manifest_bytes, payload, contents = read_payload()
    for name, content in contents.items():
        if (ROOT / 'app' / name).read_bytes() != content:
            raise ValueError('Tested application differs from the prepared release: ' + name)
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    (output / manifest['package']).write_bytes(payload)
    (output / 'latest.json').write_bytes(manifest_bytes)
    print(f"V{manifest['version']}: verified {manifest['package']}, {manifest['size']} bytes")


if __name__ == '__main__':
    if '--prepare' in sys.argv:
        prepare_payload()
    else:
        export_verified_payload()
