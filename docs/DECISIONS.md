# Printer NVR Decisions Log

This file tracks key architectural and implementation decisions that affect long-term behavior.

## 2026-12-13 - Share the P3C chamber stream through go2rtc

Use the existing go2rtc relay and printer-first configuration for the P3C built-in camera. Manual URLs let the browser prefer MSE for this camera alone. In a side-by-side test, Chromium dropped fewer frames with MSE than with the default WebRTC preview. Keep the complete upstream source in a private credential file accessible to go2rtc. Only the alias belongs in the recorder. Leave Moonraker unset.

One upstream connection served two browser viewers and simultaneous RTSP capture on the verified system. The browser player, FFprobe, video-only MP4 copy and manual timelapse renderer worked with the alias. Direct authenticated RTSPS in a camera definition would place the code in editable configuration and diagnostics and would still need a browser-compatible preview. There is no need for a Bambu adapter, separate recorder or Bambuddy dependency.

The camera was available in cloud mode after enabling LAN Liveview. Firmware and printer control settings remained unchanged. Missing printer metadata stays visible as unavailable. No Bambu automatic trigger is provided. See [P3C setup](P3C.md).

## 2026-03-07 - Keep Printer NVR Single-Service and Docker-First

Decision:
- Use a single FastAPI service with Docker Compose as the default deployment path.

Why:
- Keeps deployment simple and operational overhead low.
- Matches project scope as a focused self-hosted tool.

Impact:
- No database or distributed components in MVP.
- ffmpeg recording lifecycle will run in this same service process.

## 2026-03-07 - Camera Config Supports Helper and Manual Modes

Decision:
- Support both go2rtc helper mode and manual URL mode.
- Manual URLs override generated helper URLs.

Why:
- Most printers expose go2rtc streams, but the app must remain a generic stream consumer.

Impact:
- Config parser resolves final URLs at startup.
- Camera configuration remains JSON and user-editable.

## 2026-03-07 - Preview Fallback Must Not Use RTSP Record URL

Decision:
- Preview resolution order:
1. manual `preview_url`
2. go2rtc generated preview URL
3. no preview configured
- Do not fall back to `record_url` for browser preview.

Why:
- Browser preview via iframe generally cannot render RTSP.
- Avoids broken preview assumptions in UI.

Impact:
- Dashboard renders an explicit `no preview configured` placeholder.

## 2026-03-07 - Zero Cameras Must Not Block Startup

Decision:
- App starts successfully even when camera list is empty.

Why:
- Supports first-time deployment and iterative configuration.

Impact:
- Dashboard shows an empty-state message: `No cameras configured.`

## 2026-03-07 - Docker Compose Must Work Without .env

Decision:
- Remove hard dependency on `.env` in Compose.
- Provide Compose defaults and optional `.env.example`.

Why:
- `docker compose up -d --build` should work out-of-the-box.

Impact:
- Optional `.env` can override defaults later.
- `LOG_LEVEL` and `PORT` remain configurable without breaking default startup.

## 2026-03-07 - Use Separate App Config for Retention Settings

Decision:
- Keep camera config in `config/cameras.json`.
- Store retention settings in `config/app.json`.

Why:
- Retention is an app-level concern, not a per-camera setting.
- This matches the stated preference for app config plus camera config without introducing a database.

Impact:
- Startup now loads both camera config and app config.
- Default app config can safely disable retention.

## 2026-03-07 - Use ffmpeg Subprocesses with In-Memory Process Tracking

Decision:
- Implement recording with direct `ffmpeg` subprocesses managed by a `RecordingManager`.
- Track one active process per camera in memory.

Why:
- Keeps the service single-process and easy to operate.
- Fits the project rule set for using ffmpeg directly rather than adding workers or queues.

Impact:
- Timed recordings are implemented by passing `-t` to ffmpeg.
- Runtime state is the source of truth for active outputs and UI status.

## 2026-03-07 - Retention Must Exclude Active Recording Outputs

Decision:
- Cleanup logic excludes active recording output paths from deletion planning.
- Cleanup only scans the local recordings root.

