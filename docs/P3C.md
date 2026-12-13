# Bambu Lab P3C chamber camera

Printer NVR treats the P3C as a printer with an ordinary go2rtc camera. One on-demand, encrypted camera connection serves browser previews, FFprobe, recordings and timelapse frames. Bambu Studio and Handy can remain paired. There is no printer control, telemetry or automatic Bambu print detection.

## Before you start

- Use a trusted private network. Restrict the recorder and relay to authorized clients. Keep the go2rtc administrative API behind access controls. Do not forward camera, relay or recorder ports to the internet.
- Make a private backup of the **mounted** go2rtc configuration, Compose file, camera definitions, application settings and recording metadata. Preserve the media and the current image IDs. Compare the resolved Compose volumes with the running container's mounts before recreating it. Relative paths can change the source directory.
- Check recordings and timelapse capture or rendering in Printer NVR, and any other consumers of the relay. A go2rtc recreation briefly disconnects previews. Wait for any captures to finish.

## Enable camera access

On the printer touchscreen, find the separate **Live View in LAN Mode** or **LAN Only Liveview** option under the network or LAN settings. Enable just that option. Leave the main **LAN Only** and **Developer Mode** switches unchanged. The verified printer ran firmware `01.00.01.00` in cloud mode during an active print.

Use the printer's current LAN address and LAN access code. Reserve the address if practical. The camera uses RTSP over TLS on TCP **322**, path `/streaming/live/1`, and Digest authentication as `bblp`. The secret is the LAN access code. A refused TCP connection occurs before a password check. Verify the address and Liveview switch first. A first unauthenticated `401` is the expected challenge.

The observed source was H.264 High, 1680 × 1080, 4:2:0, nominally 30 fps. Check your own stream after a firmware change. The printer's optional secondary camera is outside this setup.

## Configure the existing relay

This procedure uses [go2rtc 1.10.0 credential files](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/pkg/creds/creds.go). The stock Docker image used here runs as root and mounts a private host directory at `/config`. Adapt ownership and paths for your installation. If you already use a credential directory, add one file there and keep the existing setting. Use a unique key and alias if either name is taken.

