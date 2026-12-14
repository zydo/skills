# Object storage: Cloudflare R2

Home doc for layer **§9.14** (no numbered rule owns files; the constraints
live in §2 and §7). Load this doc when the product's first persistent user
file appears, or for upload/download/image-processing work.

## Decision

Cloudflare R2 over the S3 protocol with presigned-URL direct uploads; the app
stores only metadata. Integrated **only when the first persistent user file
appears** — not on day one. Render persistent disks are forbidden. All S3
usage is concentrated in a single `storage` module, which does not exist until
files do (§12 anti-lock-in).

## Rules

No numbered rule covers files. The binding statements are:

- §2: files = Cloudflare R2 (S3 API + presigned-URL direct upload); integrated
  when the first persistent user file appears; Render persistent disks are
  forbidden.
- §12: storage speaks the S3 protocol, isolated in one `storage` module.
- R18: deletion jobs must also delete R2 files.

## Templates

No template ships for storage until the first file feature exists; when it
does, create `src/modules/storage/` following code-structure.md's module
layout.

## Known traps

- Presigned direct uploads need CORS configuration and expiry management —
  the app owns both (§9.14).
- User-uploaded files served to other users need a virus scan gate before the
  "downloadable" flag is set (§9.14).

## Limits and scale path

### §9.14 Files: Cloudflare R2

- **Limits**: billed per operation. No built-in image processing or video
  transcoding. Presigned direct uploads leave CORS and expiry management to
  you.
- **Bottleneck signals**: image processing becoming the worker's main load.
  Slow large-file downloads for global users. Video requirements appearing.
  User-uploaded files being downloaded by other users.
- **Do this first**: bind a custom domain to public files so Cloudflare caches
  them. Generate size variants at upload time in the worker with sharp. When
  user uploads are shared to other users, scan for malware first, then flag
  them downloadable.
- **Evolution candidates**: Cloudflare Images or Stream (same vendor). Video:
  Mux.

## Not added here

Object storage on day one, Render persistent disks, an S3 abstraction over
multiple clouds — see not-adding.md.
