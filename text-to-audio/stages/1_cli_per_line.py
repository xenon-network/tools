import subprocess
import os

def convert_txt_to_audio(input_file, output_file, voice="en-US-AndrewNeural"):
    # Read the text file
    with open(input_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    # Process each line and append to the audio file
    for i, line in enumerate(lines):
        text = line.strip()
        if not text:
            continue

        # Use a temporary file for each line to avoid re-encoding issues
        temp_output = f"temp_line_{i}.mp3"
        
        # Call the edge-tts command-line tool directly
        # This is much lighter than importing the library
        command = [
            "edge-tts",
            "--text", text,
            "--voice", voice,
            "--write-media", temp_output
        ]
        
        try:
            subprocess.run(command, check=True, capture_output=True)
            # Append the temporary file's audio to the main output file
            with open(temp_output, 'rb') as f_in, open(output_file, 'ab') as f_out:
                f_out.write(f_in.read())
        except subprocess.CalledProcessError as e:
            print(f"Error processing line {i}: {e}")
        finally:
            # Clean up the temporary file
            if os.path.exists(temp_output):
                os.remove(temp_output)

    print(f"Done. Audio saved to {output_file}")

if __name__ == "__main__":
    convert_txt_to_audio("data0.txt", "output.mp3")
