"""Research-only two-architecture training and integer export. Requires reviewed local data."""
import argparse
import csv
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
import tensorflow as tf
from validate_dataset import validate
from metrics import calibrate, evaluate

SIZE = 160
ARCHITECTURES = ("mobilenet_v3_small", "mobilenet_v2")
SEED = 2026

def image_array(path):
    with Image.open(path) as image:
        if image.width * image.height > 30_000_000:
            raise ValueError(f"Image exceeds pixel budget: {path.name}")
        image = ImageOps.exif_transpose(image).convert("RGB")
        return np.asarray(image.resize((SIZE, SIZE), Image.Resampling.BILINEAR), dtype=np.float32)

def load_rows(manifest, root, labels):
    validate(manifest, root, set(labels))
    with Path(manifest).open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    # Minimum engineering floor, not proof of statistical adequacy.
    counts = Counter((r["label"], r["split"]) for r in rows)
    floors = {"train":20, "validation":5, "test":5}
    for label in labels:
        for split, minimum in floors.items():
            if counts[label, split] < minimum:
                raise ValueError(f"Need at least {minimum} {split} images for {label}")
    return {split: [(Path(root).resolve()/r["path"], labels.index(r["label"]))
                    for r in rows if r["split"] == split] for split in floors}

def dataset(rows, batch, training=False):
    paths = [str(p) for p,_ in rows]
    y = [y for _,y in rows]
    ds = tf.data.Dataset.from_tensor_slices((paths, tf.constant(y, dtype=tf.int32)))
    def decode(path, label):
        def read(p):
            return image_array(Path(p.numpy().decode("utf-8")))
        x = tf.py_function(read, [path], tf.float32)
        x.set_shape((SIZE, SIZE, 3))
        return x, label
    if training:
        ds = ds.shuffle(len(rows), seed=SEED, reshuffle_each_iteration=True)
    ds = ds.map(decode, num_parallel_calls=2).batch(batch).prefetch(1)
    if training:
        aug = tf.keras.Sequential([tf.keras.layers.RandomFlip("horizontal", seed=SEED),
                                  tf.keras.layers.RandomRotation(.08, seed=SEED+1),
                                  tf.keras.layers.RandomZoom(.12, seed=SEED+2),
                                  tf.keras.layers.RandomContrast(.18, seed=SEED+3)])
        ds = ds.map(lambda x,y: (tf.clip_by_value(aug(x, training=True), 0., 255.), y),
                    num_parallel_calls=1)
    return ds

def build_model(architecture, classes, weights):
    inp = tf.keras.Input((SIZE, SIZE, 3), name="rgb_0_255")
    normalized = tf.keras.layers.Rescaling(1/127.5, offset=-1)(inp)
    if architecture == "mobilenet_v3_small":
        backbone = tf.keras.applications.MobileNetV3Small(
            input_shape=(SIZE,SIZE,3), include_top=False, weights=weights,
            include_preprocessing=False, pooling="avg")
    elif architecture == "mobilenet_v2":
        backbone = tf.keras.applications.MobileNetV2(
            input_shape=(SIZE,SIZE,3), include_top=False, weights=weights, pooling="avg")
    else:
        raise ValueError("Unknown architecture")
    backbone.trainable = weights is None
    x = backbone(normalized, training=False)
    x = tf.keras.layers.Dropout(.2)(x)
    return tf.keras.Model(inp, tf.keras.layers.Dense(classes, name="logits")(x)), backbone

def fit_model(architecture, labels, splits, args):
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED)
    model, backbone = build_model(architecture, len(labels), None if args.weights=="random" else "imagenet")
    train = dataset(splits["train"], args.batch, True)
    val = dataset(splits["validation"], args.batch)
    counts = Counter(y for _,y in splits["train"])
    class_weight = {i: len(splits["train"])/(len(labels)*counts[i]) for i in range(len(labels))}
    def fit(epochs, lr):
        model.compile(optimizer=tf.keras.optimizers.Adam(lr),
                      loss=tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
                      metrics=["sparse_categorical_accuracy"])
        model.fit(train, validation_data=val, epochs=epochs, class_weight=class_weight,
                  callbacks=[tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True)])
    fit(args.epochs, 1e-3)
    if args.weights == "imagenet" and args.fine_tune > 0:
        backbone.trainable = True
        for layer in backbone.layers[:-20]:
            layer.trainable = False
        for layer in backbone.layers:
            if isinstance(layer, tf.keras.layers.BatchNormalization):
                layer.trainable = False
        fit(args.fine_tune, 1e-5)
    return model