1. Confirm the camera certificate identifies the printer you paired. For example, inspect the subject, issuer and SHA-256 fingerprint locally with OpenSSL, before entering the code. Match the subject to the serial on the device, compare fingerprints from trusted hosts and keep that information private.

   ```sh
   openssl s_client -connect PRINTER_LAN_IP:322 </dev/null 2>/dev/null |
     openssl x509 -noout -subject -issuer -fingerprint -sha256
   ```

   [go2rtc 1.10.0's TLS dialer](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/pkg/tcp/dial.go) encrypts an IP-literal RTSPS connection but skips certificate verification for numeric hosts. The setup check does not pin future connections. Use a trusted network and a properly validated hostname when your device certificate supports it. Do not disable TLS globally.

2. On the relay host, create a credential file outside Git. This example runs in a private terminal as the account that owns the mounted directory. It prompts locally, creates the file exclusively and never prints the authenticated URI. It assumes the standard eight-character alphanumeric code. Replace the directory with the actual host path. Do not put this file in a web root or a Docker build context.

   ```sh
   cd /path/to/mounted/go2rtc-config || exit 1
   python3 - <<'PY'
   import getpass, ipaddress, os, re
   from pathlib import Path

   os.umask(0o077)
   with open("/dev/tty") as tty:
       print("Printer LAN IPv4 address", flush=True)
       address = ipaddress.IPv4Address(tty.readline().strip())
   if not address.is_private or address.is_loopback:
       raise SystemExit("Expected a private printer LAN address")
   code = getpass.getpass("Printer LAN access code ")
   if not re.fullmatch(r"[A-Za-z0-9]{8}", code):
       raise SystemExit("Check the LAN access code")
   folder = Path(".p3c-credentials")
   folder.mkdir(mode=0o700, exist_ok=True)
   if folder.is_symlink() or folder.stat().st_mode & 0o077:
       raise SystemExit("Use a private credential directory")
   with (folder / "P3C_SOURCE").open("x", encoding="utf-8") as source:
       source.write(f"rtsps://bblp:{code}@{address}:322/streaming/live/1"
                    "#backchannel=0#media=video#timeout=10\n")
   PY
   ```

3. Add the following **non-secret** environment setting to the existing go2rtc service in Compose. For list syntax append `- CREDENTIALS_DIRECTORY=/config/.p3c-credentials`. For mapping syntax use `CREDENTIALS_DIRECTORY: /config/.p3c-credentials`. Mount the credential directory read-only when using a separate bind mount. Keep the existing image, network and port mappings.

4. Add one entry under the existing `streams` key in the **mounted go2rtc YAML**, separate from Compose. The literal variable reference must reach go2rtc. Avoid shell or Compose substitution. [The config API can return the YAML verbatim](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/internal/api/config.go), so never put the code, a literal authenticated URL or an inline secret in that file.

   ```yaml
   streams:
     p3c_chamber: '${P3C_SOURCE}'
   ```

5. Check `docker compose config --quiet` with the actual project name and files. Recreate only the go2rtc service using its existing image, for example `docker compose up -d --no-deps --no-build --pull never go2rtc`. Verify existing aliases, the new alias, and redaction before leaving the relay running. Probe the **alias** from the recorder's network.

   ```sh
   ffprobe -v error -rtsp_transport tcp -timeout 10000000 \
     -show_entries stream=codec_name,width,height,avg_frame_rate \
     -of json rtsp://RELAY_HOST:8554/p3c_chamber
   ```

## Add the printer

In **Printers & Cameras**, create **Bambu P3C** with ID `bambu_p3c`. Leave Moonraker blank. Add an enabled camera called **Bambu P3C Chamber** with ID `p3c_chamber`. Select `manual_urls` and fill in these fields, replacing `RELAY_HOST` with your relay's address.

| Field | Value | Required connectivity |
| --- | --- | --- |
| Preview URL | `http://RELAY_HOST:1984/stream.html?src=p3c_chamber&mode=mse,hls` | Browser to relay |
| RTSP URL | `rtsp://RELAY_HOST:8554/p3c_chamber` | Recorder to relay |

Set the chamber as the default camera. Run **Test Stream**, check the preview and save. Keep automatic timelapse start off. See [the printer-first JSON example](p3c.example.json) for file-based configuration. Merge only the new printer into the existing list. Keep the printer's LAN address and code out of Printer NVR. Preserve all existing IDs, folders and URLs.

The standard go2rtc helper also works with stream name `p3c_chamber`. Manual URLs let you select Media Source Extensions (MSE) with an HLS fallback. On the tested Chromium client, MSE dropped fewer frames than the helper's default WebRTC preview. Both modes use the same stream for recordings. On the tested system, Bambu Handy still showed the print and live video while the relay was active.

## Verify and recover

- Check the Dashboard, Live wall and Printers card. Enlarge the preview. A camera-only card shows unavailable metadata and blank measurements. The recording badge describes the recorder.
- Start and stop a clip, try a timed clip and verify playback and download in Clips. The video-only MP4 copies the original stream. Joining an already running feed can trim the start while FFmpeg waits for the next keyframe. Gaps in the source can shorten playback further. If you see a skip, check a downloaded file with `ffmpeg -v error -xerror -i sample.mp4 -f null -`. Compare the incoming relay timestamps before changing recorder settings. A browser may conceal a damaged frame.
- On **Printers** or **Dashboard**, start a **manual** interval timelapse and stop it after enough frames accumulate. At 30 fps, 30 captured frames produce about one second of playback. Frame acquisition time adds to the selected interval. The recorder stops the timelapse after three consecutive capture errors. Review the result on **Timelapses**. Short tests under one second can show a 0:00 duration even when they play. Capture at least 60 frames for two seconds of video. Older builds provide a latest-output download. Stop manually even after a print finishes.
- On a temporary outage, keep the relay available. [go2rtc retries](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/internal/streams/producer.go) an established producer after failed reconnections with delays of 1, 5, 10 and eventually 60 seconds while consumers remain. These delays limit the rate. A connected consumer can keep retries active indefinitely. Close consumers during a prolonged outage or authentication failure. Check for a changed LAN address or access code before restarting. Keep retries out of printer-control software.
- On return to the wall after more than ten seconds in the background, visible previews refresh. Use **Refresh Streams** for a stale image. Check any affected MP4 and restart a failed capture manually. An interrupted recording or a running timelapse cannot be assumed to continue through a restart.
- If the printer was powered off, check the separate Liveview option again. [A P3C owner reported that a power cycle can clear it](https://forum.bambulab.com/t/p3c-forgets-live-view-in-lan-mode-setting/263931). Do not change firmware or operating mode just to troubleshoot authentication.
- If official apps contend for video, stop viewing the camera in those apps and retest the shared alias. The tested fan-out uses one camera connection. Direct camera session limits can vary.

## Rollback

Wait for recording and rendering to finish. Remove only the P3C printer entry through Printers & Cameras. Preserve the clips, session folders and metadata. Remove only its relay alias and the dedicated credential reference. Restore any changed Compose settings using the verified original mount path and image. Recreate only the affected service, check all other aliases, and retire the private credential file after rollback verification. Keep the backup private. Do not restore older media over new recordings.

## Further references

[Bambu Lab's P3C firmware notes](https://bambulab.cn/zh-cn/support/firmware-download/p3c), [Bambuddy camera compatibility](https://github.com/maziggy/bambuddy-wiki/blob/main/docs/features/camera.md), [Bambuddy camera implementation](https://github.com/maziggy/bambuddy/blob/main/backend/app/api/routes/camera.py), [go2rtc RTSP module](https://go2rtc.org/internal/rtsp/) and [go2rtc response masking](https://github.com/AlexxIT/go2rtc/blob/v1.10.0/pkg/creds/secrets.go).
