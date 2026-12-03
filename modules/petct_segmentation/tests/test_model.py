import unittest

try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None, "PyTorch is not installed")
class ModelTests(unittest.TestCase):
    def test_all_fusion_modes_preserve_spatial_size(self):
        from modules.petct_segmentation.model import PETCTFusionNet
        x = torch.rand(1, 2, 32, 32)
        for mode in ("pet", "ct", "early", "late", "hyper"):
            model = PETCTFusionNet(mode, widths=(8, 16, 32)).eval()
            with torch.inference_mode():
                y = model(x)
            self.assertEqual(tuple(y.shape), (1, 1, 32, 32), mode)

    def test_loss_is_finite(self):
        from modules.petct_segmentation.model import dice_focal_loss
        loss = dice_focal_loss(torch.zeros(2, 1, 8, 8), torch.zeros(2, 1, 8, 8))
        self.assertTrue(torch.isfinite(loss))


if __name__ == "__main__":
    unittest.main()