def export(model, train_rows, folder):
    folder.mkdir(parents=True, exist_ok=False)
    model.save(folder/"research.keras")
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    (folder/"float.tflite").write_bytes(converter.convert())
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    # Reproducible class-balanced representative set; never uses validation/test.
    rng = np.random.default_rng(SEED)
    by_label = {}
    for path, label in train_rows:
        by_label.setdefault(label, []).append(path)
    representative = []
    for paths in by_label.values():
        representative.extend(paths[int(i)] for i in rng.permutation(len(paths))[:20])
    def examples():
        for path in representative:
            yield [image_array(path)[None, ...]]
    converter.representative_dataset = examples
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8
    (folder/"int8.tflite").write_bytes(converter.convert())

def predict_tflite(path, rows):
    runner = tf.lite.Interpreter(model_path=str(path), num_threads=1)
    runner.allocate_tensors()
    inp, out = runner.get_input_details()[0], runner.get_output_details()[0]
    results, times = [], []
    for image, _ in rows:
        x = image_array(image)[None, ...]
        if inp["dtype"] == np.int8:
            scale, zero = inp["quantization"]
            if scale <= 0: raise ValueError("Invalid input scale")
            x = np.clip(np.rint(x/scale+zero), -128, 127).astype(np.int8)
        runner.set_tensor(inp["index"], x)
        start = time.perf_counter()
        runner.invoke()
        times.append((time.perf_counter()-start)*1000)
        v = runner.get_tensor(out["index"])[0]
        if out["dtype"] == np.int8:
            scale, zero = out["quantization"]
            if scale <= 0: raise ValueError("Invalid output scale")
            v = (v.astype(np.float32)-zero)*scale
        results.append(v)
    return np.asarray(results), {"median_ms":float(np.median(times)), "p95_ms":float(np.percentile(times,95)),
                                "scope":"training computer, invoke only, not Android"}

def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--fine-tune", type=int, default=5)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--weights", choices=["imagenet","random"], default="imagenet")
    args = parser.parse_args()
    if args.epochs < 1 or args.batch < 1 or args.fine_tune < 0:
        parser.error("Invalid training settings")
    labels = json.loads(Path(__file__).with_name("labels.json").read_text())["labels"]
    splits = load_rows(args.manifest, args.root, labels)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    scores = {}
    for arch in ARCHITECTURES:
        model = fit_model(arch, labels, splits, args)
        folder = out/arch
        export(model, splits["train"], folder)
        logits, timing = predict_tflite(folder/"int8.tflite", splits["validation"])
        truth = [y for _,y in splits["validation"]]
        temperature = calibrate(logits, truth)
        scores[arch] = {"validation":evaluate(logits, truth, labels, temperature),
                        "latency":timing, "bytes":(folder/"int8.tflite").stat().st_size}
        del model
    eligible = [a for a in ARCHITECTURES if scores[a]["bytes"] < 10_000_000]
    if not eligible:
        raise RuntimeError("Neither candidate meets model size target")
    # Select before reading held-out test metrics.
    chosen = max(eligible, key=lambda a:(scores[a]["validation"]["macro_f1"], -scores[a]["bytes"]))
    folder = out/chosen
    temperature = scores[chosen]["validation"]["temperature"]
    test = splits["test"]
    truth = [y for _,y in test]
    fl, ft = predict_tflite(folder/"float.tflite", test)
    q, qt = predict_tflite(folder/"int8.tflite", test)
    float_val, _ = predict_tflite(folder/"float.tflite", splits["validation"])
    float_temp = calibrate(float_val, [y for _,y in splits["validation"]])
    report = {"status":"RESEARCH_ONLY_NOT_APPROVED", "chosen":chosen, "labels":labels, "seed":SEED,
              "settings":vars(args), "tensorflow_version":tf.__version__, "manifest_sha256":digest(args.manifest),
              "validation_comparison":scores, "test_float":evaluate(fl, truth, labels, float_temp),
              "test_int8":evaluate(q, truth, labels, temperature),
              "top1_agreement":float((fl.argmax(1)==q.argmax(1)).mean()), "float_latency":ft, "int8_latency":qt,
              "limitations":["No independent agronomist approval", "No validated plant-presence gate",
                             "No Android performance measurements", "Field and consent flags require human audit"]}
    (out/"evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    meta = {"status":"RESEARCH_ONLY_NOT_APPROVED", "model":chosen+"/int8.tflite",
            "sha256":digest(folder/"int8.tflite"), "labels":labels,
            "input":{"shape":[1,SIZE,SIZE,3], "color":"RGB", "real_range":[0,255],
                     "resize":"bilinear_stretch", "orientation":"EXIF corrected", "dtype":"int8"},
            "output":{"kind":"logits","dtype":"int8","temperature":temperature,"threshold":0.8},
            "app_install_allowed":False}
    (out/"candidate_manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Research outputs only:", out)
if __name__ == "__main__":
    main()
