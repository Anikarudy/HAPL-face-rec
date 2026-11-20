# CompreFace Face Verification Wrapper (FastAPI)

## Demo

https://github.com/Anikarudy/HAPL-face-rec/raw/main/docs/demo.mp4

[▶ Watch the demo video (2 min, no audio)](docs/demo.mp4): enroll a doctor, verify from a webcam frame (match / warning / no_match), safety checks, and the REST API.


https://github.com/user-attachments/assets/201f6870-ced3-4b34-a10c-aff2363c41ea


> Recorded on the real wrapper running locally. Faces are AI-generated, and CompreFace responses were simulated for the recording.

## About

**Doctor Face Verification** confirms that the person at the camera is the doctor they claim to be. An admin enrolls each doctor once with a single reference photo. To verify, the app captures one webcam frame and compares it to that reference. It returns a simple, explainable result: `match`, `warning` (retry or second check) or `no_match`. Face detection and matching run in [CompreFace](https://github.com/exadel-inc/CompreFace). This repo adds a thin FastAPI layer on top with a stable API, configurable thresholds, edge-case handling (no face, multiple faces, unknown doctor), PostgreSQL storage for enrollments, and simple web UIs. Everything runs with Docker Compose.

A small “integration layer” in front of CompreFace for **doctor identity verification**.

- CompreFace does the ML work (face detection + embeddings + similarity score)
- This wrapper provides a stable API that your app can call:
  - enroll a doctor reference
  - verify a live image against that reference
  - convert similarity to simple tiers: `match` / `warning` / `no_match`
- Includes simple demo UIs for enrollment and webcam verification

## Architecture (high level)

- **Browser / Client app**
  - Captures a single image (webcam frame or uploaded file)
- **FastAPI wrapper (this repo)**
  - Validates inputs and handles edge cases (no face, multiple faces)
  - Calls CompreFace endpoints
  - Stores `doctor_id → compreface_image_id` mapping in a small DB
- **CompreFace (Docker)**
  - Runs face models and returns similarity scores

## What is “enroll” and “verify”?

- **Enroll**: “Create a reference for Dr. X”
  - Upload a clear photo of one face
  - CompreFace stores the computed face embedding (and optionally the raw image)
  - Wrapper stores the returned `image_id` so it can verify later

- **Verify**: “Is this Dr. X?”
  - Send a new photo/frame
  - Wrapper asks CompreFace to compare against the enrolled `image_id`
  - Wrapper returns an explainable result

## Prerequisites

- Docker Desktop (Windows/macOS) or Docker Engine (Linux)
- Docker Compose

## Run locally

From the repo folder:

1) Start everything:
 ```bash
docker compose up -d --build
```
2) Open CompreFace UI:
http://localhost:8000/login
3) Open wrapper demo UIs:
Verify (webcam): http://localhost:8080/
Enroll: http://localhost:8080/enroll