Why:
- Active output deletion would corrupt recordings and create hard-to-debug failures.
- NAS or external archival remains explicitly out of scope.

Impact:
- Retention depends on runtime recording state.
- Automatic and manual cleanup only affect completed local files.

## 2026-03-07 - Alert-Only and Delete-Oldest Are Both Supported

Decision:
- Support three cleanup modes: `disabled`, `alert_only`, and `delete_oldest`.

Why:
- Some deployments need visibility without automatic deletion.
- Other deployments need the recorder host protected automatically.

Impact:
- Warning status is exposed in API/UI even when automatic deletion is off.
- Manual cleanup is available when retention is enabled and mode is not `disabled`.

## 2026-03-07 - Camera Management Remains Config-File Based

Decision:
- Add camera management through the web UI, but keep `config/cameras.json` as the source of truth.
- Do not add a database.

Why:
- The project is intended to stay simple, portable, and easy to self-host.
- Camera configuration is small enough to manage safely in JSON.

Impact:
- Camera create, update, and delete operations write back to the JSON config file.
- The running app refreshes in-memory camera state after successful writes.

## 2026-03-07 - Block Camera Edit/Delete While Recording

Decision:
- Prevent editing or deleting a camera that is actively recording.

Why:
- Changing camera identity or removing a configured camera during an active ffmpeg process risks inconsistent state.

Impact:
- Users must stop the recording first, then edit or delete the camera.
- Deletion only removes config; it does not delete recordings.

## 2026-03-07 - Clip Browser Reads Directly from the Filesystem

Decision:
- Implement clip browsing, download, and manual deletion by scanning the local recordings root directly.
- Do not add a database or clip index.

Why:
- Recordings already exist as files on disk under per-camera directories.
- A direct filesystem scan keeps the feature simple and consistent with the rest of the project.

Impact:
- `/clips` reflects the current local recordings directory without extra synchronization.
- Clip metadata is derived from filesystem state and timestamps.
- Secure path resolution and active-file protection are required in the API layer.

## 2026-03-07 - Use RTSP-over-TCP and Video-Only MP4 Recording by Default

Decision:
- For `rtsp://` recording and probe inputs, use TCP transport by default.
- Record only the primary video stream into MP4 clips.

Why:
- Several camera and go2rtc streams open more reliably over RTSP/TCP.
- Copying all streams into MP4 can fail when the input exposes audio or other side streams that do not mux cleanly.

Impact:
- Default ffmpeg recording uses `-rtsp_transport tcp`, `-map 0:v:0`, `-an`, and `-c:v copy` for RTSP printer streams.
- Working cameras keep stream-copy performance while problematic cameras avoid common MP4 conversion failures.
- Full ffmpeg stderr and command details are preserved in runtime state for troubleshooting.

## 2026-03-08 - Treat GoPro as a Separate Recorder Backend

Decision:
- Add GoPro support as a separate `mode=gopro` camera backend.
- Do not force GoPro recording through ffmpeg input capture.

Why:
- GoPro recording quality is a separate use case from printer IP streams.
- HERO7 recording is more reliable when controlled through the device API and downloaded after stop.

Impact:
- Shared runtime state and `/api/record` dispatch now cover both ffmpeg and GoPro backends.
- GoPro clips still land in the same local recordings tree and appear in the existing clip browser.
- Preview support for GoPro remains best-effort and external-link based in v1.

Status:
- Superseded as an active product direction on 2026-05-08.
- The backend remains in code only as deprecated compatibility until safe removal.

## 2026-03-09 - Keep Bulk Clip Download Client-Side and Per-File

Decision:
- Add clip preview through a dedicated inline-serving endpoint.
- Implement bulk clip download in the browser by triggering the existing per-file download endpoint for each selected clip.
- Do not add ZIP packaging.

Why:
- The project should stay filesystem-based and operationally simple.
- Per-file downloads preserve the current secure path validation model and avoid adding archive generation work on the server.

Impact:
- `/clips` now supports inline preview and one-click multi-download from a single user action.
- Browsers may still prompt for permission before allowing multiple downloads.
- Existing single download and delete semantics remain unchanged.

## 2026-03-09 - Keep Optional Folder-Targeted Downloads Client-Side Only

