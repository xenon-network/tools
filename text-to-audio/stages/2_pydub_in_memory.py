import asyncio
import edge_tts
import os
import io
from pydub import AudioSegment

async def text_to_audio_segment(text, voice):
    """Converts text to an in-memory AudioSegment without temporary files."""
    communicate = edge_tts.Communicate(text, voice)
    
    # Use an in-memory byte buffer
    audio_buffer = io.BytesIO()
    
    # Stream directly into the buffer
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_buffer.write(chunk["data"])
            
    audio_buffer.seek(0)
    
    # Load the MP3 data from memory into pydub
    # (This requires ffmpeg to be installed on your system)
    return AudioSegment.from_file(audio_buffer, format="mp3")

async def convert_txt_to_audio(input_txt, output_file, voice="en-US-AndrewNeural"):
    """Reads text, generates audio in RAM, and stitches it into one file."""
    
    with open(input_txt, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    print(f"Found {len(lines)} lines to process.")

    # Create an empty AudioSegment to hold the final result
    final_audio = AudioSegment.empty()

    for i, text in enumerate(lines):
        print(f"Processing {i+1}/{len(lines)}: {text[:50]}...")
        
        try:
            # Generate audio for the line (kept entirely in RAM)
            segment = await text_to_audio_segment(text, voice)
            
            # Append to the main audio
            final_audio += segment
            
            # Optional: Add a small pause between lines (e.g., 500ms)
            final_audio += AudioSegment.silent(duration=500)
            
        except Exception as e:
            print(f"  ✗ Error on line {i+1}: {e}")
            continue

    # Export the final combined audio to disk ONLY ONCE
    print(f"\nExporting final audio to {output_file}...")
    final_audio.export(output_file, format="mp3")
    print("Done!")

if __name__ == "__main__":
    asyncio.run(convert_txt_to_audio("data0.txt", "output.mp3"))
