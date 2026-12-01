"""Contract v1.0 adapter. Missing assets never produce a generated image."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path, PureWindowsPath
import re
import subprocess
from threading import Lock
import time
from uuid import uuid4

from PIL import Image

from common.contracts import create_success_result, validate_request
from common.runtime import resolve_workspace_path

from .imaging import ModuleError, postprocess, preprocess, read_patch

MODULE_ID = 'virtual_staining'
PREPROCESS_VERSION = 'stnhcl-rgb256-strict-v1'
UPSTREAM_COMMIT = 'ae5e6af89c9930f888388310827f38ea0892412e'
_runtime = None
_asset_error = ('MODEL_NOT_LOADED', '尚未加载匹配的权重、标签映射和资产说明。')


def get_manifest() -> dict:
    runtime = _runtime
    return {
        'schema_version': '1.0', 'module_id': MODULE_ID,
        'display_name': '虚拟染色（STNHCL）',
        'status': 'experimental' if runtime else 'blocked',
        'task_type': 'image_translation',
        'description': '已染色病理 RGB 图块到指定目标染色；需匹配组织域的真实权重。',
        'inputs': [{'name': 'image', 'kind': 'image', 'required': True,
                    'modality': 'histopathology',
                    'accepted_formats': ['.png', '.jpg', '.jpeg', '.tif', '.tiff'],
                    'constraints': '256×256、单页、8位RGB；metadata.source_stain 和 tissue 必填。无自动切块/缩放。'}],
        'outputs': ['generated_image'],
        'model': {'name': 'STNHCL',
                  'version': runtime['config']['model_version'] if runtime else 'unknown',
                  'weights_sha256': runtime['sha256'] if runtime else 'unknown'},
        'preprocess_version': PREPROCESS_VERSION,
        'device_requirements': 'PyTorch；CPU/CUDA；batch_size=1（性能待测）',
        'limitations': ['未通过真实权重验收，不能标记 ready。',
                        '不支持 WSI、未染色图像或未经验证的组织域。',
                        '不将肾脏标签映射套用于肺组织，不报告未经计算的指标。',
                        '尚无真实模型输出与原始代码输出对照。']
                        + ([] if runtime else [_asset_error[1]]),
    }


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _code_commit():
    try:
        return subprocess.check_output(
            ['git', '-C', str(Path(__file__).parent), 'rev-parse', 'HEAD'],
            stderr=subprocess.DEVNULL, text=True, timeout=3).strip()
    except (OSError, subprocess.SubprocessError):
        return 'unknown'


def load_model(config: dict) -> None:
    """Initialize once. Expected missing/invalid assets leave the module blocked.

    Configuration changes require reinitialization with no in-flight requests.
    Only load checkpoints from the recorded, trusted source.
    """
    global _runtime, _asset_error
    _runtime = None
    try:
        if not isinstance(config, dict):
            raise ModuleError('missing_asset', 'INVALID_ASSET_CONFIG', '模型配置必须为字典。')
        required = ['checkpoint_path', 'expected_sha256', 'model_version', 'checkpoint_source',
                    'checkpoint_license', 'label_mapping_evidence', 'input_tissue', 'source_stain']
        if any(not isinstance(config.get(key), str) or not config[key].strip()
               or config[key].strip().lower() == 'unknown' for key in required):
            raise ModuleError('missing_asset', 'INCOMPLETE_ASSET_CONFIG', '请补齐权重路径、哈希、来源、许可、版本、组织域与标签映射证据。')
        config = deepcopy(config)
        labels = config.get('target_labels')
        if (not isinstance(labels, dict) or len(labels) != 4
                or any(not isinstance(k, str) or not re.fullmatch(r'[A-Za-z0-9&_-]{1,32}', k)
                       or type(v) is not int for k, v in labels.items())
                or set(labels.values()) != {0, 1, 2, 3}
                or config['source_stain'] not in labels):
            raise ModuleError('missing_asset', 'INVALID_LABEL_MAP', '需要与此权重匹配的四域标签映射，索引为 0–3，并包含来源染色。')
        if not re.fullmatch(r'[0-9a-fA-F]{64}', config['expected_sha256']):
            raise ModuleError('missing_asset', 'INVALID_WEIGHT_HASH', '请填写权重的完整 SHA-256。')
        path = Path(config['checkpoint_path'])
        if not path.is_file():
            raise ModuleError('missing_asset', 'CHECKPOINT_NOT_FOUND', '权重文件不存在，请检查本地模型配置。')
        digest = _sha256(path)
        if digest != config['expected_sha256'].lower():
            raise ModuleError('missing_asset', 'WEIGHT_HASH_MISMATCH', '权重校验失败，请核对版本与文件完整性。')
        import torch
        from .vendor.generator import ResnetGenerator
        device = torch.device(config.get('device', 'cpu'))
        if device.type not in {'cpu', 'cuda'} or (device.type == 'cuda' and not torch.cuda.is_available()):
            raise ModuleError('missing_asset', 'DEVICE_UNAVAILABLE', '指定的推理设备不可用。')
        # weights_only=True never falls back to unrestricted pickle loading.
        checkpoint = torch.load(path, map_location='cpu', weights_only=True)
        if not isinstance(checkpoint, dict) or not isinstance(checkpoint.get('genA2B'), dict):
            raise ModuleError('missing_asset', 'INVALID_CHECKPOINT', '需要官方保存格式，包含 genA2B 状态字典。')
        model = ResnetGenerator(input_nc=3, output_nc=3, ngf=64, n_blocks=8, img_size=256)
        model.load_state_dict(checkpoint['genA2B'], strict=True)
        model.to(device).eval()
        _runtime = {'model': model, 'torch': torch, 'device': device,
                    'config': config, 'sha256': digest, 'code_commit': _code_commit(), 'lock': Lock()}
        _asset_error = None
    except ModuleError as error:
        _asset_error = (error.code, error.message)
    except ImportError:
        _asset_error = ('MISSING_DEPENDENCY', '缺少模块推理依赖，请按模块 README 安装兼容的 PyTorch。')
    except Exception:
        logging.getLogger(__name__).exception('STNHCL model initialization failed')
        _asset_error = ('MODEL_LOAD_FAILED', '模型加载失败，请核对权重结构、依赖及设备；详见服务日志。')


def _relative_path(root, value):
    if (not isinstance(value, str) or not value or '\\' in value or ':' in value
            or Path(value).is_absolute() or PureWindowsPath(value).is_absolute()
            or '..' in Path(value).parts):
        raise ModuleError('invalid_input', 'INVALID_INPUT_PATH', '输入路径必须是工作区内的相对路径。')
    try:
        return resolve_workspace_path(root, value, require_exists=True)
    except FileNotFoundError:
        raise ModuleError('invalid_input', 'INPUT_NOT_FOUND', '输入文件不存在，请重新上传。') from None
    except ValueError:
        raise ModuleError('invalid_input', 'INVALID_INPUT_PATH', '输入路径不能离开任务工作区。') from None


def _validate(request, context):
    if not isinstance(request, dict) or request.get('schema_version') != '1.0' or request.get('module_id') != MODULE_ID:
        raise ModuleError('invalid_input', 'INVALID_REQUEST', '请使用 virtual_staining 的 1.0 版请求。')
    if not isinstance(request.get('request_id'), str) or not request['request_id'].strip():
        raise ModuleError('invalid_input', 'MISSING_REQUEST_ID', '缺少 request_id。')
    inputs = request.get('inputs')
    if not isinstance(inputs, dict) or not isinstance(inputs.get('image'), dict):
        raise ModuleError('invalid_input', 'MISSING_REQUIRED_INPUT', '缺少必需输入：image。')
    if set(inputs) != {'image'}:
        raise ModuleError('invalid_input', 'UNEXPECTED_INPUT', '此模块只接受 image 输入。')
    options = request.get('options', {})
    if not isinstance(options, dict) or set(options) != {'target_stain'} or not isinstance(options['target_stain'], str) or not options['target_stain'].strip():
        raise ModuleError('invalid_input', 'INVALID_OPTIONS', 'options 仅支持必填的 target_stain。')
    metadata = inputs['image'].get('metadata', {})
    if not isinstance(metadata, dict) or any(not isinstance(metadata.get(k), str) or not metadata[k].strip() for k in ['source_stain', 'tissue']):
        raise ModuleError('invalid_input', 'MISSING_IMAGE_METADATA', '请提供 metadata.source_stain 和 tissue。')
    if not isinstance(context, dict) or not all(context.get(k) for k in ['workspace_dir', 'output_dir', 'device']):
        raise ModuleError('invalid_input', 'INVALID_CONTEXT', '任务上下文缺少工作区、输出目录或设备。')
    root = Path(context['workspace_dir']).resolve()
    output = Path(context['output_dir']).resolve()
    if not root.is_dir() or output == root or not output.is_relative_to(root):
        raise ModuleError('invalid_input', 'INVALID_OUTPUT_PATH', '输出目录必须位于任务工作区内的独立目录。')
    path = _relative_path(root, inputs['image'].get('path'))
    if path.is_relative_to(output):
        raise ModuleError('invalid_input', 'INPUT_OUTPUT_OVERLAP', '输入文件不能位于输出目录内。')
    shared_error = validate_request(request, root)
    if shared_error:
        raise ModuleError('invalid_input', 'INVALID_REQUEST', shared_error)
    return root, output, path, read_patch(path), metadata, options['target_stain']


def run(request: dict, context: dict) -> dict:
    started = datetime.now(timezone.utc).isoformat()
    tick = time.perf_counter()
    runtime = _runtime  # Keep one model/config snapshot for this request.
    trace = request.get('trace', {}) if isinstance(request, dict) else {}
    trace = trace if isinstance(trace, dict) else {}
    request_id = request.get('request_id') if isinstance(request, dict) else None
    request_id = request_id if isinstance(request_id, str) and request_id.strip() else 'unknown'
    result = create_success_result(
        request_id, MODULE_ID,
        prediction={'task_type': 'image_translation', 'label': None, 'score': None,
                    'score_name': None, 'endpoint': None, 'horizon_days': None},
        provenance={'input_source': trace.get('dataset_id', 'unknown'),
                       'input_sample_id': trace.get('sample_id', 'unknown'),
                       'preprocess_version': PREPROCESS_VERSION,
                       'code_commit': runtime['code_commit'] if runtime else 'unknown',
                       'model_name': 'STNHCL',
                       'model_version': runtime['config']['model_version'] if runtime else 'unknown',
                       'weights_sha256': runtime['sha256'] if runtime else 'unknown',
                       'device': str(runtime['device']) if runtime else 'unknown',
                       'started_at': started, 'duration_ms': 0},
    )
    try:
        root, output, path, rgb, metadata, target = _validate(request, context)
        if runtime is None:
            raise ModuleError('missing_asset', *_asset_error)
        config = runtime['config']
        if metadata['source_stain'] != config['source_stain'] or metadata['tissue'] != config['input_tissue']:
            raise ModuleError('invalid_input', 'MODEL_DOMAIN_MISMATCH', '输入组织或来源染色与此权重的验证域不匹配。')
        if target not in config['target_labels'] or target == config['source_stain']:
            raise ModuleError('invalid_input', 'UNSUPPORTED_TARGET_STAIN', '目标染色不在此权重的已登记转换范围内。')
        if str(context['device']) != str(runtime['device']):
            raise ModuleError('invalid_input', 'DEVICE_MISMATCH', '任务设备与启动时加载模型的设备不一致。')
        torch = runtime['torch']
        tensor = torch.from_numpy(preprocess(rgb)).to(runtime['device'])
        label = torch.zeros((1, 1, 4), device=runtime['device'])
        label[0, 0, config['target_labels'][target]] = 1.0
        # Upstream GramLIN stores intermediate tensors on self; serialize forwards.
        with runtime['lock'], torch.inference_mode():
            generated = runtime['model'](tensor, label, runtime['device'])[0]
        rendered = postprocess(generated.detach().cpu().numpy())
        output.mkdir(parents=True, exist_ok=True)
        destination = output / ('stain_' + uuid4().hex + '.png')
        with destination.open('xb') as stream:
            Image.fromarray(rendered).save(stream, format='PNG')
        result['status'] = 'ok'
        result['artifacts'] = [{'kind': 'generated_image', 'path': destination.relative_to(output).as_posix(),
                                'mime_type': 'image/png', 'metadata': {
                                    'width': 256, 'height': 256, 'color_space': 'RGB',
                                    'source_stain': metadata['source_stain'], 'target_stain': target,
                                    'tissue': metadata['tissue'], 'input_sha256': _sha256(path),
                                    'output_sha256': _sha256(destination), 'upstream_commit': UPSTREAM_COMMIT}}]
        result['warnings'] = ['实验模块，尚未完成真实权重基准对照与团队验收。']
    except ModuleError as error:
        result['status'] = error.status
        result['prediction'] = None
        result['error'] = {'code': error.code, 'message': error.message, 'retryable': False}
    except Exception:
        logger = context.get('logger') if isinstance(context, dict) else None
        (logger or logging.getLogger(__name__)).exception('STNHCL inference failed request_id=%s', result['request_id'])
        result['status'] = 'inference_error'
        result['prediction'] = None
        result['error'] = {'code': 'INFERENCE_FAILED', 'message': '推理失败，请凭 request_id 查看服务日志。', 'retryable': False}
    result['provenance']['duration_ms'] = round((time.perf_counter() - tick) * 1000, 3)
    return result