Decision:
- Add optional chosen-folder clip downloads through the browser File System Access API.
- Keep folder-handle storage in the browser only.
- Fall back to normal browser downloads whenever support, permission, or direct-save fails.

Why:
- The feature should improve usability without changing the backend security model or adding server-side path awareness.
- Browser APIs already enforce the correct user-granted permission boundary.

Impact:
- `/clips` can save directly into a user-selected folder in supporting browsers.
- No backend local-path tracking, no database storage, and no ZIP packaging were added.
- Folder-handle persistence is browser-dependent and remains optional.

## 2026-04-11 - Derive Live Printer Cards from Camera Config

Decision:
- Add a dedicated `/printers` live page that groups cameras into printer cards using lightweight camera config fields.
- Keep one default live camera per printer in this phase.
- Show printer status/details below the preview rather than overlaying them on video.

Why:
- The live monitoring page needs printer grouping without introducing a database or a second config system.
- A single default live view keeps the first implementation practical while leaving room for a later multi-view selector.

Impact:
- Camera config now supports `printer_id`, `printer_name`, `default_live_view`, `moonraker_url`, and `display_order`.
- `/printers` can optionally enrich cards with Moonraker status, progress, temperatures, and ETA.
- Multi-view/camera switching per printer is intentionally deferred to a follow-up phase.

## 2026-04-11 - Keep Per-Printer View Selection Browser-Side

Decision:
- Add a per-printer camera/view selector on `/printers` when a printer has multiple configured views.
- Persist the selected camera id in browser `localStorage` only.
- Keep backend `default_live_view` logic as the fallback whenever the stored selection is missing or invalid.

Why:
- The live dashboard needs quick camera switching without introducing a database or per-user server-side preference storage.
- Browser-local persistence keeps the feature lightweight and avoids changing the config source of truth for each temporary view choice.

Impact:
- `GET /api/printers/cards` now exposes selector-ready `available_views` data per printer card.
- The frontend swaps only the selected card preview without changing printer-level Moonraker metadata.
- If camera config changes invalidate a stored selection, the dashboard falls back cleanly to the backend default camera.

## 2026-04-11 - Keep Printer Monitoring Polish Polling-Based and Card-Local

Decision:
- Add enlarged preview, state badges, freshness text, and manual refresh controls to `/printers`.
- Reuse the existing polling endpoint and keep the implementation card-local and browser-driven.

Why:
- The live dashboard needs better monitoring ergonomics, but the project still needs to avoid websocket infrastructure, a database, or a SPA rewrite.
- Card-local degraded states ensure one broken printer or preview does not affect the rest of the monitoring grid.

Impact:
- `/printers` now provides a modal enlarged-view experience without replacing the card grid.
- Printer status is normalized into a small badge vocabulary for clearer scanning.
- Metadata freshness is shown from Moonraker polling timestamps, while printers without metadata sources stay readable with explicit fallback text.

## 2026-05-07 - Reuse Camera Recording APIs from Printer Cards

Decision:
- Add Start, Stop, and Record 30s controls to `/printers` cards.
- Resolve the current selected printer view to a `camera_id` in the browser.
- Call the existing `/api/record/start/{camera_id}`, `/api/record/stop/{camera_id}`, and `/api/record/status` endpoints.

Why:
- The recording engine already handles ffmpeg and GoPro dispatch correctly by camera backend type.
- Printer cards should be a watch-and-capture UI over existing camera workflows, not a second recording subsystem.

Impact:
- Recording from `/printers` targets the currently selected camera/view for each printer card.
- Runtime recording state remains camera-based and is projected onto the relevant printer card in the frontend.
- Clip storage and the `/clips` browser remain unchanged.

## 2026-05-07 - Keep Printer Latest Clip Shortcuts Filesystem-Based

Decision:
- Add latest clip shortcuts to `/printers` by querying the existing recordings filesystem through `ClipStore`.
- Expose `GET /api/clips/latest/{camera_id}` rather than adding a database, index, or clip cache.
- Keep latest clip preview and download actions on printer cards tied to the browser-selected camera/view.

