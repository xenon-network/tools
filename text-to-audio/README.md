# Text to Audio: English and Russian Lines into One MP3

**Date:** November 2026 (day not recorded)
**Status:** Partially resolved
**Environment:** Linux, Python 3.14, `edge-tts` (a third-party client for Microsoft Edge's online voices), `ffmpeg`

## Summary

The script reads a text file and writes one MP3, line by line and in order. It replaces a translate-then-speak program whose translation services had stopped working. DeepSeek (`AI`) wrote it in four versions from the investigator's requirements. Testing the fourth showed three defects in its file handling; [`text_to_audio.py`](text_to_audio.py) fixes them. Speech from the real service, speed and rate limits were not tested.

## Run

```bash
sudo dnf install ffmpeg-free
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python text_to_audio.py
```

Run it from the folder that holds `data1.txt`, one sentence per line. Each run writes the next `output_audio/b<number>.mp3`. `temp_audio_lines/` keeps one MP3 per line (about 6 KB per second of speech) and can be deleted when a file is finished.

## Versions

**1. One `edge-tts` command per line** ([code](stages/1_cli_per_line.py))

```python
subprocess.run(command, check=True, capture_output=True)
# Append the temporary file's audio to the main output file
with open(temp_output, 'rb') as f_in, open(output_file, 'ab') as f_out:
    f_out.write(f_in.read())
```

The investigator rejected it: files run to thousands of lines, so thousands of temporary files.

**2. Library in memory, joined with pydub** ([code](stages/2_pydub_in_memory.py))

```python
async for chunk in communicate.stream():
    if chunk["type"] == "audio":
        audio_buffer.write(chunk["data"])
```

On Python 3.14 the import failed with `ModuleNotFoundError: No module named 'pyaudioop'`, because `audioop` left the standard library in 3.13. The assistant proposed `audioop-lts`. The next report was 3–5 s per line, so a version was running; which one is not recorded.

**3. Parallel requests, joined with ffmpeg** ([code](stages/3_parallel.py))

```python
semaphore = asyncio.Semaphore(MAX_CONCURRENT)  # 5
tasks = [generate_line_audio(line, i, semaphore) for i, line in enumerate(lines)]
results = await asyncio.gather(*tasks, return_exceptions=True)
```

This returns to one file per line, now kept so that a rerun can skip finished lines. The 500 ms pause of version 2 is gone.

**4. Numbered outputs** ([code](stages/4_numbered_output.py))

```python
temp_file = os.path.join(TEMP_DIR, f"line_{index:05d}.mp3")
if os.path.exists(temp_file) and os.path.getsize(temp_file) > 0:
    return temp_file
```

It reads `data1.txt` and writes `b0.mp3`, `b1.mp3` and so on.

## Defects found in version 4

| Test | Version 4 | After the fix |
|---|---|---|
| New text in the same folder (expected 15 s) | 3.2 s: the old text's audio | 15.2 s |
| Ctrl+C while a line is being written, then rerun (expected 15 s) | 12.7 s: the half-written line is kept | 15.2 s |
| One line fails | File without that line, exit code 0 | Same file, missing lines listed, exit code 1 |

The first two come from the check above, which trusts any non-empty file with the right line number. Version 3 has the same check: running it on `data0.txt`, then version 4 on `data1.txt` in one folder, produced the `data0` audio.

Fixes: the cached file's name includes a hash of voice and text, each line is written to a `.part` file and renamed when complete, and a run with missing lines ends with an error.

## Claims checked

| Claim | Origin | Check | Verdict |
|---|---|---|---|
| Calling the `edge-tts` command for each line avoids loading Python | AI | 15 timed calls of `edge-tts --help` | Refuted: each call starts Python and imports the library (0.23 s on the test machine, about 11 minutes over 3,000 lines) |
| A new venv with `edge-tts` and pydub takes 15–20 MB | AI | Fresh venv, Python 3.12 | Refuted: 31 MB, of which 16 MB is the empty venv |
| The translation library pulled in heavy packages, even pandas | AI | Package metadata and a fresh venv | Refuted: `deep-translator` needs `requests` and `beautifulsoup4`; its venv is 21 MB |
| The MP3 is built up line by line, so a failure loses nothing | Investigator (requirement) | Ctrl+C test | Not implemented: the MP3 is written only at the end; finished lines are kept for a rerun |
| About 5 parallel requests are fast enough without being blocked | AI | None | Unverified |

## How it was tested

The speech service was not reachable from the test environment, so [`tests/stub/edge_tts.py`](tests/stub/edge_tts.py) stands in for it and writes a real MP3, 0.1 s per character. `python3 tests/check.py text_to_audio.py` repeats the three tests. Run it on `stages/4_numbered_output.py` to see the defects.

## Open questions

- Does `en-US-AndrewNeural` read the Russian lines? Nothing here shows it. A multilingual variant exists, so compare one line:

```bash
.venv/bin/edge-tts --voice en-US-AndrewNeural --text "Привет, это проверка." --write-media a.mp3
.venv/bin/edge-tts --voice en-US-AndrewMultilingualNeural --text "Привет, это проверка." --write-media b.mp3
```

- How long does a file of a few thousand lines take, and does the service refuse requests?

## Sources

- [Azure Speech SDK issue 43448](https://github.com/azure/azure-sdk-for-net/issues/43448), which names both voices.
