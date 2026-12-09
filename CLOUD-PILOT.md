# TRIGGS TV v4.2 — private cloud pilot
Do not expose this single-user gateway publicly. It accepts arbitrary media URLs and is not a multi-user service. Use only authorized streams and a provider-approved cloud host. HTTP sources can expose credentials; prefer HTTPS and confirm provider transport requirements.

## First test (Codespaces or Linux candidate host)
Install FFmpeg if absent (`sudo apt-get update && sudo apt-get install -y ffmpeg`). Run `python3 cloud_check.py` and privately enter an authorized HTTPS media URL. Close all other players first. Test a known working movie, then one that plays in VLC but fails in the gateway. Do not share URLs. If cloud returns 511 or other rejection, contact provider; do not deploy until access is confirmed.

## Private pilot on a Linux server (only after test passes)
Build: `docker build -t triggs-tv-pilot .`
Run: `docker run --rm --network host --memory=2g --cpus=2 --name triggs-pilot triggs-tv-pilot`
From your computer: `ssh -N -L 8765:127.0.0.1:8765 USER@SERVER` (close local gateway first). Open http://127.0.0.1:8765/ . No Windows gateway executable is needed for this test, but SSH is required. Do not forward the port publicly. Stop container after testing. Docker build and remote playback are unverified.

## Public release blockers
Per-user authentication and session isolation, strict provider/redirect/segment destination validation and network egress controls, HTTPS, credential protection, quotas, disk limits and cleanup, monitoring, provider permission and cross-device tests. The pilot is not a public online service.

## Windows regression test
Use existing workflow and replace gateway.py and ui/index.html. Test working live, series, movie, and VLC-only movie sequentially. Movie input probing and bounded reconnect settings changed; live input timeout increased. Attached-picture video tracks are excluded. No hardware acceleration or remux fallback yet. Output quality controls retained.
