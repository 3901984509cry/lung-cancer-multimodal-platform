from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
from threading import Lock
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from common.contracts import validate_result

from modules.virtual_staining import adapter
from modules.virtual_staining.imaging import ModuleError, postprocess, preprocess


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'input').mkdir()
        self.image_path = self.root / 'input' / 'patch.png'
        self.rgb = np.random.default_rng(13).integers(0, 256, (256, 256, 3), dtype=np.uint8)
        Image.fromarray(self.rgb).save(self.image_path)
        self.request = {'schema_version': '1.0', 'request_id': 'synthetic-test-001',
                        'module_id': 'virtual_staining',
                        'inputs': {'image': {'path': 'input/patch.png',
                                             'metadata': {'source_stain': 'HE', 'tissue': 'synthetic'}}},
                        'options': {'target_stain': 'PAS'},
                        'trace': {'dataset_id': 'synthetic-test-only', 'sample_id': 'test-001'}}
        self.context = {'workspace_dir': self.root, 'output_dir': self.root / 'output',
                        'device': 'cpu', 'logger': None}
        adapter.load_model({})
        self.addCleanup(adapter.load_model, {})

    def run_request(self):
        result = adapter.run(self.request, self.context)
        json.dumps(result, allow_nan=False)
        validate_result(result, output_dir=self.context['output_dir'],
                        require_artifacts_exist=result['status'] == 'ok')
        for key in ['request_id', 'module_id', 'status', 'provenance']:
            self.assertIn(key, result)
        return result

    def assert_failure(self, code, status='invalid_input'):
        result = self.run_request()
        self.assertEqual(result['status'], status)
        self.assertEqual(result['error']['code'], code)
        self.assertEqual(result['artifacts'], [])
        self.assertFalse((self.root / 'output').exists())
        self.assertNotIn(str(self.root), json.dumps(result))

    def asset_config(self):
        return {'checkpoint_path': str(self.root / 'absent.pt'), 'expected_sha256': '0' * 64,
                'model_version': 'test-only', 'checkpoint_source': 'synthetic-test-only',
                'checkpoint_license': 'test-only', 'label_mapping_evidence': 'test-only',
                'input_tissue': 'synthetic', 'source_stain': 'HE',
                'target_labels': {'PASM': 0, 'HE': 1, 'PAS': 2, 'MAS': 3}}

    def test_manifest_blocked_and_serializable(self):
        manifest = adapter.get_manifest()
        self.assertEqual(manifest['status'], 'blocked')
        self.assertEqual(manifest['module_id'], 'virtual_staining')
        json.dumps(manifest, allow_nan=False)

    def test_valid_patch_missing_assets_no_output(self):
        self.assert_failure('INCOMPLETE_ASSET_CONFIG', 'missing_asset')

    def test_missing_input(self):
        self.request['inputs'] = {}
        self.assert_failure('MISSING_REQUIRED_INPUT')

    def test_bad_request_schema(self):
        self.request['schema_version'] = '2.0'
        self.assert_failure('INVALID_REQUEST')

    def test_missing_file(self):
        self.request['inputs']['image']['path'] = 'input/absent.png'
        self.assert_failure('INPUT_NOT_FOUND')

    def test_traversal_absolute_and_windows_paths(self):
        for value in ['../patch.png', str(self.image_path), 'C:/patch.png', 'input/../input/patch.png', 'input\\patch.png']:
            with self.subTest(value=value):
                self.request['inputs']['image']['path'] = value
                self.assert_failure('INVALID_INPUT_PATH')

    def test_output_escapes_workspace(self):
        self.context['output_dir'] = self.root.parent / 'elsewhere'
        self.assert_failure('INVALID_OUTPUT_PATH')

    def test_output_is_workspace(self):
        self.context['output_dir'] = self.root
        self.assert_failure('INVALID_OUTPUT_PATH')

    def test_input_in_output_directory(self):
        self.context['output_dir'] = self.root / 'input'
        self.assert_failure('INPUT_OUTPUT_OVERLAP')

    def test_symlink_input_escape(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / 'external.png'
            Image.fromarray(self.rgb).save(target)
            link = self.root / 'input' / 'link.png'
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest('OS does not permit symlink creation')
            self.request['inputs']['image']['path'] = 'input/link.png'
            self.assert_failure('INVALID_INPUT_PATH')

    def test_wrong_size(self):
        Image.new('RGB', (512, 256)).save(self.image_path)
        self.assert_failure('INVALID_IMAGE_SIZE')

    def test_wrong_channels(self):
        for mode in ['L', 'RGBA', 'P']:
            with self.subTest(mode=mode):
                Image.new(mode, (256, 256)).save(self.image_path)
                self.assert_failure('INVALID_IMAGE_MODE')

    def test_multipage_tiff(self):
        path = self.root / 'input' / 'multi.tiff'
        Image.fromarray(self.rgb).save(path, save_all=True, append_images=[Image.fromarray(self.rgb)])
        self.request['inputs']['image']['path'] = 'input/multi.tiff'
        self.assert_failure('INVALID_IMAGE_MODE')

    def test_corrupt_image(self):
        self.image_path.write_bytes(b'not an image')
        self.assert_failure('UNREADABLE_IMAGE')

    def test_wrong_extension(self):
        self.request['inputs']['image']['path'] = 'input/patch.bmp'
        Image.fromarray(self.rgb).save(self.root / 'input' / 'patch.bmp')
        self.assert_failure('UNSUPPORTED_FORMAT')

    def test_missing_metadata(self):
        self.request['inputs']['image']['metadata'] = {}
        self.assert_failure('MISSING_IMAGE_METADATA')

    def test_invalid_options(self):
        for options in [{}, {'target_stain': 'PAS', 'resize': True}, {'target_stain': 2}]:
            with self.subTest(options=options):
                self.request['options'] = options
                self.assert_failure('INVALID_OPTIONS')

    def test_missing_checkpoint(self):
        adapter.load_model(self.asset_config())
        self.assert_failure('CHECKPOINT_NOT_FOUND', 'missing_asset')

    def test_hash_mismatch_before_deserialization(self):
        config = self.asset_config()
        Path(config['checkpoint_path']).write_bytes(b'this is not a checkpoint')
        adapter.load_model(config)
        self.assert_failure('WEIGHT_HASH_MISMATCH', 'missing_asset')

    def test_label_map_must_be_bijective(self):
        config = self.asset_config()
        config['target_labels']['PAS'] = 0
        adapter.load_model(config)
        self.assert_failure('INVALID_LABEL_MAP', 'missing_asset')

    def test_preprocess_and_encoding_preserve_rgb(self):
        normalized = preprocess(self.rgb)
        self.assertEqual(normalized.shape, (1, 3, 256, 256))
        self.assertEqual(normalized.dtype, np.float32)
        np.testing.assert_array_equal(postprocess(normalized), self.rgb)
        self.assertEqual(preprocess(np.zeros_like(self.rgb)).min(), -1)
        self.assertEqual(preprocess(np.full_like(self.rgb, 255)).max(), 1)

    def test_invalid_model_output(self):
        for output in [np.zeros((1, 3, 128, 128)), np.full((1, 3, 256, 256), np.nan),
                       np.full((1, 3, 256, 256), 2.0)]:
            with self.subTest(shape=output.shape):
                with self.assertRaises(ModuleError):
                    postprocess(output)

    def test_success_contract_with_explicit_test_double(self):
        # This tests orchestration only. Identity output is NEVER a stain model.
        class Tensor:
            def __init__(self, array): self.array = array
            def to(self, device): return self
            def __setitem__(self, index, value): self.array[index] = value
            def detach(self): return self
            def cpu(self): return self
            def numpy(self): return self.array

        class InferenceContext:
            def __enter__(self): return self
            def __exit__(self, *args): return False

        class TorchDouble:
            @staticmethod
            def from_numpy(array): return Tensor(array)
            @staticmethod
            def zeros(shape, device): return Tensor(np.zeros(shape))
            @staticmethod
            def inference_mode(): return InferenceContext()

        calls = []

        def identity_double(tensor, label, device):
            calls.append(label.array.copy())
            return (tensor,)

        runtime = {'torch': TorchDouble, 'model': identity_double, 'device': 'cpu',
                   'config': self.asset_config(), 'code_commit': 'unknown',
                   'sha256': 'test-double-not-a-weight-hash', 'lock': Lock()}
        before = self.image_path.read_bytes()
        with patch.object(adapter, '_runtime', runtime):
            result = self.run_request()
        self.assertEqual(result['status'], 'ok')
        artifact = result['artifacts'][0]
        path = self.context['output_dir'] / artifact['path']
        self.assertTrue(path.is_relative_to(self.context['output_dir']))
        with Image.open(path) as generated:
            self.assertEqual(generated.mode, 'RGB')
            np.testing.assert_array_equal(np.asarray(generated), self.rgb)
        self.assertEqual(self.image_path.read_bytes(), before)
        self.assertEqual(artifact['metadata']['input_sha256'], hashlib.sha256(before).hexdigest())
        np.testing.assert_array_equal(calls[0], [[[0., 0., 1., 0.]]])
        # Exercise dispatch against the actual registry, with readiness only in
        # this synthetic fixture. The real catalog remains planned/unmodified.
        from common.registry import ModuleRegistry
        from modules.catalog import ModuleDefinition
        registry = ModuleRegistry([ModuleDefinition('virtual_staining', 'test-only',
                                  'image_translation', 'ready', True, 'test-only', 'synthetic fixture')])
        registry.register_adapter('virtual_staining', adapter.run)
        with patch.object(adapter, '_runtime', runtime):
            dispatched = registry.execute(deepcopy(self.request), self.context)
        self.assertEqual(dispatched['status'], 'ok', dispatched.get('error'))
        self.assertNotEqual(dispatched['artifacts'][0]['path'], artifact['path'])
        self.assertEqual(adapter.get_manifest()['status'], 'blocked')

    def test_missing_request_id_still_returns_valid_error_contract(self):
        self.request.pop('request_id')
        self.assert_failure('MISSING_REQUEST_ID')

    def test_non_object_request_still_returns_valid_error_contract(self):
        self.request = None
        self.assert_failure('INVALID_REQUEST')

    def test_shared_request_validation_rejects_invalid_trace(self):
        self.request['trace'] = []
        self.assert_failure('INVALID_REQUEST')

    def test_domain_mismatch_prevents_model_call(self):
        runtime = {'device': 'cpu', 'config': self.asset_config(), 'code_commit': 'unknown', 'sha256': 'test-only'}
        self.request['inputs']['image']['metadata']['tissue'] = 'lung'
        with patch.object(adapter, '_runtime', runtime):
            self.assert_failure('MODEL_DOMAIN_MISMATCH')


if __name__ == '__main__':
    unittest.main()