Why:
- The clip browser already treats local files as the source of truth.
- Printer-card shortcuts should tighten the watch, record, review loop without creating a second clip-management model.

Impact:
- Latest clip info follows the selected view on each printer card.
- The newest completed local clip is discovered from `recordings/<output_subdir>/`.
- Active recording outputs are excluded from latest clip results.
- Preview and download still use the existing secure clip endpoints.

## 2026-05-07 - Reuse Existing Timed Recording API for Printer Duration Buttons

Decision:
- Add quick printer-card durations and custom seconds as frontend controls over `POST /api/record/start/{camera_id}`.
- Keep duration validation lightweight and browser-side for the custom input.
- Do not add separate duration endpoints or a new recording path for printer cards.

Why:
- The existing recording API already supports arbitrary `duration` seconds for RTSP and dispatches GoPro timed recording through the same camera id flow.
- Keeping durations as UI affordances avoids duplicating backend logic.

Impact:
- `/printers` supports 10s, 15s, 20s, 30s, 60s, and custom 1-600 second timed recordings.
- All timed actions continue to target the currently selected camera/view for the printer card.
- Latest clip refresh remains driven by recording state transitions.

## 2026-05-08 - Keep Clip Review Metadata as Sidecar JSON

Decision:
- Store favorite and rejected clip state in a local sidecar JSON file under the recordings root.
- Add clip review filters and safe rename without adding a database or clip index.
- Defer export/copy helper workflows until favorite, reject, rename, and filter workflows are complete.

Why:
- Clip review is lightweight local state and should follow the existing filesystem-first storage model.
- Sidecar metadata is enough for social clip review without increasing deployment complexity.

Impact:
- `/clips` can mark clips as favorites or rejected without moving or deleting files.
- Rename stays within the same camera recordings directory and active recordings remain protected.
- Existing preview, download, bulk download, folder-targeted download, and delete behavior remains intact.

Additional review constraints:
- Rejected clips are non-destructive review state, not implicit deletion.
- ZIP export remains intentionally out of scope.
- Export/copy helpers stay deferred until core favorite, reject, rename, and filter workflows are stable.

## 2026-05-08 - De-Scope GoPro from the Active Roadmap

Decision:
- Stop treating GoPro capture as an active project direction.
- Keep the existing GoPro code only as backward-compatibility support for now.
- Remove GoPro from the recommended workflow, roadmap sequencing, and example deployment guidance.

Why:
- Current project usage is focused on printer-attached camera streams, the live printer dashboard, and the filesystem-based clip review workflow.
- The GoPro backend is still wired through config parsing, startup, record dispatch, and UI code, so a blind one-pass removal would be riskier than a de-scope pass.

Impact:
- Active docs and examples now center RTSP/go2rtc/manual camera capture.
- Legacy GoPro endpoints and compatibility modules remain present but are deprecated.
- A later cleanup pass can remove the backend once no deployed configs depend on `mode=gopro`.

## 2026-05-09 - Split Camera Wall from Printer Control Dashboard

Decision:
- Add `/live` as a separate compact camera wall page.
- Keep `/printers` as the detailed monitoring and recording control dashboard.
- Reuse the existing printer-card data model and `/api/printers/cards` refresh path.

Why:
- The detailed `/printers` cards now include controls, durations, and latest clip shortcuts, which makes them too large for pure watch-all-printers monitoring.
- A separate page keeps the live viewing workflow dense and focused without removing controls from the existing dashboard.

Impact:
- `/live` has dark compact cards, visibility toggles, optional view selectors, and status/details below each video.
- `/live` intentionally omits recording controls, duration buttons, latest clip panels, and clip review actions.
- Printer visibility on `/live` is browser-persisted separately from `/printers`; selected camera/view persistence is shared so the active view stays consistent.

## 2026-05-09 - Keep Camera Wall Density Browser-Local

Decision:
- Add `/live` layout controls for cards per row and rows per screen.
- Persist layout density in browser `localStorage` rather than app config.
- Sort actively printing printers to the front of the wall grid.

