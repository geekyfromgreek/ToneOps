# ToneOps Project Guidelines

## Product Demo Video Rules
- Always include **real screenshots of the live or locally built ToneOps UI** (for example Home, Diagnostics alignment, PRAMA-5L card, Root-Cause `.md` Playbook, and Scorecard) to explain product workflows and features — never replace real UI entirely with synthetic mockups.
- Pair real UI captures with crisp editorial explanation frames and authentic recorded audio clips (`1.0x` playback speed) when demonstrating bugs.
- Always encode MP4 outputs as `1920x1080`, `30 fps`, H.264 `yuv420p`, **AAC-LC `48000 Hz` stereo**, with `-movflags +faststart` and `-16 LUFS` loudness normalization for reliable GitHub and mobile playback.
- Visually inspect a full contact sheet and poster image before shipping, checking for overlap, truncation, tofu glyphs, and unreadable captions.
- Keep public-facing copy free of em dashes, unverified metrics, internal model codenames, and restricted research-count phrases.
