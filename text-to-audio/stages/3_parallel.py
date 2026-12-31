import asyncio
import edge_tts
import os
import subprocess

# --- Настройки ---
MAX_CONCURRENT = 5  # Оптимальное число параллельных запросов (не ставьте слишком много)
VOICE = "en-US-AndrewNeural"
OUTPUT_FILE = "final_audio.mp3"
TEMP_DIR = "temp_audio_lines"

async def generate_line_audio(text, index, semaphore):
    """Генерирует аудио для одной строки с ограничением параллелизма."""
    async with semaphore:
        temp_file = os.path.join(TEMP_DIR, f"line_{index:05d}.mp3")
        try:
            # Добавляем небольшую случайную задержку, чтобы избежать синхронных всплесков
            await asyncio.sleep(0.1 * (index % 3))
            
            communicate = edge_tts.Communicate(text, VOICE)
            await communicate.save(temp_file)
            print(f"✓ Строка {index} обработана")
            return temp_file
        except Exception as e:
            print(f"✗ Ошибка в строке {index}: {e}")
            # Если файл создался, но поврежден, удаляем его
            if os.path.exists(temp_file):
                os.remove(temp_file)
            return None

async def main():
    # 1. Подготовка
    if not os.path.exists(TEMP_DIR):
        os.makedirs(TEMP_DIR)

    with open("data0.txt", "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    print(f"Найдено строк: {len(lines)}. Начинаю параллельную обработку...")

    # 2. Параллельная обработка с ограничением
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    tasks = [generate_line_audio(line, i, semaphore) for i, line in enumerate(lines)]
    
    # return_exceptions=True позволяет продолжить выполнение, если одна из задач упадет с ошибкой
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # 3. Сбор успешных файлов
    successful_files = [r for r in results if isinstance(r, str) and os.path.exists(r)]
    successful_files.sort()  # Сортируем по имени, чтобы сохранить порядок строк

    print(f"Успешно обработано: {len(successful_files)} из {len(lines)}")

    if not successful_files:
        print("Нет файлов для склейки.")
        return

    # 4. Склейка через FFmpeg (без перекодирования, очень быстро)
    list_file = os.path.join(TEMP_DIR, "file_list.txt")
    with open(list_file, "w", encoding="utf-8") as f:
        for file_path in successful_files:
            f.write(f"file '{os.path.abspath(file_path)}'\n")

    print("Склеиваю аудио...")
    try:
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", list_file, "-c", "copy", OUTPUT_FILE
        ], check=True, capture_output=True)
        print(f"Готово! Файл: {OUTPUT_FILE}")
    except subprocess.CalledProcessError as e:
        print(f"Ошибка склейки: {e.stderr.decode()}")

    # (Опционально) Очистка временных файлов
    # import shutil
    # shutil.rmtree(TEMP_DIR)

if __name__ == "__main__":
    asyncio.run(main())
