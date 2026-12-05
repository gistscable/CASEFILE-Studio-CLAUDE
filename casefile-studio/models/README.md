# Models

## face-rfb320.onnx (v0.4.96, part of the app)

Finds faces in your footage so a motion graphic is not placed over one (`framecheck.py`).

* Ultra-Light-Fast-Generic-Face-Detector-1MB, version RFB-320, by Linzaer:
  https://github.com/Linzaer/Ultra-Light-Fast-Generic-Face-Detector-1MB (`models/onnx/version-RFB-320.onnx`)
* Licence: MIT (see `face-rfb320.LICENSE`).
* 1.3 MB, 320x240 input, runs on the CPU with onnxruntime (installed by the Dockerfile; optional: without it
  faces are simply not checked and the app says so).
* sha256 `34cd7e60aeff28744c657de7a3dc64e872d506741de66987f3426f2b79f88017`

## rvm (optional, not in git)

The sports person matte (`cinegfx/sports/matte.py`); see that file. `*.onnx` here is ignored by git except the
face model above.
