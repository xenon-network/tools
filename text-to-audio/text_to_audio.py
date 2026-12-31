import asyncio
import hashlib
import edge_tts
import os
import subprocess
import sys

# --- Settings ---
MAX_CONCURRENT = 5  # parallel requests
VOICE = "en-US-AndrewNeural"
OUTPUT_DIR = "output_audio"  # finished files
INPUT_FILE = "data1.txt"
TEMP_DIR = "temp_audio_lines"

def get_next_output_filename(directory):
    """Return the first free b<number>.mp3 path."""
    index = 0
    while True:
        filename = f"b{index}.mp3"
        filepath = os.path.join(directory, filename)
        if not os.path.exists(filepath):
            return filepath
        index += 1

async def generate_line_audio(text, index, semaphore):
    """Create the audio for one line, at most MAX_CONCURRENT at a time."""
    async with semaphore:
        # The name depends on the voice and the text, so audio of an older input is never reused
        digest = hashlib.sha1(f"{VOICE}\n{text}".encode("utf-8")).hexdigest()[:12]
        temp_file = os.path.join(TEMP_DIR, f"line_{index:05d}_{digest}.mp3")
        part_file = temp_file + ".part"  # renamed only when the line is complete
        
        # Finished in an earlier, interrupted run: skip
        if os.path.exists(temp_file) and os.path.getsize(temp_file) > 0:
            print(f"⏩ Line {index} already done")
            return temp_file

        try:
            # Short delay to spread the requests
            await asyncio.sleep(0.1 * (index % 3))
            
            communicate = edge_tts.Communicate(text, VOICE)
            await communicate.save(part_file)
            os.replace(part_file, temp_file)
            print(f"✓ Line {index} done")
            return temp_file
        except Exception as e:
            print(f"✗ Line {index} failed: {e}")
            if os.path.exists(part_file):
                os.remove(part_file)
            return None

async def main():
    # 1. Folders
    if not os.path.exists(TEMP_DIR):
        os.makedirs(TEMP_DIR)
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    # 2. Next output name (b0.mp3, b1.mp3, ...)
    final_output_path = get_next_output_filename(OUTPUT_DIR)
    print(f"Output: {final_output_path}")

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    print(f"{len(lines)} lines found, processing...")

    # 3. Limited parallel processing
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    tasks = [generate_line_audio(line, i, semaphore) for i, line in enumerate(lines)]
    
    # one failed task does not stop the others
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # 4. Collect the finished files
    successful_files = [r for r in results if isinstance(r, str) and os.path.exists(r)]
    successful_files.sort()  # keep the line order

    print(f"Done: {len(successful_files)} of {len(lines)}")

    if not successful_files:
        print("Nothing to join.")
        sys.exit(1)

    # 5. Join with ffmpeg
    list_file = os.path.join(TEMP_DIR, "file_list.txt")
    with open(list_file, "w", encoding="utf-8") as f:
        for file_path in successful_files:
            f.write(f"file '{os.path.abspath(file_path)}'\n")

    print("Joining...")
    try:
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", list_file, "-c", "copy", final_output_path
        ], check=True, capture_output=True)
        print(f"Saved: {final_output_path}")
    except subprocess.CalledProcessError as e:
        print(f"ffmpeg failed: {e.stderr.decode()}")
        sys.exit(1)

    failed = [i for i, r in enumerate(results) if not isinstance(r, str)]
    if failed:
        print(f"Incomplete: {len(failed)} line(s) missing, indexes {failed[:20]}. Run again to retry them.")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
