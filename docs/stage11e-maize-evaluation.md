# Stage 11E — Maize Doctor source benchmark evaluation

Evidence: GitHub Actions run 49271785210, job 151591622319, commit fc457edee08b11091f6809a308d22d65d9eeeb07. Report artifact: https://github.com/CipherBloom07/PlantDoctor/actions/runs/49271785210/artifacts/16748197097 . Source: YEESI v1, Tanzania, https://doi.org/10.5281/zenodo.7729285 (CC BY 4.0).

Raw archive images 1522: healthy 661, MSV 135, FAW 726. Exact/quality audit retained 1362 pending readable unique candidates: healthy 653, MSV 133, FAW 576. Withheld 11 exact cross-label conflicts, 2 exact duplicates and 147 quality failures. Heuristic grouping withheld 2 more mixed-label candidates, leaving 1360. No independent expert approvals.

Split train 952 / validation 204 / test 204. Test supports healthy 98, MSV 20, FAW 86. INT8 confusion matrix in that order:
```
90 5 3
 0 20 0
18 2 66
```
INT8 accuracy 176/204 = 86.27%; macro F1 85.88%; float accuracy 181/204 = 88.73%; float/int8 agreement 96.08%. INT8 2,713,984 bytes, float 8,880,464 bytes. INT8 invoke median 3.88 ms on training host only. FAW recall 76.74%, precision 95.65%; 18 FAW images classified healthy. MSV recall 20/20, precision 20/27 = 74.07%; small test support. No unseen disease, nonplant or crop identity rejection. Heuristic same-source split cannot establish real capture-group independence; no Zimbabwe field validation. No threshold approval or diagnosis claim.

Android debug v0.6.0-dev accepts only the exact ordered maize research label set (healthy, streak, FAW) and existing bean contracts. A maize manifest must not contain an enabled or disabled research policy; its raw scores are displayed with all diagnostic predictions explicitly withheld. No model is bundled, no Internet permission or release build. Model/manifest integrity and tensor checks retained; no change to regular Plant Doctor or database. Use a trusted locally generated Stage 11D model pair from the same run, choose candidate_manifest.json and model/int8.tflite in MundaWise Research and select a photograph. CI's artifact contains reports only, not the model itself. Device inference, parity, RAM, APK budget and field verification remain pending. The model scores do not establish insect identity, chemical advice or crop identity. 