Why:
- Camera wall density is a display preference that may differ by browser, screen, and monitoring station.
- Keeping it browser-local avoids adding server-side user preferences or changing the config model.
- Prioritizing actively printing cards improves monitoring without changing printer grouping or camera configuration.

Impact:
- `/live` can be tuned to layouts such as 3 columns by 2 rows.
- Fixed row counts calculate card minimum height from viewport space and still allow scrolling when the viewport is too small.
- Printing cards move to the first visible grid positions while non-printing cards retain configured order.

## 2026-05-09 - Prefer Printer-First Config While Preserving Camera-Based Internals

Decision:
- Support top-level `printers` in `config/cameras.json`, with multiple nested camera views per printer.
- Continue loading legacy top-level `cameras` configs for existing installs.
- Normalize both config shapes into the existing resolved camera list.
- Keep recording APIs, runtime state, clip storage, and clip review keyed by `camera_id`.

Why:
- The product is now printer-centered, and each printer can have multiple views.
- Recording and clip storage are already stable and camera-based; changing those paths would risk existing recordings and workflows.
- Backward compatibility avoids breaking deployed hosts during a pull/update.

Impact:
- Printer-first config is the preferred example and active direction.
- Legacy camera-first config remains supported.
- `default_camera_id` in printer-first config maps to the existing default-view selection behavior.
- `/printers` and `/live` consume normalized printer/card data without needing a database.

## 2026-05-09 - Keep Live Wall Polling from Reloading Preview Iframes

Decision:
- `/live` polling updates only lightweight text/status fields during normal refresh.
- Do not rebuild card DOM, replace iframe elements, reassign iframe `src`, or re-append cards during routine polling.
- Use CSS `order` for printing-priority sorting instead of DOM reordering.
- Increase the `/live` polling interval because the wall is for visual monitoring.

Why:
- Rebuilding or moving iframe-based camera previews interrupts streams and causes visible black flashes.
- Status changes should not disturb long-lived camera preview elements.

Impact:
- Camera streams stay mounted during normal status refresh.
- Sorting actively printing printers remains possible without iframe reloads.
- Preview reloads are limited to user-selected view changes or real preview/config changes.

## 2026-05-09 - Make Config Management Printer-First

Decision:
- Convert `/cameras` into a nested Printers & Cameras management UI.
- Save config as top-level `printers` from the management page.
- Keep existing camera-id recording APIs and clip storage unchanged.

Why:
- The app is now organized around printers with multiple views.
- The old flat camera editor required users to mentally group camera rows into printers.
- Printer-first editing makes default camera selection and Moonraker metadata easier to understand.

Impact:
- Printers can be created, edited, and deleted from `/cameras`.
- Cameras are managed under their parent printer and still require globally unique ids.
- Deleting config entries does not delete local recordings.
- Legacy camera-first configs still load and are migrated to printer-first shape when saved through the nested UI.

## 2026-05-09 - Keep Secondary Live Views Viewing-Only

Decision:
- Add optional secondary camera cards for `/live` only.
- Keep `/printers` to one selected camera/view per printer because recording controls target that selected view.
- Store secondary-card visibility/selection as browser-local wall preferences.

Why:
- `/live` is optimized for watching many views at once.
- `/printers` is the control dashboard, and changing its one-selected-view model would make recording targets less explicit.
- Browser-local preferences match existing camera-wall visibility, view, and density behavior.

Impact:
- Secondary live cards do not include recording controls.
- Secondary live cards do not affect `/printers` selected-view persistence.
- Secondary live cards preserve iframe stability during `/live` polling by staying mounted and using CSS ordering.

## 2026-05-10 - Recover Live Wall Streams Only on Resume or Manual Refresh

Decision:
- Add `/live` stream recovery through a `visibilitychange` handler and a manual `Refresh Streams` button.
- Refresh only visible mounted iframe previews after the tab has been hidden longer than the threshold.
- Keep normal `/live` polling from reloading iframe `src` values.

Why:
- Browser tab throttling can leave iframe-based camera previews frozen, black, or stale after returning to the tab.
- A targeted iframe refresh recovers streams without forcing a full page reload or disturbing hidden cards.
- Normal polling must remain status-only to avoid reintroducing camera-wall black flashes.

