"""Test stand-in for edge_tts: writes a real 24 kHz mono MP3, 0.1 s per character."""
import asyncio, os, subprocess
class Communicate:
    def __init__(self, text, voice, **kw): self.text = text
    async def save(self, path):
        data = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=440:r=24000', '-t', str(len(self.text) / 10),
                               '-ac', '1', '-b:a', '48k', '-f', 'mp3', '-'], capture_output=True, check=True).stdout
        if os.environ.get('FAIL_ON') and os.environ['FAIL_ON'] in self.text:
            raise RuntimeError('simulated 403')
        with open(path, 'wb') as f:                       # progressive write, like the real save()
            f.write(data[:len(data) // 2]); f.flush()
            if os.environ.get('HANG_ON') and os.environ['HANG_ON'] in self.text:
                await asyncio.sleep(60)
            f.write(data[len(data) // 2:])
