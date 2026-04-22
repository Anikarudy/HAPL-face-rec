# CompreFace Face Verification Wrapper (FastAPI)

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

