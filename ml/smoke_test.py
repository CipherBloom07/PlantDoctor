"""Synthetic engineering test only; not plant training or accuracy evidence."""
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image
import tensorflow as tf
from train import build_model, export, predict_tflite
from metrics import evaluate, calibrate

def main():
    tf.keras.utils.set_random_seed(2026)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rng = np.random.default_rng(2026)
        rows = []
        for i in range(6):
            path = root/f"{i}.png"
            Image.fromarray(rng.integers(0,256,(160,160,3),dtype=np.uint8)).save(path)
            rows.append((path, i%3))
        for arch in ("mobilenet_v3_small","mobilenet_v2"):
            tf.keras.backend.clear_session()
            model,_ = build_model(arch,3,None)
            assert model(np.zeros((1,160,160,3), dtype=np.float32)).shape == (1,3)
        # Test converter with a minimal network to keep CI resource usage bounded.
        model = tf.keras.Sequential([tf.keras.Input((160,160,3)),
            tf.keras.layers.Rescaling(1/255), tf.keras.layers.GlobalAveragePooling2D(),tf.keras.layers.Dense(3)])
        export(model, rows, root/"candidate")
        scores,_ = predict_tflite(root/"candidate"/"int8.tflite",rows)
        labels = ["plant","unknown","non_plant"]
        y = [y for _,y in rows]
        result = evaluate(scores,y,labels,calibrate(scores,y))
        assert result["count"]==6 and len(result["confusion_matrix"])==3
        assert np.isfinite(scores).all()
        print("SYNTHETIC ENGINEERING SMOKE PASS; no plant accuracy measured")
if __name__ == "__main__":
    main()
