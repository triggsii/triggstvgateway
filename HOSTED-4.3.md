# TRIGGS TV 4.3 — authenticated single-user hosted preview
This is a private pilot, not a public multi-user service. Existing Windows build still works using the original workflow. The hosted browser uses same-origin catalog and HLS endpoints over HTTPS. Caddy authenticates every request, including segments. One playback session per deployment; tabs/devices interrupt one another. Provider URLs are not stored server-side in a database; FFmpeg arguments and temporary logs can contain credentials. Browser storage retains existing provider data; use a trusted device.

## Before deployment
Run cloud_check.py on a candidate Linux host with a known working authorized stream. Confirm provider permission and cloud access. Do not buy hosting until this works. The initial URL hostname allowlist is NOT a complete SSRF defense: redirects, DNS changes and HLS subrequests can reach other hosts. Before exposing even the authenticated pilot, configure a host/container egress firewall denying private, loopback, link-local, metadata and internal networks (IPv4 and IPv6), allowing only approved provider/CDN destinations and necessary DNS. Verify with negative tests. Docker resource caps are not user quotas. Do not share the pilot credentials. No public signup.

## Hosted setup (after network controls are verified)
1. On a Linux server with Docker Compose, point a domain DNS record to the server. Allow inbound 80/443 only as needed for HTTPS, plus restricted administrative SSH. Never publish port 8765.
2. Generate a bcrypt hash interactively: `docker run --rm -it caddy:2.10 caddy hash-password`.
3. Copy `.env.example` to `.env`. Set domain, pilot username, quoted password hash, and comma-separated approved initial provider hostnames. Never commit `.env`.
4. Run `docker compose config --quiet` then `docker compose up -d --build`. Open https://YOUR-DOMAIN and sign in. No Windows executable is required. Stop with `docker compose down`.
5. Test sequentially on Windows, Mac, Android and iOS; known working live, series, movie and VLC-only movie. Close other players first. Check that unauthenticated requests to / and /gateway/status return 401. Verify disallowed initial URLs are rejected and egress firewall blocks redirects to private addresses. Monitor memory and temporary disk; long VOD can fill the 2 GB tmpfs and fail. Stop playback when finished.

## Remaining blockers
Actual cloud provider connectivity, Docker/TLS deployment, browser playback and device compatibility unverified. Multi-user authentication/session isolation, encrypted credential storage, full destination enforcement, idle expiry, durable quotas and adaptive storage are future work. Existing external player export intentionally exposes the user's own stream URL to their player. This preview is not production-ready.
