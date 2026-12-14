# Stage 12B — Tomato Doctor source evaluation

Evidence: GitHub Actions run 49289012344, job 151651218333, commit db7854644683b9cc1831b50d810dc5dee18bf8bd. Source: author-maintained PlantVillage revision 9e97599868962bd0079b8db4b7f1efa9185fa1e7; Mohanty, Hughes and Salathé (2016), DOI 10.3389/fpls.2016.01419. Declared CC BY-SA 3.0; verify rights before any redistribution.

Source audit withheld 1,735 images with missing/ambiguous leaf grouping. Retained supported classes: training 1,848, validation 459, original source test 611. Original test counts healthy 224, early blight 215, late blight 172. INT8 confusion matrix in this order:
```
224  0   0
 30 155 30
  2  0 170
```
INT8 accuracy 549/611 = 89.85%, macro F1 89.50%; float accuracy 555/611 = 90.83%. INT8 bytes 2,713,984. Early blight recall 72.09%; 30 early blight images were classified healthy. Unsupported source test challenge, 100 examples per class: fraction with maximum calibrated score >=0.8: bacterial spot 82%, leaf mold 48%, Septoria 61%. These are high-confidence out-of-scope outputs, not verified disease predictions. No safe rejection policy was validated. Controlled leaf photos and upstream grouping do not establish independent Zimbabwe field performance. No bacterial wilt or whitefly recognition.

Debug Android v0.7.0-dev accepts exact ordered tomato labels tomato_healthy, tomato_1, tomato_2. The existing runtime checks manifest status, model checksum, tensor dimensions and quantization, and rejects policy declarations for score-only contracts. It renders tomato-specific score labels and always withholds diagnostic predictions. Same output count as maize does not imply same crop or label order. Existing maize and bean support remains. No model bundled, no release enabled, no normal Plant Doctor changes, no database change. CI training artifacts include reports only; to test on a phone, generate trusted local model and manifest from the same training run and import both via the research launcher. No actual Android inference, cold start, RAM or field test asserted.

Next priorities: reviewed agronomy handbook and evidence-based treatment content, independently collected field and negative images, reliable crop/unknown rejection, and physical device tests. Do not treat source benchmark scores as production readiness.
