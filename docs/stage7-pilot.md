# Stage 7 — public bean research pilot

This is a separate, restricted benchmark, not an exemption from full approved-manifest validation. It uses the original Makerere Uganda archive bytes (upstream MIT declaration, pinned SHA256) and upstream labels, which have not been independently reviewed by MundaWise. The original train, validation and test partitions are preserved. Exact conflicting duplicate bytes are excluded across all labels/splits. Near-duplicates and capture-group independence remain unresolved. Healthy and bean rust are trained; angular leaf spot from the original test partition is an out-of-scope challenge only. No source test images are used for training or calibration. No private data is acquired or uploaded. The fixed MobileNetV2 baseline (ImageNet initialization by default) is trained and exported to float and INT8 TFLite; temperature calibration uses validation only. Two-class top-3 accuracy is omitted as meaningless. The 0.8 threshold is exploratory, not a safety threshold.

The public workflow publishes research metrics and a model manifest only, not dataset images or model weights. Model redistribution rights (including initialization weights) must be reviewed before public model distribution. Locally the script writes the actual research TFLite and Keras files in the ignored ml/runs directory. No candidate is installed in Android. The full 17-class workflow remains unchanged and requires independently reviewed data and Zimbabwe field tests.

## Local Windows commands
Use Python 3.11 rather than Python 3.13 for the pinned TensorFlow environment:
```powershell
py -3.11 -m venv ml/.venv
& .\ml\.venv\Scripts\python.exe -m pip install -r ml/requirements.txt
& .\ml\.venv\Scripts\python.exe ml/train_pilot.py --download --out ml/runs/bean-pilot
```
The downloader reuses verified cached archives. If archives were obtained manually, use --archives <folder> without --download. Output directory must not already exist. A successful run produces evaluation.json, candidate_manifest.json and research/{research.keras,float.tflite,int8.tflite}. Results are source-specific and not evidence of Zimbabwe accuracy or non-plant rejection. Inference timing is measured on the training host only.