Impact:
- `/live` can recover visible primary and secondary stream iframes after tab resume.
- Hidden printer cards and disabled secondary cards are not refreshed.
- Stream refreshes are throttled to avoid repeated reload loops.
- `/printers` recording behavior and selected-view targeting remain unchanged.

## 2026-06-01 - Keep Multi-Camera Live Wall Polish Viewing-Only

Decision:
- Improve `/live` primary and secondary card labels with printer plus camera/view names.
- Make secondary controls clearer with explicit `Show second view`, `Second camera`, and `Swap` affordances.
- Keep all multi-camera polish browser-local and limited to the `/live` camera wall.

Why:
- Multi-camera printers need clearer front/nozzle/side identification on the camera wall.
- `/live` is a monitoring surface, while `/printers` is the recording control surface.
- Keeping the feature browser-local avoids adding user preferences or changing the camera-id recording model.

Impact:
- Secondary live cards stay viewing-only and visually grouped with their primary card through CSS ordering.
- Swap changes the displayed primary/secondary views on `/live` without changing recording routes, clip storage, or backend config.
- Normal polling remains iframe-stable and does not reload camera previews.

## 2026-06-01 - Use RTSP Terminology and Hide Deprecated GoPro UI

Decision:
- Rename user-facing camera configuration labels from `Record URL` to `RTSP URL`.
- Keep the internal config/API field named `record_url` for compatibility.
- Hide GoPro from active UI creation while retaining deprecated backend compatibility for existing configs.
- Prefix recording runtime badges with `Recording:` so they are not confused with printer-state badges.

Why:
- Users configure go2rtc/RTSP media streams for ffmpeg, not a generic browser preview URL.
- Renaming the UI label improves clarity without requiring a config migration.
- GoPro is no longer part of the active project direction, but blind backend removal could still break older configs.
- `/printers` shows both printer state and recording state, so idle states need explicit context.

Impact:
- `/cameras` is consistently presented as `Printers & Cameras`.
- Long preview and RTSP URLs wrap in dense UI cards instead of overflowing.
- `/printers` and the root Dashboard may collapse recording/timelapse controls as long as summary badges keep state visible.
- Legacy `mode=gopro` code remains deprecated compatibility only.

## 2026-06-12 - Keep Timelapse Review Separate from Normal Clips

Decision:
- Add `/timelapses` as the dedicated review page for rendered timelapse MP4s.
- Keep `/clips` focused on normal per-camera recording clips and exclude `recordings/timelapses/`.
- Improve timelapse quality with higher-quality frame capture and x264 CRF 18 rendering.
- Keep auto-start as browser-local `/printers` behavior for now.

Why:
- Timelapse sessions include source frame folders and rendered outputs that would clutter the short-clip review workflow.
- A dedicated page can safely preview, download, filter, and delete rendered timelapse sessions without changing clip metadata or storage rules.
- Browser-local auto-start avoids adding backend config, a daemon, or a database while still supporting the requested opt-in workflow.

Impact:
- Completed timelapse MP4s appear on `/timelapses`, not `/clips`.
- Deleting a timelapse output removes the rendered MP4 and its source frame session folder, but does not affect normal recordings.
- Auto-start requires `/printers` to remain open and uses the currently selected printer camera/view when Moonraker enters `printing`.
- A future backend auto-start daemon can be considered if unattended auto-start is needed.

## 2026-05-09 - Plan Installer Without Requiring Bundled go2rtc

Decision:
- Plan Phase 11 around install/update helpers and optional go2rtc bundling.
- Keep external go2rtc instances as a fully supported deployment path.
- If bundled go2rtc is added, provide it as an optional Compose profile, override, or companion compose file.

Why:
- Some deployments already have go2rtc running on printers or another host.
- Other deployments benefit from a single local Docker stack.
- Installer convenience must not reduce deployment flexibility or risk existing local config and recordings.

Impact:
- Printer NVR remains Docker-first.
- Future install/update scripts must preserve `config/`, `recordings/`, clip metadata, and review metadata.
- No database is introduced for deployment management.
- go2rtc remains a stream provider dependency pattern, not a hard in-stack service requirement.
